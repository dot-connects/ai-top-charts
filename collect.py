"""Daily readings for the rankings, appended to data/history.csv (date,id,metric,value).

Usage: python collect.py [--only play,ios,tranco,crux]
A source that fails leaves a gap; it is never filled with a guess.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zlib
from collections import Counter
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import core

HISTORY = Path(__file__).parent / "data" / "history.csv"
ART = HISTORY.with_name("art.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; ranking-bot/2.0)"}
SOURCES = ("play", "ios", "tranco", "crux")
CRUX = {
    "crux_kr": "https://raw.githubusercontent.com/InternetHealthReport/crux-top-lists-country/main/data/country/kr/{ym}.csv.gz",
    "crux_global": "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/global/{ym}.csv.gz",
}
STORES = ("apps.apple.com", "play.google.com", "store.steampowered.com", "github.com", "workspace.google.com")
# One page of a larger site: the rank would be the platform's, or that of a maker's other games.
FOREIGN = ("bilibili.com", "game.binaryworld.kr", "nkworks-games.com", "ytlab.site")
GIVE_UP = 5  # failures in a row: the source is down, and waiting for the rest would cost the whole run
# Tranco only knows registered domains, so products on these hosts have no rank of their own there.
SHARED = ("chatgpt.site", "vercel.app", "github.io", "netlify.app", "lovable.app", "replit.app", "pages.dev", "workers.dev", "web.app",
          "firebaseapp.com", "streamlit.app", "base44.app", "onrender.com", "fly.dev", "itch.io", "bolt.host",
          "manus.space", "emergent.host", "herokuapp.com", "toss.im", "notion.site", "oopy.io")

Rows = dict[tuple[str, str, str], int]
Reading = tuple[tuple[str, str, str], int]


def until_down(readings: Iterator[Reading | None]) -> Iterator[Reading | None]:
    """Stop asking a source that has failed several times in a row."""
    failed = 0
    for r in readings:
        yield r
        failed = 0 if r else failed + 1
        if failed == GIVE_UP:
            print("source looks down, stopping early", file=sys.stderr)
            return


def fingerprint(mine: dict[str, str]) -> int:
    """Changes when any product's host changes, not only when their number does."""
    return zlib.crc32("\n".join(sorted(mine)).encode())


def store_country(link: str) -> str:
    """Rating counts differ by country, so read the same store the page links to."""
    m = re.match(r"https://apps\.apple\.com/([a-z]{2})/", link)
    return m[1] if m else "us"


def host(service: dict) -> str | None:
    """The product's own host without www, in the ASCII form the lists use."""
    name = urlsplit(service.get("url") or "").hostname
    if not name:
        return None
    name = name.encode("idna").decode("ascii").lower().removeprefix("www.")
    return None if name in STORES or name in FOREIGN else name


def hosts(services: list[dict]) -> dict[str, str]:
    """id -> host, leaving out hosts that two products share: the rank could belong to either."""
    found = {s["id"]: h for s in services if (h := host(s))}
    count = Counter(found.values())
    return {i: h for i, h in found.items() if count[h] == 1}


def play_installs(page: str) -> int | None:
    """The page data holds the public bucket and a finer count side by side; trust the finer one only inside its bucket."""
    m = re.search(r'\["([\d,]+)\+",(\d+),(\d+),"[^"]+"\]', page)
    if not m:
        return None
    floor, fine = int(m[2]), int(m[3])
    return fine if floor <= fine < max(floor * 10, 10) else floor


ALLOWED = ("play.google.com", "itunes.apple.com", "tranco-list.eu", "raw.githubusercontent.com")
MAX_TEXT = 120_000_000


def unzip(body: bytes, limit: int = MAX_TEXT) -> str:
    """Stop at the limit, so a small file cannot unpack into all of memory."""
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("list too large")
    return raw.decode("utf-8")


def get(url: str, limit: int = 60_000_000) -> bytes:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED:
        raise ValueError(f"unexpected address: {parts.hostname}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        body = r.read(limit + 1)
    if len(body) > limit:
        raise ValueError("response too large")
    return body


def polite(url: str, pause: float) -> bytes:
    """One retry after a pause; then the caller records a gap."""
    try:
        return get(url)
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        time.sleep(20)
        return get(url)
    finally:
        time.sleep(pause)


def artwork(ios: dict) -> dict:
    """Icon and screens as Apple serves them today; the addresses change with every app update."""
    links = {"icon": ios.get("artworkUrl512"), "shots": ios.get("screenshotUrls", [])[:5], "iosReleased": (ios.get("releaseDate") or "")[:10]}
    return {k: v for k, v in links.items() if v}


def released(page: str) -> str | None:
    """The page holds two dates. The one opened by a double bracket is the last update, not the release."""
    m = re.search(r'(?<!\[)\["(\w{3} \d+, \d{4})",\[\d+', page)
    return datetime.strptime(m[1], "%b %d, %Y").date().isoformat() if m else None


def read_play(services: list[dict], day: str, art: dict) -> Iterator[tuple[tuple[str, str, str], int] | None]:
    for s in services:
        link = (s.get("stores") or {}).get("play")
        if not link:
            continue
        try:
            page = polite(link + ("&" if "?" in link else "?") + "hl=en&gl=US", 3).decode("utf-8", "replace")
            value, mine = play_installs(page), art.setdefault(s["id"], {})
            if when := released(page):
                mine["playReleased"] = when
            icon = re.search(r'property="og:image" content="(https://play-lh\.googleusercontent\.com/[^"]+)"', page)
            if icon and not (s.get("stores") or {}).get("ios"):
                mine["icon"] = icon[1]
            yield ((day, s["id"], "play_installs"), value) if value else None
        except Exception as e:  # one bad page must not end the run
            print(f"play failed {s['id']}: {e}", file=sys.stderr)
            yield None


def read_ios(services: list[dict], day: str, art: dict) -> Iterator[tuple[tuple[str, str, str], int] | None]:
    for s in services:
        link = (s.get("stores") or {}).get("ios") or ""
        app = re.search(r"/id(\d+)", link)
        if not app:
            continue
        try:
            found = json.loads(polite(f"https://itunes.apple.com/lookup?id={app[1]}&country={store_country(link)}", 3))["results"]
            value = found[0].get("userRatingCount") if found else None
            if found:
                art.setdefault(s["id"], {}).update(artwork(found[0]))
            yield ((day, s["id"], "ios_ratings"), int(value)) if value is not None else None
        except Exception as e:  # same for the App Store
            print(f"ios failed {s['id']}: {e}", file=sys.stderr)
            yield None


def read_tranco(services: list[dict], day: str, known: Rows) -> Iterator[tuple[tuple[str, str, str], int] | None]:
    """Each answer carries about 40 days, so a missed run heals itself. Older days stay, unless the
    answer contradicts what we stored for the same days: then the product moved to another host."""
    for i, h in hosts(services).items():
        if any(h.endswith("." + x) for x in SHARED):
            continue
        try:
            fresh = {(date.fromisoformat(r["date"]).isoformat(), i, "tranco"): int(r["rank"])
                     for r in json.loads(polite(f"https://tranco-list.eu/api/ranks/domain/{h}", 1.5))["ranks"]}
            if any(v < 1 for v in fresh.values()):
                raise ValueError("rank below 1")
            both = [k for k in fresh if k in known]
            if both and sum(known[k] != fresh[k] for k in both) * 2 > len(both):
                for old in [k for k in known if k[1] == i and k[2] == "tranco"]:
                    del known[old]
            yield from fresh.items()
        except Exception as e:
            print(f"tranco failed {i}: {e}", file=sys.stderr)
            yield None


def read_crux(services: list[dict], day: str, known: Rows) -> Iterator[tuple[tuple[str, str, str], int] | None]:
    """Monthly buckets. Three months, because early in a month the last one is not published and a comparison needs two."""
    now = hosts(services)
    mine = {h: i for i, h in now.items()}
    # A product that moved keeps the rank of its old address, or the move would look like a sudden rise.
    mine |= {h: s["id"] for s in services if s["id"] in now and s.get("oldUrl") and (h := host({"url": s["oldUrl"]}))}
    today = date.fromisoformat(day)
    last = today.replace(day=1) - timedelta(days=1)
    before = last.replace(day=1) - timedelta(days=1)
    mark = fingerprint(mine)
    for metric, url in CRUX.items():
        for month in (before.replace(day=1) - timedelta(days=1), before, last):
            stamp = month.strftime("%Y-%m-01")
            if known.get((stamp, "_all", metric)) == mark:
                continue
            try:
                text = unzip(polite(url.format(ym=month.strftime("%Y%m")), 1))
            except urllib.error.HTTPError as e:
                if e.code == 404:  # not published yet
                    continue
                print(f"{metric} {stamp} failed: {e}", file=sys.stderr)
                yield None
                continue
            except Exception as e:
                print(f"{metric} {stamp} failed: {e}", file=sys.stderr)
                yield None
                continue
            best: dict[str, int] = {}
            for row in csv.reader(io.StringIO(text)):
                name = (urlsplit(row[0]).hostname or "").removeprefix("www.")
                if name in mine:
                    best[mine[name]] = min(max(int(row[1]), 1), best.get(mine[name], 10**9))
            for old in [k for k in known if k[0] == stamp and k[2] == metric]:
                del known[old]
            for i, bucket in best.items():
                yield (stamp, i, metric), bucket
            yield (stamp, "_all", metric), mark  # this month was looked up for exactly these hosts


def load() -> Rows:
    if not HISTORY.exists():
        return {}
    with HISTORY.open(encoding="utf-8", newline="") as f:
        return {(r["date"], r["id"], r["metric"]): int(r["value"]) for r in csv.DictReader(f)}


def save(rows: Rows) -> None:
    tmp = HISTORY.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("date", "id", "metric", "value"))
        out.writerows((*k, v) for k, v in sorted(rows.items()))
    tmp.replace(HISTORY)


def main() -> int:
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else list(SOURCES)
    day = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    services, rows, bad = core.load(), load(), []
    if wrong := core.problems(services, date.fromisoformat(day)):
        print("\n".join(wrong), file=sys.stderr)
        return 1
    art = json.loads(ART.read_text(encoding="utf-8")) if ART.exists() else {}
    for name in only:
        reader = {"play": lambda: read_play(services, day, art), "ios": lambda: read_ios(services, day, art),
                  "tranco": lambda: read_tranco(services, day, rows), "crux": lambda: read_crux(services, day, rows)}[name]
        got = list(until_down(reader()) if name != "crux" else reader())
        good = [g for g in got if g]
        rows.update(good)
        save(rows)  # keep what we have even if a later source hangs
        missed = len(got) - len(good)
        print(f"{name}: {len(good)} readings, {missed} missed")
        if missed * 5 > max(len(got), 1) or (len(got) >= GIVE_UP and not any(got[-GIVE_UP:])):
            bad.append(name)
    ART.write_text(json.dumps(art, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    if bad:
        print(f"over a fifth missing: {', '.join(bad)}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

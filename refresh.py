"""Weekly, unattended: update store figures, check links, list news that may name new services.

Only values read directly from a store page are written. Everything found in the news goes to
candidates.md for a person to judge. Usage: python refresh.py [--candidates FILE]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import core

UA = {"User-Agent": "Mozilla/5.0 (compatible; ai-top-charts/1.0; +https://github.com/dot-connects/ai-top-charts)"}
QUERIES = {
    "ko": ["바이브코딩 방문자 만명", "바이브코딩 이용자 돌파", "바이브코딩 앱스토어 1위", "AI로 만든 사이트 접속자", "AI로 혼자 만든 앱 만명", "바이브코딩 게임 매출"],
    "en": ["vibe coded app users", "vibe coded game players", "built with AI solo developer downloads", "vibe coded viral site visitors"],
}
# A headline is worth a look only when it counts people, plays, downloads or a chart place.
COUNTS = re.compile(r"\d[\d,.]*\s*[만천]?\s*(명|회|장|다운로드)|1위|\d[\d,.]*\s*(k|m|million|thousand)?\+?\s+(\w+\s+)?(users|players|downloads|visitors|copies|plays)", re.I)
KOREAN_UNIT = {"천": 1_000, "만": 10_000, "억": 100_000_000}


MAX_BYTES = 8_000_000
RETRY_SECONDS = 30


def fetch(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise urllib.error.URLError("page too large")
    return body.decode("utf-8", "replace")


def status(url: str) -> int:
    """Response code only; the body is never read. Korean domain names are sent as punycode."""
    parts = urllib.parse.urlsplit(url)
    url = urllib.parse.urlunsplit(parts._replace(netloc=parts.netloc.encode("idna").decode("ascii"), path=urllib.parse.quote(parts.path, safe="/%"),
                                                    query=urllib.parse.quote(parts.query, safe="=&%+/:?,;@")))
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return r.status


def news_line(title: str, link: str) -> str | None:
    """A checklist line that cannot carry Markdown, HTML, mentions or foreign links into the issue."""
    if not re.fullmatch(r"https://news\.google\.com/[^\s()<>]+", link):
        return None
    text = html.escape(" ".join(title.split()), quote=False)
    text = re.sub(r"([\\`*_\[\]()~|!])", r"\\\1", text)
    text = re.sub(r"([@#])", "\\1\u200b", text)
    return f"- [ ] [{text}]({link})"


def installs(page: str) -> int | None:
    """'10만+' or '1,000+' shown above the word 다운로드 on a Korean Play page."""
    m = re.search(r">([\d,]+)([천만억]?)\+</div><div[^>]*>다운로드", page)
    return int(m[1].replace(",", "")) * KOREAN_UNIT.get(m[2], 1) if m else None


def record(service: dict, metric: str, value: int, source: str, url: str, day: str) -> bool:
    """Record what a store shows today. Returns True when a new row was added."""
    same = [f for f in service["figures"] if f["metric"] == metric and f["trust"] == "store"]
    last = max(same, key=lambda f: f["asOf"], default=None)
    if last and (last["value"] == value or metric == "ios_ratings"):
        # Rating counts creep up every week; one current row is enough. Install buckets keep their history.
        last.update(value=value, asOf=day)
        return False
    service["figures"].append({"metric": metric, "value": value, "approx": metric == "play_installs_floor",
                               "asOf": day, "sourceName": source, "sourceUrl": url, "trust": "store"})
    return True


def store_country(link: str) -> str:
    """Rating counts differ by country, so read the same store the page links to."""
    m = re.match(r"https://apps\.apple\.com/([a-z]{2})/", link)
    return m[1] if m else "us"


def update(service: dict, day: str) -> list[str]:
    news: list[str] = []
    stores = service.get("stores") or {}
    if stores.get("play"):
        try:
            value = installs(fetch(stores["play"] + ("&" if "?" in stores["play"] else "?") + "hl=ko&gl=KR"))
            if value and record(service, "play_installs_floor", value, "Google Play", stores["play"], day):
                news.append(f"{service['name']}: Google Play {value:,}+")
        except Exception as e:  # one bad page must not end the run
            print(f"play failed {service['id']}: {e}", file=sys.stderr)
    app = re.search(r"/id(\d+)", stores.get("ios") or "")
    if app:
        try:
            country = store_country(stores["ios"])
            found = json.loads(fetch(f"https://itunes.apple.com/lookup?id={app[1]}&country={country}"))["results"]
            count = found[0].get("userRatingCount") if found else None
            if count and record(service, "ios_ratings", count, "App Store", stores["ios"], day):
                news.append(f"{service['name']}: App Store ratings {count:,}")
        except Exception as e:  # same for the App Store
            print(f"ios failed {service['id']}: {e}", file=sys.stderr)
    if service.get("url"):
        for wait in (0, RETRY_SECONDS):  # one bad moment is not an outage
            time.sleep(wait)
            try:
                status(service["url"])
                seen: int | str = 200
            except urllib.error.HTTPError as e:
                # Only these say the page is gone or broken. Any other refusal is aimed at robots.
                seen = e.code if e.code in (404, 410) or 500 <= e.code < 600 else 200
            except Exception as e:  # any network failure is an observation, not a crash
                seen = type(e).__name__
            if seen == 200:
                break
        service["urlStatus"] = seen
        service["checkedAt"] = day
    return news


def headlines(known: list[str]) -> list[str]:
    lines, seen = [], set()
    for lang, queries in QUERIES.items():
        place = {"hl": "ko", "gl": "KR", "ceid": "KR:ko"} if lang == "ko" else {"hl": "en-US", "gl": "US", "ceid": "US:en"}
        for q in queries:
            try:
                feed = ET.fromstring(fetch("https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:8d", **place})))
            except Exception as e:  # same for the news
                print(f"news failed {q}: {e}", file=sys.stderr)
                continue
            for item in feed.findall(".//item")[:15]:
                title = item.findtext("title") or ""
                if title in seen or not COUNTS.search(title) or any(k in title for k in known):
                    continue
                seen.add(title)
                line = news_line(title, item.findtext("link") or "")
                if line:
                    lines.append(line)
            time.sleep(1)
    return lines


def main() -> int:
    args = argparse.ArgumentParser()
    args.add_argument("--candidates", type=Path)
    options = args.parse_args()
    today = datetime.now(timezone(timedelta(hours=9))).date()
    day = today.isoformat()
    services = core.load()
    bad = core.problems(services, today)  # before any address in the file is opened
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    news = [line for s in services for line in update(s, day)]
    core.DATA.write_text(json.dumps(services, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(news) or "no store changes")
    if options.candidates:
        found = headlines([s["name"] for s in services])
        blind = [store for store, metric in (("play", "play_installs_floor"), ("ios", "ios_ratings"))
                 if any((s.get("stores") or {}).get(store) for s in services)
                 and not any(f["metric"] == metric and f["asOf"] == day for s in services for f in s["figures"])]
        warning = f"이번 주에 한 건도 읽지 못한 앱 장터: {', '.join(blind)}. refresh.py를 확인하세요.\n\n" if blind else ""
        text = warning + ("기사 제목만 모은 목록입니다. 원문에서 숫자와 AI 제작 근거를 확인한 뒤 싣습니다.\n\n" + "\n".join(found) if found else "")
        options.candidates.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

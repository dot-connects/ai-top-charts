"""Today's public YouTube figures for the content charts. Runs only at build time.

YouTube allows figures to be kept for 30 days at most, so this file writes data/youtube.json, which git ignores.
Nothing here is ever committed, compared with an earlier day, or added up.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
CONTENT, OUT = ROOT / "data" / "content.json", ROOT / "data" / "youtube.json"
API = "https://www.googleapis.com/youtube/v3/"
VIDEO, CHANNEL = re.compile(r"^[\w-]{11}$"), re.compile(r"^UC[\w-]{22}$")


def ask(kind: str, key: str, ids: list[str], part: str) -> dict[str, dict]:
    """id -> item. The key travels in a header, so no address or error message can carry it."""
    found = {}
    for n in range(0, len(ids), 50):
        q = urllib.parse.urlencode({"part": part, "id": ",".join(ids[n:n + 50]), "maxResults": 50})
        with urllib.request.urlopen(urllib.request.Request(f"{API}{kind}?{q}", headers={"X-goog-api-key": key}), timeout=30) as r:
            found |= {x["id"]: x for x in json.load(r).get("items", [])}
    return found


def count(stats: dict, name: str) -> int | None:
    return int(stats[name]) if name in stats else None


def read(content: list[dict], key: str) -> dict:
    videos = ask("videos", key, sorted({c["embedId"] for c in content if c["platform"] == "youtube" and VIDEO.match(c.get("embedId") or "")}), "snippet,statistics,status")
    owners = {v["snippet"]["channelId"] for v in videos.values()} | {c["channelId"] for c in content if c.get("channelId")}
    channels = ask("channels", key, sorted(o for o in owners if CHANNEL.match(o)), "snippet,statistics")
    out: dict[str, dict] = {}
    for c in content:
        v = videos.get(c.get("embedId") or "") if c["platform"] == "youtube" else None
        if c["platform"] != "youtube":
            continue
        playable = bool(v) and v["status"].get("embeddable", True) and v["status"].get("privacyStatus") == "public"
        ch = channels.get(c.get("channelId") or (v["snippet"]["channelId"] if v else ""))
        if (c["type"] == "post" and not playable) or (c["type"] == "account" and not ch):
            out[c["id"]] = {"gone": True}
        elif c["type"] == "post":
            out[c["id"]] = {"views": count(v["statistics"], "viewCount"), "likes": count(v["statistics"], "likeCount"),
                            "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"], "on": v["snippet"].get("publishedAt", "")[:10]}
        else:
            picture = ch["snippet"]["thumbnails"].get("medium", {}).get("url", "")
            out[c["id"]] = {"subscribers": None if ch["statistics"].get("hiddenSubscriberCount") else count(ch["statistics"], "subscriberCount"),
                            "title": ch["snippet"]["title"], "channel": ch["snippet"]["title"], "picture": picture if picture.startswith("https://yt3.") else "", "sample": playable}
    return out


def check(items: dict[str, dict]) -> None:
    """Many videos do not vanish on one day. More likely the answer was incomplete, and then nothing of it is used."""
    if sum(bool(x.get("gone")) for x in items.values()) * 5 > len(items):
        raise ValueError("too many missing")


def main() -> int:
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    OUT.unlink(missing_ok=True)  # never publish an old reading as today's
    if not key:
        print("no YouTube key: the content page stays unranked")
        return 0
    content = json.loads(CONTENT.read_text(encoding="utf-8"))
    try:
        items = read(content, key)
        check(items)
    except urllib.error.HTTPError as e:
        print(f"YouTube refused the request: {e.code}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
        print(f"YouTube could not be read: {type(e).__name__}", file=sys.stderr)
        return 1
    day = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    OUT.write_text(json.dumps({"on": day, "items": items}), encoding="utf-8")
    print(f"YouTube: {len(items)} read, {sum(bool(x.get('gone')) for x in items.values())} no longer playable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

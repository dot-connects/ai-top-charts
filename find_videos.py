"""Leads for the content charts: videos whose own title, description or tags say AI made them.

Writes videos.json for a short-lived workflow artifact. It is never committed, and nothing here is published:
a lead still has to pass the checks that every entry passes.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import youtube

QUERIES = (
    ("ko", "AI로 제작한 영상"), ("ko", "AI 애니메이션"), ("ko", "AI 단편영화"), ("ko", "AI 숏드라마"), ("ko", "AI 고양이 영상"), ("ko", "AI 동물 영상"), ("ko", "AI 뮤직비디오"),
    ("ko", "AI 작곡 노래"), ("ko", "생성형 AI 영상 공모전 수상작"), ("ko", "AI 웹드라마"), ("ko", "AI 역사 재현 영상"), ("ko", "AI 상상 영상"), ("ko", "AI 광고 영상"), ("ko", "AI 동화"),
    ("en", "made with AI short film"), ("en", "AI generated animation"), ("en", "AI cat story"), ("en", "AI music video"), ("en", "made with Veo"), ("en", "made with Sora"), ("en", "made with Kling AI"),
    ("en", "made with Runway"), ("en", "AI film festival winner"), ("en", "AI series episode"), ("en", "AI history vlog"), ("en", "AI animals"), ("en", "AI generated trailer"), ("en", "Suno AI song"),
)
SAYS = re.compile(r"\bAI\b|\bA\.I\.|인공지능|생성형|Sora|\bVeo\b|Kling|Midjourney|Runway|Suno|Hailuo|Pika|Seedance|Luma|Stable Diffusion", re.I)
MIN_VIEWS, MIN_SUBS = 10_000, 1_000


def search(key: str, lang: str, query: str, order: str, after: str) -> list[str]:
    q = urllib.parse.urlencode({"part": "id", "type": "video", "q": query, "order": order, "maxResults": 50, "safeSearch": "strict", "videoEmbeddable": "true",
                                "relevanceLanguage": lang, "regionCode": "KR" if lang == "ko" else "US", "publishedAfter": after})
    with urllib.request.urlopen(urllib.request.Request(f"{youtube.API}search?{q}", headers={"X-goog-api-key": key}), timeout=30) as r:
        return [x["id"]["videoId"] for x in json.load(r).get("items", [])]


def main() -> int:
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        print("no YouTube key", file=sys.stderr)
        return 1
    known = {c.get("embedId") for c in json.loads(youtube.CONTENT.read_text(encoding="utf-8"))}
    now = datetime.now(timezone.utc)
    ids: list[str] = []
    for lang, query in QUERIES:
        for order, days in (("viewCount", 90), ("relevance", 365)):
            try:
                ids += search(key, lang, query, order, (now - timedelta(days=days)).strftime("%Y-%m-%dT00:00:00Z"))
            except urllib.error.HTTPError as e:
                print(f"search refused: {e.code}", file=sys.stderr)
    videos = youtube.ask("videos", key, [i for i in dict.fromkeys(ids) if i not in known], "snippet,statistics,status,contentDetails")
    channels = youtube.ask("channels", key, sorted({v["snippet"]["channelId"] for v in videos.values()}), "snippet,statistics")
    out = []
    for i, v in videos.items():
        s, ch = v["snippet"], channels.get(v["snippet"]["channelId"], {})
        text = " ".join([s["title"], s.get("description", ""), " ".join(s.get("tags", [])), ch.get("snippet", {}).get("description", "")])
        views, subs = youtube.count(v["statistics"], "viewCount") or 0, youtube.count(ch.get("statistics", {}), "subscriberCount") or 0
        if v["status"].get("madeForKids") or v["status"].get("privacyStatus") != "public" or views < MIN_VIEWS or subs < MIN_SUBS or not SAYS.search(text):
            continue
        out.append({"id": i, "title": s["title"], "description": s.get("description", "")[:3000], "tags": s.get("tags", [])[:30], "published": s["publishedAt"][:10], "views": views,
                    "duration": v["contentDetails"].get("duration"), "channelId": s["channelId"], "channel": s["channelTitle"], "handle": ch.get("snippet", {}).get("customUrl"),
                    "about": ch.get("snippet", {}).get("description", "")[:1500], "country": ch.get("snippet", {}).get("country"), "subscribers": subs})
    out.sort(key=lambda x: -x["views"])
    Path("videos.json").write_text(json.dumps({"readOn": now.date().isoformat(), "videos": out}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(dict.fromkeys(ids))} found, {len(out)} leads on {len({x['channelId'] for x in out})} channels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

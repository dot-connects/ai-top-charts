"""Tell search engines which pages changed. IndexNow passes the list on to Bing, Naver and the others that take part.

build.py dates every page with plan(); the publish job runs this file after a successful deploy. It never fails the job.
The key is public by design: static/<key>.txt on the site proves that the sender owns the host.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
SITE = "https://topcharts.dotconnects.kr/"
KEY = "2b547f1dd1e78c22a255dbefa6a25e95"
STATE = "pages.json"            # published with the site: {path: [digest, the day the page last changed]}
TODO = ROOT / "indexnow.tmp"    # paths to send after this build is live; written by build.py, never committed


def digest(page: str) -> str:
    """What a reader sees in the page's main part. The footer's date, markup and drawn charts are left out, so a day with no new data changes nothing."""
    main = page[page.find("<main"):page.find("</main>")]
    words = re.sub(r"<svg.*?</svg>|<script.*?</script>|<[^>]+>", " ", main, flags=re.S)
    head = "".join(re.findall(r"<title>.*?</title>|<meta name=\"(?:description|robots)\"[^>]*>", page, flags=re.S))
    return hashlib.sha256((head + " ".join(words.split())).encode()).hexdigest()[:16]


def previous() -> dict | None:
    """The state of the site as it is now. {} when there is none yet, None when it cannot be known."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return None   # a build on someone's machine does not publish, so it has nothing to compare with
    try:
        with urllib.request.urlopen(SITE + STATE, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {} if e.code == 404 else None
    except Exception:
        return None


def plan(pages: dict[str, str], old: dict | None, today: str) -> tuple[dict[str, list[str]], list[str]]:
    """The new state, and the paths to send: pages that are new or changed since the live site, each at most once a day."""
    state, send = {}, []
    for path, now in pages.items():
        was = (old or {}).get(path)
        if was and was[0] == now:
            state[path] = was
            continue
        state[path] = [now, today]
        if old is not None and not (was and was[1] == today):
            send.append(path)
    return state, send


def main() -> int:
    paths = json.loads(TODO.read_text(encoding="utf-8")) if TODO.exists() else []
    if os.environ.get("GITHUB_ACTIONS") != "true" or not paths:
        print(f"nothing sent ({len(paths)} changed)")
        return 0
    body = {"host": SITE.split("/")[2], "key": KEY, "keyLocation": f"{SITE}{KEY}.txt", "urlList": [SITE + p for p in paths[:10000]]}
    ask = urllib.request.Request("https://api.indexnow.org/indexnow", json.dumps(body).encode(), {"Content-Type": "application/json; charset=utf-8"})
    for wait in (0, 60, 180):  # a list that is not taken now is never sent again, so it gets three chances
        time.sleep(wait)
        try:
            with urllib.request.urlopen(ask, timeout=30) as r:
                print(f"sent {len(paths)} pages: HTTP {r.status}")
                return 0
        except Exception as e:  # the site is already live; a search engine that does not answer must not turn the run red
            print(f"not sent: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

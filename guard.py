"""Compare the new build with the site as it is now, and refuse to publish when it looks broken.

Usage: python guard.py [--first]. A refusal leaves the last good site up, which is the rollback.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

OUT = Path(__file__).parent / "docs"
MAX_LOST = 5          # products that may leave in one build
MAX_TOP10_CHANGE = 5  # new names in a top 10, unless a new Chrome month arrived
WATCHED = ("sites", "sites/korea", "sites/world", "apps", "apps/iphone")


def worries(new: dict, old: dict) -> list[str]:
    bad = []
    lost = sorted(set(old["listed"]) - set(new["listed"]))
    if len(lost) > MAX_LOST:
        bad.append(f"{len(lost)} products left at once: {', '.join(lost[:8])}")
    for chart in WATCHED:
        now, was = new["top10"].get(chart, []), old["top10"].get(chart, [])
        if was and not now:
            bad.append(f"{chart} is empty")
        elif new["month"] == old["month"] and len(set(now) - set(was)) > MAX_TOP10_CHANGE:
            bad.append(f"{chart}: {len(set(now) - set(was))} new names in the top 10 with no new Chrome month")
    if len(new["listed"]) < 0.9 * len(old["listed"]):
        bad.append(f"listed fell from {len(old['listed'])} to {len(new['listed'])}")
    return bad


def broken_links(root: Path) -> list[str]:
    bad = []
    for page in root.rglob("*.html"):
        for link in re.findall(r'(?:href|src)="([^"#]+)"', page.read_text(encoding="utf-8")):
            if re.match(r"https?:|data:|mailto:", link):
                continue
            target = (page.parent / link.split("?")[0]).resolve()
            if not (target.is_file() or (target / "index.html").is_file()):
                bad.append(f"{page.relative_to(root)} -> {link}")
    return bad


def main() -> int:
    new = json.loads((OUT / "live.json").read_text(encoding="utf-8"))
    bad = [f"broken link: {x}" for x in broken_links(OUT)[:10]]
    if not new["listed"] or not new["top10"].get("sites"):
        bad.append("nothing to show")
    if "--first" not in sys.argv:
        try:
            with urllib.request.urlopen(new["site"] + "live.json", timeout=30) as r:
                bad += worries(new, json.loads(r.read(2_000_000)))
        except urllib.error.HTTPError as e:
            if e.code != 404:  # 404: the first build that has this file
                bad.append(f"cannot read the live site: {e}")
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            bad.append(f"cannot read the live site: {e}")
    print("\n".join(bad) or f"safe to publish: {len(new['listed'])} products")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

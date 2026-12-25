"""Compare the new build with the site as it is now, and refuse to publish when it looks broken.

Usage: python guard.py [--force]. A refusal leaves the last good site up, which is the rollback. After 20 days of
refusals the comparison is dropped: a change that lasts that long is real, and YouTube figures may not stay up for 30.
"""
from __future__ import annotations

import json
import posixpath
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
MAX_LOST = 5          # products that may leave in one build
MAX_TOP10_CHANGE = 5  # new names in a top 10, unless a new Chrome month arrived
MAX_REFUSED_DAYS = 20
WATCHED = ("sites", "sites/korea", "sites/world", "apps", "apps/iphone")
UNEVEN = ("apps/iphone",)  # stores change order when one more app is listed, so its first ten say nothing


def explained() -> set[str]:
    """Products taken down on purpose: closed or hidden in the data, or removed at their maker's request."""
    ops = ROOT / "data" / "ops.json"
    gone = set(json.loads(ops.read_text(encoding="utf-8")).get("removed", [])) if ops.exists() else set()
    return gone | {s["id"] for s in json.loads((ROOT / "data" / "services.json").read_text(encoding="utf-8")) if s.get("closed") or not s.get("use")}


def worries(new: dict, old: dict, down: frozenset[str] | set[str] = frozenset()) -> list[str]:
    bad = []
    lost = sorted(set(old["listed"]) - set(new["listed"]) - set(down))
    if len(lost) > MAX_LOST:
        bad.append(f"{len(lost)} products left at once: {', '.join(lost[:8])}")
    stale = set(new.get("stale", [])) | set(old.get("stale", []))
    for chart in WATCHED:
        if chart in stale:
            continue  # its source stopped or came back
        now, was = new["top10"].get(chart, []), old["top10"].get(chart, [])
        if was and not now:
            bad.append(f"{chart} is empty")
        elif chart not in UNEVEN and new["month"] == old["month"] and len(set(now) - set(was)) > MAX_TOP10_CHANGE:
            bad.append(f"{chart}: {len(set(now) - set(was))} new names in the top 10 with no new Chrome month")
    if len(new["listed"]) < 0.9 * len(old["listed"]):
        bad.append(f"listed fell from {len(old['listed'])} to {len(new['listed'])}")
    return bad


def broken_links(root: Path) -> list[str]:
    files = {f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file()}
    bad = []
    for page in sorted(f for f in files if f.endswith(".html")):
        here = posixpath.dirname(page)
        for link in set(re.findall(r'(?:href|src)="([^"#]+)"', (root / page).read_text(encoding="utf-8"))):
            if re.match(r"https?:|data:|mailto:", link):
                continue
            target = posixpath.normpath(posixpath.join(here, link.split("?")[0]))
            if target not in files and posixpath.normpath(posixpath.join(target, "index.html")) not in files:
                bad.append(f"{page} -> {link}")
    return bad


def main() -> int:
    new = json.loads((OUT / "live.json").read_text(encoding="utf-8"))
    bad = [f"broken link: {x}" for x in broken_links(OUT)[:10]]
    if not new["listed"] or not any(new["top10"].values()):
        bad.append("nothing to show")
    if "--force" not in sys.argv:
        try:
            with urllib.request.urlopen(new["site"] + "live.json", timeout=30) as r:
                old = json.loads(r.read(2_000_000))
            days = (date.fromisoformat(new["on"]) - date.fromisoformat(old["on"])).days
            found = worries(new, old, explained())
            if days >= MAX_REFUSED_DAYS:
                print(f"live site is {days} days old, publishing in spite of:", *found, sep="\n")
            else:
                bad += found
        except urllib.error.HTTPError as e:
            if e.code != 404:  # 404: the first build that has this file
                bad.append(f"cannot read the live site: {e}")
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            bad.append(f"cannot read the live site: {e}")
    print("\n".join(bad) or f"safe to publish: {len(new['listed'])} products")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

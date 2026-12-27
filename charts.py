"""Every chart, worked out once from the data files. `python charts.py` stores today's places.

data/places.csv (date, chart, id, place) is the only record of what a chart showed on a day. It cannot be
recomputed later: a new product brings 40 days of old readings with it, and Chrome's lists arrive weeks late.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import collect
import core
import rank

ROOT = Path(__file__).parent
PLACES = ROOT / "data" / "places.csv"
WEEK = 7
LEVEL = ("sites/world", "apps", "apps/iphone")  # charts where a place can be compared with last week's
STORED = ("sites", "sites/korea", "sites/world", "sites/new", "apps", "apps/iphone", "apps/rising", "apps/new")
BUCKETS = [n * 10 ** p for p in range(1, 10) for n in (1, 5)]  # the public steps of Google Play
# The four doors a visitor sees. The seven stored words stay, so the pipeline that adds products needs no change.
GROUPS = {"games": ("게임",), "play": ("쉼·놀이", "운세"), "life": ("지도·생활", "정보", "기타"), "tools": ("도구",)}
WEEK_CLIMB = 1.2

Numbered = list[tuple[int, tuple]]
Places = dict[str, dict[str, dict[str, int]]]  # date -> chart -> id -> place


def today() -> date:
    return datetime.now(timezone(timedelta(hours=9))).date()


def load_places(path: Path = PLACES) -> Places:
    out: Places = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                out.setdefault(r["date"], {}).setdefault(r["chart"], {})[r["id"]] = int(r["place"])
    return out


def save_places(places: Places, path: Path = PLACES) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("date", "chart", "id", "place"))
        w.writerows((d, c, i, p) for d in sorted(places) for c in sorted(places[d]) for i, p in sorted(places[d][c].items(), key=lambda x: (x[1], x[0])))
    tmp.replace(path)


def bucket(installs: int) -> int:
    return max((b for b in BUCKETS if b <= installs), default=0)


class Data:
    """Everything a page may show."""

    def __init__(self, services: list[dict], day: date | None = None) -> None:
        self.day = day or today()
        self.services = [s for s in services if s.get("use") and not s.get("closed")]
        self.by_id = {s["id"]: s for s in self.services}
        self.art: dict[str, dict] = json.loads((ROOT / "data" / "art.json").read_text(encoding="utf-8"))
        self.series = rank.series(collect.load())
        self.history = load_places()
        own = collect.hosts(services)
        self.places = {s["id"]: rank.places(s["id"], self.series, self.day) if s["id"] in own else {} for s in self.services}
        for s in self.services:  # the daily world rank knows only the new address, so its "entry" there means nothing
            if s.get("oldUrl") and (p := self.places[s["id"]].get("tranco")) and p.entered:
                self.places[s["id"]]["tranco"] = replace(p, entered=False)
        self.web = [s for s in self.services if "web" in s["use"]]
        self.charts: dict[str, Numbered] = {
            "sites": self._rising(), "sites/korea": self._bands(), "sites/world": self._world(), "sites/new": [],
            "apps": self._latest("android", "play_installs"), "apps/iphone": [],
        }
        self.shops, self.charts["apps/iphone"] = self._by_shop(self._latest("iphone", "ios_ratings"))
        self.charts["sites/new"] = self._per_list([r for _, r in self.charts["sites"] if self.fresh(r[1])])
        climbing = {r[1]["id"] for _, r in self.charts["sites/new"]}
        self.also_new = sorted((s for s in self.web if self.fresh(s) and s["id"] not in climbing), key=lambda s: (self.best(s), s["id"]))
        self.gains, self.charts["apps/rising"] = self._app_rising()
        self.charts["apps/new"] = rank.numbered([r for _, r in self.charts["apps"] if self.fresh(r[1])])
        self.pc = [s for s in self.services if "pc" in s["use"]]

    def fresh(self, s: dict) -> bool:
        return rank.is_new(s, self.art.get(s["id"], {}), self.day)

    def best(self, s: dict) -> int:
        return min((v.value for v in self.places[s["id"]].values()), default=10**9)

    def world(self, s: dict) -> int:
        p = self.places[s["id"]].get("tranco")
        return p.value if p else 10**9

    def _rising(self) -> Numbered:
        rows = [((-p.climb, p.value, self.world(s)), s, p) for s in self.web if (p := rank.rising(self.places[s["id"]]))]
        return self._per_list(sorted(rows, key=lambda r: (r[0], r[1]["id"])))

    @staticmethod
    def _per_list(rows: list[tuple]) -> Numbered:
        """Each list has its own No. 1: a monthly step in Korea and a daily world rank are not the same measure."""
        return [x for m in rank.RISING for x in rank.numbered([r for r in rows if r[2].metric == m])]

    def _bands(self) -> Numbered:
        """Google publishes bands, not ranks. Inside a band the two months before decide, then the world rank;
        rows with the same record share a place."""
        months = [on for on, _ in self.series["crux_kr"].get("_all", [])][-3:-1][::-1]
        rows = []
        for s in self.web:
            if kr := self.places[s["id"]].get("crux_kr"):
                past = dict(self.series["crux_kr"].get(s["id"], []))
                rows.append(((kr.value, *(past.get(on, 10**9) for on in months), self.world(s)), s, kr))
        return rank.numbered(sorted(rows, key=lambda r: (r[0], r[1]["id"])))

    def _world(self) -> Numbered:
        return rank.numbered(sorted(((p.value, s, p) for s in self.web if (p := self.places[s["id"]].get("tranco"))), key=lambda r: r[0]))

    def _latest(self, use: str, metric: str) -> Numbered:
        rows = []
        for s in self.services:
            points = self.series[metric].get(s["id"]) if use in s["use"] else None
            if points and (self.day - points[-1][0]).days <= rank.APP_STALE and points[-1][1] > 0:
                rows.append((-points[-1][1], s, points[-1][1]))
        return rank.numbered(sorted(rows, key=lambda r: (r[0], r[1]["id"])))

    @staticmethod
    def _by_shop(rows: Numbered) -> tuple[Counter, Numbered]:
        """Rating counts come from one country's store, and stores differ in size, so places count within a store."""
        shops = Counter(collect.store_country(r[1]["stores"]["ios"]) for _, r in rows)
        out: Numbered = []
        for shop, _ in shops.most_common():
            out += rank.numbered([r for _, r in rows if collect.store_country(r[1]["stores"]["ios"]) == shop])
        return shops, out

    def _app_rising(self) -> tuple[bool, Numbered]:
        """The real 7-day chart as soon as enough apps qualify; until then the daily average, under its own name."""
        weekly, daily = [], []
        for _, (_, s, value) in self.charts["apps"]:
            points = self.series["play_installs"][s["id"]]
            g = rank.gain(points, self.day)
            if g and value >= rank.APP_MIN and g[0] >= rank.APP_GAIN:
                weekly.append((-g[0], s, g))
            if n := rank.pace(value, self.art.get(s["id"], {}).get("playReleased"), points[-1][0]):
                daily.append((-n, s, n))
        real = len(weekly) >= rank.MIN_ROWS
        return real, rank.numbered(sorted(weekly if real else daily, key=lambda r: (r[0], r[1]["id"])))

    def stale(self) -> list[str]:
        """Charts whose source has stopped answering. They may be empty without anything being wrong here."""
        def age(metric: str) -> int:
            last = max((points[-1][0] for points in self.series[metric].values() if points), default=date.min)
            return (self.day - last).days

        out = [c for c, metric, limit in (("sites/world", "tranco", rank.STALE), ("sites/korea", "crux_kr", rank.CRUX_STALE),
                                          ("apps", "play_installs", rank.APP_STALE), ("apps/iphone", "ios_ratings", rank.APP_STALE)) if age(metric) > limit]
        return out + ["sites"] if any(c.startswith("sites") for c in out) else out

    # ---------- the past ----------

    def snapshot(self) -> dict[str, dict[str, int]]:
        """What to store for today. In Korea the stored place is the band itself."""
        out = {c: {r[1]["id"]: r[2].value if c == "sites/korea" else n for n, r in self.charts[c]} for c in STORED}
        if not self.gains:
            out.pop("apps/rising")  # an average is not a place on the rising chart
        return {c: v for c, v in out.items() if v}

    def _before(self, days: int) -> dict[str, dict[str, int]]:
        """The stored day closest to `days` ago, never younger than that and at most three days older."""
        for back in range(days, days + 4):
            if found := self.history.get((self.day - timedelta(days=back)).isoformat()):
                return found
        return {}

    def move(self, chart: str, i: str) -> int | None:
        """Places gained in seven days; 0 is no change, None is nothing to compare with."""
        old = self._before(WEEK).get(chart, {}) if chart in LEVEL else {}
        now = {r[1]["id"]: n for n, r in self.charts[chart]}
        if i not in old or i not in now:
            return None
        # Only products on both days count, or every new entry would push the rest down on paper.
        both = [x for x in now if x in old and self._shop(chart, x) == self._shop(chart, i)]
        return sum(old[x] < old[i] for x in both) - sum(now[x] < now[i] for x in both)

    def _shop(self, chart: str, i: str) -> str:
        return collect.store_country(self.by_id[i]["stores"]["ios"]) if chart == "apps/iphone" else ""

    def entered(self, chart: str, i: str) -> bool:
        """On a level chart now, but not seven days ago, when the chart already existed."""
        old = self._before(WEEK).get(chart, {}) if chart in LEVEL else {}
        return bool(old) and i not in old and self.by_id[i]["addedAt"] < (self.day - timedelta(days=WEEK + 3)).isoformat()

    def since(self, chart: str, i: str) -> str | None:
        """First stored day of an unbroken stay that reaches the newest stored day.

        None when the stay is as old as our record of the chart: then we do not know when it began.
        """
        days = sorted(d for d in self.history if self.history[d].get(chart))
        first = None
        for d in reversed(days):
            if i not in self.history[d][chart]:
                return first
            first = d
        return None

    def peak(self, i: str) -> tuple[int, date] | None:
        """Best world rank among the source's own readings, once there are two weeks of them."""
        points = self.series["tranco"].get(i, [])
        return min((v, d) for d, v in points) if len(points) >= 14 else None

    def events(self, days: int = WEEK, until: date | None = None) -> list[dict]:
        """What changed, the weightiest first: new No. 1, Korean band step, Google Play step, entered a chart, listed."""
        end = until or self.day
        start = end - timedelta(days=days - 1)
        opened = min(self.history, default=end.isoformat())
        found: list[dict] = []
        stored = sorted(self.history)
        for before, d in zip(stored, stored[1:]):
            if not start.isoformat() <= d <= end.isoformat():
                continue
            for chart in ("sites", "sites/world", "apps"):
                old, new = self.history[before].get(chart, {}), self.history[d].get(chart, {})
                if not old:
                    continue  # a chart that was not there yet has no newcomers
                for i, place in new.items():
                    s = self.by_id.get(i)
                    if s and i not in old and s["addedAt"] < before:
                        found.append({"on": d, "kind": "entered", "chart": chart, "id": i, "weight": 3 if chart == "sites" else 2})
                    elif s and place == 1 and old.get(i, 1) != 1 and list(new.values()).count(1) == 1:
                        found.append({"on": d, "kind": "first", "chart": chart, "id": i, "weight": 5})
            old, new = self.history[before].get("sites/korea", {}), self.history[d].get("sites/korea", {})
            found += [{"on": d, "kind": "band", "id": i, "a": old[i], "b": b, "weight": 4} for i, b in new.items() if i in self.by_id and i in old and b < old[i]]
        for i, points in self.series["play_installs"].items():
            for (d0, a), (d1, b) in zip(points, points[1:]):
                if i in self.by_id and start <= d1 <= end and (d1 - d0).days <= 3 and bucket(b) > bucket(a):
                    found.append({"on": d1.isoformat(), "kind": "play", "id": i, "a": bucket(a), "b": bucket(b), "weight": 4})
        found += [{"on": s["addedAt"], "kind": "listed", "id": s["id"], "weight": 1} for s in self.services
                  if start.isoformat() <= s["addedAt"] <= end.isoformat() and s["addedAt"] > opened]
        seen: set[str] = set()
        out = []
        for e in sorted(found, key=lambda e: (e["weight"], e["on"], e["id"]), reverse=True):
            if e["id"] not in seen:  # one line per product
                seen.add(e["id"])
                out.append(e)
        return out

    def week_climbers(self, limit: int = 3) -> list[dict]:
        """World rank now against seven days ago, from readings, for weeks with little other news."""
        rows = []
        for s in self.web:
            points = self.series["tranco"].get(s["id"], [])
            p = self.places[s["id"]].get("tranco")
            if not p or p.value > rank.TRANCO_LIMIT:
                continue
            old = [v for d, v in points if WEEK <= (points[-1][0] - d).days <= WEEK + 2]
            if old and old[-1] / p.value >= WEEK_CLIMB:
                rows.append({"on": points[-1][0].isoformat(), "kind": "climb", "id": s["id"], "a": old[-1], "b": p.value})
        return sorted(rows, key=lambda r: (-(r["a"] / r["b"]), r["id"]))[:limit]


def main() -> int:
    d = Data(core.load())
    places = d.history
    places[d.day.isoformat()] = d.snapshot()
    save_places(places)
    print(d.day, {c: len(v) for c, v in places[d.day.isoformat()].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Who is on which chart, and in what order. Reads the daily readings; knows nothing about pages."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

NEW_DAYS = 90
WINDOW = 28            # Tranco averages 30 days, so a shorter window hides real climbs
CLIMB = 1.5            # stable sites move about 0.88 to 1.12 times in 28 days
TRANCO_LIMIT = 1_000_000
CRUX_RISING_LIMIT = 100_000   # entry at the 500K bucket can be a handful of visits
CRUX_END = {"crux_kr": 500_000, "crux_global": 1_000_000}  # where each list stops
STALE = 14             # a daily rank older than this is not "now"
CRUX_STALE = 95        # a list is dated the 1st and replaced about 75 days later; the rest is room for a late mirror
APP_STALE = 7
APP_MIN, APP_GAIN, APP_DAYS = 1_000, 300, 7
RATING_MIN, RATING_GAIN = 50, 3   # the same two questions, asked of ratings in one country's App Store
MIN_ROWS = 5
RISING = ("crux_kr", "tranco", "crux_global")   # a site is listed once, under the first list on which it rose

Rows = dict[tuple[str, str, str], int]
Series = dict[str, dict[str, list[tuple[date, int]]]]


@dataclass(frozen=True)
class Place:
    """One reading of a site's rank: `exact` is a position, otherwise "within the top N"."""
    metric: str
    value: int
    before: int | None = None   # None with entered=True: was not on the list
    entered: bool = False
    on: date | None = None

    @property
    def exact(self) -> bool:
        return self.metric == "tranco"

    @property
    def climb(self) -> float:
        """How many times better than before. For a newcomer, a floor: it was at best just past the end of the list."""
        old = self.before if self.before else CRUX_END.get(self.metric, TRANCO_LIMIT) if self.entered else self.value
        return old / self.value


def series(rows: Rows) -> Series:
    out: Series = defaultdict(lambda: defaultdict(list))
    for (day, i, metric), value in sorted(rows.items()):
        out[metric][i].append((date.fromisoformat(day), value))
    return out


def tranco(points: list[tuple[date, int]], today: date) -> Place | None:
    if not points or (today - points[-1][0]).days > STALE:
        return None
    on, value = points[-1]
    then = on - timedelta(days=WINDOW)
    old = [v for d, v in points if then - timedelta(days=7) <= d <= then]
    return Place("tranco", value, old[-1] if old else None, not old and points[0][0] > then, on)


def crux(metric: str, i: str, data: Series, today: date) -> Place | None:
    """`_all` marks the months that were really looked up, so a gap in our data is never read as an entry."""
    months = [d for d, _ in data[metric].get("_all", [])]
    if not months or (today - months[-1]).days > CRUX_STALE:
        return None
    mine = dict(data[metric].get(i, []))
    now = mine.get(months[-1])
    if now is None:
        return None
    if len(months) < 2:
        return Place(metric, now, on=months[-1])
    old, marks = mine.get(months[-2]), [v for _, v in data[metric]["_all"]]
    # Two months looked up for different products cannot say who is new: one of the two files may have failed.
    return Place(metric, now, old, old is None and marks[-1] == marks[-2], months[-1])


def places(i: str, data: Series, today: date) -> dict[str, Place]:
    found = {"tranco": tranco(data["tranco"].get(i, []), today), "crux_kr": crux("crux_kr", i, data, today), "crux_global": crux("crux_global", i, data, today)}
    if found["tranco"]:  # one world rank per site, or two charts would show two numbers for the same thing
        found["crux_global"] = None
    return {k: v for k, v in found.items() if v}


def rising(found: dict[str, Place]) -> Place | None:
    """The climb that passes its own list's rule. Ranks on different lists cannot be compared, so the Korean one simply comes first."""
    ok = [p for p in found.values()
          if (p.metric == "tranco" and p.value <= TRANCO_LIMIT and p.climb >= (1 if p.entered else CLIMB))
          or (p.metric != "tranco" and p.value <= CRUX_RISING_LIMIT and p.climb > 1)]
    return min(ok, key=lambda p: RISING.index(p.metric), default=None)


def born(service: dict, art: dict) -> date | None:
    """Earliest known release. A month alone counts from its first day, so nothing is called newer than it is."""
    days = [str(x) for x in (service.get("launched"), art.get("iosReleased"), art.get("playReleased")) if x]
    return min((date.fromisoformat(f"{x}-01"[:10]) for x in days), default=None)


def is_new(service: dict, art: dict, today: date) -> bool:
    b = born(service, art)
    return b is not None and (today - b).days <= NEW_DAYS


def gain(points: list[tuple[date, int]], today: date) -> tuple[int, int] | None:
    """(installs added, days between readings) over about a week, or None when there are no two readings to compare."""
    if not points or (today - points[-1][0]).days > APP_STALE:
        return None
    on, value = points[-1]
    old = [(d, v) for d, v in points if APP_DAYS <= (on - d).days <= APP_DAYS + 3]
    if not old or value < old[-1][1]:
        return None
    return value - old[-1][1], (on - old[-1][0]).days


def pace(value: int, released: str | None, on: date, least: int = APP_MIN, digits: int | None = None) -> float | None:
    """Average installs (or ratings) a day since release: honest before a week of readings exists, and never called a rise."""
    days = (on - date.fromisoformat(released)).days if released else 0
    return round(value / days, digits) if days >= 14 and value >= least else None


def numbered(rows: list[tuple]) -> list[tuple[int, tuple]]:
    """Competition ranking on the first item: equal readings share a place."""
    out: list[tuple[int, tuple]] = []
    for n, r in enumerate(rows, 1):
        out.append((out[-1][0] if out and out[-1][1][0] == r[0] else n, r))
    return out

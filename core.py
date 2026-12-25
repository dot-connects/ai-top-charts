"""Rules that decide what may be published and how it is ordered. No design here."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

DATA = Path(__file__).parent / "data" / "services.json"

# Each of these proves "at least N people/visits/installs". Page views, ratings and money do not.
SIZE = ("cumulative_visitors", "cumulative_users", "members", "daily_peak",
        "monthly_active", "downloads", "play_installs_floor", "copies_sold", "plays")
METRICS = SIZE + ("visits", "package_downloads", "pageviews", "ios_ratings", "revenue_krw", "revenue_usd", "hn_points")
TRUST_ORDER = {"store": 0, "press": 1, "maker": 2, "retold": 3}
TIERS = (1_000_000, 100_000, 10_000, 1_000, 0)
CATEGORIES = ("지도·생활", "쉼·놀이", "게임", "운세", "도구", "정보", "기타")
USES = ("web", "android", "iphone", "pc")
SPANS = ("day", "week", "month", "longer")
THEMES = ("map", "space", "career", "quick", "toy", "game", "habit", "tool")
MAKERS = ("other", "developer")
PEOPLE = ("cumulative_visitors", "cumulative_users", "members", "daily_peak", "monthly_active")
CHANNELS = ("text", "video", "community", "people", "moment")
ASOF = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")


def korean_number(value: float) -> str:
    """2460000 -> 246만, 125000 -> 12만 5천, 32179 -> 3만 2,179. Never rounds."""
    n = int(value)
    if n < 10_000:
        return f"{n:,}"
    eok, rest = divmod(n, 100_000_000)
    man, low = divmod(rest, 10_000)
    parts = [f"{eok:,}억"] if eok else []
    if man:
        parts.append(f"{man:,}만")
    if low:
        parts.append(f"{low // 1000}천" if low % 1000 == 0 else f"{low:,}")
    return " ".join(parts)


def english_number(value: float) -> str:
    """2460000 -> 2.46M, 125000 -> 125K, 32179 -> 32,179. Shortens only when exact."""
    n = int(value)
    for size, letter, digits in ((1_000_000_000, "B", 3), (1_000_000, "M", 3), (1_000, "K", 1)):
        if n >= max(size, 10_000):
            if n * 10**digits % size == 0:
                return f"{n / size:.{digits}f}".rstrip("0").rstrip(".") + letter
            break
    return f"{n:,}"


def floor_of(value: float) -> int:
    return next(floor for floor in TIERS if value >= floor)


def headline(service: dict) -> dict | None:
    """The figure that proves the largest minimum size.

    When two sources disagree about the same metric for the same month, only the smaller counts.
    Figures with a different `scope` (say Android and iOS) measure different things, so they do not disagree.
    Within one size group a count of people beats a count of plays or downloads.
    Retold figures are used only if nothing better exists.
    """
    figures = [f for f in service["figures"] if f["metric"] in SIZE]
    figures = [f for f in figures if f["trust"] != "retold"] or figures
    lowest: dict[tuple[str, str, str], dict] = {}
    for f in figures:
        month = f["asOf"] if f["metric"] == "play_installs_floor" else f["asOf"][:7]  # a new install bucket is growth
        key = (f["metric"], month, f.get("scope") or f.get("label") or "")
        if key not in lowest or f["value"] < lowest[key]["value"]:
            lowest[key] = f
    return max(lowest.values(), key=lambda f: (floor_of(f["value"]), f["metric"] in PEOPLE, f["value"], -TRUST_ORDER[f["trust"]]), default=None)


def people(service: dict) -> int:
    """Smallest proven count of people (never plays, installs or second-hand figures); 0 when unknown."""
    counted = [f for f in service["figures"] if f["metric"] in PEOPLE and f["trust"] != "retold"]
    top = headline({"figures": counted})
    return int(top["value"]) if top else 0


TOOL_FAMILY = {"Claude Code": "Claude", "Claude Opus": "Claude", "Gemini 2.5 Pro": "Gemini", "Gemini CLI": "Gemini",
               "Google AI Studio": "Gemini", "Claude 3.7 Sonnet": "Claude", "GPT-4": "ChatGPT", "GPT": "ChatGPT", "ChatGPT Images": "ChatGPT"}


def tools(service: dict) -> list[str]:
    return list(dict.fromkeys(TOOL_FAMILY.get(name, name) for name in service.get("aiTools") or []))


def tier(service: dict) -> int | None:
    top = headline(service)
    return floor_of(top["value"]) if top else None


def board(services: list[dict], metrics: tuple[str, ...]) -> list[tuple[int, dict, dict]]:
    """(place, service, figure) for services sharing a metric. Ties share a place."""
    rows = []
    for s in services:
        usable = [f for f in s["figures"] if f["metric"] in metrics and f["trust"] != "retold"]
        if usable:
            best = headline({"figures": usable})
            if best is None:  # revenue: the same rule, the smaller of two amounts for one month
                lowest: dict[tuple[str, str], dict] = {}
                for f in sorted(usable, key=lambda f: f["value"], reverse=True):
                    lowest[f["asOf"][:7], f.get("label") or ""] = f
                best = max(lowest.values(), key=lambda f: f["value"])
            rows.append((s, best))
    rows.sort(key=lambda r: -r[1]["value"])
    out: list[tuple[int, dict, dict]] = []
    for i, (s, f) in enumerate(rows):
        place = out[-1][0] if out and out[-1][2]["value"] == f["value"] else i + 1
        out.append((place, s, f))
    return out


def is_url(value: object) -> bool:
    return isinstance(value, str) and urlparse(value).scheme in ("http", "https") and bool(urlparse(value).netloc)


def is_date(value: object) -> bool:
    """YYYY-MM or YYYY-MM-DD, and a day that exists."""
    try:
        return bool(ASOF.match(str(value)) and date.fromisoformat(f"{value}-01"[:10]))
    except ValueError:
        return False


def problems(services: list[dict], today: date) -> list[str]:
    """Everything that must stop a build. An empty list means publishable."""
    bad: list[str] = []
    seen: set[str] = set()
    for s in services:
        who = s.get("id", "?")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", who):
            bad.append(f"{who}: id is not kebab-case ascii")
        if who in seen:
            bad.append(f"{who}: duplicate id")
        seen.add(who)
        for key in ("name", "oneLiner"):
            if not str(s.get(key) or "").strip():
                bad.append(f"{who}: {key} is empty")
        if any(u not in USES for u in s.get("use") or []):
            bad.append(f"{who}: unknown use {s['use']}")
        if s.get("category") not in CATEGORIES:
            bad.append(f"{who}: unknown category {s.get('category')}")
        if s.get("closed") is not None and not is_date(s["closed"]):
            bad.append(f"{who}: closed must be YYYY-MM or YYYY-MM-DD")
        if s.get("launched") is not None and not (is_date(s["launched"]) and s["launched"] <= today.isoformat()[:len(s["launched"])]):
            bad.append(f"{who}: launched must be a past YYYY-MM or YYYY-MM-DD")
        if s.get("kind") not in ("web", "app", "game"):
            bad.append(f"{who}: unknown kind {s.get('kind')}")
        if len(str(s.get("addedAt"))) != 10 or not is_date(s["addedAt"]):
            bad.append(f"{who}: addedAt must be YYYY-MM-DD")
        if not isinstance(s.get("figures"), list):
            bad.append(f"{who}: figures must be a list")
        if s.get("url") is not None and not is_url(s["url"]):
            bad.append(f"{who}: bad url")
        if s.get("buildSpan") is not None and (s["buildSpan"] not in SPANS or not s.get("buildTime")):
            bad.append(f"{who}: buildSpan needs a known value and a buildTime")
        if any(c not in CHANNELS for c in s.get("spreadVia") or []) or (s.get("spreadVia") and not s.get("spread")):
            bad.append(f"{who}: spreadVia needs known values and a spread sentence")
        for x in s.get("links") or []:
            if not is_url(x.get("url")) or not x.get("title"):
                bad.append(f"{who}: further reading needs a title and a link")
        if any(not x.get("h") or not x.get("p") for x in (s.get("detail") or []) + (s.get("detailEn") or [])):
            bad.append(f"{who}: detail needs a heading and a paragraph")
        if s.get("theme") is not None and s["theme"] not in THEMES:
            bad.append(f"{who}: unknown theme {s['theme']}")
        if s.get("makerType") is not None and (s["makerType"] not in MAKERS or not s.get("makerNote")):
            bad.append(f"{who}: makerType needs a known value and a makerNote")
        for store, host in (("ios", "apps.apple.com"), ("play", "play.google.com"), ("steam", "store.steampowered.com")):
            link = (s.get("stores") or {}).get(store)
            if link is not None and not (is_url(link) and urlparse(link).scheme == "https" and urlparse(link).netloc == host):
                bad.append(f"{who}: {store} link is not on {host}")
        evidence = s.get("aiEvidence") or {}
        if evidence.get("level") not in ("full", "assisted") or not is_url(evidence.get("url")):
            bad.append(f"{who}: no source for the AI-made claim")
        for f in s.get("figures", []):
            tag = f"{who}/{f.get('metric')}"
            if f.get("metric") not in METRICS:
                bad.append(f"{tag}: unknown metric")
            if isinstance(f.get("value"), bool) or not isinstance(f.get("value"), (int, float)) or f["value"] <= 0:
                bad.append(f"{tag}: value must be a positive number")
            if f.get("trust") not in TRUST_ORDER:
                bad.append(f"{tag}: unknown trust")
            if not is_url(f.get("sourceUrl")) or not f.get("sourceName"):
                bad.append(f"{tag}: no source")
            as_of = str(f.get("asOf"))
            if not is_date(as_of):
                bad.append(f"{tag}: asOf must be YYYY-MM or YYYY-MM-DD")
            elif as_of > today.isoformat()[:len(as_of)]:
                bad.append(f"{tag}: asOf is in the future")
    return bad


def load() -> list[dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))

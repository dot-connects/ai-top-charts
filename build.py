"""Build the static site into docs/, which the workflow publishes and git ignores. Usage: python build.py"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from pathlib import Path

import core
import indexnow
import rank
from charts import GROUPS, LEVEL, Data, today
from collect import store_country
from words import T, UNIT

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
SITE = "https://topcharts.dotconnects.kr/"
REPO = "https://github.com/dot-connects/ai-top-charts"
LANGS = ("ko", "en")
FONTS = ("https://cdn.jsdelivr.net/gh/wanteddev/wanted-sans@v1.0.3/packages/wanted-sans/fonts/webfonts/variable/split/WantedSansVariable.min.css",
         "https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@700&text=0123456789%2C.%23%2BKMBTop%20&display=swap")
THUMBS = ROOT / "static" / "thumbs"
WITH_MIN, GROUP_MIN, LISTED_MIN = 5, 8, 3
MOVED = {"sites/info": "sites/life", "sites/more": "sites", "apps/more": "apps", "sites": "sites"}  # category pages that were merged away
esc = html.escape


# section -> what is asked -> region -> the page that answers it. An empty list still has its page, so the Korea and world buttons never go away.
VIEWS = {"sites": {"top": {"korea": "sites/korea", "world": "sites/world"}, "up": {"korea": "sites/rising", "world": "sites/rising-world"}, "new": {"korea": "sites/new", "world": "sites/new-world"}},
         "apps": {"top": {"korea": "apps/korea", "world": "apps"}, "up": {"korea": "apps/rising-korea", "world": "apps/rising"}, "new": {"korea": "apps/new-korea", "world": "apps/new"}},
         "content": {"top": {"korea": "content/korea", "world": "content"}, "new": {"korea": "content/new/korea", "world": "content/new"}}}


def front(section: str, lang: str) -> str:
    """The page a section opens on: readers of Korean start with Korea."""
    return "sites/korea" if section == "sites" and lang == "ko" else "sites/world" if section == "sites" else section


class Page:
    """One output page: knows its language and depth so every link stays relative."""

    def __init__(self, lang: str, path: str) -> None:
        self.lang, self.path, self.t = lang, path, T[lang]
        self.full = ("en/" if lang == "en" else "") + path
        self.up = "../" * self.full.count("/")

    def link(self, path: str = "") -> str:
        return (self.up + ("en/" if self.lang == "en" else "") + path) or "./"

    def asset(self, path: str) -> str:
        return self.up + path


class Site(Data):
    """The charts, plus what only pages need."""

    def __init__(self, services: list[dict]) -> None:
        super().__init__(services)
        self.content: list[dict] = json.loads((ROOT / "data" / "content.json").read_text(encoding="utf-8"))
        if wrong := [c["id"] for c in self.content if not (core.is_url(c["url"]) and core.is_url(c["evidence"]["url"]))]:
            raise SystemExit(f"content without a proper link: {wrong}")
        file = ROOT / "data" / "youtube.json"
        read = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        self.read_on = date.fromisoformat(read["on"]) if read and (self.day - date.fromisoformat(read["on"])).days <= 1 else None
        self.figures: dict[str, dict] = read["items"] if self.read_on else {}
        self.content = [c for c in self.content if not self.figures.get(c["id"], {}).get("gone")]
        since = (self.day - timedelta(days=RECENT)).isoformat()
        self.recent = sorted((c for c in self.content if self.figures.get(c["id"], {}).get("on", "") >= since), key=lambda c: -(self.figures[c["id"]].get("views") or 0))
        if len(self.recent) < RECENT_MIN:
            self.recent = []
        changed = self.events()
        self.listed = [e for e in changed if e["kind"] == "listed"]
        self.news = [e for e in changed if e["kind"] != "listed"][:3]
        self.climbers = self.week_climbers(3) if len(self.news) < 3 else []
        count = Counter(x for s in self.services for x in core.tools(s))
        self.tools = [name for name, n in count.most_common() if n >= WITH_MIN]
        self.stored, self.charts = self.charts, self.pages()

    def pages(self) -> dict[str, list]:
        """The lists as visitors see them, one per question and region. What is stored each day stays as it was."""
        c, past = self.charts, self.series["crux_kr"]
        first = {i for i, points in past.items() if i != "_all" and past.get("_all") and [on for on, _ in points] == [past["_all"][-1][0]]}
        part = lambda key, keep: rank.numbered([r for _, r in c[key] if keep(r)])  # noqa: E731
        # A builder's address is weaker proof than a maker's word, and half of such sites are gone a month later.
        waits = lambda r: r[1]["aiEvidence"].get("label") and r[1]["id"] in first and r[2].value > 100_000  # noqa: E731
        kr = lambda r: store_country(r[1]["stores"]["ios"]) == "kr"  # noqa: E731
        climbing, korea = self.korean_climb([r for _, r in c["apps/iphone"] if kr(r)])
        self.paced = {k for k, real in (("apps/rising", self.gains), ("apps/rising-korea", climbing)) if not real}   # an average under its own name
        return {"sites/korea": part("sites/korea", lambda r: not waits(r)), "sites/world": c["sites/world"],
                "sites/rising": part("sites", lambda r: r[2].metric == "crux_kr"), "sites/rising-world": part("sites", lambda r: r[2].metric == "tranco"),
                "sites/new": part("sites/korea", lambda r: r[1]["id"] in first), "sites/new-world": part("sites/world", lambda r: r[2].entered),
                "apps": c["apps"], "apps/rising": c["apps/rising"], "apps/new": c["apps/new"],
                "apps/rising-korea": korea, "apps/new-korea": part("apps/iphone", lambda r: kr(r) and self.fresh(r[1])),
                "apps/korea": part("apps/iphone", kr), "apps/iphone": c["apps/iphone"]}

    def korean_climb(self, rows: list[tuple]) -> tuple[bool, list]:
        """Google Play has no Korean number, so Korea is asked by App Store ratings: the 7-day gain, or the daily average until five apps have one."""
        weekly, daily = [], []
        for _, s, value in rows:
            points = self.series["ios_ratings"][s["id"]]
            if (g := rank.gain(points, self.day)) and value >= rank.RATING_MIN and g[0] >= rank.RATING_GAIN:
                weekly.append((-g[0], s, g))
            if n := rank.pace(value, self.art.get(s["id"], {}).get("iosReleased"), points[-1][0], rank.RATING_MIN, 1):
                daily.append((-n, s, n))
        real = len(weekly) >= rank.MIN_ROWS
        return real, rank.numbered(sorted(weekly if real else daily, key=lambda r: (r[0], r[1]["id"])))

    def group(self, section: str, key: str) -> list[dict]:
        side = self.web if section == "sites" else [s for s in self.services if "android" in s["use"] or "iphone" in s["use"]]
        return [s for s in side if s["category"] in GROUPS[key]]

    def groups(self, section: str) -> list[str]:
        return [k for k in GROUPS if len(self.group(section, k)) >= GROUP_MIN]

    @staticmethod
    def safe(s: dict) -> bool:
        """Fit for a front shelf or the random button: no failed link on record."""
        return (s.get("urlStatus") or 200) < 400


# ---------- text ----------

def pick(s: dict, key: str, lang: str) -> str:
    return str((s.get(key + "En") if lang == "en" else s.get(key)) or s.get(key) or "")


def number(value: float, lang: str) -> str:
    return core.korean_number(value) if lang == "ko" else core.english_number(value)


def floor(value: int, lang: str) -> str:
    """Two leading digits, rounded down: the store's finer count is undocumented, so do not print it as exact."""
    step = 10 ** max(len(str(value)) - 2, 0)
    return number(value // step * step, lang)


def brief(value: int, lang: str) -> str:
    """Three leading digits, rounded down, the way YouTube itself prints large counts."""
    step = 10 ** max(len(str(value)) - 3, 0)
    return number(value // step * step, lang)


def month(as_of: str, lang: str) -> str:
    y, m = as_of[:7].split("-")
    return f"{y}년 {int(m)}월" if lang == "ko" else f"{date(int(y), int(m), 1):%b} {y}"


def month_only(d: date, lang: str) -> str:
    return f"{d.month}월" if lang == "ko" else f"{d:%b}"


def day(d: date | str, lang: str) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d.month}월 {d.day}일" if lang == "ko" else f"{d.day} {d:%b}"


def amount(f: dict, lang: str) -> str:
    n = number(f["value"], lang)
    if f["metric"] == "revenue_krw":
        return f"{n}원" if lang == "ko" else f"₩{n}"
    if f["metric"] == "revenue_usd":
        return f"{n}달러" if lang == "ko" else f"${n}"
    return n + "+" if f["metric"] == "play_installs_floor" else n + UNIT[lang][f["metric"]][1]


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# ---------- pieces ----------

UP, DOWN = '<i class="up" aria-hidden="true">▲</i>', '<i class="down" aria-hidden="true">▼</i>'


def within(value: int) -> int:
    """A rank rounded up to two leading digits, so that "within N" is always true: 148,875 -> 150,000."""
    step = 10 ** max(len(str(value)) - 2, 0)
    return -(-value // step) * step


def position(p: rank.Place, t: dict, lang: str, rough: bool = True) -> str:
    """Lists print an exact rank rounded up, as a band; the product page prints it as it is."""
    n = number(within(p.value) if p.exact else p.value, lang) if rough or not p.exact else f"{p.value:,}"
    return f'<span class="where">{t["where"][p.metric]}</span> <b>{t["exact" if p.exact and not rough else "bucket"].format(n=n)}</b>'


def moved(p: rank.Place, t: dict, lang: str, rough: bool = True) -> str:
    """The reading a month ago, only when it differs enough to say something."""
    kind = "tranco" if p.exact else "crux"
    then = "" if p.exact or not p.on else month_only(p.on.replace(day=1) - timedelta(days=1), lang)  # lists come late: "last month" would name the wrong one
    if p.entered:
        return UP + t["entered"][kind].format(m=then)
    if p.before is None or 0.9 < p.climb < 1.1 or (rough and p.exact and within(p.before) == within(p.value)):
        return ""
    if p.exact:
        was = t["was"]["rough"].format(n=number(within(p.before), lang)) if rough else t["was"]["tranco"].format(n=f"{p.before:,}")
    else:
        was = t["was"]["crux"].format(m=then, n=number(p.before, lang))
    return (UP if p.climb > 1 else DOWN) + was


def stat(key: str, r: tuple, d: Site, p: Page, rough: bool = True) -> tuple[str, str]:
    """(main reading, line under it) for one row of one chart."""
    t, v = p.t, r[2]
    if isinstance(v, rank.Place):
        return position(v, t, p.lang, rough), moved(v, t, p.lang, rough)
    if key in ("apps/iphone", "apps/korea", "apps/new-korea"):
        return f'<b>{t["ratings"].format(n=number(v, p.lang))}</b> <span class="where">{t["ratingslabel"]}</span>', ""
    if key == "apps/rising-korea":
        if key in d.paced:
            return f'<b>{t["ratingpace"].format(n=v)}</b>', t["ratingpacelabel"]
        return f'{UP}<b>{t["ratinggained"].format(n=number(v[0], p.lang))}</b>', t["gainedlabel"].format(d=v[1])
    if key == "apps/rising" and d.gains:
        return f'{UP}<b>{t["gained"].format(n=number(v[0], p.lang))}</b>', t["gainedlabel"].format(d=v[1])
    if key == "apps/rising":
        return f'<b>{t["pace"].format(n=floor(v, p.lang))}</b>', t["pacelabel"]
    return f'<b>{t["installs"].format(n=floor(v, p.lang))}</b> <span class="where">{t["installslabel"]}</span>', ""


def move_mark(key: str, i: str, d: Site, p: Page) -> str:
    if key in LEVEL and d.entered(key, i):
        return f'<span class="move up">{p.t["entry"]}</span>'
    n = d.move(key, i) if key in LEVEL else None
    if not n:
        return ""
    side = "up" if n > 0 else "down"
    return f'<span class="move {side}"><span aria-hidden="true">{"▲" if n > 0 else "▼"}{abs(n)}</span><span class="vh">{p.t["move" + side].format(n=abs(n), s="" if abs(n) == 1 else "s")}</span></span>'


def out(url: str, text: str, p: Page, cls: str = "go", extra: str = "", name: str = "") -> str:
    label = f' aria-label="{esc(name)} {esc(text)} ({p.t["newtab"]})"' if name else ""
    return f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener"{extra}{label}>{text}</a>'


def target(s: dict, app: bool) -> tuple[str, str]:
    """Where the button goes. For apps the page script swaps in the App Store on Apple devices."""
    st = s.get("stores") or {}
    if app and (st.get("play") or st.get("ios")):
        first = st.get("play") or st["ios"]
        return first, f' data-ios="{esc(st["ios"])}"' if st.get("play") and st.get("ios") else ""
    return s.get("url") or st.get("steam") or st.get("play") or st.get("ios") or "", ""


def small(icon: str) -> str:
    """The stores serve the same icon at list size, five times lighter."""
    if "play-lh.googleusercontent.com" in icon:
        return icon.split("=")[0] + "=s192"
    return re.sub(r"/\d+x\d+bb\.", "/192x192bb.", icon)


def picture(s: dict, d: Site, p: Page, eager: bool = False) -> str:
    """The maker's own picture, or the name tile the pipeline drew. Never a store's icon: the stores allow their artwork only on a page about that one app."""
    own = f'{s["id"]}.{p.lang}.webp'   # a name tile drawn in this page's language, where the product has one
    file = own if (THUMBS / own).exists() else f'{s["id"]}.webp'
    return f'<img class="shot" src="{p.asset("thumbs/" + file)}" alt="" width="640" height="360"{"" if eager else ' loading="lazy"'}>'


STORE_ART = True   # Apple allows its icon and screenshots only beside its own App Store badge, so they show only on a page that carries badge()
BADGE = {"ko": (130, "appstore-ko.svg"), "en": (120, "appstore-en.svg")}   # Apple's own files, unchanged; width at 40 px high


def store_icon(s: dict, d: Site) -> str:
    """Only for the product's own page."""
    icon = STORE_ART and (s.get("stores") or {}).get("ios") and d.art.get(s["id"], {}).get("icon")
    return f'<img class="icon" src="{esc(small(icon))}" alt="" width="96" height="96">' if icon else ""


def badge(link: str, name: str, p: Page) -> str:
    """Apple's badge, straight to the App Store on every device. One per page. Class go, so the page script counts the open."""
    w, file = BADGE[p.lang]
    return (f'<a class="go badge" href="{esc(link)}" target="_blank" rel="noopener" aria-label="{esc(name)} {p.t["store"]["ios"]} ({p.t["newtab"]})">'
            f'<img src="{p.asset(file)}" alt="" width="{w}" height="40"></a>')


def group_of(s: dict) -> str:
    return next(k for k, v in GROUPS.items() if s["category"] in v)


def age(s: dict, p: Page) -> str:
    """The marks a visitor should see before opening: only for people of 18 or over, or made by fans of someone else's work."""
    words = [p.t["age"]] * bool(s.get("adult")) + [pick(s, "tag", p.lang)] * bool(s.get("tag"))
    return "".join(f' <span class="tag age">{esc(x)}</span>' for x in words)


def row(key: str, place: int | None, r: tuple, d: Site, p: Page, eager: bool = False, mixed: bool = True, tied: bool = False) -> str:
    """`mixed` lists hold every category, so each row says which one it is."""
    s, app = r[1], key.startswith("apps")
    name, (main, sub) = pick(s, "name", p.lang), stat(key, r, d, p)
    url, extra = target(s, app)
    tag = f' <span class="tag">{p.t["new"]}</span>' if d.fresh(s) and not key.endswith("new") else ""
    tag += age(s, p)
    tag += f' <span class="kind">{p.t["groups"][group_of(s)]}</span>' if mixed else ""
    entry = d.since(key, s["id"])
    seen = f' data-in="{entry}"' if entry else ""
    return (f'<li class="row{" app" if app else ""}" data-id="{s["id"]}"{seen}>{f"<span class=place>{place}{f"<small>{p.t["tie"]}</small>" if tied else ""}</span>" if place else ""}{move_mark(key, s["id"], d, p) if place else ""}'
            f'<a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"{extra}>{picture(s, d, p, eager)}</a>'
            f'<div class="text"><h3><a href="{p.link("s/" + s["id"] + "/")}">{esc(name)}</a></h3>{tag}<p class="what">{esc(pick(s, "oneLiner", p.lang))}</p></div>'
            f'<p class="stat"><span class="main">{main}</span>{f"<span class=sub>{sub}</span>" if sub else ""}</p>'
            f'{out(url, p.t["get" if app else "open"], p, extra=extra, name=name)}</li>')


def shop(s: dict, p: Page) -> str:
    code = store_country(s["stores"]["ios"])
    return p.t["stars"].format(c=p.t["shops"].get(code, code.upper()))


def rows(key: str, d: Site, p: Page, limit: int | None = None) -> str:
    items = d.charts[key]
    if key == "apps/iphone":  # stores differ in size, so each has its own order; the reader's store comes first
        items = sorted(items, key=lambda x: (store_country(x[1][1]["stores"]["ios"]) != ("kr" if p.lang == "ko" else "us"), -d.shops[store_country(x[1][1]["stores"]["ios"])]))
    head, body = None, ""
    shared = Counter(place for place, _ in items) if key != "apps/iphone" else {}
    for n, (place, r) in enumerate(items[:limit]):
        title = shop(r[1], p) if key == "apps/iphone" else None
        if title != head:
            head = title
            body += f'<li class="band">{title}</li>'
        body += row(key, place, r, d, p, eager=n < 5, tied=shared.get(place, 0) > 1)
    return f'<ol class="chart" data-chart="{key}" data-title="{esc(heading(key, d, p)[0])}">{body}</ol>'


ALIASES = ["AI Top Charts", "AI 톱차트", "AI톱차트", "topcharts.dotconnects.kr"]      # other names a search engine may match to the home page
KOREAN_TOOLS = {"Claude": "클로드", "Codex": "코덱스", "Cursor": "커서", "ChatGPT": "챗GPT 챗지피티", "Gemini": "제미나이", "Lovable": "러버블", "Suno": "수노"}


def terms(s: dict) -> str:
    """Everything a search may match, in both languages."""
    kinds_ = [T[x]["groups"][group_of(s)] for x in LANGS]
    tools = [KOREAN_TOOLS[x] for x in core.tools(s) if x in KOREAN_TOOLS]
    return " ".join([s["name"], s["name"].replace(" ", ""), s.get("nameEn") or "", *(s.get("aka") or []), *tools, s["oneLiner"], s.get("oneLinerEn") or "", *(s.get("aiTools") or []), s.get("maker") or "", *kinds_]).lower()


def grid(group: list[dict], d: Site, p: Page, app: bool = False, find: bool = False) -> str:
    cells = ""
    for s in group:
        url, extra = target(s, app)
        name = pick(s, "name", p.lang)
        cells += (f'<li{f' data-k="{esc(terms(s))}" hidden' if find else ""}><a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"{extra}>{picture(s, d, p)}</a>'
                  f'<h3><a href="{p.link("s/" + s["id"] + "/")}">{esc(name)}</a>{age(s, p)}</h3><p class="what">{esc(pick(s, "oneLiner", p.lang))}</p>'
                  f'{out(url, p.t["get" if app else "open"], p, "go light", extra, name)}</li>')
    return f'<ul class="grid">{cells}</ul>'


def chips(items: Iterable[tuple[str, str, bool]], cls: str) -> str:
    return f'<div class="{cls}">' + "".join(f'<a href="{href}"{" aria-current=page" if on else ""}>{text}</a>' for href, text, on in items) + "</div>"


def ld(data: dict) -> str:
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>'


def shell(p: Page, d: Site, title: str, desc: str, body: str, *, nav: str = "", og: str = "og.png", data: Iterable[dict] = (), index: bool = True) -> str:
    t, other = p.t, "en" if p.lang == "ko" else "ko"
    alt = {"ko": SITE + p.path, "en": SITE + "en/" + p.path}
    links = "".join(f'<a href="{p.link(front(k, p.lang) + "/")}"{" aria-current=true" if nav == k else ""}>{t["nav"][k]}</a>' for k in ("sites", "apps", "content", "ideas"))
    switch = p.up + ("en/" if other == "en" else "") + p.path or "./"
    foot = [(p.link("with/"), t["withindex"]), (p.link("about/"), t["how"]), (p.link("privacy/"), t["privacy"]), (p.link("terms/"), t["terms"]),
            (f"{REPO}/issues/new?template=add.yml", t["add"]), (f"{REPO}/issues/new?template=fix.yml", t["fix"])]
    return f"""<!doctype html>
<html lang="{p.lang}" data-root="{p.up or "./"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">{"" if index else '<meta name="robots" content="noindex">'}
<link rel="canonical" href="{alt[p.lang]}"><link rel="alternate" hreflang="ko" href="{alt["ko"]}"><link rel="alternate" hreflang="en" href="{alt["en"]}"><link rel="alternate" hreflang="x-default" href="{alt["en"]}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{t["name"]}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{alt[p.lang]}"><meta property="og:image" content="{SITE}{og}"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ffffff"><meta name="naver-site-verification" content="2b6fc7afbe295e04f0424a00a39a04aba1798fb4"><link rel="icon" href="{p.asset("favicon.svg")}" type="image/svg+xml">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
{"".join(f'<link rel="stylesheet" href="{esc(f)}">' for f in FONTS)}<link rel="stylesheet" href="{p.asset("style.css")}">{"".join(map(ld, data))}</head><body>
<a class="skip" href="#main">{t["skip"]}</a>
<header class="top"><div class="wrap"><a class="brand" href="{p.link()}">{t["brand"]}</a><nav>{links}</nav><div class="tools"><a href="{p.link("search/")}" aria-label="{t["search"]}"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg></a><a href="{switch}" hreflang="{other}" lang="{other}" aria-label="{t["switchlabel"]}">{t["switch"]}</a></div></div></header>
<main class="wrap" id="main">{body}</main>
<footer><div class="wrap"><p>{t["updated"].format(day=day(d.day, p.lang))}</p><p>{"".join(f'<a href="{href}">{text}</a>' for href, text in foot)}</p></div></footer>
<script src="{p.asset("app.js")}" defer></script><script data-goatcounter="https://aitopcharts.goatcounter.com/count" async src="https://gc.zgo.at/count.v5.js" crossorigin="anonymous" integrity="sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ"></script></body></html>"""


# ---------- charts ----------

def switches(section: str, key: str, d: Site, p: Page) -> str:
    """What is asked (top, rising, new) on the left, Korea or the world on the right. Each keeps the other's choice."""
    views = {ask: {place: k for place, k in where.items() if (section != "content" or ask == "top" or d.recent)} for ask, where in VIEWS[section].items()}
    here = next(((ask, place) for ask, where in views.items() for place, k in where.items() if k == key), ("", "korea" if p.lang == "ko" else "world"))
    pills = [(p.link(where[here[1]] + "/"), p.t["pills"]["pace" if where[here[1]] in d.paced else ask], ask == here[0]) for ask, where in views.items() if where]
    sides_ = [(p.link(k + "/"), p.t["region"][place], place == here[1]) for place, k in views.get(here[0], {}).items()]
    return f'<div class="switches">{chips(pills, "seg")}{chips(sides_, "seg") if len(sides_) > 1 else ""}</div>'


def kinds(section: str, on: str | None, d: Site, p: Page) -> str:
    """Category links under the sort tabs. On the front page (`on` is None) none of them is the current one."""
    items = [(p.link(front(section, p.lang) + "/"), p.t["all"], on == "")]
    items += [(p.link(f"{section}/{k}/"), p.t["groups"][k], on == k) for k in d.groups(section)]
    if section == "apps" and d.pc:
        items.append((p.link("apps/pc/"), p.t["groups"]["pc"], on == "pc"))
    if section == "apps":
        items.append((p.link("apps/iphone/"), p.t["tabs"]["apps/iphone"], on == "iphone"))
    return chips(items, "kinds")


def heading(key: str, d: Site, p: Page) -> tuple[str, str]:
    k = key.replace("rising", "pace") if key in d.paced else key
    looked = d.series["crux_kr"].get("_all", [])
    world = d.charts["sites/world"]
    note = p.t["note"][k].format(month=(month if k == "sites/korea" else lambda x, lang: month_only(date.fromisoformat(x), lang))(looked[-1][0].isoformat(), p.lang) if looked else "", day=day(world[0][1][2].on, p.lang) if world else "")
    return p.t["h"][k], note


def listing(title: str, items: list[dict], p: Page) -> dict:
    return {"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": [
        {"@type": "ListItem", "position": n, "name": pick(s, "name", p.lang), "url": f'{SITE}{"en/" if p.lang == "en" else ""}s/{s["id"]}/'} for n, s in enumerate(items, 1)]}


def start(key: str, d: Site, p: Page) -> str:
    first = d.charts[key][0][1][1]
    lucky = f'<button type="button" class="link" data-lucky>{p.t["lucky"]}</button>' if key.startswith("sites") else ""
    return f'<p class="play"><a href="{p.link("s/" + first["id"] + "/")}" data-start="{key}">{p.t["start"]}</a>{lucky}</p>'


def head(key: str, title: str, d: Site, p: Page, level: str = "h1") -> str:
    """The name of a list, how many it holds, and the month or day its figures are from."""
    looked = d.series["crux_kr"].get("_all", [])
    monthly = key in ("sites/korea", "sites/rising", "sites/new") and looked
    when = p.t["ranked"].format(m=month_only(looked[-1][0], p.lang)) if monthly else day(d.day, p.lang)
    return f'<{level} class="name">{title} <small>{p.t["size"][key.split("/")[0]].format(n=len(d.charts[key]))}, {when}</small></{level}>'


def chart_page(key: str, d: Site, p: Page) -> str:
    title, note = heading(key, d, p)
    section, top = key.split("/")[0], [pick(r[1], "name", p.lang) for _, r in d.charts[key][:3]]
    long = p.t["charttitle"][key.replace("rising", "pace") if key in d.paced else key]   # the tab says "sites rising now"; a search result has to say what kind of sites
    desc = p.t["chartdesc"].format(a=top[0], b=top[1], c=top[2], note=note) if len(top) == 3 else note
    below = len(note) > 90   # a long explanation waits under the list, so that No. 1 stays on the first screen
    body = (f'{switches(section, key, d, p)}{kinds(section, "iphone" if key == "apps/iphone" else "", d, p)}{head(key, title, d, p)}{"" if below else f"""<p class="note">{note}</p>"""}'
            f'{rows(key, d, p) if d.charts[key] else f"""<p class="note">{p.t["nonenow"]}</p>"""}{f"""<p class="note">{note}</p>""" if below else ""}{start(key, d, p) if d.charts[key] and key != "apps/iphone" else ""}')
    if key == "apps/new":
        only = [r[1] for _, r in d.charts["apps/iphone"] if d.fresh(r[1]) and "android" not in r[1]["use"]]
        if only:
            body += f'<h2>{p.t["iphonenew"]}</h2>{grid(only, d, p, True)}'
    return shell(p, d, f'{long} | {p.t["name"]}', desc, body, nav=section, og=chart_picture(key), data=[listing(long, [r[1] for _, r in d.charts[key]], p)], index=bool(d.charts[key]))


def chart_picture(key: str) -> str:
    file = f'share/chart-{key.replace("/", "-")}.jpg'
    return file if (OUT / file).exists() else "og.png"


def intro(section: str, key: str, members: list[dict], d: Site, p: Page) -> str:
    """The opening paragraph of a category page, built from the data so that it is never out of date."""
    words = p.t["groupintro"].get(f"{section}/{key}")
    if not words or len(members) < 3:
        return p.t["groupnote"][section]
    top = [esc(pick(s, "name", p.lang)) for s in members[:3]]
    return words.format(n=len(members), kr=sum(s.get("country") == "KR" for s in members), a=top[0], b=top[1], c=top[2], day=day(max(s["addedAt"] for s in members), p.lang))


def sides(section: str, key: str, d: Site, p: Page) -> str:
    """The same category on the other side, so switching between sites and apps keeps it."""
    both = [x for x in ("sites", "apps") if key in d.groups(x)]
    return chips(((p.link(f"{x}/{key}/"), f'{p.t["nav"][x]} {len(d.group(x, key))}', x == section) for x in both), "region") if len(both) > 1 else ""


def group_page(section: str, key: str, d: Site, p: Page) -> str:
    count = len(d.pc if key == "pc" else d.group(section, key))
    title, note = p.t["grouptitle"][section][key].format(n=count), p.t["groupnote"][section]
    body = f'{switches(section, "", d, p)}{kinds(section, key, d, p)}{sides(section, key, d, p)}<h1>{title}</h1>'
    if key == "pc":
        members, inner = d.pc, grid(d.pc, d, p)
    elif section == "sites":
        members = sorted(d.group(section, key), key=lambda s: (d.best(s), s["id"]))
        ids, seen, inner = {s["id"] for s in members}, set(), ""
        for chart in ("sites/korea", "sites/world") if p.lang == "ko" else ("sites/world", "sites/korea"):   # two measures, so two lists, each from 1
            part = rank.numbered([r for _, r in d.stored[chart] if r[1]["id"] in ids - seen])
            shared = Counter(n for n, _ in part)
            seen |= {r[1]["id"] for _, r in part}
            if part:
                inner += (f'<h2 class="mini">{p.t["groupby"][chart]}</h2><ol class="chart" data-chart="{section}/{key}" data-title="{esc(title)}">'
                          + "".join(row(f"{section}/{key}", place, r, d, p, n < 5, False, shared[place] > 1) for n, (place, r) in enumerate(part)) + "</ol>")
        if rest := [s for s in members if s["id"] not in seen]:
            inner += f'<h2>{p.t["waiting"]}</h2><p class="note">{p.t["waitnote"]}</p>{grid(rest, d, p)}'
    else:
        ids = {s["id"] for s in d.group(section, key)}
        android = [(n, r) for n, r in d.charts["apps"] if r[1]["id"] in ids]
        shown = {r[1]["id"] for _, r in android}
        members = [r[1] for _, r in android] + [s for s in d.group(section, key) if s["id"] not in shown]
        inner = f'<ol class="chart" data-chart="{section}/{key}" data-title="{esc(title)}">' + "".join(row(f"{section}/{key}", place, r, d, p, n < 5, False) for n, (place, r) in enumerate(rank.numbered([r for _, r in android]))) + "</ol>" if android else ""
        if rest := members[len(android):]:
            inner += f'<h2>{p.t["iphoneonly"]}</h2>{grid(rest, d, p, True)}'
    note = intro(section, key, members, d, p)
    long = p.t["grouphead"].get(f"{section}/{key}", "").format(n=count) or title
    return shell(p, d, f'{long} | {p.t["name"]}', re.sub("<[^>]+>", "", note), f'{body}<p class="note">{note}</p>{f"""<p class="season"><a href="{p.link(PICK)}">{p.t["pick"]["title"]}</a></p>""" if (section, key) == ("sites", "play") else ""}{inner}', nav=section, og=chart_picture(f"{section}/{key}"), data=[listing(title, members, p)])


def with_index(d: Site, p: Page) -> str:
    count = {name: sum(name in core.tools(s) for s in d.services) for name in d.tools}
    most = max(count, key=count.get)
    note = f'{p.t["withindexnote"].format(a=esc(most), n=count[most])} {p.t["withnote"]}'
    body = f'<h1>{p.t["withindex"]}</h1><p class="note">{note}</p><ul class="plain">'
    for name in d.tools:
        body += f'<li><a href="{p.link(f"with/{slug(name)}/")}">{esc(name)}</a> <span>{p.t["count"].format(n=count[name])}</span></li>'
    return shell(p, d, f'{p.t["withindextitle"].format(tools=", ".join(sorted(count, key=count.get, reverse=True)[:3]))} | {p.t["name"]}', note, body + "</ul>")


def with_page(name: str, d: Site, p: Page) -> str:
    members = sorted((s for s in d.services if name in core.tools(s)), key=lambda s: (d.best(s), s["id"]))
    title = p.t["withtitle"].format(tool=name)
    top = [pick(s, "name", p.lang) for s in members[:3]]
    note = p.t["withdesc"].format(tool=name, n=len(members), a=top[0], b=top[1], c=top[2]) if len(top) == 3 else p.t["withnote"]
    body = f'<p class="lead"><a href="{p.link("with/")}">{p.t["withindex"]}</a></p><h1>{esc(title)}</h1><p class="note">{esc(note)}</p>'
    web, app = [s for s in members if "web" in s["use"]], [s for s in members if "web" not in s["use"]]
    if web:
        body += f'<h2>{p.t["nav"]["sites"]}</h2>{grid(web[:24], d, p)}'
        if web[24:]:
            body += f'<details class="rest"><summary>{p.t["rest"].format(n=len(web) - 24)}</summary>{grid(web[24:], d, p)}</details>'
    if app:
        body += f'<h2>{p.t["nav"]["apps"]}</h2>{grid(app, d, p, True)}'
    said = f"{name}({KOREAN_TOOLS[name].split()[0]})" if p.lang == "ko" and name in KOREAN_TOOLS else name
    return shell(p, d, f'{p.t["withtab"].format(tool=said, n=len(members))} | {p.t["name"]}', note, body, data=[listing(title, members, p)])


# ---------- home ----------

def sentence(e: dict, d: Site, p: Page, about: str = "event") -> str:
    t = p.t["event"] | (p.t["weekevent"] if about == "week" else {})
    if e["kind"] in ("band", "play", "climb"):
        step = [number(within(e[k]) if e["kind"] == "climb" else e[k], p.lang) for k in ("a", "b")]
        return t[e["kind"]].format(a=step[0], b=step[1])
    return t[e["kind"]].format(chart=heading(e["chart"], d, p)[0] if "chart" in e else "")


def event_list(events: list[dict], d: Site, p: Page, about: str = "event") -> str:
    cells = ""
    for e in events:
        s = d.by_id[e["id"]]
        app = "web" not in s["use"]
        url, extra = target(s, app)
        name = pick(s, "name", p.lang)
        cells += (f'<li data-on="{e["on"]}"><a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"{extra}>{picture(s, d, p, True)}</a>'
                  f'<div><h3><a href="{p.link("s/" + s["id"] + "/")}">{esc(name)}</a>{age(s, p)}</h3><p>{sentence(e, d, p, about)}</p></div>'
                  f'{out(url, p.t["get" if app else "open"], p, "go light", extra, name)}</li>')
    return f'<ul class="events">{cells}</ul>'


def weeks(d: Site) -> list[date]:
    """Mondays of finished weeks we have places for, newest first."""
    this = d.day - timedelta(days=d.day.weekday())
    return sorted({m for x in d.history if (m := date.fromisoformat(x) - timedelta(days=date.fromisoformat(x).weekday())) < this}, reverse=True)


def week_path(monday: date) -> str:
    y, w, _ = monday.isocalendar()
    return f"week/{y}-{w:02d}/"


PICK = "pick/online-temples/"   # a hand-checked comparison; its facts live in words.py and carry the day they were checked
PICK_CHECKED = date(2026, 12, 26)


def pick_page(d: Site, p: Page) -> str:
    """Four places to wish or bow, side by side. A product that left the list leaves this page too."""
    w = p.t["pick"]
    cells = ""
    for i, facts in w["rows"].items():
        if not (s := d.by_id.get(i)):
            continue
        name, url = pick(s, "name", p.lang), target(s, False)[0]
        cells += (f'<li><a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">{picture(s, d, p, not cells)}</a>'
                  f'<div><h2><a href="{p.link("s/" + i + "/")}">{esc(name)}</a></h2><p class="what">{esc(pick(s, "oneLiner", p.lang))}</p>'
                  f'<dl>{"".join(f"<div><dt>{w['heads'][k]}</dt><dd>{esc(facts[k])}</dd></div>" for k in w["heads"])}</dl>'
                  f'<p class="note">{w["checked"].format(day=day(PICK_CHECKED, p.lang))}</p>{out(url, p.t["openlong"], p, name=name)}</div></li>')
    intro_ = w["intro"].format(day=day(PICK_CHECKED, p.lang))
    back = f'<p class="crumb"><a href="{p.link(front("sites", p.lang) + "/")}">{p.t["nav"]["sites"]}</a> › <a href="{p.link("sites/play/")}">{p.t["groups"]["play"]}</a></p>'
    body = f'{back}<h1>{w["title"]}</h1><p class="note">{intro_}</p><ol class="picks">{cells}</ol>'
    return shell(p, d, f'{w["title"]} | {p.t["name"]}', intro_, body, nav="sites", og=chart_picture("pick"), data=[listing(w["title"], [d.by_id[i] for i in w["rows"] if i in d.by_id], p)])


def in_season(day_: date) -> bool:
    """28 December to 15 January, when people look for a place to make a New Year wish."""
    return (day_.month, day_.day) >= (12, 28) or (day_.month, day_.day) <= (1, 15)


def ideas(d: Site) -> list[dict]:
    """Everything with a picture, Korean and well documented first, the four groups taking turns."""
    place = {r[1]["id"]: n for n, r in d.charts["sites/korea"]}
    weight = lambda s: ((s.get("country") != "KR") * 4 + (s["id"] not in place) * 2 + (not s.get("buildTime")), place.get(s["id"], 999), s["id"])  # noqa: E731
    lines = [sorted((s for s in d.services if group_of(s) == g and d.safe(s)), key=weight) for g in ("play", "life", "games", "tools")]
    return [line[n] for n in range(max(map(len, lines))) for line in lines if n < len(line)]


def wall(items: list[dict], d: Site, p: Page) -> str:
    """The idea side: what it does comes first and large, its name second."""
    place = {r[1]["id"]: n for n, r in d.charts["sites/korea" if p.lang == "ko" else "sites/world"]}
    cells = ""
    for n, s in enumerate(items):
        app = "web" not in s["use"] and "pc" not in s["use"]
        url, extra = target(s, app)
        name, built = pick(s, "name", p.lang), pick(s, "buildTime", p.lang)
        badge_ = f'<span class="nth">{p.t["nth"].format(n=place[s["id"]])}</span>' if s["id"] in place else ""
        cells += (f'<li data-id="{s["id"]}" data-g="{group_of(s)}"><a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"{extra}>{picture(s, d, p, n < 6)}{badge_}</a>'
                  f'<h3><a href="{p.link("s/" + s["id"] + "/")}">{esc(pick(s, "oneLiner", p.lang))}</a></h3><p class="what">{esc(name)}{age(s, p)}{f", {esc(built)}" if built else ""}</p></li>')
    return f'<ul class="wall">{cells}</ul>'


def ideas_page(d: Site, p: Page) -> str:
    w, items = p.t["ideas"], ideas(d)
    pick_ = "".join(f'<button type="button" data-pick="{k}"{" aria-pressed=true" if not k else " aria-pressed=false"}>{name}</button>' for k, name in [("", p.t["all"]), *((g, p.t["groups"][g]) for g in GROUPS)])
    body = f'<h1 class="name">{w["title"]}</h1><p class="note">{w["why"]}</p><div class="picks-by" role="group">{pick_}</div>{wall(items, d, p)}'
    return shell(p, d, f'{w["tab"]} | {p.t["name"]}', w["desc"].format(n=len(items)), body, nav="ideas", data=[listing(w["title"], items[:50], p)])


def home(d: Site, p: Page) -> str:
    """The chart itself, then what rose, what others make, what is new, apps and videos."""
    t, top = p.t, front("sites", p.lang)
    region = top.split("/")[1]
    sizes = {"s": len(d.web), "a": len(d.services) - len(d.web)}
    more = lambda key, text: f'<p class="all"><a href="{p.link(key + "/")}">{text}</a></p>'  # noqa: E731

    def block(key: str, limit: int, extra: str = "") -> str:
        if not d.charts.get(key):
            return ""
        return f'<section class="block"><h2><a href="{p.link(key + "/")}">{heading(key, d, p)[0]}</a><a class="to" href="{p.link(key + "/")}">{t["seeall"]}</a></h2>{extra}{rows(key, d, p, limit)}</section>'

    count = len(d.charts[top])
    body = (f'{switches("sites", top, d, p)}{head(top, heading(top, d, p)[0], d, p)}<div class="first">{rows(top, d, p, 10)}</div>'
            f'{more(top, t["more"].format(x=t["size"]["sites"].format(n=count)))}')
    if in_season(d.day):
        body += f'<p class="season"><a href="{p.link(PICK)}">{t["pick"]["link"]}</a></p>'
    body += block("sites/rising" if region == "korea" else "sites/rising-world", 4)
    body += f'<section class="block"><h2><a href="{p.link("ideas/")}">{t["ideas"]["home"]}</a><a class="to" href="{p.link("ideas/")}">{t["seeall"]}</a></h2>{wall(ideas(d)[:4], d, p)}</section>'
    body += block("sites/new" if region == "korea" else "sites/new-world", 4)
    body += block("apps/korea" if region == "korea" else "apps", 5)
    some = [c for c in ordered("views", d) if c["platform"] == "youtube"][:4]
    body += f'<section class="block"><h2><a href="{p.link("content/")}">{t["h"]["content"]}</a><a class="to" href="{p.link("content/")}">{t["seeall"]}</a></h2>{cards(some, "views", d, p)}</section>'
    past = weeks(d)
    body += (f'<p class="all"><button type="button" data-lucky>{t["luckylong"]}</button></p><p class="note why">{t["ideas"]["why"]} {t["homenote"].format(**sizes)}'
             f'{f""" <a href="{p.link(week_path(past[0]))}">{t["pastweek"]}</a>""" if past else ""}</p>')
    return shell(p, d, t["title"], t["desc"].format(**sizes), body, nav="sites", data=[{"@context": "https://schema.org", "@type": "WebSite", "name": t["name"], "alternateName": [x for x in ALIASES if x != t["name"]], "url": SITE + ("en/" if p.lang == "en" else "")}])


def week_page(monday: date, d: Site, p: Page) -> str:
    sunday = monday + timedelta(days=6)
    last = max(x for x in d.history if monday.isoformat() <= x <= sunday.isoformat())
    title = p.t["weektitle"].format(a=day(monday, p.lang), b=day(sunday, p.lang), y=monday.year if p.lang == "ko" else sunday.year)
    body = f'<p class="lead">{p.t["weeklead"]}</p><h1>{title}</h1>'
    if news := d.events(7, sunday):
        body += f'<h2>{p.t["weekchanges"]}</h2>{event_list(news[:12], d, p, "week")}'
    for chart in ("sites", "sites/world", "apps"):
        top = [(n, d.by_id[i]) for i, n in sorted(d.history[last].get(chart, {}).items(), key=lambda x: (x[1], x[0])) if i in d.by_id and n <= 10][:10]
        if top:
            body += f'<h2>{p.t["h"][chart]}</h2>{grid([s for _, s in top[:3]], d, p, chart == "apps")}<ol class="plain ranked">' + "".join(f'<li><b>{n}</b> <a href="{p.link("s/" + s["id"] + "/")}">{esc(pick(s, "name", p.lang))}</a>{age(s, p)} <span>{esc(pick(s, "oneLiner", p.lang))}</span></li>' for n, s in top) + "</ol>"
    others = [m for m in weeks(d) if m != monday][:12]
    if others:
        body += f'<h2>{p.t["otherweeks"]}</h2><ul class="plain">' + "".join(f'<li><a href="{p.link(week_path(m))}">{day(m, p.lang)}</a></li>' for m in others) + "</ul>"
    return shell(p, d, f'{title} | {p.t["name"]}', p.t["weekdesc"].format(title=title), body)


# ---------- content ----------

CHART_MIN = 10_000  # below this a video is shown, but "most viewed" would be a strange thing to call it
CONTENT = {"content": "views", "content/likes": "likes", "content/channels": "subscribers", "content/new": "views"}
RECENT, RECENT_MIN = 30, 3


def ordered(metric: str, d: Site) -> list[dict]:
    """By the public figure when we have today's; otherwise as listed."""
    kind = "account" if metric == "subscribers" else "post"
    items = [c for c in d.content if c["type"] == kind]
    return sorted(items, key=lambda c: -(d.figures.get(c["id"], {}).get(metric) or -1)) if d.figures else items


def cards(items: list[dict], metric: str, d: Site, p: Page) -> str:
    """A tap plays the official embed in place. Instagram and Threads pictures may only appear inside their own embed."""
    body, place = "", 0
    least = 0 if metric == "subscribers" else CHART_MIN if metric == "views" else 1
    for c in items:
        today_, tube = d.figures.get(c["id"], {}), c["platform"] == "youtube"
        ours, who = pick(c, "title", p.lang), pick(c, "creator", p.lang) or today_.get("channel", "")
        # Entries without a creator carry only our own description; the real title is read fresh at every build.
        title = today_.get("title") or ours if not c.get("creator") else ours
        below = ", ".join(x for x in (ours if title != ours else "", who if who != title else "") if x) or p.t["platform"][c["platform"]]
        value = today_.get(metric)
        ranked = value is not None and value >= least
        place += ranked
        frame = f'https://www.youtube-nocookie.com/embed/{c.get("embedId")}?autoplay=1' if tube else c["url"].split("?")[0].rstrip("/") + "/embed/"
        face = today_.get("picture") if c["type"] == "account" and not today_.get("sample", True) else ""
        inside = (f'<img src="{esc(face or f"https://i.ytimg.com/vi/{c['embedId']}/hqdefault.jpg")}" alt="" width="480" height="360" loading="lazy">' if tube and c.get("embedId")
                  else f'<span class="words">{esc(title)}<small>{esc(pick(c, "topic", p.lang))}</small></span>') + f'<span class="play">{p.t["watch"]}</span>'
        play = f' data-frame="{esc(frame)}" data-shape="{c["platform"]}"' if c["type"] == "post" else ""
        link = c["creatorUrl"] if c["type"] == "account" and core.is_url(c.get("creatorUrl")) else c["url"]
        figure = f'<p class="figure"><b>{brief(value, p.lang)}</b> {p.t["units"][metric]}</p>' if value is not None and d.read_on else ""
        says = "says" if c["evidence"].get("covers") != "account" or c["type"] == "account" else "saysaccount"
        body += (f'<li>{f"<span class=place>{place}</span>" if ranked else ""}{out(link, inside, p, "cover", play)}<h3>{esc(title)}</h3>{figure}'
                 f'<p class="what">{esc(below)}</p>'
                 f'<p class="proof"><a href="{esc(c["evidence"]["url"])}" target="_blank" rel="noopener">{p.t[says]}</a></p></li>')
    until = f' data-until="{(d.read_on + timedelta(days=25)).isoformat()}"' if d.read_on else ""
    return f'<ul class="cards"{until}>{body}</ul>'


def content_page(key: str, d: Site, p: Page, korea: bool = False) -> str:
    metric, live = CONTENT[key], bool(d.figures)
    title = p.t["h"][key if live else "content"]
    note = p.t["contentnote"].format(day=day(d.read_on, p.lang)) if live and d.read_on else p.t["note"]["content"]
    items = [c for c in (d.recent if key == "content/new" else ordered(metric, d)) if not korea or c["country"] == "KR"]
    if korea:
        title = f'{title} ({p.t["region"]["korea"]})'
    tube, rest = [c for c in items if c["platform"] == "youtube"], [c for c in items if c["platform"] != "youtube"]
    by = "" if key == "content/new" else chips(((p.link(k + "/" + ("korea/" if korea else "")), p.t["tabs"][k], k == key) for k in CONTENT if k != "content/new"), "kinds")
    view = key if key == "content/new" else "content"
    body = f'{switches("content", view + ("/korea" if korea else ""), d, p)}{by}<h1 class="name">{title}</h1><p class="note">{note}</p>'
    big = [c for c in tube if metric != "views" or not live or (d.figures.get(c["id"], {}).get("views") or 0) >= CHART_MIN]
    body += cards(big, metric, d, p)
    if less := [c for c in tube if c not in big]:
        body += f'<h2>{p.t["morevideos"]}</h2>{cards(less, metric, d, p)}'
    if rest:
        body += f'<h2>{p.t["elsewhere"]}</h2><p class="note">{p.t["elsewherenote"]}</p><ul class="plain">' + "".join(
            f'<li><a href="{esc(c["url"])}" target="_blank" rel="noopener">{esc(pick(c, "title", p.lang))}</a> <span>{esc(pick(c, "topic", p.lang))}, {p.t["platform"][c["platform"]]}</span></li>' for c in rest) + "</ul>"
    # Without today's figures the three orders show the same list, so only the first is offered to search engines.
    return shell(p, d, f'{title} | {p.t["name"]}', p.t["contentdesc"][key] + (" " + p.t["contentkorea"] if korea else ""), body, nav="content", index=live or key == "content")


# ---------- one product ----------

def line(points: list[tuple[date, int]], p: Page) -> str:
    """World rank over the days we have, better ranks higher."""
    if len(points) < 7:
        return ""
    w, h, vals = 600, 130, [v for _, v in points]
    lo, hi = min(vals), max(vals)
    if hi / lo < 1.15:  # stretching a flat line would invent a story
        mid = (lo + hi) / 2
        lo, hi = mid * .85, mid * 1.15
    first, span = points[0][0], (points[-1][0] - points[0][0]).days or 1
    xy = " ".join(f"{(x - first).days / span * w:.1f},{12 + (v - lo) / (hi - lo) * (h - 24):.1f}" for x, v in points)
    ends = "".join(f"<span>{day(x, p.lang)}<b>{p.t['exact'].format(n=f'{v:,}')}</b></span>" for x, v in (points[0], points[-1]))
    return (f'<section><h2>{p.t["chart"]}</h2><p class="note">{p.t["chartnote"]}</p><figure class="line"><svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{xy}" vector-effect="non-scaling-stroke"/></svg><figcaption>{ends}</figcaption></figure></section>')


def steps(s: dict, d: Site, p: Page) -> str:
    """Korean bands month by month, from the first month we looked."""
    mine = dict(d.series["crux_kr"].get(s["id"], []))
    if len(mine) < 2 or s["id"] not in d.places or "crux_kr" not in d.places[s["id"]] or len(set(mine.values())) < 2:
        return ""
    return '<p class="steps">' + " → ".join(f'{p.t["monthname"].format(m=m.month) if p.lang == "ko" else f"{m:%b}"} <b>{p.t["bucket"].format(n=number(v, p.lang))}</b>' for m, v in sorted(mine.items())) + "</p>"


def beside(s: dict, d: Site, p: Page) -> tuple[str, str, dict | None]:
    """(link to the list this product belongs to, its name with the place, the next product on it)."""
    for key in ("sites/korea", "sites/world", "sites/new", "apps", "apps/iphone"):
        ids = [r[1]["id"] for _, r in d.charts[key]]
        if s["id"] in ids:
            n = ids.index(s["id"])
            place = d.charts[key][n][0]
            name = heading(key, d, p)[0]
            return key + "/", f'{name} {p.t["nth"].format(n=place)}', d.charts[key][(n + 1) % len(ids)][1][1]
    section = "sites" if "web" in s["use"] else "apps"
    key = group_of(s)
    members = d.pc if "pc" in s["use"] else d.group(section, key)
    path = "apps/pc/" if "pc" in s["use"] else f"{section}/{key}/" if key in d.groups(section) else f"{section}/"
    n = next((n for n, x in enumerate(members) if x["id"] == s["id"]), 0)
    return path, p.t["groups"]["pc" if "pc" in s["use"] else key], members[(n + 1) % len(members)] if len(members) > 1 else None


def record(s: dict, d: Site, p: Page) -> str:
    t, i, st = p.t, s["id"], s.get("stores") or {}
    name, one, story = pick(s, "name", p.lang), pick(s, "oneLiner", p.lang), pick(s, "story", p.lang)
    app = "web" not in s["use"] and "pc" not in s["use"]
    links = [(s["url"], t["openlong"])] if s.get("url") and not app else []
    apple = st.get("ios") if STORE_ART else None
    links += [(st[k], t["store"][k]) for k in ("play", "ios", "steam") if st.get(k) and st[k] != s.get("url") and not (k == "ios" and apple)]
    texts = [out(u, x, p, "go second" if n else "go") for n, (u, x) in enumerate(links)]
    if apple:   # first of the store links; a site's own open button stays ahead of it
        texts.insert(0 if app else 1, badge(apple, name, p))
    buttons = "".join(texts)
    ranks = ""
    for key in ("sites/korea", "sites/rising", "sites/new", "sites/world", "sites/rising-world", "sites/new-world", "apps", "apps/rising", "apps/new", "apps/iphone"):
        for place, r in d.charts[key]:
            if r[1]["id"] == i:
                main, sub = stat(key, r, d, p, False)
                label = heading(key, d, p)[0] + (f" ({shop(s, p)})" if key == "apps/iphone" else "")
                ranks += (f'<li><a href="{p.link(key + "/")}"><span class="name">{label}</span><b class="n">{t["nth"].format(n=place)}</b>'
                          f'<span class="stat"><span class="main">{main}</span>{f"<span class=sub>{sub}</span>" if sub else ""}</span></a></li>')
    best = d.peak(i) if "tranco" in d.places[i] else None
    held = f'<p class="note">{t["best"].format(n=f"{best[0]:,}", day=day(best[1], p.lang))}</p>' if best else ""
    kind = (s["aiEvidence"].get("kind") or s["aiEvidence"]["level"])
    made = ", ".join(f'<a href="{p.link(f"with/{slug(x)}/")}">{esc(x)}</a>' if x in d.tools else esc(x) for x in core.tools(s))
    by = esc(s.get("maker") or "")
    by = f'<a href="{esc(s["makerUrl"])}" target="_blank" rel="noopener">{by}</a>' if s.get("makerUrl") else by
    facts = [(t["maker"], ", ".join(x for x in (by, esc(pick(s, "makerNote", p.lang))) if x)), (t["tools"], made),
             (t["launched"], month(s["launched"], p.lang) if s.get("launched") else ""), (t["build"], esc(pick(s, "buildTime", p.lang))),
             (t["proof"], f'{esc(pick(s["aiEvidence"], "label", p.lang)) or t["kinds"][kind]}, <a href="{esc(s["aiEvidence"]["url"])}" target="_blank" rel="noopener">{t["prooflink"]}</a>')]
    figs = "".join(f'<tr><th scope="row">{esc(pick(f, "label", p.lang) or UNIT[p.lang][f["metric"]][0])}</th><td><b>{amount(f, p.lang)}</b></td><td>{month(f["asOf"], p.lang)}</td>'
                   f'<td><a href="{esc(f["sourceUrl"])}" target="_blank" rel="noopener">{esc(pick(f, "sourceName", p.lang))}</a> <span>{t["trust"][f["trust"]]}</span></td></tr>'
                   for f in sorted((f for f in s["figures"] if f["trust"] != "store"), key=lambda f: f["asOf"], reverse=True))
    asked = (s.get("detail") if p.lang == "ko" else s.get("detailEn")) or []
    faq = "".join(f"<details><summary>{esc(x['h'])}</summary><p>{esc(x['p'])}</p></details>" for x in asked)
    near = [x for x in d.services if group_of(x) == group_of(s) and x["id"] != i and ("web" in x["use"]) != app]
    near.sort(key=lambda x: (d.best(x), x["id"]))
    shots = "".join(f'<img src="{esc(x)}" alt="" loading="lazy">' for x in d.art.get(i, {}).get("shots", []) if apple)
    back, where, nxt = beside(s, d, p)
    section, key = "sites" if "web" in s["use"] else "apps", "pc" if s["use"] == ["pc"] else group_of(s)
    shelf_ = p.link(f"{section}/{key}/") if key == "pc" or key in d.groups(section) else ""
    kind_ = f'<a href="{shelf_}">{t["groups"][key]}</a>' if shelf_ else t["groups"][key]
    crumb = f'<p class="crumb"><a href="{p.link(front(section, p.lang) + "/")}">{t["nav"][section]}</a> › {kind_}</p>'
    after = f'<a class="next" href="{p.link("s/" + nxt["id"] + "/")}">{t["next"].format(name=esc(pick(nxt, "name", p.lang)))}</a>' if nxt else ""
    art = app and store_icon(s, d)
    body = (f'<article class="record{" isapp" if art else ""}" data-id="{i}"><nav class="flow"><a class="back" href="{p.link(back)}">{where}</a>{after}</nav>'
            f'<div class="hero">{art or picture(s, d, p, True)}<div>{crumb}<h1>{esc(name)}</h1>{f"<span class=tag>{t["new"]}</span>" if d.fresh(s) else ""}{age(s, p)}<p class="what">{esc(one)}</p>{f"<p class=note>{t["agenote"]}</p>" if s.get("adult") else ""}'
            f'<p class="buttons{" apple" if apple else ""}">{buttons}</p><button type="button" data-share hidden>{t["share"]}</button></div></div>'
            + (f'<section><h2>{t["ranks"]}</h2><ul class="ranks">{ranks}</ul>{held}{steps(s, d, p)}</section>' if ranks else "")
            + (f'<section><h2>{t["about"]}</h2><p class="story">{esc(story)}</p></section>' if story else "")
            + (f'<section><h2>{t["shots"]}</h2><div class="strip" tabindex="0" role="group" aria-label="{t["shots"]}">{shots}</div></section>' if shots else "")
            + line(d.series["tranco"].get(i, []), p)
            + f'<section><h2>{t["fact"]}</h2><dl>' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts if v) + "</dl></section>"
            + (f'<section><h2>{t["questions"]}</h2><p class="note">{t["checked"].format(day=day(s["addedAt"], p.lang))}</p>{faq}</section>' if faq else "")
            + (f'<section><h2>{t["figures"]}</h2><div class="scroll"><table>{figs}</table></div></section>' if figs else "")
            + (f'<section><h2>{f'<a href="{shelf_}">' if shelf_ else ""}{t["near"].format(x=t["groups"][group_of(s)])}{"</a>" if shelf_ else ""}</h2>{grid(near[:4], d, p, app)}</section>' if near else "")
            + f'<p class="note"><a href="{REPO}/issues/new?template=fix.yml&amp;page={SITE}s/{i}/">{t["fix"]}</a> · <a href="mailto:dotconnects.lab@gmail.com?subject={i}">{t["mail"]}</a></p>'
            + f'<div class="bar">{out(target(s, app)[0], t["get" if app else "open"], p, extra=target(s, app)[1], name=name)}{after}</div></article>')
    share = f"share/{i}.jpg" if (OUT / "share" / f"{i}.jpg").exists() else "og.png"
    used = t["madewith"].format(tools=", ".join(core.tools(s))) if core.tools(s) else ""
    return shell(p, d, t["producttitle"].format(name=name, one=one), " ".join(x for x in (f"{one}.", used, story) if x)[:155], body, nav="sites" if "web" in s["use"] else "apps", og=share)


# ---------- the rest ----------

def prose(title: str, parts: list[tuple[str, str]], d: Site, p: Page, end: str = "") -> str:
    body = f'<div class="prose"><h1>{title}</h1>' + "".join(f"<h2>{esc(h)}</h2><p>{x}</p>" for h, x in parts) + end + "</div>"
    return shell(p, d, f'{title} | {p.t["name"]}', re.sub("<[^>]+>", "", parts[0][1])[:150], body)


def search(d: Site, p: Page) -> str:
    t = p.t
    body = (f'<h1>{t["search"]}</h1><form class="search" role="search" data-search><input type="search" name="q" aria-label="{t["search"]}" placeholder="{t["searchhint"]}" autocomplete="off"></form>'
            f'<p class="note" role="status" data-none hidden>{t["searchnone"]}</p><div data-idle><h2>{t["nav"]["sites"]}</h2>{kinds("sites", "", d, p)}<h2>{t["nav"]["apps"]}</h2>{kinds("apps", "", d, p)}</div>'
            f'{grid(sorted(d.services, key=lambda s: (d.best(s), s["id"])), d, p, find=True)}')
    return shell(p, d, f'{t["search"]} | {t["name"]}', t["h1"], body, index=False)


def live(d: Site) -> dict:
    looked = d.series["crux_kr"].get("_all", [])
    return {"site": SITE, "on": d.day.isoformat(), "month": looked[-1][0].isoformat() if looked else "",
            "listed": sorted(s["id"] for s in d.services), "stale": d.stale(), "top10": {k: [r[1]["id"] for _, r in v[:10]] for k, v in d.stored.items()}}


def write(path: str, text: str) -> None:
    file = OUT / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8", newline="\n")


def share_pictures(d: Site) -> None:
    """JPEG copies for link previews, and a front picture with today's top sites. Without Pillow the plain one stays."""
    try:
        from PIL import Image
    except ImportError:
        return
    (OUT / "share").mkdir(exist_ok=True)
    for s in d.services:
        if (file := THUMBS / f'{s["id"]}.webp').exists():
            Image.open(file).convert("RGB").save(OUT / "share" / f'{s["id"]}.jpg', quality=82)

    def mosaic(ids: list[str], file: str) -> None:
        shown = [i for i in ids if (THUMBS / f"{i}.webp").exists()][:9]
        if len(shown) < 6:
            return
        front = Image.open(ROOT / "static" / "og.png").convert("RGB")
        front.paste((255, 255, 255), (0, 200, 1200, 630))
        for n, i in enumerate(shown):
            front.paste(Image.open(THUMBS / f"{i}.webp").convert("RGB").resize((388, 218)), (6 + n % 3 * 400, 206 + n // 3 * 230))
        front.save(OUT / file, quality=84)

    wishes = Image.new("RGB", (1200, 630), (255, 255, 255))
    for n, i in enumerate([i for i in T["ko"]["pick"]["rows"] if i in d.by_id][:4]):
        wishes.paste(Image.open(THUMBS / f"{i}.webp").convert("RGB").resize((596, 335)).crop((0, 11, 596, 324)), (n % 2 * 604, n // 2 * 317))
    wishes.save(OUT / "share" / "chart-pick.jpg", quality=84)
    mosaic([r[1]["id"] for _, r in d.charts["sites/korea"]], "og.png")
    for key in ("sites/korea", "sites/world", "sites/rising", "sites/new"):
        mosaic([r[1]["id"] for _, r in d.charts[key]], f'share/chart-{key.replace("/", "-")}.jpg')
    for key in d.groups("sites"):
        mosaic([s["id"] for s in sorted(d.group("sites", key), key=lambda s: (d.best(s), s["id"]))], f"share/chart-sites-{key}.jpg")


def main() -> int:
    services = core.load()
    if bad := core.problems(services, today()):
        print("\n".join(bad))
        return 1
    d = Site(services)
    if bare := [s["id"] for s in d.services if not (THUMBS / f'{s["id"]}.webp').exists()]:
        print("no picture:", ", ".join(bare))
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    # A hidden product's picture must not stay open at its own address: a rights claim may be about the picture.
    listed = {s["id"] for s in d.services}
    shutil.copytree(ROOT / "static", OUT, ignore=lambda folder, files: [f for f in files if Path(folder) == THUMBS and f.split(".")[0] not in listed])
    share_pictures(d)
    seen: dict[str, str] = {}   # every page a search engine may list, with what its reader sees

    def page(path: str, render: Callable[[Page], str], listed: bool = True) -> None:
        for lang in LANGS:
            p = Page(lang, path)
            write(p.full + "index.html", text := render(p))
            if listed and 'content="noindex"' not in text:
                seen[p.full] = indexnow.digest(text)

    page("", lambda p: home(d, p))
    always = {k for section in ("sites", "apps") for where in VIEWS[section].values() for k in where.values()}
    for key in [k for k, v in d.charts.items() if v or k in always]:
        page(key + "/", lambda p: chart_page(key, d, p))
    for section in ("sites", "apps"):
        for key in d.groups(section) + (["pc"] if section == "apps" and d.pc else []):
            page(f"{section}/{key}/", lambda p: group_page(section, key, d, p))
    for old, new in MOVED.items():  # addresses that were published once keep working
        for lang in LANGS:
            p, to = Page(lang, old + "/"), SITE + ("en/" if lang == "en" else "") + front(new, lang) + "/"
            write(p.full + "index.html", f'<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={to}"><link rel="canonical" href="{to}"><title>{T[lang]["name"]}</title><a href="{to}">{T[lang]["home"]}</a></html>')
    page(PICK, lambda p: pick_page(d, p))
    page("with/", lambda p: with_index(d, p))
    for name in d.tools:
        page(f"with/{slug(name)}/", lambda p: with_page(name, d, p))
    page("ideas/", lambda p: ideas_page(d, p))
    for key in [k for k in CONTENT if k != "content/new" or d.recent]:
        page(key + "/", lambda p: content_page(key, d, p))
        page(key + "/korea/", lambda p: content_page(key, d, p, True))
    for monday in weeks(d):
        page(week_path(monday), lambda p: week_page(monday, d, p))
    page("about/", lambda p: prose(p.t["how"], [(h, esc(x)) for h, x in p.t["aboutpage"]], d, p,
                                   f'<h2>{p.t["fix"]}</h2><p>{p.t["fixnote"]}</p><p>{p.t["removenote"]}</p><p><a class="go" href="{REPO}/issues/new?template=fix.yml">{p.t["fix"]}</a></p>'))
    page("privacy/", lambda p: prose(p.t["privacy"], p.t["privacypage"], d, p))
    page("terms/", lambda p: prose(p.t["terms"], p.t["termspage"], d, p))
    page("search/", lambda p: search(d, p), listed=False)
    for s in d.services:
        page(f's/{s["id"]}/', lambda p: record(s, d, p))
    lost = "".join(f'<h1 lang="{x}">{T[x]["lost"]}</h1><p><a class="go" lang="{x}" href="{SITE}{"en/" if x == "en" else ""}">{T[x]["home"]}</a></p>' for x in LANGS)
    write("404.html", f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="robots" content="noindex"><title>{T["ko"]["lost"]}</title><link rel="stylesheet" href="{SITE}style.css"><main class="wrap prose">{lost}</main></html>')
    # A page's date moves only when its words do, so a search engine can trust it and come back for the pages that changed.
    state, changed = indexnow.plan(seen, indexnow.previous(), d.day.isoformat())
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{SITE}{x}</loc><lastmod>{state[x][1]}</lastmod></url>" for x in seen) + "</urlset>")
    write(indexnow.STATE, json.dumps(state))
    indexnow.TODO.write_text(json.dumps(changed), encoding="utf-8")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    write("live.json", json.dumps(live(d)))
    write("try.json", json.dumps([s["url"] for s in d.web if s.get("url") and d.places[s["id"]] and d.safe(s) and not s.get("adult")]))
    print(f"{len(d.services)} listed, {len(seen)} pages;", ", ".join(f"{k} {len(v)}" for k, v in d.charts.items()), f"; content {len(d.content)}, figures {len(d.figures)}, news {len(d.news)}, climbers {len(d.climbers)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

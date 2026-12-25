"""Build the static site into docs/ (served by GitHub Pages). Usage: python build.py"""
from __future__ import annotations

import html
import json
import shutil
import sys
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import collect
import core
import rank
from refresh import store_country
from words import T, UNIT

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
SITE = "https://dot-connects.github.io/ai-top-charts/"
REPO = "https://github.com/dot-connects/ai-top-charts"
TODAY = datetime.now(timezone(timedelta(hours=9))).date()
LANGS = ("ko", "en")
FONTS = "https://cdn.jsdelivr.net/gh/wanteddev/wanted-sans@v1.0.3/packages/wanted-sans/fonts/webfonts/variable/split/WantedSansVariable.min.css"
THUMBS = ROOT / "static" / "thumbs"
esc = html.escape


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


class Data:
    """Everything a page may show, worked out once."""

    def __init__(self, services: list[dict]) -> None:
        self.services = [s for s in services if s.get("use") and not s.get("closed")]
        self.art: dict[str, dict] = json.loads((ROOT / "data" / "art.json").read_text(encoding="utf-8"))
        self.series = rank.series(collect.load())
        own = collect.hosts(services)
        self.places = {s["id"]: rank.places(s["id"], self.series, TODAY) if s["id"] in own else {} for s in self.services}
        launch = ROOT / "data" / "content.json"
        self.content: list[dict] = json.loads(launch.read_text(encoding="utf-8")) if launch.exists() else []
        if wrong := [c["id"] for c in self.content if not (core.is_url(c["url"]) and core.is_url(c["evidence"]["url"]))]:
            raise SystemExit(f"content without a proper link: {wrong}")
        for s in self.services:  # the daily world rank knows only the new address, so its "entry" there means nothing
            if s.get("oldUrl") and (p := self.places[s["id"]].get("tranco")) and p.entered:
                self.places[s["id"]]["tranco"] = replace(p, entered=False)
        web = [s for s in self.services if "web" in s["use"]]
        self.charts: dict[str, list[tuple[int, tuple]]] = {
            "sites": self._rising(web), "sites/korea": self._bands(web), "sites/world": self._world(web), "sites/new": [],
            "apps": self._latest("android", "play_installs"), "apps/iphone": self._latest("iphone", "ios_ratings"),
        }
        self.charts["sites/new"] = rank.numbered([r for _, r in self.charts["sites"] if self.fresh(r[1])])
        climbing = {r[1]["id"] for _, r in self.charts["sites/new"]}
        self.also_new = sorted((s for s in web if self.fresh(s) and s["id"] not in climbing), key=lambda s: (self.best(s), s["id"]))
        self.gains, self.charts["apps/rising"] = self._app_rising()
        self.charts["apps/new"] = rank.numbered([r for _, r in self.charts["apps"] if self.fresh(r[1])])
        self.pc = [s for s in self.services if "pc" in s["use"]]
        ranked = {r[1]["id"] for key in ("sites/korea", "sites/world") for _, r in self.charts[key]}
        self.waiting = [s for s in web if s["id"] not in ranked]

    def fresh(self, s: dict) -> bool:
        return rank.is_new(s, self.art.get(s["id"], {}), TODAY)

    def _rising(self, web: list[dict]) -> list:
        rows = [((-p.climb, p.value), s, p) for s in web if (p := rank.rising(self.places[s["id"]]))]
        return rank.numbered(sorted(rows, key=lambda r: (r[0], r[1]["id"])))

    def _bands(self, web: list[dict]) -> list:
        """A band is the finest thing published, so rows carry no place of their own. The world rank only orders them."""
        rows = []
        for s in web:
            if kr := self.places[s["id"]].get("crux_kr"):
                world = self.places[s["id"]].get("tranco")
                rows.append(((kr.value, world.value if world else 10**9), s, kr))
        return rank.numbered(sorted(rows, key=lambda r: (r[0], r[1]["id"])))

    def _world(self, web: list[dict]) -> list:
        return rank.numbered(sorted(((p.value, s, p) for s in web if (p := self.places[s["id"]].get("tranco"))), key=lambda r: r[0]))

    def best(self, s: dict) -> int:
        return min((v.value for v in self.places[s["id"]].values()), default=10**9)

    def _latest(self, use: str, metric: str) -> list:
        rows = [(-self.series[metric][s["id"]][-1][1], s, self.series[metric][s["id"]][-1][1])
                for s in self.services if use in s["use"] and self.series[metric].get(s["id"]) and (TODAY - self.series[metric][s["id"]][-1][0]).days <= rank.APP_STALE]
        return rank.numbered(sorted((r for r in rows if r[2] > 0), key=lambda r: (r[0], r[1]["id"])))

    def _app_rising(self) -> tuple[bool, list]:
        """The real 7-day chart as soon as enough apps qualify; until then the daily average, under its own name."""
        weekly, daily = [], []
        for _, (_, s, value) in self.charts["apps"]:
            points = self.series["play_installs"][s["id"]]
            g = rank.gain(points, TODAY)
            if g and value >= rank.APP_MIN and g[0] >= rank.APP_GAIN:
                weekly.append((-g[0], s, g))
            if n := rank.pace(value, self.art.get(s["id"], {}).get("playReleased"), points[-1][0]):
                daily.append((-n, s, n))
        real = len(weekly) >= rank.MIN_ROWS
        return real, rank.numbered(sorted(weekly if real else daily, key=lambda r: (r[0], r[1]["id"])))


def pick(s: dict, key: str, lang: str) -> str:
    return str((s.get(key + "En") if lang == "en" else s.get(key)) or s.get(key) or "")


def number(value: float, lang: str) -> str:
    return core.korean_number(value) if lang == "ko" else core.english_number(value)


def floor(value: int, lang: str) -> str:
    """Two leading digits, rounded down: the store's finer count is undocumented, so do not print it as exact."""
    step = 10 ** max(len(str(value)) - 2, 0)
    return number(value // step * step, lang)


def month(as_of: str, lang: str) -> str:
    y, m = as_of[:7].split("-")
    return f"{y}년 {int(m)}월" if lang == "ko" else f"{date(int(y), int(m), 1):%b} {y}"


def day(d: date, lang: str) -> str:
    return f"{d.month}월 {d.day}일" if lang == "ko" else f"{d.day} {d:%b}"


def amount(f: dict, lang: str) -> str:
    n = number(f["value"], lang)
    if f["metric"] == "revenue_krw":
        return f"{n}원" if lang == "ko" else f"₩{n}"
    if f["metric"] == "revenue_usd":
        return f"{n}달러" if lang == "ko" else f"${n}"
    return n + "+" if f["metric"] == "play_installs_floor" else n + UNIT[lang][f["metric"]][1]


# ---------- pieces ----------

UP, DOWN = '<i class="up" aria-hidden="true">▲</i>', '<i class="down" aria-hidden="true">▼</i>'


def position(p: rank.Place, t: dict, lang: str) -> str:
    n = f"{p.value:,}" if p.exact else number(p.value, lang)
    return f'<span class="where">{t["where"][p.metric]}</span> <b>{t["exact" if p.exact else "bucket"].format(n=n)}</b>'


def moved(p: rank.Place, t: dict, lang: str) -> str:
    kind = "tranco" if p.exact else "crux"
    if p.entered:
        return f'{UP}{t["entered"][kind]}'
    if p.before is None:
        return ""
    was = t["was"][kind].format(n=f"{p.before:,}" if p.exact else number(p.before, lang))
    if p.climb >= 1.1:
        return UP + was
    return DOWN + was if p.climb <= 0.9 else t["same"]


def stat(key: str, r: tuple, d: Data, p: Page) -> tuple[str, str]:
    """(main reading, line under it) for one row of one chart."""
    t, v = p.t, r[2]
    if key == "sites/korea":  # the band is the heading above the rows
        return moved(v, t, p.lang), ""
    if isinstance(v, rank.Place):
        return position(v, t, p.lang), moved(v, t, p.lang)
    if key == "apps/iphone":
        return f'<b>{t["ratings"].format(n=number(v, p.lang))}</b> <span class="where">{t["ratingslabel"]}</span>', t["stars"].format(c=t["shops"].get(store_country(r[1]["stores"]["ios"]), store_country(r[1]["stores"]["ios"]).upper()))
    if key == "apps/rising" and d.gains:
        return f'{UP}<b>{t["gained"].format(n=number(v[0], p.lang))}</b>', t["gainedlabel"].format(d=v[1])
    if key == "apps/rising":
        return f'<b>{t["pace"].format(n=floor(v, p.lang))}</b>', t["pacelabel"]
    return f'<b>{t["installs"].format(n=floor(v, p.lang))}</b> <span class="where">{t["installslabel"]}</span>', ""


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


def picture(s: dict, d: Data, p: Page, app: bool, eager: bool = False) -> str:
    """Empty when the product has no picture at all; the build refuses to publish that."""
    lazy = "" if eager else ' loading="lazy"'
    icon = d.art.get(s["id"], {}).get("icon")
    if not (app and icon) and (THUMBS / f'{s["id"]}.webp').exists():
        return f'<img class="shot" src="{p.asset("thumbs/" + s["id"] + ".webp")}" alt="" width="640" height="360"{lazy}>'
    return f'<img class="icon" src="{esc(icon)}" alt="" width="96" height="96"{lazy}>' if icon else ""


def row(key: str, place: int | None, r: tuple, d: Data, p: Page, eager: bool = False) -> str:
    s, app = r[1], key.startswith("apps")
    name, (main, sub) = pick(s, "name", p.lang), stat(key, r, d, p)
    url, extra = target(s, app)
    tag = f' <span class="tag">{p.t["new"]}</span>' if d.fresh(s) and not key.endswith("new") else ""
    return (f'<li class="row{" app" if app else ""}">{f"<span class=place>{place}</span>" if place else ""}'
            f'<a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"{extra}>{picture(s, d, p, app, eager)}</a>'
            f'<div class="text"><h3><a href="{p.link("s/" + s["id"] + "/")}">{esc(name)}</a>{tag}</h3><p class="what">{esc(pick(s, "oneLiner", p.lang))}</p></div>'
            f'<p class="stat"><span class="main">{main}</span>{f"<span class=sub>{sub}</span>" if sub else ""}</p>'
            f'{out(url, p.t["get" if app else "open"], p, extra=extra, name=name)}</li>')


def rows(key: str, d: Data, p: Page, limit: int | None = None) -> str:
    band, body = None, ""
    for n, (place, r) in enumerate(d.charts[key][:limit]):
        if key == "sites/korea" and r[2].value != band:
            band = r[2].value
            body += f'<li class="band">{p.t["where"]["crux_kr"]} {p.t["bucket"].format(n=number(band, p.lang))}</li>'
        body += row(key, None if key == "sites/korea" else place, r, d, p, eager=n < 5)
    return f'<ol class="chart{" bands" if key == "sites/korea" else ""}">{body}</ol>'


def grid(group: list[dict], d: Data, p: Page, app: bool = False) -> str:
    cells = ""
    for s in group:
        url, extra = target(s, app)
        cells += (f'<li><a class="pic" href="{esc(url)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true"{extra}>{picture(s, d, p, app)}</a>'
                  f'<h3><a href="{p.link("s/" + s["id"] + "/")}">{esc(pick(s, "name", p.lang))}</a></h3><p class="what">{esc(pick(s, "oneLiner", p.lang))}</p></li>')
    return f'<ul class="grid{" icons" if app else ""}">{cells}</ul>'


def shell(p: Page, d: Data, title: str, desc: str, body: str, *, nav: str = "", og: str = "og.png", data: dict | None = None) -> str:
    t, other = p.t, "en" if p.lang == "ko" else "ko"
    alt = {"ko": SITE + p.path, "en": SITE + "en/" + p.path}
    links = "".join(f'<a href="{p.link(k + "/")}"{" aria-current=true" if nav == k else ""}>{t["nav"][k]}</a>'
                    for k in ("sites", "apps") + (("content",) if d.content else ()))
    ld = f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>' if data else ""
    switch = p.up + ("en/" if other == "en" else "") + p.path or "./"
    return f"""<!doctype html>
<html lang="{p.lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{alt[p.lang]}"><link rel="alternate" hreflang="ko" href="{alt["ko"]}"><link rel="alternate" hreflang="en" href="{alt["en"]}"><link rel="alternate" hreflang="x-default" href="{alt["en"]}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{t["name"]}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{alt[p.lang]}"><meta property="og:image" content="{SITE}{og}"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0c0c0e"><link rel="icon" href="{p.asset("favicon.svg")}" type="image/svg+xml">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&amp;display=swap">
<link rel="stylesheet" href="{p.asset("style.css")}">{ld}</head><body>
<a class="skip" href="#main">{t["skip"]}</a>
<header class="top"><div class="wrap"><a class="brand" href="{p.link()}">{t["brand"]}</a><nav>{links}</nav><a class="lang" href="{switch}" hreflang="{other}" lang="{other}" aria-label="{t["switchlabel"]}">{t["switch"]}</a></div></header>
<main class="wrap" id="main">{body}</main>
<footer><div class="wrap"><p>{t["updated"].format(day=day(TODAY, p.lang))}</p><p><a href="{p.link("about/")}">{t["how"]}</a><a href="{REPO}/issues/new?template=add.yml">{t["add"]}</a><a href="{REPO}/issues/new?template=fix.yml">{t["fix"]}</a></p></div></footer>
<script src="{p.asset("app.js")}" defer></script></body></html>"""


# ---------- pages ----------

def sorts(section: str, on: str, d: Data, p: Page) -> str:
    top = next((k for k in (("sites/korea", "sites/world") if p.lang == "ko" else ("sites/world", "sites/korea")) if d.charts[k]), "sites/korea")
    keys = [("sites", "sites"), (top, "top"), ("sites/new", "sites/new")] if section == "sites" else [(k, k) for k in ("apps", "apps/rising", "apps/new", "apps/iphone", "apps/pc")]
    here = top if on in ("sites/korea", "sites/world") else on
    return '<div class="sorts">' + "".join(f'<a href="{p.link(k + "/")}"{" aria-current=page" if k == here else ""}>{p.t["tabs"]["apps/pace" if label == "apps/rising" and not d.gains else label]}</a>'
                                           for k, label in keys if (d.pc if k == "apps/pc" else d.charts[k])) + "</div>"


def heading(key: str, d: Data, p: Page) -> tuple[str, str]:
    k = "apps/pace" if key == "apps/rising" and not d.gains else key
    looked = d.series["crux_kr"].get("_all", [])
    world = d.charts["sites/world"]
    note = p.t["note"][k].format(month=month(looked[-1][0].isoformat(), p.lang) if looked else "", day=day(world[0][1][2].on, p.lang) if world else "")
    return p.t["h"][k], note


def chart_page(key: str, d: Data, p: Page) -> str:
    title, note = heading(key, d, p)
    section = key.split("/")[0]
    body = f'<p class="lead">{p.t["h1"]}</p>' + sorts(section, key, d, p) + f'<h1>{title}</h1><p class="note">{note}</p>'
    if key in ("sites/korea", "sites/world"):
        body += '<div class="region">' + "".join(f'<a href="{p.link(f"sites/{r}/")}"{" aria-current=page" if key.endswith(r) else ""}>{p.t["region"][r]}</a>' for r in ("korea", "world") if d.charts[f"sites/{r}"]) + "</div>"
    body += grid(d.pc, d, p) if key == "apps/pc" else rows(key, d, p)
    if key == "sites/new" and d.also_new:
        body += f'<h2>{p.t["alsonew"]}</h2><p class="note">{p.t["alsonewnote"]}</p>{grid(d.also_new, d, p)}'
    if key == "apps/new":
        only = rank.numbered([r for _, r in d.charts["apps/iphone"] if d.fresh(r[1]) and "android" not in r[1]["use"]])
        if only:
            body += f'<h2>{p.t["iphonenew"]}</h2><p class="note">{p.t["iphonenewnote"]}</p><ol class="chart">' + "".join(row("apps/iphone", n, r, d, p) for n, r in only) + "</ol>"
    if key in ("sites/korea", "sites/world") and d.waiting:
        body += f'<h2>{p.t["waiting"]}</h2><p class="note">{p.t["waitnote"]}</p>{grid(d.waiting, d, p)}'
    items = [{"@type": "ListItem", "position": n, "name": pick(r[1], "name", p.lang), "url": f'{SITE}{"en/" if p.lang == "en" else ""}s/{r[1]["id"]}/'}
             for n, (_, r) in enumerate(d.charts.get(key, []), 1)]
    listed = {"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": items} if items else None
    return shell(p, d, f'{title} | {p.t["name"]}', note, body, nav=section, data=listed)


def home(d: Data, p: Page) -> str:
    t = p.t
    body = f'<h1 class="lead">{t["h1"]}</h1>'
    for key in ("sites", "apps"):
        body += (f'<section class="block {key}"><h2><a href="{p.link(key + "/")}">{heading(key, d, p)[0]}</a></h2>{sorts(key, key, d, p)}{rows(key, d, p, 5 if key == "sites" else 6)}'
                 f'<p class="all"><a href="{p.link(key + "/")}">{t["more"].format(x=t["nav"][key] if p.lang == "ko" else t["nav"][key].lower())}</a></p></section>')
    if d.content:
        some = [c for c in d.content if c["platform"] == "youtube" and c["type"] == "post"][:4]
        body += (f'<section class="block"><h2><a href="{p.link("content/")}">{t["h"]["content"]}</a></h2>{cards(some, p)}'
                 f'<p class="all"><a href="{p.link("content/")}">{t["more"].format(x=t["nav"]["content"] if p.lang == "ko" else t["nav"]["content"].lower())}</a></p></section>')
    site = {"@context": "https://schema.org", "@type": "WebSite", "name": t["name"], "url": SITE + ("en/" if p.lang == "en" else "")}
    return shell(p, d, t["title"], t["desc"], body, data=site)


def cards(items: list[dict], p: Page) -> str:
    """A tap plays the official embed in place. Instagram and Threads pictures may only appear inside their own embed."""
    body = ""
    for c in items:
        title, tube = pick(c, "title", p.lang), c["platform"] == "youtube"
        frame = f'https://www.youtube-nocookie.com/embed/{c.get("embedId")}?autoplay=1' if tube else c["url"].split("?")[0].rstrip("/") + "/embed/"
        inside = (f'<img src="https://i.ytimg.com/vi/{esc(c["embedId"])}/hqdefault.jpg" alt="" width="480" height="360" loading="lazy">' if tube and c.get("embedId")
                  else f'<span class="words">{esc(title)}<small>{esc(pick(c, "topic", p.lang))}</small></span>') + f'<span class="play">{p.t["watch"]}</span>'
        play = f' data-frame="{esc(frame)}" data-shape="{c["platform"]}"' if c["type"] == "post" else ""
        body += (f'<li>{out(c["url"], inside, p, "cover", play)}<h3>{esc(title)}</h3><p class="what">{esc(pick(c, "creator", p.lang))}, {p.t["platform"][c["platform"]]}</p>'
                 f'<p class="proof"><a href="{esc(c["evidence"]["url"])}" target="_blank" rel="noopener">{p.t["says" if c["evidence"].get("covers") != "account" or c["type"] == "account" else "saysaccount"]}</a></p></li>')
    return f'<ul class="cards">{body}</ul>'


def content_page(d: Data, p: Page) -> str:
    title, note = p.t["h"]["content"], p.t["note"]["content"]
    body = f'<h1>{title}</h1><p class="note">{note}</p>'
    for kind in ("post", "account"):
        if items := [c for c in d.content if c["type"] == kind]:
            body += f'<h2>{p.t["types"][kind]}</h2>{cards(items, p)}'
    return shell(p, d, f'{title} | {p.t["name"]}', note, body, nav="content")


def line(points: list[tuple[date, int]], p: Page) -> str:
    """World rank over the days we have, better ranks higher."""
    if len(points) < 7:
        return ""
    w, h, vals = 600, 130, [v for _, v in points]
    lo, hi = min(vals), max(vals)
    first, span = points[0][0], (points[-1][0] - points[0][0]).days or 1
    xy = " ".join(f"{(d - first).days / span * w:.1f},{12 + (v - lo) / ((hi - lo) or 1) * (h - 24):.1f}" for d, v in points)
    ends = "".join(f"<span>{day(d, p.lang)}<b>{p.t['exact'].format(n=f'{v:,}')}</b></span>" for d, v in (points[0], points[-1]))
    return (f'<section><h2>{p.t["chart"]}</h2><p class="note">{p.t["chartnote"]}</p><figure class="line"><svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{xy}" vector-effect="non-scaling-stroke"/></svg><figcaption>{ends}</figcaption></figure></section>')


def record(s: dict, d: Data, p: Page) -> str:
    t, i, st = p.t, s["id"], s.get("stores") or {}
    name, line1, story = pick(s, "name", p.lang), pick(s, "oneLiner", p.lang), pick(s, "story", p.lang)
    app = "web" not in s["use"] and "pc" not in s["use"]
    buttons = out(s["url"], t["openlong"], p) if s.get("url") and not app else ""
    for k in ("play", "ios", "steam"):
        if st.get(k) and st[k] != s.get("url"):
            buttons += out(st[k], t["store"][k], p, "go second" if buttons else "go")
    chips = ""
    for key, listed in d.charts.items():
        for place, r in listed:
            if r[1]["id"] == i:
                main, sub = (position(r[2], t, p.lang), moved(r[2], t, p.lang)) if key == "sites/korea" else stat(key, r, d, p)
                chips += (f'<li><a href="{p.link(key + "/")}"><span>{heading(key, d, p)[0]}</span>{"" if key == "sites/korea" else f"<b class=n>{place}</b>"}'
                          f'<span class="stat"><span class="main">{main}</span>{f"<span class=sub>{sub}</span>" if sub else ""}</span></a></li>')
    facts = [(t["maker"], esc(" / ".join(x for x in (s.get("maker"), pick(s, "makerNote", p.lang)) if x))), (t["tools"], esc(", ".join(s.get("aiTools") or []))),
             (t["launched"], month(s["launched"], p.lang) if s.get("launched") else ""), (t["build"], esc(pick(s, "buildTime", p.lang))),
             (t["proof"], f'<a href="{esc(s["aiEvidence"]["url"])}" target="_blank" rel="noopener">{t["prooflink"]}</a>')]
    figs = "".join(f'<tr><th scope="row">{esc(pick(f, "label", p.lang) or UNIT[p.lang][f["metric"]][0])}</th><td><b>{amount(f, p.lang)}</b></td><td>{month(f["asOf"], p.lang)}</td>'
                   f'<td><a href="{esc(f["sourceUrl"])}" target="_blank" rel="noopener">{esc(pick(f, "sourceName", p.lang))}</a> <span>{t["trust"][f["trust"]]}</span></td></tr>'
                   for f in sorted((f for f in s["figures"] if f["trust"] != "store"), key=lambda f: f["asOf"], reverse=True))
    near = [x for x in d.services if x["category"] == s["category"] and x["id"] != i and ("web" in x["use"]) != app]
    near.sort(key=d.best)
    shots = "".join(f'<img src="{esc(x)}" alt="" loading="lazy">' for x in d.art.get(i, {}).get("shots", []))
    body = (f'<article class="record{" isapp" if app else ""}"><div class="hero">{picture(s, d, p, app, True)}<div><h1>{esc(name)}</h1><p class="what">{esc(line1)}</p></div></div><p class="buttons">{buttons}</p>'
            + (f'<section><h2>{t["ranks"]}</h2><ul class="chips">{chips}</ul></section>' if chips else "")
            + (f'<section><h2>{t["shots"]}</h2><div class="strip" tabindex="0" role="group" aria-label="{t["shots"]}">{shots}</div></section>' if shots else "")
            + (f'<section><h2>{t["about"]}</h2><p class="story">{esc(story)}</p></section>' if story else "")
            + line(d.series["tranco"].get(i, []), p)
            + f'<section><h2>{t["fact"]}</h2><dl>' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts if v) + "</dl></section>"
            + (f'<section><h2>{t["figures"]}</h2><div class="scroll"><table>{figs}</table></div></section>' if figs else "")
            + (f'<section><h2>{t["near"]}</h2>{grid(near[:4], d, p, app)}</section>' if near else "") + "</article>")
    return shell(p, d, f'{name}: {line1} | {t["name"]}', story[:150] or line1, body, nav="sites" if "web" in s["use"] else "apps",
                 og=f"thumbs/{i}.webp" if (THUMBS / f"{i}.webp").exists() else "og.png")


def about(d: Data, p: Page) -> str:
    body = f'<div class="prose"><h1>{p.t["how"]}</h1>' + "".join(f"<h2>{esc(h)}</h2><p>{esc(x)}</p>" for h, x in p.t["aboutpage"])
    body += f'<h2>{p.t["fix"]}</h2><p>{p.t["fixnote"]}</p><p><a class="go" href="{REPO}/issues/new?template=fix.yml">{p.t["fix"]}</a></p></div>'
    return shell(p, d, f'{p.t["how"]} | {p.t["name"]}', p.t["aboutpage"][0][1], body)


def write(path: str, text: str) -> None:
    file = OUT / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    services = core.load()
    if bad := core.problems(services, TODAY):
        print("\n".join(bad))
        return 1
    d = Data(services)
    if bare := [s["id"] for s in d.services if not picture(s, d, Page("ko", ""), False)]:
        print("no picture:", ", ".join(bare))
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)
    write(".nojekyll", "")
    paths: list[str] = []

    def page(path: str, render: Callable[[Page], str]) -> None:
        for lang in LANGS:
            p = Page(lang, path)
            write(p.full + "index.html", render(p))
            paths.append(p.full)

    page("", lambda p: home(d, p))
    page("about/", lambda p: about(d, p))
    for key in [k for k, v in d.charts.items() if v] + (["apps/pc"] if d.pc else []):
        page(key + "/", lambda p: chart_page(key, d, p))
    if d.content:
        page("content/", lambda p: content_page(d, p))
    for s in d.services:
        page(f's/{s["id"]}/', lambda p: record(s, d, p))
    lost = "".join(f'<h1 lang="{x}">{T[x]["lost"]}</h1><p><a class="go" lang="{x}" href="{SITE}{"en/" if x == "en" else ""}">{T[x]["home"]}</a></p>' for x in LANGS)
    write("404.html", f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="robots" content="noindex"><title>{T["ko"]["lost"]}</title><link rel="stylesheet" href="{SITE}style.css"><main class="wrap prose">{lost}</main></html>')
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{SITE}{x}</loc><lastmod>{TODAY}</lastmod></url>" for x in paths) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    print(f"{len(d.services)} listed, {len(paths)} pages;", ", ".join(f"{k} {len(v)}" for k, v in d.charts.items()), f"; waiting {len(d.waiting)}, content {len(d.content)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

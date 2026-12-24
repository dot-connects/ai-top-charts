"""Build the static site into docs/ (served by GitHub Pages). Usage: python build.py"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import core
from words import T, UNIT

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
SITE = "https://dot-connects.github.io/watdagam/"
REPO = "https://github.com/dot-connects/watdagam"
TODAY = datetime.now(timezone(timedelta(hours=9))).date()
LANGS = ("ko", "en")
esc = html.escape

BOARDS: dict[str, tuple[str, ...]] = {
    "visits": ("cumulative_visitors",),
    "users": ("cumulative_users", "members"),
    "peak": ("daily_peak",),
    "downloads": ("downloads", "play_installs_floor"),
    "sales": ("copies_sold",),
    "plays": ("plays",),
    "revenue": ("revenue_krw",),
    "revenue-usd": ("revenue_usd",),
}
KINDS = {"web": "sites", "app": "apps", "game": "games"}


class Page:
    """One output page: knows its language and depth so every link stays relative."""

    def __init__(self, lang: str, path: str) -> None:
        self.lang, self.path, self.t = lang, path, T[lang]
        full = ("en/" if lang == "en" else "") + path
        self.full = full
        self.up = "../" * full.count("/")

    def link(self, path: str = "") -> str:
        return (self.up + ("en/" if self.lang == "en" else "") + path) or "./"

    def asset(self, path: str) -> str:
        return self.up + path


def pick(s: dict, key: str, lang: str) -> str:
    return str((s.get(key + "En") if lang == "en" else s.get(key)) or s.get(key) or "")


def number(value: float, lang: str) -> str:
    return core.korean_number(value) if lang == "ko" else core.english_number(value)


def month(as_of: str, lang: str) -> str:
    y, m = as_of[:7].split("-")
    if lang == "ko":
        return f"{y}년 {int(m)}월"
    return f"{date(int(y), int(m), 1):%b} {y}"


def day(as_of: str, lang: str) -> str:
    d = date.fromisoformat(as_of)
    if d.year == TODAY.year:
        return f"{d.month}월 {d.day}일" if lang == "ko" else f"{d.day} {d:%b}"
    return f"{d.year}년 {d.month}월 {d.day}일" if lang == "ko" else f"{d.day} {d:%b %Y}"


def days_open(s: dict, f: dict) -> int | None:
    """Days from launch to the figure, only when both dates are exact."""
    if len(s.get("launched") or "") != 10 or len(f["asOf"]) != 10 or f["trust"] == "store":
        return None
    n = (date.fromisoformat(f["asOf"]) - date.fromisoformat(s["launched"])).days
    return n if 0 < n <= 365 else None


def is_old(as_of: str) -> bool:
    y, m = map(int, as_of[:7].split("-"))
    return (TODAY.year - y) * 12 + TODAY.month - m > 6


def seal(trust: str, p: Page) -> str:
    return f'<span class="seal {trust}">{p.t["trust"][trust]}</span>'


def money(f: dict, lang: str) -> str:
    n = number(f["value"], lang)
    if f["metric"] == "revenue_krw":
        return f"{n}원" if lang == "ko" else f"₩{n}"
    return f"{n}달러" if lang == "ko" else f"${n}"


def amount(f: dict, lang: str, exact: bool = False) -> str:
    """The figure as text. Over a million, odd digits are cut to a floor and marked "+" unless `exact`."""
    if not exact and f["metric"] in core.SIZE and f["value"] >= 1_000_000 and f["value"] % 10_000:
        return number(f["value"] // 10_000 * 10_000, lang) + "+"
    if f["metric"].startswith("revenue"):
        return money(f, lang)
    if f["metric"] == "play_installs_floor":
        return number(f["value"], lang) + "+"
    return number(f["value"], lang) + UNIT[lang][f["metric"]][1]


JEONG = ("M3 4H29", "M16 4V29", "M16 16H26", "M8 15V29", "M2 29H30")  # stroke order of the character used for counting
GATE = ("M5 3V29", "M12 4V30", "M19 3V29", "M26 4V30", "M1 24L31 9")


def strokes(count: int, lang: str, dark: int | None = None) -> str:
    """`count` strokes in groups of five. The first `dark` are inked, the rest are left pale."""
    paths = JEONG if lang == "ko" else GATE
    dark = count if dark is None else dark
    marks = []
    for i in range(0, count, 5):
        tilt = (i * 7 % 11) - 5
        ink, pale = "", ""
        for k in range(min(5, count - i)):
            if i + k < dark:
                ink += paths[k]
            else:
                pale += paths[k]
        marks.append(f'<svg viewBox="0 0 32 33" style="transform:rotate({tilt * .7:.1f}deg)">'
                     + (f'<path class="pale" d="{pale}"/>' if pale else "") + (f'<path d="{ink}"/>' if ink else "") + "</svg>")
    return f'<span class="tally" aria-hidden="true">{"".join(marks)}</span>'


def tally(value: float, p: Page) -> str:
    """The figure counted by hand in fives. One stroke is a power of ten; leftovers are not drawn."""
    unit = 1
    while value / (unit * 10) >= 10:
        unit *= 10
    count = int(value // unit)
    if count < 5:
        return ""
    return f'{strokes(count, p.lang)}<p class="tallynote">{p.t["tally"].format(n=number(unit, p.lang))}</p>'


Bar = tuple[str, int, int, str]  # name, how many products, how many passed the mark, link


def chart(bars: list[Bar], p: Page) -> str:
    """One stroke per product; inked strokes had 100,000 people or more."""
    rows = "".join(f'<li><a href="{href}">{esc(name)}</a><span class="ratio">{p.t["ratio"].format(n=n, k=k)}</span>{strokes(n, p.lang, k)}</li>'
                   for name, n, k, href in bars)
    return f'<div class="chart"><ul>{rows}</ul><p class="tallynote">{p.t["chartnote"]}</p></div>'


def bars_for(services: list[dict], p: Page, names: list[tuple[str, str]], test, path: str) -> list[Bar]:
    out = []
    for key, name in names:
        group = [s for s in services if test(s, key)]
        out.append((name, len(group), sum(core.people(s) >= 100_000 for s in group), p.link(f"{path}{key}/")))
    return out


def label(f: dict, lang: str) -> str:
    return pick(f, "label", lang) or UNIT[lang][f["metric"]][0]


def figure(f: dict, p: Page) -> str:
    return f'<span class="num">{amount(f, p.lang)}</span><span class="unit">{esc(label(f, p.lang))}</span>'


def when(as_of: str, p: Page, tag: bool = False) -> str:
    old = f' <span class="old">{p.t["old"]}</span>' if tag and is_old(as_of) else ""
    return f'<span><time datetime="{as_of}">{month(as_of, p.lang)}</time>{old}</span>'


def row(s: dict, f: dict | None, p: Page, place: int | None = None, top: float | None = None,
        what: str = "", mark: str = "") -> str:
    rank = f'<span class="place">{place}</span>' if place else ""
    fig = figure(f, p) if f else f'<span class="unit">{p.t["nofigure"]}</span>'
    proof = f'{seal(f["trust"], p)}{when(f["asOf"], p)}' if f else ""
    if mark:
        proof = f'<span class="fresh">{esc(mark)}</span>{proof}'
    bar = f'<div class="bar" style="width:{max(f["value"] / top * 100, .4):.2f}%"></div>' if f and top else ""
    region = "kr" if s.get("country") == "KR" else "world"
    return (f'<li class="row" data-kind="{s["kind"]}" data-region="{region}"><h3>{rank}<a href="{p.link("s/" + s["id"] + "/")}">'
            f'{esc(pick(s, "name", p.lang))}</a></h3><p class="what">{esc(what or pick(s, "oneLiner", p.lang))}</p>'
            f'<p class="fig">{fig}</p><div class="proof">{proof}</div>{bar}</li>')


def shell(p: Page, title: str, desc: str, body: str, *, og: str = "og/home", data: dict | None = None, nav: str = "") -> str:
    t = p.t
    other = "en" if p.lang == "ko" else "ko"
    alt = {"ko": SITE + p.path, "en": SITE + "en/" + p.path}
    links = "".join(f'<a href="{p.link(path)}"{" aria-current=page" if nav == key else ""}>{t["nav"][key]}</a>'
                    for key, path in (("home", ""), ("stories", "ideas/"), ("boards", "boards/visits/"), ("how", "how/")))
    ld = f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>' if data else ""
    switch = Page(p.lang, p.path).up + ("en/" if other == "en" else "") + p.path or "./"
    return f"""<!doctype html>
<html lang="{p.lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{alt[p.lang]}"><link rel="alternate" hreflang="ko" href="{alt["ko"]}"><link rel="alternate" hreflang="en" href="{alt["en"]}"><link rel="alternate" hreflang="x-default" href="{alt["en"]}">
<link rel="alternate" type="application/rss+xml" title="{t["brand"]}" href="{p.link("feed.xml")}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{t["brand"]}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{alt[p.lang]}"><meta property="og:image" content="{SITE}{og}-{p.lang}.png"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#dbe6dd"><link rel="icon" href="{p.asset("favicon.svg")}" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&amp;family=Nanum+Pen+Script&amp;family=Gaegu:wght@700&amp;family=Single+Day&amp;display=swap">
<link rel="stylesheet" href="{p.asset("style.css")}">{ld}</head><body>
<a class="skip" href="#main">{t["skip"]}</a>
<header class="wrap top"><a class="brand" href="{p.link()}">{t["brand"]}</a><nav>{links}<a href="{switch}" hreflang="{other}" lang="{other}">{t["switch"]}</a></nav></header>
<main class="wrap" id="main">{body}</main>
<footer class="wrap"><p>{t["foot"]}</p><p><a href="{p.link("how/")}#fix">{t["fix"]}</a>, <a href="{REPO}">GitHub</a>, <a href="{p.link("feed.xml")}">RSS</a>, <a href="{p.asset("services.json")}" download>{t["data"]}</a></p></footer>
<script src="{p.asset("app.js")}" defer></script></body></html>"""


def tabs(items: Iterable[tuple[str, str, bool]]) -> str:
    return '<div class="tabs">' + "".join(
        f'<a href="{href}"{" aria-current=page" if on else ""}>{label}</a>' for label, href, on in items) + "</div>"


def order_key(s: dict) -> tuple:
    f = core.headline(s)
    return (f["metric"] not in core.PEOPLE, -f["value"]) if f else (True, 0)


def ledger(group: list[dict], p: Page, mark=None) -> str:
    """Rows with people first; a divider before products known only by plays, downloads or sales."""
    counted = [s for s in group if (f := core.headline(s)) and f["metric"] in core.PEOPLE]
    times = [s for s in group if (f := core.headline(s)) and f["metric"] not in core.PEOPLE]
    rest = [s for s in group if not core.headline(s)]

    def draw(items: list[dict]) -> str:
        return "".join(row(s, core.headline(s), p, mark=mark(s) if mark else "") for s in sorted(items, key=order_key))

    split = f'<li class="split">{p.t["times"]}</li>' if counted and times else ""
    return f'<ol class="rows">{draw(counted)}{split}{draw(times)}{draw(rest)}</ol>'


def filter_tabs(key: str, values: tuple[str, ...], p: Page) -> str:
    return f'<div class="tabs" data-filter="{key}">' + "".join(
        f'<button type="button" value="{v}" aria-pressed="{"false" if v else "true"}">{p.t[key][v]}</button>' for v in values) + "</div>"


def crowd(s: dict) -> dict:
    """The figure behind core.people()."""
    return next(f for f in s["figures"] if f["metric"] in core.PEOPLE and f["trust"] != "retold" and int(f["value"]) == core.people(s))


def million_club(services: list[dict]) -> list[dict]:
    return sorted((s for s in services if core.people(s) >= 1_000_000), key=lambda s: -core.people(s))


def recent(services: list[dict], p: Page) -> str:
    """Newest figures in the press, so a returning visitor sees what changed."""
    t = p.t
    found = [(f, s) for s in services for f in s["figures"] if f["trust"] == "press" and f["metric"] in core.SIZE and len(f["asOf"]) == 10]
    found.sort(key=lambda r: (r[0]["asOf"], r[0]["value"]), reverse=True)
    seen: set[str] = set()
    rows = ""
    for f, s in found:
        if s["id"] in seen or len(seen) == 5:
            continue
        seen.add(s["id"])
        rows += (f'<li><a href="{p.link("s/" + s["id"] + "/")}">{esc(pick(s, "name", p.lang))}</a><b>{amount(f, p.lang)}</b>'
                 f'<span>{esc(label(f, p.lang))}, {day(f["asOf"], p.lang)}</span></li>')
    return (f'<section class="sheet"><div class="finding"><h2>{t["recent"]}</h2><ol class="club">{rows}</ol>'
            f'<p class="tallynote"><a href="{p.link("new/")}">{t["seenew"]}</a></p></div></section>')


def home(services: list[dict], p: Page) -> str:
    t, f = p.t, findings(services)
    sized = [s for s in services if core.headline(s)]
    top = "".join(f'<li><a href="{p.link("s/" + s["id"] + "/")}">{esc(pick(s, "name", p.lang))}</a><b>{amount(crowd(s), p.lang)}</b>'
                  f'<span><mark>{esc(pick(s, "buildTime", p.lang) or t["unknown"])}</mark> {esc(label(crowd(s), p.lang))}</span></li>' for s in million_club(services)[:5])
    doors = "".join(f'<li><a href="{p.link(path)}"><b>{name}</b><span>{note.format(**f)}</span></a></li>'
                    for (name, note), path in zip(t["doors"], ("ideas/", "makers/", "build-time/", "tools/")))
    parts = [f'<section class="sheet"><div class="head"><h1>{t["h1"]}</h1><p>{t["lead"].format(n=len(services), f=len(sized))}</p></div>'
             f'<div class="finding"><p class="say">{t["say"].format(**f)}</p><ol class="club">{top}</ol>'
             f'<p class="tallynote">{t["bias"]} <a href="{p.link("build-time/")}">{t["seeall"]}</a></p></div>'
             f'<ul class="doors">{doors}</ul></section>{recent(services, p)}<section class="sheet" id="list">'
             f'<div class="filters">{filter_tabs("region", ("", "kr", "world"), p)}{filter_tabs("kind", ("", "web", "app", "game"), p)}</div>'
             f'<input class="search" type="search" hidden placeholder="{t["search"]}" aria-label="{t["search"]}"><p class="aside" id="none" hidden>{t["none"]}</p>']
    groups = [(t["tier"][floor], [s for s in sized if core.tier(s) == floor], floor >= 100_000) for floor in core.TIERS]
    groups.append((t["waiting"], [s for s in services if not core.headline(s)], False))
    for name, group, is_open in groups:
        if group:
            parts.append(f'<details data-group{" open" if is_open else ""}><summary class="group"><h2>{name}</h2><span data-count>{t["count"].format(n=len(group))}</span></summary>{ledger(group, p)}</details>')
    parts.append("</section>")
    data = {"@context": "https://schema.org", "@type": "Dataset", "name": t["title"], "description": t["desc"],
            "url": SITE + p.full, "dateModified": TODAY.isoformat(), "isAccessibleForFree": True,
            "creator": {"@type": "Organization", "name": t["brand"], "url": SITE},
            "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "services.json"}}
    return shell(p, t["title"], t["desc"], "".join(parts), data=data, nav="home")


def board_page(key: str, services: list[dict], boards: dict[str, list], p: Page) -> str:
    t, rows = p.t, boards[key]
    nav = tabs((t["board"][k], p.link(f"boards/{k}/"), k == key) for k in boards)
    items = "".join(row(s, f, p, place, rows[0][2]["value"]) for place, s, f in rows)
    body = (f'<section class="sheet"><div class="head"><h1>{t["boardh1"][key]}</h1><p>{t["boardnote"][key]}</p></div>{nav}'
            f'<ol class="rows">{items}</ol></section>')
    data = {"@context": "https://schema.org", "@type": "ItemList", "name": t["boardh1"][key], "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": pick(s, "name", p.lang), "url": SITE + ("en/" if p.lang == "en" else "") + f's/{s["id"]}/'}
        for i, (_, s, _) in enumerate(rows)]}
    return shell(p, f'{t["boardh1"][key]} | {t["brand"]}', t["boardnote"][key], body, data=data, nav="boards")


def kind_page(kind: str, services: list[dict], p: Page) -> str:
    t = p.t
    group = sorted((s for s in services if s["kind"] == kind), key=order_key)
    body = (f'<section class="sheet"><div class="head"><h1>{t["kindh1"][kind]}</h1><p>{t["kindnote"].format(n=len(group))}</p></div>'
            f'<ol class="rows">{"".join(row(s, core.headline(s), p) for s in group)}</ol></section>')
    return shell(p, f'{t["kindh1"][kind]} | {t["brand"]}', t["kindnote"].format(n=len(group)), body)


def record(s: dict, services: list[dict], boards: dict[str, list], p: Page) -> str:
    t, lang, top = p.t, p.lang, core.headline(s)
    name = pick(s, "name", lang)
    if top:
        big = (f'<div class="big">{figure(top, p)}<div class="proof">{seal(top["trust"], p)}{when(top["asOf"], p, True)}'
               f'<a href="{esc(top["sourceUrl"])}" rel="noopener">{esc(pick(top, "sourceName", lang))}</a>{f"<span>{t['dayno'].format(n=n)}</span>" if (n := days_open(s, top)) else ""}</div>{tally(top["value"], p)}</div>')
    else:
        big = f'<div class="big"><p>{t["norecord"]} <a href="{p.link("how/")}#fix">{t["tellus"]}</a></p></div>'
    ev = s["aiEvidence"]
    known_tools = tool_names(services)
    family = [(x, core.TOOL_FAMILY.get(x, x)) for x in s.get("aiTools") or []]
    tools = ", ".join(f'<a href="{p.link("tools/" + slug(name) + "/")}">{esc(x)}</a>' if name in known_tools else esc(x) for x, name in family)
    maker, built = pick(s, "makerNote", lang), pick(s, "buildTime", lang)

    def to(path: str, text: str) -> str:
        return f'<a href="{p.link(path)}">{esc(text)}</a>' if text else ""

    fields = [(t["f"]["original"], esc(s.get("original") or "")), (t["f"]["kind"], to(KINDS[s["kind"]] + "/", t["kind1"][s["kind"]])),
              (t["f"]["idea"], to(f"ideas/{s['theme']}/", t["theme"][s["theme"]][0]) if s.get("theme") else ""),
              (t["f"]["maker"], to(f"makers/{s['makerType']}/", maker) if s.get("makerType") else esc(maker)),
              (t["f"]["ai"], f'<a href="{esc(ev["url"])}" rel="noopener">{t["ai"][ev["level"]]}</a>'), (t["f"]["tools"], tools),
              (t["f"]["time"], to(f"build-time/{s['buildSpan']}/", built) if s.get("buildSpan") else esc(built)),
              (t["f"]["open"], month(s["launched"], lang) if s.get("launched") else ""),
              (t["f"]["spread"], to(f"spread/{s['spreadVia'][0]}/", pick(s, "spread", lang)) if s.get("spreadVia") else esc(pick(s, "spread", lang)))]
    places = [f'<a href="{p.link(f"boards/{k}/")}">{t["placed"].format(board=t["board"][k], n=place)}</a>'
              for k, rows in boards.items() for place, other, _ in rows if other["id"] == s["id"] and place <= 10]
    fields.append((t["f"]["place"], ", ".join(places)))
    table = '<table class="form">' + "".join(f"<tr><th scope=row>{k}</th><td>{v}</td></tr>" for k, v in fields if v) + "</table>"
    log = "".join(f'<li><time datetime="{f["asOf"]}">{month(f["asOf"], lang)}</time><div><b>{amount(f, lang, exact=True)}</b>'
                  f'<small>{esc(label(f, lang))}{" (" + esc(pick(f, "scope", lang)) + ")" if f.get("scope") else ""}, <a href="{esc(f["sourceUrl"])}" rel="noopener">{esc(pick(f, "sourceName", lang))}</a></small></div>{seal(f["trust"], p)}</li>'
                  for f in sorted(s["figures"], key=lambda f: (f is top, f["asOf"]), reverse=True))
    buttons = [(s.get("url"), t["visit"]), ((s.get("stores") or {}).get("ios"), "App Store"), ((s.get("stores") or {}).get("play"), "Google Play"), ((s.get("stores") or {}).get("steam"), "Steam")]
    acts = "".join(f'<a class="button{" quiet" if i else ""}" href="{esc(u)}" rel="noopener">{label}</a>' for i, (u, label) in enumerate(b for b in buttons if b[0]))
    state = ""
    if s.get("closed"):
        state = f'<p class="note">{t["closed"].format(day=month(s["closed"], lang))}</p>'
        acts = ""
    elif s.get("url") and s.get("urlStatus") not in (200, None):
        state = f'<p class="note">{t["down"].format(day=day(s.get("checkedAt") or TODAY.isoformat(), lang))}</p>'
        acts = "".join(f'<a class="button quiet" href="{esc(u)}" rel="noopener">{text}</a>' for u, text in buttons[1:] if u)
    if not acts and not state:
        state = f'<p class="note">{esc(pick(s, "linkNote", lang)) or t["nolink"]}</p>'
    page_url = SITE + p.full
    cite = ""
    if top:
        cite_text = t["citetext"].format(name=name, label=label(top, lang), value=amount(top, lang), month=month(top["asOf"], lang), source=pick(top, "sourceName", lang), url=page_url)
        badge = f'<a href="{page_url}"><img src="{SITE}badge/{s["id"]}-{lang}.svg" alt="{esc(name)} | {t["brand"]}" height="44"></a>'
        cite = (f'<h2>{t["cite"]}</h2><textarea class="quote" rows="3" readonly aria-label="{t["cite"]}">{esc(cite_text)}</textarea>'
                f'<button class="button quiet" type="button" data-copy>{t["copy"]}</button>'
                f'<h2>{t["badge"]}</h2><p>{t["badgenote"]}</p><p><img src="{p.asset("badge/" + s["id"] + "-" + lang + ".svg")}" alt="" height="44"></p>'
                f'<textarea class="quote" rows="3" readonly aria-label="{t["badge"]}">{esc(badge)}</textarea><button class="button quiet" type="button" data-copy>{t["copy"]}</button>')
    near = sorted((o for o in services if o["id"] != s["id"] and (o.get("theme") == s["theme"] if s.get("theme") else o["category"] == s["category"]) and core.headline(o)), key=order_key)[:5]
    more = f'<section class="sheet"><div class="group"><h2>{t["near"]}</h2></div><ol class="rows">{"".join(row(o, core.headline(o), p) for o in near)}</ol></section>' if near else ""
    detail = (s.get("detailEn") if lang == "en" else s.get("detail")) or []
    links = "".join(f'<li><a href="{esc(x["url"])}" rel="noopener">{esc(pick(x, "title", lang))}</a></li>' for x in s.get("links") or [])
    issue = f"{REPO}/issues/new?template=fix.yml&title={esc(s['id'])}"
    body = (f'<article class="sheet record"><div class="head"><h1>{esc(name)}</h1><p>{esc(pick(s, "oneLiner", lang))}</p></div><div class="pair">{big}{table}</div>'
            f'<div class="body">{state}{f"""<div class="actions">{acts}</div>""" if acts else ""}<p>{esc(pick(s, "story", lang))}</p>'
            + (f'<p class="note">{esc(pick(s, "caveat", lang))}</p>' if s.get("caveat") else "")
            + "".join(f'<h2>{esc(x["h"])}</h2><p>{esc(x["p"])}</p>' for x in detail)
            + (f'<h2>{t["log"]}</h2><ol class="log">{log}</ol>' if log else "")
            + (f'<h2>{t["read"]}</h2><ul>{links}</ul>' if links else "")
            + f'</div></article>{more}<section class="sheet"><div class="body">{cite}<h2>{t["wrong"]}</h2><p>{t["wrongnote"]} <a href="{issue}">{t["fix"]}</a></p></div></section>')
    bits = []
    if top:
        bits.append(f"{label(top, lang)} {amount(top, lang)}" if lang == "ko" else f"{amount(top, lang)} {label(top, lang)}")
    if built:
        bits.append(t["builtin"].format(time=built if lang == "ko" else built[0].lower() + built[1:]))
    title = f"{name}: " + ", ".join(bits if top else [pick(s, "oneLiner", lang)] + bits)
    desc = f'{pick(s, "oneLiner", lang)}. {pick(s, "story", lang)}'
    if len(desc) > 155:
        desc = desc[:154].rsplit(" ", 1)[0] + "…"
    org = {"@type": "Organization", "name": t["brand"], "url": SITE}
    about = {"@type": "WebSite" if s["kind"] == "web" else "SoftwareApplication", "name": name}
    if s.get("url"):
        about["url"] = s["url"]
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": t["brand"], "item": SITE + ("en/" if lang == "en" else "")},
            {"@type": "ListItem", "position": 2, "name": name, "item": page_url}]},
        {"@type": "Article", "headline": title[:110], "description": desc, "inLanguage": lang, "url": page_url,
         "image": f'{SITE}og/{s["id"]}-{lang}.png', "datePublished": s["addedAt"], "dateModified": s.get("checkedAt") or s["addedAt"],
         "author": org, "publisher": org, "about": about}]}
    return shell(p, f'{title} | {t["brand"]}', desc, body, og=f"og/{s['id']}", data=data)


def story_tabs(on: str, p: Page) -> str:
    return tabs((p.t["story"][k], p.link(path), k == on) for k, path in (("ideas", "ideas/"), ("makers", "makers/"), ("built", "build-time/"), ("tools", "tools/"), ("spread", "spread/"), ("new", "new/")))


def findings(services: list[dict]) -> dict[str, int]:
    """Numbers used in sentences. They count people only, never plays or downloads."""
    million = million_club(services)
    quick = [s for s in services if s.get("buildSpan") == "day"]
    other = [s for s in services if s.get("makerType") == "other"]
    dev = [s for s in services if s.get("makerType") == "developer"]

    def big(group: list[dict]) -> int:
        return sum(core.people(s) >= 100_000 for s in group)

    return {"m": len(million), "mw": sum(s.get("buildSpan") in ("day", "week") for s in million),
            "a": len(quick), "b": big(quick), "d": len(other), "e": big(other), "g": len(dev), "h": big(dev),
            "c": sum("text" in (s.get("spreadVia") or []) for s in services), "t": sum(bool(s.get("aiTools")) for s in services),
            "cl": sum("Claude" in core.tools(s) for s in services), "i": len(core.THEMES)}


def slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def tool_names(services: list[dict]) -> list[str]:
    counts = Counter(name for s in services for name in core.tools(s))
    return [name for name, n in counts.most_common() if n >= 5]


def story_rows(group: list[dict], p: Page, mark, what, limit: int | None = None) -> str:
    group = sorted(group, key=order_key)[:limit]
    if what:
        return '<ol class="rows">' + "".join(row(s, core.headline(s), p, what=what(s)) for s in group) + "</ol>"
    return ledger(group, p, mark)


def story_page(key: str, services: list[dict], p: Page, path: str, names: list[tuple[str, str]], test, notes: list[str],
               about: dict[str, str] | None = None, mark=None, what=None) -> str:
    """A question, one chart, and the three largest products behind each bar."""
    t = p.t
    intro = "".join(f"<p>{n}</p>" for n in notes)
    parts = [f'<section class="sheet"><div class="head"><h1>{t[key + "h1"]}</h1>{intro}</div>{story_tabs(key, p)}{chart(bars_for(services, p, names, test, path), p)}']
    for k, name in names:
        group = [s for s in services if test(s, k)]
        extra = f'<p class="aside">{about[k]}</p>' if about else ""
        more = f'<p class="more"><a href="{p.link(f"{path}{k}/")}">{t["allof"].format(name=esc(name), n=len(group))}</a></p>' if len(group) > 3 else ""
        parts.append(f'<div class="group" id="{k}"><h2><a href="{p.link(f"{path}{k}/")}">{esc(name)}</a></h2><span>{t["count"].format(n=len(group))}</span></div>{extra}{story_rows(group, p, mark, what, 3)}{more}')
    return shell(p, f'{t[key + "title"]} | {t["brand"]}', notes[0], "".join(parts) + "</section>", nav="stories", og=f"og/{path.strip('/')}")


def story_part(key: str, k: str, services: list[dict], p: Page, path: str, names: list[tuple[str, str]], test, notes: list[str],
               about: dict[str, str] | None = None, mark=None, what=None) -> str:
    """Every product behind one bar."""
    t, lang = p.t, p.lang
    name = dict(names)[k]
    group = sorted((s for s in services if test(s, k)), key=order_key)
    title = t["part"][key].format(name=name, n=len(group))
    big = sum(core.people(s) >= 100_000 for s in group)
    facts = [about[k]] if about else []
    facts.append(t["partbig"].format(n=len(group), k=big) if big else t["partnone"])
    top = next((s for s in group if core.people(s)), None)
    if top:
        facts.append(t["parttop"].format(name=esc(pick(top, "name", lang)), label=esc(label(crowd(top), lang)), value=amount(crowd(top), lang)))
    others = tabs((n, p.link(f"{path}{x}/"), x == k) for x, n in names)
    body = (f'<section class="sheet"><div class="head"><p class="back"><a href="{p.link(path)}">{t[key + "h1"]}</a></p><h1>{esc(title)}</h1><p>{" ".join(facts)}</p></div>'
            f'{others}{story_rows(group, p, mark, what)}</section>')
    data = {"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": pick(s, "name", lang), "url": SITE + ("en/" if lang == "en" else "") + f's/{s["id"]}/'} for i, s in enumerate(group)]}
    return shell(p, f'{title} | {t["brand"]}', re.sub("<[^>]+>", "", " ".join(facts)), body, nav="stories", og=f"og/{path.strip('/')}", data=data)


def stories(services: list[dict], p: Page) -> dict[str, dict]:
    """Every story page as arguments for story_page; share images are drawn from the same list."""
    t, f, lang = p.t, findings(services), p.lang
    return {
        "ideas": dict(path="ideas/", names=[(k, t["theme"][k][0]) for k in core.THEMES], test=lambda s, k: s.get("theme") == k,
                      notes=[t["ideasnote"].format(**f), t["bias0"]], about={k: t["theme"][k][1] for k in core.THEMES},
                      mark=lambda s: pick(s, "buildTime", lang)),
        "makers": dict(path="makers/", names=[(k, t["maker"][k]) for k in core.MAKERS], test=lambda s, k: s.get("makerType") == k,
                       notes=[t["makersnote"].format(**f), t["makerrule"]], mark=lambda s: pick(s, "makerNote", lang)),
        "built": dict(path="build-time/", names=[(k, t["span"][k]) for k in core.SPANS], test=lambda s, k: s.get("buildSpan") == k,
                      notes=[t["builtnote"].format(**f), t["bias"] + " " + t["spanrule"]], mark=lambda s: pick(s, "buildTime", lang)),
        "tools": dict(path="tools/", names=[(slug(n), n) for n in tool_names(services)], test=lambda s, k: k in [slug(x) for x in core.tools(s)],
                      notes=[t["toolsnote"].format(**f), t["toolsrule"]], mark=lambda s: ", ".join(s.get("aiTools") or [])),
        "spread": dict(path="spread/", names=[(k, t["via"][k]) for k in core.CHANNELS], test=lambda s, k: k in (s.get("spreadVia") or []),
                       notes=[t["spreadnote"].format(**f)], what=lambda s: pick(s, "spread", lang)),
    }


def new_page(services: list[dict], p: Page) -> str:
    """Every record in the order it happened, newest month first."""
    t = p.t
    months: dict[str, list[tuple[dict, dict]]] = {}
    for s in services:
        for f in s["figures"]:
            if f["trust"] == "store":
                continue
            months.setdefault(f["asOf"][:7], []).append((s, f))
    parts = [f'<section class="sheet"><div class="head"><h1>{t["newh1"]}</h1><p>{t["newnote"]}</p></div>{story_tabs("new", p)}']
    for m in sorted(months, reverse=True):
        items = sorted(months[m], key=lambda r: (r[1]["metric"] not in core.SIZE, -r[1]["value"]))
        parts.append(f'<div class="group"><h2>{month(m, p.lang)}</h2></div><ol class="rows">' + "".join(row(s, f, p) for s, f in items) + "</ol>")
    return shell(p, f'{t["newh1"]} | {t["brand"]}', t["newnote"], "".join(parts) + "</section>", nav="stories")


def how_page(services: list[dict], p: Page) -> str:
    seals = Counter(f["trust"] for s in services if (f := core.headline(s)))
    mix = ", ".join(p.t["sealcount"].format(name=p.t["trust"][k], n=seals[k]) for k in core.TRUST_ORDER if seals[k])
    f = findings(services)
    facts = "".join(f'<textarea class="quote" rows="3" readonly aria-label="{p.t["facts"]}">{esc(x.format(**f, n=len(services), day=TODAY.isoformat(), url=SITE + p.full))}</textarea>'
                    f'<button class="button quiet" type="button" data-copy>{p.t["copy"]}</button>' for x in p.t["factlist"])
    press = f'<section class="sheet"><div class="body"><h2 id="facts">{p.t["facts"]}</h2><p>{p.t["factnote"]}</p>{facts}</div></section>'
    body = f'<article class="sheet"><div class="head"><h1>{p.t["howh1"]}</h1></div><div class="body">{p.t["how"].format(mix=mix, issue=REPO + "/issues/new?template=fix.yml", add=REPO + "/issues/new?template=add.yml")}</div></article>{press}'
    return shell(p, f'{p.t["howh1"]} | {p.t["brand"]}', p.t["howdesc"], body, nav="how")


def feed(services: list[dict], lang: str) -> str:
    t, prefix = T[lang], "en/" if lang == "en" else ""
    items = "".join(f'<item><title>{esc(pick(s, "name", lang))}: {esc(pick(s, "oneLiner", lang))}</title><link>{SITE}{prefix}s/{s["id"]}/</link><guid>{SITE}{prefix}s/{s["id"]}/</guid>'
                    f'<pubDate>{datetime.fromisoformat(s["addedAt"]).strftime("%a, %d %b %Y 00:00:00 +0900")}</pubDate><description>{esc(pick(s, "story", lang))}</description></item>'
                    for s in sorted(services, key=lambda s: s["addedAt"], reverse=True)[:40])
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{t["brand"]}</title><link>{SITE}{prefix}</link><description>{esc(t["desc"])}</description><language>{lang}</language>{items}</channel></rss>'


def badge(s: dict, f: dict, lang: str) -> str:
    title = f"{label(f, lang)}, {month(f['asOf'], lang)}"
    value = amount(f, lang)
    split = 72 if lang == "ko" else 96
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{split + 188}" height="44" viewBox="0 0 {split + 188} 44" role="img" aria-label="{esc(title)} {esc(value)}">'
            f'<rect x="1" y="1" width="{split + 186}" height="42" fill="#fcfefb" stroke="#0d5c3b" stroke-width="2"/><path d="M{split} 1v42" stroke="#0d5c3b"/>'
            f'<g font-family="IBM Plex Sans KR,Malgun Gothic,Apple SD Gothic Neo,sans-serif"><text x="{split / 2}" y="27" text-anchor="middle" font-size="13" font-weight="700" fill="#0d5c3b">{T[lang]["brand"]}</text>'
            f'<text x="{split + 10}" y="17" font-size="11" fill="#53655a">{esc(title)}</text><text x="{split + 10}" y="35" font-size="16" font-weight="700" fill="#1b3bb3">{esc(value)}</text></g></svg>')


def write(path: str, text: str) -> None:
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    services = core.load()
    bad = core.problems(services, TODAY)
    if bad:
        print("\n".join(bad))
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for f in (ROOT / "static").iterdir():
        shutil.copy(f, OUT / f.name)
    write(".nojekyll", "")
    boards = {k: core.board(services, m) for k, m in BOARDS.items()}
    boards = {k: rows for k, rows in boards.items() if len(rows) >= 3}
    paths: list[str] = []

    def page(lang: str, path: str, render) -> None:
        p = Page(lang, path)
        write(p.full + "index.html", render(p))
        paths.append(p.full)

    for lang in LANGS:
        page(lang, "", lambda p: home(services, p))
        page(lang, "new/", lambda p: new_page(services, p))
        for key, args in stories(services, Page(lang, "ideas/")).items():
            page(lang, args["path"], lambda p: story_page(key, services, p, **stories(services, p)[key]))
            for k, _ in args["names"]:
                page(lang, f"{args['path']}{k}/", lambda p: story_part(key, k, services, p, **stories(services, p)[key]))
        page(lang, "how/", lambda p: how_page(services, p))
        for k in boards:
            page(lang, f"boards/{k}/", lambda p: board_page(k, services, boards, p))
        for kind, slug in KINDS.items():
            page(lang, f"{slug}/", lambda p: kind_page(kind, services, p))
        for s in services:
            page(lang, f's/{s["id"]}/', lambda p: record(s, services, boards, p))
            top = core.headline(s)
            if top:
                write(f'badge/{s["id"]}-{lang}.svg', badge(s, top, lang))
        write(("en/" if lang == "en" else "") + "feed.xml", feed(services, lang))
    lost = "".join(f'<div class="body" lang="{lang}"><h1>{T[lang]["lost"]}</h1><p>{T[lang]["lostnote"]}</p><p><a class="button" href="{SITE}{"en/" if lang == "en" else ""}">{T[lang]["homelink"]}</a></p></div>' for lang in LANGS)
    write("404.html", f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="robots" content="noindex"><title>{T["ko"]["lost"]}</title><link rel="stylesheet" href="{SITE}style.css"><main class="wrap" style="padding-top:2rem"><div class="sheet">{lost}</div></main></html>')
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{SITE}{x}</loc><lastmod>{TODAY}</lastmod></url>" for x in paths) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    write("services.json", json.dumps([{k: v for k, v in s.items() if k != "notes"} for s in services], ensure_ascii=False, indent=1))
    import og
    og.draw_all(services, OUT / "og", label, amount, month, pick)
    for lang in LANGS:
        p = Page(lang, "ideas/")
        for key, args in stories(services, p).items():
            og.story(lang, T[lang][key + "h1"], bars_for(services, p, args["names"], args["test"], args["path"]), OUT / "og" / f"{args['path'].strip('/')}-{lang}.png")
        og.club(lang, T[lang]["say"].format(**findings(services)),
                [(pick(s, "name", lang), amount(crowd(s), lang), pick(s, "buildTime", lang) or T[lang]["unknown"]) for s in million_club(services)[:4]],
                OUT / "og" / f"home-{lang}.png")
    print(f"{len(services)} services, {len(paths)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())

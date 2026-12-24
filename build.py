"""Build the static site into docs/ (served by GitHub Pages). Usage: python build.py"""
from __future__ import annotations

import html
import json
import shutil
import sys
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


def amount(f: dict, lang: str) -> str:
    if f["metric"].startswith("revenue"):
        return money(f, lang)
    if f["metric"] == "play_installs_floor":
        return number(f["value"], lang) + "+"
    return number(f["value"], lang) + UNIT[lang][f["metric"]][1]


JEONG = ("M3 4H29", "M16 4V29", "M16 16H26", "M8 15V29", "M2 29H30")  # stroke order of the character used for counting
GATE = ("M5 3V29", "M12 4V30", "M19 3V29", "M26 4V30", "M1 24L31 9")


def tally(value: float, p: Page) -> str:
    """The figure counted by hand in fives. One stroke is a power of ten; leftovers are not drawn."""
    unit = 1
    while value / (unit * 10) >= 15:
        unit *= 10
    strokes = int(value // unit)
    if strokes < 5:
        return ""
    paths = JEONG if p.lang == "ko" else GATE
    marks = []
    for i in range(0, strokes, 5):
        tilt = (i * 7 % 11) - 5
        marks.append(f'<svg viewBox="0 0 32 33" style="transform:rotate({tilt * .7:.1f}deg)"><path d="{"".join(paths[:min(5, strokes - i)])}"/></svg>')
    return (f'<div class="tally" aria-hidden="true">{"".join(marks)}</div>'
            f'<p class="tallynote">{p.t["tally"].format(n=number(unit, p.lang))}</p>')


def label(f: dict, lang: str) -> str:
    return pick(f, "label", lang) or UNIT[lang][f["metric"]][0]


def figure(f: dict, p: Page) -> str:
    return f'<span class="num">{amount(f, p.lang)}</span><span class="unit">{esc(label(f, p.lang))}</span>'


def when(as_of: str, p: Page) -> str:
    old = f' <span class="old">{p.t["old"]}</span>' if is_old(as_of) else ""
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
                    for key, path in (("home", ""), ("boards", "boards/visits/"), ("stories", "ideas/"), ("how", "how/")))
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
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&amp;family=Nanum+Pen+Script&amp;family=Single+Day&amp;display=swap">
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


def home(services: list[dict], p: Page) -> str:
    t = p.t
    sized = [s for s in services if core.headline(s)]
    hooks = "".join(f'<li><a href="{p.link(path)}">{line.format(**findings(services))}</a></li>' for line, path in zip(t["hook"], ("makers/", "build-time/", "spread/")))
    parts = [f'<section class="sheet"><div class="head"><h1>{t["h1"]}</h1><p>{t["lead"].format(n=len(services), f=len(sized))}</p><ul class="hooks">{hooks}</ul></div>',
             '<div class="filters"><div class="tabs" data-filter="region">' + "".join(
                 f'<button type="button" value="{v}" aria-pressed="{"true" if not v else "false"}">{t["region"][v]}</button>' for v in ("", "kr", "world")) + "</div>",
             '<div class="tabs" data-filter="kind">' + "".join(
                 f'<button type="button" value="{v}" aria-pressed="{"true" if not v else "false"}">{t["kind"][v]}</button>' for v in ("", "web", "app", "game")) + "</div></div>",
             f'<input class="search" type="search" hidden placeholder="{t["search"]}" aria-label="{t["search"]}"><p class="aside" id="none" hidden>{t["none"]}</p>']
    for floor in core.TIERS:
        group = sorted((s for s in sized if core.tier(s) == floor), key=order_key)
        if group:
            parts.append(f'<div data-group><div class="group"><h2>{t["tier"][floor]}</h2><span data-count>{t["count"].format(n=len(group))}</span></div><ol class="rows">'
                         + "".join(row(s, core.headline(s), p) for s in group) + "</ol></div>")
    rest = [s for s in services if not core.headline(s)]
    if rest:
        parts.append(f'<details data-group><summary class="group"><h2>{t["waiting"]}</h2><span data-count>{t["count"].format(n=len(rest))}</span></summary><p class="aside">{t["waitingnote"]}</p><ol class="rows">'
                     + "".join(row(s, None, p) for s in rest) + "</ol></details>")
    parts.append("</section>")
    data = {"@context": "https://schema.org", "@type": "Dataset", "name": t["title"], "description": t["desc"],
            "url": SITE + p.full, "dateModified": TODAY.isoformat(), "isAccessibleForFree": True,
            "creator": {"@type": "Organization", "name": t["brand"], "url": SITE}}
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
        big = (f'<div class="big">{figure(top, p)}<div class="proof">{seal(top["trust"], p)}{when(top["asOf"], p)}'
               f'<a href="{esc(top["sourceUrl"])}" rel="noopener">{esc(pick(top, "sourceName", lang))}</a></div>{tally(top["value"], p)}</div>')
    else:
        big = f'<div class="big"><p>{t["norecord"]}</p></div>'
    ev = s["aiEvidence"]
    tools = f' ({esc(", ".join(s["aiTools"]))})' if s.get("aiTools") else ""
    fields = [(t["f"]["original"], esc(s.get("original") or "")), (t["f"]["kind"], t["kind1"][s["kind"]]),
              (t["f"]["maker"], esc(pick(s, "makerNote", lang) or (s.get("maker") or ""))),
              (t["f"]["ai"], f'<a href="{esc(ev["url"])}" rel="noopener">{t["ai"][ev["level"]]}</a>{tools}'),
              (t["f"]["time"], esc(pick(s, "buildTime", lang))),
              (t["f"]["open"], month(s["launched"], lang) if s.get("launched") else ""),
              (t["f"]["spread"], esc(pick(s, "spread", lang)))]
    places = [f'<a href="{p.link(f"boards/{k}/")}">{t["placed"].format(board=t["board"][k], n=place)}</a>'
              for k, rows in boards.items() for place, other, _ in rows if other["id"] == s["id"]]
    fields.append((t["f"]["place"], ", ".join(places)))
    table = '<table class="form">' + "".join(f"<tr><th scope=row>{k}</th><td>{v}</td></tr>" for k, v in fields if v) + "</table>"
    log = "".join(f'<li><time datetime="{f["asOf"]}">{month(f["asOf"], lang)}</time><div><b>{amount(f, lang)}</b>'
                  f'<small>{esc(label(f, lang))}{" (" + esc(pick(f, "scope", lang)) + ")" if f.get("scope") else ""}, <a href="{esc(f["sourceUrl"])}" rel="noopener">{esc(pick(f, "sourceName", lang))}</a></small></div>{seal(f["trust"], p)}</li>'
                  for f in sorted(s["figures"], key=lambda f: f["asOf"], reverse=True))
    buttons = [(s.get("url"), t["visit"]), ((s.get("stores") or {}).get("ios"), "App Store"), ((s.get("stores") or {}).get("play"), "Google Play")]
    acts = "".join(f'<a class="button{" quiet" if i else ""}" href="{esc(u)}" rel="noopener">{label}</a>' for i, (u, label) in enumerate(b for b in buttons if b[0]))
    state = ""
    if s.get("url") and s.get("urlStatus") not in (200, None):
        state = f'<p class="note">{t["down"].format(day=s.get("checkedAt", TODAY.isoformat()))}</p>'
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
    body = (f'<article class="sheet record"><div class="head"><h1>{esc(name)}</h1><p>{esc(pick(s, "oneLiner", lang))}</p></div>{big}{table}'
            f'<div class="body">{state}<div class="actions">{acts}</div><p>{esc(pick(s, "story", lang))}</p>'
            + (f'<p class="note">{esc(pick(s, "caveat", lang))}</p>' if s.get("caveat") else "")
            + "".join(f'<h2>{esc(x["h"])}</h2><p>{esc(x["p"])}</p>' for x in detail)
            + (f'<h2>{t["log"]}</h2><ol class="log">{log}</ol>' if log else "")
            + (f'<h2>{t["read"]}</h2><ul>{links}</ul>' if links else "")
            + f'{cite}<h2>{t["wrong"]}</h2><p>{t["wrongnote"]} <a href="{issue}">{t["fix"]}</a></p></div></article>{more}')
    if top:
        title = t["rectitle"].format(name=name, label=label(top, lang), value=amount(top, lang))
    else:
        title = name
    return shell(p, f'{title} | {t["brand"]}', pick(s, "story", lang)[:150], body, og=f"og/{s['id']}")


def story_tabs(on: str, p: Page) -> str:
    return tabs((p.t["story"][k], p.link(path), k == on) for k, path in (("ideas", "ideas/"), ("makers", "makers/"), ("built", "build-time/"), ("spread", "spread/"), ("new", "new/")))


def findings(services: list[dict]) -> dict[str, int]:
    quick = [s for s in services if s.get("buildSpan") == "day"]
    other = [s for s in services if s.get("makerType") == "other"]
    return {"d": len(other), "e": sum((core.tier(s) or 0) >= 100_000 for s in other), "a": len(quick), "b": sum((core.tier(s) or 0) >= 1_000_000 for s in quick),
            "c": sum("text" in (s.get("spreadVia") or []) for s in services)}


def ideas_page(services: list[dict], p: Page) -> str:
    t = p.t
    parts = [f'<section class="sheet"><div class="head"><h1>{t["ideah1"]}</h1><p>{t["ideanote"]}</p><p>{t["bias0"]}</p></div>{story_tabs("ideas", p)}']
    for theme in core.THEMES:
        group = sorted((s for s in services if s.get("theme") == theme), key=order_key)
        big = sum((core.tier(s) or 0) >= 100_000 for s in group)
        name, about = t["theme"][theme]
        parts.append(f'<div class="group" id="{theme}"><h2>{name}</h2><span>{t["themecount"].format(n=len(group), k=big)}</span></div><p class="aside">{about}</p><ol class="rows">'
                     + "".join(row(s, core.headline(s), p) for s in group) + "</ol>")
    return shell(p, f'{t["ideah1"]} | {t["brand"]}', t["ideanote"], "".join(parts) + "</section>", nav="stories")


def makers_page(services: list[dict], p: Page) -> str:
    t = p.t
    known = [s for s in services if s.get("makerType")]
    note = t["makernote"].format(n=len(known), **findings(services))
    parts = [f'<section class="sheet"><div class="head"><h1>{t["makerh1"]}</h1><p>{note}</p><p>{t["makerrule"]}</p></div>{story_tabs("makers", p)}']
    for kind in core.MAKERS:
        group = sorted((s for s in known if s["makerType"] == kind), key=order_key)
        parts.append(f'<div class="group"><h2>{t["maker"][kind]}</h2><span>{t["count"].format(n=len(group))}</span></div><ol class="rows">'
                     + "".join(row(s, core.headline(s), p, mark=pick(s, "makerNote", p.lang)) for s in group) + "</ol>")
    return shell(p, f'{t["makerh1"]} | {t["brand"]}', note, "".join(parts) + "</section>", nav="stories")


def built_page(services: list[dict], p: Page) -> str:
    t = p.t
    known = [s for s in services if s.get("buildSpan")]
    note = t["builtnote"].format(n=len(known), **findings(services))
    parts = [f'<section class="sheet"><div class="head"><h1>{t["builth1"]}</h1><p>{note}</p><p>{t["bias"]} {t["spanrule"]}</p></div>{story_tabs("built", p)}']
    for span in core.SPANS:
        group = sorted((s for s in known if s["buildSpan"] == span), key=order_key)
        parts.append(f'<div class="group"><h2>{t["span"][span]}</h2><span>{t["count"].format(n=len(group))}</span></div><ol class="rows">'
                     + "".join(row(s, core.headline(s), p, mark=pick(s, "buildTime", p.lang)) for s in group) + "</ol>")
    return shell(p, f'{t["builth1"]} | {t["brand"]}', note, "".join(parts) + "</section>", nav="stories")


def spread_page(services: list[dict], p: Page) -> str:
    t = p.t
    known = [s for s in services if s.get("spreadVia")]
    note = t["spreadnote"].format(n=len(known), a=findings(services)["c"])
    parts = [f'<section class="sheet"><div class="head"><h1>{t["spreadh1"]}</h1><p>{note}</p></div>{story_tabs("spread", p)}']
    for via in core.CHANNELS:
        group = sorted((s for s in known if via in s["spreadVia"]), key=order_key)
        parts.append(f'<div class="group"><h2>{t["via"][via]}</h2><span>{t["count"].format(n=len(group))}</span></div><ol class="rows">'
                     + "".join(row(s, core.headline(s), p, what=pick(s, "spread", p.lang)) for s in group) + "</ol>")
    return shell(p, f'{t["spreadh1"]} | {t["brand"]}', note, "".join(parts) + "</section>", nav="stories")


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


def how_page(p: Page) -> str:
    body = f'<article class="sheet"><div class="head"><h1>{p.t["howh1"]}</h1></div><div class="body">{p.t["how"].format(issue=REPO + "/issues/new?template=fix.yml", add=REPO + "/issues/new?template=add.yml")}</div></article>'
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
        page(lang, "ideas/", lambda p: ideas_page(services, p))
        page(lang, "makers/", lambda p: makers_page(services, p))
        page(lang, "build-time/", lambda p: built_page(services, p))
        page(lang, "spread/", lambda p: spread_page(services, p))
        page(lang, "how/", how_page)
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
    print(f"{len(services)} services, {len(paths)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())

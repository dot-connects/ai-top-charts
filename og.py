"""Share images (1200x630), one per record and language."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import core
from words import T

FONTS = Path(__file__).parent / "assets" / "fonts"
DESK, SHEET, FORM, INK, SOFT, PEN, SEAL = "#dbe6dd", "#fcfefb", "#0d5c3b", "#17211b", "#53655a", "#1b3bb3", "#cf2030"


@lru_cache
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def fit(draw: ImageDraw.ImageDraw, text: str, name: str, size: int, width: int) -> ImageFont.FreeTypeFont:
    f = font(name, size)
    while draw.textlength(text, font=f) > width and size > 24:
        size -= 4
        f = font(name, size)
    return f


def stamp(img: Image.Image, text: str, center: tuple[int, int]) -> None:
    f = font("IBMPlexSansKR-Bold.ttf", 40)
    w = int(f.getlength(text)) + 90
    layer = Image.new("RGBA", (w, 118), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((4, 4, w - 5, 113), outline=SEAL, width=6)
    d.text((w / 2, 59), text, font=f, fill=SEAL, anchor="mm")
    layer = layer.rotate(7, expand=True, resample=Image.Resampling.BICUBIC)
    img.paste(layer, (center[0] - layer.width // 2, center[1] - layer.height // 2), layer)


def wrap(d: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines = [""]
    for word in text.split():
        if lines[-1] and d.textlength(f"{lines[-1]} {word}", font=face) > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def card(lang: str, title: str, about: str, meta: str, value: str, trust: str | None) -> Image.Image:
    """Name, what it is, the figure, and who vouches. Without a figure the description takes its place."""
    img, d = frame()
    d.line((40, 160, 1160, 160), fill=FORM, width=5)
    d.line((40, 505, 1160, 505), fill="#a9c6b0", width=3)
    d.text((80, 100), title, font=fit(d, title, "IBMPlexSansKR-Bold.ttf", 62, 1040), fill=INK, anchor="lm")
    if trust:
        d.text((80, 205), about, font=fit(d, about, "IBMPlexSansKR-Medium.ttf", 36, 1040), fill=INK, anchor="lm")
        face = "SingleDay-Regular.ttf" if lang == "ko" else "Gaegu-Bold.ttf"
        d.text((76, 340), value, font=fit(d, value, face, 210, 760), fill=PEN, anchor="lm")
        d.text((80, 466), meta, font=fit(d, meta, "IBMPlexSansKR-Medium.ttf", 30, 1040), fill=SOFT, anchor="lm")
        stamp(img, T[lang]["trust"][trust], (990, 340))
    else:
        big = font("IBMPlexSansKR-Bold.ttf", 58)
        lines = wrap(d, about, big, 1000)
        for i, line in enumerate(lines):
            d.text((80, 333 + (i - (len(lines) - 1) / 2) * 78), line, font=big, fill=PEN, anchor="lm")
    d.text((80, 548), T[lang]["brand"], font=font("NanumPenScript-Regular.ttf", 58), fill=PEN, anchor="lm")
    d.text((1120, 548), T[lang]["ogline"], font=font("IBMPlexSansKR-Medium.ttf", 27), fill=SOFT, anchor="rm")
    return img


JEONG = (((3, 4), (29, 4)), ((16, 4), (16, 29)), ((16, 16), (26, 16)), ((8, 15), (8, 29)), ((2, 29), (30, 29)))
GATE = (((5, 3), (5, 29)), ((12, 4), (12, 30)), ((19, 3), (19, 29)), ((26, 4), (26, 30)), ((1, 24), (31, 9)))


def strokes(d: ImageDraw.ImageDraw, x: float, y: float, size: float, count: int, dark: int, lang: str) -> None:
    lines, k = (JEONG if lang == "ko" else GATE), size / 32
    for i in range(count):
        ox = x + (i // 5) * size * 1.3
        a, b = lines[i % 5]
        d.line((ox + a[0] * k, y + a[1] * k, ox + b[0] * k, y + b[1] * k), fill=PEN if i < dark else "#bfd0c4", width=max(2, int(size / 9)))


def frame() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (1200, 630), DESK)
    d = ImageDraw.Draw(img)
    d.rectangle((40, 40, 1160, 590), fill=SHEET, outline=FORM, width=5)
    return img, d


def story(lang: str, question: str, bars: list[tuple[str, int, int, str]], path: Path) -> None:
    """The chart from a story page: one stroke per product."""
    img, d = frame()
    d.text((80, 108), question, font=fit(d, question, "IBMPlexSansKR-Bold.ttf", 60, 1040), fill=INK, anchor="lm")
    d.line((40, 170, 1160, 170), fill=FORM, width=5)
    step = 340 / len(bars)
    size = min(46, step * .66, 740 / (max(n for _, n, _, _ in bars) / 5 + 1) / 1.3)
    for i, (name, n, k, _) in enumerate(bars):
        y = 185 + step * i + step / 2
        d.text((80, y), name, font=fit(d, name, "IBMPlexSansKR-Bold.ttf", 30, 300), fill=INK, anchor="lm")
        strokes(d, 400, y - size / 2, size, n, k, lang)
    d.text((80, 557), T[lang]["chartnote"], font=font("IBMPlexSansKR-Medium.ttf", 23), fill=SOFT, anchor="lm")
    d.text((1120, 557), T[lang]["brand"], font=font("NanumPenScript-Regular.ttf", 50), fill=PEN, anchor="rm")
    img.save(path)


def club(lang: str, sentence: str, rows: list[tuple[str, str, str]], path: Path) -> None:
    """Home image: the finding in words and the products behind it."""
    img, d = frame()
    big = font("IBMPlexSansKR-Bold.ttf", 48)
    lines = wrap(d, sentence, big, 1030)
    for i, line in enumerate(lines):
        d.text((80, 98 + i * 64), line, font=big, fill=INK, anchor="lm")
    y = 98 + len(lines) * 64
    d.line((40, y, 1160, y), fill=FORM, width=5)
    face = "SingleDay-Regular.ttf" if lang == "ko" else "Gaegu-Bold.ttf"
    for i, (name, value, time) in enumerate(rows):
        cy = y + 44 + i * 66
        d.text((80, cy), name, font=fit(d, name, "IBMPlexSansKR-Bold.ttf", 32, 400), fill=INK, anchor="lm")
        d.text((690, cy), value, font=font(face, 52), fill=PEN, anchor="rm")
        d.text((740, cy), time, font=fit(d, time, "IBMPlexSansKR-Medium.ttf", 27, 380), fill=SOFT, anchor="lm")
    d.text((1120, 550), T[lang]["brand"], font=font("NanumPenScript-Regular.ttf", 58), fill=PEN, anchor="rm")
    img.save(path)


def draw_all(services: list[dict], out: Path, label, amount, month, pick) -> None:
    """The four functions come from build.py so images and pages always say the same thing."""
    out.mkdir(parents=True, exist_ok=True)
    for lang in T:
        for s in services:
            top = core.headline(s)
            name, about = pick(s, "name", lang), pick(s, "oneLiner", lang)
            if top:
                meta = f"{label(top, lang)}, {month(top['asOf'], lang)}, {pick(top, 'sourceName', lang)}"
                image = card(lang, name, about, meta, amount(top, lang), top["trust"])
            else:
                image = card(lang, name, about, "", "", None)
            image.quantize(64, method=Image.Quantize.FASTOCTREE).save(out / f"{s['id']}-{lang}.png")

"""Share images (1200x630), one per record and language."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import core
from words import T, UNIT

FONTS = Path(__file__).parent / "assets" / "fonts"
DESK, SHEET, FORM, INK, SOFT, PEN, SEAL = "#dbe6dd", "#fcfefb", "#0d5c3b", "#17211b", "#53655a", "#1b3bb3", "#cf2030"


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


def card(lang: str, title: str, label: str, value: str, trust: str | None) -> Image.Image:
    img = Image.new("RGB", (1200, 630), DESK)
    d = ImageDraw.Draw(img)
    d.rectangle((40, 40, 1160, 590), fill=SHEET, outline=FORM, width=5)
    d.line((40, 160, 1160, 160), fill=FORM, width=5)
    d.line((40, 505, 1160, 505), fill="#a9c6b0", width=3)
    d.text((80, 100), title, font=fit(d, title, "IBMPlexSansKR-Bold.ttf", 62, 1040), fill=INK, anchor="lm")
    d.text((80, 205), label, font=font("IBMPlexSansKR-Medium.ttf", 34), fill=SOFT, anchor="lm")
    d.text((76, 365), value, font=fit(d, value, "NanumPenScript-Regular.ttf", 270, 760 if trust else 1040), fill=PEN, anchor="lm")
    if trust:
        stamp(img, T[lang]["trust"][trust], (990, 345))
    d.text((80, 548), T[lang]["brand"], font=font("NanumPenScript-Regular.ttf", 58), fill=PEN, anchor="lm")
    d.text((1120, 548), T[lang]["ogline"], font=font("IBMPlexSansKR-Medium.ttf", 27), fill=SOFT, anchor="rm")
    return img


def draw_all(services: list[dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for lang in T:
        number = core.korean_number if lang == "ko" else core.english_number
        home = "몇 명이나 왔다 갔을까?" if lang == "ko" else "How many were here?"
        card(lang, "AI로 만든 서비스 이용 기록" if lang == "ko" else "AI-built apps, on the record",
             f"{len(services)}곳, 숫자마다 출처" if lang == "ko" else f"{len(services)} products, every number sourced",
             home, None).save(out / f"home-{lang}.png", optimize=True)
        for s in services:
            name = (s.get("nameEn") if lang == "en" else None) or s["name"]
            top = core.headline(s)
            if top:
                label, counter = UNIT[lang][top["metric"]]
                counter = "+" if top["metric"] == "play_installs_floor" else counter
                image = card(lang, name, label, number(top["value"]) + counter, top["trust"])
            else:
                image = card(lang, name, "", T[lang]["nofigure"], None)
            image.quantize(64).save(out / f"{s['id']}-{lang}.png", optimize=True)

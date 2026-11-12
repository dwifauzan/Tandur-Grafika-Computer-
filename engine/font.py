"""Bitmap font baked at startup from Pillow's bundled TrueType font into the atlas."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_FILE = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "PixelifySans.ttf"

CHARSET = [chr(c) for c in range(32, 127)] + list("éèàü")   # ASCII + a few accents
SIZES = (16, 24, 32, 56)


def _load(size: int):
    """The game's single typeface (Pixelify Sans, OFL). Falls back to Pillow's default if missing."""
    if FONT_FILE.exists():
        return ImageFont.truetype(str(FONT_FILE), size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow without scalable default font
        return ImageFont.load_default()


def _square_five(mask: Image.Image) -> None:
    """Pixelify's '5' is drawn exactly like an 'S'. In a game full of numbers (the debt!) that reads as a
    letter, so rebuild the 5 from square strokes (flat top, hard corners) - the letter S keeps its soft corners."""
    bbox = mask.getbbox()
    if not bbox:
        return
    x0, y0, x1, y1 = bbox
    count = lambda y: sum(1 for x in range(x0, x1) if mask.getpixel((x, y)))
    first = count(y0)
    th = 0
    while y0 + th < y1 and count(y0 + th) >= first:          # horizontal stroke thickness (top bar rows)
        th += 1
    th = max(1, th)
    tv = max(1, round((x1 - x0) * 0.2))                      # vertical stroke thickness
    ym = y0 + (y1 - y0 - th) // 2                            # middle bar
    mask.paste(0, (0, 0, mask.width, mask.height))
    d = ImageDraw.Draw(mask)
    d.rectangle((x0, y0, x1 - 1, y0 + th - 1), fill=255)                  # top bar
    d.rectangle((x0, y0, x0 + tv - 1, ym + th - 1), fill=255)             # upper left
    d.rectangle((x0, ym, x1 - 1, ym + th - 1), fill=255)                  # middle bar
    d.rectangle((x1 - tv, ym, x1 - 1, y1 - 1), fill=255)                  # lower right
    d.rectangle((x0, y1 - th, x1 - 1, y1 - 1), fill=255)                  # bottom bar


def bake(builder, sizes=SIZES) -> dict:
    """Add glyph images to an AtlasBuilder. Returns per-size metrics for Font."""
    metrics = {}
    for size in sizes:
        font = _load(size)
        ascent, descent = font.getmetrics()
        height = ascent + descent + 2
        advances = {}
        for ch in CHARSET:
            adv = font.getlength(ch)
            advances[ch] = adv
            if ch == " ":
                continue
            img = Image.new("RGBA", (int(adv) + 3, height), (255, 255, 255, 0))
            mask = Image.new("L", img.size, 0)
            draw = ImageDraw.Draw(mask)
            draw.fontmode = "1"          # no anti-aliasing: hard pixel edges like the art
            draw.text((1, 0), ch, font=font, fill=255)
            if ch == "5":
                _square_five(mask)
            img.putalpha(mask)
            builder.add(f"font{size}:{ch}", img)
        metrics[size] = {"advance": advances, "height": height}
    return metrics


class Font:
    def __init__(self, atlas, metrics):
        self.atlas = atlas
        self.metrics = metrics
        self.sizes = sorted(metrics)

    def _size(self, size):
        return min(self.sizes, key=lambda s: abs(s - size))

    def line_height(self, size) -> int:
        return self.metrics[self._size(size)]["height"]

    def measure(self, text: str, size: int = 22) -> float:
        adv = self.metrics[self._size(size)]["advance"]
        return sum(adv.get(ch, adv["?"]) for ch in text)

    def wrap(self, text: str, size: int, max_width: float) -> list[str]:
        lines = []
        for paragraph in text.split("\n"):
            current = ""
            for word in paragraph.split(" "):
                trial = word if not current else current + " " + word
                if current and self.measure(trial, size) > max_width:
                    lines.append(current)
                    current = word
                else:
                    current = trial
            lines.append(current)
        return lines

    def draw(self, batch, text: str, x: float, y: float, size: int = 22,
             color=(1, 1, 1, 1), shadow=None) -> float:
        """Draw text with its top-left at (x, y); returns the x after the last glyph."""
        s = self._size(size)
        adv = self.metrics[s]["advance"]
        if shadow:
            self.draw(batch, text, x + 1.5, y + 1.5, size, shadow)
        cx = x
        for ch in text:
            if ch not in adv:
                ch = "?"
            if ch != " ":
                region = self.atlas[f"font{s}:{ch}"]
                batch.quad(region, round(cx - 1), round(y), color=color)
            cx += adv[ch]
        return cx

    def draw_centered(self, batch, text, cx, y, size=22, color=(1, 1, 1, 1), shadow=None):
        self.draw(batch, text, cx - self.measure(text, size) / 2, y, size, color, shadow)

"""Small pixel-art toolkit shared by the asset generators.

Everything here draws with hard pixels (no anti-aliasing) onto RGBA images.
Sprites are authored on an oversized canvas around a known anchor point and
auto-cropped on save; the anchor is stored in sprites/meta.json so the game
can place a sprite by its feet / ground point instead of its top-left corner.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

Color = tuple  # (r, g, b, a)


def hexc(value: str, alpha: int = 255) -> Color:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha


def shade(c: Color, factor: float) -> Color:
    """Multiply RGB by factor (<1 darker, >1 lighter, clamped)."""
    return (
        max(0, min(255, int(c[0] * factor))),
        max(0, min(255, int(c[1] * factor))),
        max(0, min(255, int(c[2] * factor))),
        c[3],
    )


def mix(a: Color, b: Color, t: float) -> Color:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


def with_alpha(c: Color, alpha: int) -> Color:
    return c[0], c[1], c[2], alpha


class Canvas:
    """RGBA drawing surface with inclusive-coordinate pixel helpers."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def px(self, x: int, y: int, c: Color) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.img.putpixel((int(x), int(y)), c)

    def get(self, x: int, y: int) -> Color:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.img.getpixel((int(x), int(y)))
        return (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c: Color) -> None:
        self.d.rectangle([x0, y0, x1, y1], fill=c)

    def poly(self, pts, c: Color) -> None:
        self.d.polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=c)

    def line(self, p0, p1, c: Color, width: int = 1) -> None:
        self.d.line([(int(round(p0[0])), int(round(p0[1]))),
                     (int(round(p1[0])), int(round(p1[1])))], fill=c, width=width)

    def ellipse(self, x0, y0, x1, y1, c: Color) -> None:
        self.d.ellipse([x0, y0, x1, y1], fill=c)

    def disc(self, cx, cy, r, c: Color) -> None:
        self.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)

    def shadow(self, cx, cy, rx, ry, alpha: int = 70) -> None:
        """Soft-ish blob shadow; drawn first so the body overwrites it."""
        self.d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(10, 20, 15, alpha))


def outline(canvas: Canvas, color: Color, only_color: Color | None = None) -> None:
    """Add a 1px outline around opaque pixels (writes only into fully transparent pixels)."""
    src = canvas.img.copy()
    w, h = canvas.w, canvas.h
    for y in range(h):
        for x in range(w):
            if src.getpixel((x, y))[3] != 0:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and src.getpixel((nx, ny))[3] >= 200:
                    canvas.img.putpixel((x, y), color)
                    break


def blob_shaded(canvas: Canvas, circles, ramp, light=(-0.6, -0.8), rng=None, noise=0.12) -> None:
    """Paint overlapping circles with cel-shading from a light direction.

    ramp = [highlight, light, mid, dark]. circles = [(cx, cy, r), ...].
    """
    lx, ly = light
    n = math.hypot(lx, ly) or 1.0
    lx, ly = lx / n, ly / n
    for cx, cy, r in circles:
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                dx, dy = x + 0.5 - cx, y + 0.5 - cy
                if dx * dx + dy * dy > r * r:
                    continue
                t = (dx * lx + dy * ly) / r  # -1 (toward light) .. 1 (away)
                if rng and rng.random() < noise:
                    t += rng.choice((-0.35, 0.35))
                idx = 0 if t < -0.55 else 1 if t < -0.05 else 2 if t < 0.5 else 3
                canvas.px(x, y, ramp[idx])


class SpriteSink:
    """Collects finished sprites and writes PNGs plus anchor metadata."""

    def __init__(self, out_dir: Path):
        self.out_dir = out_dir
        self.meta: dict[str, dict] = {}
        out_dir.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, canvas: Canvas | Image.Image, anchor=(0, 0), crop: bool = True) -> None:
        img = canvas.img if isinstance(canvas, Canvas) else canvas
        ax, ay = anchor
        if crop:
            bbox = img.getbbox()
            if bbox is None:
                raise ValueError(f"sprite '{name}' is empty")
            img = img.crop(bbox)
            ax, ay = ax - bbox[0], ay - bbox[1]
        img.save(self.out_dir / f"{name}.png")
        self.meta[name] = {"anchor": [int(ax), int(ay)]}

    def write_meta(self) -> None:
        (self.out_dir / "meta.json").write_text(json.dumps(self.meta, indent=1, sort_keys=True), encoding="utf-8")


def rng_for(*parts) -> random.Random:
    """Deterministic RNG so regenerated art is byte-identical."""
    return random.Random("|".join(str(p) for p in parts))

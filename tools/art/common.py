"""Small pixel-art toolkit shared by the asset generators, drawn with PyCairo.

Every sprite is painted by Cairo: a Canvas wraps a cairo.ImageSurface (the paper)
and a cairo.Context (the pen). Shapes are filled as Cairo rectangles with
anti-aliasing turned off, so edges stay pixel-sharp; raster.py decides which pixel
rows a polygon or ellipse covers. Cairo also composites and writes the PNG files.
Sprites are authored on an oversized canvas around a known anchor point and
auto-cropped on save; the anchor is stored in sprites/meta.json so the game
can place a sprite by its feet / ground point instead of its top-left corner.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import cairo
import numpy as np

from .raster import ellipse_spans, polygon_spans

Color = tuple  # (r, g, b, a) in 0..255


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


def _bresenham(x0: int, y0: int, x1: int, y1: int):
    """Pixels of a 1px line, both ends included (classic pixel-art line)."""
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    xs, ys = (1 if x1 >= x0 else -1), (1 if y1 >= y0 else -1)
    if dx >= dy:
        e = 2 * dy - dx
        for _ in range(dx):
            yield x0, y0
            if e >= 0:
                y0 += ys
                e -= 2 * dx
            e += 2 * dy
            x0 += xs
    else:
        e = 2 * dx - dy
        for _ in range(dy):
            yield x0, y0
            if e >= 0:
                x0 += xs
                e -= 2 * dy
            e += 2 * dx
            y0 += ys
    yield x0, y0


class Canvas:
    """RGBA drawing surface backed by Cairo, with inclusive-coordinate pixel helpers.

    Coordinates name pixels: pixel (x, y) covers the square x..x+1, y..y+1 in Cairo space,
    so a shape through pixel centres uses x + 0.5, y + 0.5.
    """

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)   # the paper (starts transparent)
        self.ctx = cairo.Context(self.surface)                          # the pen
        self.ctx.set_antialias(cairo.ANTIALIAS_NONE)                    # hard pixel edges
        self.ctx.set_operator(cairo.OPERATOR_SOURCE)                    # paint replaces, like a pixel brush

    # -- pen helpers ---------------------------------------------------------
    def _paint(self, c: Color) -> None:
        self.ctx.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, c[3] / 255)
        self.ctx.fill()

    def _spans(self, spans, c: Color) -> None:
        """Fill pixel rows (x_start, y, x_end): each row is one Cairo rectangle."""
        for x0, y, x1 in spans:
            if x1 >= x0:
                self.ctx.rectangle(x0, y, x1 - x0 + 1, 1)
        self._paint(c)

    # -- drawing -------------------------------------------------------------
    def px(self, x: int, y: int, c: Color) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.ctx.rectangle(int(x), int(y), 1, 1)
            self._paint(c)

    def get(self, x: int, y: int) -> Color:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.surface.flush()
            i = int(y) * self.surface.get_stride() + int(x) * 4
            b, g, r, a = self.surface.get_data()[i:i + 4]        # premultiplied BGRA in memory
            if a == 0:
                return (0, 0, 0, 0)
            return tuple((v * 255 + a // 2) // a for v in (r, g, b)) + (a,)
        return (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c: Color) -> None:
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        self.ctx.rectangle(x0, y0, x1 - x0 + 1, y1 - y0 + 1)
        self._paint(c)

    def poly(self, pts, c: Color) -> None:
        pts = [(int(round(x)), int(round(y))) for x, y in pts]
        self._spans(polygon_spans(pts, self.h), c)

    def line(self, p0, p1, c: Color, width: int = 1) -> None:
        x0, y0 = int(round(p0[0])), int(round(p0[1]))
        x1, y1 = int(round(p1[0])), int(round(p1[1]))
        if width <= 1 or (x0, y0) == (x1, y1):
            for x, y in _bresenham(x0, y0, x1, y1):
                self.ctx.rectangle(x, y, 1, 1)
            self._paint(c)
            return
        # Thick line = a quad around the segment, offset by half the width on each side.
        def round_up(f):
            return int(math.floor(f + 0.5)) if f >= 0 else -int(math.floor(-f + 0.5))

        def round_down(f):
            return int(math.ceil(f - 0.5)) if f >= 0 else -int(math.ceil(-f - 0.5))

        dx, dy = x1 - x0, y1 - y0
        length, half = math.hypot(dx, dy), (width - 1) / 2
        r_max, r_min = round_up(half) / length, round_down(half) / length
        dxmin, dxmax = round_down(r_min * dy), round_down(r_max * dy)
        dymin, dymax = round_down(r_min * dx), round_down(r_max * dx)
        self.poly([(x0 - dxmin, y0 + dymax), (x1 - dxmin, y1 + dymax),
                   (x1 + dxmax, y1 - dymin), (x0 + dxmax, y0 - dymin)], c)

    def ellipse(self, x0, y0, x1, y1, c: Color) -> None:
        """Filled ellipse inside the inclusive pixel box."""
        self._spans(ellipse_spans(int(x0), int(y0), int(x1), int(y1)), c)

    def disc(self, cx, cy, r, c: Color) -> None:
        self.ellipse(cx - r, cy - r, cx + r, cy + r, c)

    def shadow(self, cx, cy, rx, ry, alpha: int = 70) -> None:
        """Soft-ish blob shadow; drawn first so the body overwrites it."""
        self.ellipse(cx - rx, cy - ry, cx + rx, cy + ry, (10, 20, 15, alpha))

    def paste(self, other: cairo.ImageSurface, x: int, y: int) -> None:
        """Composite another surface on top (normal 'over' blending)."""
        ctx = self.ctx
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_OVER)
        ctx.set_source_surface(other, x, y)
        ctx.paint()
        ctx.restore()

    # -- reading back --------------------------------------------------------
    def pixels(self) -> np.ndarray:
        """Snapshot as an (h, w, 4) uint8 RGBA array (Cairo stores premultiplied BGRA)."""
        self.surface.flush()
        stride = self.surface.get_stride()
        raw = np.frombuffer(self.surface.get_data(), np.uint8).reshape(self.h, stride)[:, : self.w * 4]
        bgra = raw.reshape(self.h, self.w, 4).astype(np.uint32)
        a = bgra[..., 3]
        safe = np.maximum(a, 1)
        rgb = np.where(a[..., None] > 0, (bgra[..., [2, 1, 0]] * 255 + safe[..., None] // 2) // safe[..., None], 0)
        return np.dstack([rgb, a]).astype(np.uint8)


def outline(canvas: Canvas, color: Color, only_color: Color | None = None) -> None:
    """Add a 1px outline around opaque pixels (writes only into fully transparent pixels)."""
    alpha = canvas.pixels()[..., 3]
    solid = np.pad(alpha >= 200, 1)
    near = solid[1:-1, 2:] | solid[1:-1, :-2] | solid[2:, 1:-1] | solid[:-2, 1:-1]
    for y, x in zip(*np.nonzero(near & (alpha == 0))):
        canvas.px(x, y, color)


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
    """Collects finished sprites and writes PNGs (via Cairo) plus anchor metadata."""

    def __init__(self, out_dir: Path):
        self.out_dir = out_dir
        self.meta: dict[str, dict] = {}
        out_dir.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, canvas: Canvas, anchor=(0, 0), crop: bool = True) -> None:
        ax, ay = anchor
        x0, y0, w, h = 0, 0, canvas.w, canvas.h
        if crop:
            ys, xs = np.nonzero(canvas.pixels()[..., 3])
            if len(xs) == 0:
                raise ValueError(f"sprite '{name}' is empty")
            x0, y0 = int(xs.min()), int(ys.min())
            w, h = int(xs.max()) - x0 + 1, int(ys.max()) - y0 + 1
            ax, ay = ax - x0, ay - y0
        out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        ctx = cairo.Context(out)
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_surface(canvas.surface, -x0, -y0)
        ctx.paint()
        out.write_to_png(str(self.out_dir / f"{name}.png"))
        self.meta[name] = {"anchor": [int(ax), int(ay)]}

    def write_meta(self) -> None:
        (self.out_dir / "meta.json").write_text(json.dumps(self.meta, indent=1, sort_keys=True), encoding="utf-8")


def rng_for(*parts) -> random.Random:
    """Deterministic RNG so regenerated art is byte-identical."""
    return random.Random("|".join(str(p) for p in parts))


SNOW = [hexc("#f4f7fb"), hexc("#dfe6f0"), hexc("#b9c6da"), hexc("#7f8ca6")]   # lit, row seam, shaded, outline
ICE = hexc("#cfe3f4")


def snow_roof(sink: SpriteSink, name: str, size, anchor, slope, side=None, eaves=(), rows: int = 0, lift: int = 2) -> None:
    """A roof-only snow layer saved as '<name>_snow' (same canvas and anchor as '<name>').

    The game draws it over '<name>' in winter. slope: the lit roof polygon; rows > 0 treats it as the quad
    [eave_l, eave_r, ridge_r, ridge_l] and adds faint seams; side: the shaded hip / rake polygon; eaves: front
    edges that get the snow's thickness and icicles. lift: how many px the snow piles above the roof.
    """
    c = Canvas(*size)

    def up(pts):
        return [(x, y - lift) for x, y in pts]

    for pts in (slope, up(slope)):
        c.poly(pts, SNOW[0])
    if rows:
        e0, e1, r1, r0 = up(slope)
        for k in range(1, rows + 1):
            t = k / (rows + 1)
            c.line((e0[0] + (r0[0] - e0[0]) * t, e0[1] + (r0[1] - e0[1]) * t),
                   (e1[0] + (r1[0] - e1[0]) * t, e1[1] + (r1[1] - e1[1]) * t), SNOW[1])
    if side:
        for pts in (side, up(side)):
            c.poly(pts, SNOW[2])
    for a, b in eaves:
        c.line(a, b, SNOW[2], 2)
    outline(c, SNOW[3])
    rng = rng_for(name, "snow")
    for a, b in eaves:                                   # icicles hanging off the eaves
        n = max(abs(b[0] - a[0]), 1)
        for i in range(0, int(n) + 1, 3):
            if rng.random() < 0.55:
                x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
                c.rect(x, y + 2, x, y + 1 + rng.choice((2, 2, 3, 4)), ICE)
    sink.save(f"{name}_snow", c, anchor)

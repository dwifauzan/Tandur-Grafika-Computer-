"""Full-screen VN backgrounds, authored at 320x180 and scaled up with nearest-neighbour."""
from __future__ import annotations

import math

from .common import Canvas, SpriteSink, hexc, mix, outline, rng_for, shade

W, H = 320, 180
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def _dither_gradient(c: Canvas, stops, y0, y1):
    """Vertical gradient between color stops using ordered dithering for a pixel-art look."""
    for y in range(y0, y1):
        t = (y - y0) / max(1, (y1 - y0 - 1))
        seg = min(len(stops) - 2, int(t * (len(stops) - 1)))
        lt = t * (len(stops) - 1) - seg
        a, b = stops[seg], stops[seg + 1]
        for x in range(W):
            threshold = (BAYER[y % 4][x % 4] + 0.5) / 16.0
            c.px(x, y, b if lt > threshold else a)


def dawn(sink: SpriteSink) -> None:
    rng = rng_for("dawn")
    c = Canvas(W, H)
    sky = [hexc("#262b5a"), hexc("#5a4a8a"), hexc("#b86a9a"), hexc("#f0937a"), hexc("#fbc384"), hexc("#fde6a8")]
    _dither_gradient(c, sky, 0, 118)
    for _ in range(26):  # fading stars
        x, y = rng.randint(0, W - 1), rng.randint(0, 36)
        c.px(x, y, hexc("#e8e4ff"))
    # sun + halo
    sx, sy = 226, 108
    for r, col in ((46, "#fbd7a0"), (34, "#fde0a0"), (24, "#fff0b8")):
        for y in range(sy - r, sy + 1):
            for x in range(sx - r, sx + r + 1):
                if (x - sx) ** 2 + (y - sy) ** 2 <= r * r and (BAYER[y % 4][x % 4] < 8 or r < 30):
                    c.px(x, y, hexc(col))
    c.disc(sx, sy, 15, hexc("#fff8d6"))
    # a few birds
    for bx, by in ((70, 42), (84, 50), (96, 40), (240, 34)):
        c.px(bx, by, hexc("#3a2f52")); c.px(bx + 1, by - 1, hexc("#3a2f52")); c.px(bx + 2, by, hexc("#3a2f52"))
        c.px(bx + 3, by - 1, hexc("#3a2f52")); c.px(bx + 4, by, hexc("#3a2f52"))

    def hills(base_y, amp, freq, phase, col):
        for x in range(W):
            top = int(base_y + amp * math.sin(x * freq + phase) + amp * 0.5 * math.sin(x * freq * 2.3 + phase * 1.7))
            for y in range(top, H):
                c.px(x, y, col)

    hills(108, 8, 0.018, 0.5, hexc("#6a5a9a"))
    hills(118, 7, 0.025, 2.1, hexc("#4d6b8a"))
    # mist band
    for y in range(112, 130):
        for x in range(W):
            if (BAYER[y % 4][x % 4] + (y - 112) // 2) < 5 and c.get(x, y)[3]:
                c.px(x, y, mix(c.get(x, y), hexc("#fbd7c0"), 0.45))
    hills(130, 6, 0.03, 4.0, hexc("#3f7a5a"))
    # tree silhouettes on the mid hill
    for tx in range(8, W, 19):
        th = rng.randint(10, 18)
        ty = int(130 + 6 * math.sin(tx * 0.03 + 4.0) + 3 * math.sin(tx * 0.069 + 6.8))
        col = hexc("#24503f")
        c.rect(tx, ty - 3, tx + 1, ty, shade(col, 0.7))
        c.ellipse(tx - 5, ty - th, tx + 6, ty - 2, col)
    hills(146, 5, 0.04, 1.0, hexc("#336a4a"))
    # farmstead silhouette: house + silo
    hx, hy = 62, 150
    c.rect(hx, hy - 16, hx + 26, hy, hexc("#2c4a40"))
    c.poly([(hx - 3, hy - 16), (hx + 13, hy - 30), (hx + 29, hy - 16)], hexc("#7e4a4a"))
    c.rect(hx + 10, hy - 10, hx + 15, hy, hexc("#f6cf7a"))           # lit door
    c.rect(hx + 3, hy - 11, hx + 7, hy - 7, hexc("#f6cf7a"))
    c.rect(hx + 19, hy - 11, hx + 23, hy - 7, hexc("#f6cf7a"))
    # foreground field with perspective furrows
    for y in range(152, H):
        for x in range(W):
            t = (y - 152) / (H - 152)
            col = hexc("#2d5c3e") if (x // (2 + int(t * 6)) + y // 4) % 2 else hexc("#34683f")
            c.px(x, y, mix(col, hexc("#1d3a2a"), t * 0.5))
    for fx in range(-30, W + 30, 22):                                  # fence posts
        c.rect(fx, 140, fx + 1, 150, hexc("#4a3a30"))
    c.rect(0, 144, W, 144, hexc("#4a3a30"))
    c.rect(0, 148, W, 148, hexc("#4a3a30"))
    sink.save("bg_dawn", c, (0, 0), crop=False)


def app_icon(sink: SpriteSink) -> None:
    """The game's own icon (window, executable, installer): a turnip rising over the field at dawn."""
    c = Canvas(32, 32)
    _dither_gradient(c, [hexc("#5a4a8a"), hexc("#b86a9a"), hexc("#f0937a"), hexc("#fbc384")], 0, 24)
    c.disc(16, 17, 12, hexc("#fde6a8"))
    c.rect(0, 24, 31, 31, hexc("#3f7a5a"))
    for y in (26, 29):
        c.rect(0, y, 31, y, hexc("#336a4a"))

    t = Canvas(32, 32)
    t.ellipse(7, 12, 24, 27, hexc("#f1ecef"))
    t.ellipse(7, 12, 24, 20, hexc("#b562b0"))
    t.rect(10, 13, 13, 14, hexc("#d68fd0"))
    t.rect(21, 20, 22, 23, hexc("#d3c6d2"))
    t.rect(15, 28, 16, 28, hexc("#f1ecef"))
    for side in (lambda x: x, lambda x: 31 - x):         # a leaf, then its mirror image
        t.poly([(side(7), 5), (side(10), 4), (side(14), 9), (side(14), 12), (side(11), 11)], hexc("#4f9040"))
        t.line((side(9), 6), (side(13), 10), hexc("#6fb04c"))
    t.rect(14, 3, 17, 12, hexc("#6fb04c"))
    t.rect(15, 4, 15, 11, hexc("#9ccf6a"))
    outline(t, hexc("#2a1c14"))
    c.paste(t.surface, 0, 0)

    for y in range(32):                                  # rounded tile with a dark rim
        for x in range(32):
            dx, dy = max(6 - x, x - 25, 0), max(6 - y, y - 25, 0)
            d = math.hypot(dx, dy)
            if d > 6.5:
                c.px(x, y, (0, 0, 0, 0))
            elif d > 5.5:
                c.px(x, y, hexc("#2a1c14"))
    sink.save("app_icon", c, crop=False)


def generate(sink: SpriteSink) -> None:
    app_icon(sink)
    dawn(sink)

"""9-slice drawing with tiled (never stretched) edges, so every art pixel stays square.

Sprites are authored at 1 art px; the UI draws them at SCALE UI px per art px.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

SCALE = 3

# Border widths in art pixels. Must match tools/art/ui.py NINE (a test checks this).
BORDERS = {"ui_wood": 6, "ui_paper": 6, "ui_slot": 3, "ui_slot_sel": 3, "ui_btn": 6, "ui_btn_hover": 6,
           "ui_btn_down": 6, "ui_barframe": 4, "ui_keycap": 4}


@lru_cache(maxsize=256)
def _sub(region, sx, sy, sw, sh):
    """Sub-rectangle of a region, in art pixels relative to the region's top-left."""
    du, dv = (region.u1 - region.u0) / region.w, (region.v1 - region.v0) / region.h
    return replace(region, w=sw, h=sh, u0=region.u0 + sx * du, v0=region.v0 + sy * dv,
                   u1=region.u0 + (sx + sw) * du, v1=region.v0 + (sy + sh) * dv)


def nine(batch, name, x, y, w, h, color=(1, 1, 1, 1), scale=SCALE):
    """Draw sprite `name` as a w x h (UI px) 9-slice at (x, y). Returns the real (w, h) drawn."""
    region = batch.atlas[name]
    b = BORDERS[name]
    aw = max(2 * b + 1, round(w / scale))
    ah = max(2 * b + 1, round(h / scale))
    x, y = round(x), round(y)
    cw, ch = region.w - 2 * b, region.h - 2 * b
    far_x, far_y = x + (aw - b) * scale, y + (ah - b) * scale
    quad = batch.quad

    # corners
    quad(_sub(region, 0, 0, b, b), x, y, b * scale, b * scale, color)
    quad(_sub(region, region.w - b, 0, b, b), far_x, y, b * scale, b * scale, color)
    quad(_sub(region, 0, region.h - b, b, b), x, far_y, b * scale, b * scale, color)
    quad(_sub(region, region.w - b, region.h - b, b, b), far_x, far_y, b * scale, b * scale, color)

    # edges and centre, tiled with a cropped remainder
    ox = b
    while ox < aw - b:
        tw = min(cw, aw - b - ox)
        px = x + ox * scale
        quad(_sub(region, b, 0, tw, b), px, y, tw * scale, b * scale, color)
        quad(_sub(region, b, region.h - b, tw, b), px, far_y, tw * scale, b * scale, color)
        oy = b
        while oy < ah - b:
            th = min(ch, ah - b - oy)
            quad(_sub(region, b, b, tw, th), px, y + oy * scale, tw * scale, th * scale, color)
            oy += ch
        ox += cw
    oy = b
    while oy < ah - b:
        th = min(ch, ah - b - oy)
        py = y + oy * scale
        quad(_sub(region, 0, b, b, th), x, py, b * scale, th * scale, color)
        quad(_sub(region, region.w - b, b, b, th), far_x, py, b * scale, th * scale, color)
        oy += ch
    return aw * scale, ah * scale

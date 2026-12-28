"""UI art: textured 9-slice panels (wood / paper), slots, buttons, bar frames, the sky-dial clock,
small icons and the hand cursor. Everything is native pixel art drawn at 1 art px = 1 pixel;
the game draws it at UI scale 3 (ui/nine.py slices and tiles it so pixels stay square).

9-slice sprites document their border width in `NINE` (also read by the game).
"""
from __future__ import annotations

import math
import random

from .common import Canvas, hexc, mix, outline, rng_for, shade, SpriteSink

# name -> border width in art pixels (the game reads this through ui/nine.py)
NINE = {"ui_wood": 6, "ui_paper": 6, "ui_slot": 3, "ui_slot_sel": 3, "ui_btn": 6, "ui_btn_hover": 6,
        "ui_btn_down": 6, "ui_barframe": 4, "ui_keycap": 4}

WOOD = dict(outline="#2a170c", hi="#b07d52", mid="#7a4b2a", mid2="#8b5a34", rim="#3a2113", rim2="#5c3a22",
            lo="#4a2b17", fill="#4b2e1c", fill2="#573720", speck="#3b2214", seam="#34200f", nail="#ecc977")
PAPER = dict(outline="#4a2f1a", hi="#fff6dc", mid="#e8d2a2", mid2="#dec58f", rim="#c9a96f", rim2="#dcbf82",
             lo="#b99458", fill="#f5e6bf", fill2="#efdcb0", speck="#e4cd9b", seam=None, nail=None)
BTN = dict(outline="#2a170c", hi="#d79f62", mid="#a8703c", mid2="#b57b44", rim="#6a4224", rim2="#8a5a30",
           lo="#6a4224", fill="#9a6434", fill2="#a87240", speck="#8a5a2c", seam="#7a4c26", nail=None)
BTN_HOVER = dict(BTN, hi="#ffe6a0", mid="#c88a4a", mid2="#d89a56", fill="#b8783f", fill2="#c6854a", speck="#a86c36")
BTN_DOWN = dict(BTN, hi="#8a5a30", mid="#7d4f2a", mid2="#86562e", fill="#7d4f2a", fill2="#86562e", speck="#6e4524",
                lo="#a8703c", rim="#4a2d18", rim2="#4a2d18")
KEY = dict(outline="#2a170c", hi="#fff1c0", mid="#e3b64f", mid2="#ecc463", rim="#a9792a", rim2="#c8963a",
           lo="#b98a30", fill="#f0c65a", fill2="#f6d276", speck="#e0b244", seam=None, nail=None)


def _c(pal, key):
    return hexc(pal[key]) if pal.get(key) else None


def _frame(size, border, pal, seed, nails=True):
    """Beveled framed panel. The border ring and the (size-2*border)^2 centre tile are tileable."""
    c = Canvas(size, size)
    rng = random.Random(seed)
    last = size - 1
    tile = size - 2 * border
    streaks = {(rng.randrange(tile - 2), rng.randrange(tile)) for _ in range(5)}
    specks = {(rng.randrange(tile), rng.randrange(tile)) for _ in range(6)}
    edge_grain = {rng.randrange(tile) for _ in range(3)}
    for y in range(size):
        for x in range(size):
            d = min(x, y, last - x, last - y)
            top, left = y == d, x == d
            bottom, right = y == last - d, x == last - d
            if d == 0:
                if x in (0, last) and y in (0, last):
                    continue
                col = _c(pal, "outline")
            elif d == 1:
                col = _c(pal, "hi") if (top or left) else _c(pal, "lo")
            elif d < border - 1:
                along = (x if (top or bottom) and not (left or right) else y) - border
                col = _c(pal, "mid2") if 0 <= along < tile and along in edge_grain else _c(pal, "mid")
            elif d == border - 1:
                col = _c(pal, "rim") if (top or left) else _c(pal, "rim2")
            else:
                u, v = x - border, y - border
                col = _c(pal, "fill")
                if (u, v) in streaks or (u + 1, v) in streaks:
                    col = _c(pal, "fill2")
                if (u, v) in specks:
                    col = _c(pal, "speck")
                if pal.get("seam") and v == tile - 1:
                    col = _c(pal, "seam")
            c.px(x, y, col)
    if nails and pal.get("nail"):
        n = border // 2
        for nx, ny in ((n, n), (last - n, n), (n, last - n), (last - n, last - n)):
            c.px(nx, ny, hexc(pal["nail"]))
            c.px(nx + 1, ny + 1, hexc(pal["outline"]))
    return c


def _inset(size, border, base, edge_dark, edge_light, outline_col, seed, glow=None):
    """Recessed square (item slot, bar tube): dark well with a lit lower-right lip."""
    c = Canvas(size, size)
    rng = random.Random(seed)
    last = size - 1
    tile = size - 2 * border
    specks = {(rng.randrange(tile), rng.randrange(tile)) for _ in range(5)}
    for y in range(size):
        for x in range(size):
            d = min(x, y, last - x, last - y)
            if d == 0:
                if x in (0, last) and y in (0, last):
                    continue
                c.px(x, y, hexc(outline_col))
            elif d < border:
                top_left = (y == d and x <= last - d) or (x == d and y <= last - d)
                if glow and d == 1:
                    c.px(x, y, hexc(glow[0]))
                elif glow and d == 2:
                    c.px(x, y, hexc(glow[1]))
                else:
                    c.px(x, y, hexc(edge_dark if top_left else edge_light))
            else:
                u, v = x - border, y - border
                c.px(x, y, shade(hexc(base), 1.12) if (u, v) in specks else hexc(base))
    return c


# ---------------------------------------------------------------- ascii pixel art
def _ascii(rows, pal):
    h, w = len(rows), max(len(r) for r in rows)
    c = Canvas(w, h)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                c.px(x, y, hexc(pal[ch]))
    return c


HAND = [
    "....KK......",
    "...KWWK.....",
    "...KWWK.....",
    "...KWWK.....",
    "...KWWKKK...",
    "...KWWKWWKK.",
    "KK.KWWKWWKWK",
    "KWKKWWWWWWWK",
    "KWWKWWWWWWWK",
    ".KWWWWWWWWWK",
    "..KWWWWWWSK.",
    "..KWWWWWWSK.",
    "...KWWWWSK..",
    "...KKKKKKK..",
]
BOLT = [
    "...KKK...",
    "..KYYK...",
    ".KYYK....",
    "KYYYYYK..",
    "KKKYYK...",
    "..KYYK...",
    "..KYYYK..",
    "...KYK...",
    "...KYK...",
    "....KK...",
]
LEAF_NEXT = [
    "...KK....",
    "..KGGK...",
    ".KGLGGK..",
    "KGLGGGGK.",
    "KGGGGGGK.",
    ".KGGGGK..",
    "..KGGK...",
    "...KK....",
]
TAIL = [
    "KKKKKKKKKKK",
    ".KPPPPPPPK.",
    "..KPPPPPK..",
    "...KPPPK...",
    "....KPK....",
    ".....K.....",
]
FLOWER = [
    "...KKK...",
    "..KPPPK..",
    ".KPPYPPK.",
    ".KPYYYPK.",
    ".KPPYPPK.",
    "..KPPPK..",
    "...KGK...",
    "..KGGGK..",
    "...KKK...",
]
SNOW = [
    "....K....",
    "K...W...K",
    ".KW.W.WK.",
    "..KWWWK..",
    "KWWWWWWWK",
    "..KWWWK..",
    ".KW.W.WK.",
    "K...W...K",
    "....K....",
]
LEAF_AUTUMN = [
    "......KK.",
    "....KKOK.",
    "..KKOOOK.",
    ".KOOROOK.",
    ".KOROOK..",
    "KOOOOKK..",
    "KOOKK....",
    ".KK......",
    "KK.......",
]
PAL = {"K": "#2a170c", "W": "#fff6dc", "S": "#c9b88a", "Y": "#ffd34e", "G": "#6fbf4a", "L": "#a8e07a",
       "P": "#f08fa8", "O": "#e8883a", "R": "#c24a2a"}


STAR = [
    "......K......",
    ".....KYK.....",
    ".....KYK.....",
    "....KYYYK....",
    "KKKKKYYYKKKKK",
    ".KYYYYYYYYYK.",
    "..KYYYYYYYK..",
    "...KYYYYYK...",
    "...KYYYYYK...",
    "..KYYYKYYYK..",
    "..KYYK.KYYK..",
    "..KYK...KYK..",
    "...K.....K...",
]


def _mini_tomato(base):
    c = Canvas(14, 14)
    c.disc(6.5, 8, 5.2, hexc(base))
    c.disc(5, 6.5, 1.4, mix(hexc(base), (255, 255, 255, 255), 0.45))
    for x, y in ((4, 11), (5, 12), (6, 12), (7, 12), (8, 12), (9, 11)):
        c.px(x, y, shade(hexc(base), 0.78))
    outline(c, hexc("#2a170c"))
    for x, y in ((5, 2), (6, 2), (7, 2), (8, 2), (6, 1), (7, 1), (4, 3), (9, 3)):
        c.px(x, y, hexc("#4f9a3a"))
    c.px(6, 0, hexc("#2e6a2a"))
    c.px(7, 0, hexc("#2e6a2a"))
    return c


def _sun():
    c = Canvas(11, 11)
    c.disc(5, 5, 3, hexc("#ffd34e"))
    for p in ((5, 0), (5, 10), (0, 5), (10, 5), (1, 1), (9, 1), (1, 9), (9, 9)):
        c.px(*p, hexc("#ffb830"))
    c.px(4, 4, hexc("#fff3a8"))
    outline(c, hexc("#a8561a"))
    return c


def _moon():
    c = Canvas(11, 11)
    for y in range(11):
        for x in range(11):
            in_a = (x - 5) ** 2 + (y - 5) ** 2 <= 3.6 ** 2
            in_b = (x - 7) ** 2 + (y - 4) ** 2 <= 3.2 ** 2
            if in_a and not in_b:
                c.px(x, y, hexc("#f2efe0"))
    outline(c, hexc("#4a5a8a"))
    return c


# ---------------------------------------------------------------- sky dial (clock)
SKY = [(0.0, "#f4a690"), (0.10, "#a6d8f0"), (0.38, "#78c2ee"), (0.64, "#f7b268"),
       (0.78, "#7a5c9c"), (0.90, "#2c2f6a"), (1.0, "#171a46")]
DIAL_W, DIAL_H, DIAL_R_IN = 46, 25, 19.5


def _sky_color(t):
    for (t0, c0), (t1, c1) in zip(SKY, SKY[1:]):
        if t0 <= t <= t1:
            return mix(hexc(c0), hexc(c1), (t - t0) / (t1 - t0))
    return hexc(SKY[-1][1])


def _dial(front: bool):
    c = Canvas(DIAL_W, DIAL_H)
    cx, cy = DIAL_W / 2 - 0.5, DIAL_H - 1.5
    rng = random.Random(21)
    stars = {(rng.randrange(DIAL_W), rng.randrange(DIAL_H - 8)) for _ in range(14)}
    for y in range(DIAL_H):
        for x in range(DIAL_W):
            dx, dy = x - cx, cy - y
            r = math.hypot(dx, dy)
            if y == DIAL_H - 1 and abs(dx) < DIAL_R_IN + 3.5 or (dy < 0 and abs(dx) < DIAL_R_IN + 3.5):
                if not front:
                    c.px(x, y, hexc("#2a170c") if y == DIAL_H - 1 else hexc("#5c3a22"))
                continue
            if r <= DIAL_R_IN:
                t = 1 - (math.atan2(dy, dx) / math.pi)         # 0 at left, 1 at right
                col = _sky_color(min(1.0, max(0.0, t)))
                col = mix(col, (255, 244, 214, 255), max(0.0, 1 - dy / 9) * 0.35)   # horizon glow
                if t > 0.82 and (x, y) in stars:
                    col = hexc("#fff6dc")
                hill = (DIAL_H - 1) - (3 + int(1.6 * math.sin(x * 0.55)) + int(1.2 * math.sin(x * 0.23 + 1)))
                if y >= hill:
                    if front:
                        c.px(x, y, mix(hexc("#2f5a2e"), hexc("#16301a"), min(1.0, (y - hill) / 4)))
                elif not front:
                    c.px(x, y, col)
            elif not front:
                if r <= DIAL_R_IN + 1:
                    c.px(x, y, hexc("#3a2113"))
                elif r <= DIAL_R_IN + 3:
                    ring = hexc("#b07d52") if (dy > 0 and dx < 0 and r <= DIAL_R_IN + 2) else hexc("#7a4b2a")
                    c.px(x, y, ring)
                elif r <= DIAL_R_IN + 4:
                    c.px(x, y, hexc("#2a170c"))
    return c


HEART = [
    "..KK.KK..",
    ".KRRKRRK.",
    "KRPRRRRRK",
    "KRRRRRRRK",
    "KRRRRRRRK",
    ".KRRRRRK.",
    "..KRRRK..",
    "...KRK...",
    "....K....",
]


def generate(sink: SpriteSink) -> None:
    for name, pal, seed in (("ui_wood", WOOD, 3), ("ui_paper", PAPER, 5), ("ui_btn", BTN, 7),
                            ("ui_btn_hover", BTN_HOVER, 7), ("ui_btn_down", BTN_DOWN, 7), ("ui_keycap", KEY, 9)):
        size = 20 if name != "ui_keycap" else 14
        sink.save(name, _frame(size, NINE[name], pal, seed), crop=False)

    sink.save("ui_slot", _inset(14, 3, "#35210f", "#1b0f08", "#6a4a2f", "#1a0e07", 11), crop=False)
    sink.save("ui_slot_sel", _inset(14, 3, "#4a3016", "#7a4a10", "#7a4a10", "#5a3208", 11,
                                    glow=("#f5c453", "#ffe9a0")), crop=False)
    sink.save("ui_barframe", _inset(12, 4, "#120a07", "#1a0e07", "#7a4b2a", "#2a170c", 13), crop=False)

    sink.save("ui_dial", _dial(False), crop=False)
    sink.save("ui_dial_front", _dial(True), crop=False)
    sink.save("ui_sun", _sun(), crop=False)
    sink.save("ui_moon", _moon(), crop=False)
    sink.save("ui_tail", _ascii(TAIL, dict(PAL, P="#f5e6bf")), crop=False)
    for name, rows in (("ui_cursor", HAND), ("icon_energy", BOLT), ("ui_next", LEAF_NEXT),
                       ("icon_season_semi", FLOWER), ("icon_season_dingin", SNOW), ("icon_season_gugur", LEAF_AUTUMN)):
        sink.save(name, _ascii(rows, PAL), crop=False)
    sink.save("ui_heart", _ascii(HEART, dict(PAL, R="#e0485a")), crop=False)
    sink.save("ui_heart_off", _ascii(HEART, dict(PAL, R="#7b6a52", P="#8d7c62")), crop=False)
    sink.save("ui_star", _ascii(STAR, PAL), crop=False)
    sink.save("ui_star_off", _ascii(STAR, dict(PAL, Y="#7b6a52")), crop=False)
    for name, col in (("green", "#7bc44a"), ("yellow", "#f2c84b"), ("red", "#e04a3a")):
        sink.save(f"mini_tomato_{name}", _mini_tomato(col), crop=False)
    # summer icon = the sun (without outline halo crop issues)
    sink.save("icon_season_panas", _sun(), crop=False)

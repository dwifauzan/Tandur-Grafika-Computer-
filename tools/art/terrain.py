"""Terrain with height and atmosphere: rock walls, stairs, waterfalls, landmarks, cloud shadows, light glows."""
from __future__ import annotations

import math

from .common import Canvas, SpriteSink, blob_shaded, hexc, mix, outline, rng_for, shade
from .objects import BARK, OUT_BROWN, OUT_GRAY, OUT_GREEN, _trunk

TW, TH = 32, 16
LEVEL = 16          # art pixels per height level (must match world.chunks.LEVEL_PX)
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def _face(side, paint):
    """A LEVEL-deep parallelogram hanging under the lower-left ('l') or lower-right ('r') edge of a tile.
    paint(x, k, u) -> color, with k = pixels below the edge and u = 0..15 along the edge."""
    c = Canvas(TW, TH + LEVEL)
    for x in (range(0, 16) if side == "l" else range(16, 32)):
        top = 8 + x * 0.5 if side == "l" else 8 + (31 - x) * 0.5
        y0 = int(top + 0.5)
        u = x if side == "l" else 31 - x
        for k in range(LEVEL):
            col = paint(x, k, u)
            if col:
                c.px(x, y0 + k, col)
    return c


def walls(sink: SpriteSink) -> None:
    lit = [hexc("#a9a595"), hexc("#948f80"), hexc("#7d796c"), hexc("#69655a")]
    for side in ("l", "r"):
        rng = rng_for("wall", side)
        ramp = lit if side == "l" else [shade(c, 0.82) for c in lit]
        cracks = {(rng.randint(0, 15), rng.randint(2, LEVEL - 2)) for _ in range(9)}

        def paint(x, k, u, ramp=ramp, cracks=cracks):
            if k == 0:
                return hexc("#7dbb5c")                          # sunlit grass lip
            if k == 1:
                return hexc("#3f7a33")                          # overhang shadow under it
            band = (k + (u // 5) % 2 * 2) // 4                 # staggered strata
            col = ramp[min(3, band % 3 + (1 if k > LEVEL - 4 else 0))]
            if (u, k) in cracks:
                col = shade(col, 0.72)
            if k == LEVEL - 1:
                col = shade(col, 0.8)
            return col
        sink.save(f"wall_{side}", _face(side, paint), (16, 8), crop=False)


def stairs(sink: SpriteSink) -> None:
    tread, riser, edge = hexc("#d2cbb4"), hexc("#9a9482"), hexc("#6f6a5c")
    for side in ("l", "r"):
        def paint(x, k, u, side=side):
            if u < 2 or u > 13:
                return edge                                      # stone cheeks on both sides
            col = tread if k % 4 in (0, 1) else riser
            return col if side == "l" else shade(col, 0.86)
        sink.save(f"stairs_{side}", _face(side, paint), (16, 8), crop=False)


def waterfalls(sink: SpriteSink, frames: int = 4) -> None:
    deep, mid, foam = hexc("#3a88bd"), hexc("#5fb0de"), hexc("#d8f1fb")
    for side in ("l", "r"):
        for f in range(frames):
            def paint(x, k, u, f=f, side=side):
                if u < 1 or u > 14:
                    return shade(deep, 0.8)
                streak = (u * 5 + (k - f * 3)) % 12
                col = foam if (u % 3 == 0 and streak < 4) else mid if streak < 7 else deep
                if k < 2:
                    col = foam if (u + f) % 2 == 0 else mid         # lip of the fall
                if k >= LEVEL - 2 and (u + f) % 3 != 0:
                    col = foam                                       # churn at the bottom
                return col if side == "l" else shade(col, 0.9)
            sink.save(f"fall_{side}_{f}", _face(side, paint), (16, 8), crop=False)


def dry_tile(sink: SpriteSink) -> None:
    """Cracked riverbed, shown where water used to run during the drought."""
    c = Canvas(TW, TH)
    rng = rng_for("dry")
    base, dark, light = hexc("#b9a47a"), hexc("#8f7b56"), hexc("#cdb98e")
    for y in range(TH):
        for x in range(TW):
            if abs(x + 0.5 - 16) / 16 + abs(y + 0.5 - 8) / 8 <= 1.0:
                r = rng.random()
                c.px(x, y, light if r < 0.12 else dark if (x * 3 + y * 7) % 11 == 0 or r > 0.93 else base)
    sink.save("tile_dry", c, (16, 8), crop=False)


def bench(sink: SpriteSink) -> None:
    c = Canvas(40, 32)
    ax, ay = 20, 24
    c.shadow(ax, ay, 12, 3, 60)
    wood, dark, light = hexc("#a9794a"), hexc("#7a5330"), hexc("#c99a66")
    c.rect(ax - 11, ay - 9, ax + 11, ay - 7, wood)        # seat
    c.rect(ax - 11, ay - 10, ax + 11, ay - 10, light)
    c.rect(ax - 11, ay - 17, ax + 11, ay - 14, wood)      # back rest
    c.rect(ax - 11, ay - 18, ax + 11, ay - 18, light)
    for x in (ax - 10, ax + 9):
        c.rect(x, ay - 17, x + 1, ay - 1, dark)           # legs / posts
    outline(c, OUT_BROWN)
    sink.save("bench", c, (ax, ay))


def menhir(sink: SpriteSink) -> None:
    rng = rng_for("menhir")
    c = Canvas(32, 48)
    ax, ay = 16, 42
    c.shadow(ax, ay, 8, 3, 64)
    ramp = [hexc("#c7c9bd"), hexc("#a4a79b"), hexc("#82857b"), hexc("#64675f")]
    for y in range(ay - 28, ay + 1):
        t = (y - (ay - 28)) / 28
        half = 3 + int(3 * math.sin(t * math.pi * 0.9) + t * 2)
        for x in range(ax - half, ax + half + 1):
            rel = (x - ax) / max(1, half)
            col = ramp[0] if rel < -0.5 else ramp[1] if rel < 0.1 else ramp[2] if rel < 0.6 else ramp[3]
            if rng.random() < 0.07:
                col = shade(col, 0.85)
            c.px(x, y, col)
    for x, y in ((ax - 1, ay - 20), (ax, ay - 19), (ax + 1, ay - 20), (ax, ay - 14), (ax - 1, ay - 13)):
        c.px(x, y, hexc("#e9d27a"))                       # worn carving that catches the light
    for _ in range(4):
        c.px(rng.randint(ax - 4, ax + 4), ay - rng.randint(0, 5), hexc("#6b9a4a"))
    outline(c, OUT_GRAY)
    sink.save("menhir", c, (ax, ay))


def tree_giant(sink: SpriteSink) -> None:
    rng = rng_for("giant")
    c = Canvas(112, 128)
    ax, ay = 56, 116
    c.shadow(ax, ay, 26, 8, 70)
    _trunk(c, ax, 66, ay, 16)
    for dx in range(-11, 12):                               # root flare
        h = max(0, 6 - abs(dx) // 2)
        for k in range(h):
            c.px(ax + dx, ay - k, BARK[0] if dx < -3 else BARK[1] if dx < 5 else BARK[2])
    c.ellipse(ax - 4, ay - 20, ax + 4, ay - 4, hexc("#2a1a10"))      # the hollow
    c.ellipse(ax - 2, ay - 16, ax + 2, ay - 6, hexc("#160d08"))
    ramp = [hexc("#a7d873"), hexc("#72b450"), hexc("#4f9040"), hexc("#30662f")]
    circles = [(56, 44, 28), (34, 54, 19), (78, 54, 19), (56, 24, 19), (40, 34, 17), (72, 34, 17), (56, 60, 22)]
    blob_shaded(c, circles, ramp, rng=rng, noise=0.14)
    for _ in range(40):
        x, y = rng.randint(22, 90), rng.randint(8, 76)
        if c.get(x, y)[3] and c.get(x, y) in ramp[1:]:
            c.px(x, y, ramp[0] if rng.random() < 0.5 else ramp[3])
    outline(c, OUT_GREEN)
    sink.save("tree_giant", c, (ax, ay))


def lanterns(sink: SpriteSink) -> None:
    for name, glass, core in (("lantern_off", "#6f7480", "#565b66"), ("lantern_on", "#ffd36a", "#fff3c0")):
        c = Canvas(24, 44)
        ax, ay = 12, 38
        c.shadow(ax, ay, 5, 2, 60)
        c.rect(ax - 1, ay - 24, ax, ay, hexc("#5a4630"))                 # post
        c.rect(ax - 2, ay - 1, ax + 1, ay, hexc("#3f3122"))
        c.rect(ax - 4, ay - 33, ax + 3, ay - 32, hexc("#3b2f24"))        # cap
        c.rect(ax - 3, ay - 31, ax + 2, ay - 25, hexc(glass))            # glass
        c.rect(ax - 1, ay - 30, ax, ay - 27, hexc(core))
        c.rect(ax - 4, ay - 24, ax + 3, ay - 24, hexc("#3b2f24"))
        outline(c, OUT_BROWN)
        sink.save(name, c, (ax, ay))


def cloud_shadows(sink: SpriteSink) -> None:
    """Soft dithered blobs; drawn dark and translucent over the world to suggest drifting clouds."""
    for v, (w, h, lobes) in enumerate(((150, 70, 5), (110, 52, 4), (190, 84, 6))):
        rng = rng_for("cloud", v)
        c = Canvas(w, h)
        blobs = [(rng.uniform(0.25, 0.75) * w, rng.uniform(0.35, 0.65) * h, rng.uniform(0.18, 0.3) * w) for _ in range(lobes)]
        for y in range(h):
            for x in range(w):
                d = min(math.hypot((x - bx) / br, (y - by) / (br * 0.5)) for bx, by, br in blobs)
                if d < 1.0:
                    edge = (1.0 - d) * 3.2                                     # dither only near the rim
                    if edge >= 1.0 or edge > (BAYER[y % 4][x % 4] + 0.5) / 16.0:
                        c.px(x, y, (255, 255, 255, 255))
        sink.save(f"cloud_{v}", c, (w // 2, h // 2), crop=False)


def glow(sink: SpriteSink) -> None:
    """Radial dithered disc used for warm window light and fireflies."""
    size = 64
    c = Canvas(size, size)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x + 0.5 - size / 2, y + 0.5 - size / 2) / (size / 2)
            if d < 1.0:
                a = (1.0 - d) ** 1.6
                if a > (BAYER[y % 4][x % 4] + 0.5) / 16.0 * 0.9:
                    c.px(x, y, (255, 255, 255, int(70 + 150 * a)))
    sink.save("glow", c, (size // 2, size // 2), crop=False)


def sepia(sink: SpriteSink) -> None:
    """Memory backdrop: an old photograph of the valley."""
    W, H = 320, 180
    rng = rng_for("sepia")
    c = Canvas(W, H)
    stops = [hexc("#5b3f28"), hexc("#8a6540"), hexc("#c49a62"), hexc("#e6c690"), hexc("#f2ddb0")]
    for y in range(H):
        t = y / (H - 1) * 0.72
        seg = min(len(stops) - 2, int(t * (len(stops) - 1)))
        lt = t * (len(stops) - 1) - seg
        for x in range(W):
            c.px(x, y, stops[seg + 1] if lt > (BAYER[y % 4][x % 4] + 0.5) / 16.0 else stops[seg])
    for base, amp, freq, col in ((118, 14, 0.021, "#9a7448"), (136, 10, 0.034, "#7a5936"), (154, 7, 0.05, "#5b4028")):
        for x in range(W):
            top = int(base + math.sin(x * freq + base) * amp + math.sin(x * freq * 2.7) * amp * 0.3)
            c.rect(x, top, x, H - 1, hexc(col))
    c.rect(150, 96, 152, 132, hexc("#3f2c1b"))                     # a lone tree and a figure beside it
    c.disc(151, 90, 13, hexc("#4d3622"))
    c.rect(176, 122, 178, 134, hexc("#2e2014"))
    c.disc(177, 119, 2, hexc("#2e2014"))
    for y in range(H):                                              # vignette + photo grain
        for x in range(W):
            d = math.hypot((x - W / 2) / (W / 2), (y - H / 2) / (H / 2))
            col = c.get(x, y)
            if d > 0.75 and (d - 0.75) * 3 > (BAYER[y % 4][x % 4] + 0.5) / 16.0:
                col = shade(col, 0.6)
            if rng.random() < 0.015:
                col = shade(col, 1.15)
            c.px(x, y, col)
    sink.save("bg_sepia", c, (0, 0), crop=False)


def dusk(sink: SpriteSink) -> None:
    """Festival night: lantern-lit valley under a deep blue sky."""
    W, H = 320, 180
    rng = rng_for("festival")
    c = Canvas(W, H)
    stops = [hexc("#141a3c"), hexc("#27306a"), hexc("#4b3f86"), hexc("#8a4f8c"), hexc("#d27a6a")]
    for y in range(126):
        t = y / 125
        seg = min(len(stops) - 2, int(t * (len(stops) - 1)))
        lt = t * (len(stops) - 1) - seg
        for x in range(W):
            c.px(x, y, stops[seg + 1] if lt > (BAYER[y % 4][x % 4] + 0.5) / 16.0 else stops[seg])
    for _ in range(70):
        c.px(rng.randint(0, W - 1), rng.randint(0, 70), hexc("#f1ecff"))
    for base, amp, freq, col in ((120, 12, 0.02, "#2a2f5c"), (140, 9, 0.035, "#1f2447"), (158, 6, 0.05, "#151935")):
        for x in range(W):
            top = int(base + math.sin(x * freq + base) * amp)
            c.rect(x, top, x, H - 1, hexc(col))
    for i in range(26):                                             # strings of lanterns
        x = 12 + i * 12
        y = int(96 + math.sin(i * 0.9) * 5 + (i % 5) * 1.5)
        c.px(x, y - 2, hexc("#3a2f52"))
        c.rect(x - 1, y - 1, x + 1, y + 1, hexc("#ffd36a"))
        c.px(x, y, hexc("#fff3c0"))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            c.px(x + dx, y + dy, hexc("#c98a4a"))
    sink.save("bg_festival", c, (0, 0), crop=False)


def generate(sink: SpriteSink) -> None:
    walls(sink)
    stairs(sink)
    waterfalls(sink)
    dry_tile(sink)
    bench(sink)
    menhir(sink)
    tree_giant(sink)
    lanterns(sink)
    cloud_shadows(sink)
    glow(sink)
    sepia(sink)
    dusk(sink)

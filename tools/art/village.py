"""A lived-in valley: village props, more kinds of trees, water plants, ruins, animals and UI markers.

Everything is anchored at its ground point (the centre of the tile it stands on), like tools/art/objects.py.
"""
from __future__ import annotations

import math

from .common import Canvas, SpriteSink, blob_shaded, hexc, mix, outline, rng_for, shade, snow_roof
from .objects import BARK, OUT_BROWN, OUT_GRAY, OUT_GREEN, _trunk
from .tiles import DIAMOND, DIAMOND_SET, TH, TW, _base_tile

WOOD, WOOD_D, WOOD_L = hexc("#a87a4a"), hexc("#7a5433"), hexc("#cf9c64")
STRAW, STRAW_D, STRAW_L = hexc("#e3c35e"), hexc("#b8963c"), hexc("#f3dd8a")
STONE = [hexc("#c7c9bd"), hexc("#a4a79b"), hexc("#82857b"), hexc("#64675f")]


def iso(ox, oy):
    """(u, v, z) in tile units / art px -> canvas pixels. u runs down-right, v down-left."""
    def P(u, v, z=0.0):
        return ox + 16 * (u - v), oy + 8 * (u + v) - z
    return P


def box(c, P, u0, u1, v0, v1, z0, z1, left, right, top=None):
    """An isometric box: the +v face (lit), the +u face (shaded) and optionally the top."""
    c.poly([P(u0, v1, z0), P(u1, v1, z0), P(u1, v1, z1), P(u0, v1, z1)], left)
    c.poly([P(u1, v1, z0), P(u1, v0, z0), P(u1, v0, z1), P(u1, v1, z1)], right)
    if top is not None:
        c.poly([P(u0, v0, z1), P(u1, v0, z1), P(u1, v1, z1), P(u0, v1, z1)], top)


# ================================================================ ground tiles
def stone_tiles(sink: SpriteSink) -> None:
    """Cobbles for the village square."""
    ramp = [hexc("#b9b4a4"), hexc("#aaa594"), hexc("#c9c4b3"), hexc("#8f8a7b")]
    for v in range(2):
        rng = rng_for("stone", v)
        c = Canvas(TW, TH)
        tones = {}
        for x, y in DIAMOND:
            a = (x + 2 * y + v * 4) // 8                                   # rows of slabs along grid x
            b = (2 * y - x + 64 + (a % 2) * 4) // 8                        # staggered joints
            seam = (x + 2 * y + v * 4) % 8 < 2 or (2 * y - x + 64 + (a % 2) * 4) % 8 == 0
            tone = tones.setdefault((a, b), rng.choice((ramp[0], ramp[0], ramp[1], ramp[2])))
            c.px(x, y, ramp[3] if seam else tone)
        sink.save(f"tile_stone_{v}", c, (16, 8), crop=False)


def paddy_tiles(sink: SpriteSink) -> None:
    """Flooded rice paddy: shallow water, a grass dike on the rim, rows of seedlings."""
    water, deep, glint = hexc("#6fb3c9"), hexc("#5a9db6"), hexc("#bfe6ee")
    dike, dike_d = hexc("#6aa64c"), hexc("#4c8a3b")
    for v in range(2):
        rng = rng_for("paddy", v)
        c = Canvas(TW, TH)
        for x, y in DIAMOND:
            edge = any((x + dx, y + dy) not in DIAMOND_SET for dx, dy in ((2, 0), (-2, 0), (0, 1), (0, -1)))
            if edge:
                c.px(x, y, dike if y < 9 else dike_d)
                continue
            col = deep if rng.random() < 0.18 else water
            if rng.random() < 0.04:
                col = glint
            c.px(x, y, col)
        for i in range(4):                                      # seedlings in rows along the grid
            for j in range(4):
                x, y = 16 + (i - j) * 4 + v, 3 + (i + j) * 2
                if (x, y) in DIAMOND_SET and (x - 2, y) in DIAMOND_SET and (x + 2, y) in DIAMOND_SET:
                    c.px(x, y, hexc("#2f7a34"))
                    c.px(x, y - 1, hexc("#6fc456"))
                    c.px(x + 1, y - 2, hexc("#a6e37a"))
        sink.save(f"tile_paddy_{v}", c, (16, 8), crop=False)


def flower_grass(sink: SpriteSink) -> None:
    """Two extra grass variants with clover and tiny blossoms, so big lawns do not look tiled."""
    ramp = [hexc("#5d9c45"), hexc("#68a84f"), hexc("#528f3d"), hexc("#7dbb5c")]
    for v, dots in ((4, ("#f6f2e6", "#f5d442")), (5, ("#e9a6c0", "#bfe08a"))):
        rng = rng_for("grass", v)
        c = _base_tile(ramp, rng, (0.0, 0.2, 0.12))
        for _ in range(7):
            x, y = rng.choice(DIAMOND)
            if (x, y + 1) in DIAMOND_SET and (x, y - 1) in DIAMOND_SET:
                c.px(x, y - 1, ramp[3])
                c.px(x, y, ramp[3])
                c.px(x, y + 1, hexc("#3f7a33"))
        for _ in range(4):
            x, y = rng.choice(DIAMOND)
            if (x + 1, y) in DIAMOND_SET and (x - 1, y) in DIAMOND_SET:
                c.px(x, y, hexc(dots[rng.randint(0, 1)]))
        sink.save(f"tile_grass_{v}", c, (16, 8), crop=False)


# ================================================================ farm and village props
def haystack(sink: SpriteSink) -> None:
    rng = rng_for("haystack")
    c = Canvas(48, 48)
    ax, ay = 24, 40
    c.shadow(ax, ay, 14, 4, 64)
    ramp = [STRAW_L, STRAW, hexc("#cfae4c"), STRAW_D]
    blob_shaded(c, [(ax, ay - 10, 12), (ax, ay - 19, 9), (ax, ay - 25, 5)], ramp, rng=rng, noise=0.2)
    c.rect(ax - 12, ay - 4, ax + 12, ay - 1, STRAW_D)
    for _ in range(26):                                          # loose straws
        x, y = rng.randint(ax - 11, ax + 11), rng.randint(ay - 26, ay - 2)
        if c.get(x, y)[3]:
            c.px(x, y, STRAW_L if rng.random() < 0.5 else STRAW_D)
            c.px(x, y + 1, STRAW_D)
    c.rect(ax, ay - 34, ax, ay - 29, WOOD_D)                     # the pole it is stacked around
    outline(c, OUT_BROWN)
    sink.save("haystack", c, (ax, ay))


def hay_bale(sink: SpriteSink) -> None:
    c = Canvas(40, 32)
    ax, ay = 20, 22
    c.shadow(ax, ay + 1, 12, 3, 60)
    P = iso(ax, ay)
    box(c, P, -0.38, 0.38, -0.28, 0.28, 0, 11, STRAW, STRAW_D, STRAW_L)
    for z in (3, 7):
        c.line(P(-0.38, 0.28, z), P(0.38, 0.28, z), hexc("#cfae4c"))
    for u in (-0.15, 0.15):                                      # binding twine
        c.line(P(u, 0.28, 0), P(u, 0.28, 11), hexc("#8a5d36"))
        c.line(P(u, 0.28, 11), P(u, -0.28, 11), hexc("#8a5d36"))
    outline(c, OUT_BROWN)
    sink.save("hay_bale", c, (ax, ay))


def crates(sink: SpriteSink) -> None:
    c = Canvas(48, 48)
    ax, ay = 24, 34
    c.shadow(ax, ay + 1, 13, 4, 60)
    P = iso(ax, ay)

    def crate(u, v, z, s=0.3, h=10):
        box(c, P, u - s, u + s, v - s, v + s, z, z + h, WOOD, WOOD_D, WOOD_L)
        c.line(P(u - s, v + s, z + h / 2), P(u + s, v + s, z + h / 2), WOOD_D)
        c.line(P(u + s, v + s, z + h / 2), P(u + s, v - s, z + h / 2), shade(WOOD_D, 0.8))
    crate(-0.18, -0.12, 0)
    crate(0.22, 0.2, 0, 0.26, 9)
    crate(-0.14, -0.1, 10, 0.26, 9)
    for i, col in enumerate(("#d9322c", "#f08a2a", "#d9322c", "#7fb548")):   # produce peeking out of the open one
        x, y = P(0.1 + i * 0.09, 0.2, 9)
        c.disc(x, y - 1, 2, hexc(col))
    outline(c, OUT_BROWN)
    sink.save("crates", c, (ax, ay))


def cart(sink: SpriteSink) -> None:
    c = Canvas(64, 48)
    ax, ay = 32, 36
    c.shadow(ax, ay + 1, 20, 5, 60)
    P = iso(ax, ay)
    wheel, rim = hexc("#5b3a22"), hexc("#3b2616")
    bx, by = P(0.1, -0.45, 6)                                    # far wheel
    c.disc(bx, by, 6, rim)
    c.disc(bx, by, 4, wheel)
    box(c, P, -0.6, 0.6, -0.36, 0.36, 8, 16, WOOD, WOOD_D)
    c.poly([P(-0.6, -0.36, 16), P(0.6, -0.36, 16), P(0.6, 0.36, 16), P(-0.6, 0.36, 16)], hexc("#8f6740"))
    rng = rng_for("cart")
    for _ in range(40):                                          # a load of hay
        u, v = rng.uniform(-0.5, 0.5), rng.uniform(-0.28, 0.28)
        x, y = P(u, v, 16 + rng.uniform(0, 6) * (1 - abs(u)))
        c.rect(x - 1, y - 1, x + 1, y, STRAW if rng.random() < 0.6 else STRAW_L)
    for z in (11, 14):
        c.line(P(-0.6, 0.36, z), P(0.6, 0.36, z), WOOD_D)
    fx, fy = P(0.1, 0.45, 6)                                     # near wheel
    c.disc(fx, fy, 7, rim)
    c.disc(fx, fy, 5, wheel)
    c.line((fx - 4, fy), (fx + 4, fy), hexc("#a87a4a"))
    c.line((fx, fy - 4), (fx, fy + 4), hexc("#a87a4a"))
    c.px(fx, fy, hexc("#e8c85a"))
    c.line(P(-0.6, 0.2, 9), P(-1.15, 0.2, 3), WOOD_D, 2)         # the shafts rest on the ground
    c.line(P(-0.6, -0.2, 9), P(-1.15, -0.2, 3), WOOD_D, 2)
    outline(c, OUT_BROWN)
    sink.save("cart", c, (ax, ay))


def woodpile(sink: SpriteSink) -> None:
    c = Canvas(40, 32)
    ax, ay = 20, 24
    c.shadow(ax, ay, 12, 3, 60)
    ring, core = hexc("#d9b27a"), hexc("#b98a55")
    rows = [(-9, 0, 4), (-1, 0, 4), (7, 0, 4), (-5, -7, 4), (3, -7, 4), (-1, -14, 4)]
    for dx, dy, r in rows:
        c.disc(ax + dx, ay - 5 + dy, r, BARK[1])
        c.disc(ax + dx, ay - 5 + dy, r - 1, ring)
        c.disc(ax + dx, ay - 5 + dy, 1, core)
    outline(c, OUT_BROWN)
    sink.save("woodpile", c, (ax, ay))


def anvil(sink: SpriteSink) -> None:
    c = Canvas(28, 28)
    ax, ay = 14, 22
    c.shadow(ax, ay, 8, 3, 60)
    c.rect(ax - 5, ay - 6, ax + 4, ay, BARK[1])                              # stump it stands on
    c.rect(ax + 2, ay - 6, ax + 4, ay, shade(BARK[1], 0.8))
    iron, light = hexc("#55565f"), hexc("#9a9ca8")
    c.rect(ax - 3, ay - 10, ax + 2, ay - 7, iron)
    c.rect(ax - 7, ay - 14, ax + 6, ay - 11, iron)
    c.poly([(ax - 7, ay - 14), (ax - 11, ay - 14), (ax - 7, ay - 11)], iron)   # horn
    c.rect(ax - 8, ay - 14, ax + 6, ay - 14, light)
    outline(c, OUT_BROWN)
    sink.save("anvil", c, (ax, ay))


def lamp_posts(sink: SpriteSink) -> None:
    for name, glass, core in (("lamp_post", "#7b8794", "#5f6a76"), ("lamp_post_on", "#ffd36a", "#fff3c0")):
        c = Canvas(32, 60)
        ax, ay = 14, 54
        c.shadow(ax, ay, 5, 2, 60)
        iron, iron_l = hexc("#3b3a40"), hexc("#5a5962")
        c.rect(ax - 2, ay - 2, ax + 1, ay, iron)
        c.rect(ax - 1, ay - 44, ax, ay - 2, iron)
        c.rect(ax - 1, ay - 44, ax - 1, ay - 2, iron_l)
        c.rect(ax - 1, ay - 46, ax + 8, ay - 45, iron)           # arm
        c.px(ax + 1, ay - 44, iron)
        c.rect(ax + 7, ay - 44, ax + 7, ay - 42, iron)           # chain
        c.rect(ax + 4, ay - 41, ax + 10, ay - 40, iron)          # lantern cap
        c.rect(ax + 5, ay - 39, ax + 9, ay - 33, hexc(glass))
        c.rect(ax + 6, ay - 38, ax + 8, ay - 35, hexc(core))
        c.rect(ax + 5, ay - 32, ax + 9, ay - 32, iron)
        outline(c, hexc("#1f1e24"))
        sink.save(name, c, (ax, ay))


def flowerbed(sink: SpriteSink) -> None:
    rng = rng_for("flowerbed")
    c = Canvas(40, 32)
    ax, ay = 20, 22
    P = iso(ax, ay)
    c.shadow(ax, ay + 2, 13, 3, 50)
    box(c, P, -0.4, 0.4, -0.3, 0.3, 0, 5, WOOD, WOOD_D)
    c.poly([P(-0.4, -0.3, 5), P(0.4, -0.3, 5), P(0.4, 0.3, 5), P(-0.4, 0.3, 5)], hexc("#5e3d28"))
    cols = ["#e0475a", "#f5d442", "#f6f2e6", "#c66bd0", "#f08a2a"]
    for i in range(11):
        u, v = rng.uniform(-0.32, 0.32), rng.uniform(-0.22, 0.22)
        x, y = P(u, v, 5)
        h = rng.randint(3, 6)
        c.rect(x, y - h, x, y, hexc("#4a8a3c"))
        c.px(x - 1, y - h + 2, hexc("#6ab04c"))
        col = hexc(cols[i % len(cols)])
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            c.px(x + dx, y - h + dy, col)
        c.px(x, y - h, hexc("#ffe9a0"))
    outline(c, OUT_BROWN)
    sink.save("flowerbed", c, (ax, ay))


def clothesline(sink: SpriteSink) -> None:
    c = Canvas(56, 48)
    ax, ay = 28, 38
    P = iso(ax, ay)
    a, b = P(-0.75, 0, 0), P(0.75, 0, 0)
    c.shadow(a[0], a[1], 4, 2, 50)
    c.shadow(b[0], b[1], 4, 2, 50)
    for x, y in (a, b):
        c.rect(x - 1, y - 26, x, y, WOOD)
        c.rect(x, y - 26, x, y, WOOD_D)
    c.line((a[0], a[1] - 25), (b[0], b[1] - 25), hexc("#d8caa0"))
    cloths = [(0.16, "#f1ecef", 11, 7), (0.42, "#d9453a", 9, 9), (0.68, "#5a8fe0", 12, 6), (0.88, "#f2e3a0", 6, 8)]
    for t, col, h, w in cloths:
        x = int(a[0] + (b[0] - a[0]) * t)
        y = int(a[1] - 25 + (b[1] - a[1]) * t)
        c.rect(x - w // 2, y + 1, x + w // 2, y + h, hexc(col))
        c.rect(x + w // 2 - 1, y + 1, x + w // 2, y + h, shade(hexc(col), 0.82))
        c.px(x - w // 2, y, hexc("#8a5d36"))
        c.px(x + w // 2, y, hexc("#8a5d36"))
    outline(c, OUT_BROWN)
    sink.save("clothesline", c, (ax, ay))


def coop(sink: SpriteSink) -> None:
    """Chicken coop on stilts with a ramp."""
    c = Canvas(56, 56)
    ax, ay = 28, 42
    P = iso(ax, ay)
    c.poly([P(-0.6, -0.5), P(0.6, -0.5), P(0.6, 0.6), P(-0.6, 0.6)], (10, 20, 15, 55))
    for u, v in ((-0.42, 0.36), (0.42, 0.36), (0.42, -0.36)):
        c.line(P(u, v, 0), P(u, v, 6), WOOD_D, 2)
    wall, wall_d = hexc("#d8b98a"), hexc("#b3936a")
    box(c, P, -0.45, 0.45, -0.4, 0.4, 6, 20, wall, wall_d)
    for z in (10, 14, 18):
        c.line(P(-0.45, 0.4, z), P(0.45, 0.4, z), shade(wall, 0.9))
    c.poly([P(-0.12, 0.4, 6), P(0.12, 0.4, 6), P(0.12, 0.4, 15), P(-0.12, 0.4, 15)], hexc("#3b2616"))   # hatch
    c.line(P(0, 0.4, 6), P(0, 0.85, 0), WOOD, 3)                                                       # ramp
    roof, roof_d = hexc("#b4533b"), hexc("#8f3f2e")
    c.poly([P(-0.6, 0.55, 18), P(0.6, 0.55, 18), P(0.6, 0, 30), P(-0.6, 0, 30)], roof)
    c.poly([P(0.6, 0.55, 18), P(0.6, 0, 30), P(0.6, -0.55, 18)], roof_d)
    c.line(P(-0.6, 0.55, 18), P(0.6, 0.55, 18), hexc("#7e3322"), 2)
    outline(c, OUT_BROWN)
    sink.save("coop", c, (ax, ay))
    snow_roof(sink, "coop", (c.w, c.h), (ax, ay), [P(-0.6, 0.55, 18), P(0.6, 0.55, 18), P(0.6, 0, 30), P(-0.6, 0, 30)],
              side=[P(0.6, 0.55, 18), P(0.6, 0, 30), P(0.6, -0.55, 18)], eaves=[(P(-0.6, 0.55, 18), P(0.6, 0.55, 18))])


def barn(sink: SpriteSink) -> None:
    """A big red barn, footprint 3x2 (same as a house)."""
    c = Canvas(160, 140)
    ox, oy = 80, 100
    P = iso(ox, oy)
    c.poly([P(-1.6, -1.0), P(1.6, -1.0), P(1.6, 1.1), P(-1.6, 1.1)], (10, 20, 15, 55))
    u0, u1, v0, v1, wall_h, ridge_h = -1.3, 1.3, -0.8, 0.8, 30.0, 52.0
    red, red_d, trim = hexc("#b5432f"), hexc("#8f3223"), hexc("#f1e6cf")
    box(c, P, u0, u1, v0, v1, 0, wall_h, red, red_d)
    c.poly([P(u1, v0, wall_h), P(u1, v1, wall_h), P(u1, 0, ridge_h)], shade(red_d, 0.94))
    for u in [u0 + i * 0.26 for i in range(1, 10)]:                                 # vertical boards
        c.line(P(u, v1, 0), P(u, v1, wall_h), shade(red, 0.9))
    for v in (-0.5, -0.2, 0.1, 0.4):
        c.line(P(u1, v, 0), P(u1, v, wall_h), shade(red_d, 0.9))
    da, db, dz = -0.55, 0.25, 22                                                    # double door with a white X
    c.poly([P(da, v1, 0), P(db, v1, 0), P(db, v1, dz), P(da, v1, dz)], hexc("#7c2d20"))
    for a, b in (((da, 0), (db, 0)), ((da, dz), (db, dz)), ((da, 0), (da, dz)), ((db, 0), (db, dz)),
                 ((da, 0), (db, dz)), ((da, dz), (db, 0)), (((da + db) / 2, 0), ((da + db) / 2, dz))):
        c.line(P(a[0], v1, a[1]), P(b[0], v1, b[1]), trim)
    c.poly([P(u1, -0.18, 30), P(u1, 0.18, 30), P(u1, 0.18, 40), P(u1, -0.18, 40)], hexc("#3b2616"))   # hay loft
    c.line(P(u1, -0.18, 30), P(u1, 0.18, 30), trim)
    c.poly([P(0.7, v1, 12), P(1.05, v1, 12), P(1.05, v1, 21), P(0.7, v1, 21)], trim)
    c.poly([P(0.75, v1, 13.5), P(1.0, v1, 13.5), P(1.0, v1, 19.5), P(0.75, v1, 19.5)], hexc("#3b2616"))
    roof, roof_b, roof_c = hexc("#5c5f6b"), hexc("#4a4d58"), hexc("#383a44")
    ru0, ru1, rv, eave = u0 - 0.22, u1 + 0.22, v1 + 0.22, wall_h - 3
    c.poly([P(ru0, rv, eave), P(ru1, rv, eave), P(ru1, 0, ridge_h + 3), P(ru0, 0, ridge_h + 3)], roof)
    for k in range(1, 7):
        t = k / 7
        c.line(P(ru0, rv * (1 - t), eave + (ridge_h + 3 - eave) * t), P(ru1, rv * (1 - t), eave + (ridge_h + 3 - eave) * t), roof_b)
    c.line(P(ru0, rv, eave), P(ru1, rv, eave), roof_c, 2)
    c.poly([P(ru1, rv, eave), P(ru1, 0, ridge_h + 3), P(ru1 + 0.12, 0, ridge_h + 3), P(ru1 + 0.12, rv, eave)], roof_c)
    c.line(P(ru0, 0, ridge_h + 3), P(ru1, 0, ridge_h + 3), hexc("#8a8d99"))
    outline(c, OUT_BROWN)
    sink.save("barn", c, (ox, oy))
    snow_roof(sink, "barn", (c.w, c.h), (ox, oy), [P(ru0, rv, eave), P(ru1, rv, eave), P(ru1, 0, ridge_h + 3), P(ru0, 0, ridge_h + 3)],
              side=[P(ru1, rv, eave), P(ru1, 0, ridge_h + 3), P(ru1 + 0.12, 0, ridge_h + 3), P(ru1 + 0.12, rv, eave)],
              eaves=[(P(ru0, rv, eave), P(ru1, rv, eave))], rows=6)


def hut(sink: SpriteSink) -> None:
    """Gubuk: an open bamboo shelter with a thatched roof, where farmers rest. Footprint 2x1."""
    c = Canvas(110, 96)
    ox, oy = 55, 66
    P = iso(ox, oy)
    c.poly([P(-1.1, -0.6), P(1.1, -0.6), P(1.1, 0.7), P(-1.1, 0.7)], (10, 20, 15, 50))
    bam, bam_d = hexc("#c9b46a"), hexc("#9a8748")
    for u, v in ((-0.85, -0.35), (0.85, -0.35)):
        c.line(P(u, v, 0), P(u, v, 30), bam_d, 2)
    box(c, P, -0.9, 0.9, -0.4, 0.4, 7, 10, bam, bam_d, hexc("#dccb8a"))            # raised floor
    for i in range(1, 9):
        u = -0.9 + i * 0.2
        c.line(P(u, -0.4, 10), P(u, 0.4, 10), bam_d)
    for u, v in ((-0.85, 0.35), (0.85, 0.35)):
        c.line(P(u, v, 0), P(u, v, 30), bam, 2)
    th, th_d, th_l = hexc("#b9954a"), hexc("#8e6f35"), hexc("#d8b866")
    c.poly([P(-1.1, 0.6, 26), P(1.1, 0.6, 26), P(1.1, 0, 44), P(-1.1, 0, 44)], th)
    c.poly([P(1.1, 0.6, 26), P(1.1, 0, 44), P(1.1, -0.6, 26)], th_d)
    rng = rng_for("hut")
    for k in range(1, 6):
        t = k / 6
        c.line(P(-1.1, 0.6 * (1 - t), 26 + 18 * t), P(1.1, 0.6 * (1 - t), 26 + 18 * t), th_d)
    for _ in range(60):
        u, t = rng.uniform(-1.05, 1.05), rng.random()
        x, y = P(u, 0.6 * (1 - t), 26 + 18 * t)
        c.px(x, y, th_l)
    for i in range(23):                                                             # ragged eave
        u = -1.1 + i * 0.1
        x, y = P(u, 0.6, 26)
        c.rect(x, y, x, y + (2 if i % 2 else 3), th_d)
    outline(c, OUT_BROWN)
    sink.save("hut", c, (ox, oy))
    snow_roof(sink, "hut", (c.w, c.h), (ox, oy), [P(-1.1, 0.6, 26), P(1.1, 0.6, 26), P(1.1, 0, 44), P(-1.1, 0, 44)],
              side=[P(1.1, 0.6, 26), P(1.1, 0, 44), P(1.1, -0.6, 26)], eaves=[(P(-1.1, 0.6, 26), P(1.1, 0.6, 26))], rows=5)


def tent(sink: SpriteSink) -> None:
    c = Canvas(64, 48)
    ax, ay = 32, 36
    P = iso(ax, ay)
    c.poly([P(-0.7, -0.6), P(0.7, -0.6), P(0.7, 0.7), P(-0.7, 0.7)], (10, 20, 15, 50))
    cloth, cloth_d = hexc("#d9c8a0"), hexc("#b3a07a")
    c.poly([P(-0.6, 0.55, 0), P(0.6, 0.55, 0), P(0.6, 0, 24), P(-0.6, 0, 24)], cloth)
    c.poly([P(0.6, 0.55, 0), P(0.6, 0, 24), P(0.6, -0.55, 0)], cloth_d)
    c.poly([P(0.6, 0.3, 0), P(0.6, 0, 15), P(0.6, -0.3, 0)], hexc("#3b2616"))        # the opening
    c.line(P(-0.6, 0, 24), P(0.6, 0, 24), hexc("#8a5d36"))
    for k in (0.3, 0.6):
        c.line(P(-0.6, 0.55 * (1 - k), 24 * k), P(0.6, 0.55 * (1 - k), 24 * k), shade(cloth, 0.9))
    c.line(P(-0.2, 0.55, 0), P(-0.2, 0, 24), hexc("#b4533b"))
    outline(c, OUT_BROWN)
    sink.save("tent", c, (ax, ay))


def campfire(sink: SpriteSink) -> None:
    for f in range(3):
        c = Canvas(32, 40)
        ax, ay = 16, 32
        c.shadow(ax, ay, 9, 3, 60)
        for dx, dy in ((-7, 0), (-4, 3), (2, 4), (7, 1), (5, -3), (-2, -4)):          # ring of stones
            c.rect(ax + dx - 1, ay + dy - 2, ax + dx + 1, ay + dy - 1, STONE[1])
            c.px(ax + dx - 1, ay + dy - 2, STONE[0])
        c.line((ax - 5, ay - 1), (ax + 5, ay - 4), BARK[2], 2)
        c.line((ax - 5, ay - 4), (ax + 5, ay - 1), BARK[1], 2)
        flame = [(-3, 9, "#e2552c"), (-2, 12, "#f08a2a"), (-1, 9 + (f % 2) * 3, "#f7c948"), (0, 14 - f, "#f08a2a"),
                 (1, 10 + f * 2, "#f7c948"), (2, 12 - f, "#f08a2a"), (3, 8 + (f == 1) * 2, "#e2552c")]
        for dx, h, col in flame:
            c.rect(ax + dx, ay - 4 - h, ax + dx, ay - 4, hexc(col))
        c.rect(ax - 1, ay - 8, ax + 1, ay - 4, hexc("#fff3c0"))
        c.px(ax + (f - 1) * 3, ay - 20 - f, hexc("#f7c948"))                           # a spark
        sink.save(f"campfire_{f}", c, (ax, ay))


def beehive(sink: SpriteSink) -> None:
    c = Canvas(28, 36)
    ax, ay = 14, 30
    c.shadow(ax, ay, 8, 3, 60)
    for x in (ax - 6, ax + 5):
        c.rect(x, ay - 6, x + 1, ay, WOOD_D)
    body, body_d = hexc("#f1e6cf"), hexc("#cdbf9a")
    for i in range(3):
        y1 = ay - 6 - i * 6
        c.rect(ax - 7, y1 - 5, ax + 7, y1, body)
        c.rect(ax + 4, y1 - 5, ax + 7, y1, body_d)
        c.rect(ax - 7, y1, ax + 7, y1, hexc("#a8956c"))
    c.rect(ax - 2, ay - 8, ax + 2, ay - 7, hexc("#3b2616"))
    c.rect(ax - 8, ay - 26, ax + 8, ay - 24, hexc("#b4533b"))
    c.px(ax - 4, ay - 14, hexc("#f5d442"))
    c.px(ax + 9, ay - 20, hexc("#f5d442"))
    outline(c, OUT_BROWN)
    sink.save("beehive", c, (ax, ay))


def signpost(sink: SpriteSink) -> None:
    c = Canvas(40, 48)
    ax, ay = 20, 40
    c.shadow(ax, ay, 6, 2, 60)
    c.rect(ax - 1, ay - 30, ax, ay, hexc("#8a5d36"))
    c.rect(ax, ay - 30, ax, ay, hexc("#6a4527"))
    board, edge = hexc("#c8a06a"), hexc("#9a7448")
    for y, dirn in ((ay - 29, 1), (ay - 21, -1)):
        x0, x1 = (ax - 3, ax + 10) if dirn > 0 else (ax - 11, ax + 2)
        c.rect(x0, y, x1, y + 5, board)
        c.rect(x0, y + 5, x1, y + 5, edge)
        tip = x1 + 1 if dirn > 0 else x0 - 1
        for k in range(3):
            c.rect(tip + dirn * k, y + k, tip + dirn * k, y + 5 - k, board)
        c.rect(x0 + 2, y + 2, x1 - 2, y + 2, hexc("#6a4a2b"))
    outline(c, OUT_BROWN)
    sink.save("signpost", c, (ax, ay))


def flags(sink: SpriteSink) -> None:
    """Umbul-umbul: tall festival banners that ripple (2 frames)."""
    for f in range(2):
        c = Canvas(28, 64)
        ax, ay = 8, 58
        c.shadow(ax, ay, 4, 2, 50)
        c.rect(ax - 1, ay - 52, ax, ay, hexc("#c9b46a"))
        c.rect(ax, ay - 52, ax, ay, hexc("#9a8748"))
        cols = [hexc("#d9453a"), hexc("#f5d442"), hexc("#f1ecef")]
        for k in range(34):
            y = ay - 51 + k
            wave = int(round(math.sin(k * 0.45 + f * math.pi) * 1.5))
            w = max(2, 9 - k // 5)
            col = cols[(k // 6) % 3]
            c.rect(ax + 1, y, ax + 1 + w + wave, y, col)
            c.px(ax + 1 + w + wave, y, shade(col, 0.8))
        outline(c, OUT_BROWN)
        sink.save(f"flag_{f}", c, (ax, ay))


def boat(sink: SpriteSink) -> None:
    c = Canvas(56, 32)
    ax, ay = 28, 18
    hull, hull_d, inside = hexc("#a87a4a"), hexc("#7a5433"), hexc("#5b3a22")
    pts = [(ax - 22, ay - 5), (ax - 12, ay + 3), (ax + 12, ay + 5), (ax + 23, ay - 2), (ax + 14, ay - 7), (ax - 12, ay - 8)]
    c.poly(pts, hull)
    c.poly([(ax - 22, ay - 5), (ax - 12, ay + 3), (ax + 12, ay + 5), (ax + 23, ay - 2), (ax + 12, ay), (ax - 12, ay - 2)], hull_d)
    c.poly([(ax - 17, ay - 5), (ax - 11, ay - 2), (ax + 12, ay - 1), (ax + 18, ay - 3), (ax + 12, ay - 6), (ax - 11, ay - 7)], inside)
    c.line((ax - 3, ay - 7), (ax - 3, ay - 1), WOOD_L, 2)                          # bench
    c.line((ax + 6, ay - 5), (ax + 20, ay - 11), WOOD_L)                           # oar
    c.rect(ax + 19, ay - 13, ax + 22, ay - 11, WOOD)
    for x in range(ax - 20, ax + 22, 4):                                           # ripples
        c.px(x, ay + 6 + (x % 3 == 0), hexc("#a9dcf1"))
    outline(c, OUT_BROWN, None)
    sink.save("boat", c, (ax, ay))


def pumpkin(sink: SpriteSink) -> None:
    c = Canvas(28, 24)
    ax, ay = 14, 18
    c.shadow(ax, ay, 8, 2, 60)
    ramp = [hexc("#f6b04a"), hexc("#e88a2a"), hexc("#c96a1e"), hexc("#a3521a")]
    blob_shaded(c, [(ax - 3, ay - 5, 5), (ax + 3, ay - 5, 5), (ax, ay - 5, 5)], ramp)
    c.rect(ax, ay - 12, ax, ay - 10, hexc("#4a8a3c"))
    c.px(ax + 1, ay - 12, hexc("#6ab04c"))
    for dx in (-8, 9):
        c.px(ax + dx, ay - 1, hexc("#5ea648"))
        c.px(ax + dx + (1 if dx < 0 else -1), ay - 2, hexc("#4a8a3c"))
    outline(c, OUT_BROWN)
    sink.save("pumpkin", c, (ax, ay))


# ================================================================ more trees and plants
def tree_palm(sink: SpriteSink) -> None:
    c = Canvas(72, 88)
    ax, ay = 34, 78
    c.shadow(ax, ay, 11, 4, 60)
    trunk = [hexc("#b08a5a"), hexc("#8f6c42"), hexc("#6f5232")]
    top = (ax + 6, ay - 52)
    for k in range(53):                                           # a leaning, ringed trunk
        t = k / 52
        x = ax + int(round(6 * t * t))
        y = ay - k
        w = 3 if k < 40 else 2
        for i in range(-w + 1, w):
            c.px(x + i, y, trunk[0] if i < 0 else trunk[1] if i < w - 1 else trunk[2])
        if k % 5 == 0:
            for i in range(-w + 1, w):
                c.px(x + i, y, trunk[2])
    leaf, leaf_d, leaf_l = hexc("#4f9a4a"), hexc("#2f6f35"), hexc("#86c65a")
    for ang, ln in ((200, 26), (160, 24), (-20, 26), (20, 24), (235, 20), (-55, 20), (270, 15), (125, 16), (55, 16)):
        a = math.radians(ang)
        for k in range(ln):
            t = k / ln
            x = top[0] + math.cos(a) * k
            y = top[1] - math.sin(a) * k * 0.55 + t * t * 13
            wid = max(1, int(3 * (1 - t) + 1))
            for j in range(wid):
                c.px(int(x), int(y) + j, leaf if j < wid - 1 else leaf_d)
            c.px(int(x), int(y) - 0, leaf_l if k % 3 == 0 else leaf)
    for dx, dy in ((-2, 2), (2, 3), (0, 5)):
        c.disc(top[0] + dx, top[1] + dy, 2, hexc("#6b4a2a"))        # coconuts
    outline(c, OUT_GREEN)
    sink.save("tree_palm", c, (ax, ay))


def tree_banana(sink: SpriteSink) -> None:
    c = Canvas(56, 64)
    ax, ay = 28, 56
    c.shadow(ax, ay, 9, 3, 60)
    stem = [hexc("#9cc46a"), hexc("#7fa650"), hexc("#5f8a3c")]
    for y in range(ay - 26, ay + 1):
        for i in range(-2, 3):
            c.px(ax + i, y, stem[0] if i < 0 else stem[1] if i < 2 else stem[2])
    leaf, leaf_d, leaf_l, rib = hexc("#5fae4a"), hexc("#3d8a3a"), hexc("#9bd96a"), hexc("#c6e88a")
    top = (ax, ay - 26)
    for ang, ln in ((150, 22), (30, 22), (100, 20), (200, 17), (-20, 17), (70, 16)):
        a = math.radians(ang)
        for k in range(ln):
            t = k / ln
            x = top[0] + math.cos(a) * k
            y = top[1] - math.sin(a) * k * 0.8 + t * t * 12
            half = int(1 + 4 * math.sin(t * math.pi) + 0.5)
            for j in range(-half, half + 1):
                c.px(int(x), int(y) + j, leaf_l if j < -half + 1 else leaf if j < half else leaf_d)
            c.px(int(x), int(y), rib)
    for i, (dx, dy) in enumerate(((3, 4), (4, 6), (5, 8), (3, 7))):                  # a hand of bananas
        c.rect(ax + dx, ay - 26 + dy, ax + dx, ay - 24 + dy, hexc("#f5d442"))
    outline(c, OUT_GREEN)
    sink.save("tree_banana", c, (ax, ay))


def bamboo(sink: SpriteSink) -> None:
    rng = rng_for("bamboo")
    c = Canvas(48, 80)
    ax, ay = 24, 72
    c.shadow(ax, ay, 12, 4, 60)
    cane, cane_d, node = hexc("#8fc05a"), hexc("#5f8f3c"), hexc("#d5e89a")
    leaf, leaf_d = hexc("#6fb04c"), hexc("#3f7f3a")
    for dx, h, lean in ((-9, 50, -4), (-4, 62, -1), (1, 66, 2), (6, 56, 4), (10, 44, 6)):
        for k in range(h):
            x = ax + dx + int(round(lean * (k / h) ** 2))
            y = ay - k
            c.px(x, y, cane)
            c.px(x + 1, y, cane_d)
            if k % 9 == 8:
                c.px(x, y, node)
                c.px(x + 1, y, node)
            if k > h * 0.45 and k % 4 == 0:                        # leaf sprays
                side = -1 if (k // 4 + dx) % 2 else 1
                ln = rng.randint(4, 7)
                for j in range(1, ln):
                    c.px(x + side * j, y - j // 3 + (j * j) // 12, leaf if j < ln - 1 else leaf_d)
                    if j > 1:
                        c.px(x + side * j, y - j // 3 + (j * j) // 12 + 1, leaf_d)
    outline(c, OUT_GREEN)
    sink.save("bamboo", c, (ax, ay))


def _canopy_tree(sink, name, ramp, circles, trunk_top, size=(64, 72), anchor=(32, 62), trunk_w=6, dots=None, out=OUT_GREEN,
                 seed=None):
    rng = rng_for(seed or name)
    c = Canvas(*size)
    ax, ay = anchor
    c.shadow(ax, ay, 14, 4, 62)
    _trunk(c, ax, trunk_top, ay, trunk_w)
    blob_shaded(c, circles, ramp, rng=rng, noise=0.14)
    if dots:
        n, cols = dots
        x0 = min(cx - r for cx, _cy, r in circles)
        x1 = max(cx + r for cx, _cy, r in circles)
        y0 = min(cy - r for _cx, cy, r in circles)
        y1 = max(cy + r for _cx, cy, r in circles)
        for _ in range(n):
            x, y = rng.randint(int(x0), int(x1)), rng.randint(int(y0), int(y1))
            if c.get(x, y)[3] and c.get(x, y) in ramp:
                col = hexc(rng.choice(cols))
                c.px(x, y, col)
                c.px(x + 1, y, shade(col, 0.82))
    outline(c, out)
    sink.save(name, c, anchor)


def canopy_trees(sink: SpriteSink) -> None:
    circles = [(32, 28, 15), (22, 34, 10), (42, 34, 10), (32, 19, 10), (25, 25, 9), (40, 25, 9)]
    _canopy_tree(sink, "tree_fruit", [hexc("#a8d86e"), hexc("#78b850"), hexc("#559a44"), hexc("#3a7a38")],
                 circles, 42, dots=(16, ["#e0475a", "#f08a2a"]))
    _canopy_tree(sink, "tree_sakura", [hexc("#ffe3ee"), hexc("#f8bdd3"), hexc("#e792b4"), hexc("#c66d95")],
                 circles, 40, dots=(10, ["#ffffff"]), out=hexc("#7a3f5c"))
    _canopy_tree(sink, "tree_maple", [hexc("#f7b25a"), hexc("#e8843a"), hexc("#cf5a2e"), hexc("#a23f28")],
                 [(32, 27, 15), (21, 33, 10), (43, 33, 10), (32, 17, 10), (24, 23, 9), (41, 24, 9)], 40,
                 dots=(10, ["#f7d27a"]), out=hexc("#6a2a1c"))
    _canopy_tree(sink, "tree_willow", [hexc("#b6dc8a"), hexc("#8cc068"), hexc("#69a252"), hexc("#4a8244")],
                 [(32, 26, 14), (22, 30, 10), (42, 30, 10), (32, 18, 9)], 38, seed="willow0")


def tree_willow_fronds(sink: SpriteSink) -> None:
    """Re-open the willow and hang its fronds (needs the canopy first, so it is a second pass)."""
    import cairo
    img = cairo.ImageSurface.create_from_png(str(sink.out_dir / "tree_willow.png"))
    ax, ay = sink.meta["tree_willow"]["anchor"]
    c = Canvas(img.get_width() + 8, img.get_height() + 8)
    c.paste(img, 4, 0)
    rng = rng_for("willow")
    cols = [hexc("#8cc068"), hexc("#69a252"), hexc("#b6dc8a")]
    for x in range(6, c.w - 6, 2):
        top = None
        for y in range(c.h):
            if c.get(x, y)[3] > 200:
                top = y
        if top is None or top > ay - 18:
            continue
        ln = rng.randint(6, 14)
        for k in range(ln):
            if top + k < ay - 4:
                c.px(x, top + k, cols[(k + x) % 3])
    outline(c, OUT_GREEN)
    sink.save("tree_willow", c, (ax + 4, ay))


def tree_dead(sink: SpriteSink) -> None:
    c = Canvas(48, 64)
    ax, ay = 24, 56
    c.shadow(ax, ay, 9, 3, 55)
    bark = [hexc("#9a8a78"), hexc("#7c6d5c"), hexc("#5c5044")]
    _trunk(c, ax, ay - 30, ay, 5, bark)
    for (x0, y0, x1, y1) in ((0, -28, -10, -42), (0, -24, 11, -38), (-10, -42, -15, -45), (-10, -42, -8, -50),
                             (11, -38, 16, -44), (11, -38, 9, -47), (0, -30, 1, -48), (1, -48, 5, -53)):
        c.line((ax + x0, ay + y0), (ax + x1, ay + y1), bark[1], 2)
        c.line((ax + x0 - 1, ay + y0), (ax + x1 - 1, ay + y1), bark[0], 1)
    outline(c, hexc("#3a322c"))
    sink.save("tree_dead", c, (ax, ay))


def log(sink: SpriteSink) -> None:
    c = Canvas(48, 28)
    ax, ay = 24, 20
    c.shadow(ax, ay, 16, 3, 55)
    P = iso(ax, ay)
    a, b = P(-0.7, 0, 5), P(0.7, 0, 5)
    for k in range(-5, 6):
        col = BARK[0] if k < -2 else BARK[1] if k < 3 else BARK[2]
        c.line((a[0], a[1] + k), (b[0], b[1] + k), col)
    c.ellipse(b[0] - 3, b[1] - 6, b[0] + 3, b[1] + 6, hexc("#d9b27a"))
    c.ellipse(b[0] - 1, b[1] - 3, b[0] + 1, b[1] + 3, hexc("#b98a55"))
    for x, y in ((ax - 6, ay - 12), (ax - 1, ay - 11), (ax + 3, ay - 9)):              # moss on top
        c.rect(x, y, x + 3, y + 1, hexc("#6b9a4a"))
    c.px(ax - 14, ay - 13, hexc("#7fbf58"))
    outline(c, OUT_BROWN)
    sink.save("log", c, (ax, ay))


def mushrooms(sink: SpriteSink) -> None:
    c = Canvas(24, 20)
    ax, ay = 12, 15
    for dx, h, r, col in ((-4, 4, 3, "#d9453a"), (3, 6, 4, "#e2643a"), (0, 2, 2, "#f1e6cf")):
        x = ax + dx
        c.rect(x, ay - h, x, ay, hexc("#f1e6cf"))
        c.ellipse(x - r, ay - h - r + 1, x + r, ay - h + 1, hexc(col))
        c.rect(x - r, ay - h + 1, x + r, ay - h + 1, shade(hexc(col), 0.75))
        if r > 2:
            c.px(x - 1, ay - h - 1, hexc("#fff3e0"))
            c.px(x + 2, ay - h, hexc("#fff3e0"))
    sink.save("mushroom", c, (ax, ay))


def reeds(sink: SpriteSink) -> None:
    rng = rng_for("reeds")
    c = Canvas(24, 32)
    ax, ay = 12, 27
    for dx, h in ((-5, 15), (-2, 21), (1, 18), (4, 22), (6, 13)):
        lean = rng.choice((-1, 0, 1))
        for k in range(h):
            c.px(ax + dx + (lean if k > h * 0.6 else 0), ay - k, hexc("#6fa04a") if k % 5 else hexc("#4f8038"))
        if h > 16:
            x = ax + dx + lean
            c.rect(x, ay - h - 4, x, ay - h, hexc("#6b4a2a"))        # cattail head
            c.px(x, ay - h - 5, hexc("#c9b46a"))
    sink.save("reeds", c, (ax, ay))


def lilypads(sink: SpriteSink) -> None:
    for v in range(2):
        c = Canvas(24, 16)
        ax, ay = 12, 9
        pad, pad_d, pad_l = hexc("#4f9a4a"), hexc("#357a3a"), hexc("#86c65a")
        for dx, dy, rx in ((-4, 0, 4), (4, 2, 3)) if v == 0 else ((0, 0, 5),):
            c.ellipse(ax + dx - rx, ay + dy - 2, ax + dx + rx, ay + dy + 2, pad)
            c.rect(ax + dx - rx + 1, ay + dy + 2, ax + dx + rx - 1, ay + dy + 2, pad_d)
            c.px(ax + dx - 1, ay + dy - 1, pad_l)
            c.px(ax + dx + rx - 1, ay + dy, hexc("#3f90c6"))           # the notch
        if v == 1:
            for dx, dy in ((-1, -2), (1, -2), (0, -3), (0, -1)):
                c.px(ax + dx, ay + dy, hexc("#f8bdd3"))
            c.px(ax, ay - 2, hexc("#fff3c0"))
        sink.save(f"lilypad_{v}", c, (ax, ay))


def tall_grass(sink: SpriteSink) -> None:
    for v in range(2):
        rng = rng_for("tallgrass", v)
        c = Canvas(24, 20)
        ax, ay = 12, 16
        cols = [hexc("#3f7a33"), hexc("#5ea648"), hexc("#8ccd62")]
        for i in range(9):
            dx = -7 + i * 2 + rng.randint(-1, 0)
            h = rng.randint(5, 10) + (2 if v else 0)
            lean = rng.choice((-1, 0, 1))
            for k in range(h):
                x = ax + dx + (lean if k > h * 0.55 else 0)
                c.px(x, ay - k, cols[0] if k < 2 else cols[1] if k < h - 2 else cols[2])
        if v == 1:
            for dx in (-3, 4):
                c.px(ax + dx, ay - 12, hexc("#e9d27a"))                # seed heads
                c.px(ax + dx, ay - 11, hexc("#cfae4c"))
        sink.save(f"tall_grass_{v}", c, (ax, ay))


def fern(sink: SpriteSink) -> None:
    c = Canvas(28, 20)
    ax, ay = 14, 16
    leaf, leaf_d, leaf_l = hexc("#4f9a4a"), hexc("#2f6f35"), hexc("#86c65a")
    for ang in (160, 130, 90, 50, 20):
        a = math.radians(ang)
        for k in range(10):
            x = ax + math.cos(a) * k
            y = ay - math.sin(a) * k * 0.9 + (k * k) / 28
            c.px(int(x), int(y), leaf)
            if k % 2 == 0 and 1 < k < 9:
                c.px(int(x), int(y) - 1, leaf_l)
                c.px(int(x), int(y) + 1, leaf_d)
    sink.save("fern", c, (ax, ay))


def rock_moss(sink: SpriteSink) -> None:
    rng = rng_for("rockmoss")
    c = Canvas(48, 44)
    ax, ay = 24, 36
    c.shadow(ax, ay, 15, 4, 64)
    blob_shaded(c, [(ax, ay - 11, 12), (ax - 8, ay - 7, 8), (ax + 9, ay - 7, 7)], STONE, light=(-0.7, -0.7), rng=rng, noise=0.08)
    moss = [hexc("#8ccd62"), hexc("#6b9a4a"), hexc("#4f8038")]
    for _ in range(70):
        x, y = rng.randint(ax - 13, ax + 12), rng.randint(ay - 23, ay - 12)
        if c.get(x, y)[3]:
            c.px(x, y, rng.choice(moss))
    outline(c, OUT_GRAY)
    sink.save("rock_moss", c, (ax, ay))


# ================================================================ old stones
def ruins(sink: SpriteSink) -> None:
    rng = rng_for("ruin")
    c = Canvas(40, 56)
    ax, ay = 20, 48
    c.shadow(ax, ay, 10, 3, 60)
    P = iso(ax, ay)
    box(c, P, -0.4, 0.4, -0.4, 0.4, 0, 5, STONE[1], STONE[2], STONE[0])
    for k in range(5, 33):                                         # a broken column
        t = (k - 5) / 28
        if t > 0.86 and rng.random() < 0.5:
            continue
        for i in range(-5, 6):
            if t > 0.8 and i > 5 - int((t - 0.8) * 50):
                continue
            col = STONE[0] if i < -2 else STONE[1] if i < 2 else STONE[2]
            if i % 3 == 0:
                col = shade(col, 0.9)
            c.px(ax + i, ay - 4 - k, col)
    for _ in range(12):
        x, y = rng.randint(ax - 5, ax + 5), rng.randint(ay - 34, ay - 6)
        if c.get(x, y)[3]:
            c.px(x, y, hexc("#6b9a4a"))
    c.rect(ax + 9, ay - 2, ax + 13, ay, STONE[1])                    # a fallen drum
    c.px(ax + 9, ay - 2, STONE[0])
    outline(c, OUT_GRAY)
    sink.save("ruin", c, (ax, ay))


def shrine(sink: SpriteSink) -> None:
    """A small stone lantern-shrine: the kind left at a spring. Lit variant glows at night."""
    for name, eye in (("shrine", "#3a3d3a"), ("shrine_on", "#ffd36a")):
        c = Canvas(32, 48)
        ax, ay = 16, 40
        c.shadow(ax, ay, 9, 3, 60)
        P = iso(ax, ay)
        box(c, P, -0.34, 0.34, -0.34, 0.34, 0, 4, STONE[1], STONE[2], STONE[0])
        c.rect(ax - 2, ay - 14, ax + 2, ay - 5, STONE[1])
        c.rect(ax + 1, ay - 14, ax + 2, ay - 5, STONE[2])
        c.rect(ax - 6, ay - 23, ax + 6, ay - 15, STONE[1])            # lantern house
        c.rect(ax + 3, ay - 23, ax + 6, ay - 15, STONE[2])
        c.rect(ax - 3, ay - 21, ax + 1, ay - 17, hexc(eye))
        c.poly([(ax - 9, ay - 23), (ax + 9, ay - 23), (ax + 4, ay - 30), (ax - 4, ay - 30)], STONE[0])
        c.poly([(ax + 9, ay - 23), (ax + 4, ay - 30), (ax + 2, ay - 30), (ax + 4, ay - 23)], STONE[2])
        c.rect(ax - 1, ay - 33, ax + 1, ay - 31, STONE[1])
        c.px(ax - 5, ay - 9, hexc("#6b9a4a"))
        c.px(ax + 3, ay - 2, hexc("#6b9a4a"))
        outline(c, OUT_GRAY)
        sink.save(name, c, (ax, ay))


# ================================================================ animals
def butterfly(sink: SpriteSink) -> None:
    """White so the game can tint it; frame 0 wings open, frame 1 closed."""
    for f in range(2):
        c = Canvas(9, 7)
        w = (255, 255, 255, 255)
        d = (205, 205, 215, 255)
        if f == 0:
            for x, y in ((1, 1), (2, 1), (1, 2), (2, 2), (3, 2), (2, 3), (6, 1), (7, 1), (5, 2), (6, 2), (7, 2), (6, 3)):
                c.px(x, y, w)
            c.px(2, 4, d)
            c.px(6, 4, d)
        else:
            for x, y in ((3, 0), (3, 1), (3, 2), (5, 0), (5, 1), (5, 2)):
                c.px(x, y, w)
        for y in (2, 3, 4):
            c.px(4, y, (60, 50, 60, 255))
        sink.save(f"butterfly_{f}", c, (4, 3), crop=False)


def bird(sink: SpriteSink) -> None:
    body, wing, belly, beak, eye = hexc("#8a6a4a"), hexc("#5f4630"), hexc("#e9dcc0"), hexc("#f0a030"), hexc("#20181a")

    def ground(peck):
        c = Canvas(14, 12)
        ax, ay = 7, 10
        dy = 2 if peck else 0
        c.rect(ax - 3, ay - 6, ax + 2, ay - 2, body)
        c.rect(ax - 2, ay - 3, ax + 1, ay - 2, belly)
        c.rect(ax - 4, ay - 6, ax - 1, ay - 4, wing)
        c.rect(ax - 5, ay - 7, ax - 4, ay - 6, wing)                 # tail
        c.rect(ax + 1, ay - 9 + dy, ax + 3, ay - 6 + dy, body)       # head
        c.px(ax + 2, ay - 8 + dy, eye)
        c.px(ax + 4, ay - 7 + dy, beak)
        c.px(ax - 1, ay - 1, beak)
        c.px(ax + 1, ay - 1, beak)
        outline(c, hexc("#2a1c14"))
        return c, (ax, ay)

    for name, peck in (("bird_idle", False), ("bird_peck", True)):
        c, anchor = ground(peck)
        sink.save(name, c, anchor)
    for f in range(2):
        c = Canvas(18, 12)
        ax, ay = 9, 7
        c.rect(ax - 3, ay - 1, ax + 3, ay + 1, body)
        c.rect(ax + 3, ay - 2, ax + 5, ay, body)
        c.px(ax + 4, ay - 1, eye)
        c.px(ax + 6, ay - 1, beak)
        c.rect(ax - 5, ay - 1, ax - 4, ay, wing)
        if f == 0:
            c.poly([(ax - 2, ay - 1), (ax + 2, ay - 1), (ax - 1, ay - 6)], wing)
        else:
            c.poly([(ax - 2, ay + 1), (ax + 2, ay + 1), (ax - 1, ay + 5)], wing)
        outline(c, hexc("#2a1c14"))
        sink.save(f"bird_fly_{f}", c, (ax, ay))


def duck(sink: SpriteSink) -> None:
    for f in range(2):
        c = Canvas(18, 14)
        ax, ay = 9, 10
        body, body_d, head, beak = hexc("#f1ecdf"), hexc("#cfc8b6"), hexc("#3f7f5a"), hexc("#f0a030")
        c.ellipse(ax - 6, ay - 5, ax + 4, ay, body)
        c.rect(ax - 5, ay - 1, ax + 3, ay, body_d)
        c.rect(ax - 7, ay - 6, ax - 5, ay - 4, body)                   # tail up
        c.rect(ax + 2, ay - 9, ax + 5, ay - 5, head)
        c.px(ax + 4, ay - 8, hexc("#111111"))
        c.rect(ax + 6, ay - 7, ax + 7, ay - 6, beak)
        c.rect(ax + 2, ay - 5, ax + 4, ay - 5, hexc("#f1ecdf"))        # neck ring
        c.rect(ax - 3, ay - 4, ax + 1, ay - 3, body_d)                 # wing
        outline(c, hexc("#2a1c14"))
        for x in range(ax - 8, ax + 8, 3):                             # ripple under it
            c.px(x + f, ay + 1, hexc("#a9dcf1"))
        c.px(ax - 9 + f * 2, ay + 2, hexc("#a9dcf1"))
        sink.save(f"duck_{f}", c, (ax, ay))


def _quadruped(c, ax, ay, body, dark, light, step, head_dy=0, ears="up", tail="up", long=10, tall=6, head=5):
    """A small side-view animal facing right. step: 0 standing, 1/2 two walking poses."""
    legs = [(-long // 2 + 1, 0), (-long // 2 + 3, 0), (long // 2 - 3, 0), (long // 2 - 1, 0)]
    for i, (dx, _) in enumerate(legs):
        lift = 1 if (step == 1 and i in (0, 3)) or (step == 2 and i in (1, 2)) else 0
        c.rect(ax + dx, ay - 4, ax + dx, ay - lift, dark if i in (1, 2) else body)
    c.rect(ax - long // 2, ay - 4 - tall, ax + long // 2, ay - 4, body)
    c.rect(ax - long // 2, ay - 5, ax + long // 2, ay - 4, dark)
    c.rect(ax - long // 2 + 1, ay - 4 - tall, ax + long // 2 - 1, ay - 3 - tall, light)
    hx, hy = ax + long // 2 - 1, ay - 5 - tall + head_dy
    c.rect(hx, hy - head + 2, hx + head, hy + 2, body)
    c.px(hx + head - 1, hy - head + 4, (24, 18, 20, 255))
    c.px(hx + head, hy + 1, dark)
    if ears == "up":
        c.px(hx + 1, hy - head + 1, body)
        c.px(hx + head - 1, hy - head + 1, body)
    else:
        c.rect(hx, hy - head + 3, hx, hy - head + 5, dark)
    tx = ax - long // 2 - 1
    if tail == "up":
        c.rect(tx, ay - 7 - tall, tx, ay - 4 - tall, body)
        c.px(tx - 1, ay - 8 - tall, body)
    else:
        c.rect(tx, ay - 4 - tall, tx, ay - 1 - tall + 2, dark)


def pets(sink: SpriteSink) -> None:
    out = hexc("#2a1c14")
    cat, cat_d, cat_l = hexc("#e69a4a"), hexc("#b9702e"), hexc("#f6c98a")
    for name, step in (("cat_walk_0", 1), ("cat_walk_1", 2), ("cat_idle", 0)):
        c = Canvas(24, 20)
        _quadruped(c, 11, 17, cat, cat_d, cat_l, step, long=9, tall=4, head=4)
        outline(c, out)
        sink.save(name, c, (11, 17))
    c = Canvas(20, 20)                                               # sitting cat, tail curled
    ax, ay = 10, 17
    c.rect(ax - 3, ay - 7, ax + 2, ay, cat)
    c.rect(ax - 3, ay - 1, ax + 2, ay, cat_d)
    c.rect(ax - 2, ay - 12, ax + 3, ay - 7, cat)
    c.px(ax - 2, ay - 13, cat)
    c.px(ax + 3, ay - 13, cat)
    c.px(ax, ay - 10, (24, 18, 20, 255))
    c.px(ax + 2, ay - 10, (24, 18, 20, 255))
    c.px(ax + 1, ay - 8, hexc("#e8907a"))
    c.rect(ax - 1, ay - 5, ax + 1, ay - 2, cat_l)
    c.rect(ax - 6, ay - 1, ax - 4, ay, cat_d)
    c.px(ax - 6, ay - 2, cat_d)
    outline(c, out)
    sink.save("cat_sit", c, (ax, ay))

    dog, dog_d, dog_l = hexc("#f1e6cf"), hexc("#8a5d36"), hexc("#ffffff")
    for name, step, hd in (("dog_walk_0", 1, 0), ("dog_walk_1", 2, 0), ("dog_idle", 0, 0), ("dog_sniff", 0, 4)):
        c = Canvas(28, 24)
        _quadruped(c, 13, 20, dog, dog_d, dog_l, step, head_dy=hd, ears="down", tail="up", long=11, tall=5, head=5)
        c.rect(10, 9, 13, 12, dog_d)                                  # a brown patch
        outline(c, out)
        sink.save(name, c, (13, 20))

    goat, goat_d, goat_l = hexc("#e9e4d8"), hexc("#a9a290"), hexc("#ffffff")
    for name, step, hd in (("goat_0", 0, 0), ("goat_1", 0, 5), ("goat_walk_0", 1, 0), ("goat_walk_1", 2, 0)):
        c = Canvas(30, 26)
        _quadruped(c, 14, 22, goat, goat_d, goat_l, step, head_dy=hd, ears="down", tail="up", long=12, tall=6, head=5)
        hx, hy = 14 + 5, 22 - 11 + hd
        c.rect(hx + 1, hy - 5, hx + 1, hy - 3, hexc("#6b4a2a"))        # horns
        c.rect(hx + 3, hy - 5, hx + 3, hy - 3, hexc("#6b4a2a"))
        c.px(hx + 4, hy + 3, goat_d)                                   # beard
        outline(c, out)
        sink.save(name, c, (14, 22))


# ================================================================ UI markers for the story
def markers(sink: SpriteSink) -> None:
    gold, gold_d, gold_l, ink = hexc("#f7c948"), hexc("#b8862a"), hexc("#fff3c0"), hexc("#3b2616")
    c = Canvas(16, 22)                                               # floating '!' over the story target
    c.rect(5, 1, 10, 12, gold)
    c.rect(9, 1, 10, 12, gold_d)
    c.rect(5, 1, 6, 12, gold_l)
    c.rect(6, 13, 9, 13, gold_d)
    c.rect(6, 16, 9, 19, gold)
    c.rect(9, 16, 9, 19, gold_d)
    outline(c, ink)
    sink.save("ui_marker", c, (8, 21), crop=False)

    c = Canvas(16, 22)                                               # '?' for side errands
    blue, blue_d = hexc("#9fd8ee"), hexc("#4a8fb5")
    for x, y in ((5, 2), (6, 1), (7, 1), (8, 1), (9, 1), (10, 2), (10, 3), (10, 4), (10, 5), (9, 6), (8, 7), (7, 8), (7, 9),
                 (7, 10), (7, 11)):
        c.rect(x, y, x + 1, y + 1, blue)
    c.rect(7, 15, 9, 17, blue)
    c.px(9, 17, blue_d)
    outline(c, ink)
    sink.save("ui_marker_side", c, (8, 21), crop=False)

    for k in range(8):                                               # compass arrows, k * 45 degrees clockwise from east
        c = Canvas(22, 22)
        a = math.radians(k * 45)
        dx, dy = math.cos(a), math.sin(a)
        tip = (10.5 + dx * 9, 10.5 + dy * 9)
        left = (10.5 - dx * 5 - dy * 7, 10.5 - dy * 5 + dx * 7)
        right = (10.5 - dx * 5 + dy * 7, 10.5 - dy * 5 - dx * 7)
        back = (10.5 - dx * 1.5, 10.5 - dy * 1.5)
        c.poly([tip, left, back, right], gold)
        c.poly([tip, back, right], gold_d)
        outline(c, ink)
        sink.save(f"ui_arrow_{k}", c, (11, 11), crop=False)

    c = Canvas(16, 16)                                               # star in front of the main objective
    for x, y in ((7, 1), (8, 1), (7, 2), (8, 2), (6, 3), (9, 3), (6, 4), (9, 4)):
        c.px(x, y, gold_l)
    c.rect(1, 5, 14, 7, gold)
    c.rect(3, 8, 12, 9, gold)
    c.rect(4, 10, 11, 11, gold)
    c.rect(3, 12, 6, 13, gold_d)
    c.rect(9, 12, 12, 13, gold_d)
    c.rect(6, 3, 9, 5, gold)
    c.rect(7, 1, 8, 2, gold_l)
    outline(c, ink)
    sink.save("ui_star", c, (8, 8), crop=False)


def generate(sink: SpriteSink) -> None:
    stone_tiles(sink)
    paddy_tiles(sink)
    flower_grass(sink)
    haystack(sink)
    hay_bale(sink)
    crates(sink)
    cart(sink)
    woodpile(sink)
    anvil(sink)
    lamp_posts(sink)
    flowerbed(sink)
    clothesline(sink)
    coop(sink)
    barn(sink)
    hut(sink)
    tent(sink)
    campfire(sink)
    beehive(sink)
    signpost(sink)
    flags(sink)
    boat(sink)
    pumpkin(sink)
    tree_palm(sink)
    tree_banana(sink)
    bamboo(sink)
    canopy_trees(sink)
    tree_willow_fronds(sink)
    tree_dead(sink)
    log(sink)
    mushrooms(sink)
    reeds(sink)
    lilypads(sink)
    tall_grass(sink)
    fern(sink)
    rock_moss(sink)
    ruins(sink)
    shrine(sink)
    butterfly(sink)
    bird(sink)
    duck(sink)
    pets(sink)
    markers(sink)

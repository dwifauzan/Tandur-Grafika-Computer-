"""World objects: trees, rocks, flowers, fences, the house, ... All anchored at ground level."""
from __future__ import annotations

from .common import Canvas, SpriteSink, blob_shaded, hexc, outline, rng_for, shade, mix, snow_roof

OUT_GREEN = hexc("#1d4a2a")
OUT_BROWN = hexc("#3b2616")
OUT_GRAY = hexc("#3a3d3a")

BARK = [hexc("#9a6a3e"), hexc("#7d5430"), hexc("#5f3f24")]


def _trunk(c: Canvas, cx: int, y0: int, y1: int, w: int = 6, bark=BARK) -> None:
    x0 = cx - w // 2
    for y in range(y0, y1 + 1):
        for x in range(x0, x0 + w):
            k = x - x0
            col = bark[0] if k < w * 0.35 else bark[1] if k < w * 0.75 else bark[2]
            c.px(x, y, col)
    # Root flare at the base.
    c.px(x0 - 1, y1, bark[1])
    c.px(x0 + w, y1, bark[2])
    c.px(x0 - 1, y1 - 1, bark[1])
    c.px(x0 + w, y1 - 1, bark[2])


def tree_oak(sink: SpriteSink) -> None:
    rng = rng_for("oak")
    c = Canvas(64, 72)
    ax, ay = 32, 62
    c.shadow(ax, ay, 15, 5, 64)
    _trunk(c, ax, 40, ay, 7)
    ramp = [hexc("#9fd069"), hexc("#6fb04c"), hexc("#4f9040"), hexc("#356f35")]
    circles = [(32, 28, 16), (21, 34, 11), (43, 34, 11), (32, 18, 11), (24, 24, 10), (41, 24, 10)]
    blob_shaded(c, circles, ramp, rng=rng, noise=0.13)
    # Leaf clusters on the lit side.
    for _ in range(14):
        x, y = rng.randint(16, 46), rng.randint(10, 40)
        if c.get(x, y)[3] and c.get(x, y) != ramp[0]:
            c.px(x, y, ramp[0] if rng.random() < 0.5 else ramp[3])
    outline(c, OUT_GREEN)
    sink.save("tree_oak", c, (ax, ay))


def tree_pine(sink: SpriteSink) -> None:
    c = Canvas(48, 80)
    ax, ay = 24, 70
    c.shadow(ax, ay, 12, 4, 64)
    _trunk(c, ax, 58, ay, 4)
    light, mid, dark, deep = hexc("#4f9a5a"), hexc("#3d8049"), hexc("#2d6a3c"), hexc("#235631")
    tiers = [(6, 24, 8), (20, 38, 11), (34, 52, 14), (46, 62, 17)]  # (apex_y, base_y, half_width)
    for apex, base, hw in tiers:
        for y in range(apex, base + 1):
            t = (y - apex) / max(1, base - apex)
            half = hw * t
            for x in range(int(ax - half), int(ax + half) + 1):
                rel = (x - ax) / max(1.0, half)
                col = light if rel < -0.35 else mid if rel < 0.2 else dark if rel < 0.7 else deep
                if y > base - 2:
                    col = shade(col, 0.82)   # underside of each tier
                c.px(x, y, col)
        # snowless frost highlights at tier tips
        c.px(ax - 1, apex + 1, hexc("#8fd09a"))
    outline(c, OUT_GREEN)
    sink.save("tree_pine", c, (ax, ay))


def tree_birch(sink: SpriteSink) -> None:
    rng = rng_for("birch")
    c = Canvas(56, 72)
    ax, ay = 28, 62
    c.shadow(ax, ay, 12, 4, 60)
    for y in range(36, ay + 1):
        for x in range(ax - 2, ax + 3):
            c.px(x, y, hexc("#ece7d8") if x < ax + 1 else hexc("#c9c3b0"))
    for y in range(40, ay, 5):
        c.px(ax - 1, y, hexc("#3a3a36"))
        c.px(ax, y, hexc("#3a3a36"))
        c.px(ax + 1, y + 2, hexc("#55534b"))
    ramp = [hexc("#c6e07a"), hexc("#9ccb59"), hexc("#7fb548"), hexc("#5f973c")]
    blob_shaded(c, [(28, 26, 13), (19, 31, 9), (37, 31, 9), (28, 17, 9)], ramp, rng=rng, noise=0.14)
    outline(c, hexc("#3c6a2e"))
    sink.save("tree_birch", c, (ax, ay))


def bush(sink: SpriteSink, berries: bool = False) -> None:
    rng = rng_for("bush", berries)
    c = Canvas(40, 32)
    ax, ay = 20, 26
    c.shadow(ax, ay, 10, 3, 60)
    ramp = [hexc("#8fcb62"), hexc("#62a548"), hexc("#4a8a3c"), hexc("#356f35")]
    blob_shaded(c, [(20, 18, 8), (13, 21, 6), (27, 21, 6)], ramp, rng=rng, noise=0.1)
    if berries:
        for _ in range(7):
            x, y = rng.randint(10, 30), rng.randint(14, 25)
            if c.get(x, y)[3]:
                c.px(x, y, hexc("#d9334a"))
                c.px(x, y - 1, hexc("#f06a78"))
    outline(c, OUT_GREEN)
    sink.save("bush_berry" if berries else "bush", c, (ax, ay))


def rock(sink: SpriteSink, name: str, scale: float) -> None:
    rng = rng_for("rock", name)
    c = Canvas(48, 40)
    ax, ay = 24, 32
    c.shadow(ax, ay, int(11 * scale), int(3 * scale) + 1, 64)
    ramp = [hexc("#c7c9bd"), hexc("#a4a79b"), hexc("#82857b"), hexc("#64675f")]
    r = int(9 * scale)
    blob_shaded(c, [(ax, ay - r + 1, r), (ax - r // 2, ay - r // 2, r - 2), (ax + r // 2 + 1, ay - r // 2, r - 3)],
                ramp, light=(-0.7, -0.7), rng=rng, noise=0.08)
    for _ in range(3):  # moss specks
        x, y = rng.randint(ax - r, ax + r), rng.randint(ay - 2 * r, ay - 2)
        if c.get(x, y)[3]:
            c.px(x, y, hexc("#6b9a4a"))
    outline(c, OUT_GRAY)
    sink.save(name, c, (ax, ay))


def stump(sink: SpriteSink) -> None:
    c = Canvas(32, 32)
    ax, ay = 16, 26
    c.shadow(ax, ay, 9, 3, 60)
    c.ellipse(ax - 7, ay - 10, ax + 7, ay - 2, BARK[1])           # body bottom
    c.rect(ax - 7, ay - 8, ax + 7, ay - 5, BARK[1])
    for x in range(ax - 7, ax + 8):
        c.px(x, ay - 4, BARK[2]) if x > ax else c.px(x, ay - 4, BARK[0])
    c.ellipse(ax - 7, ay - 13, ax + 7, ay - 6, hexc("#d9b27a"))   # top face
    c.ellipse(ax - 4, ay - 11, ax + 4, ay - 8, hexc("#c49a63"))
    c.ellipse(ax - 2, ay - 10, ax + 2, ay - 9, hexc("#d9b27a"))
    outline(c, OUT_BROWN)
    sink.save("stump", c, (ax, ay))


def flower(sink: SpriteSink, name: str, petal: str, center: str) -> None:
    rng = rng_for("flower", name)
    c = Canvas(28, 24)
    ax, ay = 14, 18
    stems = [(-5, 2), (1, -1), (6, 3)]
    for ox, oy in stems:
        x, y = ax + ox, ay + oy
        h = rng.randint(4, 6)
        for k in range(h):
            c.px(x, y - k, hexc("#4a8a3c"))
        c.px(x - 1, y - 2, hexc("#5ea648"))
        top = y - h
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            c.px(x + dx, top + dy, hexc(petal))
        c.px(x, top, hexc(center))
    sink.save(name, c, (ax, ay))


def grass_tuft(sink: SpriteSink) -> None:
    c = Canvas(20, 16)
    ax, ay = 10, 13
    for ox, h in ((-3, 4), (0, 6), (3, 5), (-1, 5)):
        for k in range(h):
            c.px(ax + ox + (1 if k > h - 2 else 0) * (1 if ox >= 0 else -1), ay - k,
                 hexc("#8ccd62") if k > h // 2 else hexc("#4a8a3c"))
    sink.save("grass_tuft", c, (ax, ay))


def fences(sink: SpriteSink) -> None:
    wood, wood_d, wood_l = hexc("#a87a4a"), hexc("#7a5433"), hexc("#cf9c64")

    def post(c, x, y):
        c.rect(x - 1, y - 11, x + 1, y, wood)
        c.rect(x + 1, y - 11, x + 1, y, wood_d)
        c.px(x - 1, y - 12, wood_l)
        c.px(x, y - 12, wood_l)
        c.px(x + 1, y - 12, wood)

    # fence_x: segment along grid x (screen down-right). Tile-center anchor.
    c = Canvas(40, 32)
    ax, ay = 20, 22
    p0, p1 = (ax - 8, ay - 4), (ax + 8, ay + 4)
    for h in (4, 8):
        c.line((p0[0], p0[1] - h), (p1[0], p1[1] - h), wood, 2)
        c.line((p0[0], p0[1] - h + 2), (p1[0], p1[1] - h + 2), wood_d, 1)
    post(c, *p0)
    post(c, *p1)
    outline(c, OUT_BROWN)
    sink.save("fence_x", c, (ax, ay))

    # fence_y: segment along grid y (screen down-left).
    c = Canvas(40, 32)
    p0, p1 = (ax + 8, ay - 4), (ax - 8, ay + 4)
    for h in (4, 8):
        c.line((p0[0], p0[1] - h), (p1[0], p1[1] - h), wood, 2)
        c.line((p0[0], p0[1] - h + 2), (p1[0], p1[1] - h + 2), wood_d, 1)
    post(c, *p0)
    post(c, *p1)
    outline(c, OUT_BROWN)
    sink.save("fence_y", c, (ax, ay))

    c = Canvas(24, 32)
    post(c, 12, 22)
    outline(c, OUT_BROWN)
    sink.save("fence_post", c, (12, 22))


def well(sink: SpriteSink) -> None:
    c = Canvas(48, 56)
    ax, ay = 24, 44
    c.shadow(ax, ay, 14, 5, 60)
    st = [hexc("#b7b9ae"), hexc("#9a9d92"), hexc("#7c8077")]
    # stone ring: side + top
    c.ellipse(ax - 11, ay - 14, ax + 11, ay - 1, st[1])
    c.rect(ax - 11, ay - 10, ax + 11, ay - 6, st[1])
    c.ellipse(ax - 11, ay - 17, ax + 11, ay - 5, st[0])
    c.ellipse(ax - 8, ay - 15, ax + 8, ay - 8, hexc("#2e6f9c"))
    c.ellipse(ax - 5, ay - 14, ax + 5, ay - 10, hexc("#4a9fd2"))
    for x in range(ax - 10, ax + 11, 4):                      # brick seams
        c.px(x, ay - 6, st[2])
        c.px(x + 2, ay - 3, st[2])
    # posts + little roof
    wood, wood_d = hexc("#9a6a3e"), hexc("#6f4a2a")
    c.rect(ax - 11, ay - 34, ax - 9, ay - 8, wood)
    c.rect(ax + 9, ay - 34, ax + 11, ay - 8, wood_d)
    c.poly([(ax - 15, ay - 32), (ax, ay - 46), (ax + 15, ay - 32), (ax, ay - 28)], hexc("#b4533b"))
    c.poly([(ax, ay - 46), (ax + 15, ay - 32), (ax, ay - 28)], hexc("#8f3f2e"))
    c.line((ax, ay - 28), (ax, ay - 17), hexc("#d8caa0"))
    outline(c, OUT_BROWN)
    sink.save("well", c, (ax, ay))
    snow_roof(sink, "well", (c.w, c.h), (ax, ay), [(ax - 15, ay - 32), (ax, ay - 46), (ax + 15, ay - 32), (ax, ay - 28)],
              side=[(ax, ay - 46), (ax + 15, ay - 32), (ax, ay - 28)],
              eaves=[((ax - 15, ay - 32), (ax, ay - 28)), ((ax, ay - 28), (ax + 15, ay - 32))])


def sign(sink: SpriteSink) -> None:
    c = Canvas(32, 40)
    ax, ay = 16, 32
    c.shadow(ax, ay, 7, 2, 60)
    c.rect(ax - 1, ay - 18, ax + 1, ay, hexc("#8a5d36"))
    c.rect(ax + 1, ay - 18, ax + 1, ay, hexc("#6a4527"))
    c.rect(ax - 10, ay - 28, ax + 10, ay - 15, hexc("#c8a06a"))
    c.rect(ax - 10, ay - 15, ax + 10, ay - 15, hexc("#9a7448"))
    for k, w in enumerate((16, 12, 14)):
        c.rect(ax - w // 2, ay - 25 + k * 3, ax + w // 2, ay - 25 + k * 3, hexc("#6a4a2b"))
    outline(c, OUT_BROWN)
    sink.save("sign", c, (ax, ay))


def scarecrow(sink: SpriteSink) -> None:
    c = Canvas(48, 64)
    ax, ay = 24, 54
    c.shadow(ax, ay, 9, 3, 60)
    wood = hexc("#9a6a3e")
    c.rect(ax - 1, ay - 36, ax + 1, ay, wood)                         # post
    c.rect(ax - 14, ay - 26, ax + 14, ay - 24, wood)                 # arms
    straw = hexc("#e3c35e")
    for x in (ax - 15, ax - 13, ax + 13, ax + 15):                    # straw hands
        c.rect(x - 1, ay - 24, x, ay - 20, straw)
    c.rect(ax - 6, ay - 28, ax + 6, ay - 12, hexc("#b4533b"))        # shirt
    c.rect(ax - 6, ay - 22, ax + 6, ay - 20, hexc("#d9a64a"))        # stripe
    c.rect(ax - 3, ay - 17, ax - 1, ay - 15, hexc("#4a78a8"))        # patch
    c.ellipse(ax - 6, ay - 42, ax + 6, ay - 29, hexc("#d8bf8a"))     # burlap head
    c.px(ax - 3, ay - 36, hexc("#2b2b2b"))
    c.px(ax + 3, ay - 36, hexc("#2b2b2b"))
    c.line((ax - 3, ay - 32), (ax + 3, ay - 32), hexc("#5a4a38"))
    c.rect(ax - 11, ay - 44, ax + 11, ay - 42, hexc("#a8863d"))      # hat brim
    c.rect(ax - 6, ay - 52, ax + 6, ay - 44, hexc("#c49a45"))        # hat crown
    c.rect(ax - 6, ay - 46, ax + 6, ay - 45, hexc("#7a3a2a"))
    for x in range(ax - 6, ax + 7, 3):                                # straw tufts under the shirt
        c.px(x, ay - 11, straw)
        c.px(x + 1, ay - 10, straw)
    outline(c, OUT_BROWN)
    sink.save("scarecrow", c, (ax, ay))


def barrel(sink: SpriteSink) -> None:
    c = Canvas(28, 32)
    ax, ay = 14, 24
    c.shadow(ax, ay, 8, 3, 60)
    wood, wood_d, band = hexc("#a2713f"), hexc("#7d5430"), hexc("#4c4a47")
    c.ellipse(ax - 7, ay - 6, ax + 7, ay + 1, wood_d)
    c.rect(ax - 7, ay - 17, ax + 7, ay - 2, wood)
    c.rect(ax + 3, ay - 17, ax + 7, ay - 2, wood_d)
    c.rect(ax - 7, ay - 14, ax + 7, ay - 13, band)
    c.rect(ax - 7, ay - 6, ax + 7, ay - 5, band)
    c.ellipse(ax - 7, ay - 21, ax + 7, ay - 13, hexc("#c99560"))
    c.ellipse(ax - 5, ay - 19, ax + 5, ay - 15, hexc("#8d6238"))
    outline(c, OUT_BROWN)
    sink.save("barrel", c, (ax, ay))


# --------------------------------------------------------------------------
# House. Authored with a tiny isometric helper: (u, v, z) in tile units.
# u runs along grid x (screen down-right), v along grid y (screen down-left).
# --------------------------------------------------------------------------
HOUSE_STYLES = {
    # name: (wall_lit, wall_shade, roof_a, roof_b, roof_c, ridge)
    "house":       ("#f1e2bd", "#d3bf93", "#c4563d", "#a8452f", "#7e3322", "#e3856a"),
    "house_blue":  ("#e4e6e8", "#bcc3cc", "#4f79b0", "#3f6395", "#2e4a72", "#86aedb"),
    "house_green": ("#f3ead0", "#d6c8a0", "#5f9a4a", "#4d813b", "#386229", "#9ccf7c"),
}


def house(sink: SpriteSink, name: str = "house") -> None:
    wl, wr, ra, rb, rc, ridge = HOUSE_STYLES[name]
    W, H = 160, 130
    c = Canvas(W, H)
    ox, oy = 80, 92   # anchor: center of the 3x2 footprint at ground level

    def P(u, v, z=0.0):
        return ox + 16 * (u - v), oy + 8 * (u + v) - z

    wall_h = 24.0
    u0, u1, v0, v1 = -1.28, 1.28, -0.78, 0.78
    ridge_h = wall_h + 17

    # Soft ground shadow under the footprint.
    c.poly([P(-1.6, -1.0), P(1.6, -1.0), P(1.6, 1.1), P(-1.6, 1.1)], (10, 20, 15, 55))

    # Stone foundation.
    fnd = hexc("#8d8f86")
    c.poly([P(u0, v1), P(u1, v1), P(u1, v1, 4), P(u0, v1, 4)], fnd)
    c.poly([P(u1, v1), P(u1, v0), P(u1, v0, 4), P(u1, v1, 4)], shade(fnd, 0.8))

    wall_l, wall_r = hexc(wl), hexc(wr)
    # Left wall (faces +v, lit) and right/gable wall (faces +u, shaded).
    c.poly([P(u0, v1, 4), P(u1, v1, 4), P(u1, v1, wall_h), P(u0, v1, wall_h)], wall_l)
    c.poly([P(u1, v1, 4), P(u1, v0, 4), P(u1, v0, wall_h), P(u1, v1, wall_h)], wall_r)
    # Gable triangle above the right wall.
    c.poly([P(u1, v0, wall_h), P(u1, v1, wall_h), P(u1, 0, ridge_h)], shade(hexc(wr), 0.93))

    # Wall plank lines for texture.
    for z in range(8, int(wall_h), 4):
        c.line(P(u0, v1, z), P(u1, v1, z), shade(wall_l, 0.93))
        c.line(P(u1, v1, z), P(u1, v0, z), shade(wall_r, 0.92))

    # Door (left wall) with frame, knob and step.
    du = -0.35
    c.poly([P(du - 0.27, v1, 4), P(du + 0.27, v1, 4), P(du + 0.27, v1, 19), P(du - 0.27, v1, 19)], hexc("#5b3a22"))
    c.poly([P(du - 0.21, v1, 4), P(du + 0.21, v1, 4), P(du + 0.21, v1, 17), P(du - 0.21, v1, 17)], hexc("#8a5d36"))
    kx, ky = P(du + 0.14, v1, 10)
    c.px(kx, ky, hexc("#e8c85a"))
    c.poly([P(du - 0.34, v1 + 0.2, 0), P(du + 0.34, v1 + 0.2, 0), P(du + 0.34, v1, 0), P(du - 0.34, v1, 0)],
           hexc("#a9ab9f"))
    c.poly([P(du - 0.34, v1 + 0.2, 0), P(du + 0.34, v1 + 0.2, 0), P(du + 0.34, v1 + 0.2, 2), P(du - 0.34, v1 + 0.2, 2)],
           hexc("#8d8f86"))

    # Windows: two on the left wall, one on the gable wall.
    def window(face, a, b, z0, z1, fixed):
        pts = ([P(a, fixed, z0), P(b, fixed, z0), P(b, fixed, z1), P(a, fixed, z1)] if face == "l"
               else [P(fixed, a, z0), P(fixed, b, z0), P(fixed, b, z1), P(fixed, a, z1)])
        c.poly(pts, hexc("#5b3a22"))
        inner = ([P(a + 0.05, fixed, z0 + 1.5), P(b - 0.05, fixed, z0 + 1.5), P(b - 0.05, fixed, z1 - 1.5), P(a + 0.05, fixed, z1 - 1.5)]
                 if face == "l" else
                 [P(fixed, a + 0.05, z0 + 1.5), P(fixed, b - 0.05, z0 + 1.5), P(fixed, b - 0.05, z1 - 1.5), P(fixed, a + 0.05, z1 - 1.5)])
        c.poly(inner, hexc("#9fd8ee"))
        mid = (a + b) / 2
        top, bot = ((P(mid, fixed, z1 - 1.5), P(mid, fixed, z0 + 1.5)) if face == "l"
                    else (P(fixed, mid, z1 - 1.5), P(fixed, mid, z0 + 1.5)))
        c.line(top, bot, hexc("#5b3a22"))

    window("l", 0.35, 0.9, 10, 20, v1)
    window("l", -1.05, -0.65, 10, 20, v1)
    window("r", -0.3, 0.3, 10, 20, u1)

    # Roof: front slope (over the left wall). Terracotta tiles with row lines.
    roof_a, roof_b, roof_c = hexc(ra), hexc(rb), hexc(rc)
    ru0, ru1, rv = -1.5, 1.5, v1 + 0.2
    eave_z = wall_h - 3
    c.poly([P(ru0, rv, eave_z), P(ru1, rv, eave_z), P(ru1, 0, ridge_h + 3), P(ru0, 0, ridge_h + 3)], roof_a)
    for k in range(1, 6):
        t = k / 6
        a = (P(ru0, rv + (0 - rv) * t, eave_z + (ridge_h + 3 - eave_z) * t),
             P(ru1, rv + (0 - rv) * t, eave_z + (ridge_h + 3 - eave_z) * t))
        c.line(a[0], a[1], roof_b)
    # Eave shadow on the wall + roof edge fascia
    c.line(P(ru0, rv, eave_z), P(ru1, rv, eave_z), roof_c, 2)
    # Ridge cap and gable-end rake (right side) for thickness.
    c.line(P(ru0, 0, ridge_h + 3), P(ru1, 0, ridge_h + 3), hexc(ridge), 1)
    c.poly([P(ru1, rv, eave_z), P(ru1, 0, ridge_h + 3), P(ru1 + 0.12, 0, ridge_h + 3), P(ru1 + 0.12, rv, eave_z)], roof_c)

    # Chimney sitting on the back slope, peeking above the ridge.
    cu = -0.7
    c.poly([P(cu, -0.2, ridge_h - 4), P(cu + 0.3, -0.2, ridge_h - 4), P(cu + 0.3, -0.2, ridge_h + 14), P(cu, -0.2, ridge_h + 14)], hexc("#9a6f58"))
    c.poly([P(cu + 0.3, -0.2, ridge_h - 4), P(cu + 0.3, 0.1, ridge_h - 4), P(cu + 0.3, 0.1, ridge_h + 14), P(cu + 0.3, -0.2, ridge_h + 14)], hexc("#7c5645"))
    c.poly([P(cu - 0.04, -0.24, ridge_h + 14), P(cu + 0.34, -0.24, ridge_h + 14), P(cu + 0.34, 0.14, ridge_h + 14), P(cu - 0.04, 0.14, ridge_h + 14)], hexc("#5e4034"))
    # Redraw the roof slope part that should overlap the chimney's base.
    c.poly([P(ru0, rv, eave_z), P(ru1, rv, eave_z), P(ru1, 0, ridge_h + 3), P(ru0, 0, ridge_h + 3)], roof_a)
    for k in range(1, 6):
        t = k / 6
        a = (P(ru0, rv + (0 - rv) * t, eave_z + (ridge_h + 3 - eave_z) * t),
             P(ru1, rv + (0 - rv) * t, eave_z + (ridge_h + 3 - eave_z) * t))
        c.line(a[0], a[1], roof_b)
    c.line(P(ru0, rv, eave_z), P(ru1, rv, eave_z), roof_c, 2)
    c.line(P(ru0, 0, ridge_h + 3), P(ru1, 0, ridge_h + 3), hexc(ridge), 1)
    c.poly([P(ru1, rv, eave_z), P(ru1, 0, ridge_h + 3), P(ru1 + 0.12, 0, ridge_h + 3), P(ru1 + 0.12, rv, eave_z)], roof_c)

    outline(c, hexc("#3b2616"))
    sink.save(name, c, (ox, oy))
    snow_roof(sink, name, (W, H), (ox, oy),
              [P(ru0, rv, eave_z), P(ru1, rv, eave_z), P(ru1, 0, ridge_h + 3), P(ru0, 0, ridge_h + 3)],
              side=[P(ru1, rv, eave_z), P(ru1, 0, ridge_h + 3), P(ru1 + 0.12, 0, ridge_h + 3), P(ru1 + 0.12, rv, eave_z)],
              eaves=[(P(ru0, rv, eave_z), P(ru1, rv, eave_z))], rows=5)


def noticeboard(sink: SpriteSink) -> None:
    c = Canvas(48, 48)
    ax, ay = 24, 40
    c.shadow(ax, ay, 12, 3, 60)
    wood, wood_d = hexc("#8a5d36"), hexc("#6a4527")
    c.rect(ax - 12, ay - 30, ax - 10, ay, wood)
    c.rect(ax + 10, ay - 30, ax + 12, ay, wood_d)
    c.rect(ax - 13, ay - 32, ax + 13, ay - 31, wood_d)
    c.rect(ax - 11, ay - 29, ax + 11, ay - 12, hexc("#c8a06a"))
    for (x, y, col) in ((-8, -26, "#f6f0dc"), (-1, -27, "#f2e3a0"), (5, -25, "#dce8f2"), (-6, -19, "#f2d8d0"), (2, -19, "#f6f0dc")):
        c.rect(ax + x, ay + y, ax + x + 5, ay + y + 5, hexc(col))
        c.px(ax + x + 2, ay + y, hexc("#d9322c"))
    outline(c, OUT_BROWN)
    sink.save("noticeboard", c, (ax, ay))


def stall(sink: SpriteSink) -> None:
    """Market stall, footprint 2x1 (u along grid x)."""
    c = Canvas(120, 110)
    ox, oy = 60, 70

    def P(u, v, z=0.0):
        return ox + 16 * (u - v), oy + 8 * (u + v) - z

    c.poly([P(-1.1, -0.6), P(1.1, -0.6), P(1.1, 0.7), P(-1.1, 0.7)], (10, 20, 15, 50))
    wood, wood_d = hexc("#a87a4a"), hexc("#7a5433")
    c.poly([P(-0.85, 0.4, 0), P(0.85, 0.4, 0), P(0.85, 0.4, 13), P(-0.85, 0.4, 13)], wood)
    c.poly([P(0.85, 0.4, 0), P(0.85, -0.3, 0), P(0.85, -0.3, 13), P(0.85, 0.4, 13)], wood_d)
    c.poly([P(-0.85, 0.4, 13), P(0.85, 0.4, 13), P(0.85, -0.3, 13), P(-0.85, -0.3, 13)], hexc("#cda26a"))
    for i, col in enumerate(("#b562b0", "#f08a2a", "#d9322c", "#f1ecef", "#d9322c", "#f08a2a")):
        x, y = P(-0.7 + i * 0.28, 0.05, 13)
        c.disc(x, y - 2, 2, hexc(col))
    for u, v, h in ((-0.9, 0.45, 36), (0.9, 0.45, 36), (-0.9, -0.35, 40), (0.9, -0.35, 40)):
        c.line(P(u, v, 0), P(u, v, h), wood_d if u > 0 else wood, 2)
    n = 6
    for i in range(n):
        u0, u1 = -1.05 + 2.1 * i / n, -1.05 + 2.1 * (i + 1) / n
        col = hexc("#d9453a") if i % 2 == 0 else hexc("#f3ead0")
        c.poly([P(u0, 0.62, 33), P(u1, 0.62, 33), P(u1, -0.45, 42), P(u0, -0.45, 42)], col)
    c.line(P(-1.05, 0.62, 33), P(1.05, 0.62, 33), hexc("#7e2a24"), 2)
    outline(c, OUT_BROWN)
    sink.save("stall", c, (ox, oy))


def windmill(sink: SpriteSink, frame: int = 0, name: str = "windmill") -> None:
    """Windmill, footprint 2x2. Anchor = center of the footprint. `frame` turns the sails by 22.5 degrees."""
    import math
    c = Canvas(170, 170)
    ox, oy = 85, 124

    def P(u, v, z=0.0):
        return ox + 16 * (u - v), oy + 8 * (u + v) - z

    c.poly([P(-1.3, -1.3), P(1.3, -1.3), P(1.3, 1.3), P(-1.3, 1.3)], (10, 20, 15, 50))
    stone_l, stone_r = hexc("#e9dfc8"), hexc("#c6b998")
    b, t, hgt = 0.95, 0.55, 64.0
    c.poly([P(-b, b, 0), P(b, b, 0), P(t, t, hgt), P(-t, t, hgt)], stone_l)
    c.poly([P(b, b, 0), P(b, -b, 0), P(t, -t, hgt), P(t, t, hgt)], stone_r)
    for z in range(8, int(hgt), 8):
        h_ = b + (t - b) * (z / hgt)
        c.line(P(-h_, h_, z), P(h_, h_, z), shade(stone_l, 0.92))
        c.line(P(h_, h_, z), P(h_, -h_, z), shade(stone_r, 0.92))
    c.poly([P(-0.25, b, 0), P(0.25, b, 0), P(0.2, 0.91, 20), P(-0.2, 0.91, 20)], hexc("#5b3a22"))
    wx, wy = P(0, 0.72, 40)
    c.rect(wx - 3, wy - 4, wx + 3, wy + 4, hexc("#5b3a22"))
    c.rect(wx - 2, wy - 3, wx + 2, wy + 3, hexc("#9fd8ee"))
    apex = P(0, 0, hgt + 26)
    c.poly([P(-0.7, 0.7, hgt - 2), P(0.7, 0.7, hgt - 2), apex], hexc("#b4533b"))
    c.poly([P(0.7, 0.7, hgt - 2), P(0.7, -0.7, hgt - 2), apex], hexc("#8f3f2e"))
    hx, hy = P(0, 0.62, hgt - 6)
    for k in range(4):
        ang = math.radians(45 + 90 * k - frame * 22.5)
        dx, dy = math.cos(ang), -math.sin(ang)
        c.line((hx, hy), (hx + dx * 36, hy + dy * 36), hexc("#8a5d36"), 2)
        px_, py_ = -dy, dx
        a1 = (hx + dx * 10, hy + dy * 10)
        a2 = (hx + dx * 36, hy + dy * 36)
        c.poly([a1, a2, (a2[0] + px_ * 9, a2[1] + py_ * 9), (a1[0] + px_ * 9, a1[1] + py_ * 9)], hexc("#f3ead0"))
        c.line(a1, (a1[0] + px_ * 9, a1[1] + py_ * 9), hexc("#cdbf9a"))
    c.disc(hx, hy, 3, hexc("#5b3a22"))
    outline(c, OUT_BROWN)
    sink.save(name, c, (ox, oy), crop=False)


def generate(sink: SpriteSink) -> None:
    tree_oak(sink)
    tree_pine(sink)
    tree_birch(sink)
    bush(sink, False)
    bush(sink, True)
    rock(sink, "rock", 0.8)
    rock(sink, "rock_big", 1.25)
    stump(sink)
    flower(sink, "flower_red", "#e0475a", "#ffe27a")
    flower(sink, "flower_yellow", "#f5d442", "#e08a2a")
    flower(sink, "flower_blue", "#5a8fe0", "#ffffff")
    flower(sink, "flower_white", "#f6f2e6", "#f2b84a")
    grass_tuft(sink)
    fences(sink)
    well(sink)
    sign(sink)
    scarecrow(sink)
    barrel(sink)
    for name in HOUSE_STYLES:
        house(sink, name)
    noticeboard(sink)
    stall(sink)
    windmill(sink)
    for f in range(4):
        windmill(sink, f, f"windmill_{f}")

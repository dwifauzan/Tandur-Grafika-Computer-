"""Crops (4 growth stages each), item/tool icons, and small critters."""
from __future__ import annotations

from .common import Canvas, SpriteSink, blob_shaded, hexc, outline, rng_for, shade

LEAF = [hexc("#9ad66a"), hexc("#6fb04c"), hexc("#4f9040"), hexc("#356f35")]
LEAF_OUT = hexc("#24502c")
SOIL_MOUND = [hexc("#6a4a30"), hexc("#7e5a3a")]


def _mound(c, ax, ay):
    c.ellipse(ax - 5, ay - 3, ax + 5, ay + 1, SOIL_MOUND[0])
    c.ellipse(ax - 4, ay - 4, ax + 4, ay, SOIL_MOUND[1])


def _stem(c, x, y0, y1, col=None):
    for y in range(y1, y0 + 1):
        c.px(x, y, col or LEAF[2])


def _leaf(c, x, y, direction, col=None):
    col = col or LEAF[1]
    c.px(x, y, col)
    c.px(x + direction, y, col)
    c.px(x + direction * 2, y - 1, LEAF[0])


def crop_stages(sink: SpriteSink, cid: str, seed_col: str, produce) -> None:
    ax, ay = 12, 18

    # stage 0: seed mound
    c = Canvas(24, 28)
    _mound(c, ax, ay)
    c.px(ax, ay - 4, hexc(seed_col))
    c.px(ax + 1, ay - 3, hexc(seed_col))
    sink.save(f"crop_{cid}_0", c, (ax, ay))

    # stage 1: sprout
    c = Canvas(24, 28)
    _mound(c, ax, ay)
    _stem(c, ax, ay - 8, ay - 3)
    _leaf(c, ax - 1, ay - 8, -1)
    _leaf(c, ax + 1, ay - 7, 1)
    outline(c, LEAF_OUT)
    sink.save(f"crop_{cid}_1", c, (ax, ay))

    # stage 2: young plant
    c = Canvas(24, 28)
    _mound(c, ax, ay)
    rng = rng_for("young", cid)
    _stem(c, ax, ay - 11, ay - 3)
    for k, y in enumerate((ay - 11, ay - 9, ay - 7)):
        _leaf(c, ax - 1, y, -1)
        _leaf(c, ax + 1, y + 1, 1)
    blob_shaded(c, [(ax, ay - 12, 3)], LEAF, rng=rng, noise=0.05)
    outline(c, LEAF_OUT)
    sink.save(f"crop_{cid}_2", c, (ax, ay))

    # stage 3: mature, crop-specific
    c = Canvas(24, 28)
    _mound(c, ax, ay)
    produce(c, ax, ay)
    outline(c, LEAF_OUT)
    sink.save(f"crop_{cid}_3", c, (ax, ay))


def _mature_turnip(c, ax, ay):
    rng = rng_for("turnip")
    blob_shaded(c, [(ax - 3, ay - 10, 3), (ax + 3, ay - 10, 3), (ax, ay - 12, 4)], LEAF, rng=rng, noise=0.05)
    c.ellipse(ax - 4, ay - 6, ax + 4, ay + 1, hexc("#f1ecef"))       # white bulb
    c.ellipse(ax - 4, ay - 6, ax + 4, ay - 2, hexc("#b562b0"))       # purple shoulders
    c.px(ax - 2, ay - 5, hexc("#d995d4"))
    c.px(ax - 1, ay - 5, hexc("#d995d4"))


def _mature_carrot(c, ax, ay):
    rng = rng_for("carrot")
    for dx in (-4, -2, 0, 2, 4):                                      # feathery tops
        h = 8 + (2 if dx == 0 else 0) - abs(dx) // 2
        for k in range(h):
            c.px(ax + dx + (k // 4) * (1 if dx > 0 else -1 if dx < 0 else 0), ay - 3 - k, LEAF[1 if k % 3 else 0])
    c.px(ax, ay - 2, hexc("#f08a2a"))
    c.rect(ax - 2, ay - 3, ax + 2, ay - 1, hexc("#f08a2a"))           # visible carrot shoulder
    c.px(ax - 1, ay - 3, hexc("#ffb35a"))


def _mature_tomato(c, ax, ay):
    rng = rng_for("tomato")
    c.line((ax, ay - 2), (ax, ay - 20), hexc("#9a6a3e"))               # stake
    blob_shaded(c, [(ax - 3, ay - 13, 4), (ax + 3, ay - 11, 4), (ax, ay - 17, 4), (ax - 2, ay - 7, 3)],
                LEAF, rng=rng, noise=0.06)
    for fx, fy in ((ax - 4, ay - 11), (ax + 4, ay - 9), (ax + 1, ay - 15), (ax - 2, ay - 6)):
        c.disc(fx, fy, 2, hexc("#d9322c"))
        c.px(fx - 1, fy - 1, hexc("#ff8a7a"))
        c.px(fx, fy - 3, hexc("#3f8a3a"))


def crops(sink: SpriteSink) -> None:
    crop_stages(sink, "turnip", "#e8dfe6", _mature_turnip)
    crop_stages(sink, "carrot", "#f0a050", _mature_carrot)
    crop_stages(sink, "tomato", "#e04a3a", _mature_tomato)


# ---------------------------------------------------------------- icons (16x16, anchor top-left)
def _icon(sink, name, draw):
    c = Canvas(16, 16)
    draw(c)
    outline(c, hexc("#2a1c14"))
    sink.save(f"icon_{name}", c, (0, 0), crop=False)


def _seed_packet(label_col, seed_col):
    def draw(c):
        c.rect(3, 2, 12, 14, hexc("#e8d9b0"))
        c.rect(3, 2, 12, 3, hexc(label_col))
        c.rect(3, 13, 12, 14, hexc("#c9b88a"))
        c.rect(5, 6, 10, 10, shade(hexc(label_col), 1.1))
        for x, y in ((6, 7), (8, 9), (9, 7), (7, 9)):
            c.px(x, y, hexc(seed_col))
    return draw


def _turnip(c):
    c.ellipse(3, 6, 12, 14, hexc("#f1ecef"))
    c.ellipse(3, 6, 12, 10, hexc("#b562b0"))
    c.rect(7, 2, 8, 6, hexc("#6fb04c"))
    c.rect(5, 1, 6, 4, hexc("#4f9040"))
    c.rect(9, 1, 10, 4, hexc("#4f9040"))


def _carrot(c):
    c.poly([(4, 5), (11, 5), (8, 15)], hexc("#f08a2a"))
    c.poly([(4, 5), (7, 5), (7, 11)], hexc("#ffb35a"))
    c.rect(5, 1, 6, 5, hexc("#6fb04c"))
    c.rect(8, 0, 9, 5, hexc("#4f9040"))
    c.rect(10, 2, 11, 5, hexc("#6fb04c"))


def _tomato(c):
    c.disc(8, 9, 5, hexc("#d9322c"))
    c.px(6, 7, hexc("#ff8a7a"))
    c.px(7, 6, hexc("#ff8a7a"))
    c.rect(6, 3, 10, 4, hexc("#3f8a3a"))
    c.px(8, 2, hexc("#3f8a3a"))


def _hoe(metal="#b9bdc0", shine="#e2e5e6"):
    def draw(c):
        c.line((3, 13), (11, 3), hexc("#9a6a3e"), 2)
        c.poly([(9, 2), (14, 4), (13, 7), (10, 5)], hexc(metal))
        c.poly([(10, 3), (14, 4), (13, 5), (10, 4)], hexc(shine))
    return draw


def _can(body="#5f86b0", shine="#7ba5cf", dark="#47698e"):
    def draw(c):
        c.rect(3, 6, 10, 13, hexc(body))
        c.rect(3, 6, 5, 13, hexc(shine))
        c.rect(3, 12, 10, 13, hexc(dark))
        c.line((10, 8), (14, 4), hexc(body), 2)
        c.rect(13, 2, 15, 4, hexc(dark))
        c.line((4, 6), (7, 2), hexc(dark))
        c.line((7, 2), (10, 6), hexc(dark))
    return draw


def _coin(c):
    c.disc(8, 8, 6, hexc("#f2c14a"))
    c.disc(8, 8, 4, hexc("#ffdf7a"))
    c.rect(7, 5, 8, 11, hexc("#d9a02a"))


def icons(sink: SpriteSink) -> None:
    _icon(sink, "turnip_seed", _seed_packet("#a04a98", "#e8dfe6"))
    _icon(sink, "carrot_seed", _seed_packet("#d9772a", "#f0a050"))
    _icon(sink, "tomato_seed", _seed_packet("#c4342e", "#ffd0a0"))
    _icon(sink, "turnip", _turnip)
    _icon(sink, "carrot", _carrot)
    _icon(sink, "tomato", _tomato)
    _icon(sink, "hoe", _hoe())
    _icon(sink, "hoe_2", _hoe("#5f8fb8", "#a9d4f0"))                # level 2: blue steel, level 3: gold
    _icon(sink, "hoe_3", _hoe("#e0a52e", "#ffe48a"))
    _icon(sink, "can", _can())
    _icon(sink, "can_2", _can("#a9bccb", "#dcebf5", "#6f8496"))
    _icon(sink, "can_3", _can("#e0a52e", "#ffe48a", "#a8741c"))
    _icon(sink, "coin", _coin)


# ---------------------------------------------------------------- critters
def chicken(sink: SpriteSink) -> None:
    """Side-view chicken facing right. Frames: idle, walk_0, walk_1, peck."""
    body, wing, comb, beak, leg = hexc("#f6f1e6"), hexc("#d8cfba"), hexc("#d9382c"), hexc("#f0b030"), hexc("#d69a2a")
    for name, legs, head_dy in (("idle", (0, 0), 0), ("walk_0", (1, -1), 0), ("walk_1", (-1, 1), 0), ("peck", (0, 0), 3)):
        c = Canvas(20, 20)
        ax, ay = 10, 17
        c.shadow(ax, ay, 5, 1, 60)
        for off in legs:
            c.px(ax - 1 + off, ay - 1, leg)
            c.px(ax + 1 + off * -1 + 1, ay - 1, leg)
            c.px(ax - 1 + off, ay, leg)
        c.ellipse(ax - 5, ay - 9, ax + 4, ay - 2, body)
        c.poly([(ax - 5, ay - 8), (ax - 8, ay - 11), (ax - 4, ay - 6)], body)       # tail
        c.ellipse(ax - 3, ay - 7, ax + 1, ay - 4, wing)
        hx, hy = ax + 4, ay - 10 + head_dy
        c.rect(hx - 1, hy, hx + 2, hy + 3, body)
        c.px(hx, hy - 1, comb)
        c.px(hx + 1, hy - 1, comb)
        c.px(hx + 3, hy + 1, beak)
        c.px(hx + 4, hy + 1, beak)
        c.px(hx + 1, hy + 1, hexc("#2a1c14"))
        outline(c, hexc("#4a3a2a"))
        sink.save(f"chicken_{name}", c, (ax, ay))


def generate(sink: SpriteSink) -> None:
    crops(sink)
    icons(sink)
    chicken(sink)

"""Walking sprites and VN portraits, both driven by a character palette.

A new villager = a new palette dict. Frames are named
    <id>_<dir>_<anim>_<n>     dir: down | up | side (side faces right; the game mirrors it)
                              anim: idle (2 frames) | walk (4 frames)
"""
from __future__ import annotations

from .common import Canvas, SpriteSink, hexc, mix, outline, shade

SKIN_OUTLINE = hexc("#2a1c14")
EYE = hexc("#2b2233")


def pal(**kw):
    base = dict(
        skin="#f0c09a", hair="#6b4429", hair_style="short",
        hat=None, hat_color="#d9b84a", band="#b4402f",
        shirt="#f2efe4", vest=None, overalls=None, pants="#7a5a3a", boots="#4a3022",
        beard=None, scarf=None, headband=None, blush=True,
    )
    base.update(kw)
    return {k: (hexc(v) if isinstance(v, str) and v.startswith("#") else v) for k, v in base.items()}


PALETTES = {
    # The player: straw hat, overalls over a white shirt.
    "player": pal(hat="straw", overalls="#4a78a8", hair="#6b4429"),
    # Kakek Wira: weathered flat cap, white beard, green vest.
    "wira": pal(skin="#e0ab84", hair="#e9e6df", hat="cap", hat_color="#6e5a3c", shirt="#e8dcc0",
                vest="#4f7a4c", pants="#7c6a50", beard="#f2f0ea", blush=False, boots="#3c2a1c"),
    # Mira: fisher-girl with a teal headband and long dark hair.
    "mira": pal(skin="#f4c9a4", hair="#2f2a44", hair_style="long", headband="#2f9fa0", shirt="#f0d7a0",
                vest="#d8793a", pants="#3f5a7a", boots="#5a3a2a"),
    # Pak Darto: market trader with a green straw hat and a brown vest.
    "darto": pal(skin="#d9a272", hair="#2d221c", hat="straw", hat_color="#8fa14e", band="#e0b040", shirt="#f4eddc",
                 vest="#8a5a3a", pants="#4a4038", boots="#3a2a20"),
    # Pak Rentenir: the moneylender, dark flat cap, maroon vest, stern look.
    "rentenir": pal(skin="#d8a780", hair="#2a2a2a", hat="cap", hat_color="#2c2630", shirt="#d9d2c4", vest="#6a2a36",
                    pants="#2f2a32", boots="#1f1a1c", beard="#3a3036", blush=False),
    # Bu Lastri: baker, hair in a bun, red apron.
    "lastri": pal(skin="#e8b890", hair="#4a2f26", hair_style="bun", shirt="#efe6d4", vest="#b04a3a",
                  pants="#5a4a6a", boots="#4a3022"),
    # Bayu: the village kid, always running. Red headband, yellow shirt.
    "bayu": pal(skin="#e9b488", hair="#3a2a20", headband="#d9453a", shirt="#f5d442", pants="#4a78a8", boots="#6a4a30"),
    # Bu Sari: rice farmer in a wide straw hat and a blue vest.
    "sari": pal(skin="#dca47a", hair="#2f2420", hair_style="long", hat="straw", hat_color="#e3c35e", band="#4a78a8",
                shirt="#f1ecef", vest="#4a78a8", pants="#6a5a4a", boots="#3c2a1c"),
    # Pak Joko: the old fisherman, grey cap and beard, teal vest.
    "joko": pal(skin="#c9966a", hair="#8f8f95", hat="cap", hat_color="#5a6a7a", shirt="#d9e4e8", vest="#2f7f80",
                pants="#4a4a52", boots="#2a2420", beard="#b9b9c0", blush=False),
    # Bu Naya: river fish buyer with a teal apron and auburn bun.
    "naya": pal(skin="#dcaa84", hair="#713b32", hair_style="bun", shirt="#f0dfc4", vest="#2f7f80",
                pants="#384d5a", boots="#4a3022", scarf="#e58b63"),
    # Pak Bara: the blacksmith, red headband, dark beard, leather apron.
    "bara": pal(skin="#c78a5e", hair="#2a211d", headband="#c4412f", shirt="#8d8a86", vest="#6b4326",
                pants="#3d3a40", boots="#231b18", beard="#3a2a22", blush=False),
    # Sekar: the aunt everybody talks about. Silver bun, purple shawl.
    "sekar": pal(skin="#e6b48c", hair="#d9d6e0", hair_style="bun", shirt="#f3ead0", vest="#7a5aa8",
                 pants="#5a4a3a", boots="#3c2a1c"),
}


# ---------------------------------------------------------------- walking sprites
def _frame_params(anim, f):
    if anim in ("idle", "show"):
        return dict(up_dy=(0, 1)[f % 2], lift=(0, 0), side=(0, 0), arm=(0, 0), leg_dy=0)
    bob = (0, -1, 0, -1)[f]
    lift = ((0, 0), (1, 0), (0, 0), (0, 1))[f]
    side = ((2, -2), (0, 0), (-2, 2), (0, 0))[f]
    arm = (0, -1, 0, 1)[f]
    return dict(up_dy=bob, lift=lift, side=side, arm=(arm, -arm), leg_dy=0)


def draw_walker(p, direction, anim, f):
    c = Canvas(28, 36)
    ax, ay = 14, 31  # feet contact point
    prm = _frame_params(anim, f)
    dy = prm["up_dy"]
    ox = ax - 12  # sprites authored with a 24px frame centered on x=12 -> shift to canvas
    c.shadow(ax, ay - 1, 8, 2, 70)

    skin, hair = p["skin"], p["hair"]
    shirt, shirt_d = p["shirt"], shade(p["shirt"], 0.8)
    pants, boots = p["pants"], p["boots"]

    def R(x0, y0, x1, y1, col):
        c.rect(x0 + ox, y0 + 1, x1 + ox, y1 + 1, col)

    def PX(x, y, col):
        c.px(x + ox, y + 1, col)

    if direction in ("down", "up"):
        ll, rl = prm["lift"]
        # legs + boots
        for (x0, lift) in ((9, ll), (12, rl)):
            R(x0, 23 - lift, x0 + 2, 28 - lift, pants)
            R(x0 + 2, 23 - lift, x0 + 2, 28 - lift, shade(pants, 0.82))
            R(x0 - (1 if x0 == 9 else 0), 27 - lift, x0 + 2 + (1 if x0 == 12 else 0), 29 - lift, boots)
        # torso
        R(8, 15 + dy, 15, 22 + dy, shirt)
        R(14, 15 + dy, 15, 22 + dy, shirt_d)
        if p["overalls"] is not None:
            ov = p["overalls"]
            if direction == "down":
                R(9, 18 + dy, 14, 22 + dy, ov)
                R(9, 15 + dy, 10, 18 + dy, ov)
                R(13, 15 + dy, 14, 18 + dy, ov)
                PX(10, 19 + dy, hexc("#e8c85a"))
                PX(13, 19 + dy, hexc("#e8c85a"))
            else:
                R(8, 19 + dy, 15, 22 + dy, ov)
                R(9, 15 + dy, 10, 19 + dy, ov)
                R(13, 15 + dy, 14, 19 + dy, ov)
        if p["vest"] is not None:
            v = p["vest"]
            if direction == "down":
                R(8, 15 + dy, 10, 22 + dy, v)
                R(13, 15 + dy, 15, 22 + dy, shade(v, 0.82))
            else:
                R(8, 15 + dy, 15, 22 + dy, v)
                R(14, 15 + dy, 15, 22 + dy, shade(v, 0.82))
        # arms
        al, ar = prm["arm"]
        sleeve = p["vest"] if (p["vest"] is not None and False) else shirt
        if anim == "show":                                   # both arms up, holding something over the hat
            for x0, x1, tone in ((3, 6, 1.0), (17, 20, 0.82)):
                R(x0, 14, x1, 16, shade(sleeve, tone))
                hand = x0 if x0 == 3 else x1 - 1
                R(hand, 4, hand + 1, 14, shade(sleeve, tone))
                R(hand, 1, hand + 1, 3, shade(skin, tone))
        else:
            R(6, 16 + dy + al, 7, 20 + dy + al, sleeve)
            R(16, 16 + dy + ar, 17, 20 + dy + ar, shade(sleeve, 0.82))
            R(6, 21 + dy + al, 7, 22 + dy + al, skin)
            R(16, 21 + dy + ar, 17, 22 + dy + ar, shade(skin, 0.9))
        # long hair hangs behind the shoulders
        if p["hair_style"] == "long":
            if direction == "up":
                R(6, 8 + dy, 17, 19 + dy, hair)
                R(6, 17 + dy, 17, 19 + dy, shade(hair, 0.8))
            else:
                R(6, 8 + dy, 7, 18 + dy, hair)
                R(16, 8 + dy, 17, 18 + dy, shade(hair, 0.85))
        # head
        R(7, 7 + dy, 16, 14 + dy, skin)
        R(16, 8 + dy, 16, 14 + dy, shade(skin, 0.9))
        if direction == "down":
            # hair fringe + sideburns
            R(7, 6 + dy, 16, 8 + dy, hair)
            R(7, 8 + dy, 7, 10 + dy, hair)
            R(16, 8 + dy, 16, 10 + dy, shade(hair, 0.85))
            PX(9, 8 + dy, hair)
            PX(11, 9 + dy, hair) if p["hair_style"] == "short" else None
            # face
            PX(9, 11 + dy, EYE)
            PX(14, 11 + dy, EYE)
            PX(9, 10 + dy, shade(EYE, 1.6)) if False else None
            if p["blush"]:
                PX(8, 12 + dy, hexc("#e8907a"))
                PX(15, 12 + dy, hexc("#e8907a"))
            PX(11, 13 + dy, hexc("#b9604f"))
            PX(12, 13 + dy, hexc("#b9604f"))
            if p["beard"] is not None:
                b = p["beard"]
                R(7, 12 + dy, 16, 14 + dy, b)
                R(8, 15 + dy, 15, 16 + dy, b)
                R(10, 16 + dy, 13, 17 + dy, shade(b, 0.85))
                PX(11, 12 + dy, shade(b, 0.7))
                PX(12, 12 + dy, shade(b, 0.7))
                PX(9, 11 + dy, EYE)
                PX(14, 11 + dy, EYE)
        else:
            R(7, 6 + dy, 16, 14 + dy, hair)
            R(7, 12 + dy, 16, 14 + dy, shade(hair, 0.85))
            PX(10, 8 + dy, shade(hair, 1.25))
            if p["beard"] is not None:
                R(8, 14 + dy, 15, 15 + dy, p["beard"])
        _bun(c, p, dy, ox, 0)
        _hat(c, p, direction, dy, ox)
    else:
        fo, bo = prm["side"]
        # back leg then front leg
        R(10 + bo, 23, 12 + bo, 28, shade(pants, 0.78))
        R(9 + bo, 27, 13 + bo, 29, shade(boots, 0.8))
        R(11 + fo, 23, 13 + fo, 28, pants)
        R(11 + fo, 27, 15 + fo, 29, boots)
        if p["hair_style"] == "long":
            R(7, 8 + dy, 10, 19 + dy, shade(hair, 0.85))
        # back arm (behind torso)
        R(10 - fo // 2, 16 + dy, 12 - fo // 2, 20 + dy, shade(shirt, 0.72))
        R(10 - fo // 2, 21 + dy, 12 - fo // 2, 22 + dy, shade(skin, 0.8))
        # torso
        R(9, 15 + dy, 15, 22 + dy, shirt)
        R(9, 15 + dy, 10, 22 + dy, shirt_d)
        if p["overalls"] is not None:
            ov = p["overalls"]
            R(9, 18 + dy, 15, 22 + dy, ov)
            R(12, 15 + dy, 13, 18 + dy, ov)
            PX(13, 19 + dy, hexc("#e8c85a"))
        if p["vest"] is not None:
            R(11, 15 + dy, 14, 22 + dy, p["vest"])
            R(9, 15 + dy, 10, 22 + dy, shade(p["vest"], 0.8))
        # front arm
        R(11 + fo // 2, 16 + dy, 13 + fo // 2, 20 + dy, shirt)
        R(11 + fo // 2, 21 + dy, 13 + fo // 2, 22 + dy, skin)
        # head
        R(8, 7 + dy, 16, 14 + dy, skin)
        R(17, 10 + dy, 17, 11 + dy, skin)  # nose
        R(8, 6 + dy, 15, 9 + dy, hair)
        R(8, 8 + dy, 10, 13 + dy, hair)
        PX(14, 9 + dy, hair)
        PX(14, 10 + dy, EYE)
        PX(15, 10 + dy, EYE)
        if p["blush"]:
            PX(13, 12 + dy, hexc("#e8907a"))
        PX(16, 13 + dy, hexc("#b9604f"))
        if p["beard"] is not None:
            R(11, 12 + dy, 16, 14 + dy, p["beard"])
            R(12, 15 + dy, 15, 16 + dy, p["beard"])
        _bun(c, p, dy, ox, 1)
        _hat(c, p, "side", dy, ox)
    outline(c, SKIN_OUTLINE)
    # outline() only writes to transparent pixels, so re-stamp the soft shadow afterward is not needed.
    return c, (ax, ay)


def _bun(c, p, dy, ox, shift):
    if p["hair_style"] != "bun":
        return
    hair = p["hair"]
    c.rect(9 + shift + ox, 4 + dy, 14 + shift + ox, 7 + dy, hair)
    c.rect(10 + shift + ox, 4 + dy, 12 + shift + ox, 4 + dy, shade(hair, 1.35))


def _hat(c, p, direction, dy, ox):
    def R(x0, y0, x1, y1, col):
        c.rect(x0 + ox, y0 + 1, x1 + ox, y1 + 1, col)

    def PX(x, y, col):
        c.px(x + ox, y + 1, col)

    style = p["hat"]
    if p["headband"] is not None:
        hb = p["headband"]
        if direction == "side":
            R(8, 6 + dy, 16, 7 + dy, hb)
        else:
            R(7, 6 + dy, 16, 7 + dy, hb)
            if direction == "up":
                PX(16, 8 + dy, hb)
                PX(17, 9 + dy, hb)
    if style == "straw":
        hc, band = p["hat_color"], p["band"]
        if direction == "side":
            R(5, 5 + dy, 19, 6 + dy, shade(hc, 1.1))
            R(5, 6 + dy, 19, 6 + dy, shade(hc, 0.85))
            R(8, 1 + dy, 16, 4 + dy, hc)
            R(8, 4 + dy, 16, 4 + dy, band)
            R(14, 1 + dy, 16, 3 + dy, shade(hc, 0.85))
        else:
            R(5, 5 + dy, 18, 6 + dy, shade(hc, 1.1))
            R(5, 6 + dy, 18, 6 + dy, shade(hc, 0.85))
            R(8, 1 + dy, 15, 4 + dy, hc)
            R(8, 4 + dy, 15, 4 + dy, band)
            R(14, 1 + dy, 15, 3 + dy, shade(hc, 0.85))
        for x in range(6, 18, 3):
            PX(x, 5 + dy, shade(hc, 1.3))
    elif style == "cap":
        hc = p["hat_color"]
        if direction == "side":
            R(7, 2 + dy, 16, 5 + dy, hc)
            R(8, 1 + dy, 15, 2 + dy, shade(hc, 1.15))
            R(14, 5 + dy, 20, 6 + dy, shade(hc, 0.7))
        elif direction == "down":
            R(6, 2 + dy, 17, 5 + dy, hc)
            R(8, 1 + dy, 15, 2 + dy, shade(hc, 1.15))
            R(7, 5 + dy, 16, 6 + dy, shade(hc, 0.7))
        else:
            R(6, 2 + dy, 17, 6 + dy, hc)
            R(8, 1 + dy, 15, 2 + dy, shade(hc, 1.15))
            R(7, 6 + dy, 16, 6 + dy, shade(hc, 0.8))


def walkers(sink: SpriteSink) -> None:
    for cid, p in PALETTES.items():
        for direction in ("down", "up", "side"):
            for f in range(2):
                c, anchor = draw_walker(p, direction, "idle", f)
                sink.save(f"{cid}_{direction}_idle_{f}", c, anchor)
            for f in range(4):
                c, anchor = draw_walker(p, direction, "walk", f)
                sink.save(f"{cid}_{direction}_walk_{f}", c, anchor)


def show_off(sink: SpriteSink) -> None:
    """The player proudly lifting a catch overhead; the game draws the fish above the hands."""
    c, anchor = draw_walker(PALETTES["player"], "down", "show", 0)
    sink.save("player_show", c, anchor)


def sitter(sink: SpriteSink) -> None:
    p = PALETTES["player"]
    standing, anchor = draw_walker(p, "down", "idle", 0)
    c = Canvas(28, 36)
    c.ctx.save()
    c.ctx.rectangle(0, 0, 28, 23)       # keep the familiar hat, face, and upper body
    c.ctx.clip()
    c.ctx.set_source_surface(standing.surface, 0, 0)
    c.ctx.paint()
    c.ctx.restore()
    trousers = p["overalls"] or p["pants"]
    c.rect(7, 23, 12, 26, trousers)       # thighs extend across the seat
    c.rect(15, 23, 20, 26, shade(trousers, 0.85))
    c.rect(8, 27, 11, 29, shade(trousers, 0.75))
    c.rect(16, 27, 19, 29, shade(trousers, 0.7))
    c.rect(7, 30, 12, 31, p["boots"])
    c.rect(16, 30, 21, 31, p["boots"])
    outline(c, SKIN_OUTLINE)
    sink.save("player_sit", c, anchor)


# ---------------------------------------------------------------- VN portraits (48x64)
def draw_portrait(p, expr):
    c = Canvas(48, 64)
    skin, hair = p["skin"], p["hair"]

    def R(x0, y0, x1, y1, col):
        c.rect(x0, y0, x1, y1, col)

    if p["hair_style"] == "long":  # hair behind body
        c.poly([(9, 24), (38, 24), (42, 58), (6, 58)], shade(hair, 0.8))
        c.ellipse(7, 12, 40, 36, shade(hair, 0.8))
    # shoulders / shirt
    sh = p["shirt"]
    c.poly([(2, 63), (3, 53), (11, 47), (36, 47), (44, 53), (45, 63)], sh)
    c.poly([(30, 47), (36, 47), (44, 53), (45, 63), (34, 63)], shade(sh, 0.84))
    if p["vest"] is not None:
        v = p["vest"]
        c.poly([(3, 63), (4, 54), (12, 48), (19, 48), (21, 63)], v)
        c.poly([(27, 48), (36, 48), (43, 54), (44, 63), (27, 63)], shade(v, 0.82))
    if p["overalls"] is not None:
        c.poly([(13, 63), (14, 50), (18, 49), (20, 63)], p["overalls"])
        c.poly([(28, 63), (29, 49), (33, 50), (34, 63)], p["overalls"])
    # neck
    R(20, 40, 27, 48, shade(skin, 0.88))
    # head
    c.ellipse(11, 12, 36, 42, hair)
    c.ellipse(12, 19, 35, 43, skin)
    R(12, 19, 35, 20, hair)
    c.ellipse(12, 22, 35, 43, skin)
    c.poly([(11, 22), (36, 22), (36, 28), (33, 21), (14, 21), (11, 28)], hair)
    # ears
    c.ellipse(9, 28, 13, 35, skin)
    c.ellipse(34, 28, 38, 35, shade(skin, 0.92))
    # cheeks
    if p["blush"]:
        for (bx, by) in ((15, 34), (31, 34)):
            R(bx, by, bx + 3, by + 1, hexc("#ee9a86"))

    ex_l, ex_r, ey = 18, 28, 29
    brow = shade(hair, 0.7)
    if expr == "happy":
        for ex in (ex_l, ex_r):
            c.px(ex, ey + 1, EYE); c.px(ex + 1, ey, EYE); c.px(ex + 2, ey, EYE); c.px(ex + 3, ey + 1, EYE)
        R(ex_l - 1, ey - 4, ex_l + 3, ey - 4, brow)
        R(ex_r - 1, ey - 4, ex_r + 3, ey - 4, brow)
        R(20, 37, 27, 37, hexc("#a8493c"))
        R(21, 38, 26, 39, hexc("#7a2f2b"))
        R(22, 38, 25, 38, hexc("#f6f0e6"))
    elif expr == "worried":
        for ex in (ex_l, ex_r):
            R(ex, ey, ex + 2, ey + 3, EYE)
            c.px(ex + 1, ey, hexc("#f6f0e6"))
        c.line((ex_l - 1, ey - 3), (ex_l + 3, ey - 5), brow)
        c.line((ex_r + 4, ey - 3), (ex_r, ey - 5), brow)
        c.line((21, 38), (22, 37), hexc("#a8493c"))
        R(23, 37, 24, 37, hexc("#a8493c"))
        c.line((25, 37), (26, 38), hexc("#a8493c"))
    elif expr == "surprised":
        for ex in (ex_l, ex_r):
            R(ex, ey - 1, ex + 3, ey + 3, hexc("#f6f0e6"))
            R(ex + 1, ey, ex + 2, ey + 2, EYE)
        R(ex_l - 1, ey - 5, ex_l + 3, ey - 5, brow)
        R(ex_r, ey - 5, ex_r + 4, ey - 5, brow)
        R(22, 37, 25, 40, hexc("#7a2f2b"))
    else:  # neutral
        for ex in (ex_l, ex_r):
            R(ex, ey, ex + 2, ey + 3, EYE)
            c.px(ex + 1, ey, hexc("#f6f0e6"))
        R(ex_l - 1, ey - 4, ex_l + 3, ey - 4, brow)
        R(ex_r - 1, ey - 4, ex_r + 3, ey - 4, brow)
        R(21, 38, 26, 38, hexc("#a8493c"))
    # nose
    R(23, 33, 24, 35, shade(skin, 0.85))
    if p["beard"] is not None:
        b = p["beard"]
        c.poly([(12, 34), (35, 34), (35, 41), (29, 52), (18, 52), (12, 41)], b)
        c.poly([(24, 34), (35, 34), (35, 41), (29, 52), (24, 52)], shade(b, 0.88))
        # mouth gap in the beard
        if expr == "happy":
            R(20, 40, 27, 40, hexc("#8a3f35")); R(21, 41, 26, 42, hexc("#7a2f2b"))
        elif expr == "surprised":
            R(22, 40, 25, 43, hexc("#7a2f2b"))
        elif expr == "worried":
            R(21, 41, 26, 41, hexc("#8a3f35"))
        else:
            R(21, 40, 26, 40, hexc("#8a3f35"))
        R(18, 37, 29, 38, b)           # moustache over the mouth line
        c.px(22, 38, shade(b, 0.7)); c.px(25, 38, shade(b, 0.7))
        R(17, 40, 30, 41, b) if expr in ("neutral",) else None
        # eyes/brows again on top of the beard so it never covers them
        # (beard polygon starts below the eyes, so nothing to redo)
    if p["hair_style"] == "bun":
        c.ellipse(17, 3, 30, 15, hair)
        R(20, 4, 24, 5, shade(hair, 1.35))
    # hair highlight
    R(18, 15, 22, 16, shade(hair, 1.3))
    # headband / hat
    if p["headband"] is not None:
        R(11, 21, 36, 23, p["headband"])
        R(11, 23, 36, 23, shade(p["headband"], 0.8))
    if p["hat"] == "straw":
        hc, band = p["hat_color"], p["band"]
        c.ellipse(1, 9, 46, 24, shade(hc, 0.85))
        c.ellipse(1, 8, 46, 22, hc)
        R(12, 1, 35, 13, hc)
        c.ellipse(12, -1, 35, 5, shade(hc, 1.12))
        R(12, 10, 35, 13, band)
        for x in range(4, 44, 4):
            c.px(x, 15, shade(hc, 1.25))
    elif p["hat"] == "cap":
        hc = p["hat_color"]
        c.ellipse(9, 6, 38, 26, hc)
        R(9, 16, 38, 22, hc)
        c.ellipse(13, 5, 34, 13, shade(hc, 1.15))
        R(7, 22, 40, 24, shade(hc, 0.68))
        R(9, 22, 38, 22, shade(hc, 0.85))
    outline(c, SKIN_OUTLINE)
    return c


def portraits(sink: SpriteSink) -> None:
    for cid in (c for c in PALETTES if c != "player"):
        for expr in ("neutral", "happy", "worried", "surprised"):
            c = draw_portrait(PALETTES[cid], expr)
            # Portraits share a common anchor: bottom-center of a 48x64 frame.
            sink.save(f"portrait_{cid}_{expr}", c, (24, 63), crop=False)


def generate(sink: SpriteSink) -> None:
    walkers(sink)
    sitter(sink)
    show_off(sink)
    portraits(sink)

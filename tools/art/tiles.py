"""Ground tiles: 32x16 isometric diamonds, plus cliff skirts for the island edge."""
from __future__ import annotations

from .common import Canvas, SpriteSink, hexc, rng_for, shade

TW, TH = 32, 16


def diamond_pixels():
    """All pixel coordinates inside a 32x16 diamond (2:1 isometric)."""
    pts = []
    for y in range(TH):
        for x in range(TW):
            if abs(x + 0.5 - TW / 2) / (TW / 2) + abs(y + 0.5 - TH / 2) / (TH / 2) <= 1.0:
                pts.append((x, y))
    return pts


DIAMOND = diamond_pixels()
DIAMOND_SET = set(DIAMOND)


def _base_tile(ramp, rng, weights=(0.0, 0.14, 0.10)):
    """Fill the diamond with a noisy 3-4 tone ramp. ramp[0] is the dominant tone."""
    c = Canvas(TW, TH)
    for x, y in DIAMOND:
        r = rng.random()
        if r < weights[2]:
            col = ramp[2]
        elif r < weights[2] + weights[1]:
            col = ramp[1]
        else:
            col = ramp[0]
        c.px(x, y, col)
    return c


def grass(sink: SpriteSink, variants: int = 4) -> None:
    ramp = [hexc("#5d9c45"), hexc("#68a84f"), hexc("#528f3d"), hexc("#7dbb5c")]
    for v in range(variants):
        rng = rng_for("grass", v)
        c = _base_tile(ramp, rng, (0.0, 0.16, 0.10))
        # Blade tufts: a light pixel with a dark pixel under it.
        for _ in range(5 + v % 3):
            x, y = rng.choice(DIAMOND)
            if (x, y + 1) in DIAMOND_SET and (x, y - 1) in DIAMOND_SET:
                c.px(x, y - 1, ramp[3])
                c.px(x, y, ramp[3])
                c.px(x, y + 1, hexc("#3f7a33"))
        # A few tiny dark clover dots.
        for _ in range(3):
            x, y = rng.choice(DIAMOND)
            c.px(x, y, hexc("#477f36"))
        sink.save(f"tile_grass_{v}", c, (16, 8), crop=False)


def path(sink: SpriteSink, variants: int = 3) -> None:
    ramp = [hexc("#c4a373"), hexc("#b99a68"), hexc("#a98a5a"), hexc("#d6bb8d")]
    for v in range(variants):
        rng = rng_for("path", v)
        c = _base_tile(ramp, rng, (0.0, 0.18, 0.12))
        for _ in range(4):
            x, y = rng.choice(DIAMOND)
            c.px(x, y, hexc("#d9cbb0"))      # pebble
            if (x + 1, y) in DIAMOND_SET:
                c.px(x + 1, y, hexc("#9d8761"))
        for _ in range(2):
            x, y = rng.choice(DIAMOND)
            c.px(x, y, hexc("#8d7149"))
        sink.save(f"tile_path_{v}", c, (16, 8), crop=False)


def sand(sink: SpriteSink, variants: int = 2) -> None:
    ramp = [hexc("#e6d6a0"), hexc("#dccb92"), hexc("#d0be84"), hexc("#f1e5b8")]
    for v in range(variants):
        rng = rng_for("sand", v)
        c = _base_tile(ramp, rng, (0.0, 0.18, 0.12))
        for _ in range(3):
            x, y = rng.choice(DIAMOND)
            c.px(x, y, ramp[3])
        sink.save(f"tile_sand_{v}", c, (16, 8), crop=False)


def tilled(sink: SpriteSink) -> None:
    """Dark soil with furrows running along the grid x-axis (down-right)."""
    dark, mid, ridge = hexc("#4f3220"), hexc("#5e3d28"), hexc("#7a5336")
    c = Canvas(TW, TH)
    rng = rng_for("tilled")
    for x, y in DIAMOND:
        stripe = ((x - 2 * y) // 3) % 3  # constant along direction (2, 1)
        col = ridge if stripe == 0 else dark if stripe == 1 else mid
        if rng.random() < 0.08:
            col = shade(col, 0.85)
        c.px(x, y, col)
    sink.save("tile_tilled", c, (16, 8), crop=False)


def farmland(sink: SpriteSink) -> None:
    """Bare, flat soil inside the fence: the canvas the player tills."""
    ramp = [hexc("#8a6a48"), hexc("#7e603f"), hexc("#96774f"), hexc("#a98a62")]
    for v in range(2):
        rng = rng_for("farmland", v)
        c = _base_tile(ramp, rng, (0.0, 0.2, 0.12))
        for _ in range(3):
            x, y = rng.choice(DIAMOND)
            c.px(x, y, hexc("#6b5036"))
        sink.save(f"tile_farmland_{v}", c, (16, 8), crop=False)


def tilled_wet(sink: SpriteSink) -> None:
    dark, mid, ridge = hexc("#33200f"), hexc("#3d2713"), hexc("#553820")
    c = Canvas(TW, TH)
    for x, y in DIAMOND:
        stripe = ((x - 2 * y) // 3) % 3
        c.px(x, y, ridge if stripe == 0 else dark if stripe == 1 else mid)
    sink.save("tile_tilled_wet", c, (16, 8), crop=False)


def planks(sink: SpriteSink) -> None:
    """Dock boards running along grid x."""
    base, dark, light = hexc("#b58a55"), hexc("#8a6238"), hexc("#cda26a")
    c = Canvas(TW, TH)
    rng = rng_for("planks")
    for x, y in DIAMOND:
        k = ((x - 2 * y) // 4) % 3
        col = light if k == 0 else base if k == 1 else dark
        if rng.random() < 0.06:
            col = shade(col, 0.88)
        c.px(x, y, col)
    sink.save("tile_planks", c, (16, 8), crop=False)


def cursors(sink: SpriteSink) -> None:
    """Tile-selection outlines for the mouse cursor: ok / blocked / info."""
    for name, col in (("ok", "#ffe27a"), ("bad", "#ff6a5a"), ("info", "#bfe6ff")):
        c = Canvas(TW, TH)
        base = hexc(col)
        for x, y in DIAMOND:
            edge = any((x + dx, y + dy) not in DIAMOND_SET for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if edge:
                c.px(x, y, base)
            else:
                c.px(x, y, (base[0], base[1], base[2], 46))
        sink.save(f"cursor_{name}", c, (16, 8), crop=False)


def water(sink: SpriteSink, frames: int = 4) -> None:
    ramp = [hexc("#3f90c6"), hexc("#3a88bd"), hexc("#4c9fd3")]
    foam = hexc("#a9dcf1")
    for f in range(frames):
        rng = rng_for("water-base")  # same noise each frame => only the glints move
        c = _base_tile(ramp, rng, (0.0, 0.2, 0.16))
        grng = rng_for("water-glint")
        for i in range(5):
            gx, gy = grng.choice(DIAMOND)
            gx = (gx + f * 2 + i) % TW
            if (gx, gy) in DIAMOND_SET and (gx + 1, gy) in DIAMOND_SET and (gx + 2, gy) in DIAMOND_SET:
                c.px(gx, gy, foam)
                c.px(gx + 1, gy, foam)
        sink.save(f"tile_water_{f}", c, (16, 8), crop=False)


def cliffs(sink: SpriteSink) -> None:
    """Dirt skirts for the two front edges, so the map reads as a floating island.

    Drawn in tile-local coordinates (same 32px-wide frame as the diamond).
    """
    depth = 12
    soil_a, soil_b, soil_c = hexc("#8f6740"), hexc("#7b5636"), hexc("#68482d")
    lip = hexc("#4d8a3c")
    for side in ("l", "r"):
        c = Canvas(TW, TH + depth)
        # Parallelogram under the lower-left (l) or lower-right (r) edge of the diamond.
        for x in (range(0, 16) if side == "l" else range(16, 32)):
            # y of the diamond's lower edge at this x
            top = 8 + (x * 0.5) if side == "l" else 8 + ((31 - x) * 0.5)
            y0 = int(top + 0.5)
            for y in range(y0, y0 + depth):
                k = y - y0
                base = soil_a if side == "l" else soil_b
                col = lip if k == 0 else base
                if k > 3 and (x * 3 + y * 5) % 7 == 0:
                    col = soil_c
                if k > depth - 3:
                    col = soil_c
                c.px(x, y, col)
        sink.save(f"cliff_{side}", c, (16, 8), crop=False)


def generate(sink: SpriteSink) -> None:
    grass(sink)
    path(sink)
    sand(sink)
    tilled(sink)
    farmland(sink)
    tilled_wet(sink)
    planks(sink)
    cursors(sink)
    water(sink)
    cliffs(sink)

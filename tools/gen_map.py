"""Compose the starting map (assets/maps/farm.json) from a layout recipe.

The layout is hand-designed here; trees, flowers and the like are scattered with a
fixed seed and hard caps taken from config.OBJECT_LIMITS, so the result is curated and
reproducible. The generated JSON is the source of truth: hand-edit it freely afterwards.

    python tools/gen_map.py
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import OBJECT_LIMITS  # noqa: E402
from world.tilemap import TileMap, load_object_defs  # noqa: E402

W, H = 46, 38
rng = random.Random(4417)
ground = [["g"] * W for _ in range(H)]
objects: list[dict] = []
occupied: set = set()
reserved: set = set()          # kept clear of scattered objects


def put(kind, x, y, block=True):
    objects.append({"type": kind, "x": x, "y": y})
    if block:
        occupied.add((x, y))


def place(kind, x, y, w=1, h=1):
    objects.append({"type": kind, "x": x, "y": y})
    occupied.update((x + i, y + j) for i in range(w) for j in range(h))


def paint(x0, y0, x1, y1, ch):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            ground[y][x] = ch


def path_line(points, ch="d"):
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        for x in range(min(xa, xb), max(xa, xb) + 1):
            for y in range(min(ya, yb), max(ya, yb) + 1):
                ground[y][x] = ch


def reserve(x0, y0, x1, y1, margin=1):
    for y in range(y0 - margin, y1 + margin + 1):
        for x in range(x0 - margin, x1 + margin + 1):
            reserved.add((x, y))


def scatter(kinds, count, zone, min_gap=2, on="g"):
    """Place up to `count` objects in zone=(x0,y0,x1,y1), keeping min_gap from each other."""
    x0, y0, x1, y1 = zone
    placed, tries, mine = 0, 0, []
    while placed < count and tries < 1500:
        tries += 1
        x, y = rng.randint(x0, x1), rng.randint(y0, y1)
        if not (0 <= x < W and 0 <= y < H) or ground[y][x] not in on:
            continue
        if (x, y) in occupied or (x, y) in reserved:
            continue
        if any(max(abs(x - a), abs(y - b)) < min_gap for a, b in mine):
            continue
        kind = rng.choice(kinds)
        put(kind, x, y, block=not kind.startswith(("flower", "grass_tuft")))
        mine.append((x, y))
        placed += 1


# ================================================================ ground layout
# Pond (north-east) with a sand shore and a wooden dock.
pcx, pcy = 39.0, 8.0
for y in range(H):
    for x in range(W):
        if ((x - pcx) / 4.6) ** 2 + ((y - pcy) / 3.4) ** 2 <= 1:
            ground[y][x] = "w"
        elif ((x - pcx) / 6.4) ** 2 + ((y - pcy) / 5.0) ** 2 <= 1:
            ground[y][x] = "s"

paint(22, 14, 26, 18, "d")                                   # village square
paint(27, 17, 29, 18, "d")                                   # ground under the market stall
path_line([(9, 8), (9, 12), (24, 12), (24, 14)])             # home -> square
path_line([(22, 18), (18, 18), (18, 23)])                    # square -> farm gate
path_line([(4, 19), (4, 20), (18, 20)])                      # Wira's house -> farm road
path_line([(26, 15), (31, 15), (31, 8), (32, 8)])            # square -> pond
path_line([(31, 14), (34, 14)])                              # -> Lastri's house
path_line([(26, 19), (32, 19), (32, 26), (36, 26)])          # square -> windmill
paint(32, 8, 41, 8, "b")                                     # dock
paint(41, 7, 41, 9, "b")
paint(14, 24, 23, 29, "f")                                   # farmland, 10 x 6

# ================================================================ fixed structures
place("house", 8, 6, 3, 2)           # player's home; door tile (9, 8)
place("house_blue", 3, 17, 3, 2)     # Kakek Wira; door (4, 19)
place("house_green", 33, 12, 3, 2)   # Bu Lastri; door (34, 14)
place("windmill", 36, 24, 2, 2)
place("stall", 27, 17, 2, 1)

# Farm fence: ring x13..24, y23..30 with a gate at (18, 23).
for x in range(14, 24):
    if x not in (17, 18, 19):
        put("fence_x", x, 23)
    put("fence_x", x, 30)
for y in range(24, 30):
    put("fence_y", 13, y)
    put("fence_y", 24, y)
for cx, cy in ((13, 23), (24, 23), (13, 30), (24, 30), (17, 23), (19, 23)):
    put("fence_post", cx, cy)

put("well", 12, 10)
put("sign", 19, 22)
put("noticeboard", 21, 13)
put("scarecrow", 26, 27)
for bx, by in ((11, 7), (7, 7), (29, 16)):
    put("barrel", bx, by)
for sx, sy in ((2, 12), (44, 17), (10, 31)):
    put("stump", sx, sy)

# keep scatter away from everything above
reserve(8, 6, 10, 7, 2)
reserve(3, 17, 5, 18, 2)
reserve(33, 12, 35, 13, 2)
reserve(36, 24, 37, 25, 2)
reserve(27, 17, 28, 17, 2)
reserve(13, 23, 24, 30, 2)
for y in range(H):
    for x in range(W):
        if ground[y][x] in "dwsfb":
            reserve(x, y, x, y, 1)
for x, y in ((7, 19), (40, 8), (26, 17), (36, 14), (9, 9), (23, 19)):   # npc + spawn tiles
    reserve(x, y, x, y, 2)

# ================================================================ scatter (hard-capped)
scatter(["tree_oak"], 8, (0, 6, 3, 36), min_gap=3)                      # west grove
scatter(["tree_oak"], 3, (0, 0, 7, 5), min_gap=3)
scatter(["tree_oak"], 6, (4, 33, 30, 37), min_gap=3)                    # south edge
scatter(["tree_pine"], 9, (36, 0, 45, 4), min_gap=2)                    # north-east pines
scatter(["tree_pine"], 5, (43, 10, 45, 30), min_gap=2)
scatter(["tree_birch"], 4, (30, 1, 36, 6), min_gap=3)                   # birches by the pond
scatter(["tree_birch"], 3, (26, 1, 32, 9), min_gap=3)
scatter(["bush", "bush_berry"], 4, (0, 0, 14, 12), min_gap=3)
scatter(["bush", "bush_berry"], 3, (28, 20, 45, 30), min_gap=3)
scatter(["bush", "bush_berry"], 3, (4, 22, 12, 34), min_gap=3)
scatter(["rock_big"], 3, (38, 28, 45, 37), min_gap=4)
scatter(["rock"], 5, (36, 26, 45, 37), min_gap=3)
scatter(["rock"], 2, (30, 12, 45, 20), min_gap=4)
scatter(["flower_red", "flower_yellow", "flower_blue", "flower_white"], 10, (26, 2, 32, 9), min_gap=1)
scatter(["flower_red", "flower_yellow", "flower_white"], 10, (1, 22, 9, 32), min_gap=1)
scatter(["flower_blue", "flower_yellow", "flower_red"], 8, (10, 13, 20, 19), min_gap=1)
scatter(["flower_blue", "flower_white"], 6, (27, 20, 32, 25), min_gap=1)
scatter(["grass_tuft"], 26, (0, 0, W - 1, H - 1), min_gap=2)

# ================================================================ entities
entities = [
    {"type": "npc", "id": "wira", "name": "Kakek Wira", "sprite": "wira", "x": 7, "y": 19,
     "facing": "down", "script": "wira_talk", "prompt": "Bicara"},
    {"type": "npc", "id": "mira", "name": "Mira", "sprite": "mira", "x": 40, "y": 8,
     "facing": "left", "script": "mira_talk", "prompt": "Bicara"},
    {"type": "npc", "id": "darto", "name": "Pak Darto", "sprite": "darto", "x": 26, "y": 17,
     "facing": "right", "script": "darto_talk", "prompt": "Belanja"},
    {"type": "npc", "id": "lastri", "name": "Bu Lastri", "sprite": "lastri", "x": 36, "y": 14,
     "facing": "left", "script": "lastri_talk", "prompt": "Bicara"},
    {"type": "npc", "id": "rentenir", "name": "Pak Rentenir", "sprite": "rentenir", "x": 23, "y": 19,
     "facing": "up", "script": "rentenir_talk", "prompt": "Bayar utang"},
    {"type": "interact", "id": "home_door", "x": 9, "y": 8, "script": "sleep", "prompt": "Tidur"},
    {"type": "interact", "id": "sign_farm", "x": 19, "y": 22, "script": "sign_farm", "prompt": "Baca"},
    {"type": "interact", "id": "noticeboard", "x": 21, "y": 13, "script": "noticeboard", "prompt": "Baca"},
    {"type": "interact", "id": "well", "x": 12, "y": 10, "script": "well", "prompt": "Periksa"},
    {"type": "interact", "id": "scarecrow", "x": 26, "y": 27, "script": "scarecrow", "prompt": "Periksa"},
    {"type": "interact", "id": "windmill", "x": 36, "y": 26, "script": "windmill", "prompt": "Periksa"},
    {"type": "critter", "kind": "chicken", "x": 9, "y": 26, "radius": 3.0, "count": 4},
    {"type": "critter", "kind": "chicken", "x": 30, "y": 21, "radius": 2.5, "count": 2},
]

result = {
    "name": "Ladang Sekar",
    "ground": ["".join(r) for r in ground],
    "spawn": [9, 9],
    "objects": sorted(objects, key=lambda o: (o["y"], o["x"], o["type"])),
    "entities": entities,
}
out = ROOT / "assets" / "maps" / "farm.json"
out.write_text(json.dumps(result, indent=1), encoding="utf-8")

# Validate by loading it exactly like the game does.
defs = load_object_defs(ROOT / "assets" / "data" / "objects.json")
tmap = TileMap.load(out, defs, OBJECT_LIMITS)
by_cat = Counter(o.definition.category for o in tmap.objects)
print(f"wrote {out.name}: {W}x{H}, {len(tmap.objects)} objects (caps enforced)")
for cat, n in sorted(by_cat.items()):
    print(f"  {cat:9s} {n:3d} / {OBJECT_LIMITS.get(cat, '-')}")

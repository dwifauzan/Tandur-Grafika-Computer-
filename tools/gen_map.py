"""Compose the starting map (assets/maps/farm.json) from a layout recipe.

The layout is hand-designed here; trees, flowers and the like are scattered with a
fixed seed and hard caps taken from config.OBJECT_LIMITS, so the result is curated and
reproducible. The generated JSON is the source of truth: hand-edit it freely afterwards.

    python tools/gen_map.py

Desa Sekar at a glance (x grows to the south-east, y to the south-west on screen):
  north-west  your house, the well, a spring whose stream runs down to a lily pond
  centre      the cobbled square: stall, notice board, benches, lamp posts
  north-east  the big pond with its dock, Bu Lastri's house and her orchard
  south-west  Kakek Wira's house, the goat pen, the chicken coop, a camp fire
  south       your fenced field, the barn
  south-east  rice paddies, the resting hut, the windmill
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
DEFS = load_object_defs(ROOT / "assets" / "data" / "objects.json")
ground = [["g"] * W for _ in range(H)]
objects: list[dict] = []
occupied: set = set()
reserved: set = set()          # kept clear of scattered objects


def put(kind, x, y):
    d = DEFS[kind]
    objects.append({"type": kind, "x": x, "y": y})
    if d.blocking:
        w, h = d.footprint
        occupied.update((x + i, y + j) for i in range(w) for j in range(h))


place = put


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


def scatter(kinds, count, zone, min_gap=2, on="g", keep_clear=True):
    """Place up to `count` objects in zone=(x0,y0,x1,y1), keeping min_gap from each other."""
    x0, y0, x1, y1 = zone
    placed, tries, mine = 0, 0, []
    while placed < count and tries < 2500:
        tries += 1
        x, y = rng.randint(x0, x1), rng.randint(y0, y1)
        if not (0 <= x < W and 0 <= y < H) or ground[y][x] not in on:
            continue
        if (x, y) in occupied or (keep_clear and (x, y) in reserved):
            continue
        if any(max(abs(x - a), abs(y - b)) < min_gap for a, b in mine):
            continue
        put(rng.choice(kinds), x, y)
        mine.append((x, y))
        placed += 1


# ================================================================ ground layout
# The big pond (north-east) with a sand shore and a wooden dock.
pcx, pcy = 39.0, 8.0
for y in range(H):
    for x in range(W):
        if ((x - pcx) / 4.6) ** 2 + ((y - pcy) / 3.4) ** 2 <= 1:
            ground[y][x] = "w"
        elif ((x - pcx) / 6.4) ** 2 + ((y - pcy) / 5.0) ** 2 <= 1:
            ground[y][x] = "s"

# A spring in the north; its stream runs south, bends west and fills the lily pond below your house.
for y in range(H):
    for x in range(W):
        if ((x - 16.0) / 1.7) ** 2 + ((y - 2.0) / 1.5) ** 2 <= 1:
            ground[y][x] = "w"
        if ((x - 10.5) / 2.7) ** 2 + ((y - 16.0) / 1.7) ** 2 <= 1:
            ground[y][x] = "w"
paint(16, 3, 16, 16, "w")
paint(12, 16, 16, 16, "w")

paint(22, 14, 26, 18, "c")                                   # the cobbled village square
paint(27, 17, 29, 18, "c")                                   # ...and the ground under the market stall
path_line([(9, 8), (9, 12), (24, 12), (24, 13)])             # home -> square
ground[12][16] = "b"                                         # a plank bridge over the stream
path_line([(21, 18), (18, 18), (18, 23)])                    # square -> farm gate
path_line([(4, 19), (4, 20), (18, 20)])                      # Wira's house -> farm road
path_line([(27, 15), (31, 15), (31, 8), (32, 8)])            # square -> pond
path_line([(31, 14), (34, 14)])                              # -> Lastri's house
path_line([(27, 19), (32, 19), (32, 26), (36, 26)])          # square -> windmill
path_line([(26, 19), (26, 19)])
path_line([(18, 31), (18, 33), (9, 33)])                     # farm's back gate -> the camp fire
paint(32, 8, 41, 8, "b")                                     # dock
paint(41, 7, 41, 9, "b")
paint(14, 24, 23, 29, "f")                                   # farmland, 10 x 6

# Rice paddies in the south-east, split by grass dikes you can walk on.
PADDIES = [(x0, y0) for y0 in (29, 33) for x0 in (27, 30, 33)]
for x0, y0 in PADDIES:
    paint(x0, y0, x0 + 1, y0 + 2, "p")

# ================================================================ fixed structures
place("house", 8, 6)                 # player's home; door tile (9, 8)
place("house_blue", 3, 17)           # Kakek Wira; door (4, 19)
place("house_green", 33, 12)         # Bu Lastri; door (34, 14)
place("windmill", 36, 24)
place("stall", 27, 17)
place("barn", 27, 23)
place("hut", 33, 27)                 # the resting hut by the paddies
place("coop", 8, 25)

# Farm fence: ring x13..24, y23..30 with a gate at (18, 23) and a back gate at (18, 30).
for x in range(14, 24):
    if x not in (17, 18, 19):
        put("fence_x", x, 23)
        put("fence_x", x, 30)
for y in range(24, 30):
    put("fence_y", 13, y)
    put("fence_y", 24, y)
for cx, cy in ((13, 23), (24, 23), (13, 30), (24, 30), (17, 23), (19, 23), (17, 30), (19, 30)):
    put("fence_post", cx, cy)

# Goat pen next to Wira's house.
for x in range(2, 5):
    put("fence_x", x, 22)
    put("fence_x", x, 26)
for y in range(23, 26):
    put("fence_y", 1, y)
    put("fence_y", 5, y)
for cx, cy in ((1, 22), (5, 22), (1, 26), (5, 26)):
    put("fence_post", cx, cy)

FIXED = [
    ("well", 12, 10), ("sign", 19, 22), ("noticeboard", 21, 13), ("scarecrow", 26, 27),
    ("barrel", 11, 7), ("barrel", 7, 7), ("barrel", 29, 16), ("stump", 2, 12), ("stump", 44, 22), ("stump", 11, 31),
    # your yard
    ("woodpile", 12, 6), ("clothesline", 5, 8), ("flowerbed", 7, 9), ("flowerbed", 11, 9), ("tree_sakura", 5, 4),
    ("tree_sakura", 13, 4), ("lamp_post", 10, 11), ("shrine", 19, 2), ("tree_willow", 7, 14), ("tree_willow", 14, 18),
    ("bench", 8, 18),
    # the square
    ("lamp_post", 21, 15), ("lamp_post", 27, 14), ("lamp_post", 21, 19), ("lamp_post", 25, 20), ("flowerbed", 24, 16),
    ("bench", 22, 16), ("bench", 26, 14), ("crates", 29, 17), ("cart", 28, 20), ("flag", 23, 13), ("flag", 25, 13),
    ("signpost", 17, 17), ("lamp_post", 19, 11), ("lamp_post", 17, 21),
    # Wira's corner
    ("woodpile", 6, 17), ("haystack", 6, 23), ("hay_bale", 7, 27), ("hay_bale", 10, 24), ("flowerbed", 2, 20),
    ("beehive", 0, 20),
    # barn and field
    ("haystack", 30, 25), ("hay_bale", 26, 24), ("hay_bale", 26, 25), ("pumpkin", 30, 23), ("pumpkin", 31, 24),
    ("pumpkin", 30, 22), ("crates", 26, 23), ("lamp_post", 33, 22),
    # pond side
    ("lamp_post", 30, 11), ("lamp_post", 31, 6), ("clothesline", 37, 13), ("crates", 32, 9), ("barrel", 33, 7),
    ("tree_palm", 33, 5), ("tree_palm", 45, 9), ("tree_palm", 38, 13), ("tree_palm", 43, 12),
    # the orchard and the bees
    *[("tree_fruit", x, y) for y in (16, 18, 20) for x in (38, 40, 42)], ("beehive", 44, 17), ("beehive", 44, 19),
    # the camp by the south-west woods
    ("campfire", 6, 33), ("tent", 4, 31), ("log", 8, 34), ("log", 5, 35), ("woodpile", 3, 33),
    # floating on the water
    ("boat", 37, 10), ("lilypad_0", 36, 6), ("lilypad_1", 38, 5), ("lilypad_0", 42, 10), ("lilypad_1", 40, 10),
    ("lilypad_0", 42, 6), ("lilypad_1", 9, 16), ("lilypad_0", 11, 16), ("lilypad_0", 12, 15), ("lilypad_1", 16, 2),
    ("lilypad_0", 16, 6),
]
for kind, x, y in FIXED:
    put(kind, x, y)

# keep scatter away from everything above
for o in list(objects):
    d = DEFS[o["type"]]
    if d.blocking:
        reserve(o["x"], o["y"], o["x"] + d.footprint[0] - 1, o["y"] + d.footprint[1] - 1, 2 if d.category == "building" else 1)
reserve(13, 23, 24, 30, 2)
reserve(1, 22, 5, 26, 1)
for y in range(H):
    for x in range(W):
        if ground[y][x] in "dfbcp":
            reserve(x, y, x, y, 1)
        elif ground[y][x] == "w":
            reserve(x, y, x, y, 0)
NPC_TILES = ((7, 19), (40, 8), (26, 17), (36, 14), (9, 9), (23, 19), (20, 22), (23, 15), (24, 18), (33, 15), (13, 10),
             (22, 17), (29, 32), (32, 28), (36, 11), (25, 15), (19, 15), (24, 20), (30, 10), (34, 15), (9, 26), (3, 24),
             (10, 10), (6, 34), (22, 17), (26, 15), (8, 19))
for x, y in NPC_TILES:                                                    # where people stand and animals live
    reserve(x, y, x, y, 1)

# ================================================================ scatter (hard-capped)
grass = "g"
scatter(["tree_oak"], 8, (0, 6, 3, 21), min_gap=3)                      # west grove
scatter(["tree_oak", "tree_maple"], 5, (0, 27, 3, 36), min_gap=3)
scatter(["tree_oak"], 3, (0, 0, 7, 3), min_gap=3)
scatter(["tree_oak", "tree_maple"], 7, (10, 35, 26, 37), min_gap=3)     # south edge
scatter(["tree_pine"], 9, (36, 0, 45, 3), min_gap=2)                    # north-east pines
scatter(["tree_pine"], 5, (44, 24, 45, 36), min_gap=2)
scatter(["tree_birch"], 4, (27, 1, 34, 6), min_gap=3)                   # birches by the pond
scatter(["tree_birch"], 3, (20, 3, 29, 9), min_gap=3)
scatter(["bamboo"], 7, (20, 0, 30, 2), min_gap=2)                       # bamboo along the north edge
scatter(["bamboo"], 5, (0, 28, 2, 37), min_gap=2)
scatter(["tree_banana"], 3, (4, 10, 7, 13), min_gap=2)                  # bananas behind your house
scatter(["tree_banana"], 3, (34, 16, 36, 21), min_gap=2)
scatter(["bush", "bush_berry"], 4, (0, 0, 14, 12), min_gap=3)
scatter(["bush", "bush_berry"], 4, (28, 20, 45, 30), min_gap=3)
scatter(["bush", "bush_berry"], 3, (6, 28, 12, 32), min_gap=3)
scatter(["rock_big", "rock_moss"], 3, (38, 28, 45, 37), min_gap=4)
scatter(["rock"], 4, (37, 27, 45, 37), min_gap=3)
scatter(["rock_moss", "rock"], 3, (13, 0, 19, 5), min_gap=2)             # stones around the spring
scatter(["reeds"], 12, (30, 2, 45, 13), min_gap=1, on="s", keep_clear=False)
scatter(["reeds"], 6, (7, 13, 17, 18), min_gap=1, keep_clear=False)
scatter(["reeds"], 4, (13, 0, 19, 4), min_gap=1, keep_clear=False)
scatter(["flower_red", "flower_yellow", "flower_blue", "flower_white"], 12, (20, 2, 30, 10), min_gap=1)
scatter(["flower_red", "flower_yellow", "flower_white"], 10, (6, 27, 12, 32), min_gap=1)
scatter(["flower_blue", "flower_yellow", "flower_red"], 10, (10, 13, 21, 19), min_gap=1)
scatter(["flower_blue", "flower_white"], 8, (27, 20, 35, 26), min_gap=1)
scatter(["flower_red", "flower_white", "flower_yellow"], 8, (37, 14, 44, 22), min_gap=1)
scatter(["flower_blue", "flower_red"], 6, (2, 2, 14, 12), min_gap=1)
scatter(["tall_grass_0", "tall_grass_1"], 34, (0, 0, W - 1, H - 1), min_gap=2)
scatter(["grass_tuft"], 24, (0, 0, W - 1, H - 1), min_gap=2)
scatter(["fern", "mushroom"], 10, (0, 4, 4, 37), min_gap=2)
scatter(["fern", "mushroom"], 6, (34, 0, 45, 4), min_gap=2)

# Pak Bara's forge, between the square and the barn. Placed after the scatter so the rest of the village stays as it was.
put("campfire", 30, 21)
put("anvil", 31, 22)

# ================================================================ entities
# A schedule entry is [minute of the day, x, y, facing]: "from this time on, be there".
entities = [
    {"type": "npc", "id": "naya", "name": "Bu Naya", "sprite": "naya", "x": 17, "y": 13,
     "facing": "down", "script": "naya_talk", "prompt": "Jual ikan"},
    {"type": "npc", "id": "bara", "name": "Pak Bara", "sprite": "bara", "x": 31, "y": 21,
     "facing": "down", "script": "bara_talk", "prompt": "Tingkatkan alat"},
    {"type": "npc", "id": "sekar", "name": "Sekar", "sprite": "sekar", "x": 10, "y": 10, "min_act": 5,
     "facing": "down", "script": "sekar_talk", "prompt": "Bicara",
     "schedule": [[360, 10, 10, "down"], [600, 23, 17, "down"], [960, 9, 18, "left"], [1200, 10, 10, "down"]]},
    {"type": "npc", "id": "wira", "name": "Kakek Wira", "sprite": "wira", "x": 7, "y": 19,
     "facing": "down", "script": "wira_talk", "prompt": "Bicara",
     "schedule": [[360, 7, 19, "down"], [540, 20, 22, "down"], [840, 23, 15, "right"], [1080, 8, 19, "down"]]},
    {"type": "npc", "id": "mira", "name": "Mira", "sprite": "mira", "x": 40, "y": 8,
     "facing": "left", "script": "mira_talk", "prompt": "Bicara",
     "schedule": [[360, 40, 8, "left"], [690, 24, 18, "down"], [900, 40, 8, "left"], [1170, 33, 15, "down"]]},
    {"type": "npc", "id": "darto", "name": "Pak Darto", "sprite": "darto", "x": 26, "y": 17,
     "facing": "right", "script": "darto_talk", "prompt": "Belanja"},
    {"type": "npc", "id": "lastri", "name": "Bu Lastri", "sprite": "lastri", "x": 36, "y": 14,
     "facing": "left", "script": "lastri_talk", "prompt": "Bicara",
     "schedule": [[360, 36, 14, "left"], [600, 13, 10, "left"], [780, 36, 14, "left"], [1020, 22, 17, "right"],
                  [1200, 34, 15, "down"]]},
    {"type": "npc", "id": "rentenir", "name": "Pak Rentenir", "sprite": "rentenir", "x": 23, "y": 19,
     "facing": "up", "script": "rentenir_talk", "prompt": "Bayar utang",
     "schedule": [[360, 23, 19, "up"], [750, 25, 15, "left"], [960, 23, 19, "up"]]},
    {"type": "npc", "id": "sari", "name": "Bu Sari", "sprite": "sari", "x": 29, "y": 32,
     "facing": "down", "script": "sari_talk", "prompt": "Bicara",
     "schedule": [[360, 29, 32, "down"], [720, 32, 28, "left"], [840, 32, 32, "left"], [1050, 32, 28, "left"]]},
    {"type": "npc", "id": "joko", "name": "Pak Joko", "sprite": "joko", "x": 36, "y": 11,
     "facing": "up", "script": "joko_talk", "prompt": "Bicara",
     "schedule": [[330, 36, 11, "up"], [1080, 26, 15, "left"], [1260, 36, 11, "up"]]},
    {"type": "npc", "id": "bayu", "name": "Bayu", "sprite": "bayu", "x": 19, "y": 15,
     "facing": "down", "script": "bayu_talk", "prompt": "Bicara", "wander": 3, "speed": 1.9,
     "schedule": [[360, 19, 15, "down"], [660, 24, 20, "down"], [900, 30, 10, "down"], [1110, 34, 15, "down"]]},
    {"type": "interact", "id": "home_door", "x": 9, "y": 8, "script": "sleep", "prompt": "Tidur"},
    {"type": "interact", "id": "sign_farm", "x": 19, "y": 22, "script": "sign_farm", "prompt": "Baca"},
    {"type": "interact", "id": "noticeboard", "x": 21, "y": 13, "script": "noticeboard", "prompt": "Baca"},
    {"type": "interact", "id": "well", "x": 12, "y": 10, "script": "well", "prompt": "Periksa"},
    {"type": "interact", "id": "scarecrow", "x": 26, "y": 27, "script": "scarecrow", "prompt": "Periksa"},
    {"type": "interact", "id": "windmill", "x": 36, "y": 26, "script": "windmill", "prompt": "Periksa"},
    {"type": "interact", "id": "spring", "x": 19, "y": 2, "script": "spring", "prompt": "Periksa"},
    {"type": "interact", "id": "signpost", "x": 17, "y": 17, "script": "signpost", "prompt": "Baca"},
    {"type": "interact", "id": "bench_square", "x": 22, "y": 16, "script": "@sit", "prompt": "Duduk"},
    {"type": "interact", "id": "bench_square2", "x": 26, "y": 14, "script": "@sit", "prompt": "Duduk"},
    {"type": "interact", "id": "bench_pond", "x": 8, "y": 18, "script": "@sit", "prompt": "Duduk"},
    {"type": "interact", "id": "campfire", "x": 6, "y": 33, "script": "@sit", "prompt": "Duduk di dekat api"},
    {"type": "interact", "id": "beehive", "x": 44, "y": 17, "script": "beehive", "prompt": "Periksa"},
    {"type": "critter", "kind": "chicken", "x": 9, "y": 27, "radius": 2.5, "count": 4},
    {"type": "critter", "kind": "chicken", "x": 30, "y": 20, "radius": 2.0, "count": 2},
    {"type": "critter", "kind": "goat", "x": 3, "y": 24, "radius": 1.0, "count": 2},
    {"type": "critter", "kind": "duck", "x": 38, "y": 6, "radius": 2.5, "count": 3},
    {"type": "critter", "kind": "duck", "x": 10, "y": 16, "radius": 1.6, "count": 2},
    {"type": "critter", "kind": "cat", "x": 10, "y": 10, "radius": 3.0, "count": 1},
    {"type": "critter", "kind": "dog", "x": 24, "y": 20, "radius": 4.0, "count": 1},
    {"type": "critter", "kind": "bird", "x": 20, "y": 16, "radius": 4.0, "count": 3},
    {"type": "critter", "kind": "bird", "x": 29, "y": 26, "radius": 3.0, "count": 2},
    {"type": "critter", "kind": "bird", "x": 6, "y": 12, "radius": 3.5, "count": 2},
    {"type": "critter", "kind": "bird", "x": 40, "y": 18, "radius": 3.0, "count": 2},
    {"type": "critter", "kind": "butterfly", "x": 25, "y": 6, "radius": 3.0, "count": 3},
    {"type": "critter", "kind": "butterfly", "x": 9, "y": 30, "radius": 2.5, "count": 3},
    {"type": "critter", "kind": "butterfly", "x": 15, "y": 16, "radius": 3.0, "count": 3},
    {"type": "critter", "kind": "butterfly", "x": 24, "y": 16, "radius": 2.0, "count": 2},
    {"type": "critter", "kind": "butterfly", "x": 40, "y": 18, "radius": 3.0, "count": 3},
    {"type": "critter", "kind": "butterfly", "x": 9, "y": 9, "radius": 2.2, "count": 2},
]

result = {
    "name": "Ladang Sekar",
    "ground": ["".join(r) for r in ground],
    "spawn": [9, 9],
    "objects": sorted(objects, key=lambda o: (o["y"], o["x"], o["type"])),
    "entities": entities,
}
out = ROOT / "assets" / "maps" / "farm.json"
out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")

# Validate by loading it exactly like the game does, and make sure every place people go is reachable.
tmap = TileMap.load(out, DEFS, OBJECT_LIMITS)
from world.pathfind import find_path  # noqa: E402

for e in entities:
    spots = [(e["x"], e["y"])] if e["type"] == "npc" else []
    spots += [(x, y) for _m, x, y, _f in e.get("schedule", [])]
    for s in spots:
        if s != (9, 9) and find_path(tmap, (9, 9), s, margin=60, max_nodes=10 ** 6) is None:
            raise SystemExit(f"{e['id']}: spot {s} cannot be reached from the spawn")
by_cat = Counter(o.definition.category for o in tmap.objects)
print(f"wrote {out.name}: {W}x{H}, {len(tmap.objects)} objects (caps enforced)")
for cat, n in sorted(by_cat.items()):
    print(f"  {cat:9s} {n:3d} / {OBJECT_LIMITS.get(cat, '-')}")

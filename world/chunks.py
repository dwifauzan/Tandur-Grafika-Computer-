"""Endless world made of 16x16 chunks (pure data, no graphics).

* The hand-made starting map is the *anchor*: it is copied into chunks (0..2, 0..2) and always visible.
* Every other chunk is generated on demand from (seed, cx, cy), so the same seed always gives the same
  world and only the player's changes need saving. Coordinates may be negative: the world has no edge.
* A chunk is hidden until the player walks close; it then *rises in* (see WorldRenderer) and becomes
  walkable. Rings (distance from the anchor in chunks) can be locked until missions open them.
* Tiles have a height level (0..2). Hills are walled on their front faces; stairs are the only way up.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from world.tilemap import GROUND_LEGEND, NOT_WALKABLE_GROUND, PlacedObject

CHUNK = 16
REVEAL_RADIUS = 9            # tiles: a hidden chunk starts rising when the player is this close
REVEAL_SECONDS = 1.8
LEVEL_PX = 16                # art pixels per height level (same as the wall sprites)
MAX_LEVEL = 2
ANCHOR_BLOCK = (0, 0, 2, 2)  # chunk rectangle covered by the starting map (x0, y0, x1, y1)

# Per chunk caps (the old global OBJECT_LIMITS, applied locally so an endless world stays light).
CHUNK_CAPS = {"tree": 34, "bush": 8, "rock": 18, "flower": 24, "tuft": 46, "decor": 14, "reed": 12, "water": 6}
BIOME_NAMES = {"home": "Desa Sekar", "meadow": "Padang Rumput", "forest": "Hutan Kecil", "pond": "Telaga",
               "rocky": "Bukit Batu", "fields": "Lahan Terbuka", "falls": "Air Terjun Lentera"}
FORCED_BIOMES = {(3, 1): "fields", (1, 3): "fields", (-1, 1): "fields", (1, -1): "meadow", (3, 3): "pond",
                 (-1, -1): "forest", (3, -1): "rocky", (0, -1): "rocky", (-2, 1): "falls"}


def mix_seed(seed, cx, cy, salt=0):
    return (seed * 2654435761 ^ cx * 73856093 ^ cy * 19349663 ^ salt * 83492791) & 0xFFFFFFFF


def ring_of(cx, cy, block=ANCHOR_BLOCK):
    dx = max(block[0] - cx, 0, cx - block[2])
    dy = max(block[1] - cy, 0, cy - block[3])
    return max(dx, dy)


def biome_for(seed, cx, cy):
    if ring_of(cx, cy) == 0:
        return "home"
    if (cx, cy) in FORCED_BIOMES:
        return FORCED_BIOMES[(cx, cy)]
    r = random.Random(mix_seed(seed, cx, cy, 1)).random()
    for biome, upto in (("meadow", 0.28), ("forest", 0.52), ("fields", 0.64), ("pond", 0.74), ("falls", 0.82),
                        ("rocky", 1.0)):
        if r < upto:
            return biome
    return "meadow"


@dataclass
class GenChunk:
    cx: int
    cy: int
    biome: str
    ground: list                                   # 16 rows of 16 chars
    objects: list = field(default_factory=list)    # (type, x, y) in absolute tile coords
    entities: list = field(default_factory=list)
    height: list = field(default_factory=list)     # 16 rows of 16 ints (0 = ground level)
    ramps: dict = field(default_factory=dict)      # local (x, y) -> (dx, dy) the stair faces (down that way)


def generate_chunk(seed, cx, cy, biome=None, anchor_rect=None) -> GenChunk:
    """Pure function: the content of one chunk. `anchor_rect` tiles (x0, y0, x1, y1) are left empty."""
    biome = biome or biome_for(seed, cx, cy)
    rng = random.Random(mix_seed(seed, cx, cy))
    ox, oy = cx * CHUNK, cy * CHUNK
    g = [["g"] * CHUNK for _ in range(CHUNK)]
    hgt = [[0] * CHUNK for _ in range(CHUNK)]
    ramps: dict = {}
    reserved = {(x, y) for x in range(CHUNK) for y in range(CHUNK) if x in (7, 8) or y in (7, 8)}
    placed: list = []
    taken: set = set()
    entities: list = []

    def scatter(kinds, count, gap=2, blocking=True, on="g", near=None):
        """near='w': only on tiles that touch water (reeds on a shore)."""
        done, tries = 0, 0
        while done < count and tries < 400:
            tries += 1
            x, y = rng.randint(0, CHUNK - 1), rng.randint(0, CHUNK - 1)
            if g[y][x] not in on or (x, y) in taken or (x, y) in ramps:
                continue
            if near is None and on != "w" and (x, y) in reserved:
                continue
            if near and not any(0 <= x + a < CHUNK and 0 <= y + b < CHUNK and g[y + b][x + a] == near
                                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            if blocking and any(max(abs(x - a), abs(y - b)) < gap for a, b in taken):
                continue
            kind = rng.choice(kinds)
            placed.append((kind, ox + x, oy + y))
            if blocking:
                taken.add((x, y))
            done += 1

    def plateau(q, top=True, ramp_side=None):
        """Raise a hill in the quadrant with origin q = (0|9, 0|9). Its two front faces become rock walls
        and one stair tile per level is the only way up. Returns the tiles of the highest level."""
        qx, qy = q
        cut = {(qx + 1 + a, qy + 1 + b) for a, b in ((4, 0), (0, 4)) if rng.random() < 0.6}
        for y in range(qy + 1, qy + 6):
            for x in range(qx + 1, qx + 6):
                if (x, y) not in cut:
                    hgt[y][x] = 1
        reserved.update({(x, y) for x in range(qx, qx + 7) for y in range(qy, qy + 7)
                         if x in (qx, qx + 6) or y in (qy, qy + 6)})       # keep a walkway around the hill
        side = ramp_side or rng.choice("lr")                 # l: stairs face +y, r: stairs face +x
        k = rng.randint(2, 3)

        def stair(tiles, face):
            for x, y in tiles:                               # two tiles wide, so a diagonal walk still fits
                hgt[y][x] = max(hgt[y][x], 1)
                ramps[(x, y)] = face
                reserved.update({(x, y), (x + face[0], y + face[1])})

        if side == "l":
            stair([(qx + k, qy + 5), (qx + k + 1, qy + 5)], (0, 1))
        else:
            stair([(qx + 5, qy + k), (qx + 5, qy + k + 1)], (1, 0))
        if not top:
            return [(x, y) for y in range(qy + 1, qy + 6) for x in range(qx + 1, qx + 6) if hgt[y][x] == 1]
        for y in range(qy + 1, qy + 4):
            for x in range(qx + 1, qx + 4):
                hgt[y][x] = 2
        if side == "r":                                      # the other face: the stairs zig-zag
            stair([(qx + 2, qy + 3), (qx + 3, qy + 3)], (0, 1))
        else:
            stair([(qx + 3, qy + 1), (qx + 3, qy + 2)], (1, 0))
        return [(x, y) for y in range(qy + 1, qy + 4) for x in range(qx + 1, qx + 4)]

    def critters(kind, x, y, count, radius=3.0):
        entities.append({"type": "critter", "kind": kind, "x": ox + x, "y": oy + y, "count": count, "radius": radius})

    def landmark(kind, x, y, script=None, prompt="Periksa", ident=None):
        placed.append((kind, ox + x, oy + y))
        taken.add((x, y))
        if script:
            entities.append({"type": "interact", "id": ident or f"{kind}_{cx}_{cy}", "x": ox + x, "y": oy + y,
                             "script": script, "prompt": prompt})

    flowers = ["flower_red", "flower_yellow", "flower_blue", "flower_white"]
    if biome == "pond":
        qx, qy = rng.randint(0, 1), rng.randint(0, 1)
        pcx, pcy = 3 + 9 * qx, 3 + 9 * qy
        for y in range(CHUNK):
            for x in range(CHUNK):
                d = ((x - pcx) / 2.7) ** 2 + ((y - pcy) / 2.3) ** 2
                if d <= 1:
                    g[y][x] = "w"
                elif ((x - pcx) / 4.1) ** 2 + ((y - pcy) / 3.7) ** 2 <= 1:
                    g[y][x] = "s"
    elif biome == "fields":
        for x0, y0 in ((9, 1), (1, 10)):
            for y in range(y0, y0 + 5):
                for x in range(x0, x0 + 6):
                    g[y][x] = "f"
    if biome != "home":
        for i in range(CHUNK):                      # a dirt trail through the middle links neighbours
            g[7][i] = "d"
            g[i][7] = "d"

    if biome == "rocky":
        quads = [(0, 0), (9, 0), (0, 9), (9, 9)]
        rng.shuffle(quads)
        peak = [t for t in plateau(quads[0], top=True) if t not in ramps and t not in reserved]
        bx, by = min(peak, key=lambda t: t[0] + t[1])                    # the far corner has the best view
        landmark("bench", bx, by, "@sit", "Duduk")
        low = [t for t in plateau(quads[1], top=False) if t not in ramps and t not in reserved]
        mx, my = min(low, key=lambda t: t[0] + t[1])
        landmark("menhir", mx, my)
    elif biome == "falls":
        plateau((0, 0), top=True, ramp_side="r")                         # stairs on the right, water on the left
        for y in range(1, 6):                                            # the stream runs down the terraces
            g[y][1] = "w"
            hgt[y][1] = 2 if y <= 3 else 1
        for y in range(6, 11):                                           # ...into a pool at the foot
            for x in range(0, 6):
                d = ((x - 1.6) / 2.6) ** 2 + ((y - 7.6) / 2.4) ** 2
                if d <= 1 or (x == 1 and y == 6):
                    g[y][x] = "b" if y in (7, 8) else "w"                 # the trail crosses on a plank bridge
                elif d <= 1.9 and g[y][x] == "g":
                    g[y][x] = "s"
        landmark("lantern", 5, 5, "lentera", "Periksa", f"lentera_{cx}_{cy}")
        landmark("bench", 3, 1, "@sit", "Duduk")
        reserved.update({(x, y) for x in range(2, 6) for y in range(1, 6)})   # keep the terraces walkable

    if biome == "meadow":
        if rng.random() < 0.4:                                           # a ring of standing stones
            for a, b in ((10, 3), (12, 2), (14, 3), (10, 5), (14, 5), (12, 6)):
                landmark("menhir", a, b)
            entities.append({"type": "interact", "id": f"stones_{cx}_{cy}", "x": ox + 12, "y": oy + 4,
                             "script": "stones", "prompt": "Periksa"})
            reserved.update({(a, b) for a in range(10, 15) for b in range(2, 7)})
        if rng.random() < 0.45:                                          # a traveller's camp
            landmark("campfire", 3, 12, "@sit", "Duduk di dekat api", f"camp_{cx}_{cy}")
            landmark("tent", 2, 10)
            landmark("log", 5, 13)
            reserved.update({(a, b) for a in range(1, 7) for b in range(9, 15)})
        scatter(["tree_oak", "tree_birch"], rng.randint(3, 6), 3)
        scatter(["bush", "bush_berry"], rng.randint(2, 4))
        scatter(flowers, rng.randint(14, 22), blocking=False)
        scatter(["grass_tuft"], rng.randint(10, 16), blocking=False)
        scatter(["tree_sakura", "tree_maple", "tree_fruit"], rng.randint(1, 3), 3)
        scatter(["tall_grass_0", "tall_grass_1"], rng.randint(14, 22), blocking=False)
        critters("butterfly", 4, 4, rng.randint(2, 4))
        critters("butterfly", 12, 11, rng.randint(1, 3))
        critters("bird", 10, 5, rng.randint(1, 3), 4.0)
    elif biome == "forest":
        if (cx, cy) == (-1, -1) or rng.random() < 0.3:                   # the old hollow tree
            landmark("tree_giant", 11, 11, "tree_giant", "Periksa", f"giant_{cx}_{cy}")
            reserved.update({(a, b) for a in range(9, 14) for b in range(10, 14)})
        scatter(["tree_oak", "tree_pine", "tree_birch", "tree_pine"], rng.randint(18, 24), 2)
        scatter(["bush", "bush_berry"], rng.randint(4, 6))
        scatter(["stump"], rng.randint(1, 3), 3)
        scatter(flowers, rng.randint(3, 6), blocking=False)
        scatter(["grass_tuft"], rng.randint(6, 10), blocking=False)
        scatter(["log", "tree_dead", "rock_moss"], rng.randint(2, 4), 2)
        scatter(["mushroom", "fern", "fern"], rng.randint(12, 18), blocking=False)
        critters("bird", 5, 9, rng.randint(2, 3), 4.0)
        critters("bird", 11, 4, rng.randint(1, 2), 3.0)
    elif biome == "pond":
        scatter(["tree_oak", "tree_birch"], rng.randint(2, 4), 3)
        scatter(["rock"], rng.randint(1, 3))
        scatter(flowers, rng.randint(8, 14), blocking=False)
        scatter(["grass_tuft"], rng.randint(6, 10), blocking=False)
        scatter(["tree_palm", "tree_willow"], rng.randint(2, 4), 3, on="gs")
        scatter(["reeds"], rng.randint(8, 12), blocking=False, on="s", near="w")
        scatter(["lilypad_0", "lilypad_1"], rng.randint(3, 5), blocking=False, on="w")
        scatter(["tall_grass_0", "tall_grass_1"], rng.randint(6, 10), blocking=False)
        critters("duck", pcx, pcy, rng.randint(2, 3), 2.0)
        critters("butterfly", 8, 8, rng.randint(1, 3))
    elif biome == "rocky":
        scatter(["rock", "rock_big", "rock"], rng.randint(7, 10), 2)
        scatter(["bush"], rng.randint(2, 3))
        scatter(["tree_pine"], rng.randint(3, 5), 3)
        scatter(flowers, rng.randint(4, 8), blocking=False)
        scatter(["grass_tuft"], rng.randint(8, 12), blocking=False)
        scatter(["ruin", "rock_moss", "tree_dead"], rng.randint(2, 4), 2)
        scatter(["fern", "tall_grass_1"], rng.randint(6, 10), blocking=False)
        critters("bird", 8, 12, rng.randint(1, 2), 3.0)
    elif biome == "falls":
        scatter(["tree_pine", "tree_birch"], rng.randint(5, 8), 2)
        scatter(["rock", "rock_big"], rng.randint(3, 5), 2)
        scatter(["bush"], rng.randint(2, 3))
        scatter(flowers, rng.randint(8, 12), blocking=False)
        scatter(["grass_tuft"], rng.randint(8, 12), blocking=False)
        scatter(["bamboo", "tree_willow"], rng.randint(3, 5), 2)
        scatter(["rock_moss"], rng.randint(1, 2), 2)
        scatter(["fern", "mushroom", "tall_grass_0"], rng.randint(10, 16), blocking=False)
        critters("butterfly", 9, 11, rng.randint(2, 3))
        critters("duck", 2, 9, 2, 1.5)
    elif biome == "fields":
        placed.append(("scarecrow", ox + 9, oy + 6))
        taken.add((9, 6))
        scatter(["tree_oak"], rng.randint(2, 3), 3)
        scatter(["rock"], rng.randint(1, 2))
        scatter(flowers, rng.randint(8, 12), blocking=False)
        scatter(["grass_tuft"], rng.randint(8, 12), blocking=False)
        scatter(["haystack", "hay_bale", "tree_banana"], rng.randint(2, 4), 2)
        scatter(["tall_grass_0", "tall_grass_1"], rng.randint(8, 14), blocking=False)
        critters("bird", 4, 4, rng.randint(2, 3), 3.0)
    elif biome == "home":
        scatter(["tree_oak", "tree_birch"], rng.randint(2, 4), 3)
        scatter(flowers, rng.randint(8, 12), blocking=False)

    if biome == "meadow" and rng.random() < 0.5:
        entities.append({"type": "critter", "x": ox + 11, "y": oy + 11, "count": rng.randint(1, 3), "radius": 3.0})

    rows = ["".join(r) for r in g]
    if anchor_rect:
        ax0, ay0, ax1, ay1 = anchor_rect
        inside = lambda x, y: ax0 <= x <= ax1 and ay0 <= y <= ay1
        placed = [o for o in placed if not inside(o[1], o[2])]
        entities = [e for e in entities if not inside(e["x"], e["y"])]
    return GenChunk(cx, cy, biome, rows, placed, entities, hgt, ramps)


def gift_spots(world, chunk, gifts):
    """[(item id, x, y)]: one tile for each present that belongs to this chunk's biome.

    Only tiles you can walk to from the middle of the chunk count, so a present is never out of reach.
    """
    ox, oy = chunk.cx * CHUNK, chunk.cy * CHUNK
    if chunk.biome == "home" and (chunk.cx + chunk.cy) % 4:              # the village is small: two corners are enough
        return []
    start = (ox + 7, oy + 7)
    seen, queue = {start}, [start]
    for x, y in queue:
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (n not in seen and 0 <= n[0] - ox < CHUNK and 0 <= n[1] - oy < CHUNK and n not in world.blockers
                    and world.kind_at(*n) not in NOT_WALKABLE_GROUND and not world.height_at(*n)):
                seen.add(n)
                queue.append(n)
    busy = {(o.x, o.y) for o in chunk.objects} | {(e["x"], e["y"]) for e in chunk.entities}
    hidden = lambda x, y: any((x + a, y + b) in world.blockers                # a tree or rock right in front of it
                              for a, b in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (2, 2)))
    free = sorted((x, y) for x, y in seen if world.kind_at(x, y) in ("grass", "sand") and (x, y) not in busy and not hidden(x, y)
                  and 2 <= x - ox < CHUNK - 2 and 2 <= y - oy < CHUNK - 2)
    rng = random.Random(mix_seed(world.seed, chunk.cx, chunk.cy, 7))
    mine = [g.id for g in gifts if g.found_in == chunk.biome]
    return [(item, *spot) for item, spot in zip(mine, rng.sample(free, min(len(mine), len(free))))]


# ---------------------------------------------------------------- the world
class Chunk:
    def __init__(self, cx, cy, biome, ground, objects, entities, anchor=False, height=None, ramps=None):
        self.cx, self.cy, self.biome = cx, cy, biome
        self.ground = ground                       # list[str] 16 rows
        self.height = height or [[0] * CHUNK for _ in range(CHUNK)]
        self.ramps = dict(ramps or {})
        self.raised = any(any(r) for r in self.height)
        self.objects = sorted(objects, key=lambda o: o.depth)
        self.entities = entities
        self.anchor = anchor
        self.state = "revealed" if anchor else "hidden"      # hidden | revealing | revealed
        self.t = 0.0
        self.mesh = None                           # filled by the renderer
        self.dirty = True
        self.water = []

    @property
    def visible(self):
        return self.state != "hidden"

    @property
    def name(self):
        return BIOME_NAMES.get(self.biome, self.biome)


class ChunkWorld:
    def __init__(self, seed, defs, anchor):
        self.seed, self.defs = seed, defs
        self.chunks: dict = {}
        self.blockers: set = set()
        self.dynamic_blockers: set = set()
        self.name, self.spawn, self.entities = anchor.name, tuple(anchor.spawn), list(anchor.entities)
        aw, ah = anchor.width, anchor.height
        rect = (0, 0, aw - 1, ah - 1)
        for cy in range(ANCHOR_BLOCK[1], ANCHOR_BLOCK[3] + 1):
            for cx in range(ANCHOR_BLOCK[0], ANCHOR_BLOCK[2] + 1):
                gen = generate_chunk(seed, cx, cy, "home", rect)
                rows = [list(r) for r in gen.ground]
                for ly in range(CHUNK):
                    for lx in range(CHUNK):
                        x, y = cx * CHUNK + lx, cy * CHUNK + ly
                        if 0 <= x < aw and 0 <= y < ah:
                            rows[ly][lx] = anchor.ground[y][x]
                objs = [PlacedObject(defs[t], x, y) for t, x, y in gen.objects]
                objs += [o for o in anchor.objects if o.x // CHUNK == cx and o.y // CHUNK == cy]
                ents = list(gen.entities)
                self._add(Chunk(cx, cy, "home", ["".join(r) for r in rows], objs, ents, anchor=True))

    # -- construction ----------------------------------------------------------------
    def _add(self, chunk):
        self.chunks[(chunk.cx, chunk.cy)] = chunk
        for o in chunk.objects:
            if o.definition.blocking:
                self.blockers.update(o.tiles())

    def ensure(self, cx, cy) -> Chunk:
        ch = self.chunks.get((cx, cy))
        if ch is None:
            gen = generate_chunk(self.seed, cx, cy)
            objs = [PlacedObject(self.defs[t], x, y, gen.height[y % CHUNK][x % CHUNK] * LEVEL_PX)
                    for t, x, y in gen.objects]
            ch = Chunk(cx, cy, gen.biome, gen.ground, objs, gen.entities, height=gen.height, ramps=gen.ramps)
            self._add(ch)
        return ch

    # -- queries (same interface the old TileMap had) ---------------------------------
    def chunk_at(self, x, y):
        return self.chunks.get((x // CHUNK, y // CHUNK))

    def kind_at(self, x, y):
        ch = self.chunks.get((x // CHUNK, y // CHUNK))
        if ch is None or ch.state == "hidden":
            return None
        return GROUND_LEGEND[ch.ground[y % CHUNK][x % CHUNK]]

    def in_bounds(self, x, y) -> bool:
        return self.kind_at(x, y) is not None

    def is_walkable(self, gx, gy) -> bool:
        tile = (round(gx), round(gy))
        kind = self.kind_at(*tile)
        return (kind is not None and kind not in NOT_WALKABLE_GROUND
                and tile not in self.blockers and tile not in self.dynamic_blockers)

    def is_visible(self, cx, cy) -> bool:
        ch = self.chunks.get((cx, cy))
        return ch is not None and ch.state != "hidden"

    # -- height ---------------------------------------------------------------------------------
    def height_at(self, x, y) -> int:
        ch = self.chunks.get((x // CHUNK, y // CHUNK))
        return ch.height[y % CHUNK][x % CHUNK] if ch and ch.state != "hidden" else 0

    def ramp_dir(self, x, y):
        ch = self.chunks.get((x // CHUNK, y // CHUNK))
        return ch.ramps.get((x % CHUNK, y % CHUNK)) if ch else None

    def passable(self, a, b) -> bool:
        """Can you step from tile a to tile b? Same level: always. One level up or down: only by a stair
        tile, which belongs to the upper level and opens toward the lower tile in front of it."""
        if a == b:
            return True
        ha, hb = self.height_at(*a), self.height_at(*b)
        if ha == hb:
            return True
        hi, lo = (a, b) if ha > hb else (b, a)
        return abs(ha - hb) == 1 and self.ramp_dir(*hi) == (lo[0] - hi[0], lo[1] - hi[1])

    def lift_at(self, gx, gy) -> float:
        return self.height_at(round(gx), round(gy)) * LEVEL_PX

    # -- discovery ----------------------------------------------------------------------------
    def reveal(self, cx, cy, animate=True):
        ch = self.ensure(cx, cy)
        if ch.state != "hidden":
            return ch
        ch.state, ch.t = ("revealing" if animate else "revealed"), 0.0
        self._dirty_around(ch)
        return ch

    def _dirty_around(self, ch):
        ch.dirty = True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = self.chunks.get((ch.cx + dx, ch.cy + dy))
            if n:
                n.dirty = True

    def update(self, px, py, dt, rings_open=1):
        """Advance reveal animations; start revealing hidden chunks near (px, py).

        Returns (started, locked_nearby): the chunks that began rising this call, and whether the
        player stands next to a chunk that exists but is still locked behind a ring.
        """
        started, locked = [], False
        x0, x1 = math.floor((px - REVEAL_RADIUS) / CHUNK), math.floor((px + REVEAL_RADIUS) / CHUNK)
        y0, y1 = math.floor((py - REVEAL_RADIUS) / CHUNK), math.floor((py + REVEAL_RADIUS) / CHUNK)
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                ch = self.ensure(cx, cy)
                if ch.state != "hidden":
                    continue
                if ring_of(cx, cy) > rings_open:
                    locked = True
                    continue
                self.reveal(cx, cy)
                started.append(ch)
        for ch in self.chunks.values():
            if ch.state == "revealing":
                ch.t += dt
                if ch.t >= REVEAL_SECONDS:
                    ch.state = "revealed"
                    self._dirty_around(ch)
        return started, locked

    # -- persistence ----------------------------------------------------------------------------
    def to_dict(self):
        return {"seed": self.seed, "revealed": sorted([c.cx, c.cy] for c in self.chunks.values()
                                                       if c.visible and not c.anchor)}

    def load_dict(self, data):
        for cx, cy in data.get("revealed", []):
            self.reveal(int(cx), int(cy), animate=False)

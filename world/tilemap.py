"""Pure game data for a map: ground kinds, placed objects, entities, collision.

No graphics in here. Loading validates everything, including per-category object caps,
so a bad or cluttered map fails loudly instead of silently rendering wrong.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world

GROUND_LEGEND = {"g": "grass", "d": "path", "s": "sand", "w": "water", "f": "farmland", "b": "planks",
                 "c": "stone", "p": "paddy"}
NOT_WALKABLE_GROUND = {"water", "paddy"}
SWAY = {"tree": 1.6, "bush": 0.6, "flower": 0.9, "tuft": 1.2, "reed": 1.4}     # wind sway (art px) by category


class MapError(ValueError):
    pass


@dataclass(frozen=True)
class ObjectDef:
    name: str
    sprite: str
    category: str
    footprint: tuple
    blocking: bool
    frames: int = 1              # animated objects: sprites <sprite>_0 .. <sprite>_{frames-1}
    fps: float = 0.0
    sway: float = 0.0            # how far the top leans in the wind (art px)
    lit: str = ""                # sprite to show instead at night (lamp posts)


def load_object_defs(path: Path) -> dict[str, ObjectDef]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {
        name: ObjectDef(name, d["sprite"], d["category"], tuple(d.get("footprint", (1, 1))), bool(d.get("blocking", True)),
                        int(d.get("frames", 1)), float(d.get("fps", 0.0)),
                        float(d.get("sway", SWAY.get(d["category"], 0.0))), d.get("lit", ""))
        for name, d in raw.items()
    }


@dataclass
class PlacedObject:
    definition: ObjectDef
    x: int
    y: int
    lift: float = 0.0            # art pixels above ground level (objects standing on high ground)

    @property
    def center(self):
        w, h = self.definition.footprint
        return self.x + (w - 1) / 2, self.y + (h - 1) / 2

    @property
    def depth(self) -> float:
        cx, cy = self.center
        return cx + cy

    @property
    def world_position(self):
        return grid_to_world(*self.center, TILE_WIDTH, TILE_HEIGHT)

    def tiles(self):
        w, h = self.definition.footprint
        return [(self.x + i, self.y + j) for j in range(h) for i in range(w)]


class TileMap:
    def __init__(self, name, ground, objects, entities, spawn):
        self.name = name
        self.ground = ground                       # list[str], row-major, ground[y][x]
        self.height = len(ground)
        self.width = len(ground[0])
        self.objects = sorted(objects, key=lambda o: o.depth)
        self.entities = entities                   # raw dicts (npcs, interactables)
        self.spawn = tuple(spawn)
        self.blockers = {t for o in self.objects if o.definition.blocking for t in o.tiles()}
        self.dynamic_blockers: set = set()         # e.g. NPC tiles, updated by the scene

    # -- loading ---------------------------------------------------------------
    @classmethod
    def load(cls, path, defs: dict[str, ObjectDef], limits: dict[str, int] | None = None) -> "TileMap":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        ground = data["ground"]
        if not ground or any(len(r) != len(ground[0]) for r in ground):
            raise MapError("ground rows must all have the same length")
        for y, row in enumerate(ground):
            for x, ch in enumerate(row):
                if ch not in GROUND_LEGEND:
                    raise MapError(f"unknown ground char {ch!r} at ({x},{y})")

        objects = []
        for entry in data.get("objects", []):
            if entry["type"] not in defs:
                raise MapError(f"unknown object type {entry['type']!r}")
            objects.append(PlacedObject(defs[entry["type"]], int(entry["x"]), int(entry["y"])))
        tmap = cls(data.get("name", "Map"), ground, objects, data.get("entities", []), data["spawn"])
        tmap.validate(limits or {})
        return tmap

    def validate(self, limits: dict[str, int]) -> None:
        counts = Counter(o.definition.category for o in self.objects)
        for category, cap in limits.items():
            if counts[category] > cap:
                raise MapError(f"too many '{category}' objects: {counts[category]} > limit {cap}")
        taken = {}
        for o in self.objects:
            for t in o.tiles():
                if not self.in_bounds(*t):
                    raise MapError(f"{o.definition.name} at {t} is outside the map")
                if o.definition.blocking:
                    if t in taken:
                        raise MapError(f"{o.definition.name} at {t} overlaps {taken[t]}")
                    taken[t] = o.definition.name
                wet = self.kind_at(*t) in ("water", "paddy")
                if wet != (o.definition.category == "water"):
                    raise MapError(f"{o.definition.name} at {t} " + ("stands in water" if wet else "must float on water"))
        if not self.is_walkable(*self.spawn):
            raise MapError(f"spawn {self.spawn} is not walkable")
        for e in self.entities:
            if not self.in_bounds(e["x"], e["y"]):
                raise MapError(f"entity {e.get('id')} is outside the map")

    # -- queries -----------------------------------------------------------------
    def in_bounds(self, x, y) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def kind_at(self, x, y):
        return GROUND_LEGEND[self.ground[y][x]] if self.in_bounds(x, y) else None

    def is_walkable(self, gx, gy) -> bool:
        """gx, gy are float grid coordinates (tile centers at integers)."""
        tile = (round(gx), round(gy))
        kind = self.kind_at(*tile)
        return (kind is not None and kind not in NOT_WALKABLE_GROUND
                and tile not in self.blockers and tile not in self.dynamic_blockers)

    def passable(self, a, b) -> bool:
        return True                                   # a flat map has no cliffs

    def height_at(self, x, y) -> int:
        return 0

    def lift_at(self, gx, gy) -> float:
        return 0.0

    def world_bounds(self):
        """(min_x, max_x, min_y, max_y) of the island in world pixels, including the cliff skirt."""
        tw, th = TILE_WIDTH, TILE_HEIGHT
        return (-(self.height - 1) * tw / 2 - tw / 2, (self.width - 1) * tw / 2 + tw / 2,
                -th / 2, (self.width + self.height - 2) * th / 2 + th / 2 + 12)

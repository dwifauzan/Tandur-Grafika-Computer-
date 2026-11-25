"""Villagers. They are not statues: each one has a daily schedule and walks between its spots."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world
from entities.character import Character
from world.pathfind import find_path, free

PERSONAL_SPACE = 1.5         # a walking villager stops when the player stands this close (tiles)


class NPC(Character):
    SPEED = 1.15             # tiles per second

    def __init__(self, entry: dict):
        super().__init__(entry["sprite"], entry["x"], entry["y"], entry.get("facing", "down"))
        self.id = entry["id"]
        self.name = entry.get("name", entry["id"])
        self.script = entry["script"]
        self.prompt = entry.get("prompt", "Bicara")
        self.anim_t = (sum(map(ord, self.id)) % 100) / 50.0   # desynchronize idle animations
        self.home = (int(entry["x"]), int(entry["y"]), self.facing)
        # schedule: [[minute_of_day, x, y, facing], ...] - "from this time on, be there"
        self.schedule = sorted((int(m), int(x), int(y), f) for m, x, y, f in entry.get("schedule", []))
        self.wander = float(entry.get("wander", 0))            # restless: roams this far around the current spot
        self.speed = float(entry.get("speed", self.SPEED))
        self.rng = random.Random(sum(map(ord, self.id)))
        self.goal = None
        self.path = []
        self.pause = 0.0
        self._spot = None

    # -- where should I be? ---------------------------------------------------------------------
    def spot_for(self, minutes):
        if not self.schedule:
            return self.home
        spot = self.schedule[-1][1:]                     # before the first entry: still where the night left you
        for m, x, y, f in self.schedule:
            if minutes >= m:
                spot = (x, y, f)
        return spot

    def snap(self, minutes):
        """Stand at today's spot right away (new day, loading a save)."""
        x, y, f = self.spot_for(minutes)
        self.gx, self.gy, self.facing = float(x), float(y), f
        self.goal, self.path, self.moving, self._spot = None, [], False, (x, y, f)

    # -- per frame --------------------------------------------------------------------------------
    def update(self, dt, world=None, minutes=None, player=None):
        self.tick_animation(dt)
        if world is None or minutes is None:
            return
        self.moving = False
        if player is not None and math.hypot(player.gx - self.gx, player.gy - self.gy) < PERSONAL_SPACE:
            return                                        # someone is standing here to talk
        spot = self.spot_for(minutes)
        here = (round(self.gx), round(self.gy))
        if spot != self._spot:                            # the schedule moved on
            self._spot, self.goal, self.pause = spot, None, 0.0
        if self.goal is None:
            self.goal = spot[:2]
            self.path = find_path(world, here, self.goal) or []
        if not self.path:
            if here == tuple(spot[:2]) and not self.wander:
                self.facing = spot[2]
            if self.wander:
                self.pause -= dt
                if self.pause <= 0:
                    self.pause = self.rng.uniform(1.0, 4.0)
                    tx = spot[0] + round(self.rng.uniform(-self.wander, self.wander))
                    ty = spot[1] + round(self.rng.uniform(-self.wander, self.wander))
                    if free(world, tx, ty) and not world.height_at(tx, ty):
                        self.path = find_path(world, here, (tx, ty), margin=6, max_nodes=800) or []
            return
        tx, ty = self.path[0]
        dx, dy = tx - self.gx, ty - self.gy
        dist = math.hypot(dx, dy)
        step = self.speed * dt
        if dist <= step:
            self.gx, self.gy = float(tx), float(ty)
            self.path.pop(0)
        else:
            self.gx += dx / dist * step
            self.gy += dy / dist * step
        self.face_toward(*grid_to_world(tx, ty, TILE_WIDTH, TILE_HEIGHT)) if dist > 0.05 else None
        self.moving = True


@dataclass
class Interactable:
    """Anything the player can press E on: an NPC, an animal or a map object (sign, well...)."""
    id: str
    gx: float
    gy: float
    script: str
    prompt: str
    npc: "NPC | None" = None
    lift: float = 40.0       # how high above the feet the prompt bubble floats (art px)
    owner: object = None     # a moving thing this prompt follows (NPC or animal)

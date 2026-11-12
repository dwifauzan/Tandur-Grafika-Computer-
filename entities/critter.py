"""Ambient animals that make the farm feel alive. They never block the player."""
from __future__ import annotations

import math
import random

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world


class Chicken:
    """Wanders near its home tile: pecks, pauses, strolls, repeat."""

    SPEED = 0.55   # tiles per second

    def __init__(self, gx, gy, radius=3.0, seed=0):
        self.rng = random.Random(seed)
        self.gx, self.gy = float(gx), float(gy)
        self.home = (float(gx), float(gy))
        self.radius = radius
        self.state = "idle"
        self.timer = self.rng.uniform(0.5, 2.5)
        self.target = None
        self.facing_left = False
        self.t = self.rng.uniform(0, 10)

    @property
    def depth(self) -> float:
        return self.gx + self.gy

    def update(self, dt, tilemap):
        self.t += dt
        self.timer -= dt
        if self.state == "walk":
            tx, ty = self.target
            dx, dy = tx - self.gx, ty - self.gy
            dist = math.hypot(dx, dy)
            step = self.SPEED * dt
            nx, ny = self.gx + dx / (dist or 1) * step, self.gy + dy / (dist or 1) * step
            if dist < step or not tilemap.is_walkable(nx, ny):
                self.state, self.timer = "idle", self.rng.uniform(0.8, 3.0)
            else:
                self.gx, self.gy = nx, ny
                sx = (dx - dy)          # screen-space x direction of the move
                if abs(sx) > 1e-3:
                    self.facing_left = sx < 0
        elif self.timer <= 0:
            if self.state == "idle" and self.rng.random() < 0.55:
                self.state, self.timer = "peck", self.rng.uniform(0.8, 1.6)
            elif self.rng.random() < 0.6:
                hx, hy = self.home
                self.target = (hx + self.rng.uniform(-self.radius, self.radius),
                               hy + self.rng.uniform(-self.radius, self.radius))
                self.state = "walk"
            else:
                self.state, self.timer = "idle", self.rng.uniform(0.8, 2.5)

    def draw(self, batch, atlas):
        if self.state == "walk":
            name = f"chicken_walk_{int(self.t * 6) % 2}"
        elif self.state == "peck":
            name = "chicken_peck" if int(self.t * 4) % 2 == 0 else "chicken_idle"
        else:
            name = "chicken_idle"
        wx, wy = grid_to_world(self.gx, self.gy, TILE_WIDTH, TILE_HEIGHT)
        batch.sprite(atlas[name], round(wx), round(wy), flip_x=self.facing_left)

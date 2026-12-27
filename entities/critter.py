"""Ambient animals that make the valley feel alive. They never block the player.

Every critter has .gx/.gy (grid position), .depth, update(dt, tilemap, ctx) and draw(batch, atlas).
`ctx` is the little bundle PlayScene hands out each frame: where the player is, how dark it is, the weather.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from config import TILE_HEIGHT, TILE_WIDTH
from engine.iso import grid_to_world


@dataclass
class Ctx:
    px: float = 0.0
    py: float = 0.0
    night: float = 0.0
    raining: bool = False
    running: bool = False


class Critter:
    SPEED = 0.55                    # tiles per second
    hidden = False
    pettable = None                 # prompt text when the player can press E on it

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

    def _ok(self, tilemap, x, y) -> bool:
        return tilemap.is_walkable(x, y) and not tilemap.height_at(round(x), round(y))

    def _step(self, dt, tilemap, speed=None) -> bool:
        """Walk toward self.target. Returns False when it arrived or bumped into something."""
        tx, ty = self.target
        dx, dy = tx - self.gx, ty - self.gy
        dist = math.hypot(dx, dy)
        step = (speed or self.SPEED) * dt
        if dist < max(step, 0.05):
            return False
        nx, ny = self.gx + dx / dist * step, self.gy + dy / dist * step
        if not self._ok(tilemap, nx, ny):
            return False
        self.gx, self.gy = nx, ny
        sx = dx - dy                                  # screen-space x direction of the move
        if abs(sx) > 1e-3:
            self.facing_left = sx < 0
        return True

    def _pick_target(self, radius=None):
        r = radius or self.radius
        hx, hy = self.home
        self.target = (hx + self.rng.uniform(-r, r), hy + self.rng.uniform(-r, r))

    def _place(self):
        return grid_to_world(self.gx, self.gy, TILE_WIDTH, TILE_HEIGHT)


class Chicken(Critter):
    """Wanders near its home tile: pecks, pauses, strolls. Scurries off when you run past.
    A *loose* chicken (story event) has escaped: it keeps away from you until you corner it."""

    def __init__(self, gx, gy, radius=3.0, seed=0, loose=False):
        super().__init__(gx, gy, radius, seed)
        self.loose = loose
        self.pettable = "Tangkap" if loose else None

    def update(self, dt, tilemap, ctx=None):
        self.t += dt
        self.timer -= dt
        if ctx:
            d = math.hypot(ctx.px - self.gx, ctx.py - self.gy)
            scared = d < (2.4 if self.loose else 1.3) and (self.loose or ctx.running)
            if scared and self.state != "flee":
                away = math.atan2(self.gy - ctx.py, self.gx - ctx.px) + self.rng.uniform(-0.7, 0.7)
                run = 2.2 if self.loose else 1.6
                self.target = (self.gx + math.cos(away) * run, self.gy + math.sin(away) * run)
                self.state, self.timer = "flee", 1.1
        if self.state == "flee":
            if not self._step(dt, tilemap, 2.3 if self.loose else 1.7) or self.timer <= 0:
                self.state, self.timer = "idle", self.rng.uniform(0.4, 1.2)
        elif self.state == "walk":
            if not self._step(dt, tilemap):
                self.state, self.timer = "idle", self.rng.uniform(0.8, 3.0)
        elif self.timer <= 0:
            if self.state == "idle" and self.rng.random() < 0.55:
                self.state, self.timer = "peck", self.rng.uniform(0.8, 1.6)
            elif self.rng.random() < 0.6 and not self.loose:
                self._pick_target()
                self.state = "walk"
            else:
                self.state, self.timer = "idle", self.rng.uniform(0.8, 2.5)

    def draw(self, batch, atlas):
        if self.state in ("walk", "flee"):
            name = f"chicken_walk_{int(self.t * (12 if self.state == 'flee' else 6)) % 2}"
        elif self.state == "peck":
            name = "chicken_peck" if int(self.t * 4) % 2 == 0 else "chicken_idle"
        else:
            name = "chicken_idle"
        wx, wy = self._place()
        batch.sprite(atlas[name], round(wx), round(wy), flip_x=self.facing_left)


class Butterfly(Critter):
    """Flutters in lazy loops over a flower patch. Daytime and dry weather only."""
    COLORS = ((1.0, 0.92, 0.45), (1.0, 0.62, 0.72), (0.66, 0.84, 1.0), (1.0, 1.0, 1.0), (0.98, 0.70, 0.36))

    def __init__(self, gx, gy, radius=2.5, seed=0):
        super().__init__(gx, gy, radius, seed)
        self.color = self.COLORS[seed % len(self.COLORS)]
        self.p1, self.p2 = self.rng.uniform(0, 6.28), self.rng.uniform(0, 6.28)
        self.k = self.rng.uniform(0.7, 1.2)
        self.h = 10.0

    def update(self, dt, tilemap, ctx=None):
        self.t += dt * self.k
        self.hidden = bool(ctx and (ctx.night > 0.3 or ctx.raining))
        hx, hy = self.home
        x = hx + self.radius * math.sin(self.t * 0.43 + self.p1) * math.cos(self.t * 0.19)
        y = hy + self.radius * 0.8 * math.sin(self.t * 0.31 + self.p2)
        self.facing_left = (x - self.gx) - (y - self.gy) < 0
        self.gx, self.gy = x, y
        self.h = 11 + 5 * math.sin(self.t * 2.1 + self.p1) + 2 * math.sin(self.t * 9.0)

    @property
    def depth(self):
        return self.gx + self.gy + 0.6

    def draw(self, batch, atlas):
        if self.hidden:
            return
        wx, wy = self._place()
        batch.sprite(atlas[f"butterfly_{int(self.t * 9) % 2}"], round(wx), round(wy - self.h), color=(*self.color, 1.0), lift=self.h)


class Bird(Critter):
    """Hops and pecks on the ground; bursts into the air when you come close, then lands somewhere else."""

    def __init__(self, gx, gy, radius=4.0, seed=0):
        super().__init__(gx, gy, radius, seed)
        self.fly = None             # (x0, y0, x1, y1, duration)
        self.fly_t = 0.0
        self.h = 0.0

    def update(self, dt, tilemap, ctx=None):
        self.t += dt
        self.timer -= dt
        self.hidden = bool(ctx and ctx.night > 0.55)
        if self.hidden:
            return
        if self.state == "fly":
            x0, y0, x1, y1, dur = self.fly
            self.fly_t += dt
            p = min(1.0, self.fly_t / dur)
            e = p * p * (3 - 2 * p)
            self.gx, self.gy = x0 + (x1 - x0) * e, y0 + (y1 - y0) * e
            self.h = math.sin(p * math.pi) * (22 + dur * 6)
            if p >= 1.0:
                self.h = 0.0
                self.state, self.timer = "idle", self.rng.uniform(0.5, 2.0)
            return
        near = ctx is not None and math.hypot(ctx.px - self.gx, ctx.py - self.gy) < (3.2 if ctx.running else 2.2)
        if near or (self.timer <= 0 and self.rng.random() < 0.12):
            for _ in range(8):
                self._pick_target(self.radius * (1.6 if near else 1.0))
                tx, ty = self.target
                far_enough = ctx is None or math.hypot(ctx.px - tx, ctx.py - ty) > 3.0
                if self._ok(tilemap, tx, ty) and far_enough:
                    dist = math.hypot(tx - self.gx, ty - self.gy)
                    self.fly, self.fly_t, self.state = (self.gx, self.gy, tx, ty, max(0.7, dist / 4.5)), 0.0, "fly"
                    self.facing_left = (tx - self.gx) - (ty - self.gy) < 0
                    return
            self.timer = 0.6
        elif self.timer <= 0:
            if self.state == "idle":
                self.state, self.timer = "peck", self.rng.uniform(0.6, 1.4)
            else:
                if self.rng.random() < 0.5:                       # a little hop
                    nx, ny = self.gx + self.rng.uniform(-0.4, 0.4), self.gy + self.rng.uniform(-0.4, 0.4)
                    if self._ok(tilemap, nx, ny):
                        self.facing_left = (nx - self.gx) - (ny - self.gy) < 0
                        self.gx, self.gy = nx, ny
                self.state, self.timer = "idle", self.rng.uniform(0.5, 1.8)

    @property
    def depth(self):
        return self.gx + self.gy + (2.0 if self.state == "fly" else 0.0)

    def draw(self, batch, atlas):
        if self.hidden:
            return
        wx, wy = self._place()
        if self.state == "fly":
            batch.rect(round(wx) - 2, round(wy) - 1, 5, 2, (0.04, 0.08, 0.06, 0.25))          # its shadow stays below
            name = f"bird_fly_{int(self.t * 10) % 2}"
        else:
            name = "bird_peck" if self.state == "peck" and int(self.t * 5) % 2 == 0 else "bird_idle"
        batch.sprite(atlas[name], round(wx), round(wy - self.h), flip_x=self.facing_left, lift=self.h)


class Duck(Critter):
    """Paddles around on water tiles."""
    SPEED = 0.38

    @staticmethod
    def _wet(tilemap, x, y):
        return tilemap.kind_at(round(x), round(y)) == "water" and not tilemap.height_at(round(x), round(y))

    def update(self, dt, tilemap, ctx=None):
        self.t += dt
        self.timer -= dt
        if ctx and ctx.night > 0.6:
            return                                             # asleep, drifting in place
        if self.state == "walk":
            tx, ty = self.target
            dx, dy = tx - self.gx, ty - self.gy
            dist = math.hypot(dx, dy)
            step = self.SPEED * dt
            nx, ny = self.gx + dx / (dist or 1) * step, self.gy + dy / (dist or 1) * step
            if dist < step or not self._wet(tilemap, nx + 0.35 * (dx / (dist or 1)), ny + 0.35 * (dy / (dist or 1))):
                self.state, self.timer = "idle", self.rng.uniform(1.0, 4.0)
            else:
                self.gx, self.gy = nx, ny
                if abs(dx - dy) > 1e-3:
                    self.facing_left = dx - dy < 0
        elif self.timer <= 0:
            self._pick_target()
            if self._wet(tilemap, *self.target):
                self.state = "walk"
            else:
                self.timer = 0.4

    @property
    def depth(self):
        return self.gx + self.gy - 0.4

    def draw(self, batch, atlas):
        wx, wy = self._place()
        bob = round(math.sin(self.t * 2.2) * 0.6)
        batch.sprite(atlas[f"duck_{int(self.t * 2) % 2}"], round(wx), round(wy) + 2 + bob, flip_x=self.facing_left)


class Goat(Critter):
    """Grazes inside its pen."""
    SPEED = 0.45

    def update(self, dt, tilemap, ctx=None):
        self.t += dt
        self.timer -= dt
        if self.state == "walk":
            if not self._step(dt, tilemap):
                self.state, self.timer = "graze", self.rng.uniform(2.0, 5.0)
        elif self.timer <= 0:
            if self.rng.random() < 0.5 and not (ctx and ctx.night > 0.6):
                self._pick_target()
                self.state = "walk"
            else:
                self.state, self.timer = self.rng.choice(("graze", "idle")), self.rng.uniform(1.5, 4.0)

    def draw(self, batch, atlas):
        if self.state == "walk":
            name = f"goat_walk_{int(self.t * 5) % 2}"
        elif self.state == "graze":
            name = f"goat_{1 if int(self.t * 1.5) % 3 else 0}"
        else:
            name = "goat_0"
        wx, wy = self._place()
        batch.sprite(atlas[name], round(wx), round(wy), flip_x=self.facing_left)


class Pet(Critter):
    """The village cat and dog. The dog trots after you for a while once you have petted it."""

    def __init__(self, gx, gy, radius=4.0, seed=0, kind="cat"):
        super().__init__(gx, gy, radius, seed)
        self.kind = kind
        self.SPEED = 0.8 if kind == "cat" else 1.0
        self.pettable = "Elus"
        self.friend = 0.0           # seconds the dog keeps following
        self.happy = 0.0

    def pet(self):
        self.happy = 1.2
        if self.kind == "dog":
            self.friend = 90.0
        self.state, self.timer = "idle", 1.5

    def update(self, dt, tilemap, ctx=None):
        self.t += dt
        self.timer -= dt
        self.happy = max(0.0, self.happy - dt)
        self.friend = max(0.0, self.friend - dt)
        if self.kind == "dog" and self.friend > 0 and ctx:
            d = math.hypot(ctx.px - self.gx, ctx.py - self.gy)
            if d > 12:
                self.friend = 0.0
            elif d > 1.7:
                self.target = (ctx.px, ctx.py)
                self.state = "walk" if self._step(dt, tilemap, 2.3 if d > 4 else 1.4) else "idle"
                return
            else:
                self.state = "idle"
                self.facing_left = (ctx.px - self.gx) - (ctx.py - self.gy) < 0
                return
        if self.state == "walk":
            if not self._step(dt, tilemap):
                self.state, self.timer = "idle", self.rng.uniform(2.0, 7.0 if self.kind == "cat" else 4.0)
        elif self.timer <= 0:
            asleep = ctx and ctx.night > 0.6
            if self.rng.random() < (0.35 if self.kind == "cat" else 0.6) and not asleep:
                self._pick_target()
                self.state = "walk"
            else:
                self.state, self.timer = self.rng.choice(("idle", "sniff")), self.rng.uniform(1.5, 5.0)

    def draw(self, batch, atlas):
        k = self.kind
        if self.state == "walk":
            name = f"{k}_walk_{int(self.t * 7) % 2}"
        elif k == "cat":
            name = "cat_sit"
        else:
            name = "dog_sniff" if self.state == "sniff" and int(self.t * 2) % 2 else "dog_idle"
        wx, wy = self._place()
        hop = round(abs(math.sin(self.happy * 9)) * 3) if self.happy else 0
        batch.sprite(atlas[name], round(wx), round(wy) - hop, flip_x=self.facing_left)


KINDS = {
    "chicken": lambda x, y, r, s: Chicken(x, y, r, s),
    "butterfly": lambda x, y, r, s: Butterfly(x, y, r, s),
    "bird": lambda x, y, r, s: Bird(x, y, r, s),
    "duck": lambda x, y, r, s: Duck(x, y, r, s),
    "goat": lambda x, y, r, s: Goat(x, y, r, s),
    "cat": lambda x, y, r, s: Pet(x, y, r, s, "cat"),
    "dog": lambda x, y, r, s: Pet(x, y, r, s, "dog"),
}
FLOATING = {"duck"}                 # spawn on water instead of on land
AIRBORNE = {"butterfly"}            # may hover over anything


def make(kind, gx, gy, radius, seed):
    return KINDS.get(kind, KINDS["chicken"])(gx, gy, radius, seed)

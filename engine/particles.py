import math
import random


class Particles:
    """Tiny pixel particles (dirt puffs, water drops, harvest sparkles) in world space."""

    def __init__(self, seed=7):
        self._rng = random.Random(seed)
        self.items = []     # [x, y, vx, vy, life, max_life, (r, g, b), size]
        self.puffs = []     # smoke: [x, y, age, life, drift]

    def puff(self, x, y, life=2.6):
        self.puffs.append([x, y, 0.0, life * self._rng.uniform(0.8, 1.2), self._rng.uniform(2.0, 7.0)])

    def burst(self, x, y, color, n=8, speed=26.0, life=0.5, up=22.0, size=2):
        for _ in range(n):
            ang = self._rng.uniform(0, math.tau)
            sp = self._rng.uniform(0.3, 1.0) * speed
            self.items.append([x, y, math.cos(ang) * sp, math.sin(ang) * sp * 0.5 - up,
                               life * self._rng.uniform(0.7, 1.2), life, color, size])

    def update(self, dt, gravity=90.0):
        for p in self.items:
            p[4] -= dt
            p[2] *= 1 - min(1.0, dt * 2)
            p[3] += gravity * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
        self.items = [p for p in self.items if p[4] > 0]
        for s in self.puffs:
            s[2] += dt
            s[1] -= 9.0 * dt
            s[0] += s[4] * dt
        self.puffs = [s for s in self.puffs if s[2] < s[3]]

    def draw(self, batch):
        for x, y, _vx, _vy, life, max_life, (r, g, b), size in self.items:
            batch.rect(round(x), round(y), size, size, (r, g, b, min(1.0, life / max_life * 1.5)))
        for x, y, age, life, _drift in self.puffs:
            k = age / life
            size = 2 + int(k * 4)
            batch.rect(round(x) - size // 2, round(y) - size // 2, size, size, (0.93, 0.93, 0.95, 0.42 * (1.0 - k)))

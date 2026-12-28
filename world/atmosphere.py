"""Sky and air: weather, drifting cloud shadows, warm lights at night, fireflies, and seasonal particles.

Pure presentation plus one gameplay fact (`raining`). The weather of a day is a function of
(world seed, day, season, story act), so it never needs saving.
"""
from __future__ import annotations

import math
import random

from engine.batch import MAT_EMISSIVE
from ui.anim import clamp01

WEATHER_NAMES = {"clear": "Cerah", "rain": "Hujan", "wind": "Berangin", "fog": "Berkabut", "snow": "Salju"}
# season -> (rain, wind, fog) chance; the rest is clear
ODDS = {"Semi": (0.28, 0.10, 0.14), "Panas": (0.12, 0.16, 0.04), "Gugur": (0.24, 0.26, 0.14), "Dingin": (0.30, 0.10, 0.18)}
SEASON_TINT = {"Semi": (1.0, 1.0, 1.0), "Panas": (1.03, 1.0, 0.94), "Gugur": (1.05, 0.95, 0.85), "Dingin": (0.90, 0.95, 1.05)}
# How each season reads through the lighting (see environment()):
#   leaf: colour green leaves drift toward + how far; ground: tints of the two kinds of ground patches;
#   snow: how much snow lies on the ground and caps trees and roofs;
#   sun: elevation offset (deg), colour, strength; sss: leaf glow multiplier; mist: extra morning fog; fog colour.
SEASON_LOOK = {
    "Semi":   {"leaf": (0.55, 0.88, 0.42, 0.18), "ground": ((0.90, 0.95, 1.02), (1.05, 1.07, 0.92)), "snow": 0.0,
               "sun": (0, (1.0, 0.97, 0.92), 1.0), "sss": 1.1, "mist": 0.25, "fog_color": (0.92, 0.87, 0.91)},
    "Panas":  {"leaf": (0.50, 0.66, 0.20, 0.15), "ground": ((0.94, 0.96, 0.98), (1.12, 1.04, 0.80)), "snow": 0.0,
               "sun": (8, (1.0, 0.95, 0.82), 1.15), "sss": 1.0, "mist": 0.05, "fog_color": (0.95, 0.91, 0.82)},
    "Gugur":  {"leaf": (0.98, 0.52, 0.14, 0.70), "ground": ((0.97, 0.95, 0.94), (1.08, 1.00, 0.84)), "snow": 0.0,
               "sun": (-10, (1.0, 0.86, 0.68), 1.0), "sss": 1.5, "mist": 0.30, "fog_color": (0.93, 0.85, 0.76)},
    "Dingin": {"leaf": (0.60, 0.64, 0.56, 0.50), "ground": ((0.96, 0.98, 1.02), (1.08, 1.10, 1.12)), "snow": 0.7,
               "sun": (-14, (0.90, 0.94, 1.0), 0.85), "sss": 0.4, "mist": 0.35, "fog_color": (0.88, 0.91, 0.97)},
}
WRAP_W, WRAP_H = 760, 460         # cloud shadows and fireflies repeat every this many world pixels


def repeats(x, y, bounds, pad):
    """Every copy of a drifting thing at (x, y) that is inside the view, however far it is zoomed out."""
    left, right, top, bottom = bounds
    wy = top - pad + (y - top + pad) % WRAP_H
    while wy < bottom + pad:
        wx = left - pad + (x - left + pad) % WRAP_W
        while wx < right + pad:
            yield round(wx), round(wy)
            wx += WRAP_W
        wy += WRAP_H


def weather_for(seed, day, season, act) -> str:
    if day <= 1 or act == 5:
        return "clear"
    if act == 0:
        return "fog"                                   # the valley is still asleep
    if act == 3:
        return "clear"                                 # the long drought: not a drop
    rng = random.Random((seed * 31 + day * 7919) & 0xFFFFFFFF)
    r = rng.random()
    rain, wind, fog = ODDS.get(season, ODDS["Semi"])
    if r < rain:
        return "snow" if season == "Dingin" else "rain"
    if r < rain + wind:
        return "wind"
    if r < rain + wind + fog:
        return "fog"
    return "clear"


class Atmosphere:
    def __init__(self, atlas, seed=1):
        self.atlas = atlas
        self.rng = random.Random(seed)
        self.t = 0.0
        self.weather = "clear"
        self.season = "Semi"
        self.act = 0
        self.night = 0.0
        self.minutes = 360.0
        self.lights = []            # [(wx, wy, size)] world points that glow at night
        self.fireflies = 0.0        # 0..1, set by the scene (forests and waterfalls at night)
        self.clouds = [[self.rng.uniform(0, WRAP_W), self.rng.uniform(0, WRAP_H), i % 3, self.rng.uniform(5, 9)]
                       for i in range(7)]
        self.flies = [[self.rng.uniform(0, WRAP_W), self.rng.uniform(0, WRAP_H), self.rng.uniform(0, 6.28),
                       self.rng.uniform(0.6, 1.4)] for _ in range(26)]
        self.motes = [[self.rng.random(), self.rng.random(), self.rng.uniform(0, 6.28), self.rng.uniform(0.7, 1.3)]
                      for _ in range(180)]

    # -- state --------------------------------------------------------------------------------
    def set_day(self, seed, day, season, act):
        self.season, self.act = season, act
        self.weather = weather_for(seed, day, season, act)
        return self.weather

    @property
    def raining(self) -> bool:
        return self.weather == "rain"

    @property
    def drought(self) -> bool:
        return self.act == 3

    def tint(self, base):
        """Combine the time-of-day tint with season and weather."""
        s = SEASON_TINT.get(self.season, (1, 1, 1))
        w = {"rain": (0.80, 0.86, 0.96), "fog": (0.95, 0.96, 0.98), "snow": (0.92, 0.95, 1.0)}.get(self.weather, (1, 1, 1))
        d = (1.04, 0.93, 0.70) if self.drought else (1, 1, 1)
        return tuple(base[i] * s[i] * w[i] * d[i] for i in range(3)) + (1.0,)

    def environment(self):
        """Lighting for the renderer's post chain (Renderer.env): sun path, shadows, foliage glow, fog."""
        m = self.minutes
        look = SEASON_LOOK.get(self.season, SEASON_LOOK["Semi"])
        elev_off, sun_tint, sun_power = look["sun"]
        day = clamp01((m - 6 * 60) / (12 * 60))                 # 06:00 sunrise .. 18:00 sunset
        up = math.sin(math.pi * day)
        elev = math.radians(max(8.0, 14 + 50 * up + elev_off))   # winter sun stays low, summer sun climbs high
        # The sun crosses the sky behind the valley, so shadows fall toward the viewer (left in the evening).
        hx, hy = -math.cos(math.pi * day), -0.65
        n = math.hypot(hx, hy)
        sun_dir = (hx / n * math.cos(elev), hy / n * math.cos(elev), math.sin(elev))
        cloudy = {"rain": 0.25, "snow": 0.4, "fog": 0.45}.get(self.weather, 1.0)
        sun = (1.0 - self.night) * cloudy * sun_power
        warm = 1.0 - up
        sun_color = tuple(c * t for c, t in zip((1.0, 0.96 - 0.34 * warm, 0.88 - 0.55 * warm), sun_tint))
        if self.weather == "fog":
            fog = 0.9 if self.act == 0 else 0.25 + 0.65 * clamp01((11.5 * 60 - m) / 150.0)
        else:
            fog = max(0.04, (0.2 + look["mist"]) * clamp01((9 * 60 - m) / 120.0), 0.12 * self.night,
                      0.3 if self.weather in ("rain", "snow") else 0.0)
        wind = 2.4 if self.weather == "wind" else 1.0
        snow = 1.0 if self.weather == "snow" else look["snow"]
        return {"sun_dir": sun_dir, "sun_color": sun_color, "sun": sun, "shadow": min(0.6 * sun, 0.7),
                "soft": 0.06 + 0.18 * (1.0 - cloudy), "sss": sun * (0.25 + 0.55 * warm) * look["sss"],
                "fog": (fog, 30.0, 0.6 * wind, 0.25 * wind), "fog_color": look["fog_color"], "time": self.t,
                "leaf": look["leaf"], "ground": look["ground"], "snow": snow}

    def update(self, dt, minutes):
        self.t += dt
        self.minutes = minutes
        self.night = clamp01((minutes - 18.2 * 60) / 100.0)
        wind = 2.4 if self.weather == "wind" else 1.0
        for c in self.clouds:
            c[0] = (c[0] + c[3] * wind * dt) % WRAP_W
            c[1] = (c[1] + c[3] * 0.35 * wind * dt) % WRAP_H
        for f in self.flies:
            f[2] += dt * f[3]
            f[0] = (f[0] + math.cos(f[2] * 0.7) * 9 * dt) % WRAP_W
            f[1] = (f[1] + math.sin(f[2] * 0.9) * 6 * dt) % WRAP_H

    # -- world space ----------------------------------------------------------------------------
    def draw_world(self, gfx, camera, tint, bounds):
        batch, atlas = gfx.batch, self.atlas
        left, right, top, bottom = bounds
        strength = {"clear": 1.0, "wind": 1.0, "fog": 0.5}.get(self.weather, 0.0) * (1.0 - 0.7 * self.night)
        if strength > 0.02:
            for x, y, variant, _speed in self.clouds:                 # drifting cloud shadows
                region = atlas[f"cloud_{variant}"]
                for wx, wy in repeats(x, y, bounds, max(region.w, region.h)):
                    batch.sprite(region, wx, wy, color=(0.04, 0.08, 0.16, 0.17 * strength), flat=True)
        if self.night <= 0.01 and self.act != 5:
            return
        saved, gfx.lights = gfx.lights, []
        gfx.view_world(camera, (1.0, 1.0, 1.0, 1.0))                  # halos ignore the night tint
        gfx.lights = saved
        glow = atlas["glow"]
        n = max(self.night, 0.0)
        for i, (wx, wy, size) in enumerate(self.lights):
            if not (left - 80 < wx < right + 80 and top - 80 < wy < bottom + 80):
                continue
            flick = 0.9 + 0.1 * math.sin(self.t * 5.0 + i * 1.7)
            batch.sprite(glow, round(wx), round(wy), color=(1.0, 0.80, 0.42, 0.50 * n * flick), scale=size, mat=MAT_EMISSIVE)
            batch.sprite(glow, round(wx), round(wy), color=(1.0, 0.93, 0.66, 0.55 * n * flick), scale=size * 0.42,
                         mat=MAT_EMISSIVE)
        if self.fireflies > 0.01 and n > 0.2:
            for x, y, phase, _s in self.flies:
                a = (0.5 + 0.5 * math.sin(phase * 2.3)) * n * self.fireflies
                if a > 0.08:
                    for wx, wy in repeats(x, y, bounds, 20):
                        batch.sprite(glow, wx, wy, color=(0.78, 1.0, 0.45, 0.35 * a), scale=0.22, mat=MAT_EMISSIVE)
                        batch.quad(atlas.white, wx, wy, 1, 1, (0.92, 1.0, 0.62, a), mat=MAT_EMISSIVE)

    # -- screen space (virtual UI pixels) -------------------------------------------------------
    def _mode(self):
        if self.weather in ("rain", "snow"):
            return self.weather
        if self.drought:
            return "dust"
        if self.act == 5:
            return "confetti"
        return {"Semi": "petal", "Panas": "pollen", "Gugur": "leaf", "Dingin": "flake"}.get(self.season, "petal")

    def draw_screen(self, gfx):
        batch = gfx.batch
        w, h = gfx.ui_size
        t, mode = self.t, self._mode()
        if self.weather == "rain":
            batch.rect(0, 0, w, h, (0.10, 0.14, 0.24, 0.16))
        if self.weather == "snow":
            batch.rect(0, 0, w, h, (0.92, 0.95, 1.0, 0.07))          # soft white-out, not rain's grey
        if self.drought:
            batch.rect(0, 0, w, h, (0.96, 0.74, 0.32, 0.09 + 0.02 * math.sin(t * 0.7)))
        wind = 2.6 if self.weather == "wind" else 1.0
        count = {"rain": 90, "snow": 170, "flake": 75, "petal": 16, "leaf": 22, "pollen": 10, "dust": 26, "confetti": 40}[mode]
        if self.weather == "wind":
            count = min(len(self.motes), count + 18)
        night_dim = 1.0 - 0.45 * self.night
        for i, (px, py, phase, sp) in enumerate(self.motes[:count]):
            if mode == "rain":
                y = (py * h + t * 880 * sp) % (h + 40) - 20
                x = (px * (w + 300) - (t * 240 * sp)) % (w + 300) - 150
                batch.rect(x, y, 2, 16, (0.72, 0.84, 0.98, 0.42))
                batch.rect(x - 2, y + 16, 2, 8, (0.72, 0.84, 0.98, 0.26))
                continue
            if mode in ("snow", "flake"):
                # Three depths: far flakes are small, slow and faint; near ones big, faster, swaying wider.
                layer = i % 3
                heavy = 1.35 if mode == "snow" else 1.0
                y = (py * h + t * (20, 32, 50)[layer] * sp * heavy) % (h + 20) - 10
                sway = math.sin(t * (0.5 + 0.3 * layer) + phase) * (8 + 12 * layer)
                x = (px * w + sway + t * (6 + 6 * layer) * wind * heavy) % (w + 20) - 10
                a = (0.45, 0.7, 0.95)[layer] * night_dim
                if layer == 2:                                         # near flake: a small pixel-art cross
                    batch.rect(x + 2, y, 2, 6, (1.0, 1.0, 1.0, a))
                    batch.rect(x, y + 2, 6, 2, (1.0, 1.0, 1.0, a))
                else:
                    size = 2 * (layer + 1)
                    batch.rect(x, y, size, size, (1.0, 1.0, 1.0, a))
                continue
            if mode == "dust":
                y = h - ((py * h + t * 16 * sp) % (h + 20))
                x = (px * w + math.sin(t * 0.5 + phase) * 30 + t * 22) % (w + 20) - 10
                batch.rect(x, y, 3, 3, (0.93, 0.80, 0.50, 0.34))
                continue
            fall = {"petal": 34, "leaf": 52, "pollen": 10, "confetti": 70}[mode] * sp
            y = (py * h + t * fall) % (h + 30) - 15
            x = (px * w + math.sin(t * 1.3 * sp + phase) * 38 + t * 30 * wind) % (w + 30) - 15
            flip = abs(math.sin(t * 2.6 * sp + phase))
            if mode == "petal":
                col = (1.0, 0.76, 0.84) if i % 2 else (1.0, 0.90, 0.93)
                batch.rect(x, y, 6, 2 + 3 * flip, (*col, 0.80 * night_dim))
            elif mode == "leaf":
                col = ((0.90, 0.52, 0.20), (0.82, 0.36, 0.16), (0.93, 0.72, 0.26))[i % 3]
                batch.rect(x, y, 7, 2 + 4 * flip, (*col, 0.85 * night_dim))
            elif mode == "pollen":
                batch.rect(x, y, 3, 3, (1.0, 0.96, 0.66, 0.5 * night_dim))
            else:
                col = ((1.0, 0.82, 0.30), (0.95, 0.42, 0.40), (0.50, 0.82, 0.95), (0.62, 0.90, 0.50))[i % 4]
                batch.rect(x, y, 6, 2 + 5 * flip, (*col, 0.9))

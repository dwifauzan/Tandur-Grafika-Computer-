"""Tiny animation toolkit for UI: easing curves, springs, and a rolling number counter."""
from __future__ import annotations

import math


def clamp01(t):
    return max(0.0, min(1.0, t))


def ease_out_cubic(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in_cubic(t):
    return clamp01(t) ** 3


def ease_out_back(t, s=1.70158):
    t = clamp01(t) - 1
    return 1 + t * t * ((s + 1) * t + s)


def ease_in_out(t):
    t = clamp01(t)
    return 3 * t * t - 2 * t * t * t


class Spring:
    """Critically-ish damped spring: .value chases .target and overshoots a little."""

    def __init__(self, value=0.0, stiffness=260.0, damping=19.0):
        self.value, self.target, self.vel = float(value), float(value), 0.0
        self.k, self.d = stiffness, damping

    def update(self, dt):
        # sub-step for stability at any frame time
        steps = max(1, int(dt / 0.008) + 1)
        h = dt / steps
        for _ in range(steps):
            self.vel += ((self.target - self.value) * self.k - self.vel * self.d) * h
            self.value += self.vel * h
        return self.value

    def kick(self, impulse):
        self.vel += impulse

    def snap(self, value):
        self.value = self.target = float(value)
        self.vel = 0.0


class Counter:
    """A number that rolls toward its target like an odometer and 'pops' when it changes."""

    def __init__(self, value=0):
        self.shown = float(value)
        self.target = int(value)
        self.pop = Spring(0.0, stiffness=300, damping=14)
        self.delta = 0          # last change (for the floating '+64')
        self.delta_age = 99.0

    def set(self, value):
        value = int(value)
        if value != self.target:
            self.delta = value - self.target
            self.delta_age = 0.0
            self.pop.kick(14 if value > self.target else -8)
            self.target = value

    def update(self, dt):
        diff = self.target - self.shown
        self.shown += diff * min(1.0, dt * 7) if abs(diff) > 0.5 else diff
        self.pop.update(dt)
        self.delta_age += dt

    @property
    def text(self):
        return str(int(round(self.shown)))


def wobble(t, freq=2.0, amp=1.0):
    return math.sin(t * freq * math.tau) * amp

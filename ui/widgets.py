"""Reusable interactive widgets: tooltip and a keyboard + mouse button stack."""
from __future__ import annotations

import math

from ui import theme
from ui.anim import Spring


def draw_tooltip(batch, font, mx, my, ui_w, ui_h, title, body=None, color=None):
    """Parchment tooltip next to the cursor (clamped on screen)."""
    lines = font.wrap(body, theme.SMALL, 270) if body else []
    tw = max([font.measure(title, theme.UI)] + [font.measure(l, theme.SMALL) for l in lines])
    w = tw + 2 * 18 + 16
    h = 18 * 2 + 12 + 24 + (len(lines) * (font.line_height(theme.SMALL) + 2) + 6 if lines else 0)
    x, y = mx + 26, my + 30
    if x + w > ui_w - 8:
        x = mx - w - 12
    if y + h > ui_h - 8:
        y = my - h - 8
    theme.panel(batch, x, y, w, h, kind="paper")
    theme.ink(font, batch, title, x + 26, y + 20, theme.UI, color or theme.INK)
    ty = y + 20 + 30
    for line in lines:
        theme.ink(font, batch, line, x + 26, ty, theme.SMALL, theme.INK_DIM)
        ty += font.line_height(theme.SMALL) + 2


class ButtonStack:
    """Vertical list of wooden buttons. Mouse hover/click and W/S/Enter both work."""

    def __init__(self, labels, width=340, height=62, gap=14):
        self.labels = list(labels)
        self.w, self.h, self.gap = width, height, gap
        self.sel = 0
        self.rects: list[tuple] = []
        self.lift = [Spring(0.0, 320, 20) for _ in self.labels]
        self.pop = [Spring(0.0, 220, 16) for _ in self.labels]
        self._last_mouse = None
        self.t = 0.0

    def place(self, cx, top):
        self.rects = [(cx - self.w / 2, top + i * (self.h + self.gap), self.w, self.h) for i in range(len(self.labels))]

    @property
    def total_height(self):
        return len(self.labels) * self.h + (len(self.labels) - 1) * self.gap

    def intro(self, delay=0.07):
        """Make the buttons spring in one after another."""
        for i, s in enumerate(self.pop):
            s.snap(-1.0 - i * delay * 8)

    def update(self, game, dt):
        """Returns the index that was activated this step, else None."""
        inp = game.input
        self.t += dt
        n = len(self.labels)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
        mx, my = game.mouse_ui()
        hovered = None
        for i, (x, y, w, h) in enumerate(self.rects):
            if x <= mx <= x + w and y <= my <= y + h:
                hovered = i
        if hovered is not None and (mx, my) != self._last_mouse:
            self.sel = hovered
        self._last_mouse = (mx, my)
        for i in range(n):
            self.lift[i].target = -5.0 if i == self.sel else 0.0
            self.pop[i].target = 0.0
            self.lift[i].update(dt)
            self.pop[i].update(dt)
        if inp.clicked and hovered is not None:
            self.sel = hovered
            self.lift[hovered].kick(60)
            game.sfx.play("click")
            return hovered
        if inp.pressed("confirm"):
            self.lift[self.sel].kick(60)
            game.sfx.play("click")
            return self.sel
        return None

    def draw(self, game, batch, font, alpha=1.0):
        mx, my = game.mouse_ui()
        for i, (x, y, w, h) in enumerate(self.rects):
            slide = max(0.0, -self.pop[i].value) * 40
            a = alpha * max(0.0, min(1.0, 1 + self.pop[i].value * 0.9))
            yy = y + self.lift[i].value
            sel = i == self.sel
            hot = sel and game.input.mouse_down and x <= mx <= x + w and y <= my <= y + h
            theme.button(batch, x - slide, yy, w, h, "down" if hot else "hover" if sel else "normal", a)
            if sel:
                theme.frame(batch, x - slide, yy, w, h, theme.GOLD, a * (0.75 + 0.25 * math.sin(self.t * 6)))
            theme.text_centered(font, batch, self.labels[i], x + w / 2 - slide, yy + h / 2 - 15 + (3 if hot else 0), theme.UI,
                                theme.GOLD if sel else theme.CREAM, a)

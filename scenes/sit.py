"""Duduk sejenak: a quiet moment on a bench. The HUD fades, black bars slide in, time flows faster,
and one line of the character's thoughts appears. Any key stands back up."""
from __future__ import annotations

import random

from core.clock import DAY_END
from core.scene import Scene
from ui import theme
from ui.anim import clamp01, ease_out_cubic

TIME_SPEED = 8.0            # in-game time runs this many times faster while sitting
BAR = 78                    # letterbox height (virtual UI px)


class SitScene(Scene):
    transparent = True

    def __init__(self, play, target):
        super().__init__()
        self.play = play
        self.target = target
        self.t = 0.0
        self.closing = False
        self.ct = 0.0

    def on_enter(self):
        p = self.play
        p.cinematic = True
        self.old_pose = (p.player.gx, p.player.gy, p.player.lift, p.player.facing)
        if self.target.id.startswith("bench"):
            p.player.gx, p.player.gy = self.target.gx, self.target.gy
            p.player.lift = p.map.lift_at(self.target.gx, self.target.gy)
            p.player.facing = "down"
        p.player.moving = False
        p.player.action_t = 0.0
        p.player.action_icon = None
        p.player.sitting = True
        rng = random.Random(int(self.game.clock.day * 977 + self.game.clock.minutes))
        self.thought = p.story.thought(self.game.clock.minutes, rng)
        self.lines = self.game.font.wrap(self.thought, theme.UI, 860)

    def on_exit(self):
        self.play.cinematic = False
        player = self.play.player
        player.gx, player.gy, player.lift, player.facing = self.old_pose
        player.sitting = False

    def update(self, dt):
        g, inp, p = self.game, self.game.input, self.play
        self.t += dt
        p.time += dt
        p.atmo.update(dt, g.clock.minutes)
        p.particles.update(dt)
        p.camera.follow(*p.player.world_position, 3.0, dt)
        if g.clock.minutes < DAY_END - 40:                 # never doze off into a forced midnight sleep
            g.clock.update(dt * TIME_SPEED)
        if self.closing:
            self.ct += dt
            if self.ct > 0.45:
                g.scenes.pop()
            return
        if self.t > 1.0 and any(inp.pressed(a) for a in ("cancel", "interact", "confirm", "left", "right", "up", "down")):
            self.closing = True

    def draw(self, gfx):
        g = self.game
        batch, font = gfx.batch, g.font
        gfx.view_ui()
        w, h = gfx.ui_size
        k = ease_out_cubic(clamp01(self.t / 0.8)) * (1.0 - ease_out_cubic(clamp01(self.ct / 0.45)))
        batch.rect(0, 0, w, BAR * k, (0.02, 0.02, 0.03, 1))
        batch.rect(0, h - BAR * k, w, BAR * k, (0.02, 0.02, 0.03, 1))
        a = clamp01((self.t - 1.2) / 1.2) * (1.0 - clamp01(self.ct / 0.3))
        y = h - BAR - 30 - len(self.lines) * 34
        for i, line in enumerate(self.lines):
            theme.text_centered(font, batch, line, w / 2, y + i * 34, theme.UI, theme.CREAM, a)
        clock = g.clock
        theme.text_centered(font, batch, clock.clock_label, w / 2, 22 * k + 6, theme.SMALL + 4, theme.GOLD, a * 0.9)
        theme.text_centered(font, batch, "E / Esc: berdiri", w / 2, h - BAR * k + 26, theme.SMALL + 2, theme.DIM, a * 0.8)

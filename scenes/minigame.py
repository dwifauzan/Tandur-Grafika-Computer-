"""MinigameScene: the harvest minigame overlay (turnip pull, carrot rhythm, tomato pick) + result card.

All rules live in minigames/logic.py; this file only reads input, draws, and reports the result.
"""
from __future__ import annotations

import math

from minigames.logic import CarrotRhythm, MiniInput, TomatoPick, TurnipPull, create
from scenes.pause import _Overlay
from ui import theme
from ui.anim import Spring, clamp01, ease_out_back
from ui.nine import nine

PW, PH = 820, 500
START_DELAY = 0.55                      # input ignored briefly so the click that opened it is not reused
SOIL, SOIL_HI = (0.36, 0.24, 0.14), (0.47, 0.32, 0.19)


class MinigameScene(_Overlay):
    def __init__(self, play, crop, tiles, block, on_done):
        super().__init__()
        self.play, self.crop, self.tiles, self.block, self.on_done = play, crop, tiles, block, on_done

    # -- lifecycle -----------------------------------------------------------------------------
    def on_enter(self):
        self._open()
        self.game_logic = create(self.crop, self.block, seed=hash((self.crop, self.play.time)) & 0xFFFF)
        self.phase = "play"
        self.rt = 0.0                   # time spent in the result phase
        self.new_facts = []
        self.stars = [Spring(0.0, 320, 12) for _ in range(3)]
        self.sel = 0
        self._last_cursor = self.game.input.cursor
        self._mouse_t = -9.0
        self.flash = None               # (text, color, age)
        self.fx = []                    # tomato feedback [x, y, text, color, age]
        self._shake = 0.0

    def _close(self, deliver):
        if self.closing:
            return
        self.closing, self.t = True, 0.0
        if deliver:
            self.on_done(self.game_logic.result)

    # -- update ----------------------------------------------------------------------------------
    def update(self, dt):
        g, inp = self.game, self.game.input
        self._tick(dt)
        if self.closing:
            if self.t > 0.28:
                g.scenes.pop()
            return
        if inp.pressed("cancel"):
            self._close(False)
            return
        gl = self.game_logic
        if self.flash:
            self.flash = (*self.flash[:2], self.flash[2] + dt)
            if self.flash[2] > 0.9:
                self.flash = None
        for f in self.fx:
            f[4] += dt
        self.fx = [f for f in self.fx if f[4] < 0.9]

        if self.phase == "play":
            if self.t < START_DELAY:
                return
            self._drive(dt)
            if gl.done:
                self.phase, self.rt = "result", 0.0
                self.new_facts = self.play.journal.unlock(gl.result.facts)
        else:
            self.rt += dt
            for i, sp in enumerate(self.stars):
                sp.target = 1.0 if (i < gl.result.stars and self.rt > 0.25 + 0.28 * i) else 0.0
                sp.update(dt)
            if self.rt > 0.9 and (inp.pressed("confirm") or inp.pressed("use") or inp.clicked):
                self._close(True)

    def _drive(self, dt):
        g, inp, gl = self.game, self.game.input, self.game_logic
        mx, my = g.mouse_ui()
        if inp.cursor != self._last_cursor:
            self._last_cursor, self._mouse_t = inp.cursor, self.t
        press = inp.pressed("use") or inp.clicked
        if isinstance(gl, TurnipPull):
            steer = int(inp.held("right")) - int(inp.held("left"))
            if steer == 0 and inp.cursor_seen and self.t - self._mouse_t < 1.0:
                steer = max(-1.0, min(1.0, (mx - self.game.gfx.ui_size[0] / 2) / 180))
            was = gl.snaps
            gl.update(dt, MiniInput(pull=inp.held("use") or inp.mouse_down, steer=steer))
            if gl.snaps > was:
                self._shake = 0.35
                g.sfx.play("miss")
                self.flash = ("Krek! Akar tegang", theme.BERRY, 0.0)
        elif isinstance(gl, CarrotRhythm):
            before = len(gl.results)
            if press:
                gl.press()
            gl.update(dt)
            if len(gl.results) > before:
                kind = gl.results[-1]
                g.sfx.play("miss" if kind == "miss" else "plant")
                self.flash = ({"perfect": "Pas!", "good": "Bagus", "miss": "Meleset"}[kind],
                              {"perfect": theme.GOLD, "good": theme.LEAF, "miss": theme.BERRY}[kind], 0.0)
        elif isinstance(gl, TomatoPick):
            cols = self._tomato_cols()
            n = len(gl.kinds)
            if inp.pressed("left"):
                self.sel = (self.sel - 1) % n
            if inp.pressed("right"):
                self.sel = (self.sel + 1) % n
            if inp.pressed("up"):
                self.sel = (self.sel - cols) % n
            if inp.pressed("down"):
                self.sel = (self.sel + cols) % n
            hover = self._tomato_at(mx, my)
            if hover is not None and self.t - self._mouse_t < 0.5:
                self.sel = hover
            target = None
            if inp.clicked and hover is not None:
                target = hover
            elif inp.pressed("use") or inp.pressed("interact"):
                target = self.sel
            if target is not None:
                before = gl.last
                gl.pick(target)
                if gl.last != before and gl.last:
                    kind, i = gl.last
                    g.sfx.play("plant" if kind == "good" else "miss")
                    x, y = self._tomato_pos(i)
                    self.fx.append([x, y, "+1" if kind == "good" else "Belum matang!",
                                    theme.LEAF if kind == "good" else theme.BERRY, 0.0])
            gl.update(dt)
        self._shake = max(0.0, self._shake - dt)

    # -- geometry ------------------------------------------------------------------------------
    def _panel(self):
        w, h = self.game.gfx.ui_size
        return (w - PW) / 2, (h - PH) / 2 + self.drop.value * 420

    def _tomato_cols(self):
        return 5 if len(self.game_logic.kinds) > 8 else 4

    def _tomato_pos(self, i):
        px, py = self._panel()
        cols = self._tomato_cols()
        cw = (PW - 120) / cols
        return px + 60 + (i % cols + 0.5) * cw, py + 190 + (i // cols) * 130

    def _tomato_at(self, mx, my):
        for i in range(len(self.game_logic.kinds)):
            x, y = self._tomato_pos(i)
            if abs(mx - x) <= 44 and abs(my - y) <= 48:
                return i
        return None

    # -- draw ------------------------------------------------------------------------------------
    def draw(self, gfx):
        g, gl = self.game, self.game_logic
        batch, font, atlas = gfx.batch, g.font, g.atlas
        gfx.view_ui()
        w, h = gfx.ui_size
        dim = 0.55 * (min(1.0, self.t / 0.2) if not self.closing else max(0.0, 1 - self.t / 0.25))
        batch.rect(0, 0, w, h, (0.03, 0.02, 0.05, dim))
        px, py = self._panel()
        theme.panel(batch, px, py, PW, PH, kind="paper")
        tag = "  (blok 2x2)" if self.block else ""
        theme.ink(font, batch, gl.title + tag, px + 48, py + 34, theme.BODY, theme.INK)
        if self.phase == "play":
            for i, line in enumerate(font.wrap(gl.hint, theme.SMALL + 0, PW - 110)):
                theme.ink(font, batch, line, px + 48, py + 78 + i * 20, theme.SMALL, theme.INK_DIM)
            batch.rect(px + 48, py + 122, PW - 96, 3, (*theme.INK_DIM, 0.45))
            if isinstance(gl, TurnipPull):
                self._draw_turnip(batch, font, atlas, px, py, gl)
            elif isinstance(gl, CarrotRhythm):
                self._draw_carrot(batch, font, atlas, px, py, gl)
            else:
                self._draw_tomato(batch, font, atlas, px, py, gl)
            if self.t < START_DELAY:
                a = 1 - self.t / START_DELAY
                theme.text_centered(font, batch, "Siap...", px + PW / 2, py + 250, theme.TITLE, theme.CREAM, a)
            if self.flash:
                text, color, age = self.flash
                theme.text_centered(font, batch, text, px + PW / 2, py + 130 - ease_out_back(age / 0.2) * 6, theme.UI, color,
                                    clamp01((0.9 - age) / 0.3))
        else:
            self._draw_result(batch, font, atlas, px, py, gl)
        theme.ink(font, batch, "Esc: batal", px + PW - 48 - font.measure("Esc: batal", theme.SMALL), py + PH - 40,
                  theme.SMALL, theme.INK_DIM)

    # -- shared bits --
    def _crop_scene(self, batch, atlas, px, py, rise, shake=0.0):
        cx, ground = px + 190, py + 360
        sprite = atlas[f"crop_{self.crop}_3"]
        batch.sprite(sprite, cx + shake, ground + 6 - rise, scale=6)
        batch.rect(px + 70, ground, 240, 70, (*SOIL, 1))
        batch.rect(px + 70, ground, 240, 6, (*SOIL_HI, 1))
        for k in range(14):                                    # soil specks
            batch.rect(px + 84 + (k * 53) % 214, ground + 14 + (k * 31) % 46, 6, 6, (0.28, 0.18, 0.1, 1))

    def _bar(self, batch, x, y, w, h):
        batch.rect(x - 4, y - 4, w + 8, h + 8, (*theme.OUTLINE, 1))

    # -- turnip --
    def _draw_turnip(self, batch, font, atlas, px, py, gl):
        shake = math.sin(self.t * 70) * (3 if gl.pulling else 0) * (1 + self._shake * 3)
        self._crop_scene(batch, atlas, px, py, gl.progress * 78, shake)
        gx, gw, gy, gh = px + 340, 440, py + 190, 46
        self._bar(batch, gx, gy, gw, gh)
        batch.rect(gx, gy, gw, gh, (0.85, 0.35, 0.28, 1))                       # red: strains the root
        yel = 0.82
        batch.rect(gx + gw * (1 - yel) / 2, gy, gw * yel, gh, (0.95, 0.78, 0.30, 1))
        zw = gw * gl.zone
        batch.rect(gx + gw / 2 - zw / 2, gy, zw, gh, (0.45, 0.78, 0.36, 1))      # green: safe
        nx = gx + (gl.needle + 1) / 2 * gw
        batch.rect(nx - 6, gy - 12, 12, gh + 24, (*theme.OUTLINE, 1))
        batch.rect(nx - 3, gy - 9, 6, gh + 18, (1.0, 0.97, 0.88, 1))
        theme.ink(font, batch, "Tegangan akar", gx, gy - 34, theme.SMALL + 8, theme.INK)
        # progress tube
        ty = py + 300
        theme.ink(font, batch, "Terangkat", gx, ty - 30, theme.SMALL + 8, theme.INK)
        nine(batch, "ui_barframe", gx, ty, gw, 48)
        fw = (gw - 24) * clamp01(gl.progress)
        batch.rect(gx + 12, ty + 12, fw, 24, (0.50, 0.80, 0.38, 1))
        batch.rect(gx + 12, ty + 12, fw, 6, (0.72, 0.92, 0.55, 1))
        col = theme.LEAF if gl.pulling else theme.INK_DIM
        theme.ink(font, batch, "TARIK!" if gl.pulling else "tahan Spasi / klik", gx, ty + 62, theme.UI, col)

    # -- carrot --
    def _draw_carrot(self, batch, font, atlas, px, py, gl):
        hits = sum(1 for r in gl.results if r != "miss")
        self._crop_scene(batch, atlas, px, py, hits * 26)
        gx, gw, gy, gh = px + 340, 440, py + 200, 50
        self._bar(batch, gx, gy, gw, gh)
        batch.rect(gx, gy, gw, gh, (0.78, 0.45, 0.30, 1))
        batch.rect(gx + gw * (0.5 - gl.good), gy, gw * gl.good * 2, gh, (0.95, 0.78, 0.30, 1))
        batch.rect(gx + gw * (0.5 - gl.perfect), gy, gw * gl.perfect * 2, gh, (0.45, 0.78, 0.36, 1))
        mx = gx + gl.marker * gw
        batch.rect(mx - 7, gy - 12, 14, gh + 24, (*theme.OUTLINE, 1))
        batch.rect(mx - 4, gy - 9, 8, gh + 18, (1.0, 0.97, 0.88, 1))
        theme.ink(font, batch, f"Tarikan {min(gl.round + 1, 3)} / 3", gx, gy - 40, theme.SMALL + 8, theme.INK)
        colors = {"perfect": theme.GOLD, "good": theme.LEAF, "miss": theme.BERRY}
        for i in range(3):
            x = gx + i * 80
            res = gl.results[i] if i < len(gl.results) else None
            batch.rect(x, py + 300, 64, 44, (*theme.OUTLINE, 1))
            batch.rect(x + 4, py + 304, 56, 36, (*(colors[res] if res else (0.8, 0.7, 0.5)), 1) if res else (0.82, 0.72, 0.52, 1))
            if res:
                theme.text_centered(font, batch, {"perfect": "Pas", "good": "Ok", "miss": "X"}[res], x + 32, py + 308,
                                    theme.SMALL + 4, theme.CREAM)

    # -- tomato --
    def _draw_tomato(self, batch, font, atlas, px, py, gl):
        left = max(0.0, gl.time_limit - gl.t)
        tx, tw, ty = px + 400, 260, py + PH - 62
        theme.ink(font, batch, "Waktu", tx - 70, ty + 8, theme.SMALL + 4, theme.INK_DIM)
        nine(batch, "ui_barframe", tx, ty, tw, 36)
        fill = (tw - 24) * clamp01(left / gl.time_limit)
        batch.rect(tx + 12, ty + 12, fill, 12, (*(theme.LEAF if left > 5 else theme.BERRY), 1))
        cols = self._tomato_cols()
        for r in range((len(gl.kinds) + cols - 1) // cols):
            y = py + 190 + r * 130 - 58
            batch.rect(px + 56, y, PW - 112, 8, (0.30, 0.52, 0.24, 1))                    # vine
        mx, my = self.game.mouse_ui()
        for i, kind in enumerate(gl.kinds):
            if gl.picked[i]:
                continue
            x, y = self._tomato_pos(i)
            color = gl.color(i)
            sway = math.sin(self.t * 2 + i) * 3
            region = atlas[f"mini_tomato_{color}"]
            batch.rect(x - 2, y - 66, 4, 22, (0.30, 0.52, 0.24, 1))                       # stalk from the vine
            batch.quad(region, x - 35 + sway, y - 40, 70, 70)
            if i == self.sel:
                theme.frame(batch, x - 44, y - 50, 88, 96, theme.GOLD, 0.6 + 0.4 * math.sin(self.t * 6), 4)
        for x, y, text, color, age in self.fx:
            theme.text_centered(font, batch, text, x, y - 30 - age * 40, theme.UI, color, clamp01((0.9 - age) / 0.3))
        theme.ink(font, batch, f"Matang dipetik: {gl.good} / {gl.targets}", px + 48, py + PH - 40, theme.SMALL + 4, theme.INK)

    # -- result --
    def _draw_result(self, batch, font, atlas, px, py, gl):
        res = gl.result
        cx = px + PW / 2
        star, off = atlas["ui_star"], atlas["ui_star_off"]
        for i in range(3):
            sx = cx + (i - 1) * 84
            v = self.stars[i].value if i < res.stars else 0.0
            batch.quad(off, sx - 26, py + 120 - 26 + 4, 52, 52, (1, 1, 1, 0.9))
            if i < res.stars and v > 0.02:
                s = 52 * max(0.0, v) * 1.5
                batch.quad(star, sx - s / 2, py + 120 - s / 2 + 4, s, s)
        y = py + 180
        for line in font.wrap(res.message, theme.UI, PW - 140):
            theme.ink(font, batch, line, cx - font.measure(line, theme.UI) / 2, y, theme.UI, theme.INK)
            y += 30
        if res.bonus:
            theme.text_centered(font, batch, "Bonus panen blok: +1 hasil!", cx, y + 8, theme.UI, theme.LEAF)
            y += 38
        if self.new_facts:
            fact = self.new_facts[0]
            more = f"  (+{len(self.new_facts) - 1} catatan lain)" if len(self.new_facts) > 1 else ""
            body = font.wrap(fact.text, theme.SMALL + 4, PW - 200)
            ch = 76 + len(body) * 24
            fy = max(y + 18, py + PH - ch - 70)
            theme.panel(batch, px + 60, fy, PW - 120, ch, shadow=False)
            theme.text(font, batch, f"Catatan Tani baru: {fact.title}{more}", px + 90, fy + 20, theme.UI, theme.GOLD)
            for i, line in enumerate(body):
                theme.text(font, batch, line, px + 90, fy + 54 + i * 24, theme.SMALL + 4, theme.CREAM, outline=False)
        a = clamp01((self.rt - 0.9) / 0.3)
        theme.ink(font, batch, "Spasi / klik: lanjut", cx - font.measure("Spasi / klik: lanjut", theme.SMALL + 4) / 2,
                  py + PH - 44, theme.SMALL + 4, theme.INK, a * (0.6 + 0.4 * math.sin(self.rt * 5)))

"""VNScene: presents a VNRuntime on screen. An overlay: gameplay stays visible underneath.

Reusable from anywhere:
    game.scenes.push(VNScene("wira_talk", on_finish=callback))
"""
from __future__ import annotations

from config import HEARTS_MAX
from core.scene import Scene
import math

from ui import theme
from ui.anim import Spring, ease_out_back
from vn.runtime import VNRuntime

BODY, NAME, SMALL = theme.BODY, theme.UI, theme.SMALL
PORTRAIT_SCALE = 4
CPS = 48.0               # typewriter characters per second
SLOT_X = {"left": 0.2, "center": 0.5, "right": 0.8}

GOLD = theme.GOLD


def _ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


class VNScene(Scene):
    transparent = True

    def __init__(self, script_name, label="start", on_finish=None):
        super().__init__()
        self.script_name = script_name
        self.label = label
        self.on_finish = on_finish
        self.rt = None
        self._fade = 0.0          # 0..1 overlay fade (in), reversed when closing
        self._closing = False
        self._shown = 0.0         # typewriter progress in characters
        self._lines = []
        self._line_id = -1
        self._visuals = {}        # char id -> {"a": alpha, "slot", "expr"}
        self._bg_name = None
        self._bg_alpha = 0.0
        self._choice = 0
        self._choice_rects = []
        self._skip_timer = 0.0
        self._t = 0.0
        self._pause = 0.0         # typewriter pause after punctuation
        self._cm = 0.0            # seconds since the choice list appeared
        self._clift = []

    # -- lifecycle -----------------------------------------------------------------
    def on_enter(self):
        g = self.game
        self.lib = g.vn
        self.rt = VNRuntime(self.lib.load(self.script_name), g.state, loader=self.lib.load, emit=g.events.emit)
        self.rt.start(self.label)

    def _finish(self):
        self.game.scenes.pop()
        if self.on_finish:
            self.on_finish()

    # -- update ------------------------------------------------------------------------
    def update(self, dt):
        g, rt, inp = self.game, self.rt, self.game.input
        self._t += dt
        step = dt / 0.25
        self._fade = max(0.0, self._fade - step) if self._closing else min(1.0, self._fade + step)
        if self._closing:
            if self._fade <= 0:
                self._finish()
            return

        rt.update(dt)
        if rt.finished:
            self._closing = True
            return

        self._sync_visuals(dt)
        if rt.line_id != self._line_id:
            self._line_id = rt.line_id
            self._shown = 0.0
            self._pause = 0.0
            self._lines = g.font.wrap(rt.text, BODY, self._box_geometry()[2] - 88)

        confirm = inp.pressed("confirm") or inp.clicked
        if rt.mode == "say":
            total = len(rt.text)
            if self._shown < total:
                fast = inp.held("skip")
                if self._pause > 0 and not fast:
                    self._pause -= dt
                else:
                    before = int(self._shown)
                    self._shown = min(total, self._shown + (CPS * (8 if fast else 1)) * dt)
                    after = int(self._shown)
                    if after > before and after <= total and not fast:
                        ch = rt.text[after - 1]
                        self._pause = 0.24 if ch in ".!?" else 0.11 if ch in ",;:" else 0.0
                if confirm:
                    self._shown = total
            elif confirm:
                g.sfx.play("click")
                rt.advance()
            elif inp.held("skip"):
                self._skip_timer += dt
                if self._skip_timer > 0.07:
                    self._skip_timer = 0.0
                    rt.advance()
        elif rt.mode == "choice":
            n = len(rt.choices)
            self._cm += dt
            while len(self._clift) < n:
                self._clift.append(Spring(0.0, 320, 20))
            for i, sp in enumerate(self._clift):
                sp.target = -5.0 if i == self._choice else 0.0
                sp.update(dt)
            if inp.pressed("up"):
                self._choice = (self._choice - 1) % n
            if inp.pressed("down"):
                self._choice = (self._choice + 1) % n
            rows = self._choice_rows(n)
            side = int(inp.pressed("right")) - int(inp.pressed("left"))              # the other column, if there is one
            if 0 <= self._choice + side * rows < n:
                self._choice += side * rows
            mx, my = g.mouse_ui()
            hovered = None
            for i, (x, y, w, h) in enumerate(self._choice_rects):
                if x <= mx <= x + w and y <= my <= y + h:
                    hovered = i
            if hovered is not None and (mx, my) != getattr(self, "_last_mouse", None):
                self._choice = hovered
            self._last_mouse = (mx, my)
            if inp.pressed("confirm") or (inp.clicked and hovered is not None):
                idx = self._choice
                self._choice = 0
                g.sfx.play("click")
                rt.choose(idx)

    def _sync_visuals(self, dt):
        rt = self.rt
        for cid, actor in rt.actors.items():
            v = self._visuals.setdefault(cid, {"a": 0.0})
            v["slot"], v["expr"], v["target"] = actor.slot, actor.expr, 1.0
        for cid, v in list(self._visuals.items()):
            if cid not in rt.actors:
                v["target"] = 0.0
            v["a"] += (v["target"] - v["a"]) * min(1.0, dt * 10)
            if v["target"] == 0.0 and v["a"] < 0.02:
                del self._visuals[cid]
        if rt.bg != self._bg_name:
            self._bg_alpha = max(0.0, self._bg_alpha - dt * 4)
            if self._bg_alpha <= 0:
                self._bg_name = rt.bg
        elif self._bg_name:
            self._bg_alpha = min(1.0, self._bg_alpha + dt * 3)

    # -- layout --------------------------------------------------------------------------
    def _box_geometry(self):
        w, h = self.game.gfx.ui_size
        bw = min(w - 80, 1120)
        bh = 176
        return (w - bw) / 2, h - bh - 26, bw, bh

    # -- draw ------------------------------------------------------------------------------
    def draw(self, gfx):
        g, rt = self.game, self.rt
        if rt is None:
            return
        batch, font = gfx.batch, g.font
        gfx.view_ui()
        w, h = gfx.ui_size
        f = _ease(self._fade)

        # Backdrop: a full-screen background, or just a dim over the game.
        if self._bg_name and f_bg(self._bg_alpha) > 0:
            region = g.atlas[f"bg_{self._bg_name}"]
            s = max(w / region.w, h / region.h)
            batch.quad(region, (w - region.w * s) / 2, (h - region.h * s) / 2, region.w * s, region.h * s,
                       (1, 1, 1, f * f_bg(self._bg_alpha)))
            batch.rect(0, 0, w, h, (0, 0, 0, 0.12 * f))
        else:
            batch.rect(0, 0, w, h, (0.02, 0.03, 0.07, 0.42 * f))

        bx, by, bw, bh = self._box_geometry()
        self._draw_stage(batch, w, by, f)
        self._draw_box(batch, font, bx, by, bw, bh, f)
        if rt.mode != "choice":
            self._cm = 0.0
        if rt.mode == "choice":
            self._draw_choices(batch, font, w, h, f)
        self._draw_hint(batch, font, bx, by, bw, f)

    def _draw_stage(self, batch, w, box_top, f):
        rt, g = self.rt, self.game
        typing = rt.mode == "say" and self._shown < len(rt.text)
        for cid, v in self._visuals.items():
            cdef = self.lib.characters.get(cid)
            if cdef is None:
                continue
            region = cdef.portrait_sprite(v["expr"], g.atlas)
            if region is None:
                continue
            slot = v["slot"]
            cx = w * SLOT_X.get(slot, 0.5)
            slide = (1 - _ease(v["a"])) * (-40 if slot == "left" else 40 if slot == "right" else 0)
            speaking = rt.speaker is None or rt.speaker == cid
            tone = 1.0 if speaking else 0.55
            lift = 0 if speaking else 10
            phase = (sum(map(ord, cid)) % 7)
            bob = round(math.sin(self._t * 2.0 + phase)) * 3                       # slow breathing, in whole art pixels
            talk = -3 if (speaking and typing and int(self._t * 9) % 2) else 0      # little hop while speaking
            batch.sprite(region, cx + slide, box_top + 46 + lift + bob + talk, (tone, tone, min(1.0, tone + 0.06), v["a"] * f),
                         scale=PORTRAIT_SCALE)

    def _draw_box(self, batch, font, x, y, w, h, f):
        rt = self.rt
        y += (1 - _ease(self._fade)) * 36
        theme.panel(batch, x, y, w, h, f, kind="paper")
        if rt.speaker:
            cdef = self.lib.characters.get(rt.speaker)
            name = cdef.name if cdef else rt.speaker
            color = cdef.color if cdef else GOLD
            hearts_x = x + 90 + font.measure(name, NAME)
            nw = hearts_x - x + (HEARTS_MAX * 22 if cdef else -6)
            theme.panel(batch, x + 30, y - 32, nw, 54, f, shadow=False)
            batch.rect(x + 50, y - 12, 14, 14, (*theme.OUTLINE, f))
            batch.rect(x + 52, y - 10, 10, 10, (*color, f))
            theme.text(font, batch, name, x + 76, y - 22, NAME, theme.CREAM, f)
            for i in range(HEARTS_MAX if cdef else 0):                             # friendship (see PlayScene._on_give_gift)
                heart = self.game.atlas["ui_heart" if i < self.game.state.get(f"heart_{rt.speaker}", 0) else "ui_heart_off"]
                batch.quad(heart, hearts_x + i * 22, y - 14, heart.w * 2, heart.h * 2, (1, 1, 1, f))

        remaining = int(self._shown)
        ty = y + 26
        lh = font.line_height(BODY) + 2
        for line in self._lines:
            if remaining <= 0:
                break
            theme.ink(font, batch, line[:remaining], x + 44, ty, BODY, theme.INK, f)
            remaining -= len(line) + 1
            ty += lh

        if rt.mode == "say" and self._shown >= len(rt.text):
            leaf = self.game.atlas["ui_next"]
            bob = math.sin(self._t * 5) * 4
            batch.quad(leaf, x + w - 70, y + h - 62 + bob, leaf.w * 3, leaf.h * 3, (1, 1, 1, f))

    @staticmethod
    def _choice_rows(n):
        return n if n <= 6 else (n + 1) // 2             # more than fits in one column: use two

    def _draw_choices(self, batch, font, w, h, f):
        rt = self.rt
        ch, gap, rows = 60, 12, self._choice_rows(len(rt.choices))
        two = rows < len(rt.choices)
        cw = (min(1120, w - 80) - gap) / 2 if two else min(820, w - 120)
        total = rows * ch + (rows - 1) * gap
        left, y0 = (w - cw * (1 + two) - gap * two) / 2, (h - 230 - total) / 2
        self._choice_rects = []
        for i, choice in enumerate(rt.choices):
            x0, y = left + i // rows * (cw + gap), y0 + i % rows * (ch + gap)
            sel = i == self._choice
            self._choice_rects.append((x0, y, cw, ch))
            enter = ease_out_back((self._cm - i * 0.06) / 0.28)
            if enter <= 0:
                continue
            a = f * min(1.0, enter)
            slide = (1 - min(1.0, enter)) * 60
            yy = y + (self._clift[i].value if i < len(self._clift) else 0)
            pressed = sel and self.game.input.mouse_down
            theme.button(batch, x0 + slide, yy, cw, ch, "down" if pressed else "hover" if sel else "normal", a)
            if sel:
                theme.frame(batch, x0 + slide, yy, cw, ch, theme.GOLD, a * (0.75 + 0.25 * math.sin(self._t * 6)))
                batch.rect(x0 + slide + 24, yy + ch / 2 - 6, 12, 12, (*theme.OUTLINE, a))
                batch.rect(x0 + slide + 26, yy + ch / 2 - 4, 8, 8, (*GOLD, a))
            theme.text(font, batch, choice.text, x0 + slide + 52, yy + ch / 2 - 14, theme.UI,
                       theme.GOLD if sel else theme.CREAM, a)

    def _draw_hint(self, batch, font, x, y, w, f):
        text = "Spasi / E / klik: lanjut     Ctrl: percepat" if self.rt.mode == "say" else "W / S + Enter, atau klik"
        tw = font.measure(text, SMALL)
        theme.text(font, batch, text, x + w - tw - 8, y - 30, SMALL, theme.CREAM, 0.85 * f)


def f_bg(a):
    return _ease(a)

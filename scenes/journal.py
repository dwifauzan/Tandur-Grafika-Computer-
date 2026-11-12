"""Catatan Tani: the farming-facts notebook (unlocked by playing the harvest minigames)."""
from __future__ import annotations

import math

from scenes.pause import _Overlay
from ui import theme
from ui.widgets import ButtonStack

PW, PH = 900, 520
ROW = 48


class JournalScene(_Overlay):
    def __init__(self, play):
        super().__init__()
        self.play = play

    def on_enter(self):
        self._open()
        self.facts = self.play.journal.all()
        self.sel = 0
        self._last_mouse = None
        self.close_btn = ButtonStack(["Tutup"], width=180, height=52)

    def _origin(self):
        w, h = self.game.gfx.ui_size
        return (w - PW) / 2, (h - PH) / 2 + self.drop.value * 420

    def _row_rect(self, i):
        px, py = self._origin()
        return px + 44, py + 96 + i * (ROW + 6), 310, ROW

    def update(self, dt):
        g, inp = self.game, self.game.input
        self._tick(dt)
        if self.closing:
            if self.t > 0.28:
                g.scenes.pop()
            return
        px, py = self._origin()
        self.close_btn.place(px + PW - 44 - 90, py + PH - 30 - 52)
        if inp.pressed("cancel") or self.close_btn.update(g, dt) is not None:
            self.closing, self.t = True, 0.0
            return
        n = len(self.facts)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
        mx, my = g.mouse_ui()
        if (mx, my) != self._last_mouse:
            self._last_mouse = (mx, my)
            for i in range(n):
                x, y, w, h = self._row_rect(i)
                if x <= mx <= x + w and y <= my <= y + h:
                    self.sel = i

    def draw(self, gfx):
        g, play = self.game, self.play
        batch, font, atlas = gfx.batch, g.font, g.atlas
        gfx.view_ui()
        w, h = gfx.ui_size
        batch.rect(0, 0, w, h, (0.03, 0.02, 0.05, 0.55 * (min(1.0, self.t / 0.2) if not self.closing else max(0.0, 1 - self.t / 0.25))))
        px, py = self._origin()
        theme.panel(batch, px, py, PW, PH, kind="paper")
        theme.ink(font, batch, "Catatan Tani", px + 48, py + 34, theme.BODY, theme.INK)
        unlocked = set(play.journal.unlocked_ids())
        count = f"{len(unlocked)} / {len(self.facts)} terbuka"
        theme.ink(font, batch, count, px + PW - 48 - font.measure(count, theme.UI), py + 40, theme.UI, theme.INK_DIM)
        batch.rect(px + 44, py + 84, PW - 88, 3, (*theme.INK_DIM, 0.5))

        for i, fact in enumerate(self.facts):
            x, y, rw, rh = self._row_rect(i)
            open_ = fact.id in unlocked
            sel = i == self.sel
            theme.button(batch, x, y, rw, rh, "hover" if sel else "normal", 1.0 if open_ else 0.55)
            if sel:
                theme.frame(batch, x, y, rw, rh, theme.GOLD, 0.8 + 0.2 * math.sin(self.t * 6), 3)
            label = fact.title if open_ else "???"
            if fact.crop and open_:
                icon = atlas[f"icon_{fact.crop}"]
                batch.quad(icon, x + 10, y + 8, 32, 32)
            theme.text(font, batch, label, x + (52 if fact.crop and open_ else 20), y + 11, theme.UI,
                       theme.GOLD if sel else theme.CREAM, 1.0 if open_ else 0.6)

        fact = self.facts[self.sel]
        tx, ty = px + 400, py + 104
        if fact.id in unlocked:
            theme.ink(font, batch, fact.title, tx, ty, theme.BODY, theme.INK)
            y = ty + 54
            for line in font.wrap(fact.text, theme.UI, PW - 400 - 50):
                theme.ink(font, batch, line, tx, y, theme.UI, theme.INK)
                y += 32
        else:
            theme.ink(font, batch, "Catatan terkunci", tx, ty, theme.BODY, theme.INK_DIM)
            y = ty + 54
            for line in font.wrap("Mainkan minigame panen dengan baik untuk membuka catatan ini.", theme.UI, PW - 400 - 50):
                theme.ink(font, batch, line, tx, y, theme.UI, theme.INK_DIM)
                y += 32
        self.close_btn.draw(g, batch, font)

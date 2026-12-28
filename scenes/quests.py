"""Misi & Utang: the quest board and the debt ledger in one screen."""
from __future__ import annotations

import math

from scenes.pause import _Overlay
from ui import theme
from ui.anim import clamp01
from ui.widgets import ButtonStack

PW, PH = 1040, 600
LEFT_W = 410
CARD_H = 112


def fmt(n) -> str:
    """1234 -> '1.234' (Indonesian thousands separator)."""
    return f"{int(n):,}".replace(",", ".")


def bar(batch, x, y, w, h, frac, color=theme.LEAF):
    batch.rect(x - 3, y - 3, w + 6, h + 6, (*theme.OUTLINE, 1))
    batch.rect(x, y, w, h, (0.20, 0.14, 0.10, 1))
    fw = round(w * clamp01(frac))
    if fw:
        batch.rect(x, y, fw, h, (*color, 1))
        batch.rect(x, y, fw, max(2, h // 4), (min(1, color[0] + 0.2), min(1, color[1] + 0.2), min(1, color[2] + 0.2), 1))


class QuestScene(_Overlay):
    def __init__(self, play):
        super().__init__()
        self.play = play

    def on_enter(self):
        self._open()
        self.close_btn = ButtonStack(["Tutup"], width=180, height=52)

    def _origin(self):
        w, h = self.game.gfx.ui_size
        return (w - PW) / 2, (h - PH) / 2 + self.drop.value * 420

    def update(self, dt):
        g, inp = self.game, self.game.input
        self._tick(dt)
        if self.closing:
            if self.t > 0.28:
                g.scenes.pop()
            return
        px, py = self._origin()
        self.close_btn.place(px + PW - 40 - 90, py + PH - 28 - 52)
        if inp.pressed("cancel") or inp.pressed("quests") or self.close_btn.update(g, dt) is not None:
            self.closing, self.t = True, 0.0

    # -- draw ----------------------------------------------------------------------------------------
    def draw(self, gfx):
        g, play = self.game, self.play
        batch, font = gfx.batch, g.font
        gfx.view_ui()
        w, h = gfx.ui_size
        batch.rect(0, 0, w, h, (0.03, 0.02, 0.05, 0.55 * (min(1.0, self.t / 0.2) if not self.closing else max(0.0, 1 - self.t / 0.25))))
        px, py = self._origin()
        theme.panel(batch, px, py, PW, PH, kind="paper")
        self._draw_debt(batch, font, px + 44, py + 34, play)
        batch.rect(px + 44 + LEFT_W + 20, py + 40, 3, PH - 130, (*theme.INK_DIM, 0.4))
        self._draw_quests(batch, font, px + 44 + LEFT_W + 52, py + 34, play)
        self.close_btn.draw(g, batch, font)
        theme.ink(font, batch, "Q / Esc: tutup", px + 44, py + PH - 44, theme.SMALL + 4, theme.INK_DIM)

    def _draw_debt(self, batch, font, x, y, play):
        d = play.debt
        story = getattr(play, "story", None)
        if story:
            theme.ink(font, batch, story.title, x, y - 22, theme.SMALL + 2, (0.55, 0.36, 0.12))
        theme.ink(font, batch, "Utang Warisan", x, y, theme.BODY, theme.INK)
        if d.free:
            theme.ink(font, batch, "LUNAS!", x, y + 64, theme.TITLE, (0.30, 0.55, 0.22))
            theme.ink(font, batch, "Kamu bebas dari utang.", x, y + 134, theme.UI, theme.INK)
        else:
            theme.ink(font, batch, fmt(d.remaining), x, y + 56, theme.TITLE, (0.62, 0.20, 0.18))
            theme.ink(font, batch, "keping tersisa", x + font.measure(fmt(d.remaining), theme.TITLE) + 14, y + 90, theme.UI, theme.INK_DIM)
            bar(batch, x, y + 142, LEFT_W, 26, d.paid_fraction)
            start = int(play.game.state.get("debt_start", 6000))
            theme.ink(font, batch, f"Terbayar {fmt(play.game.state.get('debt_paid', 0))} dari {fmt(start)}", x, y + 178,
                      theme.SMALL + 4, theme.INK_DIM)
        rows = [
            (f"Bunga: {round(d.rate * 100)}% per musim", theme.INK),
            (f"Cicilan musim ini: {fmt(d.season_paid)} / {fmt(d.minimum)}",
             (0.30, 0.50, 0.22) if d.season_left == 0 else theme.INK),
            (f"Penagih datang: {d.days_until_visit(play.game.clock.day)} hari lagi", theme.INK),
        ]
        yy = y + 218
        for text, col in rows if not d.free else []:
            theme.ink(font, batch, text, x, yy, theme.UI, col)
            yy += 32
        lesson = play.game.state.get("last_lesson")
        by = y + 330
        theme.panel(batch, x - 6, by, LEFT_W + 12, 160, shadow=False)
        if lesson:
            theme.text(font, batch, f"Pelajaran: {lesson[0]}", x + 14, by + 16, theme.SMALL + 4, theme.GOLD)
            for i, line in enumerate(font.wrap(lesson[1], theme.SMALL + 4, LEFT_W - 40)[:5]):
                theme.text(font, batch, line, x + 14, by + 46 + i * 22, theme.SMALL + 4, theme.CREAM, outline=False)
        else:
            theme.text(font, batch, "Selesaikan misi untuk membuka pelajaran bertani dan keuangan.", x + 14, by + 20,
                       theme.SMALL + 4, theme.CREAM, outline=False)

    def _draw_quests(self, batch, font, x, y, play):
        qs = play.quests
        right_w = PW - 44 - (x - (self._origin()[0])) - 20
        theme.ink(font, batch, "Misi Aktif", x, y, theme.BODY, theme.INK)
        done = len(qs.done())
        count = f"{done} / {len(qs.defs)} selesai"
        theme.ink(font, batch, count, x + right_w - font.measure(count, theme.SMALL + 4), y + 12, theme.SMALL + 4, theme.INK_DIM)
        active = qs.active()[:4]
        if not active:
            theme.ink(font, batch, "Semua misi tersedia sudah selesai.", x, y + 70, theme.UI, theme.INK_DIM)
        for i, (q, entry) in enumerate(active):
            cy = y + 62 + i * (CARD_H + 8)
            theme.button(batch, x - 10, cy, right_w + 20, CARD_H, "normal")
            theme.text(font, batch, q.title, x + 8, cy + 10, theme.UI, theme.GOLD)
            theme.text(font, batch, q.giver, x + right_w - font.measure(q.giver, theme.SMALL), cy + 16, theme.SMALL, theme.DIM)
            desc = font.wrap(q.desc, theme.SMALL + 4, right_w - 20)
            for j, line in enumerate(desc[:2]):
                theme.text(font, batch, line, x + 8, cy + 42 + j * 20, theme.SMALL + 4, theme.CREAM, outline=False)
            for j, obj in enumerate(q.objectives[:2]):
                cur, n = qs.progress(q, j)
                by = cy + 88 + j * 0
                bw = right_w - 300
                bar(batch, x + 8, by, bw, 14, cur / max(1, n))
                theme.text(font, batch, f"{fmt(cur)}/{fmt(n)} {obj.label}", x + 8 + bw + 12, by - 4, theme.SMALL, theme.CREAM)
            rewards = []
            if q.reward.get("gold"):
                rewards.append(f"{fmt(q.reward['gold'])} keping")
            if q.reward.get("rings"):
                rewards.append("wilayah baru")
            kinds = {play.items[i].kind for i in q.reward.get("items", {})}
            rewards += [label for kind, label in (("seed", "benih"), ("gift", "kado")) if kind in kinds]
            if rewards:
                text = "Hadiah: " + ", ".join(rewards)
                theme.text(font, batch, text, x + right_w - font.measure(text, theme.SMALL), cy + 64, theme.SMALL, theme.LEAF)

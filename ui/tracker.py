"""Small always-visible plaque (top-left): the current mission and the debt, so the goal is never hidden."""
from __future__ import annotations

from scenes.quests import fmt
from ui import theme


def tracker_lines(play):
    lines = []
    active = play.quests.active()
    if active:
        q, _ = min(active, key=lambda qe: qe[0].chapter)
        i = next((k for k, o in enumerate(q.objectives) if play.quests.progress(q, k)[0] < o.n), 0)
        cur, n = play.quests.progress(q, i)
        lines.append((f"{q.title}   {fmt(cur)}/{fmt(n)}", theme.GOLD))
    d = play.debt
    days = d.days_until_visit(play.game.clock.day)
    if not d.free and d.season_left and days <= 3:           # only nag when it matters
        lines.append((f"Cicilan kurang {fmt(d.season_left)} | penagih {days} hari lagi", theme.BERRY))
    return lines


def draw_tracker(gfx, font, atlas, play, _clock=0):
    lines = tracker_lines(play)
    lines = [(f"[Q] {t}" if i == 0 and play.quests.active() else t, c) for i, (t, c) in enumerate(lines)]
    if not lines:
        return
    size = theme.SMALL + 4
    w = max(font.measure(t, size) for t, _ in lines) + 44
    h = 22 + len(lines) * 26
    x, y = 22, 20
    theme.panel(gfx.batch, x, y, w, h)
    for i, (text, color) in enumerate(lines):
        theme.text(font, gfx.batch, text, x + 22, y + 14 + i * 26, size, color)

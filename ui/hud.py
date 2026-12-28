"""Gameplay HUD: sky-dial clock + gold (top-right), energy tube (bottom-right), tool hotbar
(bottom-centre). Stateful so numbers roll, slots bounce and the energy bar leaves a damage trail."""
from __future__ import annotations

import math
from dataclasses import dataclass

from core.clock import DAY_START, DAYS_PER_SEASON
from ui import theme
from ui.anim import Counter, Spring, clamp01, ease_out_back
from ui.nine import SCALE as S, nine
from ui.widgets import draw_tooltip


@dataclass(frozen=True)
class HotbarEntry:
    tool: tuple              # ("hoe", None) | ("can", None) | ("seed", crop_id)
    icon: str                # sprite name
    label: str
    desc: str = ""
    item: str | None = None  # inventory item whose count is shown (seeds)


SLOT = 66
GAP = 6
PAD = 18
DIAL_W, DIAL_H = 46, 25
SUN_R, DIAL_CX, DIAL_CY = 15.0, 22.5, 23.5
BAR_W, BAR_H = 14, 44            # art px of the energy tube


class Hud:
    def __init__(self):
        self.t = 0.0
        self.coin = Counter(0)
        self.energy_trail = 1.0
        self.energy_last = 1.0
        self.shake = Spring(0.0, 500, 11)
        self.icons: list[Spring] = []
        self.selected = -1
        self.name_t = 99.0
        self.energy_flash = 0.0

    # -- state --------------------------------------------------------------------------------
    def update(self, dt, gold, energy_frac, selected, count):
        self.t += dt
        self.coin.set(gold)
        self.coin.update(dt)
        self.shake.target = 0.0
        self.shake.update(dt)
        while len(self.icons) < count:
            self.icons.append(Spring(0.0, 380, 13))
        if selected != self.selected:
            if self.selected >= 0:
                self.icons[selected].kick(-190)
            self.selected, self.name_t = selected, 0.0
        for s in self.icons:
            s.update(dt)
        self.name_t += dt
        if energy_frac < self.energy_last - 1e-6:
            self.energy_flash = 0.35
        self.energy_last = energy_frac
        if energy_frac >= self.energy_trail:
            self.energy_trail = energy_frac
        else:
            self.energy_trail = max(energy_frac, self.energy_trail - dt * 0.35)
        self.energy_flash = max(0.0, self.energy_flash - dt)

    def exhausted(self):
        """Call when the player tried to act with no energy: the tube shakes."""
        self.shake.kick(900)

    # -- geometry -----------------------------------------------------------------------------
    @staticmethod
    def hotbar_geometry(ui_w, ui_h, n):
        inner_w = n * SLOT + (n - 1) * GAP
        pw, ph = inner_w + 2 * PAD + 6, SLOT + 2 * PAD + 2
        px, py = (ui_w - pw) / 2, ui_h - ph - 14
        slots = [(px + PAD + 3 + i * (SLOT + GAP), py + PAD + 1, SLOT, SLOT) for i in range(n)]
        return (px, py, pw, ph), slots

    @staticmethod
    def energy_geometry(ui_w, ui_h):
        w, h = BAR_W * S, BAR_H * S
        return ui_w - 22 - w, ui_h - 24 - h, w, h

    def slot_at(self, mx, my, ui_w, ui_h, n):
        _, slots = self.hotbar_geometry(ui_w, ui_h, n)
        for i, (x, y, w, h) in enumerate(slots):
            if x <= mx <= x + w and y <= my <= y + h:
                return i
        return None

    def over_ui(self, mx, my, ui_w, ui_h, n):
        """True if the mouse is over any HUD element (so clicks do not reach the world)."""
        (px, py, pw, ph), _ = self.hotbar_geometry(ui_w, ui_h, n)
        if px <= mx <= px + pw and py <= my <= py + ph:
            return True
        ex, ey, ew, eh = self.energy_geometry(ui_w, ui_h)
        return ex - 10 <= mx <= ex + ew + 10 and ey - 40 <= my <= ey + eh + 10

    # -- drawing ------------------------------------------------------------------------------
    def draw(self, gfx, font, atlas, *, clock, energy, energy_max, hotbar, selected, counts, mouse, hint_alpha=0.0):
        batch = gfx.batch
        ui_w, ui_h = gfx.ui_size
        self._draw_clock(batch, font, atlas, ui_w, clock)
        self._draw_energy(batch, font, atlas, ui_w, ui_h, energy, energy_max)
        self._draw_hotbar(batch, font, atlas, ui_w, ui_h, hotbar, selected, counts, mouse)
        if hint_alpha > 0.01:
            lines = ["WASD  jalan     Shift  lari     Roda / + -  zoom", "Klik / Spasi  pakai alat     1-6  ganti alat",
                     "E  bicara / duduk     G  tas     Q  misi", "C  catatan     Esc  jeda"]
            for i, line in enumerate(lines):
                theme.text(font, batch, line, 22, ui_h - 126 + i * 22, theme.SMALL, theme.CREAM, hint_alpha)

    def tooltip(self, gfx, font, hotbar, counts, mouse, energy, energy_max):
        ui_w, ui_h = gfx.ui_size
        mx, my = mouse
        i = self.slot_at(mx, my, ui_w, ui_h, len(hotbar))
        if i is not None:
            e = hotbar[i]
            body = e.desc
            if e.item:
                body += f"\n\nDimiliki: {counts.get(e.item, 0)}"
            draw_tooltip(gfx.batch, font, mx, my, ui_w, ui_h, e.label, body)
            return
        ex, ey, ew, eh = self.energy_geometry(ui_w, ui_h)
        if ex - 6 <= mx <= ex + ew + 6 and ey - 40 <= my <= ey + eh + 6:
            draw_tooltip(gfx.batch, font, mx, my, ui_w, ui_h, "Energi",
                         f"{int(energy)} / {energy_max}\nCangkul, siram, tanam, dan memancing menguras tenaga. Tidur memulihkannya.")

    # clock ---------------------------------------------------------------------------------------
    def _draw_clock(self, batch, font, atlas, ui_w, clock):
        w, h = 316, 108
        x, y = ui_w - w - 20, 16
        theme.panel(batch, x, y, w, h)
        dx, dy = x + 20, y + 17
        batch.quad(atlas["ui_dial"], dx, dy, DIAL_W * S, DIAL_H * S)
        t = clamp01((clock.minutes - DAY_START) / (24 * 60 - DAY_START))
        ang = math.pi * t
        sx = DIAL_CX - SUN_R * math.cos(ang)
        sy = DIAL_CY - SUN_R * math.sin(ang)
        orb = atlas["ui_sun" if t < 0.72 else "ui_moon"]
        batch.quad(orb, dx + (sx - orb.w / 2 + 0.5) * S, dy + (sy - orb.h / 2 + 0.5) * S, orb.w * S, orb.h * S)
        batch.quad(atlas["ui_dial_front"], dx, dy, DIAL_W * S, DIAL_H * S)

        cx = dx + DIAL_W * S + 14
        late = clock.minutes > 22 * 60
        pulse = 0.5 + 0.5 * math.sin(self.t * 6) if late else 0.0
        col = tuple(theme.CREAM[i] + (theme.BERRY[i] - theme.CREAM[i]) * pulse for i in range(3))
        theme.text(font, batch, clock.clock_label, cx, y + 18, theme.UI, col)
        theme.text(font, batch, f"Hari {clock.day_of_season}/{DAYS_PER_SEASON}", cx, y + 48, theme.SMALL, theme.GOLD)
        season_icon = atlas[f"icon_season_{clock.season.lower()}"]
        batch.quad(season_icon, cx, y + 68, season_icon.w * 2, season_icon.h * 2)
        label = clock.season + (f" | {self.weather}" if getattr(self, "weather", "") else "")
        theme.text(font, batch, label, cx + season_icon.w * 2 + 6, y + 70, theme.SMALL, theme.DIM)

        # gold plate hangs under the clock
        gw, gh = 176, 54
        gx, gy = x + w - gw, y + h + 2
        theme.panel(batch, gx, gy, gw, gh)
        coin = atlas["icon_coin"]
        bob = self.coin.pop.value
        batch.quad(coin, gx + 20, gy + 11 - bob * 0.3, coin.w * 2, coin.h * 2)
        theme.text(font, batch, self.coin.text, gx + 64, gy + 12 - bob * 0.4, theme.UI, theme.CREAM)
        if self.coin.delta_age < 1.4 and self.coin.delta:
            a = clamp01(1.4 - self.coin.delta_age)
            up = ease_out_back(self.coin.delta_age / 0.5) * 14
            good = self.coin.delta > 0
            theme.text(font, batch, f"{'+' if good else ''}{self.coin.delta}", gx + 64 + 16 + font.measure(self.coin.text, theme.UI),
                       gy + 14 - up, theme.SMALL + 8, theme.LEAF if good else theme.BERRY, a)

    # energy --------------------------------------------------------------------------------------
    def _draw_energy(self, batch, font, atlas, ui_w, ui_h, energy, energy_max):
        ex, ey, ew, eh = self.energy_geometry(ui_w, ui_h)
        ex += self.shake.value * 0.01
        frac = clamp01(energy / energy_max)
        bolt = atlas["icon_energy"]
        pulse = 1.0 + (0.06 * math.sin(self.t * 8) if frac < 0.2 else 0.0)
        batch.quad(bolt, ex + (ew - bolt.w * S) / 2, ey - bolt.h * S - 6,
                   bolt.w * S * pulse, bolt.h * S * pulse, (1, 1, 1, 1) if frac > 0.2 else (1, 0.6, 0.55, 1))
        theme.panel(batch, ex - 9, ey - 9, ew + 18, eh + 18, shadow=True)
        nine(batch, "ui_barframe", ex, ey, ew, eh)
        ix, iy, iw, ih = ex + 4 * S, ey + 4 * S, ew - 8 * S, eh - 8 * S
        rows = ih // S
        fill_rows = math.ceil(frac * rows - 1e-6)
        trail_rows = math.ceil(self.energy_trail * rows - 1e-6)
        if frac > 0.5:
            main = (0.45, 0.82, 0.32)
        elif frac > 0.25:
            main = (0.95, 0.78, 0.25)
        else:
            main = (0.9, 0.3, 0.25)
        for r in range(trail_rows):                      # r counted from the bottom
            ry = iy + ih - (r + 1) * S
            if r < fill_rows:
                seg = (r % 6 == 5)
                c = tuple(v * (0.82 if seg else 1.0) for v in main)
                if self.energy_flash > 0:
                    c = tuple(min(1.0, v + 0.35) for v in c)
                batch.rect(ix, ry, iw, S, (*c, 1))
                batch.rect(ix, ry, S, S, (*[min(1.0, v + 0.25) for v in c], 1))          # left shine
                batch.rect(ix + iw - S, ry, S, S, (*[v * 0.7 for v in c], 1))             # right shade
            else:
                batch.rect(ix, ry, iw, S, (0.95, 0.88, 0.8, 0.85))                         # damage trail
        shimmer = int(self.t * 22) % (rows + 14) - 7                                       # light sweeping upward
        for k in range(2):
            r = shimmer + k
            if 0 <= r < fill_rows:
                batch.rect(ix, iy + ih - (r + 1) * S, iw, S, (1, 1, 1, 0.22))

    # hotbar --------------------------------------------------------------------------------------
    def _draw_hotbar(self, batch, font, atlas, ui_w, ui_h, hotbar, selected, counts, mouse):
        (px, py, pw, ph), slots = self.hotbar_geometry(ui_w, ui_h, len(hotbar))
        theme.panel(batch, px, py, pw, ph)
        mx, my = mouse
        for i, (entry, (x, y, w, h)) in enumerate(zip(hotbar, slots)):
            sel = i == selected
            theme.slot(batch, x, y, w, sel)
            hovered = x <= mx <= x + w and y <= my <= y + h
            count = counts.get(entry.item) if entry.item else None
            dim = 0.4 if (entry.item and not count) else 1.0
            bounce = self.icons[i].value * 0.05 if i < len(self.icons) else 0.0
            icon = atlas[entry.icon]
            lift = -4 if (hovered and not sel) else 0
            batch.quad(icon, x + (w - 16 * S) / 2, y + (h - 16 * S) / 2 + 1 + bounce + lift, 16 * S, 16 * S, (1, 1, 1, dim))
            if hovered:
                batch.rect(x + 3, y + 3, w - 6, h - 6, (1, 1, 1, 0.10))
            theme.text(font, batch, str(i + 1), x + 6, y + 3, theme.SMALL, theme.GOLD if sel else theme.DIM)
            if count is not None:
                label = str(count)
                theme.text(font, batch, label, x + w - 7 - font.measure(label, theme.SMALL), y + h - 20,
                           theme.SMALL, theme.CREAM if count else theme.BERRY)
        # name tag that pops above the bar for a moment after switching tools
        if self.name_t < 1.6 and 0 <= selected < len(hotbar):
            a = clamp01(min(self.name_t / 0.12, (1.6 - self.name_t) / 0.4))
            label = hotbar[selected].label
            tw = font.measure(label, theme.UI) + 40
            rise = (1 - ease_out_back(self.name_t / 0.25)) * 14
            theme.panel(batch, ui_w / 2 - tw / 2, py - 56 + rise, tw, 46, a, shadow=False)
            theme.text_centered(font, batch, label, ui_w / 2, py - 56 + rise + 12, theme.UI, theme.GOLD, a)

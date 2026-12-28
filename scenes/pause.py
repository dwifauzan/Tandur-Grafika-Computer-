"""Pause menu and the bag (inventory) screen: overlays on top of gameplay."""
from __future__ import annotations

from core.scene import Scene
from ui import theme
from ui.anim import Spring
from ui.widgets import ButtonStack, draw_tooltip
from world.chunks import BIOME_NAMES


class _Overlay(Scene):
    transparent = True

    def _open(self):
        self.t = 0.0
        self.drop = Spring(-1.0, 240, 17)
        self.drop.target = 0.0
        self.closing = False

    def _tick(self, dt):
        self.t += dt
        self.drop.target = -1.6 if self.closing else 0.0
        self.drop.update(dt)


class PauseScene(_Overlay):
    PH = 484
    VOLUMES = {1: ("Musik", "music_volume", 0.6), 2: ("Efek suara", "sfx_volume", 0.7)}      # menu row -> setting

    def _volume_label(self, row):
        name, key, default = self.VOLUMES[row]
        return f"{name}: {round(self.game.state.get(key, default) * 100)}%  A/D"

    def _change_volume(self, row, step):
        g = self.game
        _name, key, default = self.VOLUMES[row]
        volume = max(0, min(10, round(g.state.get(key, default) * 10) + step)) / 10
        g.state.set(key, volume)
        if key == "music_volume":
            g.music.set_volume(volume)
        self.menu.labels[row] = self._volume_label(row)

    def _mode_label(self):
        return "Minigame: selalu main" if self.game.state.get("mini_mode", "skip") == "always" else "Minigame: lewati jika ahli"

    def on_enter(self):
        self._open()
        self.menu = ButtonStack(["Lanjutkan", self._volume_label(1), self._volume_label(2), self._mode_label(),
                                 "Simpan & ke judul"],
                                width=400, height=54, gap=10)
        self.menu.intro(0.05)

    def update(self, dt):
        g = self.game
        self._tick(dt)
        w, h = g.gfx.ui_size
        self.menu.place(w / 2, h * 0.5 - self.PH / 2 + 100 + self.drop.value * 420)
        if self.closing:
            if self.t > 0.28:
                g.scenes.pop()
            return
        if g.input.pressed("cancel") or g.input.pressed("inventory"):
            self.closing, self.t = True, 0.0
            return
        choice = self.menu.update(g, dt)
        if self.menu.sel in self.VOLUMES:
            step = int(g.input.pressed("right")) - int(g.input.pressed("left"))
            if step:
                self._change_volume(self.menu.sel, step)
                g.sfx.play("click")
        if choice == 0:
            self.closing, self.t = True, 0.0
        elif choice in self.VOLUMES:
            self._change_volume(choice, 1)
        elif choice == 3:
            mode = "always" if g.state.get("mini_mode", "skip") == "skip" else "skip"
            g.state.set("mini_mode", mode)
            self.menu.labels[3] = self._mode_label()
        elif choice == 4:
            self.play.save_game(auto=True)
            from scenes.title import TitleScene
            g.scenes.replace(TitleScene())

    def draw(self, gfx):
        g = self.game
        batch, font = gfx.batch, g.font
        gfx.view_ui()
        w, h = gfx.ui_size
        a = 1.0
        batch.rect(0, 0, w, h, (0.03, 0.02, 0.05, 0.5 * (min(1.0, self.t / 0.2) if not self.closing else max(0.0, 1 - self.t / 0.25))))
        off = self.drop.value * 420
        pw, ph = 460, self.PH
        px, py = (w - pw) / 2, h * 0.5 - ph / 2 + off
        theme.panel(batch, px, py, pw, ph)
        theme.text_centered(font, batch, "Jeda", w / 2, py + 34, theme.BODY, theme.CREAM)
        batch.rect(w / 2 - 70, py + 80, 140, 3, (*theme.GOLD, 1))
        self.menu.draw(g, batch, font, a)
        theme.text_centered(font, batch, "Pilih Musik / Efek, A/D atur volume", w / 2, py + ph - 57, theme.SMALL, theme.CREAM)
        theme.text_centered(font, batch, "G Tas   Q Misi   C Catatan   F5 Simpan", w / 2, py + ph - 32, theme.SMALL, theme.CREAM)


class InventoryScene(_Overlay):
    COLS, ROWS, CELL, GAP = 6, 4, 78, 8
    PW, PH = COLS * CELL + (COLS - 1) * GAP + 120, ROWS * CELL + (ROWS - 1) * GAP + 270

    def __init__(self, play):
        super().__init__()
        self.play = play

    def on_enter(self):
        self._open()
        self.close_btn = ButtonStack(["Tutup"], width=200, height=54)

    def update(self, dt):
        g = self.game
        self._tick(dt)
        w, h = g.gfx.ui_size
        self.close_btn.place(w / 2, (h + self.PH) / 2 - 120)
        if self.closing:
            if self.t > 0.28:
                g.scenes.pop()
            return
        if g.input.pressed("cancel") or g.input.pressed("inventory") or self.close_btn.update(g, dt) is not None:
            self.closing, self.t = True, 0.0

    def draw(self, gfx):
        g, play = self.game, self.play
        batch, font = gfx.batch, g.font
        gfx.view_ui()
        w, h = gfx.ui_size
        batch.rect(0, 0, w, h, (0.03, 0.02, 0.05, 0.5 * (min(1.0, self.t / 0.2) if not self.closing else max(0.0, 1 - self.t / 0.25))))
        off = self.drop.value * 420
        pw, ph = self.PW, self.PH
        px, py = (w - pw) / 2, (h - ph) / 2 - 20 + off
        theme.panel(batch, px, py, pw, ph, kind="paper")
        theme.ink(font, batch, "Tas", px + 44, py + 34, theme.BODY, theme.INK)
        coin = g.atlas["icon_coin"]
        gold = play.inv.gold
        label = f"{gold}"
        lx = px + pw - 44 - font.measure(label, theme.UI)
        batch.quad(coin, lx - coin.w * 2 - 8, py + 34, coin.w * 2, coin.h * 2)
        theme.ink(font, batch, label, lx, py + 38, theme.UI, theme.INK)
        batch.rect(px + 44, py + 84, pw - 88, 3, (*theme.INK_DIM, 0.55))

        items = [i for i in play.items.items.values()]
        gx0, gy0 = px + 60, py + 108
        mx, my = g.mouse_ui()
        hovered = None
        for n in range(self.COLS * self.ROWS):
            x = gx0 + (n % self.COLS) * (self.CELL + self.GAP)
            y = gy0 + (n // self.COLS) * (self.CELL + self.GAP)
            item = items[n] if n < len(items) else None
            theme.slot(batch, x, y, self.CELL)
            if item:
                count = play.inv.count(item.id)
                icon = g.atlas[item.icon]
                dim = 1.0 if count else 0.35
                inside = x <= mx <= x + self.CELL and y <= my <= y + self.CELL
                if inside:
                    hovered = item
                    batch.rect(x + 3, y + 3, self.CELL - 6, self.CELL - 6, (1, 1, 1, 0.10))
                batch.quad(icon, x + (self.CELL - 48) / 2, y + (self.CELL - 48) / 2 - (4 if inside else 0), 48, 48, (1, 1, 1, dim))
                if count:
                    s = str(count)
                    theme.text(font, batch, s, x + self.CELL - 8 - font.measure(s, theme.SMALL), y + self.CELL - 22,
                               theme.SMALL, theme.CREAM)
        self.close_btn.place(w / 2, py + ph - 100)
        self.close_btn.draw(g, batch, font)
        if hovered:
            price = (f"Kesukaan: {g.vn.characters[hovered.loved_by].name}\nTempat: {BIOME_NAMES[hovered.found_in]}\n"
                     "Beri dengan F di dekat warga" if hovered.kind == "gift" else
                     f"Jual: {hovered.sell} keping" if hovered.kind in ("produce", "fish") else f"Beli: {hovered.buy} keping")
            if hovered.kind == "produce" and play.inv.giant_count(hovered.id):
                price += f"\nRaksasa: {play.inv.giant_count(hovered.id)} (harga 2x)"
            draw_tooltip(batch, font, mx, my, w, h, hovered.name, f"{hovered.desc}\n\n{price}")

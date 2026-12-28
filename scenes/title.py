import math
import random

from core.scene import Scene
from scenes.play import PlayScene
from ui import theme
from ui.anim import ease_out_back, ease_out_cubic
from ui.widgets import ButtonStack


class TitleScene(Scene):
    def on_enter(self):
        self.t = 0.0
        self.starting = False
        self.fade_out = 0.0
        self.info = self.game.saves.info()
        self.confirm_new = False
        self.actions = ["continue", "new", "quit"] if self.info else ["new", "quit"]
        labels = ["Lanjutkan", "Mulai Baru", "Keluar"] if self.info else ["Mulai Bertani", "Keluar"]
        self.menu = ButtonStack(labels, width=360, height=64, gap=14)
        self.menu.intro()
        self.menu_y = 0.58
        self.game.updates.check()
        rng = random.Random(5)
        # drifting fireflies: (x frac, y frac, speed, phase, size)
        self.motes = [(rng.random(), rng.random(), rng.uniform(0.02, 0.06), rng.uniform(0, 6.28), rng.choice((3, 3, 6)))
                      for _ in range(34)]

    def _update_label(self):
        up = self.game.updates
        return {"downloading": f"Mengunduh... {round(up.progress * 100)}%", "ready": "Memasang...",
                "failed": "Gagal. Coba lagi?"}.get(up.state, f"Perbarui ke {up.latest}")

    def _offer_update(self):
        """Keep the update button in step with the updater. Returns True while the menu must wait for it."""
        up = self.game.updates
        if up.state == "idle":
            return False
        if "update" not in self.actions:
            self.actions.insert(-1, "update")
            labels = [*self.menu.labels[:-1], "", self.menu.labels[-1]]
            self.menu = ButtonStack(labels, width=360, height=50, gap=8)        # one more button: a tighter stack
            self.menu_y = 0.56
        self.menu.labels[self.actions.index("update")] = self._update_label()
        if up.state == "ready" and up.install():
            self.game.quit()
        return up.state in ("downloading", "ready")

    def update(self, dt):
        g = self.game
        self.t += dt
        if self.starting:
            self.fade_out += dt / 0.6
            if self.fade_out >= 1.0:
                g.scenes.replace(PlayScene())
            return
        w, h = g.gfx.ui_size
        busy = self._offer_update()
        self.menu.place(w / 2, h * self.menu_y)
        if self.t < 1.1:
            return
        choice = self.menu.update(g, dt)
        if g.input.pressed("cancel"):
            g.quit()
        if choice is None:
            return
        action = self.actions[choice]
        if action == "quit":
            g.quit()
        elif busy:                                             # the game restarts itself when the update is ready
            return
        elif action == "update":
            g.updates.start()
        elif action == "continue":
            if not g.load_game():
                g.new_game()
            self.starting = True
        elif self.info and not self.confirm_new:               # protect the old save from a misclick
            self.confirm_new = True
            self.menu.labels[choice] = "Yakin? Save lama diganti"
        else:
            g.new_game()
            self.starting = True

    def draw(self, gfx):
        g = self.game
        batch, font = gfx.batch, g.font
        gfx.view_ui()
        w, h = gfx.ui_size
        bg = g.atlas["bg_dawn"]
        s = max(w / bg.w, h / bg.h)
        fade_in = min(1.0, self.t / 0.8)
        batch.quad(bg, (w - bg.w * s) / 2, (h - bg.h * s) / 2, bg.w * s, bg.h * s, (1, 1, 1, fade_in))
        batch.rect(0, 0, w, h, (0, 0, 0, 0.12))

        for mx, my, sp, ph, size in self.motes:                       # fireflies
            x = (mx + math.sin(self.t * 0.3 + ph) * 0.03) * w
            y = ((my - self.t * sp) % 1.0) * h
            a = (0.35 + 0.65 * (0.5 + 0.5 * math.sin(self.t * 2.2 + ph))) * fade_in
            batch.rect(round(x), round(y), size, size, (1.0, 0.92, 0.55, a * 0.9))

        # hanging wooden sign
        drop = ease_out_back((self.t - 0.2) / 0.9)
        sway = round(math.sin(self.t * 1.3) * 1.2) * 3
        pw, ph = 640, 262
        px = (w - pw) / 2
        py = 54 - (1 - drop) * 340 + sway
        for rx in (px + 70, px + pw - 70):
            batch.rect(rx - 4, 0, 8, py + 12, (*theme.OUTLINE, 1))
            batch.rect(rx - 2, 0, 4, py + 12, (0.72, 0.58, 0.36, 1))
        theme.panel(batch, px, py, pw, ph)
        a = min(1.0, max(0.0, (self.t - 0.7) / 0.6))
        cx = w / 2
        theme.text_centered(font, batch, "Musim pertama menantimu", cx, py + 32, theme.UI, theme.GOLD, a)
        theme.text_centered(font, batch, "TANDUR", cx, py + 66, theme.TITLE, theme.CREAM, a)
        batch.rect(cx - 150 * a, py + 140, 300 * a, 3, (*theme.GOLD, a))
        theme.text_centered(font, batch, "Where the Seasons Begin", cx, py + 154, theme.BODY, theme.CREAM, a)
        theme.text_centered(font, batch, "Cangkul, tanam, siram, panen.", cx, py + 204, theme.UI, theme.LEAF, a)

        if self.t >= 0.9:
            self.menu.place(cx, h * self.menu_y)
            self.menu.draw(g, batch, font)
        if self.info and self.t >= 0.9:
            i = self.info
            line = f"Hari {i['day']}, Musim {i['season']}  |  {i['gold']} keping  |  utang {i['debt']}"
            theme.text_centered(font, batch, line, cx, h - 74, theme.SMALL + 4, theme.GOLD, 0.9 * a)
        theme.text(font, batch, "W / S + Enter, atau klik", 22, h - 34, theme.SMALL, theme.CREAM, 0.75 * a)
        if g.updates.version:
            label = f"v{g.updates.version}"
            theme.text(font, batch, label, w - 22 - font.measure(label, theme.SMALL), h - 34, theme.SMALL, theme.CREAM, 0.75 * a)
        if self.starting:
            # iris wipe: four bars close in toward the centre
            k = ease_out_cubic(self.fade_out)
            batch.rect(0, 0, w, h / 2 * k, (0.04, 0.03, 0.02, 1))
            batch.rect(0, h - h / 2 * k, w, h / 2 * k + 1, (0.04, 0.03, 0.02, 1))

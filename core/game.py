"""Game: window, GL setup, services, and the fixed-timestep loop."""
from __future__ import annotations

import random
import sys

import glfw
from OpenGL.GL import GL_RENDERER, GL_RGBA, GL_UNSIGNED_BYTE, GL_VERSION, glGetString, glReadPixels
from PIL import Image

from config import (
    ASSETS, DAY_REAL_SECONDS, FIXED_DT, FPS_TITLE, WINDOW_HEIGHT, WINDOW_TITLE, WINDOW_WIDTH,
)
from core.events import EventBus
from core.audio import Music, Sfx
from core.scene import SceneStack
from core.state import GameState
from core.update import Updater
from engine.atlas import AtlasBuilder
from engine.font import Font, bake
from engine.input import Input
from engine.renderer import Renderer
from core.save import SaveManager
from core.clock import GameClock
from vn.library import VNLibrary


class Game:
    def __init__(self, visible: bool = True, sprites: str = "default"):
        if not glfw.init():
            raise RuntimeError("GLFW initialization failed. Check your graphics driver.")
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)
        glfw.window_hint(glfw.VISIBLE, glfw.TRUE if visible else glfw.FALSE)

        self.window = glfw.create_window(WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE, None, None)
        if not self.window:
            glfw.terminate()
            raise RuntimeError("Could not create an OpenGL 3.3 window. Update the graphics driver.")
        glfw.make_context_current(self.window)
        glfw.swap_interval(1)
        if sys.platform == "win32":                       # macOS and Wayland take the icon from the app itself
            taskbar = Image.open(ASSETS / "sprites" / "app_icon.png").convert("RGBA").resize((64, 64), Image.NEAREST)
            title_bar = Image.open(ASSETS / "sprites" / "icon_turnip.png").convert("RGBA")
            glfw.set_window_icon(self.window, 2, [taskbar, title_bar])

        # Services shared by every scene.
        builder = AtlasBuilder()
        # sprites: "default" = assets/sprites, "cairo" = assets/sprites_cairo (tools/cairo_assets.py),
        # "none" = no PNGs at all, every sprite becomes the magenta placeholder.
        sprite_dirs = {"default": ASSETS / "sprites", "cairo": ASSETS / "sprites_cairo"}
        if sprites in sprite_dirs:
            builder.add_directory(sprite_dirs[sprites])
        metrics = bake(builder)
        self.atlas = builder.build()
        self.font = Font(self.atlas, metrics)
        self.gfx = Renderer()
        self.gfx.initialize(self.atlas)
        self.input = Input()
        self.input.attach(self.window)
        glfw.set_input_mode(self.window, glfw.CURSOR, glfw.CURSOR_HIDDEN)   # we draw our own hand cursor
        self.state = GameState()
        self.saves = SaveManager()
        self.music = Music(ASSETS / "audio" / "valley.wav")
        self.sfx = Sfx(ASSETS / "audio" / "sfx", lambda: self.state.get("sfx_volume", 0.7))
        self.updates = Updater()
        self.pending_load = None          # save data waiting for the next PlayScene to apply
        self.events = EventBus()
        self.clock = GameClock(DAY_REAL_SECONDS)
        self.vn = VNLibrary(ASSETS / "vn")
        self.scenes = SceneStack(self)
        self.running = True

        fb_w, fb_h = glfw.get_framebuffer_size(self.window)
        self.gfx.resize(fb_w, fb_h)
        glfw.set_framebuffer_size_callback(self.window, lambda _w, w, h: self.gfx.resize(w, h))

        print("TANDUR")
        print("OpenGL:", glGetString(GL_VERSION).decode("utf-8", errors="replace"))
        print("Renderer:", glGetString(GL_RENDERER).decode("utf-8", errors="replace"))

    # -- helpers for scenes --------------------------------------------------
    def mouse_ui(self):
        """Cursor position in virtual UI coordinates."""
        win_w, win_h = glfw.get_window_size(self.window)
        cx, cy = self.input.cursor
        z = self.gfx.ui_zoom
        return cx * self.gfx.width / max(win_w, 1) / z, cy * self.gfx.height / max(win_h, 1) / z

    def new_game(self):
        """Fresh progress with a new random world seed."""
        self.state = GameState({"music_volume": self.state.get("music_volume", 0.6), "sfx_volume": self.state.get("sfx_volume", 0.7)})
        self.state.set("world_seed", random.randrange(1, 1 << 30))
        self.clock = GameClock(DAY_REAL_SECONDS)
        self.pending_load = None

    def load_game(self) -> bool:
        data = self.saves.load()
        if not data:
            return False
        self.state = GameState.from_dict(data["state"])
        self.clock = GameClock(DAY_REAL_SECONDS)
        self.clock.load_dict(data["clock"])
        self.pending_load = data
        return True

    def quit(self):
        self.running = False

    # -- main loop -----------------------------------------------------------
    def step(self, dt=FIXED_DT):
        self.scenes.update(dt)
        self.input.end_step()

    def render(self):
        self.gfx.begin_frame()
        self.scenes.draw(self.gfx)
        if self.input.cursor_seen:
            self.gfx.view_ui()
            mx, my = self.mouse_ui()
            region = self.atlas["ui_cursor"]
            squash = 0.88 if self.input.mouse_down else 1.0
            self.gfx.batch.quad(region, mx - 13, my - 1, region.w * 3 * squash, region.h * 3 * squash)
        self.gfx.end_frame()

    def run(self):
        last = glfw.get_time()
        accumulator = 0.0
        fps_t, fps_n = 0.0, 0
        try:
            while self.running and not glfw.window_should_close(self.window) and len(self.scenes):
                now = glfw.get_time()
                frame = min(now - last, 0.25)   # avoid a spiral of death after a stall
                last = now
                accumulator += frame
                glfw.poll_events()
                while accumulator >= FIXED_DT and len(self.scenes):
                    self.step(FIXED_DT)
                    accumulator -= FIXED_DT
                self.render()
                glfw.swap_buffers(self.window)
                if FPS_TITLE:
                    fps_t += frame
                    fps_n += 1
                    if fps_t >= 1.0:
                        glfw.set_window_title(self.window, f"{WINDOW_TITLE}  |  {fps_n / fps_t:.0f} FPS")
                        fps_t, fps_n = 0.0, 0
        finally:
            self.shutdown()

    def screenshot(self, path):
        """Save the current back buffer to a PNG (dev tool)."""
        w, h = self.gfx.width, self.gfx.height
        data = glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE)
        img = Image.frombytes("RGBA", (w, h), data).transpose(Image.FLIP_TOP_BOTTOM)
        img.convert("RGB").save(path)

    def shutdown(self):
        self.music.shutdown()
        self.gfx.destroy()
        self.atlas.destroy()
        glfw.destroy_window(self.window)
        glfw.terminate()

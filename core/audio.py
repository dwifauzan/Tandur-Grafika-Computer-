"""Stream the gameplay music without tying audio to the OpenGL frame loop."""
from __future__ import annotations

import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
from pygame import error, mixer  # noqa: E402


class Music:
    def __init__(self, path):
        self.path = path
        self.ready = False

    def play(self, volume):
        try:
            if not self.ready:
                mixer.init()
                mixer.music.load(str(self.path))
                self.ready = True
            self.set_volume(volume)
            mixer.music.play(-1)
        except (error, OSError) as exc:
            print(f"Music unavailable: {exc}")
            mixer.quit()
            self.ready = False

    def set_volume(self, volume):
        if self.ready:
            mixer.music.set_volume(max(0.0, min(1.0, volume)))

    def stop(self):
        if self.ready:
            mixer.music.stop()

    def shutdown(self):
        if self.ready:
            mixer.quit()
            self.ready = False

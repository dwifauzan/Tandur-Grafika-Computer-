"""Gameplay music (streamed) and short sound effects, independent of the OpenGL frame loop."""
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


class Sfx:
    """Sound effects by file name, loaded together the first time one is needed. No audio device = silence."""

    def __init__(self, folder, volume):
        self.folder = folder
        self.volume = volume              # called on every play, so it always follows the current setting
        self.sounds = None

    def play(self, name, gain=1.0):
        if self.sounds is None:
            try:
                if not mixer.get_init():
                    mixer.init()
                self.sounds = {p.stem: mixer.Sound(str(p)) for p in self.folder.glob("*.wav")}
            except (error, OSError) as exc:
                print(f"Sound effects unavailable: {exc}")
                self.sounds = {}
        if name in self.sounds and mixer.get_init():
            self.sounds[name].set_volume(self.volume())
            channel = self.sounds[name].play()
            if channel:                   # None when every channel is busy
                channel.set_volume(gain)  # this one playback only

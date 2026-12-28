import re
import wave
from types import SimpleNamespace

import numpy as np

import core.audio as audio
from config import ASSETS, ROOT
from tools import gen_sfx
from tools.gen_music import build


def test_gameplay_music_is_a_reproducible_loop(tmp_path):
    generated = tmp_path / "valley.wav"
    build(generated)
    shipped = ASSETS / "audio" / "valley.wav"
    pcm = []
    for path in (generated, shipped):
        with wave.open(str(path)) as track:
            assert (track.getnchannels(), track.getframerate(), track.getnframes()) == (2, 22050, 40 * 22050)
            pcm.append(np.frombuffer(track.readframes(track.getnframes()), "<i2").astype(int))
    assert np.abs(pcm[0] - pcm[1]).max() <= 2            # numpy builds round the last bit differently


def test_music_loops_changes_volume_and_stops(monkeypatch):
    calls = []
    stream = SimpleNamespace(load=lambda path: calls.append(("load", path)),
                             set_volume=lambda volume: calls.append(("volume", volume)),
                             play=lambda loops: calls.append(("play", loops)),
                             stop=lambda: calls.append(("stop",)))
    monkeypatch.setattr(audio, "mixer", SimpleNamespace(init=lambda: calls.append(("init",)), music=stream,
                                                        quit=lambda: calls.append(("quit",))))
    music = audio.Music("valley.wav")
    music.play(0.6)
    music.set_volume(0)
    music.stop()
    music.shutdown()
    assert calls == [("init",), ("load", "valley.wav"), ("volume", 0.6), ("play", -1),
                     ("volume", 0.0), ("stop",), ("quit",)]


def test_every_sound_the_game_plays_is_shipped_short_and_audible():
    shipped = {p.stem: p for p in (ASSETS / "audio" / "sfx").glob("*.wav")}
    assert set(shipped) == set(gen_sfx.effects())
    used = {"till", "water", "plant"}                     # played as sfx.play(res.kind)
    used |= {f"step_{s}_{g}_{i}" for s in ("soft", "stone", "wood") for g in ("walk", "run") for i in range(4)}      # PlayScene._footsteps
    for folder in ("scenes", "ui", "vn"):
        for source in (ROOT / folder).glob("*.py"):
            for call in re.findall(r"sfx\.play\((.*)\)", source.read_text(encoding="utf-8")):
                used |= set(re.findall(r'(?<!== )"(\w+)"', call))
    assert used == set(shipped)
    for name, path in shipped.items():
        with wave.open(str(path)) as sound:
            peak = max(abs(int.from_bytes(sound.readframes(1), "little", signed=True)) for _ in range(sound.getnframes()))
            assert sound.getnframes() / sound.getframerate() < 1.6 and 2000 < peak < 32767, name


def test_sound_effects_follow_the_volume_setting_and_survive_without_a_device(monkeypatch):
    played = []

    class Sound:
        def __init__(self, path):
            self.volume = None

        def set_volume(self, volume):
            self.volume = volume

        def play(self):
            played.append(self.volume)

    monkeypatch.setattr(audio, "mixer", SimpleNamespace(get_init=lambda: True, Sound=Sound))
    settings = {"volume": 0.7}
    sfx = audio.Sfx(ASSETS / "audio" / "sfx", lambda: settings["volume"])
    sfx.play("coin")
    settings["volume"] = 0.0
    sfx.play("coin")
    sfx.play("no_such_sound")
    assert played == [0.7, 0.0]

    def no_device():
        raise audio.error("no audio device")
    monkeypatch.setattr(audio, "mixer", SimpleNamespace(get_init=lambda: False, init=no_device))
    audio.Sfx(ASSETS / "audio" / "sfx", lambda: 1.0).play("coin")        # must not raise

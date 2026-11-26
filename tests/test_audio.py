import wave
from types import SimpleNamespace

import core.audio as audio
from config import ASSETS
from tools.gen_music import build


def test_gameplay_music_is_a_reproducible_loop(tmp_path):
    generated = tmp_path / "valley.wav"
    build(generated)
    shipped = ASSETS / "audio" / "valley.wav"
    assert generated.read_bytes() == shipped.read_bytes()
    with wave.open(str(shipped)) as track:
        assert (track.getnchannels(), track.getframerate(), track.getnframes()) == (2, 22050, 40 * 22050)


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

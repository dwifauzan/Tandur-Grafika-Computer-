"""Footsteps of the player and the villagers."""
import random
from types import SimpleNamespace

import numpy as np

import core.audio as audio
from config import ASSETS, PLAYER_RUN_MULT
from entities.character import Character
from scenes.play import HEAR_STEPS, PlayScene
from tools.gen_sfx import RATE, step

GROUND = {0: "grass", 1: "stone", 2: "planks"}


def _walk(seconds, pace=1.0, player=(0, 0), npc=None, facing="down"):
    """Walk on the spot; returns [(sound, volume)]."""
    heard = []
    scene = PlayScene()
    scene.game = SimpleNamespace(sfx=SimpleNamespace(play=lambda name, gain=1.0: heard.append((name, gain))))
    scene.map = SimpleNamespace(kind_at=lambda x, y: GROUND.get(y, "grass"))
    scene._rng, scene._step_variant = random.Random(1), 0
    scene.player, scene.npcs = Character("player", *player, facing), [Character("wira", *npc)] if npc else []
    walker = scene.npcs[0] if npc else scene.player
    walker.moving, walker.pace = True, pace
    for _ in range(round(seconds * 60)):
        walker.tick_animation(1 / 60)
        scene._footsteps()
    return heard


def test_sprinting_has_quicker_steps_of_its_own():
    walk, run = _walk(6), _walk(6, pace=PLAYER_RUN_MULT)
    assert 17 <= len(walk) <= 19 and abs(len(run) / len(walk) - PLAYER_RUN_MULT) < 0.1
    assert all("_walk_" in name for name, _ in walk) and all("_run_" in name for name, _ in run)


def test_a_step_sounds_exactly_when_a_foot_lands():
    for facing, landing in (("right", {"0", "2"}), ("down", {"1", "3"})):
        c = Character("player", 0, 0, facing)
        c.moving, frames = True, []
        for _ in range(240):
            c.tick_animation(1 / 60)
            if c.footstep():
                frames.append(c.frame_name()[-1])
        assert set(frames) == landing and all(a != b for a, b in zip(frames, frames[1:]))


def test_the_same_recording_never_plays_twice_in_a_row():
    names = [name for name, _ in _walk(20)]
    assert len(set(names)) == 4 and all(a != b for a, b in zip(names, names[1:]))


def test_the_ground_changes_the_sound():
    assert _walk(1, player=(0, 1))[0][0].startswith("step_stone") and _walk(1, player=(0, 2))[0][0].startswith("step_wood")


def test_villagers_are_quieter_and_fade_with_distance():
    you, near, far = (sum(v for _, v in _walk(5, npc=npc)) for npc in (None, (1, 0), (5, 0)))
    assert you > near > far > 0 and not _walk(5, npc=(HEAR_STEPS + 1, 0))


def test_standing_still_is_silent():
    c = Character("player", 0, 0)
    for _ in range(120):
        c.tick_animation(1 / 60)
        assert not c.footstep()


def test_steps_are_noise_not_a_humming_note():
    for surface in ("soft", "stone", "wood"):
        for running in (False, True):
            power = np.abs(np.fft.rfft(step(surface, running, 1), RATE)) ** 2           # one bin per Hz
            assert max(np.convolve(power, np.ones(20), "same")) / power.sum() < 0.15    # the first version had 0.21 to 0.37


def test_a_quiet_step_does_not_lower_other_sounds(monkeypatch):
    log = []
    channel = SimpleNamespace(set_volume=lambda v: log.append(("channel", v)))
    sound = SimpleNamespace(set_volume=lambda v: log.append(("sound", v)), play=lambda: channel)
    monkeypatch.setattr(audio, "mixer", SimpleNamespace(get_init=lambda: True, Sound=lambda path: sound))
    audio.Sfx(ASSETS / "audio" / "sfx", lambda: 0.7).play("step_soft_walk_0", 0.25)
    assert log == [("sound", 0.7), ("channel", 0.25)]

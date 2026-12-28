"""Footsteps of the player and the villagers."""
from types import SimpleNamespace

import core.audio as audio
from config import ASSETS
from entities.character import Character
from scenes.play import HEAR_STEPS, PlayScene

GROUND = {0: "grass", 1: "stone", 2: "planks"}


def _walk(seconds, running=False, player=(0, 0), npc=None):
    """Everyone keeps walking on the spot; returns [(sound, volume)]."""
    heard = []
    scene = PlayScene()
    scene.game = SimpleNamespace(sfx=SimpleNamespace(play=lambda name, gain=1.0: heard.append((name, round(gain, 3)))))
    scene.map = SimpleNamespace(kind_at=lambda x, y: GROUND.get(y, "grass"))
    scene.player, scene.npcs = Character("player", *player), [Character("wira", *npc)] if npc else []
    scene.player.moving = npc is None
    for c in scene.npcs:
        c.moving = True
    for _ in range(round(seconds * 60)):
        scene._footsteps(1 / 60, running)
    return heard


def test_sprinting_steps_are_quicker_and_louder_and_feet_alternate():
    walk, run = _walk(6), _walk(6, running=True)
    assert 1.6 < len(run) / len(walk) < 1.8 and run[0][1] > walk[0][1]
    assert [name for name, _ in walk[:3]] == ["step_soft_1", "step_soft_0", "step_soft_1"]


def test_the_ground_changes_the_sound():
    assert _walk(1, player=(0, 1))[0][0].startswith("step_stone") and _walk(1, player=(0, 2))[0][0].startswith("step_wood")


def test_villagers_fade_with_distance_and_do_not_copy_your_sprint():
    near, far = _walk(3, npc=(1, 0)), _walk(3, npc=(6, 0))
    assert near[0][1] > far[0][1] > 0 and not _walk(3, npc=(HEAR_STEPS + 1, 0))
    assert _walk(3, running=True, npc=(1, 0)) == near


def test_standing_still_is_silent():
    c = Character("player", 0, 0)
    assert not any(c.footstep(1 / 60) for _ in range(120))


def test_a_quiet_step_does_not_lower_other_sounds(monkeypatch):
    log = []
    channel = SimpleNamespace(set_volume=lambda v: log.append(("channel", v)))
    sound = SimpleNamespace(set_volume=lambda v: log.append(("sound", v)), play=lambda: channel)
    monkeypatch.setattr(audio, "mixer", SimpleNamespace(get_init=lambda: True, Sound=lambda path: sound))
    audio.Sfx(ASSETS / "audio" / "sfx", lambda: 0.7).play("step_soft_0", 0.25)
    assert log == [("sound", 0.7), ("channel", 0.25)]

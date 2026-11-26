from types import SimpleNamespace

from entities.player import Player
from scenes.sit import SitScene


def _scene(target):
    player = Player(21, 16)
    player.facing = "left"
    player.lift = 4
    play = SimpleNamespace(player=player, cinematic=False,
                           map=SimpleNamespace(lift_at=lambda x, y: 16),
                           story=SimpleNamespace(thought=lambda minutes, rng: "Istirahat."))
    scene = SitScene(play, target)
    scene.game = SimpleNamespace(clock=SimpleNamespace(day=1, minutes=360),
                                 font=SimpleNamespace(wrap=lambda text, size, width: [text]))
    return scene


def test_bench_sits_on_seat_then_restores_player():
    scene = _scene(SimpleNamespace(id="bench_square", gx=22, gy=16))
    scene.on_enter()
    player = scene.play.player
    assert player.frame_name() == "player_sit"
    assert (player.gx, player.gy, player.lift, player.facing) == (22, 16, 16, "down")
    assert scene.play.cinematic
    scene.on_exit()
    assert (player.gx, player.gy, player.lift, player.facing) == (21, 16, 4, "left")
    assert not player.sitting and not scene.play.cinematic


def test_campfire_sits_without_moving_into_fire():
    scene = _scene(SimpleNamespace(id="campfire", gx=22, gy=16))
    scene.on_enter()
    assert (scene.play.player.gx, scene.play.player.gy) == (21, 16)
    assert scene.play.player.facing == "left"
    assert scene.play.player.frame_name() == "player_sit"

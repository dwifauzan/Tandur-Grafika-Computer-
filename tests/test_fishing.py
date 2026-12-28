import random
from types import SimpleNamespace

from PIL import Image

from config import ASSETS, ENERGY_COST
from core.items import Inventory, ItemDB
from core.state import GameState
from entities.player import Player
from scenes.play import FISH, PlayScene
from ui.hud import HotbarEntry


def _scene():
    scene = PlayScene()
    scene.game = SimpleNamespace(state=GameState(), sfx=SimpleNamespace(play=lambda name: None))
    scene.player = Player(0, 0)
    scene.map = SimpleNamespace(
        in_bounds=lambda x, y: True,
        kind_at=lambda x, y: "water" if (x, y) == (1, 0) else "grass",
        chunk_at=lambda x, y: SimpleNamespace(biome="home"),
        lift_at=lambda x, y: 0,
    )
    scene.world = SimpleNamespace(dry=False)
    scene.farm = SimpleNamespace(is_ripe=lambda x, y: False)
    scene.items = ItemDB(ASSETS / "data" / "items.json")
    scene.inv = Inventory(scene.game.state, scene.items)
    scene.hotbar = [HotbarEntry(("rod", None), "icon_rod", "Pancing")]
    scene.slot = 0
    scene.energy = 10
    scene.fishing = None
    scene._rng = random.Random(1)
    messages = []
    scene.toasts = SimpleNamespace(add=lambda message, icon=None: messages.append(message))
    scene.hud = SimpleNamespace(exhausted=lambda: None)
    scene.particles = SimpleNamespace(burst=lambda *args, **kwargs: None)
    return scene, messages


def _input(use=False):
    return SimpleNamespace(pressed=lambda action: use if action == "use" else False, clicked=False)


def test_fishing_cast_bite_reel_inventory_and_sale():
    scene, messages = _scene()
    scene._use_tool_at((1, 0))
    assert scene.fishing[0] == (1, 0)
    assert scene.energy == 10 - ENERGY_COST["rod"]
    scene._update_fishing(scene.fishing[2] + 0.1, _input(), False)
    assert any("menggigit" in message for message in messages)
    scene._update_fishing(0.1, _input(use=True), False)
    assert scene.fishing is None
    assert sum(scene.inv.count(fish) for fish in FISH) == 1
    player = scene.player
    assert player.frame_name() == "player_show" and scene.inv.count(player.show_item) == 1      # holds up what it caught
    player.update(1.0, None, None)                          # cannot walk or use tools meanwhile
    assert player.acting
    player.update(1.0, None, None, frozen=True)
    assert not player.acting and player.frame_name().startswith("player_down_idle")
    assert scene.inv.sell_all_fish() > 0
    assert all(scene.inv.count(fish) == 0 for fish in FISH)


def test_fishing_rejects_land_and_dry_pond_without_spending_energy():
    scene, messages = _scene()
    scene._use_tool_at((0, 0))
    assert scene.fishing is None and scene.energy == 10
    scene.world.dry = True
    scene.map.chunk_at = lambda x, y: SimpleNamespace(biome="pond")
    scene._use_tool_at((1, 0))
    assert scene.fishing is None and scene.energy == 10
    assert messages.count("Lempar pancing ke air.") == 2


def test_fishing_missed_bite_and_exhaustion():
    scene, _ = _scene()
    scene._use_tool_at((1, 0))
    scene._update_fishing(scene.fishing[2] + 2.6, _input(), False)
    assert scene.fishing is None
    assert sum(scene.inv.count(fish) for fish in FISH) == 0
    scene.energy = ENERGY_COST["rod"] - 1
    scene._use_tool_at((1, 0))
    assert scene.fishing is None


def test_clicking_with_a_mouse_that_has_not_moved_still_casts():
    scene, _ = _scene()
    scene.time, scene._last_cursor, scene._mouse_time = 60.0, (5, 5), 0.0        # last moved a minute ago
    scene._mouse_to_tile, scene._front_tile = lambda: (1, 0), lambda: (0, 1)
    mouse = SimpleNamespace(cursor=(5, 5), cursor_seen=True, clicked=False)
    scene._update_cursor(mouse, False)
    assert scene.cursor[:2] == (0, 1)                       # idle mouse: the highlight follows the player's facing
    mouse.clicked = True
    scene._update_cursor(mouse, False)
    assert scene._mouse_active() and scene.cursor[:2] == (1, 0)


def test_fish_art_has_three_distinct_shapes_and_colors():
    sprites = [Image.open(ASSETS / "sprites" / f"{fish}.png").convert("RGBA") for fish in FISH]
    assert len({image.tobytes() for image in sprites}) == 3
    assert len({image.getbbox() for image in sprites}) >= 2
    assert all((ASSETS / "sprites" / f"icon_{fish}.png").exists() for fish in FISH)
    assert (ASSETS / "sprites" / "icon_rod.png").exists()

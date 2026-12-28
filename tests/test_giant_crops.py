from types import SimpleNamespace

from config import ASSETS, ENERGY_MAX, FAINT_ENERGY, OBJECT_LIMITS, START_MAP
from core.items import Inventory, ItemDB
from core.state import GameState
from entities.player import Player
from minigames.logic import MiniResult
from scenes.play import PlayScene
from world.farm import HOE, FarmField, GIANT_CHANCE, load_crops, use_tool
from world.tilemap import TileMap, load_object_defs


def _farm():
    world = TileMap.load(START_MAP, load_object_defs(ASSETS / "data" / "objects.json"), OBJECT_LIMITS)
    field = FarmField(world, load_crops(ASSETS / "data" / "crops.json"))
    tile = next((x, y) for y in range(world.height) for x in range(world.width)
                if field.is_farmable(x, y))
    field.till(*tile)
    return field, tile


def test_giant_chance_growth_save_and_exact_double_sale(monkeypatch):
    field, tile = _farm()
    monkeypatch.setattr("world.farm.random.random", lambda: GIANT_CHANCE / 2)
    assert field.plant(*tile, "turnip", True).ok
    assert field.plots[tile].giant
    saved = field.to_dict()
    restored, _ = _farm()
    restored.load_dict(saved)
    assert restored.plots[tile].giant
    restored.plots[tile].stage = restored.crops["turnip"].final_stage
    harvest = restored.harvest(*tile)
    assert harvest.giant and harvest.item == "turnip"
    assert not restored.plots[tile].giant

    state = GameState()
    inv = Inventory(state, ItemDB(ASSETS / "data" / "items.json"))
    inv.add("turnip", 1, stars=2)
    inv.add(harvest.item, 1, stars=2, giant=harvest.giant)
    assert inv.count("turnip") == 2 and inv.breakdown("turnip")[2] == 2
    assert inv.giant_count("turnip") == 1
    regular = round(inv.db["turnip"].sell * 1.25)
    assert inv.sell_all_produce() == regular * 3
    assert inv.count("turnip") == 0


def test_consuming_crops_uses_normal_before_giant():
    inv = Inventory(GameState(), ItemDB(ASSETS / "data" / "items.json"))
    inv.add("turnip", giant=True)
    inv.add("turnip")
    assert inv.remove("turnip")
    assert inv.count("turnip") == inv.giant_count("turnip") == 1


def test_direct_tool_harvest_keeps_giant_value(monkeypatch):
    field, tile = _farm()
    monkeypatch.setattr("world.farm.random.random", lambda: 0.0)
    field.plant(*tile, "carrot", True)
    field.plots[tile].stage = field.crops["carrot"].final_stage
    inv = Inventory(GameState(), ItemDB(ASSETS / "data" / "items.json"))
    assert use_tool(field, inv, HOE, *tile).giant
    assert inv.giant_count("carrot") == 1
    assert inv.sell_all_produce() == 2 * inv.db["carrot"].sell


def test_normal_crop_and_old_plot_save_stay_normal(monkeypatch):
    field, tile = _farm()
    monkeypatch.setattr("world.farm.random.random", lambda: 1.0)
    field.plant(*tile, "turnip", True)
    assert not field.plots[tile].giant
    old_row = field.to_dict()[0][:-1]
    restored, _ = _farm()
    restored.load_dict([old_row])
    assert not restored.plots[tile].giant
    assert len(restored.to_dict()[0]) == 7


def test_giant_tomato_regrows_and_harvest_scene_keeps_value(monkeypatch):
    field, tile = _farm()
    monkeypatch.setattr("world.farm.random.random", lambda: 0.0)
    field.plant(*tile, "tomato", True)
    field.plots[tile].stage = field.crops["tomato"].final_stage
    state = GameState()
    scene = PlayScene()
    scene.game = SimpleNamespace(state=state, sfx=SimpleNamespace(play=lambda name: None))
    scene.farm = field
    scene.crops = field.crops
    scene.items = ItemDB(ASSETS / "data" / "items.json")
    scene.inv = Inventory(state, scene.items)
    scene.player = Player(*tile)
    scene.particles = SimpleNamespace(burst=lambda *args, **kw: None)
    scene.floaters = []
    messages = []
    scene.toasts = SimpleNamespace(add=lambda message, icon=None: messages.append(message))
    scene._quest = lambda *args, **kw: None
    scene._finish_harvest([tile], "tomato", MiniResult(3, ""), instant=True)
    assert scene.inv.count("tomato") == 1
    assert scene.inv.sell_all_produce() == 2 * round(scene.items["tomato"].sell * 1.5)
    assert field.plots[tile].giant and field.plots[tile].crop == "tomato"
    assert any("raksasa" in message for message in messages)


def test_energy_capacity_doubles():
    assert ENERGY_MAX == 200 and FAINT_ENERGY == 120

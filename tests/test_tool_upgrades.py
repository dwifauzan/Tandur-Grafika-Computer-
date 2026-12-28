"""Pak Bara's forge: paying for tool levels, and what the better tools do."""
from types import SimpleNamespace

from config import ASSETS, ENERGY_COST, OBJECT_LIMITS, START_MAP, TOOL_UPGRADE_COST
from core.items import Inventory, ItemDB
from core.state import GameState
from entities.player import Player
from scenes.play import PlayScene
from vn.library import VNLibrary
from vn.runtime import VNRuntime
from world.farm import CAN, HOE, FarmField, load_crops
from world.tilemap import TileMap, load_object_defs


def _scene(**vars):
    state = GameState({"energy": 100, **vars})
    world = TileMap.load(START_MAP, load_object_defs(ASSETS / "data" / "objects.json"), OBJECT_LIMITS)
    scene = PlayScene()
    scene.game = SimpleNamespace(state=state, sfx=SimpleNamespace(play=lambda name: None))
    scene.map = world
    scene.crops = load_crops(ASSETS / "data" / "crops.json")
    scene.farm = FarmField(world, scene.crops)
    scene.items = ItemDB(ASSETS / "data" / "items.json")
    scene.inv = Inventory(state, scene.items)
    scene.player = Player(18, 26)
    scene.story = SimpleNamespace(drought=False)
    scene.toasts = SimpleNamespace(add=lambda *a: None)
    scene.hud = SimpleNamespace(exhausted=lambda: None)
    scene.particles = SimpleNamespace(burst=lambda *a, **kw: None)
    scene.events = []
    scene._quest = lambda event, amount=1, **kw: scene.events.append((event, amount, kw["kind"]))
    scene._sync_debt_vars = lambda: None
    scene.slot = 0
    scene._build_hotbar()
    return scene


def test_blacksmith_dialogue_takes_the_price_and_upgrades():
    scene = _scene(gold=TOOL_UPGRADE_COST[2] + 5)
    state = scene.game.state
    rt = VNRuntime(VNLibrary(ASSETS / "vn").load("bara_talk"), state,
                   emit=lambda name, *args: scene._handlers()[name](*args))
    rt.start()
    rt.advance()
    rt.advance()
    assert rt.mode == "choice" and "cangkul" in rt.choices[0].text
    rt.choose(0)
    assert state.get("hoe_level") == 2 and state.get("gold") == 5
    assert scene.hotbar[0].label == "Cangkul Baja" and scene.hotbar[0].icon == "icon_hoe_2"
    rt.advance()
    rt.advance()
    rt.choose(0)                                                # not enough for level 3: nothing is taken
    assert not state.get("upgrade_ok") and state.get("hoe_level") == 2 and state.get("gold") == 5


def test_upgrades_stop_at_the_top_level():
    scene = _scene(gold=10 ** 6, can_level=3)
    scene._on_upgrade_tool("can")
    assert not scene.game.state.get("upgrade_ok") and scene.inv.gold == 10 ** 6


def test_better_hoe_and_can_cover_more_tiles_for_the_same_energy():
    for level in (1, 2, 3):
        scene = _scene(hoe_level=level, can_level=level)
        for slot, kind in ((0, "hoe"), (1, "can")):
            before = scene.energy
            scene.slot = slot
            scene._use_tool_at((18, 26))
            assert before - scene.energy == ENERGY_COST[kind]
        assert len(scene.farm.plots) == level ** 2
        assert all(p.watered for p in scene.farm.plots.values())
        assert scene.events == [("action", level ** 2, "till"), ("action", level ** 2, "water")]


def test_area_tools_never_pick_ripe_neighbours_and_skip_finished_tiles():
    scene = _scene(can_level=3)
    for x in (17, 18, 19):
        scene.farm.till(x, 26)
    ripe = scene.farm.plots[(17, 26)]
    ripe.crop, ripe.stage = "turnip", scene.crops["turnip"].final_stage
    scene.farm.plots[(18, 26)].watered = True
    assert scene._tool_targets(CAN, 18, 26) == [(19, 26)]
    scene.slot = 1
    scene._use_tool_at((18, 26))                               # the middle is wet already; its dry neighbour still gets water
    assert scene.farm.plots[(19, 26)].watered and ripe.crop == "turnip" and scene.inv.count("turnip") == 0
    assert (18, 26) not in scene._tool_targets(HOE, 18, 26)

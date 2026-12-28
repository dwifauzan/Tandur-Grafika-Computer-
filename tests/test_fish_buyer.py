from types import SimpleNamespace

from config import ASSETS, OBJECT_LIMITS, START_MAP
from core.items import Inventory, ItemDB
from core.quests import QuestLog
from core.state import GameState
from scenes.play import PlayScene
from vn.library import VNLibrary
from vn.runtime import VNRuntime
from world.pathfind import find_path
from world.tilemap import TileMap, load_object_defs


def test_fish_buyer_is_reachable_by_the_river_with_valid_art_and_dialogue():
    world = TileMap.load(START_MAP, load_object_defs(ASSETS / "data" / "objects.json"), OBJECT_LIMITS)
    buyer = next(e for e in world.entities if e.get("id") == "naya")
    assert find_path(world, world.spawn, (buyer["x"], buyer["y"]), margin=60, max_nodes=100000)
    assert any(world.kind_at(buyer["x"] + dx, buyer["y"] + dy) == "water"
               for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    assert (ASSETS / "sprites" / "naya_down_idle_0.png").exists()
    assert (ASSETS / "sprites" / "portrait_naya_neutral.png").exists()
    VNLibrary(ASSETS / "vn").load(buyer["script"])


def test_dialogue_sells_only_fish_and_darto_keeps_crops():
    state = GameState()
    db = ItemDB(ASSETS / "data" / "items.json")
    inv = Inventory(state, db)
    inv.add("fish_nila", 2)
    inv.add("fish_mas", 1)
    inv.add("turnip", 3)
    play = PlayScene()
    play.game = SimpleNamespace(state=state, sfx=SimpleNamespace(play=lambda name: None))
    play.inv = inv
    play.story = SimpleNamespace(drought=False)
    messages, earnings = [], []
    play.toasts = SimpleNamespace(add=lambda message, icon=None: messages.append(message))
    play._quest = lambda event, amount=1, **kw: earnings.append((event, amount, kw))

    runtime = VNRuntime(VNLibrary(ASSETS / "vn").load("naya_talk"), state,
                        emit=lambda name, *args: play._handlers()[name](*args))
    runtime.start()
    runtime.advance()
    runtime.advance()
    assert runtime.mode == "choice"
    runtime.choose(0)
    assert state.get("last_fish_sale") == 2 * db["fish_nila"].sell + db["fish_mas"].sell
    assert "Tangkapan bagus" in runtime.text
    assert inv.count("fish_nila") == inv.count("fish_mas") == 0
    assert inv.count("turnip") == 3
    assert earnings == [("earn", state.get("last_fish_sale"), {"kind": "fish"})]

    inv.add("fish_lele")
    play._on_sell_all()
    assert inv.count("turnip") == 0
    assert inv.count("fish_lele") == 1
    assert state.get("last_sale") == 3 * db["turnip"].sell
    assert inv.gold == state.get("last_fish_sale") + state.get("last_sale")
    assert earnings[-1] == ("earn", state.get("last_sale"), {"kind": "produce"})


def test_fish_sales_do_not_complete_dartos_crop_sale_quest():
    quests = QuestLog(ASSETS / "data" / "quests.json", GameState())
    for qid in ("q_till", "q_plant", "q_water", "q_harvest"):
        quests.entries[qid] = {"status": "done", "p": [99]}
    quests.refresh()
    quests.notify("earn", 150, kind="fish")
    assert quests.status("q_sell") == "active"
    quests.notify("earn", 150, kind="produce")
    assert quests.status("q_sell") == "done"

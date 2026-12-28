"""Presents from quests, given to villagers, fill their hearts."""
import json
from types import SimpleNamespace

from config import ASSETS, BEST_FRIEND_GOLD, HEARTS_MAX, START_MAP
from core.items import Inventory, ItemDB
from core.quests import QuestLog
from core.state import GameState
from scenes.play import PlayScene
from vn.library import VNLibrary
from vn.runtime import VNRuntime

VILLAGERS = [e["id"] for e in json.loads(START_MAP.read_text(encoding="utf-8"))["entities"] if e["type"] == "npc"]


def _scene(**vars):
    scene = PlayScene()
    state = GameState(vars)
    scene.game = SimpleNamespace(state=state, sfx=SimpleNamespace(play=lambda name: None), vn=VNLibrary(ASSETS / "vn"))
    scene.items = ItemDB(ASSETS / "data" / "items.json")
    scene.inv = Inventory(state, scene.items)
    scene.quests = QuestLog(ASSETS / "data" / "quests.json", state)
    scene.toasts = SimpleNamespace(add=lambda *a: None)
    return scene


def _give(scene, npc):
    """Choose the first present in the menu; returns who answered."""
    scene.game.state.set("gift_to", npc)
    rt = VNRuntime(scene.game.vn.load("gift"), scene.game.state,
                   emit=lambda name, *args: scene._handlers()[name](*args))
    rt.start(npc)
    rt.advance()
    rt.choose(0)
    speaker, text = rt.speaker, rt.text
    rt.advance()
    assert rt.finished
    return speaker, text


def test_every_villager_has_one_favourite_and_three_different_answers():
    gifts = [i for i in _scene().items.items.values() if i.kind == "gift"]
    assert sorted(npc for i in gifts for npc in i.loved_by) == sorted(VILLAGERS)
    for npc in VILLAGERS:
        favourite = next(i.id for i in gifts if npc in i.loved_by)
        other = next(i.id for i in gifts if npc not in i.loved_by)
        scene = _scene(gold=0)
        state, answers = scene.game.state, []
        for item, hearts in ((other, 1), (favourite, 3), (favourite, HEARTS_MAX)):
            scene.inv.add(item)
            speaker, text = _give(scene, npc)
            assert speaker == npc and state.get(f"heart_{npc}") == hearts and not scene.inv.count(item)
            answers.append(text)
        assert len(set(answers)) == 3 and state.get("gold") == BEST_FRIEND_GOLD


def test_presents_are_offered_only_while_they_help():
    scene, wira = _scene(), SimpleNamespace(npc=SimpleNamespace(id="wira"))
    assert not scene._can_gift(wira)                                    # nothing to give
    scene.inv.add("gift_tea")
    assert scene._can_gift(wira) and not scene._can_gift(None) and not scene._can_gift(SimpleNamespace(npc=None))
    scene.game.state.set("heart_wira", HEARTS_MAX)
    assert not scene._can_gift(wira)                                    # already best friends: do not waste it


def test_quests_give_enough_presents_to_befriend_everyone():
    scene = _scene()
    supply = {}
    for q in scene.quests.defs.values():
        for item, n in q.reward["items"].items():
            if scene.items[item].kind == "gift":
                supply[item] = supply.get(item, 0) + n
    for item in supply:                                                 # two favourites and one other fill five hearts
        supply[item] -= 2 * len(scene.items[item].loved_by)
    assert min(supply.values()) >= 0 and sum(supply.values()) >= len(VILLAGERS)


def test_old_saves_receive_the_presents_of_finished_quests_once():
    scene = _scene(quests={"q_till": {"status": "done", "p": [6]}, "q_plant": {"status": "done", "p": [6]}})
    for _ in range(2):
        scene._gifts_for_old_saves()
        assert scene.inv.count("gift_tea") == 1 and scene.inv.count("gift_honey") == 1
        assert scene.inv.count("turnip_seed") == 0                      # already received back then

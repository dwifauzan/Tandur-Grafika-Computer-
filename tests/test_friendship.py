"""Every villager has a present of their own; players find them outdoors or earn them from quests."""
import json
from types import SimpleNamespace

from config import ASSETS, BEST_FRIEND_GOLD, GIFT_REGROW_DAYS, HEARTS_MAX, OBJECT_LIMITS, START_MAP
from core.items import Inventory, ItemDB
from core.quests import QuestLog
from core.state import GameState
from scenes.play import PlayScene
from vn.library import VNLibrary
from vn.runtime import VNRuntime
from world.chunks import BIOME_NAMES, ChunkWorld, gift_spots, ring_of
from world.tilemap import TileMap, load_object_defs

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


def test_every_villager_has_a_present_of_their_own_and_three_different_answers():
    gifts = [i for i in _scene().items.items.values() if i.kind == "gift"]
    assert sorted(i.loved_by for i in gifts) == sorted(VILLAGERS)               # nobody shares
    assert {i.found_in for i in gifts} == set(BIOME_NAMES)                      # every region has something to find
    for npc in VILLAGERS:
        own = next(i.id for i in gifts if i.loved_by == npc)
        other = next(i.id for i in gifts if i.loved_by != npc)
        scene = _scene(gold=0)
        state, answers = scene.game.state, []
        for item, hearts in ((other, 1), (own, 3), (own, HEARTS_MAX)):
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


def _reachable(world, start):
    seen, queue = {start}, [start]
    for x, y in queue:
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in seen and world.is_walkable(*n) and world.passable((x, y), n):
                seen.add(n)
                queue.append(n)
    return seen


def test_every_present_can_be_found_and_walked_to_close_to_the_village():
    anchor = TileMap.load(START_MAP, load_object_defs(ASSETS / "data" / "objects.json"), OBJECT_LIMITS)
    world, gifts = ChunkWorld(20240, load_object_defs(ASSETS / "data" / "objects.json"), anchor), [
        i for i in _scene().items.items.values() if i.kind == "gift"]
    for cx in range(-2, 5):
        for cy in range(-2, 5):
            world.reveal(cx, cy, animate=False)
    land, nearest = _reachable(world, tuple(world.spawn)), {}
    for ch in list(world.chunks.values()):
        spots = gift_spots(world, ch, gifts)
        assert spots == gift_spots(world, ch, gifts)                             # the same place after loading a save
        assert len(spots) == (sum(g.found_in == ch.biome for g in gifts) if ch.biome != "home" or (ch.cx + ch.cy) % 4 == 0 else 0)
        for item, x, y in spots:
            assert (x, y) in land and (x + 1, y + 1) not in world.blockers, (item, x, y)
            nearest[item] = min(nearest.get(item, 99), ring_of(ch.cx, ch.cy))
    assert len(nearest) == len(VILLAGERS) and max(nearest.values()) <= 1         # all of them before any fog has to lift


def test_a_present_grows_back_only_after_some_days():
    scene = _scene()
    scene.game.clock = SimpleNamespace(day=3)
    chunk = SimpleNamespace(cx=3, cy=1, biome="fields", visible=True, objects=[], entities=[])
    scene.map = SimpleNamespace(seed=1, blockers=set(), kind_at=lambda x, y: "grass", height_at=lambda x, y: 0)
    scene.ground_gifts, scene.interactables, scene.floaters = [], [], []
    scene.particles = SimpleNamespace(burst=lambda *a, **kw: None)
    scene._place_gifts([chunk])
    scene._place_gifts([chunk])                                                  # asking twice does not double them
    assert len(scene.ground_gifts) == len(scene.interactables) == 2
    item = scene.ground_gifts[0].item
    scene._pick_up_gift(scene.interactables[0])
    assert scene.inv.count(item) == 1 and len(scene.interactables) == 1
    for day, there in ((3, 1), (3 + GIFT_REGROW_DAYS - 1, 1), (3 + GIFT_REGROW_DAYS, 2)):
        scene.game.clock.day = day
        scene._place_gifts([chunk])
        assert len(scene.ground_gifts) == there


def test_old_saves_receive_the_presents_of_finished_quests_once():
    scene = _scene(quests={"q_till": {"status": "done", "p": [6]}, "q_plant": {"status": "done", "p": [6]}})
    for _ in range(2):
        scene._gifts_for_old_saves()
        assert scene.inv.count("gift_bell") == 1 and scene.inv.count("gift_tea") == 1
        assert scene.inv.count("turnip_seed") == 0                      # already received back then

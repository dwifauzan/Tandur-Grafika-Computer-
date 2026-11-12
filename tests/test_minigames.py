from config import ASSETS, OBJECT_LIMITS, START_MAP
from core.items import Inventory, ItemDB
from core.knowledge import Journal
from core.state import GameState
from minigames.logic import GAMES, CarrotRhythm, MiniInput, TomatoPick, TurnipPull
from world.farm import FarmField, load_crops
from world.tilemap import TileMap, load_object_defs

CROPS = load_crops(ASSETS / "data" / "crops.json")


def _farm():
    m = TileMap.load(START_MAP, load_object_defs(ASSETS / "data" / "objects.json"), OBJECT_LIMITS)
    inv = Inventory(GameState(), ItemDB(ASSETS / "data" / "items.json"))
    return m, FarmField(m, CROPS), inv


def test_turnip_skilled_play_gets_stars_and_idle_play_still_finishes():
    g = TurnipPull(seed=3)
    for _ in range(60 * 40):
        if g.done:
            break
        steer = max(-1.0, min(1.0, -g.needle * 6 - g.vel * 0.6))     # counter-steer toward the middle
        g.update(1 / 60, MiniInput(pull=True, steer=steer))
    assert g.done and g.result.stars >= 2

    idle = TurnipPull(seed=1)
    for _ in range(60 * 40):
        if idle.done:
            break
        idle.update(1 / 60, MiniInput(pull=False))            # never pulls: times out, never stuck
    assert idle.done and idle.result.stars == 1


def test_carrot_rhythm_timing():
    g = CarrotRhythm(seed=0)
    for _ in range(3):
        while abs(g.marker - 0.5) > 0.01:                       # wait for the marker to cross the centre
            g.update(1 / 240)
        g.press()
        while g.pause > 0:
            g.update(1 / 60)
    assert g.done and g.result.stars == 3 and g.results == ["perfect"] * 3

    miss = CarrotRhythm(seed=0)
    for _ in range(60 * 60):
        if miss.done:
            break
        miss.update(1 / 60)
    assert miss.done and miss.result.stars == 1


def test_tomato_pick_rules():
    g = TomatoPick(seed=5)
    for i, k in enumerate(g.kinds):
        if k == "red":
            g.pick(i)
    g.t = 100                                                   # yellow ones are ripe by now
    for i, k in enumerate(g.kinds):
        if k == "yellow":
            g.pick(i)
    assert g.done and g.result.stars == 3 and not g.result.bonus

    bad = TomatoPick(seed=5, block=True)
    for i, k in enumerate(bad.kinds):
        if k == "green":
            bad.pick(i)                                         # picking unripe ones is wrong
    bad.update(100.0)
    assert bad.done and bad.result.stars == 1 and "block_first" in bad.result.facts


def test_block_bonus_only_for_three_stars_in_block():
    g = TomatoPick(seed=2, block=True)
    g.t = 100
    for i in range(len(g.kinds)):
        if g.kinds[i] != "green":
            g.pick(i)
    assert g.result.stars == 3 and g.result.bonus


def test_find_block_and_quality_selling():
    m, f, inv = _farm()
    x, y = next((x, y) for y in range(m.height) for x in range(m.width) if m.kind_at(x, y) == "farmland")
    tiles = [(x + i, y + j) for i in (0, 1) for j in (0, 1)]
    for t in tiles:
        f.till(*t)
        f.plots[t].crop, f.plots[t].stage = "turnip", CROPS["turnip"].final_stage
    assert sorted(f.find_block(x, y)) == sorted(tiles)
    f.harvest(x, y)
    assert f.find_block(x + 1, y + 1) is None                   # one tile gone: no longer a full block

    inv.add("carrot", 1, 1)
    inv.add("carrot", 1, 3)
    assert inv.count("carrot") == 2
    assert inv.sell_all_produce() == 32 + round(32 * 1.5)


def test_journal_unlocks_once():
    j = Journal(ASSETS / "data" / "facts.json", GameState())
    assert [f.id for f in j.unlock(["turnip_first", "block_first", "nope"])] == ["turnip_first", "block_first"]
    assert j.unlock(["turnip_first"]) == []
    assert j.is_unlocked("block_first")


def test_every_minigame_fact_exists():
    j = Journal(ASSETS / "data" / "facts.json", GameState())
    for crop, cls in GAMES.items():
        for stars in (1, 3):
            g = cls(crop, block=True)
            g.finish(stars, "x")
            assert all(fid in j.facts for fid in g.result.facts)

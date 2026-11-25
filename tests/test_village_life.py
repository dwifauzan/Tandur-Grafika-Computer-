"""The lived-in valley: the story spine, villagers with schedules, animals (pure logic, no window)."""
import json

from config import ASSETS, OBJECT_LIMITS, START_MAP
from core.quests import load_quests
from core.state import GameState
from core.storyline import Storyline
from entities.critter import Bird, Butterfly, Chicken, Ctx, Duck, Pet, make
from entities.npc import NPC
from vn.library import VNLibrary
from world.pathfind import find_path, free
from world.tilemap import TileMap, load_object_defs

DEFS = load_object_defs(ASSETS / "data" / "objects.json")
STORY = ASSETS / "data" / "story.json"


def _map():
    return TileMap.load(START_MAP, DEFS, OBJECT_LIMITS)


class _Player:
    def __init__(self, gx, gy):
        self.gx, self.gy = gx, gy


# ---------------------------------------------------------------- story spine
def test_story_data_points_at_things_that_exist():
    beats = json.loads(STORY.read_text(encoding="utf-8"))
    quests = load_quests(ASSETS / "data" / "quests.json")
    lib = VNLibrary(ASSETS / "vn")
    npcs = {e["id"] for e in _map().entities if e["type"] == "npc"}
    acts = [b.get("act", 0) for b in beats]
    assert acts == sorted(acts), "beats must be listed in story order"
    for b in beats:
        for key in ("talk", "intro", "outro"):
            if b.get(key):
                lib.load(b[key])
        if b.get("at"):
            lib.load(b["at"]["script"])
        t = b.get("target", {})
        if "npc" in t:
            assert t["npc"] in npcs, b["id"]
        if b.get("talk"):
            assert "npc" in t, f"{b['id']}: a talk beat needs someone to talk to"
        if "quest" in b["done"]:
            assert b["done"]["quest"] in quests, b["id"]


def test_beats_begin_finish_and_wait_for_their_moment():
    s = GameState({})
    sl = Storyline(STORY, s)
    done = set()
    q = done.__contains__
    assert sl.current is None and sl.begin()["id"] == "b_wira" and sl.begin() is None      # begins exactly once
    assert sl.target() == ("npc", "wira") and sl.talk_script("wira") == "s_wira_meet"
    assert sl.talk_script("mira") is None and sl.finish_if_done(q) is None
    sl.talked("b_wira")
    assert sl.finish_if_done(q)["id"] == "b_wira" and sl.current is None
    assert sl.begin()["id"] == "b_till" and sl.talk_script("wira") is None                # back to small talk
    done.add("q_till")
    assert sl.finish_if_done(q)["id"] == "b_till"
    # skip ahead to the event day: it needs act 1 *and* a new morning
    s.set("beat", next(i for i, b in enumerate(sl.beats) if b["id"] == "b_chickens"))
    assert sl.begin(new_day=True) is None                    # still the prologue
    s.set("act", 1)
    assert sl.begin() is None                                # not in the middle of the day
    assert sl.begin(new_day=True)["id"] == "b_chickens"
    s.set("chickens_caught", 2)
    assert sl.finish_if_done(q) is None
    s.set("chickens_caught", 3)
    assert sl.finish_if_done(q)["id"] == "b_chickens"


def test_memory_compass_moves_to_the_next_unfound_trace():
    s = GameState({"act": 2})
    sl = Storyline(STORY, s)
    s.set("beat", next(i for i, b in enumerate(sl.beats) if b["id"] == "b_memories"))
    sl.begin()
    assert sl.target() == ("tile", (12, 10))
    s.set("mem_well", True)
    assert sl.target() == ("tile", (36, 26))


# ---------------------------------------------------------------- villagers
def test_everyone_can_reach_every_spot_of_their_day():
    m = _map()
    for e in m.entities:
        if e["type"] != "npc":
            continue
        spots = [(e["x"], e["y"])] + [(x, y) for _t, x, y, _f in e.get("schedule", [])]
        for a, b in zip(spots, spots[1:]):
            assert free(m, *b), (e["id"], b)
            assert find_path(m, a, b, margin=60, max_nodes=10 ** 6) is not None, (e["id"], a, b)


def test_paths_go_around_water_and_buildings():
    m = _map()
    path = find_path(m, (9, 9), (20, 12))                    # across the stream: only the plank bridge works
    assert path and (16, 12) in path and path[-1] == (20, 12)
    assert all(free(m, x, y) for x, y in path)
    assert find_path(m, (9, 9), (39, 6)) is None             # the middle of the pond


def test_npc_walks_its_schedule_and_waits_for_you():
    m = _map()
    wira = NPC(next(e for e in m.entities if e.get("id") == "wira"))
    wira.snap(400)
    assert (wira.gx, wira.gy) == (7.0, 19.0) and wira.spot_for(300)[:2] == (8, 19)     # before dawn: last night's spot
    far = _Player(40.0, 30.0)
    for _ in range(60 * 60):
        wira.update(1 / 60, m, 600, far)
    assert (round(wira.gx), round(wira.gy)) == (20, 22) and not wira.moving and wira.facing == "down"
    wira.update(1 / 60, m, 900, far)                         # the afternoon spot: he sets off
    x0 = wira.gx
    for _ in range(30):
        wira.update(1 / 60, m, 900, far)
    assert wira.moving and wira.gx != x0
    here = (wira.gx, wira.gy)
    for _ in range(30):
        wira.update(1 / 60, m, 900, _Player(wira.gx + 0.5, wira.gy))        # you step in front of him
    assert (wira.gx, wira.gy) == here and not wira.moving


# ---------------------------------------------------------------- animals
def test_animals_stay_where_they_belong():
    m = _map()
    ctx = Ctx(px=0.0, py=0.0)
    duck = Duck(38.0, 6.0, 2.5, 3)
    hen = Chicken(9.0, 27.0, 2.5, 5)
    for _ in range(60 * 90):
        duck.update(1 / 60, m, ctx)
        hen.update(1 / 60, m, ctx)
        assert m.kind_at(round(duck.gx), round(duck.gy)) == "water"
        assert m.is_walkable(hen.gx, hen.gy)
    assert (duck.gx, duck.gy) != (38.0, 6.0) and (hen.gx, hen.gy) != (9.0, 27.0)


def test_birds_fly_off_and_loose_chickens_run():
    m = _map()
    bird = Bird(20.0, 16.0, 4.0, 1)
    bird.update(1 / 60, m, Ctx(px=20.5, py=16.0))
    assert bird.state == "fly"
    landed = False
    for _ in range(600):
        bird.update(1 / 60, m, Ctx(px=20.5, py=16.0))
        landed = landed or (bird.state != "fly" and bird.h == 0.0 and m.is_walkable(bird.gx, bird.gy))
    assert landed
    hen = Chicken(15.0, 21.0, 2.0, 2, loose=True)
    assert hen.pettable == "Tangkap"
    d0 = abs(hen.gx - 13.5)
    for _ in range(40):
        hen.update(1 / 60, m, Ctx(px=13.5, py=21.0))
    assert abs(hen.gx - 13.5) > d0
    assert Butterfly(5, 5, 2, 1).pettable is None and isinstance(make("dog", 1, 1, 3, 0), Pet)


def test_the_dog_follows_after_a_pat_and_night_hides_butterflies():
    m = _map()
    dog = Pet(24.0, 20.0, 4.0, 1, "dog")
    dog.pet()
    ctx = Ctx(px=21.0, py=20.0)
    for _ in range(60 * 4):
        dog.update(1 / 60, m, ctx)
    assert abs(dog.gx - 21.0) < 2.0 and dog.friend > 0
    fly = Butterfly(9.0, 9.0, 2.0, 4)
    fly.update(1 / 60, m, Ctx(night=1.0))
    assert fly.hidden
    fly.update(1 / 60, m, Ctx(night=0.0))
    assert not fly.hidden


# ---------------------------------------------------------------- map
def test_new_ground_kinds_and_floating_things():
    m = _map()
    assert m.kind_at(24, 16) == "stone" and m.is_walkable(24, 17)
    assert m.kind_at(27, 29) == "paddy" and not m.is_walkable(27, 29) and m.is_walkable(29, 30)     # walk the dike
    assert m.kind_at(16, 12) == "planks" and m.kind_at(16, 11) == "water"
    for o in m.objects:
        wet = any(m.kind_at(*t) in ("water", "paddy") for t in o.tiles())
        assert wet == (o.definition.category == "water"), o.definition.name
    assert DEFS["windmill"].frames == 4 and DEFS["lamp_post"].lit == "lamp_post_on" and DEFS["bamboo"].sway > 2

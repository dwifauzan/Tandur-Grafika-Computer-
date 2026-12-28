"""Story acts, weather, height/stairs, and act-gated missions (pure logic, no window)."""
from config import ASSETS, OBJECT_LIMITS, START_MAP
from core.clock import DAYS_PER_SEASON
from core.quests import QuestLog
from core.state import GameState
from core.story import (AKAR, BERTAHAN, DROUGHT_DAYS, DROUGHT_PAID, EPILOG, KEMARAU, LENTERA, MEMORIES, PROLOG,
                        Story)
from core.storyline import Storyline
from vn.library import VNLibrary
from vn.runtime import VNRuntime
from world.atmosphere import weather_for
from world.chunks import CHUNK, ChunkWorld, generate_chunk
from world.tilemap import TileMap, load_object_defs


def _world(seed=7):
    defs = load_object_defs(ASSETS / "data" / "objects.json")
    return ChunkWorld(seed, defs, TileMap.load(ASSETS / "maps" / "farm.json", defs))


# ---------------------------------------------------------------- story
def test_acts_follow_the_game_from_arrival_to_the_festival():
    s = GameState({})
    st = Story(s)
    done = set()
    q = done.__contains__
    assert st.act == PROLOG
    assert st.advance(1, q) is None
    done.add("q_till")
    assert st.advance(1, q) == BERTAHAN
    done.add("q_first_pay")
    assert st.advance(3, q) == AKAR
    s.set("debt_paid", DROUGHT_PAID)
    assert st.advance(5, q, new_day=True) is None                     # the drought starts with a season
    day = 2 * DAYS_PER_SEASON + 1
    assert st.advance(day, q, new_day=True) == KEMARAU and st.drought
    assert st.drought_days_left(day + 2) == DROUGHT_DAYS - 2
    assert st.advance(day + DROUGHT_DAYS - 1, q, new_day=True) is None
    assert st.advance(day + DROUGHT_DAYS, q, new_day=True) == LENTERA
    s.set("debt_free", True)
    assert st.advance(day + DROUGHT_DAYS + 1, q) == EPILOG
    assert st.advance(day + DROUGHT_DAYS + 2, q) is None                # the end is the end


def test_drought_comes_even_if_the_player_pays_slowly():
    st = Story(GameState({"act": AKAR, "act_day": 5}))
    assert st.advance(1 + DAYS_PER_SEASON, lambda _: False, new_day=True) is None   # too soon, nothing paid
    late = 1 + DAYS_PER_SEASON * 5                                       # a season start, long after act 2 began
    st2 = Story(GameState({"act": AKAR, "act_day": 5}))
    assert st2.advance(late, lambda _: False, new_day=True) == KEMARAU


def test_endings_depend_on_how_you_played():
    s = GameState({"memories": len(MEMORIES)})
    assert Story(s).ending(200) == "penjaga"
    assert Story(GameState({"debt_missed_total": 2})).ending(200) == "gigih"
    assert Story(GameState({})).ending(5 * DAYS_PER_SEASON) == "cepat"
    assert Story(GameState({})).ending(15 * DAYS_PER_SEASON) == "tekun"


def test_each_memory_counts_once():
    st = Story(GameState({}))
    assert st.remember("well") and not st.remember("well") and not st.remember("nonsense")
    assert st.s.get("memories") == 1


# ---------------------------------------------------------------- weather
def test_weather_is_deterministic_and_follows_the_story():
    assert weather_for(3, 1, "Semi", BERTAHAN) == "clear"                # a calm first morning
    assert weather_for(3, 9, "Semi", PROLOG) == "fog"
    assert all(weather_for(3, d, "Panas", KEMARAU) == "clear" for d in range(2, 40))   # no rain in the drought
    days = [weather_for(5, d, "Semi", AKAR) for d in range(2, 200)]
    assert days == [weather_for(5, d, "Semi", AKAR) for d in range(2, 200)]
    assert "rain" in days and "clear" in days
    assert "snow" in [weather_for(5, d, "Dingin", AKAR) for d in range(2, 200)]


# ---------------------------------------------------------------- height
def test_hills_have_stairs_and_walls_block():
    seen_hill = False
    for cx in range(3, 12):
        gen = generate_chunk(11, cx, -1, "rocky")
        assert gen.ramps, "a hill without stairs can never be climbed"
        for (x, y), (dx, dy) in gen.ramps.items():
            assert gen.height[y][x] >= 1
            lx, ly = x + dx, y + dy
            assert gen.height[ly][lx] == gen.height[y][x] - 1, "a stair must lead exactly one level down"
        seen_hill = True
    assert seen_hill


def test_passable_only_through_stairs():
    w = _world()
    ch = w.reveal(3, -1, animate=False)
    assert ch.biome == "rocky"
    ox, oy = ch.cx * CHUNK, ch.cy * CHUNK
    (sx, sy), (dx, dy) = next((t, d) for t, d in ch.ramps.items() if ch.height[t[1]][t[0]] == 1)
    stair, landing = (ox + sx, oy + sy), (ox + sx + dx, oy + sy + dy)
    assert w.passable(landing, stair) and w.passable(stair, landing)
    walls = [(ox + x, oy + y) for y in range(CHUNK - 1) for x in range(CHUNK)
             if ch.height[y][x] == 1 and ch.height[y + 1][x] == 0 and (x, y) not in ch.ramps]
    assert walls
    x, y = walls[0]
    assert not w.passable((x, y + 1), (x, y))


def test_generated_landmarks_are_interactable_and_reachable():
    gen = generate_chunk(11, -2, 1, "falls")
    scripts = {e["script"] for e in gen.entities if e["type"] == "interact"}
    assert {"lentera", "@sit"} <= scripts
    assert any(c == "w" for row in gen.ground for c in row)
    assert any(h == 2 for row in gen.height for h in row)


# ---------------------------------------------------------------- missions
def test_act_gated_quests_wait_for_their_act():
    s = GameState({})
    q = QuestLog(ASSETS / "data" / "quests.json", s)
    q.entries["q_explore"] = {"status": "done", "p": [9]}
    q.refresh()
    assert q.status("q_drought") == "locked" and q.status("q_falls") == "locked"
    s.set("act", KEMARAU)
    q.refresh()
    assert q.status("q_drought") == "active" and q.status("q_falls") == "active"
    done, _ = q.notify("earn", 600)
    assert "q_drought" in [d.id for d in done]


def test_the_cooperative_epilogue_plays_from_festival_to_the_last_seed():
    """Walk every epilogue beat through its real dialogue, always picking the first menu option."""
    beats = Storyline(ASSETS / "data" / "story.json", GameState()).beats
    first = next(i for i, b in enumerate(beats) if b["id"] == "b_home")
    assert first == 20                                     # finished saves are parked here: it must stay in place
    s = GameState({"act": EPILOG, "beat": first, "beat_on": True, "gold": 600, "shared_water": True, "mem_tree": True})
    sl = Storyline(ASSETS / "data" / "story.json", s)
    lib = VNLibrary(ASSETS / "vn")
    done = {"q_coop"}

    def play(name):
        rt = VNRuntime(lib.load(name), s, loader=lib.load, emit=lambda e, *a: s.set("gave_ok", True))
        rt.start()
        for _ in range(200):
            if rt.finished:
                return
            rt.update(1.0)
            rt.advance() if rt.mode == "say" else rt.choose(0)
        raise AssertionError(f"{name} never ends")

    seen = []
    while sl.pending["id"] != "b_valley":
        sl.begin(new_day=True)
        b = sl.current
        for key in ("intro", "talk"):
            if b.get(key):
                play(b[key])
        sl.talked(b["id"])
        assert sl.finish_if_done(done.__contains__), b["id"]
        seen.append(b["id"])
    assert len(seen) == 8 and s.get("coop_founded") and s.get("coop_share") and s.get("gold") == 100


def test_reservoir_waits_until_you_can_afford_it():
    s = GameState({"gold": 499})
    rt = VNRuntime(VNLibrary(ASSETS / "vn").load("s_embung"), s)
    rt.start()
    while rt.mode == "say":
        rt.advance()
    rt.choose(0)
    assert s.get("gold") == 499 and not s.get("embung_done")


def test_sekar_only_comes_home_in_the_epilogue():
    world = TileMap.load(START_MAP, load_object_defs(ASSETS / "data" / "objects.json"), OBJECT_LIMITS)
    gated = [e for e in world.entities if e.get("min_act")]
    assert [e["id"] for e in gated] == ["sekar"] and gated[0]["min_act"] == EPILOG

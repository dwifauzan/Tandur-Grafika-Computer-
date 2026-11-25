import json
import pytest

from config import ASSETS, OBJECT_LIMITS, START_MAP
from core.state import GameState
from engine.iso import grid_to_world, world_to_grid
from core.clock import GameClock, DAY_END
from core.items import Inventory, ItemDB
from world.farm import CAN, HOE, FarmField, load_crops, preview, seed_tool, use_tool
from vn.library import VNLibrary
from vn.runtime import VNRuntime
from vn.script import VNSyntaxError, evaluate, parse, parse_condition
from world.tilemap import MapError, TileMap, load_object_defs

DEFS = load_object_defs(ASSETS / "data" / "objects.json")


def test_iso_roundtrip():
    for gx, gy in [(0, 0), (3, 7), (12.5, 4.25)]:
        wx, wy = grid_to_world(gx, gy, 32, 16)
        assert world_to_grid(wx, wy, 32, 16) == pytest.approx((gx, gy))


def test_start_map_loads_within_caps():
    m = TileMap.load(START_MAP, DEFS, OBJECT_LIMITS)
    assert m.is_walkable(*m.spawn)
    assert not m.is_walkable(-1, 0)           # outside the map
    assert not m.is_walkable(39, 6)           # pond centre is water


def test_object_caps_are_enforced(tmp_path):
    data = json.loads(START_MAP.read_text(encoding="utf-8"))
    path = tmp_path / "m.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(MapError, match="too many 'tree'"):
        TileMap.load(path, DEFS, {"tree": 1})


def test_overlapping_blockers_rejected(tmp_path):
    data = json.loads(START_MAP.read_text(encoding="utf-8"))
    data["objects"].append({"type": "rock", "x": 9, "y": 6})   # inside the house footprint
    path = tmp_path / "m.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(MapError, match="overlaps"):
        TileMap.load(path, DEFS, {})


def test_conditions():
    get = {"a": True, "n": 3}.get
    assert evaluate(parse_condition("a"), get)
    assert not evaluate(parse_condition("not a"), get)
    assert evaluate(parse_condition("n >= 3 and a"), get)
    assert evaluate(parse_condition("missing or n == 3"), get)
    assert not evaluate(parse_condition("n > 3"), get)


def test_parse_errors_have_line_numbers():
    with pytest.raises(VNSyntaxError, match=r"x:2: unknown label 'nowhere'"):
        parse("label start\ngoto nowhere\n", "x")
    with pytest.raises(VNSyntaxError, match="duplicate label"):
        parse("label a\nlabel a\n", "x")


def run(src, state=None, emitted=None):
    state = state or GameState()
    rt = VNRuntime(parse(src, "t"), state, emit=(lambda n, *a: emitted.append((n, a))) if emitted is not None else None)
    rt.start()
    return rt, state


def test_runtime_flow_and_choices():
    emitted = []
    rt, state = run(
        "label start\nbob: Hi {player_name}\nmenu\n* Yes -> y\n* No -> n\n"
        "label y\nset score += 2\nemit ping 7\nend\nlabel n\nset score = 9\n", emitted=emitted)
    assert rt.mode == "say" and rt.speaker == "bob" and rt.text == "Hi Nak"
    rt.advance()
    assert rt.mode == "choice" and [c.text for c in rt.choices] == ["Yes", "No"]
    rt.choose(0)
    assert rt.finished and state.get("score") == 2 and emitted == [("ping", (7,))]


def test_menu_option_conditions_and_actors():
    state = GameState({"gift": True})
    rt, _ = run("show bob at=left expr=happy\nmenu\n* A -> e if not gift\n* B -> e\nlabel e\nend\n", state)
    assert [c.text for c in rt.choices] == ["B"]
    assert rt.actors["bob"].slot == "left"


def test_infinite_loop_is_caught():
    with pytest.raises(RuntimeError, match="infinite loop"):
        run("label start\ngoto start\n")


def test_all_shipped_scripts_are_valid():
    """Every script parses, every speaker/portrait/background it references exists."""
    from PIL import Image
    lib = VNLibrary(ASSETS / "vn")
    sprites = {p.stem for p in (ASSETS / "sprites").glob("*.png")}
    for name in lib.all_script_names():
        script = lib.load(name)
        for node in script.nodes:
            if node.op == "say" and node.args["speaker"]:
                assert node.args["speaker"] in lib.characters, f"{name}:{node.line} unknown speaker"
            if node.op == "show":
                cdef = lib.characters[node.args["char"]]
                assert f"{cdef.portrait}_{node.args['expr']}" in sprites, f"{name}:{node.line} missing portrait"
            if node.op == "bg" and node.args["name"]:
                assert f"bg_{node.args['name']}" in sprites
            if node.op == "run":
                lib.load(node.args["script"])


def test_map_scripts_exist():
    lib = VNLibrary(ASSETS / "vn")
    m = TileMap.load(START_MAP, DEFS, OBJECT_LIMITS)
    for e in m.entities:
        if "script" in e and not e["script"].startswith("@"):      # "@sit" and friends are built-in actions
            lib.load(e["script"])


# ---------------------------------------------------------------- farming / clock
CROPS = load_crops(ASSETS / "data" / "crops.json")


def _farm():
    m = TileMap.load(START_MAP, DEFS, OBJECT_LIMITS)
    state = GameState()
    inv = Inventory(state, ItemDB(ASSETS / "data" / "items.json"))
    return m, FarmField(m, CROPS), inv


def _plot_tile(m):
    return next((x, y) for y in range(m.height) for x in range(m.width) if m.kind_at(x, y) == "farmland")


def test_till_only_on_farmland():
    m, f, inv = _farm()
    assert not f.till(0, 0).ok
    t = _plot_tile(m)
    assert f.till(*t).ok and not f.till(*t).ok


def test_full_crop_cycle_needs_watering():
    m, f, inv = _farm()
    x, y = _plot_tile(m)
    inv.add("turnip_seed", 1)
    use_tool(f, inv, HOE, x, y)
    assert use_tool(f, inv, seed_tool("turnip"), x, y).ok
    assert inv.count("turnip_seed") == 0
    for _ in range(5):                      # never watered -> never grows
        f.end_day()
    assert not f.is_ripe(x, y)
    for _ in range(sum(CROPS["turnip"].stage_days)):
        use_tool(f, inv, CAN, x, y)
        f.end_day()
    assert f.is_ripe(x, y)
    assert use_tool(f, inv, HOE, x, y).kind == "harvest"
    assert inv.count("turnip") == 1 and f.plots[(x, y)].crop is None


def test_regrowing_crop_stays_planted():
    m, f, inv = _farm()
    x, y = _plot_tile(m)
    inv.add("tomato_seed", 1)
    use_tool(f, inv, HOE, x, y)
    use_tool(f, inv, seed_tool("tomato"), x, y)
    for _ in range(sum(CROPS["tomato"].stage_days)):
        f.water(x, y)
        f.end_day()
    assert f.harvest(x, y).ok
    assert f.plots[(x, y)].crop == "tomato" and not f.is_ripe(x, y)
    for _ in range(CROPS["tomato"].regrow_days):
        f.water(x, y)
        f.end_day()
    assert f.is_ripe(x, y)


def test_plant_without_seed_fails_and_preview():
    m, f, inv = _farm()
    x, y = _plot_tile(m)
    f.till(x, y)
    assert not use_tool(f, inv, seed_tool("carrot"), x, y).ok
    assert preview(f, inv, seed_tool("carrot"), x, y) == "bad"
    assert preview(f, inv, HOE, 0, 0) == "info"


def test_sell_all_and_farm_roundtrip():
    m, f, inv = _farm()
    inv.add("carrot", 2)
    gold = inv.gold
    assert inv.sell_all_produce() == 2 * 32 and inv.gold == gold + 64
    f.till(*_plot_tile(m))
    f2 = FarmField(m, CROPS)
    f2.load_dict(f.to_dict())
    assert f2.plots.keys() == f.plots.keys()


def test_clock_day_cycle_and_tint():
    c = GameClock(300)
    assert c.clock_label == "06:00" and c.day == 1
    assert not c.update(100)
    assert c.update(300)                    # runs past midnight exactly once
    assert not c.update(1)
    c.next_day()
    assert c.day == 2 and c.clock_label == "06:00"
    noon = GameClock(300)
    noon.minutes = 12 * 60
    assert noon.tint() == (1.0, 1.0, 1.0, 1.0)


# ---------------------------------------------------------------- ui
def test_nine_borders_match_art_generator():
    import sys
    sys.path.insert(0, str(ASSETS.parent / "tools"))
    from art.ui import NINE
    from ui.nine import BORDERS
    assert NINE == BORDERS


def test_spring_settles_and_counter_rolls():
    from ui.anim import Counter, Spring
    s = Spring(0.0)
    s.target = 10.0
    for _ in range(240):
        s.update(1 / 60)
    assert abs(s.value - 10.0) < 0.05
    c = Counter(0)
    c.set(50)
    for _ in range(120):
        c.update(1 / 60)
    assert c.text == "50"


def test_energy_gating_constants():
    from config import ENERGY_COST, ENERGY_MAX, FAINT_ENERGY
    assert 0 < FAINT_ENERGY < ENERGY_MAX and all(v > 0 for v in ENERGY_COST.values())

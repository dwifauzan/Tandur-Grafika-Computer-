from collections import Counter
from types import SimpleNamespace

from config import ASSETS, OBJECT_LIMITS, START_MAP
from world.chunks import (CHUNK, CHUNK_CAPS, REVEAL_SECONDS, ChunkWorld, biome_for, generate_chunk, ring_of)
from world.tilemap import TileMap, load_object_defs
from world.world_renderer import _occludes_player

DEFS = load_object_defs(ASSETS / "data" / "objects.json")


def _world(seed=7):
    return ChunkWorld(seed, DEFS, TileMap.load(START_MAP, DEFS, OBJECT_LIMITS))


def test_generation_is_deterministic_and_seed_dependent():
    a, b = generate_chunk(7, 3, 1), generate_chunk(7, 3, 1)
    assert a.ground == b.ground and a.objects == b.objects
    assert any(generate_chunk(7, cx, 4).objects != generate_chunk(8, cx, 4).objects for cx in range(-3, 4))


def test_chunk_caps_and_clear_trails_everywhere():
    for seed in (1, 7, 99):
        for cx in range(-4, 8):
            for cy in range(-4, 8):
                gen = generate_chunk(seed, cx, cy)
                cats = Counter(DEFS[t].category for t, _, _ in gen.objects)
                for cat, cap in CHUNK_CAPS.items():
                    assert cats[cat] <= cap, (seed, cx, cy, cat, cats[cat])
                ox, oy = cx * CHUNK, cy * CHUNK
                blocked = {(x, y) for t, x, y in gen.objects if DEFS[t].blocking}
                assert len(blocked) == sum(1 for t, _, _ in gen.objects if DEFS[t].blocking)     # no overlaps
                for i in range(CHUNK):                      # the cross trail is always walkable: chunks connect
                    for x, y in ((ox + 7, oy + i), (ox + i, oy + 7), (ox + 8, oy + i), (ox + i, oy + 8)):
                        assert (x, y) not in blocked
                        assert gen.ground[y - oy][x - ox] not in "w"
                for t, x, y in gen.objects:
                    assert (gen.ground[y - oy][x - ox] == "w") == (DEFS[t].category == "water")   # only lily pads float


def test_negative_coordinates_and_fields_exist_near_home():
    gen = generate_chunk(7, -1, 1)
    assert gen.biome == "fields" and sum(r.count("f") for r in gen.ground) == 60
    w = _world()
    w.reveal(-1, 1, animate=False)
    assert w.kind_at(-16, 16) is not None
    assert w.in_bounds(-1, 16)


def test_anchor_is_visible_and_hidden_chunks_are_not():
    w = _world()
    assert w.in_bounds(9, 9) and w.kind_at(18, 25) == "farmland"
    assert not w.in_bounds(60, 10) and not w.is_walkable(60.0, 10.0)
    assert (18, 25) not in w.blockers and (12, 10) in w.blockers


def test_walking_to_the_edge_reveals_and_rings_lock():
    w = _world()
    started, locked = w.update(44.0, 20.0, 0.1, rings_open=1)
    assert any(c.cx == 3 for c in started) and not locked
    ch = w.chunks[(3, 1)]
    assert ch.state == "revealing" and w.in_bounds(50, 20)
    for _ in range(40):
        w.update(44.0, 20.0, 0.1)
    assert ch.state == "revealed" and ch.t >= REVEAL_SECONDS
    started, locked = w.update(70.0, 20.0, 0.1, rings_open=1)       # ring 2 is still locked
    assert locked and not any(ring_of(c.cx, c.cy) > 1 for c in started)
    assert not w.in_bounds(70, 20)
    started, _ = w.update(70.0, 20.0, 0.1, rings_open=2)
    assert started and w.in_bounds(70, 20)


def test_world_save_roundtrip():
    w = _world()
    w.reveal(3, 1, animate=False)
    w.reveal(-1, 1, animate=False)
    data = w.to_dict()
    w2 = _world()
    w2.load_dict(data)
    assert w2.to_dict() == data and w2.in_bounds(50, 20)


def test_biome_choice_is_stable():
    assert biome_for(5, 4, 4) == biome_for(5, 4, 4)
    assert biome_for(5, 1, 1) == "home"


def test_object_fades_only_when_in_front_of_player_and_covering_them():
    house = SimpleNamespace(w=86, h=87, ax=43, ay=64)
    assert _occludes_player(16, 15, house, 100, 100, 100, 85, 0)
    assert not _occludes_player(15, 16, house, 100, 100, 100, 85, 0)
    assert not _occludes_player(16, 15, house, 100, 100, 150, 85, 0)
    assert not _occludes_player(16, 15, house, 100, 100, 100, 130, 0)
    assert _occludes_player(16, 15, house, 100, 100, 146, 85, 5)

import json

from config import ASSETS
from core.debt import BASE_RATE, INSTALLMENT, LATE_FEE, MAX_RATE, START_DEBT, Debt
from core.quests import QuestLog
from core.save import SAVE_VERSION, SaveManager
from core.state import GameState


# ---------------------------------------------------------------- debt
def test_debt_pay_is_limited_by_gold_and_balance():
    s = GameState({"gold": 300})
    d = Debt(s)
    assert d.pay(500) == 300 and s.get("gold") == 0 and d.remaining == START_DEBT - 300
    assert d.pay(100) == 0
    s.set("gold", 10 ** 6)
    assert d.pay(10 ** 6) == START_DEBT - 300 and d.free and s.get("debt_free")


def test_season_with_payment_only_adds_interest():
    s = GameState({"gold": 1000, "debt_grace": 0})
    d = Debt(s)
    d.pay(INSTALLMENT)
    rep = d.new_season()
    assert not rep["missed"] and rep["fee"] == 0
    assert rep["interest"] == round((START_DEBT - INSTALLMENT) * BASE_RATE)
    assert d.season_paid == 0 and d.rate == BASE_RATE


def test_missing_the_installment_costs_a_fee_and_raises_the_rate():
    d = Debt(GameState({"gold": 100, "debt_grace": 0}))
    d.pay(100)                                       # paid less than the minimum
    rep = d.new_season()
    assert rep["missed"] and rep["shortfall"] == INSTALLMENT - 100
    assert rep["fee"] == round((INSTALLMENT - 100) * LATE_FEE)
    assert d.rate > BASE_RATE
    for _ in range(10):
        d.new_season()
    assert d.rate == MAX_RATE                        # capped: never spirals forever
    d.s.set("gold", 10 ** 6)
    d.pay(INSTALLMENT)
    assert d.new_season()["missed"] is False and d.rate == BASE_RATE


def test_paying_early_saves_interest():
    a, b = Debt(GameState({"gold": 5000, "debt_grace": 0})), Debt(GameState({"gold": 5000, "debt_grace": 0}))
    a.pay(2000)
    assert a.new_season()["interest"] < b.new_season()["interest"]


def test_no_collector_when_debt_free():
    d = Debt(GameState({"gold": 10 ** 6}))
    d.pay(10 ** 6)
    assert d.new_season() is None


def test_first_season_is_a_free_grace_period():
    d = Debt(GameState({"gold": 0}))
    rep = d.new_season()
    assert rep["grace"] and rep["interest"] == 0 and rep["fee"] == 0 and d.remaining == START_DEBT
    assert d.new_season()["interest"] > 0


# ---------------------------------------------------------------- quests
def _log(**vars):
    s = GameState(vars)
    return QuestLog(ASSETS / "data" / "quests.json", s), s


def test_quest_chain_unlocks_in_order_and_ignores_wrong_events():
    q, _ = _log()
    assert [d.id for d, _ in q.active()] == ["q_till"]
    q.notify("action", kind="plant")                  # wrong kind: no progress
    assert q.progress(q.defs["q_till"], 0)[0] == 0
    done, started = q.notify("action", 6, kind="till")
    assert [d.id for d in done] == ["q_till"] and {d.id for d in started} >= {"q_plant", "q_explore"}


def test_harvest_quest_respects_stars_and_crop():
    q, _ = _log()
    for qid in ("q_till", "q_plant", "q_water", "q_harvest"):
        q.entries[qid] = {"status": "done", "p": [99]}
    q.refresh()
    done, _ = q.notify("harvest", 3, crop="turnip", stars=2)
    assert not done and q.progress(q.defs["q_quality"], 0)[0] == 0
    q.notify("harvest", 3, crop="turnip", stars=3)
    assert q.status("q_quality") == "done"
    q.notify("harvest", 6, crop="carrot", stars=3)
    assert q.progress(q.defs["q_tomato"], 0)[0] == 0           # tomato only


def test_paid_total_reads_the_debt_state():
    q, s = _log()
    for qid in ("q_till", "q_plant", "q_water", "q_harvest", "q_sell"):
        q.entries[qid] = {"status": "done", "p": [99]}
    q.refresh()
    assert q.status("q_first_pay") == "active"
    s.set("debt_paid", 300)
    done, _ = q.recheck()
    assert [d.id for d in done] == ["q_first_pay"] and done[0].reward["rings"] == 2


def test_every_reward_ring_and_item_is_valid():
    q, _ = _log()
    items = json.loads((ASSETS / "data" / "items.json").read_text(encoding="utf-8"))
    ids = {i["id"] for i in items} if isinstance(items, list) else set(items)
    for d in q.defs.values():
        for item in d.reward.get("items", {}):
            assert item in ids, (d.id, item)
        assert d.objectives and all(o.n > 0 for o in d.objectives)


# ---------------------------------------------------------------- save files
def _data():
    return {"state": {"gold": 5}, "clock": {"day": 11, "minutes": 400.0}, "farm": [], "world": {"seed": 1, "revealed": []},
            "player": [9.0, 9.0]}


def test_save_roundtrip_and_info(tmp_path):
    sm = SaveManager(tmp_path / "slot1.json")
    assert sm.load() is None and sm.info() is None
    sm.save(_data())
    assert sm.load()["state"]["gold"] == 5 and sm.load()["version"] == SAVE_VERSION
    info = sm.info()
    assert info["day"] == 11 and info["season"] == "Panas" and info["gold"] == 5


def test_corrupt_save_falls_back_to_backup(tmp_path):
    sm = SaveManager(tmp_path / "slot1.json")
    sm.save(_data())
    second = _data()
    second["state"]["gold"] = 99
    sm.save(second)                                    # now slot1.bak holds the first one
    sm.path.write_text("{ not json", encoding="utf-8")
    assert sm.load()["state"]["gold"] == 5
    sm.backup.write_text("garbage", encoding="utf-8")
    assert sm.load() is None                           # nothing usable: a clean new game, no crash


def test_newer_or_incomplete_saves_are_refused(tmp_path):
    sm = SaveManager(tmp_path / "slot1.json")
    data = dict(_data(), version=SAVE_VERSION + 1)
    sm.path.write_text(json.dumps(data), encoding="utf-8")
    assert sm.load() is None
    sm.path.write_text(json.dumps({"version": 1, "state": {}}), encoding="utf-8")
    assert sm.load() is None


def test_save_never_leaves_a_temp_file(tmp_path):
    sm = SaveManager(tmp_path / "slot1.json")
    sm.save(_data())
    sm.save(_data())
    assert sorted(p.name for p in tmp_path.iterdir()) == ["slot1.bak", "slot1.json"]


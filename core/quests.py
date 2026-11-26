"""Data-driven missions. Add a quest = add an entry to assets/data/quests.json, no code needed.

Objective types (all counters except paid_total):
    action     kind = till | water | plant            (PlayScene reports each farm action)
    harvest    crop (optional), min_stars (optional)  (counts crops harvested)
    earn       gold earned by selling produce or fish
    discover   biome (optional)                       (new regions rising from the fog)
    memory     one of Sekar's memories found          (old objects in act 2+)
    sit        sat down on a viewpoint bench
    paid_total total debt repaid so far (read from GameState)

A quest may also wait for a story act ("min_act", see core/story.py).

Progress lives in GameState.vars["quests"], so it is saved with everything else.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Objective:
    type: str
    n: int
    kind: str | None = None
    crop: str | None = None
    biome: str | None = None
    min_stars: int = 0
    label: str = ""


@dataclass(frozen=True)
class QuestDef:
    id: str
    title: str
    desc: str
    giver: str
    chapter: int
    requires: tuple
    objectives: tuple
    reward: dict = field(default_factory=dict)
    lesson: str = ""
    min_act: int = 0


def load_quests(path) -> dict:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for q in raw:
        objs = tuple(Objective(o["type"], int(o["n"]), o.get("kind"), o.get("crop"), o.get("biome"),
                               int(o.get("min_stars", 0)), o.get("label", "")) for o in q["objectives"])
        out[q["id"]] = QuestDef(q["id"], q["title"], q["desc"], q.get("giver", "Papan Desa"), int(q.get("chapter", 1)),
                                tuple(q.get("requires", ())), objs, q.get("reward", {}), q.get("lesson", ""),
                                int(q.get("min_act", 0)))
    for q in out.values():
        for r in q.requires:
            if r not in out:
                raise ValueError(f"quest {q.id!r} requires unknown quest {r!r}")
    return out


class QuestLog:
    KEY = "quests"

    def __init__(self, path, state):
        self.defs = load_quests(path)
        self.state = state
        state.vars.setdefault(self.KEY, {})
        self.refresh()

    # -- state ----------------------------------------------------------------------------------
    @property
    def entries(self) -> dict:
        return self.state.vars.setdefault(self.KEY, {})

    def status(self, qid):
        e = self.entries.get(qid)
        return e["status"] if e else "locked"

    def refresh(self):
        """Start every quest whose prerequisites are done. Returns the newly started definitions."""
        started = []
        act = int(self.state.get("act", 0))
        for q in self.defs.values():
            if q.id not in self.entries and act >= q.min_act and all(self.status(r) == "done" for r in q.requires):
                self.entries[q.id] = {"status": "active", "p": [0] * len(q.objectives)}
                started.append(q)
        return started

    def active(self):
        return [(q, self.entries[q.id]) for q in self.defs.values() if self.status(q.id) == "active"]

    def done(self):
        return [q for q in self.defs.values() if self.status(q.id) == "done"]

    def progress(self, q, i):
        e = self.entries[q.id]
        obj = q.objectives[i]
        cur = int(self.state.get("debt_paid", 0)) if obj.type == "paid_total" else e["p"][i]
        return min(cur, obj.n), obj.n

    def fraction(self, q) -> float:
        parts = [min(1.0, self.progress(q, i)[0] / max(1, o.n)) for i, o in enumerate(q.objectives)]
        return sum(parts) / len(parts)

    # -- events -------------------------------------------------------------------------------------
    @staticmethod
    def _matches(obj: Objective, event, kw) -> bool:
        if obj.type != event:
            return False
        if obj.kind and obj.kind != kw.get("kind"):
            return False
        if obj.crop and obj.crop != kw.get("crop"):
            return False
        if obj.biome and obj.biome != kw.get("biome"):
            return False
        return kw.get("stars", 3) >= obj.min_stars

    def notify(self, event, amount=1, **kw):
        """Report something that happened. Returns (completed, started) quest definitions."""
        completed = []
        for q, e in self.active():
            for i, obj in enumerate(q.objectives):
                if self._matches(obj, event, kw):
                    e["p"][i] = min(obj.n, e["p"][i] + amount)
            if all(self.progress(q, i)[0] >= o.n for i, o in enumerate(q.objectives)):
                e["status"] = "done"
                completed.append(q)
        return completed, self.refresh()

    def recheck(self):
        """Re-evaluate quests that read GameState directly (paid_total)."""
        return self.notify("noop")

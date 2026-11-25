"""The main story as a chain of *beats*: at any moment there is exactly one thing the story wants from you.

A beat is data (assets/data/story.json), so the plot is written, not coded:

    id      unique name
    text    the objective shown at the top-left, next to the star
    act     the story act (core/story.py) that must have begun
    target  who or where the compass points: {"npc": id} | {"tile": [x, y]} | {"script": name, "tile": [x, y]}
            | {"memory": true} (the nearest of Sekar's traces you have not found yet)
    talk    VN script that plays instead of the usual chat when you talk to target.npc
    at      {"tile": [x, y], "r": 2.5, "script": name}: walking there starts a scene
    done    how it ends: {"talk": true} | {"quest": id} | {"flag": var} | {"var": name, "min": n} | {"act": n}
    intro   VN script played the moment the beat begins
    outro   VN script played when it ends
    morning true = it begins when you wake up (an "event day"), never in the middle of a day
    spawn   "chickens": the loose-chicken chase
    reward  {"gold": n, "items": {id: n}}

Progress is two GameState vars ("beat", "beat_on"), so it is saved with everything else.
"""
from __future__ import annotations

import json
from pathlib import Path

MEMORY_SPOTS = (("well", (12, 10)), ("windmill", (36, 26)), ("scarecrow", (26, 27)))


class Storyline:
    def __init__(self, path, state):
        self.beats = json.loads(Path(path).read_text(encoding="utf-8"))
        ids = [b["id"] for b in self.beats]
        if len(set(ids)) != len(ids):
            raise ValueError("story.json: duplicate beat id")
        self.s = state
        state.vars.setdefault("beat", 0)
        state.vars.setdefault("beat_on", False)

    # -- where are we -----------------------------------------------------------------------------
    @property
    def index(self) -> int:
        return int(self.s.get("beat", 0))

    @property
    def pending(self):
        """The next beat, started or not (None after the last one)."""
        i = self.index
        return self.beats[i] if i < len(self.beats) else None

    @property
    def current(self):
        """The beat you are on right now, or None while the story is waiting (for an act, for the morning)."""
        return self.pending if self.s.get("beat_on") else None

    def begin(self, new_day=False):
        """Start the pending beat if its time has come. Returns it once, at that moment."""
        b = self.pending
        if b is None or self.s.get("beat_on") or int(self.s.get("act", 0)) < int(b.get("act", 0)):
            return None
        if b.get("morning") and not new_day:
            return None
        self.s.set("beat_on", True)
        return b

    # -- how it ends ----------------------------------------------------------------------------------
    def is_done(self, beat, quest_done) -> bool:
        d = beat.get("done", {})
        if "quest" in d:
            return quest_done(d["quest"])
        if "flag" in d:
            return bool(self.s.get(d["flag"]))
        if "var" in d:
            return int(self.s.get(d["var"], 0) or 0) >= int(d.get("min", 1))
        if "act" in d:
            return int(self.s.get("act", 0)) >= int(d["act"])
        if d.get("talk"):
            return bool(self.s.get(f"talked_{beat['id']}"))
        return False

    def finish_if_done(self, quest_done):
        """Advance past the current beat when its condition holds. Returns the finished beat or None."""
        b = self.current
        if b is None or not self.is_done(b, quest_done):
            return None
        self.s.set("beat", self.index + 1)
        self.s.set("beat_on", False)
        return b

    def talk_script(self, npc_id):
        b = self.current
        if b and b.get("talk") and b.get("target", {}).get("npc") == npc_id and not self.s.get(f"talked_{b['id']}"):
            return b["talk"]
        return None

    def talked(self, beat_id):
        self.s.set(f"talked_{beat_id}", True)

    # -- the compass ----------------------------------------------------------------------------------
    def target(self):
        """('npc', id) | ('tile', (x, y)) | ('script', name, (x, y)) | None for the current beat."""
        b = self.current
        t = (b or {}).get("target")
        if not t:
            return None
        if "npc" in t:
            return ("npc", t["npc"])
        if t.get("memory"):
            for name, tile in MEMORY_SPOTS:
                if not self.s.get(f"mem_{name}"):
                    return ("tile", tile)
            return None
        if "script" in t:
            return ("script", t["script"], tuple(t.get("tile", (0, 0))))
        return ("tile", tuple(t["tile"]))

"""'Catatan Tani': farming facts the player unlocks by playing the minigames (stored in GameState)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Fact:
    id: str
    title: str
    text: str
    crop: str | None = None


class Journal:
    KEY = "facts"

    def __init__(self, path: Path, state):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.facts = {k: Fact(k, v["title"], v["text"], v.get("crop")) for k, v in raw.items()}
        self.state = state

    def unlocked_ids(self) -> list:
        return list(self.state.get(self.KEY, []) or [])

    def is_unlocked(self, fact_id) -> bool:
        return fact_id in self.unlocked_ids()

    def unlock(self, ids) -> list[Fact]:
        """Unlock facts; returns only the newly unlocked ones (in order)."""
        have = self.unlocked_ids()
        new = []
        for fid in ids:
            if fid in self.facts and fid not in have:
                have.append(fid)
                new.append(self.facts[fid])
        self.state.set(self.KEY, have)
        return new

    def all(self) -> list[Fact]:
        return list(self.facts.values())

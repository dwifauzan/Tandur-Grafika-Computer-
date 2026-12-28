"""Item database and the player's inventory (a thin view over GameState, so it saves for free)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    kind: str            # seed | produce | fish | gift
    buy: int = 0
    sell: int = 0
    desc: str = ""
    loved_by: str = ""   # gift: the villager whose work or past it belongs to
    found_in: str = ""   # gift: the biome where it can be picked up

    @property
    def icon(self) -> str:
        return f"icon_{self.id}"


class ItemDB:
    def __init__(self, path: Path):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.items = {k: ItemDef(k, v["name"], v["kind"], v.get("buy", 0), v.get("sell", 0), v.get("desc", ""),
                                 v.get("loved_by", ""), v.get("found_in", "")) for k, v in raw.items()}

    def __getitem__(self, item_id: str) -> ItemDef:
        return self.items[item_id]

    def name(self, item_id: str) -> str:
        return self.items[item_id].name if item_id in self.items else item_id

    def produce(self):
        return [i for i in self.items.values() if i.kind == "produce"]


STAR_MULT = {1: 1.0, 2: 1.25, 3: 1.5}       # sell price multiplier by harvest quality


class Inventory:
    """Item counts over GameState. Produce keeps its star quality and giant size; seeds are always 1 star."""
    PREFIX = "item_"

    def __init__(self, state, db: ItemDB):
        self.state = state
        self.db = db

    def _key(self, item_id, stars=1, giant=False):
        return self.PREFIX + item_id + ("" if stars == 1 else f"#{stars}") + ("#giant" if giant else "")

    def count(self, item_id: str) -> int:
        return sum(int(self.state.get(self._key(item_id, s, giant), 0))
                   for giant in (False, True) for s in (1, 2, 3))

    def breakdown(self, item_id: str) -> dict:
        return {s: sum(int(self.state.get(self._key(item_id, s, giant), 0)) for giant in (False, True))
                for s in (1, 2, 3)}

    def giant_count(self, item_id: str) -> int:
        return sum(int(self.state.get(self._key(item_id, s, True), 0)) for s in (1, 2, 3))

    def add(self, item_id: str, amount: int = 1, stars: int = 1, giant: bool = False) -> int:
        return self.state.add(self._key(item_id, stars, giant), amount)

    def remove(self, item_id: str, amount: int = 1) -> bool:
        if self.count(item_id) < amount:
            return False
        for giant in (False, True):               # keep the valuable giant crops until last
            for s in (1, 2, 3):
                key = self._key(item_id, s, giant)
                take = min(int(self.state.get(key, 0)), amount)
                if take:
                    self.state.add(key, -take)
                    amount -= take
                if not amount:
                    return True
        return True

    # -- money ---------------------------------------------------------------------
    @property
    def gold(self) -> int:
        return int(self.state.get("gold", 0))

    def sell_all(self, kind: str) -> int:
        """Sell all items of one kind; higher quality earns more."""
        total = 0
        for item in self.db.items.values():
            if item.kind != kind:
                continue
            for giant in (False, True):
                for s in (1, 2, 3):
                    key = self._key(item.id, s, giant)
                    n = int(self.state.get(key, 0))
                    if n:
                        total += n * round(item.sell * STAR_MULT[s]) * (2 if giant else 1)
                        self.state.set(key, 0)
        self.state.add("gold", total)
        return total

    def sell_all_produce(self) -> int:
        return self.sell_all("produce")

    def sell_all_fish(self) -> int:
        return self.sell_all("fish")

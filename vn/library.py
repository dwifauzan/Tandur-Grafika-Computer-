"""Loads and caches scripts and the character registry from assets/vn/."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from vn.script import Script, parse


@dataclass(frozen=True)
class CharacterDef:
    id: str
    name: str
    color: tuple          # name-plate accent (r, g, b) 0..1
    portrait: str         # sprite prefix: <portrait>_<expression>
    expressions: tuple

    def portrait_sprite(self, expr, atlas):
        for candidate in (f"{self.portrait}_{expr}", f"{self.portrait}_neutral"):
            if candidate in atlas:
                return atlas[candidate]
        return None


def _hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))


class VNLibrary:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._scripts: dict[str, Script] = {}
        raw = json.loads((self.root / "characters.json").read_text(encoding="utf-8"))
        self.characters = {
            cid: CharacterDef(cid, d["name"], _hex_rgb(d.get("color", "#d9c48a")), d.get("portrait", f"portrait_{cid}"),
                              tuple(d.get("expressions", ("neutral",))))
            for cid, d in raw.items()
        }

    def load(self, name: str) -> Script:
        if name not in self._scripts:
            path = self.root / "scripts" / f"{name}.vn"
            if not path.exists():
                raise FileNotFoundError(f"VN script not found: {path}")
            self._scripts[name] = parse(path.read_text(encoding="utf-8"), name)
        return self._scripts[name]

    def all_script_names(self):
        return sorted(p.stem for p in (self.root / "scripts").glob("*.vn"))

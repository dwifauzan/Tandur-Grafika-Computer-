"""Save / load: one JSON file per slot, written atomically with a rolling backup.

What is saved: GameState vars (gold, inventory, quests, debt, journal...), the clock, the farm plots, the
discovered chunks (the rest of the world is regenerated from the seed) and the player's tile.
A broken or newer file never crashes the game: load falls back to the backup, then to "no save".
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

SAVE_VERSION = 1
REQUIRED = ("version", "state", "clock", "farm", "world", "player")


def default_dir() -> Path:
    if os.environ.get("TANDUR_SAVE_DIR"):
        return Path(os.environ["TANDUR_SAVE_DIR"])
    base = os.environ.get("APPDATA") or os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    return Path(base) / "TANDUR"


class SaveManager:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else default_dir() / "slot1.json"
        self.backup = self.path.with_suffix(".bak")

    # -- writing ---------------------------------------------------------------------------------
    def save(self, data: dict) -> None:
        data = dict(data, version=SAVE_VERSION, saved_at=datetime.now().isoformat(timespec="seconds"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        if self.path.exists():
            shutil.copyfile(self.path, self.backup)
        os.replace(tmp, self.path)                         # atomic: a crash never leaves half a file

    # -- reading -----------------------------------------------------------------------------------
    @staticmethod
    def _read(path: Path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or any(k not in data for k in REQUIRED):
            return None
        if not isinstance(data["version"], int) or data["version"] > SAVE_VERSION:
            return None
        return data

    def load(self):
        """The save data, or None. Falls back to the backup if the main file is unreadable."""
        for p in (self.path, self.backup):
            if p.exists():
                data = self._read(p)
                if data:
                    return data
        return None

    def exists(self) -> bool:
        return self.load() is not None

    def info(self):
        """Small summary for the title screen, or None."""
        d = self.load()
        if not d:
            return None
        from core.clock import DAYS_PER_SEASON, SEASONS
        day = int(d["clock"].get("day", 1))
        return {"day": day, "season": SEASONS[((day - 1) // DAYS_PER_SEASON) % len(SEASONS)],
                "gold": int(d["state"].get("gold", 0)), "debt": int(d["state"].get("debt", 0)),
                "saved_at": d.get("saved_at", "")}

    def delete(self) -> None:
        for p in (self.path, self.backup, self.path.with_suffix(".tmp")):
            try:
                p.unlink()
            except OSError:
                pass


def make_snapshot(game, play) -> dict:
    return {
        "state": game.state.to_dict(),
        "clock": game.clock.to_dict(),
        "farm": play.farm.to_dict(),
        "world": play.map.to_dict(),
        "player": [round(play.player.gx, 2), round(play.player.gy, 2)],
    }

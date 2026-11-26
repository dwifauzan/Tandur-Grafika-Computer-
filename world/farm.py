"""Farming rules: tilling, watering, planting, growing, harvesting. Pure logic, no graphics.

Crop life cycle
    plant (stage 0) -> each *watered* night advances progress; when progress reaches
    stage_days[stage] the crop moves to the next stage -> final stage = ready to harvest.
    Unwatered days simply do not count (no wilting). Regrowing crops drop back to the
    last growth stage after harvest and need `regrow_days` watered nights again.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

GIANT_CHANCE = 0.10


@dataclass(frozen=True)
class CropDef:
    id: str
    name: str
    seed: str
    produce: str
    stage_days: tuple
    regrow_days: int | None = None

    @property
    def final_stage(self) -> int:
        return len(self.stage_days)          # N growth stages -> index N is the mature stage


def load_crops(path: Path) -> dict[str, CropDef]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: CropDef(k, v["name"], v["seed"], v["produce"], tuple(v["stage_days"]), v.get("regrow_days"))
            for k, v in raw.items()}


@dataclass
class Plot:
    watered: bool = False
    crop: str | None = None
    stage: int = 0
    progress: int = 0
    giant: bool = False


@dataclass(frozen=True)
class ActionResult:
    kind: str            # till | water | plant | harvest | none
    ok: bool
    message: str = ""
    item: str | None = None
    giant: bool = False


class FarmField:
    """All tilled plots on a map. A plot exists only once the soil has been tilled."""

    def __init__(self, tilemap, crops: dict[str, CropDef]):
        self.map = tilemap
        self.crops = crops
        self.plots: dict[tuple, Plot] = {}

    # -- queries ---------------------------------------------------------------------
    def is_farmable(self, x, y) -> bool:
        return self.map.kind_at(x, y) == "farmland" and (x, y) not in self.map.blockers

    def find_block(self, x, y):
        """A 2x2 block of ripe plots of the same crop that contains (x, y), or None."""
        crop = self.plots[(x, y)].crop if (x, y) in self.plots else None
        for ox in (0, -1):
            for oy in (0, -1):
                tiles = [(x + ox + i, y + oy + j) for i in (0, 1) for j in (0, 1)]
                if all(self.is_ripe(*t) and self.plots[t].crop == crop for t in tiles):
                    return tiles
        return None

    def plots_with_crops(self) -> int:
        return sum(1 for p in self.plots.values() if p.crop)

    def is_ripe(self, x, y) -> bool:
        plot = self.plots.get((x, y))
        return bool(plot and plot.crop and plot.stage >= self.crops[plot.crop].final_stage)

    # -- actions (each returns an ActionResult; nothing changes unless ok) ----------------
    def till(self, x, y) -> ActionResult:
        if not self.is_farmable(x, y):
            return ActionResult("till", False, "Hanya bisa mencangkul di dalam kebun.")
        if (x, y) in self.plots:
            return ActionResult("till", False, "Tanah ini sudah digemburkan.")
        self.plots[(x, y)] = Plot()
        return ActionResult("till", True)

    def water(self, x, y) -> ActionResult:
        plot = self.plots.get((x, y))
        if plot is None:
            return ActionResult("water", False, "Cangkul tanahnya dulu.")
        if plot.watered:
            return ActionResult("water", False, "Tanah ini sudah basah.")
        plot.watered = True
        return ActionResult("water", True)

    def plant(self, x, y, crop_id, has_seed: bool) -> ActionResult:
        plot = self.plots.get((x, y))
        if plot is None:
            return ActionResult("plant", False, "Cangkul tanahnya dulu.")
        if plot.crop is not None:
            return ActionResult("plant", False, "Sudah ada tanaman di sini.")
        if not has_seed:
            return ActionResult("plant", False, "Benihnya habis. Beli di Lapak Darto.")
        plot.crop, plot.stage, plot.progress = crop_id, 0, 0
        plot.giant = random.random() < GIANT_CHANCE
        return ActionResult("plant", True, item=self.crops[crop_id].seed)

    def harvest(self, x, y) -> ActionResult:
        if not self.is_ripe(x, y):
            return ActionResult("harvest", False)
        plot = self.plots[(x, y)]
        cdef = self.crops[plot.crop]
        giant = plot.giant
        if cdef.regrow_days:
            plot.stage = cdef.final_stage - 1
            plot.progress = cdef.stage_days[-1] - cdef.regrow_days
        else:
            plot.crop, plot.stage, plot.progress = None, 0, 0
            plot.giant = False
        return ActionResult("harvest", True, item=cdef.produce, giant=giant)

    # -- time ------------------------------------------------------------------------------
    def end_day(self) -> int:
        """Grow watered crops, dry every plot. Returns how many crops advanced a stage."""
        advanced = 0
        for plot in self.plots.values():
            if plot.crop and plot.watered:
                cdef = self.crops[plot.crop]
                if plot.stage < cdef.final_stage:
                    plot.progress += 1
                    if plot.progress >= cdef.stage_days[plot.stage]:
                        plot.stage += 1
                        plot.progress = 0
                        advanced += 1
            plot.watered = False
        return advanced

    # -- persistence -----------------------------------------------------------------------
    def to_dict(self):
        return [[x, y, p.watered, p.crop, p.stage, p.progress, p.giant] for (x, y), p in self.plots.items()]

    def load_dict(self, data):
        self.plots = {(x, y): Plot(w, c, s, pr, bool(extra[0]) if extra else False)
                      for x, y, w, c, s, pr, *extra in data}


# ---------------------------------------------------------------- hotbar tools
HOE, CAN = ("hoe", None), ("can", None)


def seed_tool(crop_id):
    return ("seed", crop_id)


def use_tool(field: FarmField, inventory, tool, x, y) -> ActionResult:
    """Apply a hotbar tool to a tile. Any tool harvests a ripe crop first (click to pick)."""
    if field.is_ripe(x, y):
        res = field.harvest(x, y)
        inventory.add(res.item, 1, giant=res.giant)
        return res
    kind, arg = tool
    if kind == "hoe":
        return field.till(x, y)
    if kind == "can":
        return field.water(x, y)
    if kind == "seed":
        seed = field.crops[arg].seed
        res = field.plant(x, y, arg, inventory.count(seed) > 0)
        if res.ok:
            inventory.remove(seed, 1)
        return res
    return ActionResult("none", False)


def preview(field: FarmField, inventory, tool, x, y) -> str:
    """'ok' if using the tool here would do something, 'bad' on farmland where it would not,
    'info' for non-farm tiles. Drives the cursor colour."""
    if not field.map.in_bounds(x, y) or not field.is_farmable(x, y):
        return "info"
    if field.is_ripe(x, y):
        return "ok"
    plot = field.plots.get((x, y))
    kind, arg = tool
    if kind == "hoe":
        return "ok" if plot is None else "bad"
    if kind == "can":
        return "ok" if plot and not plot.watered else "bad"
    if kind == "seed":
        return "ok" if plot and plot.crop is None and inventory.count(field.crops[arg].seed) > 0 else "bad"
    return "bad"

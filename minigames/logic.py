"""Harvest minigames as pure logic (no graphics, no input device): easy to test and to re-skin.

Each game is driven by update(dt, MiniInput) plus a few events (press / pick) and ends with a
MiniResult: 1-3 stars, a cause-and-effect message (the lesson), and the fact ids to unlock.
There is no failing: bad play only lowers the stars.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


@dataclass
class MiniInput:
    pull: bool = False        # action held (turnip)
    steer: float = 0.0        # -1..1 (turnip)


@dataclass
class MiniResult:
    stars: int
    message: str
    facts: list = field(default_factory=list)
    bonus: bool = False       # block harvest with 3 stars: one extra crop
    detail: dict = field(default_factory=dict)


class _Game:
    title = ""
    hint = ""

    def __init__(self, crop, block=False, seed=0):
        self.crop, self.block = crop, block
        self.rng = random.Random(seed)
        self.t = 0.0
        self.done = False
        self.result: MiniResult | None = None

    def finish(self, stars, message, **detail):
        facts = [f"{self.crop}_first"] + ([f"{self.crop}_perfect"] if stars == 3 else []) + (["block_first"] if self.block else [])
        self.result = MiniResult(stars, message, facts, bonus=stars == 3 and self.block, detail=detail)
        self.done = True


# ---------------------------------------------------------------- turnip: pull and balance
class TurnipPull(_Game):
    title = "Cabut Lobak"
    hint = "Tahan Spasi / klik untuk menarik. A/D atau gerakkan mouse agar jarum tetap di zona hijau."
    TIME_LIMIT = 28.0

    def __init__(self, crop="turnip", block=False, seed=0):
        super().__init__(crop, block, seed)
        self.zone = 0.22 if block else 0.30
        self.needle, self.vel = 0.0, 0.0
        self.progress = 0.0
        self.snaps = 0
        self.pull_time = self.good_time = 0.0
        self.pulling = False
        self._edge = False
        self._p1, self._p2 = self.rng.uniform(0, 6.28), self.rng.uniform(0, 6.28)

    @property
    def in_zone(self):
        return abs(self.needle) <= self.zone

    def update(self, dt, inp: MiniInput):
        if self.done:
            return
        self.t += dt
        self.pulling = inp.pull
        wind = math.sin(self.t * 1.7 + self._p1) * 0.9 + math.sin(self.t * 3.1 + self._p2) * 0.6
        self.vel += (wind * (1.0 + 1.6 * self.progress) + inp.steer * 7.0) * dt
        self.vel *= max(0.0, 1.0 - 2.0 * dt)
        self.needle += self.vel * dt
        if abs(self.needle) >= 0.96:
            self.needle = math.copysign(0.96, self.needle)
            self.vel *= -0.4
            if not self._edge:                       # root strained too far: it snaps a little
                self._edge = True
                self.snaps += 1
                self.progress = max(0.0, self.progress - 0.10)
        elif abs(self.needle) < 0.88:
            self._edge = False
        if self.pulling:
            self.pull_time += dt
            if self.in_zone:
                self.good_time += dt
                self.progress += 0.17 * dt
            else:
                self.progress = max(0.0, self.progress - 0.08 * dt)
        if self.progress >= 1.0:
            eff = self.good_time / max(self.pull_time, 1e-6)
            if self.snaps == 0 and eff >= 0.75:
                self.finish(3, "Dicabut pelan dan lurus, akar lobak tetap utuh.", snaps=self.snaps, eff=eff)
            elif self.snaps <= 1 and eff >= 0.5:
                self.finish(2, "Lumayan! Tapi akar sempat tegang. Tarik lebih pelan.", snaps=self.snaps, eff=eff)
            else:
                self.finish(1, "Terlalu kasar: ujung akar lobak patah. Cabut perlahan agar utuh.", snaps=self.snaps, eff=eff)
        elif self.t >= self.TIME_LIMIT:
            self.finish(1, "Waktu habis. Lobak akhirnya terangkat, tapi kurang rapi.", snaps=self.snaps)


# ---------------------------------------------------------------- carrot: rhythm pull
class CarrotRhythm(_Game):
    title = "Tarik Wortel"
    hint = "Tekan Spasi / klik tepat saat penanda melewati zona tengah."
    SPEEDS = (0.55, 0.75, 0.95)
    PAUSE = 0.7

    def __init__(self, crop="carrot", block=False, seed=0):
        super().__init__(crop, block, seed)
        self.perfect = 0.035 if block else 0.05
        self.good = 0.10 if block else 0.13
        self.round = 0
        self.results: list[str] = []
        self.rt = 0.0
        self.pause = 0.0
        self.last = None

    def speed(self):
        return self.SPEEDS[min(self.round, 2)] * (1.15 if self.block else 1.0)

    @property
    def marker(self) -> float:
        p = (self.rt * self.speed()) % 1.0
        return 2 * p if p < 0.5 else 2 - 2 * p

    def update(self, dt, inp=None):
        if self.done:
            return
        self.t += dt
        if self.pause > 0:
            self.pause -= dt
            if self.pause <= 0:
                self._next()
            return
        self.rt += dt
        if self.rt * self.speed() >= 2.0:            # let two full sweeps pass: counts as a miss
            self._score("miss")

    def press(self):
        if self.done or self.pause > 0:
            return
        d = abs(self.marker - 0.5)
        self._score("perfect" if d <= self.perfect else "good" if d <= self.good else "miss")

    def _score(self, kind):
        self.results.append(kind)
        self.last = kind
        self.pause = self.PAUSE

    def _next(self):
        self.round += 1
        self.rt = 0.0
        if self.round >= 3:
            pts = sum({"perfect": 2, "good": 1, "miss": 0}[r] for r in self.results)
            if pts >= 5:
                self.finish(3, "Ditarik tepat dan lurus. Wortel keluar utuh!", points=pts)
            elif pts >= 3:
                self.finish(2, "Bagus. Tarik lurus ke atas agar wortel tidak patah.", points=pts)
            else:
                self.finish(1, "Wortel ditarik miring dan sebagian patah. Tarik lurus ke atas!", points=pts)


# ---------------------------------------------------------------- tomato: pick the ripe ones
class TomatoPick(_Game):
    title = "Petik Tomat"
    hint = "Pilih tomat yang sudah MERAH. Kuning akan matang sebentar lagi, hijau belum matang."
    RIPEN_AT = 6.0

    def __init__(self, crop="tomato", block=False, seed=0):
        super().__init__(crop, block, seed)
        reds, yellows, greens = (4, 3, 3) if block else (3, 2, 3)
        kinds = ["red"] * reds + ["yellow"] * yellows + ["green"] * greens
        self.rng.shuffle(kinds)
        self.kinds = kinds
        self.ripe_at = {i: self.RIPEN_AT + self.rng.uniform(0, 2.5) for i, k in enumerate(kinds) if k == "yellow"}
        self.picked = [False] * len(kinds)
        self.good = self.wrong = 0
        self.time_limit = 22.0 if block else 18.0
        self.last = None            # ("good"|"wrong", index)

    @property
    def targets(self):
        return sum(1 for k in self.kinds if k != "green")

    def color(self, i):
        k = self.kinds[i]
        if k == "yellow" and self.t >= self.ripe_at[i]:
            return "red"
        return k

    def update(self, dt, inp=None):
        if self.done:
            return
        self.t += dt
        if self.good >= self.targets or self.t >= self.time_limit:
            self._end()

    def pick(self, i):
        if self.done or not 0 <= i < len(self.kinds) or self.picked[i]:
            return
        self.picked[i] = True
        if self.color(i) == "red":
            self.good += 1
            self.last = ("good", i)
        else:
            self.wrong += 1
            self.last = ("wrong", i)
        if self.good >= self.targets:
            self._end()

    def _end(self):
        if self.done:
            return
        if self.good == self.targets and self.wrong == 0:
            self.finish(3, "Semua dipetik saat merah dan matang. Manis dan segar!", good=self.good, wrong=self.wrong)
        elif self.good >= math.ceil(self.targets * 0.6) and self.wrong <= 1:
            self.finish(2, "Hampir sempurna. Sabar menunggu tomat matang untuk rasa terbaik.", good=self.good, wrong=self.wrong)
        elif self.wrong:
            self.finish(1, "Tomat hijau dipetik terlalu dini: rasanya asam dan keras. Tunggu sampai merah.", good=self.good, wrong=self.wrong)
        else:
            self.finish(1, "Banyak tomat matang yang terlewat. Petik saat merah sebelum terlalu masak.", good=self.good, wrong=self.wrong)


GAMES = {"turnip": TurnipPull, "carrot": CarrotRhythm, "tomato": TomatoPick}


def create(crop, block=False, seed=0):
    return GAMES.get(crop, TurnipPull)(crop, block, seed)

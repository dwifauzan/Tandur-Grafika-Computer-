"""The inheritance debt: a season-by-season financial-literacy lesson, as plain rules over GameState.

* You owe START_DEBT to Pak Rentenir. Pay any time (talk to him); no payment is ever forced.
* At the start of every season he checks that you paid at least the minimum installment during the
  season that just ended. If not: a late fee, a higher interest rate, and an unpleasant visit.
* Interest is added every season on what you still owe, so paying early saves money.
* Nothing here ends the game. The worst case is a bigger debt and a lesson about interest.
"""
from __future__ import annotations

from core.clock import DAYS_PER_SEASON

START_DEBT = 6000
INSTALLMENT = 300          # minimum to pay per season (a season is 10 days)
BASE_RATE = 0.05           # interest per season on the remaining debt
RATE_STEP = 0.01           # added to the rate for every missed season
MAX_RATE = 0.09
LATE_FEE = 0.10            # of the unpaid part of the installment


class Debt:
    def __init__(self, state):
        self.s = state
        v = state.vars
        v.setdefault("debt", START_DEBT)
        v.setdefault("debt_start", START_DEBT)
        v.setdefault("debt_paid", 0)            # total ever paid
        v.setdefault("debt_season_paid", 0)     # paid during the current season
        v.setdefault("debt_missed", 0)          # consecutive missed seasons
        v.setdefault("debt_rate", BASE_RATE)
        v.setdefault("debt_grace", 1)           # seasons with no interest or fee: learning time

    # -- reads --------------------------------------------------------------------------------
    @property
    def remaining(self) -> int:
        return int(self.s.get("debt", 0))

    @property
    def free(self) -> bool:
        return self.remaining <= 0

    @property
    def rate(self) -> float:
        return float(self.s.get("debt_rate", BASE_RATE))

    @property
    def season_paid(self) -> int:
        return int(self.s.get("debt_season_paid", 0))

    @property
    def minimum(self) -> int:
        return min(INSTALLMENT, self.remaining)

    @property
    def season_left(self) -> int:
        """Still to pay this season to avoid a late fee."""
        return max(0, self.minimum - self.season_paid)

    @property
    def paid_fraction(self) -> float:
        start = max(1, int(self.s.get("debt_start", START_DEBT)))
        return min(1.0, int(self.s.get("debt_paid", 0)) / start)

    @staticmethod
    def days_until_visit(day: int) -> int:
        """Days until the next season starts (the day Pak Rentenir does his rounds)."""
        return DAYS_PER_SEASON - ((day - 1) % DAYS_PER_SEASON)

    # -- actions ------------------------------------------------------------------------------------
    def pay(self, amount: int) -> int:
        """Pay up to `amount` (limited by gold and by what is owed). Returns what was actually paid."""
        gold = int(self.s.get("gold", 0))
        paid = max(0, min(int(amount), gold, self.remaining))
        if paid:
            self.s.set("gold", gold - paid)
            self.s.set("debt", self.remaining - paid)
            self.s.add("debt_paid", paid)
            self.s.add("debt_season_paid", paid)
            if self.remaining <= 0:
                self.s.set("debt_free", True)
        return paid

    def new_season(self):
        """Called once when a season ends. Returns a report dict, or None when debt free."""
        if self.free:
            return None
        before = self.remaining
        if int(self.s.get("debt_grace", 0)) > 0:           # masa tenggang: the first season is free
            self.s.set("debt_grace", int(self.s.get("debt_grace")) - 1)
            self.s.set("debt_season_paid", 0)
            return {"interest": 0, "fee": 0, "missed": False, "grace": True, "shortfall": 0,
                    "remaining": self.remaining, "rate": self.rate, "minimum": self.minimum}
        owed_min = min(INSTALLMENT, before)
        shortfall = max(0, owed_min - self.season_paid)
        interest = round(before * self.rate)
        self.s.set("debt", before + interest)
        fee = 0
        if shortfall:
            fee = round(shortfall * LATE_FEE)
            self.s.add("debt", fee)
            self.s.add("debt_missed", 1)
            self.s.set("debt_rate", min(MAX_RATE, round(self.rate + RATE_STEP, 4)))
        else:
            self.s.set("debt_missed", 0)
            self.s.set("debt_rate", BASE_RATE)
        self.s.set("debt_season_paid", 0)
        return {"grace": False, "interest": interest, "fee": fee, "missed": bool(shortfall), "shortfall": shortfall,
                "remaining": self.remaining, "rate": self.rate, "minimum": self.minimum}

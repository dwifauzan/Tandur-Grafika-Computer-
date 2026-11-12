"""In-game time: minutes of the day, day counter, season, and the sky tint for that moment."""
from __future__ import annotations

DAY_START = 6 * 60          # you wake at 06:00
DAY_END = 24 * 60           # past midnight you collapse and sleep
DAYS_PER_SEASON = 10        # a short season keeps the debt feedback loop tight (a year = 40 days)
SEASONS = ("Semi", "Panas", "Gugur", "Dingin")

# (minute, (r, g, b)) keyframes for the world tint. Everything in between is interpolated.
_TINT = [
    (6 * 60, (0.93, 0.82, 0.80)),     # cold pink dawn
    (8 * 60, (1.00, 0.97, 0.90)),
    (12 * 60, (1.00, 1.00, 1.00)),
    (17 * 60, (1.00, 0.96, 0.86)),
    (18 * 60 + 30, (1.00, 0.76, 0.58)),   # golden hour
    (20 * 60, (0.70, 0.60, 0.80)),        # dusk
    (21 * 60 + 30, (0.48, 0.52, 0.78)),
    (24 * 60, (0.40, 0.45, 0.74)),        # night
]


class GameClock:
    def __init__(self, real_seconds_per_day: float = 300.0):
        self.day = 1
        self.minutes = float(DAY_START)
        self.rate = (DAY_END - DAY_START) / real_seconds_per_day   # game minutes per real second

    def update(self, dt: float) -> bool:
        """Advance time. Returns True once when the day runs out (midnight)."""
        if self.minutes >= DAY_END:
            return False
        self.minutes += dt * self.rate
        if self.minutes >= DAY_END:
            self.minutes = float(DAY_END)
            return True
        return False

    def next_day(self) -> None:
        self.day += 1
        self.minutes = float(DAY_START)

    # -- display -------------------------------------------------------------------
    @property
    def hour(self) -> int:
        return int(self.minutes // 60) % 24

    @property
    def clock_label(self) -> str:
        total = int(self.minutes) % (24 * 60)
        return f"{total // 60:02d}:{(total % 60) // 10 * 10:02d}"      # 10-minute steps

    @property
    def season(self) -> str:
        return SEASONS[((self.day - 1) // DAYS_PER_SEASON) % len(SEASONS)]

    @property
    def day_of_season(self) -> int:
        return (self.day - 1) % DAYS_PER_SEASON + 1

    @property
    def year(self) -> int:
        return (self.day - 1) // (DAYS_PER_SEASON * len(SEASONS)) + 1

    @property
    def date_label(self) -> str:
        return f"Musim {self.season}, Hari {self.day_of_season}"

    @property
    def full_label(self) -> str:
        return f"Tahun {self.year}, Musim {self.season}, Hari {self.day_of_season}"

    def tint(self):
        """World tint (r, g, b, a) for the current time of day."""
        m = min(max(self.minutes, _TINT[0][0]), _TINT[-1][0])
        for (m0, c0), (m1, c1) in zip(_TINT, _TINT[1:]):
            if m0 <= m <= m1:
                t = (m - m0) / (m1 - m0)
                return tuple(c0[i] + (c1[i] - c0[i]) * t for i in range(3)) + (1.0,)
        return (*_TINT[-1][1], 1.0)

    # -- persistence -----------------------------------------------------------------
    def to_dict(self):
        return {"day": self.day, "minutes": self.minutes}

    def load_dict(self, data):
        self.day, self.minutes = int(data["day"]), float(data["minutes"])

"""The arc of the game as a small state machine over GameState: six acts from arrival to the festival.

Acts change what the world looks like (fog, drought, lanterns), which missions are offered, and which
cutscene plays on waking. Everything lives in GameState, so it is saved with the rest.
"""
from __future__ import annotations

from core.clock import DAYS_PER_SEASON

PROLOG, BERTAHAN, AKAR, KEMARAU, LENTERA, EPILOG = range(6)
ACTS = [
    ("Prolog", "Kedatangan"),
    ("Babak 1", "Bertahan"),
    ("Babak 2", "Akar"),
    ("Babak 3", "Kemarau"),
    ("Babak 4", "Lentera"),
    ("Epilog", "Festival Panen"),
]
DROUGHT_DAYS = DAYS_PER_SEASON        # the dry spell lasts exactly one season
DROUGHT_PAID = 1500                   # ...and begins once this much of the debt is paid
DROUGHT_LATEST = 3 * DAYS_PER_SEASON  # ...or this many days into Babak 2, whichever comes first
DROUGHT_PRICE_BONUS = 0.25            # scarcity: produce sells for more while the valley is dry
DROUGHT_WATER_COST = 1                # extra energy per watering
MEMORIES = ("scarecrow", "well", "windmill", "tree", "lantern")

# What goes through your head when you sit down for a while. {act: [lines]}; night lines are separate.
THOUGHTS = {
    PROLOG: ["Sunyi. Tapi bukan sunyi yang kosong. Lebih seperti tanah yang sedang menahan napas.",
             "Bibi Sekar pernah duduk di sini juga, barangkali. Memandang hal yang sama."],
    BERTAHAN: ["Enam ribu keping. Angka itu terasa lebih kecil kalau dipecah jadi musim demi musim.",
               "Tangan pegal, tapi tunas pertama itu milikku sendiri."],
    AKAR: ["Dulu aku cuma numpang lewat. Sekarang orang di sini tahu namaku.",
           "Akar tidak terlihat, tapi dialah yang membuat pohon tetap berdiri saat angin datang."],
    KEMARAU: ["Langit biru tanpa awan. Dulu itu kabar baik.",
              "Tabungan bukan untuk hari cerah. Tabungan itu untuk hari seperti ini.",
              "Sungai surut, tapi belum habis. Aku juga belum."],
    LENTERA: ["Hujan pertama setelah kemarau baunya lain. Seperti tanah yang memaafkan.",
              "Lentera-lentera itu bukan untuk menerangi jalan pergi. Mereka menandai jalan pulang."],
    EPILOG: ["Utang sudah lunas. Yang tersisa hanya ladang, musim, dan pilihan-pilihanku sendiri.",
             "Bebas itu ternyata tenang. Bukan sorak-sorai, tapi napas yang panjang."],
}
NIGHT_THOUGHTS = ["Bintang di sini lebih banyak daripada di kota. Atau mungkin aku baru sempat melihatnya.",
                  "Jendela-jendela menyala satu per satu. Setiap cahaya itu satu keluarga yang bertahan.",
                  "Besok tanah itu masih ada. Itu sudah cukup alasan untuk tidur nyenyak."]


class Story:
    def __init__(self, state):
        self.s = state
        v = state.vars
        v.setdefault("act", PROLOG)
        v.setdefault("act_day", 1)
        v.setdefault("memories", 0)
        v.setdefault("debt_missed_total", 0)

    @property
    def act(self) -> int:
        return int(self.s.get("act", PROLOG))

    @property
    def title(self) -> str:
        head, name = ACTS[self.act]
        return f"{head}: {name}"

    @property
    def drought(self) -> bool:
        return self.act == KEMARAU

    def drought_days_left(self, day) -> int:
        return max(0, int(self.s.get("drought_until", 0)) - day) if self.drought else 0

    def _set(self, act, day):
        self.s.set("act", act)
        self.s.set("act_day", day)
        if act == KEMARAU:
            self.s.set("drought_until", day + DROUGHT_DAYS)
        if act == EPILOG:
            self.s.set("ending", self.ending(day))
        return act

    def ending(self, day) -> str:
        """Which epilogue you earned: it depends on how you played, not just that you finished."""
        if int(self.s.get("memories", 0)) >= len(MEMORIES):
            return "penjaga"            # you learned Sekar's whole story
        if int(self.s.get("debt_missed_total", 0)) >= 2:
            return "gigih"              # stumbled, kept going
        if day <= 6 * DAYS_PER_SEASON:
            return "cepat"              # disciplined and fast
        return "tekun"

    def advance(self, day, quest_done, new_day=False):
        """Move to the next act if its condition holds. quest_done(qid) -> bool. Returns the new act or None."""
        act = self.act
        if act >= EPILOG:
            return None
        if self.s.get("debt_free"):
            return self._set(EPILOG, day)
        if act == PROLOG and (day >= 2 or quest_done("q_till")):
            return self._set(BERTAHAN, day)
        if act == BERTAHAN and quest_done("q_first_pay"):
            return self._set(AKAR, day)
        if act == AKAR and new_day and (day - 1) % DAYS_PER_SEASON == 0:
            waited = day - int(self.s.get("act_day", day))
            if int(self.s.get("debt_paid", 0)) >= DROUGHT_PAID or waited >= DROUGHT_LATEST:
                return self._set(KEMARAU, day)
        if act == KEMARAU and new_day and day >= int(self.s.get("drought_until", day)):
            return self._set(LENTERA, day)
        return None

    def thought(self, minutes, rng) -> str:
        if minutes >= 19 * 60:
            return rng.choice(NIGHT_THOUGHTS)
        return rng.choice(THOUGHTS[self.act])

    def remember(self, name) -> bool:
        """Record one of Sekar's memories. Returns True the first time."""
        key = f"mem_{name}"
        if name not in MEMORIES or self.s.get(f"{key}_counted"):
            return False
        self.s.set(f"{key}_counted", True)
        self.s.add("memories", 1)
        return True

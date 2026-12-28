"""Build the short sound effects in assets/audio/sfx from code (the game plays them by file name).

    python tools/gen_sfx.py
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

RATE = 22050


def _t(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def tone(seconds, start_hz, end_hz=None, decay=6.0, overtone=0.25):
    """A plucked note that may slide from start_hz to end_hz."""
    t = _t(seconds)
    hz = np.linspace(start_hz, end_hz or start_hz, len(t))
    phase = 2 * np.pi * np.cumsum(hz) / RATE
    return (np.sin(phase) + overtone * np.sin(2 * phase)) * np.exp(-decay * t / seconds) * np.minimum(t / 0.004, 1)


def noise(seconds, smooth, decay=5.0, attack=0.004, seed=1):
    """Hiss; a larger `smooth` (samples averaged) makes it duller, like soil instead of water."""
    t = _t(seconds)
    raw = np.random.default_rng(seed).uniform(-1, 1, len(t) + smooth)
    soft = np.convolve(raw, np.ones(smooth) / smooth, "same")[:len(t)]
    return soft / np.abs(soft).max() * np.exp(-decay * t / seconds) * np.minimum(t / attack, 1)


def mix(*parts):
    """parts: (start second, volume, samples)."""
    out = np.zeros(max(round(at * RATE) + len(s) for at, _v, s in parts))
    for at, volume, s in parts:
        first = round(at * RATE)
        out[first:first + len(s)] += volume * s
    return out


def notes(pitches, gap, length, volume=0.4):
    return mix(*[(i * gap, volume, tone(length, 440 * 2 ** ((p - 69) / 12))) for i, p in enumerate(pitches)])


def effects() -> dict:
    return {
        "till": mix((0, 0.6, tone(0.14, 150, 60)), (0.01, 0.5, noise(0.20, 14))),
        "water": mix((0, 0.32, noise(0.50, 4, decay=3, attack=0.08)),
                     *[(0.08 + i * 0.09, 0.14, tone(0.09, 700 + 170 * (i % 3), 1300)) for i in range(4)]),
        "plant": mix((0, 0.45, tone(0.12, 260, 420)), (0.03, 0.22, noise(0.12, 10, seed=2))),
        "harvest": mix((0, 0.30, noise(0.08, 6, seed=3)), (0.03, 0.5, tone(0.16, 380, 820)), (0.11, 0.3, tone(0.22, 1046))),
        "cast": mix((0, 0.25, noise(0.28, 7, decay=2, attack=0.14, seed=4)), (0.27, 0.5, tone(0.18, 520, 190)),
                    (0.28, 0.25, noise(0.25, 3, seed=5))),
        "bite": notes((84, 88, 84, 88), 0.08, 0.14),
        "catch": notes((72, 76, 79, 84), 0.10, 0.42),
        "miss": notes((64, 59), 0.13, 0.24, 0.35),
        "coin": notes((88, 95), 0.07, 0.30, 0.32),
        "forge": mix(*[(i * 0.24, 0.32, tone(0.36, 1240, decay=8, overtone=0.7) + 0.6 * tone(0.36, 1985, decay=10))
                       for i in range(3)], (0.78, 0.25, noise(0.6, 3, decay=4, attack=0.03, seed=6))),
        "quest": notes((67, 72, 76, 79, 84), 0.09, 0.45, 0.32),
        "pet": mix((0, 0.32, tone(0.12, 620, 900)), (0.13, 0.32, tone(0.16, 760, 1080))),
        "sleep": notes((79, 76, 72, 67), 0.20, 0.60, 0.30),
        # footsteps: _0 and _1 are the two feet, a little apart in pitch so walking does not sound mechanical
        **{f"step_soft_{i}": mix((0, 0.40, noise(0.10, 16, decay=6, seed=10 + i)), (0, 0.25, tone(0.07, 115 - 15 * i, 70)))
           for i in (0, 1)},
        **{f"step_stone_{i}": mix((0, 0.22, noise(0.05, 4, seed=12 + i)), (0, 0.30, tone(0.06, 330 - 40 * i, 210)))
           for i in (0, 1)},
        **{f"step_wood_{i}": mix((0, 0.30, tone(0.11, 205 - 25 * i, 150, overtone=0.6)), (0, 0.18, noise(0.05, 9, seed=14 + i)))
           for i in (0, 1)},
        "click": mix((0, 0.30, tone(0.05, 520, 400)), (0, 0.12, noise(0.03, 5, seed=7))),
    }


def build(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, samples in effects().items():
        pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
        with wave.open(str(folder / f"{name}.wav"), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes(pcm.tobytes())


if __name__ == "__main__":
    build(Path(__file__).resolve().parent.parent / "assets" / "audio" / "sfx")

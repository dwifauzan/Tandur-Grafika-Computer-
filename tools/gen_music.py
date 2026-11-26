"""Build the original, seamless instrumental loop used during gameplay."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

RATE = 22050
BEAT = 60 / 96
BAR = 4 * BEAT
CHORDS = ((48, (64, 67, 71), (76, 79, 76)),
          (45, (60, 64, 67), (72, 76, 79)),
          (41, (57, 60, 64), (69, 72, 76)),
          (43, (59, 62, 64), (71, 74, 79)))


def build(path: Path):
    samples = np.zeros((round(16 * BAR * RATE), 2), dtype=np.float32)

    def note(start, duration, pitch, volume, kind, pan=0.0):
        first = round(start * RATE)
        t = np.arange(min(round(duration * RATE), len(samples) - first), dtype=np.float32) / RATE
        hz = 440 * 2 ** ((pitch - 69) / 12)
        phase = 2 * np.pi * hz * t
        if kind == "pad":
            sound = np.sin(phase) + 0.16 * np.sin(2 * phase)
            envelope = np.sin(np.pi * t / duration) ** 0.8
        elif kind == "bass":
            sound = np.sin(phase) + 0.22 * np.sin(2 * phase)
            envelope = np.minimum(t / 0.04, 1) * np.exp(-1.3 * t / duration)
        else:
            sound = np.sin(phase) + 0.28 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase)
            envelope = np.minimum(t / 0.012, 1) * np.exp(-4.5 * t / duration)
        envelope *= np.minimum((duration - t) / 0.06, 1)
        signal = sound * envelope * volume
        samples[first:first + len(t), 0] += signal * (1 - pan * 0.3)
        samples[first:first + len(t), 1] += signal * (1 + pan * 0.3)

    for bar in range(16):
        root, chord, melody = CHORDS[bar % 4]
        start = bar * BAR
        note(start, BAR, root, 0.12, "bass")
        note(start + 2 * BEAT, 1.8 * BEAT, root + 12, 0.05, "bass")
        for i, pitch in enumerate(chord):
            note(start, BAR, pitch, 0.075, "pad", (i - 1) * 0.7)
        for i, beat in enumerate((0, 1.5, 2.7)):
            pitch = melody[i] + (2 if bar >= 8 and i == 1 else 0)
            note(start + beat * BEAT, 1.1 * BEAT, pitch, 0.15, "pluck", (-1) ** i * 0.5)

    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())


if __name__ == "__main__":
    build(Path(__file__).resolve().parent.parent / "assets" / "audio" / "valley.wav")

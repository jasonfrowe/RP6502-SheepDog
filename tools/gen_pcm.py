#!/usr/bin/env python3
"""Generate 11,025 Hz 8-bit unsigned mono PCM animal & farm SFX for RP6502-SheepDog.

Uses vocal-tract biquad formant resonators excited by glottal pulse trains
and breath noise so the Border Collie bark, sheep bleats, wolf howl, crow caw,
hiker shout, and wooden gate slam sound rich and organic on RP6502 PCM:.

Outputs:
  music/pcm.bin
  src/gen/pcm_ids.h
"""

from __future__ import annotations

import math
import random
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MUSIC = ROOT / "music"
GEN = ROOT / "src" / "gen"

RATE = 11025


class BiquadBP:
    """Constant-skirt-gain resonant bandpass filter for vocal formants."""

    def __init__(self, freq: float, q: float):
        w0 = 2.0 * math.pi * max(40.0, min(RATE * 0.45, freq)) / RATE
        alpha = math.sin(w0) / (2.0 * max(0.5, q))
        c = math.cos(w0)
        b0 = alpha * q
        b1 = 0.0
        b2 = -alpha * q
        a0 = 1.0 + alpha
        a1 = -2.0 * c
        a2 = 1.0 - alpha
        self.b0, self.b1, self.b2 = b0 / a0, b1 / a0, b2 / a0
        self.a1, self.a2 = a1 / a0, a2 / a0
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0

    def step(self, x: float) -> float:
        y = self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2 - self.a1 * self.y1 - self.a2 * self.y2
        self.x2, self.x1 = self.x1, x
        self.y2, self.y1 = self.y1, y
        return y


def normalize_u8(samples: list[float], gain: float = 0.88) -> bytes:
    peak = max((abs(s) for s in samples), default=1.0)
    if peak < 1e-6:
        peak = 1.0
    scale = (126.0 * gain) / peak
    # Smooth 6ms fade-in/out to prevent clicks
    fade = min(64, len(samples) // 6)
    out = bytearray(len(samples))
    for i, s in enumerate(samples):
        w = 1.0
        if i < fade:
            w = i / fade
        elif i >= len(samples) - fade:
            w = (len(samples) - 1 - i) / fade
        v = int(round(128.0 + s * scale * w))
        out[i] = max(0, min(255, v))
    return bytes(out)


def glottal(phase: float) -> float:
    """Rich asymmetric Rosenberg-like glottal pulse (bright harmonics, warm lows)."""
    p = phase % 1.0
    if p < 0.40:
        return math.sin(math.pi * p / 0.40) ** 1.4
    elif p < 0.56:
        return -0.45 * math.sin(math.pi * (p - 0.40) / 0.16)
    return -0.05


def gen_bark(pitch_scale: float = 1.0, seed: int = 1) -> bytes:
    """Crisp, punchy Border Collie 'WOOF!' bark (~0.16s, clean headroom)."""
    rng = random.Random(seed)
    n = int(RATE * 0.16)
    f1 = BiquadBP(460.0 * pitch_scale, 3.0)
    f2 = BiquadBP(1140.0 * pitch_scale, 3.8)
    f3 = BiquadBP(2200.0 * pitch_scale, 4.5)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / n
        # Sharp percussive chesty rise then quick drop ("WOO-f!")
        if t < 0.14:
            f0 = (165.0 + 135.0 * (t / 0.14)) * pitch_scale
        else:
            f0 = (300.0 - 165.0 * ((t - 0.14) / 0.86) ** 0.72) * pitch_scale
        ph += f0 / RATE
        if t < 0.05:
            env = t / 0.05
        elif t < 0.30:
            env = 1.0
        else:
            env = max(0.0, (1.0 - (t - 0.30) / 0.70) ** 1.65)
        breath = (rng.uniform(-1.0, 1.0)) * (0.65 if t < 0.12 else 0.20)
        exc = (glottal(ph) + breath) * env
        y = f1.step(exc) * 1.25 + f2.step(exc) * 0.68 + f3.step(exc) * 0.25
        out.append(y)
    return normalize_u8(out, gain=0.68)


def gen_bleat(base_f0: float = 215.0, dur: float = 0.34, vib_hz: float = 22.0, seed: int = 10) -> bytes:
    """Realistic vibrating sheep 'BAAA!' bleat with nasal formants + tremolo."""
    rng = random.Random(seed)
    n = int(RATE * dur)
    f1 = BiquadBP(680.0 * (base_f0 / 215.0) ** 0.45, 5.5)
    f2 = BiquadBP(1520.0 * (base_f0 / 215.0) ** 0.45, 6.5)
    f3 = BiquadBP(2550.0, 7.0)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / n
        # Classic sheep 'ba-a-a-a' rapid vibrato & slight falling cadence
        vib = math.sin(2.0 * math.pi * vib_hz * (i / RATE))
        f0 = base_f0 * (1.06 - 0.14 * t + 0.055 * vib)
        ph += f0 / RATE
        amp_mod = 0.72 + 0.28 * vib
        if t < 0.08:
            env = t / 0.08
        elif t < 0.72:
            env = 1.0
        else:
            env = max(0.0, (1.0 - (t - 0.72) / 0.28) ** 1.3)
        exc = (glottal(ph) + rng.uniform(-0.12, 0.12)) * env * amp_mod
        y = f1.step(exc) * 1.0 + f2.step(exc) * 1.15 + f3.step(exc) * 0.45
        out.append(y)
    return normalize_u8(out, gain=0.80)


def gen_wolf(seed: int = 20) -> bytes:
    """Deep ominous timber wolf snarl-howl (~0.48s)."""
    rng = random.Random(seed)
    n = int(RATE * 0.48)
    f1 = BiquadBP(390.0, 4.5)
    f2 = BiquadBP(920.0, 5.2)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / n
        if t < 0.28:
            # Growl rumble into rising howl
            f0 = 135.0 + 185.0 * (t / 0.28) ** 1.3
            grit = 0.45 * math.sin(2.0 * math.pi * 34.0 * (i / RATE))
        else:
            f0 = 320.0 - 95.0 * ((t - 0.28) / 0.72) ** 0.9
            grit = 0.12 * math.sin(2.0 * math.pi * 7.0 * (i / RATE))
        ph += f0 / RATE
        if t < 0.10:
            env = t / 0.10
        elif t < 0.75:
            env = 1.0
        else:
            env = max(0.0, (1.0 - (t - 0.75) / 0.25) ** 1.4)
        exc = (glottal(ph) * (1.0 + grit) + rng.uniform(-0.22, 0.22)) * env
        y = f1.step(exc) * 1.25 + f2.step(exc) * 0.65
        out.append(y)
    return normalize_u8(out, gain=0.88)


def gen_crow(seed: int = 30) -> bytes:
    """Double raspy crow 'CAW-CAW!' (~0.34s)."""
    rng = random.Random(seed)
    n = int(RATE * 0.34)
    f1 = BiquadBP(1180.0, 4.2)
    f2 = BiquadBP(2250.0, 5.5)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / n
        # Two crisp bursts: 0.00..0.42 and 0.52..0.96
        if t < 0.42:
            lt = t / 0.42
            active = True
        elif 0.52 <= t < 0.96:
            lt = (t - 0.52) / 0.44
            active = True
        else:
            lt = 0.0
            active = False
        if not active:
            out.append(f1.step(0.0) * 0.5)
            continue
        f0 = 490.0 - 110.0 * lt + 28.0 * math.sin(2.0 * math.pi * 55.0 * (i / RATE))
        ph += f0 / RATE
        env = math.sin(math.pi * lt) ** 0.6
        saw = 2.0 * (ph % 1.0) - 1.0
        exc = (saw * 0.75 + rng.uniform(-0.45, 0.45)) * env
        y = f1.step(exc) * 1.1 + f2.step(exc) * 0.7
        out.append(y)
    return normalize_u8(out, gain=0.78)


def gen_hiker(seed: int = 40) -> bytes:
    """Friendly startled hiker 'HEY!' (~0.22s)."""
    rng = random.Random(seed)
    n = int(RATE * 0.22)
    f1 = BiquadBP(600.0, 4.5)
    f2 = BiquadBP(1950.0, 5.5)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / n
        f0 = 175.0 + 75.0 * math.sin(math.pi * min(1.0, t * 1.25))
        ph += f0 / RATE
        env = math.sin(math.pi * t) ** 0.55
        breath = rng.uniform(-0.6, 0.6) if t < 0.18 else rng.uniform(-0.08, 0.08)
        exc = (glottal(ph) + breath) * env
        out.append(f1.step(exc) + f2.step(exc) * 0.85)
    return normalize_u8(out, gain=0.80)


def gen_gate(seed: int = 50) -> bytes:
    """Crisp wooden pen gate slam + iron latch 'CLACK!' (~0.18s)."""
    rng = random.Random(seed)
    n = int(RATE * 0.18)
    wood = BiquadBP(320.0, 3.0)
    clack = BiquadBP(1680.0, 5.5)
    out = []
    for i in range(n):
        t = i / n
        # Primary wood thunk at t=0, metallic latch clack at t=0.35
        e1 = math.exp(-t * 28.0)
        e2 = math.exp(-(t - 0.35) * 42.0) if t >= 0.35 else 0.0
        n1 = rng.uniform(-1.0, 1.0) * e1
        n2 = rng.uniform(-1.0, 1.0) * e2
        thump = math.sin(2.0 * math.pi * 115.0 * (i / RATE)) * math.exp(-t * 24.0)
        y = thump * 0.8 + wood.step(n1) * 1.2 + clack.step(n1 * 0.4 + n2 * 1.4)
        out.append(y)
    return normalize_u8(out, gain=0.90)


def main() -> None:
    MUSIC.mkdir(parents=True, exist_ok=True)
    GEN.mkdir(parents=True, exist_ok=True)

    clips = [
        ("PCM_BARK_1",  gen_bark(1.00, seed=1)),
        ("PCM_BARK_2",  gen_bark(1.12, seed=2)),
        ("PCM_BLEAT_1", gen_bleat(210.0, 0.34, 21.0, seed=10)),
        ("PCM_BLEAT_2", gen_bleat(325.0, 0.25, 26.0, seed=11)),
        ("PCM_WOLF",    gen_wolf(seed=20)),
        ("PCM_CROW",    gen_crow(seed=30)),
        ("PCM_HIKER",   gen_hiker(seed=40)),
        ("PCM_GATE",    gen_gate(seed=50)),
    ]

    blob = bytearray()
    meta = []
    for name, data in clips:
        off = len(blob)
        blob.extend(data)
        meta.append((name, off, len(data)))

    (MUSIC / "pcm.bin").write_bytes(bytes(blob))

    lines = [
        "/* Generated by tools/gen_pcm.py — do not edit by hand. */",
        "#ifndef SHEEPDOG_PCM_IDS_H",
        "#define SHEEPDOG_PCM_IDS_H",
        "",
        "#include <stdint.h>",
        "",
        f"#define PCM_SAMPLE_RATE {RATE}u",
        f"#define PCM_COUNT       {len(clips)}u",
        f"#define PCM_BLOB_SIZE   {len(blob)}u",
        "",
    ]
    for i, (name, _, _) in enumerate(meta):
        lines.append(f"#define {name:14s} {i}u")
    lines.append("")
    lines.append("#ifdef PCM_DEFINE_TABLES")
    lines.append("static const uint32_t pcm_offsets[PCM_COUNT] = {")
    lines.append("    " + ", ".join(f"{off}u" for _, off, _ in meta))
    lines.append("};")
    lines.append("static const uint16_t pcm_lengths[PCM_COUNT] = {")
    lines.append("    " + ", ".join(f"{ln}u" for _, _, ln in meta))
    lines.append("};")
    lines.append("#endif")
    lines.append("")
    lines.append("#endif /* SHEEPDOG_PCM_IDS_H */")
    (GEN / "pcm_ids.h").write_text("\n".join(lines) + "\n")

    print(f"Generated music/pcm.bin ({len(blob):,} bytes, {len(clips)} clips @ {RATE} Hz 8-bit mono):")
    for name, off, ln in meta:
        print(f"  {name:12s}  off={off:5d}  len={ln:4d} B  ({ln / RATE:.2f}s)")


if __name__ == "__main__":
    main()

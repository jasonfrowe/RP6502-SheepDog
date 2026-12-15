#!/usr/bin/env python3
"""Generate an animated showcase GIF of RP6502-SheepDog using rp6502-emu + ffmpeg.

Output: docs/sheepdog_showcase.gif (640x480 crisp nearest-neighbor 2x, 20 fps).
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "llvm-mos" / "release" / "RP6502_SheepDog"
ROM = BUILD / "RP6502_SheepDog.rp652" if False else BUILD / "RP6502_SheepDog.rp6502"
EMU = BUILD / "rp6502-emu"
OUT = ROOT / "docs" / "sheepdog_showcase.gif"


def emit_capture(lines: list[str], out_dir: Path, start_idx: int, total_frames: int, step: int = 3) -> int:
    idx = start_idx
    rem = total_frames
    while rem > 0:
        dt = min(step, rem)
        lines.append(f"run {dt}")
        lines.append(f'shot "{out_dir}/f_{idx:04d}.png"')
        idx += 1
        rem -= dt
    return idx


def run_emu(lines: list[str], seed: int = 42, save_file: Path | None = None) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(lines) + "\n")
        spath = Path(f.name)
    cmd = [str(EMU), str(ROM), "--mute", "--memseed", str(seed), "--script", str(spath)]
    if save_file is not None:
        cmd += ["--save-file", str(save_file)]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    finally:
        spath.unlink(missing_ok=True)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        fdir = Path(tmp) / "frames"
        fdir.mkdir()
        idx = 0

        # ------------------------------------------------------------------
        # Scene 1: Title Meadow — Grazing Flock & 4 Stage Palettes (2.6s)
        # ------------------------------------------------------------------
        print("Capturing Scene 1: Title Meadow & Difficulty Selector...")
        lines = ["run 10"]
        idx = emit_capture(lines, fdir, idx, 45, step=3)
        for _ in range(3):
            lines += ["press right", "run 2", "release right"]
            idx = emit_capture(lines, fdir, idx, 36, step=3)
        run_emu(lines, seed=42, save_file=Path(tmp) / "s1.sav")

        # ------------------------------------------------------------------
        # Scene 2: Stage 1 Meadow — Border Collie Gallop, Bark & Herding (3.6s)
        # ------------------------------------------------------------------
        print("Capturing Scene 2: Meadow Herding & Acoustic Bark...")
        lines = [
            "run 15",
            "press z", "run 2", "release z", "run 18",
        ]
        # Gallop up-right toward flock
        lines += ["press right", "press up"]
        idx = emit_capture(lines, fdir, idx, 45, step=3)
        lines += ["release up"]
        # Bark to drive & turn the flock toward the pen!
        lines += ["press z", "run 2", "release z"]
        idx = emit_capture(lines, fdir, idx, 48, step=3)
        # Flank up-left and push right
        lines += ["release right", "press up"]
        idx = emit_capture(lines, fdir, idx, 36, step=3)
        lines += ["release up", "press right"]
        idx = emit_capture(lines, fdir, idx, 45, step=3)
        lines += ["release right", "press z", "run 2", "release z"]
        idx = emit_capture(lines, fdir, idx, 42, step=3)
        run_emu(lines, seed=42, save_file=Path(tmp) / "s2.sav")

        # ------------------------------------------------------------------
        # Scene 3: Stage 4 Chaos — Wolf, Crow, Gate-Blocking Hiker & Bark! (4.0s)
        # ------------------------------------------------------------------
        print("Capturing Scene 3: Chaos Hazards (Wolf, Crows, Hiker, Rams)...")
        lines = [
            "run 15",
            "press left", "run 2", "release left", "run 8",
            "press z", "run 2", "release z",
            "run 585",  # Let Hiker reach pen gate, Crows dive & Wolf prowl in!
        ]
        # Capture approaching wolf/crow panic + hiker planted at gate
        idx = emit_capture(lines, fdir, idx, 54, step=3)
        # Dog charges right-up and BARKS to scatter wolf & crow!
        lines += ["press right", "press up"]
        idx = emit_capture(lines, fdir, idx, 36, step=3)
        lines += ["release right", "release up", "press z", "run 2", "release z"]
        idx = emit_capture(lines, fdir, idx, 45, step=3)
        # Charge toward the gate-blocking hiker and bark them off!
        lines += ["press right"]
        idx = emit_capture(lines, fdir, idx, 54, step=3)
        lines += ["release right", "press z", "run 2", "release z"]
        idx = emit_capture(lines, fdir, idx, 51, step=3)
        run_emu(lines, seed=77, save_file=Path(tmp) / "s3.sav")

        # ------------------------------------------------------------------
        # Scene 4: Final Sheep Enters Pen -> Gate Slams -> ALL 24 PENNED! (2.5s)
        # ------------------------------------------------------------------
        print("Capturing Scene 4: Final Sheep & Victory Gate Slam...")
        lines = [
            "run 15",
            "press z", "run 2", "release z", "run 18",
        ]
        # Place 23 sheep cozy inside the pen, and #23 walking right into the open gate!
        for i in range(23):
            sx = 228 + (i % 6) * 8
            sy = 94 + (i // 6) * 18
            off = i * 18
            lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        # Sheep 23 just outside the gate at (184, 128), dog behind it at (154, 128)
        off23 = 23 * 18
        lines += [
            f"poke (g_fl + {off23} + 0) 0 184 0 0",
            f"poke (g_fl + {off23} + 4) 0 128 0 0",
            f"poke (g_fl + {off23} + 8) 0 1 0 0",  # vx=+1.0 px/f into gate!
            "poke (g_fl + 432 + 0) 0 152 0 0",
            "poke (g_fl + 432 + 4) 0 128 0 0",
            "press right",
        ]
        idx = emit_capture(lines, fdir, idx, 42, step=3)
        lines += ["release right"]
        idx = emit_capture(lines, fdir, idx, 108, step=3)
        run_emu(lines, seed=42, save_file=Path(tmp) / "s4.sav")

        print(f"Captured {idx} frames ({idx / 20.0:.1f}s @ 20fps). Encoding GIF with ffmpeg...")
        pal = Path(tmp) / "palette.png"
        inp = str(fdir / "f_%04d.png")
        vf_base = "scale=640:480:flags=neighbor"

        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", "20", "-i", inp,
                "-vf", f"{vf_base},palettegen=max_colors=128:stats_mode=diff",
                str(pal),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", "20", "-i", inp, "-i", str(pal),
                "-lavfi", f"{vf_base} [x]; [x][1:v] paletteuse=dither=none:diff_mode=rectangle",
                "-loop", "0",
                str(OUT),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    size_kb = OUT.stat().st_size / 1024.0
    print(f"Created {OUT.relative_to(ROOT)}: {size_kb:.1f} KB ({size_kb / 1024.0:.2f} MB), {idx} frames @ 20 fps")


if __name__ == "__main__":
    main()

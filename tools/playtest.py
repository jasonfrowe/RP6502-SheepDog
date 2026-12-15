#!/usr/bin/env python3
"""Automated headless playtest, boids/hazard verifier, triple-audio check
(OPL2 + Stereo PSG + PCM), and screenshot generator for RP6502-SheepDog."""

from __future__ import annotations

import math
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "llvm-mos" / "release" / "RP6502_SheepDog"
ROM = BUILD / "RP6502_SheepDog.rp6502"
EMU = BUILD / "rp6502-emu"


def run_emu(script: str, save_file: Path | None = None, seed: int = 42, mute: bool = True) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(script)
        spath = Path(f.name)
    cmd = [str(EMU), str(ROM), "--memseed", str(seed), "--script", str(spath)]
    if mute:
        cmd.append("--mute")
    if save_file is not None:
        cmd += ["--save-file", str(save_file)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print("STDOUT:\n", r.stdout)
            print("STDERR:\n", r.stderr)
            sys.exit(r.returncode)
        return r.stdout
    finally:
        spath.unlink(missing_ok=True)


def main() -> None:
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        sav = Path(td) / "sheepdog.sav"
        wav_title = Path(td) / "title.wav"
        wav_field = Path(td) / "field_bark.wav"

        # 1. Title screen + live OPL2/PSG/PCM audio + Meadow play + Pause + Victory + SAVE!
        script = f"""
# 1. Title screen with grazing flock, resting collie, sculpted SHEEPDOG logo
run 50
shot "{out}/shot_title.png"
wav "{wav_title}" 120
dump xram:0x00B0 7

# Cycle difficulty right & back to MEADOW (0)
press right
run 2
release right
run 10
peek g_diff 1
press left
run 2
release left
run 10
peek g_diff 0

# Start Meadow dive!
press z
run 2
release z
run 35
peek g_state 1

# Run dog toward flock and BARK (triggers PCM_BARK + PSG whistle + acoustic ring!)
press right
press up
run 36
release right
release up
press z
run 2
release z
wav "{wav_field}" 90
dump xram:0x00B0 7
shot "{out}/shot_meadow.png"

# Test Pause modal (P) -> clock stays frozen, N resumes!
press p
run 2
release p
run 10
peek g_state 2
shot "{out}/shot_pause.png"
press n
run 2
release n
run 10
peek g_state 1
"""
        out_txt = run_emu(script, save_file=sav, seed=42, mute=False)
        print("OPL2 0xB0..0xB6 (Title & Field):\n" + out_txt.strip())

        for label, p in (("Title OPL2+PSG (2s)", wav_title), ("Field OPL2+PSG+PCM Bark (1.5s)", wav_field)):
            with wave.open(str(p), "rb") as w:
                n = w.getnframes()
                ch = w.getnchannels()
                raw = w.readframes(n)
                samples = struct.unpack(f"<{n * ch}h", raw)
                peak = max(abs(x) for x in samples)
                rms = math.sqrt(sum(x * x for x in samples) / len(samples))
                print(f"  {label}: {n / w.getframerate():.2f}s  peak={peak}  rms={rms:.1f}")
                assert peak > 1500 and rms > 250, f"{label} audio too quiet!"

        # 2. CHAOS difficulty showcase: Wolf + Swooping Crow + Gate-Blocking Hiker + Stubborn Rams!
        # Run until paced hazards arrive (~620 frames = 10.3s) and capture live Chaos pasture!
        chaos_script = f"""
run 20
press left
run 2
release left
run 8
peek g_diff 3
press z
run 2
release z
run 620
# Run dog slightly up-right and bark to show lively action with Wolf, Crow, Hiker & Rams!
press right
press up
run 30
release right
release up
press z
run 2
release z
run 6
shot "{out}/shot_chaos.png"
"""
        run_emu(chaos_script, save_file=sav, seed=77, mute=True)

        # 3. Physics verification: Bark radial scatter (close) + long-range turn (far)
        #    AND Crow/Hiker entering central pasture near the flock/pen gate!
        # sheep_t = 17 B (24*17 = 408 B)
        # dog_t   = 19 B at offset 408: x(4), y(4), vx(2), vy(2), face(1), frame(1), bark_t(1), ...
        # wolf_t  = 18 B at offset 427
        # crow[0] = 19 B at offset 445: active(1), face(1), step(1), alert_t(1), orbit_dir(1), x(4), y(4)...
        # crow[1] = 19 B at offset 464
        # hiker   = 22 B at offset 483: active(1), face(1), step(1), alert_t(1), x(4), y(4)...
        bark_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            # Place dog at (110, 128), zero velocity
            "poke (g_fl + 408 + 0) 0 110 0 0",
            "poke (g_fl + 408 + 4) 0 128 0 0",
            "poke (g_fl + 408 + 8) 0 0 0 0",
            # Sheep 0..3 around dog at dist=30 (L, R, U, D), Sheep 4 far right at dist=80
            "poke (g_fl + 0*17 + 0) 0 80 0 0",  "poke (g_fl + 0*17 + 4) 0 128 0 0", "poke (g_fl + 0*17 + 8) 0 0 0 0",
            "poke (g_fl + 1*17 + 0) 0 140 0 0", "poke (g_fl + 1*17 + 4) 0 128 0 0", "poke (g_fl + 1*17 + 8) 0 0 0 0",
            "poke (g_fl + 2*17 + 0) 0 110 0 0", "poke (g_fl + 2*17 + 4) 0 98 0 0",  "poke (g_fl + 2*17 + 8) 0 0 0 0",
            "poke (g_fl + 3*17 + 0) 0 110 0 0", "poke (g_fl + 3*17 + 4) 0 158 0 0", "poke (g_fl + 3*17 + 8) 0 0 0 0",
            "poke (g_fl + 4*17 + 0) 0 190 0 0", "poke (g_fl + 4*17 + 4) 0 128 0 0", "poke (g_fl + 4*17 + 8) 0 0 0 0",
            # Trigger Bark and run 25 frames
            "press z", "run 2", "release z", "run 23",
            "dump g_fl 85",
        ]
        bark_out = run_emu("\n".join(bark_lines) + "\n", save_file=Path(td) / "bark.sav", seed=11, mute=True)
        # Parse dumped hex bytes for sheep 0..4
        raw_bytes = [int(tok, 16) for tok in bark_out.split() if len(tok) == 2]
        assert len(raw_bytes) >= 85, f"Failed to parse g_fl dump: {bark_out}"
        spos = []
        for i in range(5):
            b = bytes(raw_bytes[i * 17 : i * 17 + 8])
            sx, sy = struct.unpack("<ii", b)
            spos.append((sx / 256.0, sy / 256.0))
        print("Bark test positions (start L=80,128 R=140,128 U=110,98 D=110,158 Far=190,128):")
        for lbl, (x, y) in zip(("Left", "Right", "Up", "Down", "Far(80px)"), spos):
            print(f"  {lbl:10s} -> ({x:.1f}, {y:.1f})")
        assert spos[0][0] < 66.0, f"Close-left sheep did not bolt left: {spos[0]}"
        assert spos[1][0] > 154.0, f"Close-right sheep did not bolt right: {spos[1]}"
        assert spos[2][1] < 84.0, f"Close-up sheep did not bolt up: {spos[2]}"
        assert spos[3][1] > 172.0, f"Close-down sheep did not bolt down: {spos[3]}"
        assert spos[4][0] > 195.0, f"Far (80px) sheep did not hear bark & move right: {spos[4]}"

        # 3b. Verify Crouch stealth: dog crouched 16px from sheep gently nudges it WITHOUT alarming/running,
        #     and a sheep 32px away doesn't bolt at all!
        crouch_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            # Place dog at (100, 128), zero velocity, holding X (crouch)
            "poke (g_fl + 408 + 0) 0 100 0 0",
            "poke (g_fl + 408 + 4) 0 128 0 0",
            "poke (g_fl + 408 + 8) 0 0 0 0",
            # Sheep 0 right nearby (116, 128 -> dist=16 < FEAR_CROUCH=22), Sheep 1 at (132, 128 -> dist=32)
            "poke (g_fl + 0*17 + 0) 0 116 0 0", "poke (g_fl + 0*17 + 4) 0 128 0 0", "poke (g_fl + 0*17 + 8) 0 0 0 0", "poke (g_fl + 0*17 + 14) 0",
            "poke (g_fl + 1*17 + 0) 0 132 0 0", "poke (g_fl + 1*17 + 4) 0 128 0 0", "poke (g_fl + 1*17 + 8) 0 0 0 0", "poke (g_fl + 1*17 + 14) 0",
            "press x", "run 30", "release x",
            "dump g_fl 34",
        ]
        cr_out = run_emu("\n".join(crouch_lines) + "\n", save_file=Path(td) / "crouch.sav", seed=12, mute=True)
        cr_bytes = [int(tok, 16) for tok in cr_out.split() if len(tok) == 2]
        s0x, s0y = struct.unpack("<ii", bytes(cr_bytes[0:8]))
        s0_alm = cr_bytes[14]
        s1x, s1y = struct.unpack("<ii", bytes(cr_bytes[17:25]))
        s1_alm = cr_bytes[31]
        print(f"Crouch stealth check: near(116)->({s0x/256:.1f},{s0y/256:.1f}) alm={s0_alm}, mid(132)->({s1x/256:.1f},{s1y/256:.1f}) alm={s1_alm}")
        assert s0_alm == 0 and s1_alm == 0, f"Crouched dog triggered alarm! alm=({s0_alm},{s1_alm})"
        assert 117.0 <= s0x / 256.0 <= 128.0, f"Near sheep did not nudge gently: {s0x/256:.1f}"

        # 4. Verify Hills hazards: Crow swoops into central pasture & Hiker marches to block pen gate!
        hills_lines = [
            "run 15",
            "press right", "run 2", "release right", "run 6",
            "peek g_diff 1",
            "press z", "run 2", "release z",
        ]
        # Sample crow & hiker positions every 25 frames from frame 420 to 820
        hills_lines.append("run 420")
        for _ in range(16):
            hills_lines.append("run 25")
            hills_lines.append("dump (g_fl + 445) 60")
        hills_out = run_emu("\n".join(hills_lines) + "\n", save_file=Path(td) / "hills.sav", seed=55, mute=True)
        # Parse each 60-byte dump chunk: crow[0] at +0 (x at +5, y at +9), hiker at +38 (x at +42, y at +46)
        all_h = [int(tok, 16) for tok in hills_out.split() if len(tok) == 2]
        chunks = [bytes(all_h[i : i + 60]) for i in range(0, len(all_h) - 59, 60)]
        crow_central = False
        hiker_at_gate = False
        for ch in chunks:
            c_act = ch[0]
            cx, cy = struct.unpack("<ii", ch[5:13])
            cx /= 256.0; cy /= 256.0
            h_act = ch[38]
            hx, hy = struct.unpack("<ii", ch[42:50])
            hx /= 256.0; hy /= 256.0
            if c_act in (1, 2) and 50 <= cx <= 270 and 60 <= cy <= 190:
                crow_central = True
            if h_act == 2 and 188 <= hx <= 216 and 112 <= hy <= 146:
                hiker_at_gate = True
        print(f"Hills hazard check: crow_central={crow_central}, hiker_blocking_gate={hiker_at_gate}")
        assert crow_central, "Crow never swooped into the pasture!"
        assert hiker_at_gate, "Hiker never marched to block the pen gate!"

        # 4c. Verify Crow swooping over the pen genuinely scares penned sheep OUT of the pen!
        crow_pen_lines = [
            "run 15",
            "press right", "run 2", "release right", "run 6",
            "press z", "run 2", "release z", "run 10",
        ]
        # Place 12 sheep inside the pen, and put crow[0] hovering at back of pen (x=260, y=128)
        for i in range(12):
            sx = 224 + (i % 4) * 14
            sy = 104 + (i // 4) * 20
            off = i * 17
            crow_pen_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            crow_pen_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            crow_pen_lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        # crow[0] at g_fl+445: active=2, face=1, step=0, alert=0, orbit=1, x=260<<8, y=128<<8, vx=0, vy=0, timer=250
        crow_pen_lines += [
            "poke (g_fl + 445) 2 1 0 0 1 0 4 1 0 0 128 0 0 0 0 0 0 250 0",
            "run 160",
            "dump (g_fl + 532) 1",
        ]
        cp_out = run_emu("\n".join(crow_pen_lines) + "\n", save_file=Path(td) / "crowpen.sav", seed=21, mute=True)
        pen_after = int(cp_out.strip().split()[-1], 16)
        print(f"Crow pen-flush check: penned dropped from 12 -> {pen_after}")
        assert pen_after < 10, f"Crow failed to scare sheep out of pen (still {pen_after}/12)!"

        # 4d. Verify all 3 new stage tracks (Hills, Highlands, Chaos) stream live OPL2 audio!
        for diff_idx, name in ((1, "Hills"), (2, "Highlands"), (3, "Chaos")):
            wav_p = Path(td) / f"{name}.wav"
            m_lines = ["run 15"]
            for _ in range(diff_idx):
                m_lines += ["press right", "run 2", "release right", "run 6"]
            m_lines += [f"peek g_diff {diff_idx}", "press z", "run 2", "release z", "run 10", f'wav "{wav_p}" 90']
            run_emu("\n".join(m_lines) + "\n", save_file=Path(td) / f"mus_{diff_idx}.sav", seed=42, mute=False)
            with wave.open(str(wav_p), "rb") as w:
                n = w.getnframes()
                samples = struct.unpack(f"<{n * w.getnchannels()}h", w.readframes(n))
                peak = max(abs(x) for x in samples)
                rms = math.sqrt(sum(x * x for x in samples) / len(samples))
                print(f"  Stage {diff_idx + 1} ({name:9s}) OPL2+PSG: peak={peak:5d}  rms={rms:.1f}")
                assert peak > 1200 and rms > 200, f"Stage {name} music silent!"

        # 4b. Verify penned sheep stay safely inside when dog runs & barks BEHIND the pen!
        pen_hold_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            # Place dog behind the right fence of the pen (x=294, y=128)
            "poke (g_fl + 408 + 0) 0 38 1 0",   # 294 = 0x0126 -> lo=0, mid=38, hi=1
            "poke (g_fl + 408 + 4) 0 128 0 0",
        ]
        # Place 12 sheep inside the pen (near gate & center) and 12 out in the left meadow
        for i in range(12):
            sx = 224 + (i % 4) * 14
            sy = 104 + (i // 4) * 20
            off = i * 17
            pen_hold_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            pen_hold_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            pen_hold_lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        for i in range(12, 24):
            sx = 50 + ((i - 12) % 4) * 16
            sy = 80 + ((i - 12) // 4) * 24
            off = i * 17
            pen_hold_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            pen_hold_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
        pen_hold_lines += [
            "run 10",
            # Bark & run up/down behind the pen for 120 frames
            "press z", "run 2", "release z",
            "press up", "run 40", "release up",
            "press z", "run 2", "release z",
            "press down", "run 76", "release down",
            # Verify all 12 penned sheep remained safely inside! (g_fl.penned at offset 532)
            "peek (g_fl + 532) 12",
        ]
        run_emu("\n".join(pen_hold_lines) + "\n", save_file=Path(td) / "penhold.sav", seed=33, mute=True)
        print("Pen retention check (dog running & barking behind pen): 12/12 stayed penned!")

        # 4b2. Verify subtle gate-threshold gravity: sheep lined up right on the dirt patch drift inside!
        funnel_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            # Keep dog far away at bottom-left, place 4 calm sheep directly on the dirt patch (x=196..204, y=118..138)
            "poke (g_fl + 0*17 + 0) 0 198 0 0", "poke (g_fl + 0*17 + 4) 0 118 0 0", "poke (g_fl + 0*17 + 8) 0 0 0 0",
            "poke (g_fl + 1*17 + 0) 0 202 0 0", "poke (g_fl + 1*17 + 4) 0 124 0 0", "poke (g_fl + 1*17 + 8) 0 0 0 0",
            "poke (g_fl + 2*17 + 0) 0 202 0 0", "poke (g_fl + 2*17 + 4) 0 132 0 0", "poke (g_fl + 2*17 + 8) 0 0 0 0",
            "poke (g_fl + 3*17 + 0) 0 198 0 0", "poke (g_fl + 3*17 + 4) 0 138 0 0", "poke (g_fl + 3*17 + 8) 0 0 0 0",
            "run 160",
            "dump (g_fl + 532) 1",
        ]
        fn_out = run_emu("\n".join(funnel_lines) + "\n", save_file=Path(td) / "funnel.sav", seed=42, mute=True)
        fn_pen = int(fn_out.strip().split()[-1], 16)
        print(f"Gate-patch subtle gravity check: {fn_pen}/4 sheep wandered into pen")
        assert fn_pen >= 2, f"Gate-patch gravity too weak ({fn_pen}/4 entered)!"

        # 5. Verify All 24 Penned Victory -> Gate shuts -> Best Time persisted to SAVE:sheepdog.dat!
        # sheep_t stride = 17 bytes: x(4), y(4), vx(2), vy(2), face(1), frame(1), alarm(1), in_pen(1), is_ram(1)
        lines = [
            "run 15",
            "press z", "run 2", "release z", "run 70",  # clk_secs = 1
        ]
        # Place all 24 sheep cleanly inside the pen (x=228..272, y=94..164)
        for i in range(24):
            sx = 230 + (i % 6) * 8
            sy = 96 + (i // 6) * 16
            off = i * 17
            lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
        lines += [
            "run 12",
            "peek g_state 3",  # ST_WON == 3!
            f'shot "{out}/shot_won.png"',
        ]
        run_emu("\n".join(lines) + "\n", save_file=sav, seed=42, mute=True)
        assert sav.exists() and sav.stat().st_size > 0, "SAVE:sheepdog.dat not written!"

        # Cold boot with --save-file and verify best_secs[0] != 0xFFFF!
        cold_out = run_emu("run 20\ndump (g_save + 4) 8\n", save_file=sav, seed=99, mute=True)
        print("Cold boot SAVE:sheepdog.dat best_secs[0..3]:", cold_out.strip())
        assert "ff ff ff ff ff ff ff ff" not in cold_out.lower(), "Best time was not saved!"

    print("All RP6502-SheepDog playtest, flocking, hazard, audio & SAVE checks PASSED!")


if __name__ == "__main__":
    main()

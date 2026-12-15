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
        #    AND Crow/Hiker/Wolf behavior!
        # sheep_t = 18 B (24*18 = 432 B): x(4), y(4), vx(2), vy(2), face(1), frame(1), alarm(1), in_pen(1), is_ram(1), stun(1)
        # dog_t   = 19 B at offset 432
        # wolf_t  = 18 B at offset 451
        # crow[0] = 19 B at offset 469
        # crow[1] = 19 B at offset 488
        # hiker   = 22 B at offset 507
        # pops[4] = 24 B at offset 529 -> difficulty(553), title(554), gate(555), penned(556)
        S_STRIDE = 18
        OFF_DOG = 432
        OFF_WOLF = 451
        OFF_CROW0 = 469
        OFF_HIKER = 507
        OFF_PENNED = 556

        bark_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            # Place dog at (110, 128), zero velocity
            f"poke (g_fl + {OFF_DOG} + 0) 0 110 0 0",
            f"poke (g_fl + {OFF_DOG} + 4) 0 128 0 0",
            f"poke (g_fl + {OFF_DOG} + 8) 0 0 0 0",
            # Sheep 0..3 around dog at dist=30 (L, R, U, D), Sheep 4 far right at dist=80
            f"poke (g_fl + {0*S_STRIDE} + 0) 0 80 0 0",  f"poke (g_fl + {0*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {0*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {1*S_STRIDE} + 0) 0 140 0 0", f"poke (g_fl + {1*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {1*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {2*S_STRIDE} + 0) 0 110 0 0", f"poke (g_fl + {2*S_STRIDE} + 4) 0 98 0 0",  f"poke (g_fl + {2*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {3*S_STRIDE} + 0) 0 110 0 0", f"poke (g_fl + {3*S_STRIDE} + 4) 0 158 0 0", f"poke (g_fl + {3*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {4*S_STRIDE} + 0) 0 190 0 0", f"poke (g_fl + {4*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {4*S_STRIDE} + 8) 0 0 0 0",
            # Trigger Bark and run 25 frames
            "press z", "run 2", "release z", "run 23",
            f"dump g_fl {5 * S_STRIDE}",
        ]
        bark_out = run_emu("\n".join(bark_lines) + "\n", save_file=Path(td) / "bark.sav", seed=11, mute=True)
        raw_bytes = [int(tok, 16) for tok in bark_out.split() if len(tok) == 2]
        assert len(raw_bytes) >= 5 * S_STRIDE, f"Failed to parse g_fl dump: {bark_out}"
        spos = []
        for i in range(5):
            b = bytes(raw_bytes[i * S_STRIDE : i * S_STRIDE + 8])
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

        # 3b. Verify Crouch stealth: dog crouched 16px from sheep gently nudges it WITHOUT alarming/running!
        crouch_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            f"poke (g_fl + {OFF_DOG} + 0) 0 100 0 0",
            f"poke (g_fl + {OFF_DOG} + 4) 0 128 0 0",
            f"poke (g_fl + {OFF_DOG} + 8) 0 0 0 0",
            f"poke (g_fl + {0*S_STRIDE} + 0) 0 116 0 0", f"poke (g_fl + {0*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {0*S_STRIDE} + 8) 0 0 0 0", f"poke (g_fl + {0*S_STRIDE} + 14) 0",
            f"poke (g_fl + {1*S_STRIDE} + 0) 0 132 0 0", f"poke (g_fl + {1*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {1*S_STRIDE} + 8) 0 0 0 0", f"poke (g_fl + {1*S_STRIDE} + 14) 0",
            "press x", "run 30", "release x",
            f"dump g_fl {2 * S_STRIDE}",
        ]
        cr_out = run_emu("\n".join(crouch_lines) + "\n", save_file=Path(td) / "crouch.sav", seed=12, mute=True)
        cr_bytes = [int(tok, 16) for tok in cr_out.split() if len(tok) == 2]
        s0x, s0y = struct.unpack("<ii", bytes(cr_bytes[0:8]))
        s0_alm = cr_bytes[14]
        s1x, s1y = struct.unpack("<ii", bytes(cr_bytes[S_STRIDE : S_STRIDE + 8]))
        s1_alm = cr_bytes[S_STRIDE + 14]
        print(f"Crouch stealth check: near(116)->({s0x/256:.1f},{s0y/256:.1f}) alm={s0_alm}, mid(132)->({s1x/256:.1f},{s1y/256:.1f}) alm={s1_alm}")
        assert s0_alm == 0 and s1_alm == 0, f"Crouched dog triggered alarm! alm=({s0_alm},{s1_alm})"
        assert 117.0 <= s0x / 256.0 <= 128.0, f"Near sheep did not nudge gently: {s0x/256:.1f}"

        # 3c. Verify Fast Wolf stuns contacted sheep (~4s) while nearby sheep scatter wildly!
        wolf_lines = [
            "run 15",
            "press right", "run 2", "release right", "run 6",
            "press right", "run 2", "release right", "run 6",
            "peek g_diff 2",
            "press z", "run 2", "release z", "run 10",
            # Keep dog far away at bottom-left, put Wolf at (100, 128), Sheep 0 right next at (110, 128), Sheep 1 at (144, 128)
            f"poke (g_fl + {OFF_DOG} + 0) 0 24 0 0", f"poke (g_fl + {OFF_DOG} + 4) 0 216 0 0",
            f"poke (g_fl + {OFF_WOLF}) 1 0 0 0 0 100 0 0 0 128 0 0 0 0 0 0 200 1",
            f"poke (g_fl + {0*S_STRIDE} + 0) 0 110 0 0", f"poke (g_fl + {0*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {0*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {1*S_STRIDE} + 0) 0 144 0 0", f"poke (g_fl + {1*S_STRIDE} + 4) 0 128 0 0", f"poke (g_fl + {1*S_STRIDE} + 8) 0 0 0 0",
            "run 30",
            f"dump g_fl {2 * S_STRIDE}",
        ]
        wf_out = run_emu("\n".join(wolf_lines) + "\n", save_file=Path(td) / "wolf.sav", seed=17, mute=True)
        wf_bytes = [int(tok, 16) for tok in wf_out.split() if len(tok) == 2]
        w_s0_stun = wf_bytes[17]
        w_s1x, w_s1y = struct.unpack("<ii", bytes(wf_bytes[S_STRIDE : S_STRIDE + 8]))
        w_dist = math.hypot(w_s1x / 256.0 - 144.0, w_s1y / 256.0 - 128.0)
        print(f"Wolf stun + scatter check: contacted sheep stun={w_s0_stun}f, neighbour moved {w_dist:.1f}px to ({w_s1x/256:.1f},{w_s1y/256:.1f})")
        assert w_s0_stun >= 180, f"Wolf did not stun contacted sheep! stun={w_s0_stun}"
        assert w_dist > 14.0 and w_s1x / 256.0 > 154.0, f"Nearby sheep did not scatter from wolf! dist={w_dist:.1f}"

        # 3d. Verify Hiker planted at pen entrance completely blocks sheep from entering the pen!
        hiker_seal_lines = [
            "run 15",
            "press right", "run 2", "release right", "run 6",
            "press z", "run 2", "release z", "run 10",
            # Plant Hiker active=2 at (202, 128) right across the pen entrance
            f"poke (g_fl + {OFF_HIKER}) 2 1 0 0 0 202 0 0 0 128 0 0 0 0 0 0 202 0 128 0 100 1",
            # Put 4 sheep right in front of the gate trying to enter, with dog behind pushing right!
            f"poke (g_fl + {0*S_STRIDE} + 0) 0 182 0 0", f"poke (g_fl + {0*S_STRIDE} + 4) 0 118 0 0",
            f"poke (g_fl + {1*S_STRIDE} + 0) 0 186 0 0", f"poke (g_fl + {1*S_STRIDE} + 4) 0 124 0 0",
            f"poke (g_fl + {2*S_STRIDE} + 0) 0 186 0 0", f"poke (g_fl + {2*S_STRIDE} + 4) 0 132 0 0",
            f"poke (g_fl + {3*S_STRIDE} + 0) 0 182 0 0", f"poke (g_fl + {3*S_STRIDE} + 4) 0 138 0 0",
            f"poke (g_fl + {OFF_DOG} + 0) 0 140 0 0", f"poke (g_fl + {OFF_DOG} + 4) 0 128 0 0",
            "run 60",
            f"dump (g_fl + {OFF_PENNED}) 1",
        ]
        hs_out = run_emu("\n".join(hiker_seal_lines) + "\n", save_file=Path(td) / "hseal.sav", seed=19, mute=True)
        hs_pen = int(hs_out.strip().split()[-1], 16)
        print(f"Hiker gate-seal check: {hs_pen}/4 entered while hiker blocked gate (expected 0)")
        assert hs_pen == 0, f"Sheep slipped past gate-blocking hiker ({hs_pen} entered)!"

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
            hills_lines.append(f"dump (g_fl + {OFF_CROW0}) 60")
        hills_out = run_emu("\n".join(hills_lines) + "\n", save_file=Path(td) / "hills.sav", seed=55, mute=True)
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
        for i in range(12):
            sx = 224 + (i % 4) * 14
            sy = 104 + (i // 4) * 20
            off = i * S_STRIDE
            crow_pen_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            crow_pen_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            crow_pen_lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        crow_pen_lines += [
            f"poke (g_fl + {OFF_CROW0}) 2 1 0 0 1 0 4 1 0 0 128 0 0 0 0 0 0 250 0",
            "run 160",
            f"dump (g_fl + {OFF_PENNED}) 1",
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
            f"poke (g_fl + {OFF_DOG} + 0) 0 38 1 0",
            f"poke (g_fl + {OFF_DOG} + 4) 0 128 0 0",
        ]
        for i in range(12):
            sx = 224 + (i % 4) * 14
            sy = 104 + (i // 4) * 20
            off = i * S_STRIDE
            pen_hold_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            pen_hold_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            pen_hold_lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        for i in range(12, 24):
            sx = 50 + ((i - 12) % 4) * 16
            sy = 80 + ((i - 12) // 4) * 24
            off = i * S_STRIDE
            pen_hold_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            pen_hold_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
        pen_hold_lines += [
            "run 10",
            "press z", "run 2", "release z",
            "press up", "run 40", "release up",
            "press z", "run 2", "release z",
            "press down", "run 76", "release down",
            f"peek (g_fl + {OFF_PENNED}) 12",
        ]
        run_emu("\n".join(pen_hold_lines) + "\n", save_file=Path(td) / "penhold.sav", seed=33, mute=True)
        print("Pen retention check (dog running & barking behind pen): 12/12 stayed penned!")

        # 4b2. Verify subtle gate-threshold gravity: sheep lined up right on the dirt patch drift inside!
        funnel_lines = [
            "run 15",
            "press z", "run 2", "release z", "run 10",
            f"poke (g_fl + {0*S_STRIDE} + 0) 0 198 0 0", f"poke (g_fl + {0*S_STRIDE} + 4) 0 118 0 0", f"poke (g_fl + {0*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {1*S_STRIDE} + 0) 0 202 0 0", f"poke (g_fl + {1*S_STRIDE} + 4) 0 124 0 0", f"poke (g_fl + {1*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {2*S_STRIDE} + 0) 0 202 0 0", f"poke (g_fl + {2*S_STRIDE} + 4) 0 132 0 0", f"poke (g_fl + {2*S_STRIDE} + 8) 0 0 0 0",
            f"poke (g_fl + {3*S_STRIDE} + 0) 0 198 0 0", f"poke (g_fl + {3*S_STRIDE} + 4) 0 138 0 0", f"poke (g_fl + {3*S_STRIDE} + 8) 0 0 0 0",
            "run 160",
            f"dump (g_fl + {OFF_PENNED}) 1",
        ]
        fn_out = run_emu("\n".join(funnel_lines) + "\n", save_file=Path(td) / "funnel.sav", seed=42, mute=True)
        fn_pen = int(fn_out.strip().split()[-1], 16)
        print(f"Gate-patch subtle gravity check: {fn_pen}/4 sheep wandered into pen")
        assert fn_pen >= 2, f"Gate-patch gravity too weak ({fn_pen}/4 entered)!"

        # 5. Verify All 24 Penned Victory -> Gate shuts -> Best Time persisted to SAVE:sheepdog.dat!
        lines = [
            "run 15",
            "press z", "run 2", "release z", "run 70",  # clk_secs = 1
        ]
        for i in range(24):
            sx = 230 + (i % 6) * 8
            sy = 96 + (i // 6) * 16
            off = i * S_STRIDE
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

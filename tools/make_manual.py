#!/usr/bin/env python3
"""Generate screenshots, upscaled 4bpp sprite portraits, and the 5x7 inch
printable PDF instruction manual for RP6502-SheepDog.

Outputs:
  docs/manual/img/*.png
  docs/manual/SheepDog_RP6502_Manual_5x7.pdf
"""

from __future__ import annotations

import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "llvm-mos" / "release" / "RP6502_SheepDog"
ROM = BUILD / "RP6502_SheepDog.rp6502"
EMU = BUILD / "rp6502-emu"
IMG_DIR = ROOT / "docs" / "manual" / "img"
MANUAL_HTML = ROOT / "docs" / "manual" / "manual.html"
MANUAL_PDF = ROOT / "docs" / "manual" / "SheepDog_RP6502_Manual_5x7.pdf"
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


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


def ffmpeg_crop_scale(src: Path, dst: Path, crop: str | None = None, scale: int = 1) -> None:
    vf = []
    if crop:
        vf.append(f"crop={crop}")
    if scale > 1:
        vf.append(f"scale=iw*{scale}:ih*{scale}:flags=neighbor")
    cmd = ["ffmpeg", "-y", "-i", str(src)]
    if vf:
        cmd += ["-vf", ",".join(vf)]
    cmd.append(str(dst))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------------------
# Pure-Python PNG reader/writer for crisp 4bpp transparent sprite portraits
# ---------------------------------------------------------------------------

def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def read_indexed_png(path: Path) -> tuple[int, int, list[tuple[int, int, int]], list[list[int]]]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    w = h = 0
    pal: list[tuple[int, int, int]] = []
    idat = bytearray()
    while pos < len(data):
        ln = struct.unpack_from(">I", data, pos)[0]
        tag = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + ln]
        pos += 12 + ln
        if tag == b"IHDR":
            w, h = struct.unpack_from(">II", chunk, 0)
        elif tag == b"PLTE":
            pal = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk), 3)]
        elif tag == b"IDAT":
            idat += chunk
    raw = zlib.decompress(bytes(idat))
    rows = []
    stride = w + 1
    for y in range(h):
        # Filter 0 (as written by gen_art.py)
        rows.append(list(raw[y * stride + 1 : y * stride + 1 + w]))
    return w, h, pal, rows


def write_rgba_png(path: Path, pixels: list[list[tuple[int, int, int, int]]]) -> None:
    h = len(pixels)
    w = len(pixels[0])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for r, g, b, a in row:
            raw.extend((r, g, b, a))
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def extract_sprite(sheet: Path, fw: int, fh: int, frame_idx: int, dst: Path,
                   scale: int = 6, pal_override: list[tuple[int, int, int]] | None = None) -> None:
    _, _, pal, rows = read_indexed_png(sheet)
    use_pal = pal_override if pal_override is not None else pal
    x0 = frame_idx * fw
    out: list[list[tuple[int, int, int, int]]] = []
    for y in range(fh):
        scaled_row: list[tuple[int, int, int, int]] = []
        for x in range(fw):
            idx = rows[y][x0 + x]
            if idx == 0:
                px = (0, 0, 0, 0)
            else:
                r, g, b = use_pal[idx]
                px = (r, g, b, 255)
            scaled_row.extend([px] * scale)
        for _ in range(scale):
            out.append(list(scaled_row))
    write_rgba_png(dst, out)


def read_pal_from_bin(pal_index: int) -> list[tuple[int, int, int]]:
    raw = (ROOT / "images" / "palettes.bin").read_bytes()
    base = pal_index * 32
    cols = []
    for i in range(16):
        v = struct.unpack_from("<H", raw, base + i * 2)[0]
        r = (v & 31) << 3
        g = ((v >> 6) & 31) << 3
        b = ((v >> 11) & 31) << 3
        cols.append((r, g, b))
    return cols


def capture_screenshots() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)

        # 1. Title screen (with best time already saved!)
        print("Capturing Title, Meadow, Bark, Crouch, Pause, Hills, Chaos, Victory & Time-Up...")
        sav = tdir / "manual.sav"

        # Seed a realistic best time (01:28) via quick Victory run first!
        win_lines = ["run 15", "press z", "run 2", "release z", "run 18"]
        for i in range(24):
            sx = 228 + (i % 6) * 8
            sy = 96 + (i // 6) * 18
            off = i * 17
            win_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            win_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            win_lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        # Set clk_secs = 88 (01:28)
        win_lines += [
            "poke clk_secs 88 0",
            "run 12",
            f'shot "{IMG_DIR}/won.png"',
        ]
        run_emu(win_lines, seed=42, save_file=sav)

        # Title screen with saved 01:28 best time + fresh Meadow field + Bark + Crouch + Pause
        main_lines = [
            "run 45",
            f'shot "{IMG_DIR}/title.png"',
            "press z", "run 2", "release z",
            "run 28",
            f'shot "{IMG_DIR}/field.png"',
            # Run up-right & crouch near flock
            "press right", "press up", "run 28", "release right", "release up",
            "press x", "run 16",
            f'shot "{IMG_DIR}/crouch.png"',
            "release x",
            # Bark with expanding acoustic arcs!
            "press z", "run 2", "release z", "run 5",
            f'shot "{IMG_DIR}/bark.png"',
            # Pause modal
            "press p", "run 2", "release p", "run 10",
            f'shot "{IMG_DIR}/pause.png"',
        ]
        run_emu(main_lines, seed=42, save_file=sav)

        # Driving into pen (19 penned, 5 streaming into the gate!)
        drive_lines = ["run 15", "press z", "run 2", "release z", "run 15"]
        for i in range(19):
            sx = 232 + (i % 5) * 9
            sy = 96 + (i // 5) * 18
            off = i * 17
            drive_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            drive_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            drive_lines.append(f"poke (g_fl + {off} + 8) 0 0 0 0")
        for k, (sx, sy) in enumerate(((176, 118), (184, 128), (194, 124), (186, 138), (170, 130))):
            off = (19 + k) * 17
            drive_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            drive_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
            drive_lines.append(f"poke (g_fl + {off} + 8) 0 1 0 0")
        drive_lines += [
            "poke (g_fl + 408 + 0) 0 132 0 0",
            "poke (g_fl + 408 + 4) 0 128 0 0",
            "poke clk_secs 64 0",
            "press right", "run 12", "release right",
            f'shot "{IMG_DIR}/drive.png"',
        ]
        run_emu(drive_lines, seed=42, save_file=tdir / "drv.sav")

        # Time Up screen (at 05:00 with 19/24 penned)
        over_lines = ["run 15", "press z", "run 2", "release z", "run 15"]
        for i in range(19):
            sx = 232 + (i % 5) * 9
            sy = 96 + (i // 5) * 18
            off = i * 17
            over_lines.append(f"poke (g_fl + {off} + 0) 0 {(sx & 255)} {(sx >> 8)} 0")
            over_lines.append(f"poke (g_fl + {off} + 4) 0 {(sy & 255)} {(sy >> 8)} 0")
        over_lines += [
            "poke clk_secs 43 1",  # 299 = 0x012B -> lo=43, hi=1
            "run 70",
            f'shot "{IMG_DIR}/timeup.png"',
        ]
        run_emu(over_lines, seed=42, save_file=tdir / "ovr.sav")

        # Stage 2 Hills & Stage 4 Chaos showcase
        hills_lines = [
            "run 15", "press right", "run 2", "release right", "run 6",
            "press z", "run 2", "release z", "run 620",
            f'shot "{IMG_DIR}/hills.png"',
        ]
        run_emu(hills_lines, seed=55, save_file=tdir / "hls.sav")

        chaos_lines = [
            "run 15", "press left", "run 2", "release left", "run 6",
            "press z", "run 2", "release z", "run 620",
            "press right", "press up", "run 30", "release right", "release up",
            "press z", "run 2", "release z", "run 6",
            f'shot "{IMG_DIR}/chaos.png"',
        ]
        run_emu(chaos_lines, seed=77, save_file=tdir / "chs.sav")

        # Cropped HUD strip & open/shut gate close-ups
        ffmpeg_crop_scale(IMG_DIR / "field.png", IMG_DIR / "hud.png", crop="320:24:0:0", scale=2)
        ffmpeg_crop_scale(IMG_DIR / "drive.png", IMG_DIR / "gate_open.png", crop="112:120:188:68", scale=2)
        ffmpeg_crop_scale(IMG_DIR / "won.png", IMG_DIR / "gate_shut.png", crop="112:120:188:68", scale=2)

    # Upscaled transparent 4bpp sprite portraits directly from our sprite sheets!
    print("Extracting crisp upscaled 4bpp sprite portraits...")
    img = ROOT / "images"
    extract_sprite(img / "sheep.png", 12, 12, 2, IMG_DIR / "spr_sheep_graze.png", scale=6)
    extract_sprite(img / "sheep.png", 12, 12, 0, IMG_DIR / "spr_sheep_run.png", scale=6)
    extract_sprite(img / "sheep.png", 12, 12, 0, IMG_DIR / "spr_ram.png", scale=6, pal_override=read_pal_from_bin(11))
    extract_sprite(img / "dog.png",   16, 12, 0, IMG_DIR / "spr_dog_run.png", scale=6)
    extract_sprite(img / "dog.png",   16, 12, 4, IMG_DIR / "spr_dog_crouch.png", scale=6)
    extract_sprite(img / "dog.png",   16, 12, 5, IMG_DIR / "spr_dog_bark.png", scale=6)
    extract_sprite(img / "crow.png",  12, 12, 0, IMG_DIR / "spr_crow.png", scale=6)
    extract_sprite(img / "hiker.png", 12, 16, 0, IMG_DIR / "spr_hiker.png", scale=5)
    extract_sprite(img / "wolf.png",  16, 12, 0, IMG_DIR / "spr_wolf.png", scale=6)


def render_pdf() -> None:
    if not CHROME.exists():
        raise FileNotFoundError(f"Google Chrome not found at {CHROME}")
    print(f"Rendering {MANUAL_PDF.relative_to(ROOT)} via headless Chrome...")
    subprocess.run(
        [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={MANUAL_PDF}",
            MANUAL_HTML.as_uri(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    size_kb = MANUAL_PDF.stat().st_size / 1024.0
    print(f"Created {MANUAL_PDF.relative_to(ROOT)} ({size_kb:.1f} KB)")


def main() -> None:
    capture_screenshots()
    if MANUAL_HTML.exists():
        render_pdf()
    else:
        print(f"Images ready in {IMG_DIR}. Write {MANUAL_HTML} then re-run to render PDF.")


if __name__ == "__main__":
    main()

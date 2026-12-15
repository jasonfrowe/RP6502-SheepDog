#!/usr/bin/env python3
"""Generate all 4bpp Mode 2 & Mode 5 graphics, palettes, custom bevelled font,
giant SHEEPDOG title logo, lush grass meadow tileset, and animated sprites
for RP6502-SheepDog. ZERO Mode 1 text!

Outputs:
  images/palettes.bin
  images/tiles_field.png  (8x8 4bpp meadow grass, wildflowers, hedges, timber pen & gate)
  images/tiles_ui.png     (8x8 4bpp custom bevelled font, barnwood HUD, icons, SHEEPDOG logo)
  images/sheep.png        (12x12 x 5 frames: walk A/B, graze A/B, startled)
  images/dog.png          (16x12 x 6 frames: gallop A/B, idle, rest, crouch, bark)
  images/wolf.png         (16x12 x 3 frames: lope A/B, snarl)
  images/crow.png         (12x12 x 3 frames: wings up, wings down, ground shadow)
  images/hiker.png        (12x16 x 3 frames: stroll A/B, startled jog)
  images/fx.png           (12x12 x 4 frames: bark ring 1/2, alert !, pen sparkle)
  src/gen/assets.h
"""

from __future__ import annotations

import math
import random
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "images"
GEN = ROOT / "src" / "gen"

# ---------------------------------------------------------------------------
# Pure-Python 8-bit indexed PNG writer + RP6502 RGB555A encoder
# ---------------------------------------------------------------------------

def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_indexed_png(path: Path, pixels: list[list[int]], palette: list[tuple[int, int, int]]) -> None:
    h = len(pixels)
    w = len(pixels[0])
    pal = list(palette) + [(0, 0, 0)] * (16 - len(palette))
    plte = b"".join(bytes(c) for c in pal[:16])
    trns = bytes([0] + [255] * 15)
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        raw.extend(row)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"PLTE", plte)
        + _chunk(b"tRNS", trns)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def rgb555_a(r: int, g: int, b: int, opaque: bool = True) -> int:
    return (((b >> 3) & 31) << 11) | (((g >> 3) & 31) << 6) | ((1 if opaque else 0) << 5) | ((r >> 3) & 31)


def hstack_frames(frames: list[list[list[int]]]) -> list[list[int]]:
    h = len(frames[0])
    out = []
    for y in range(h):
        row = []
        for f in frames:
            row.extend(f[y])
        out.append(row)
    return out


# ---------------------------------------------------------------------------
# Palettes (15 x 16-color RGB555A)
# ---------------------------------------------------------------------------

PALETTES: list[tuple[str, list[tuple[int, int, int]]]] = [
    # 0: Sunlit lush green meadow (Meadow difficulty + Title)
    ("PAL_FIELD", [
        (28, 108, 34),   # 0: base meadow green (opaque background on Plane 0!)
        (22, 92, 28),    # 1: deeper grass shadow
        (38, 128, 42),   # 2: rich mid-meadow green
        (56, 152, 52),   # 3: sunlit grass highlight
        (92, 184, 68),   # 4: bright clover/blade tip
        (14, 58, 22),    # 5: deep hedgerow shadow
        (20, 78, 28),    # 6: hedgerow foliage
        (78, 52, 28),    # 7: dark timber / earth shadow
        (124, 82, 42),   # 8: warm oak fence wood
        (174, 122, 66),  # 9: sunlit fence highlight
        (142, 118, 72),  # 10: worn dirt / pen floor
        (188, 162, 98),  # 11: golden straw / dry track
        (248, 248, 236), # 12: daisy white
        (252, 220, 64),  # 13: buttercup gold
        (108, 192, 248), # 14: sky-blue wildflower
        (232, 82, 96),   # 15: hedgerow berry / poppy red
    ]),
    # 1: Golden afternoon hills (Hills & Highlands difficulty)
    ("PAL_FIELD_HILLS", [
        (36, 110, 32),   # 0: warm sunlit meadow
        (26, 92, 26),    # 1: deep grass shadow
        (48, 130, 40),   # 2: warm mid-green
        (72, 156, 48),   # 3: golden-green highlight
        (118, 188, 66),  # 4: sunlit blade tip
        (18, 56, 20),    # 5: hedgerow dark
        (26, 76, 26),    # 6: hedgerow leaf
        (82, 52, 26),    # 7: timber shadow
        (132, 84, 40),   # 8: oak wood
        (184, 128, 64),  # 9: sunlit oak
        (152, 122, 70),  # 10: worn dirt
        (204, 174, 102), # 11: straw highlight
        (252, 248, 232), # 12: daisy white
        (255, 208, 48),  # 13: marigold yellow
        (176, 120, 232), # 14: highland heather purple
        (236, 96, 76),   # 15: wild poppy
    ]),
    # 2: Moody windswept twilight pasture (Chaos difficulty)
    ("PAL_FIELD_STORM", [
        (20, 82, 40),    # 0: windswept emerald
        (14, 66, 32),    # 1: deep turf shadow
        (28, 102, 48),   # 2: mid grass
        (44, 126, 62),   # 3: cool highlight
        (74, 156, 86),   # 4: wind-swept tip
        (10, 42, 24),    # 5: deep hedge
        (16, 60, 34),    # 6: hedge foliage
        (66, 44, 28),    # 7: wet timber dark
        (108, 72, 42),   # 8: wet oak
        (152, 108, 64),  # 9: oak highlight
        (114, 96, 64),   # 10: damp earth
        (156, 136, 86),  # 11: damp straw
        (228, 238, 242), # 12: pale wildflower
        (244, 204, 68),  # 13: gorse yellow
        (156, 118, 224), # 14: heather violet
        (224, 72, 88),   # 15: crimson blossom
    ]),
    # 3: Rustic barnwood HUD & modal console
    ("PAL_HUD", [
        (0, 0, 0),       # 0: transparent
        (24, 16, 12),    # 1: dark recessed plaque well / shadow
        (56, 36, 20),    # 2: dark mahogany timber
        (92, 60, 32),    # 3: mid barnwood
        (140, 96, 52),   # 4: warm sunlit oak trim
        (192, 144, 82),  # 5: bright wood bevel / brass rivet
        (252, 248, 236), # 6: crisp cream-white font top
        (216, 224, 212), # 7: font mid
        (148, 160, 148), # 8: font bevel bottom
        (10, 12, 10),    # 9: font drop shadow
        (80, 236, 104),  # 10: emerald OK / sheep icon green
        (255, 216, 64),  # 11: sunlit gold / clock / stars
        (248, 84, 72),   # 12: alert red / wolf LED
        (88, 212, 248),  # 13: sky cyan / crouch LED
        (248, 248, 244), # 14: pure wool white (mini sheep icon)
        (44, 40, 38),    # 15: charcoal face/outline
    ]),
    # 4: Giant sculpted SHEEPDOG title logo
    ("PAL_LOGO", [
        (0, 0, 0),       # 0: transparent
        (255, 252, 228), # 1: sunlit cream highlight
        (255, 212, 64),  # 2: rich golden body
        (216, 144, 32),  # 3: warm amber lower gradient
        (132, 76, 22),   # 4: deep wood-carved bevel
        (24, 18, 10),    # 5: bold drop shadow
        (120, 232, 92),  # 6: grass accent
        (64, 176, 56),   # 7: meadow accent
    ]),
    # 5..9: Scanline-banded bevelled 4bpp text palettes (idx 6=top, 7=mid, 8=bot, 9=shadow)
    ("PAL_TXT_WHITE", [
        (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
        (255, 255, 248), (228, 236, 224), (168, 184, 168), (12, 24, 14),
    ]),
    ("PAL_TXT_GOLD", [
        (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
        (255, 248, 176), (255, 212, 56), (196, 128, 20), (24, 16, 6),
    ]),
    ("PAL_TXT_GREEN", [
        (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
        (212, 255, 196), (112, 240, 104), (44, 168, 56), (10, 26, 12),
    ]),
    ("PAL_TXT_RED", [
        (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
        (255, 208, 196), (252, 88, 72), (184, 32, 32), (24, 8, 8),
    ]),
    ("PAL_TXT_CYAN", [
        (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
        (212, 252, 255), (96, 220, 252), (36, 148, 204), (10, 22, 30),
    ]),
    # 10: Fluffy White Sheep sprite palette
    ("PAL_SHEEP", [
        (0, 0, 0),       # 0: transparent
        (20, 24, 20),    # 1: dark outline & hooves
        (44, 40, 44),    # 2: charcoal face & ears
        (80, 76, 84),    # 3: face highlight
        (168, 176, 168), # 4: cool wool underside shadow
        (228, 228, 214), # 5: warm creamy fleece body
        (255, 255, 248), # 6: bright sunlit wool crown
        (244, 164, 164), # 7: rosy pink nose/ear inner
        (255, 255, 255), # 8: bright eye glint
    ]),
    # 11: Stubborn Horned Ram / Black-faced ewe palette
    ("PAL_RAM", [
        (0, 0, 0),       # 0: transparent
        (20, 18, 16),    # 1: dark outline & hooves
        (36, 30, 28),    # 2: dark charcoal face
        (72, 62, 56),    # 3: face highlight
        (148, 134, 114), # 4: tawny fleece shadow
        (212, 196, 166), # 5: warm highland fleece
        (244, 232, 204), # 6: sunlit fleece crown
        (224, 164, 56),  # 7: curved golden ram horn
        (255, 228, 136), # 8: horn highlight
    ]),
    # 12: Border Collie Sheepdog sprite palette
    ("PAL_DOG", [
        (0, 0, 0),       # 0: transparent
        (16, 16, 20),    # 1: jet-black coat & outline
        (44, 48, 58),    # 2: sleek dark slate sheen
        (84, 92, 108),   # 3: sunlit coat rim
        (196, 204, 208), # 4: shaded white fur
        (252, 252, 248), # 5: snowy white ruff, paws, tail tip
        (172, 108, 52),  # 6: warm tan eyebrow/ear accent
        (248, 112, 132), # 7: bright pink tongue
        (255, 224, 128), # 8: brass collar tag
        (216, 48, 48),   # 9: red bandana / collar!
    ]),
    # 13: Prowling Grey Timber Wolf sprite palette
    ("PAL_WOLF", [
        (0, 0, 0),       # 0: transparent
        (18, 20, 24),    # 1: dark outline
        (56, 62, 72),    # 2: charcoal dorsal fur
        (98, 108, 122),  # 3: wolf grey coat
        (148, 158, 172), # 4: silver flank & ruff
        (206, 212, 220), # 5: pale belly / fangs
        (255, 204, 32),  # 6: fierce glowing amber eye
        (224, 56, 64),   # 7: crimson snarl/tongue
    ]),
    # 14: Crow, Hiker, and FX (bark wave, alert !, sparkle star)
    ("PAL_HAZARD", [
        (0, 0, 0),       # 0: transparent
        (16, 20, 28),    # 1: dark outline / crow black
        (42, 54, 76),    # 2: glossy blue-black crow wing
        (86, 108, 140),  # 3: crow feather sheen / denim jeans
        (248, 196, 44),  # 4: crow beak / straw hat / gold star
        (255, 244, 168), # 5: bright star/bark inner highlight
        (216, 52, 48),   # 6: red hiker backpack / alert !
        (248, 104, 84),  # 7: hiker flannel highlight / alert glow
        (244, 196, 152), # 8: hiker skin tone
        (124, 78, 42),   # 9: hiking boots / walking stick
        (22, 62, 24),    # 10: soft dark-green ground shadow (for crow!)
        (196, 244, 255), # 11: bark acoustic ring outer cyan-white
        (255, 255, 255), # 12: pure white core
    ]),
]

# ---------------------------------------------------------------------------
# Custom 6x7 Bevelled Arcade Pixel Font (ASCII 32..95, zero Mode 1!)
# ---------------------------------------------------------------------------

FONT_5X7: dict[str, list[str]] = {
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    '"': [".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."],
    "#": [".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#.", "....."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."],
    "%": ["##..#", "##.#.", "..#..", ".#...", "#.##.", "#..##", "....."],
    "&": [".##..", "#..#.", ".##..", "#.#.#", "#..#.", ".##.#", "....."],
    "'": ["..#..", "..#..", ".....", ".....", ".....", ".....", "....."],
    "(": ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."],
    ")": [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."],
    "*": ["..#..", "#.#.#", ".###.", "#.#.#", "..#..", ".....", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    "0": [".###.", "#..##", "#.###", "###.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    "<": ["...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    ">": [".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."],
    "?": [".###.", "#...#", "...#.", "..#..", "..#..", ".....", "..#.."],
    "@": [".###.", "#...#", "#.###", "#.#.#", "#.###", "#....", ".###."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#..##", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "[": [".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."],
    "\\": ["#....", ".#...", ".#...", "..#..", "...#.", "...#.", "....#"],
    "]": [".###.", "...#.", "...#.", "...#.", "...#.", "...#.", ".###."],
    "^": ["..#..", ".#.#.", "#...#", ".....", ".....", ".....", "....."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
}


def make_font_tile(ch: str) -> list[list[int]]:
    rows = FONT_5X7.get(ch, FONT_5X7[" "])
    tile = [[0] * 8 for _ in range(8)]
    # Drop shadow first (shifted +1, +1)
    for y in range(7):
        for x in range(5):
            if rows[y][x] == "#":
                tile[y + 1][x + 2] = 9
    # Bevelled gradient body (top=6, mid=7, bottom=8)
    for y in range(7):
        col = 6 if y <= 1 else (7 if y <= 4 else 8)
        for x in range(5):
            if rows[y][x] == "#":
                tile[y][x + 1] = col
    return tile


# ---------------------------------------------------------------------------
# 1. Meadow Field Tileset (8x8 4bpp)
# ---------------------------------------------------------------------------

def blank_tile(c: int = 0) -> list[list[int]]:
    return [[c] * 8 for _ in range(8)]


def make_field_tiles() -> tuple[list[list[list[int]]], dict[str, int]]:
    tiles: list[list[list[int]]] = []
    ids: dict[str, int] = {}

    def add(name: str, t: list[list[int]]) -> int:
        idx = len(tiles)
        tiles.append(t)
        ids[name] = idx
        return idx

    rng = random.Random(7800)

    # 0..5: Six seamless painterly sunlit meadow grass tiles
    for k in range(6):
        t = blank_tile(0)
        # Soft sunlit speckles & grass blades
        for y in range(8):
            for x in range(8):
                r = rng.random()
                if r < 0.22:
                    t[y][x] = 2
                elif r < 0.30:
                    t[y][x] = 1
                elif r < 0.36:
                    t[y][x] = 3
        # Add 2-3 cute upright grass tufts (2px high blades)
        for _ in range(2 + (k % 2)):
            bx = rng.randint(1, 6)
            by = rng.randint(2, 7)
            t[by][bx] = 1
            t[by - 1][bx] = 3
            if by >= 2 and rng.random() < 0.6:
                t[by - 2][min(7, bx + (1 if k & 1 else -1))] = 4
        add(f"FT_GRASS_{k}", t)

    # 6: White daisies in grass
    t = [row[:] for row in tiles[0]]
    for cx, cy in [(2, 3), (6, 5)]:
        t[cy][cx] = 13  # yellow center
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            if 0 <= cx + dx < 8 and 0 <= cy + dy < 8:
                t[cy + dy][cx + dx] = 12
    add("FT_DAISY", t)

    # 7: Golden buttercups
    t = [row[:] for row in tiles[1]]
    for cx, cy in [(2, 2), (5, 5), (6, 2)]:
        t[cy][cx] = 13
        if cy + 1 < 8:
            t[cy + 1][cx] = 4
    add("FT_BUTTERCUP", t)

    # 8: Sky-blue wildflower / heather patch
    t = [row[:] for row in tiles[2]]
    for cx, cy in [(3, 2), (5, 4), (2, 6)]:
        t[cy][cx] = 14
        if cx + 1 < 8:
            t[cy][cx + 1] = 12
    add("FT_BLUEBELL", t)

    # 9: Lush clover tuft
    t = [row[:] for row in tiles[3]]
    for cx, cy in [(2, 4), (5, 3)]:
        t[cy][cx] = 1
        t[cy - 1][cx] = 4
        t[cy][cx + 1] = 3
        t[cy - 1][cx + 1] = 4
    add("FT_CLOVER", t)

    # 10..11: Soft worn earth & clover path leading into pen gate
    for k in range(2):
        t = blank_tile(10)
        for y in range(8):
            for x in range(8):
                r = rng.random()
                if r < 0.16:
                    t[y][x] = 11
                elif r < 0.28:
                    t[y][x] = 7
                elif r < 0.44:
                    t[y][x] = 2
                elif (y in (0, 7) or x in (0, 7)) and r < 0.72:
                    t[y][x] = 0
        add(f"FT_PATH_{k}", t)

    # 12..13: Soft sunlit warm-clover pasture inside the sheep pen (no harsh grid stripes!)
    for k in range(2):
        t = blank_tile(2)
        for y in range(8):
            for x in range(8):
                r = rng.random()
                if r < 0.24:
                    t[y][x] = 3
                elif r < 0.38:
                    t[y][x] = 0
                elif r < 0.48:
                    t[y][x] = 10
        # Just 1 subtle golden hay wisp per tile
        sx = rng.randint(1, 5)
        sy = rng.randint(2, 6)
        t[sy][sx] = 11
        t[sy][sx + 1] = 10
        add(f"FT_PEN_FLOOR_{k}", t)

    # 14..17: Leafy farm hedgerow borders (top, bottom, left, right + corner)
    def make_hedge(edge: str) -> list[list[int]]:
        t = blank_tile(6)
        for y in range(8):
            for x in range(8):
                d = (x * 3 + y * 5) & 7
                if d in (0, 1):
                    t[y][x] = 5
                elif d in (5, 6):
                    t[y][x] = 2
                elif d == 7:
                    t[y][x] = 3
        # Add cute red berries/blossoms occasionally
        if edge in ("T", "B"):
            t[3][2] = 15
            t[4][6] = 13
        if edge == "T":
            for x in range(8):
                t[7][x] = 1
                t[6][x] = 5 if (x & 1) else 6
        elif edge == "B":
            for x in range(8):
                t[0][x] = 3 if (x & 1) else 2
                t[1][x] = 6
        elif edge == "L":
            for y in range(8):
                t[y][7] = 1
                t[y][6] = 5 if (y & 1) else 6
        elif edge == "R":
            for y in range(8):
                t[y][0] = 3 if (y & 1) else 2
                t[y][1] = 6
        return t

    add("FT_HEDGE_T", make_hedge("T"))
    add("FT_HEDGE_B", make_hedge("B"))
    add("FT_HEDGE_L", make_hedge("L"))
    add("FT_HEDGE_R", make_hedge("R"))
    add("FT_HEDGE_C", make_hedge("C"))

    # 19..28: 3D-shaded Timber Pen Fences & Animated Wooden Gate
    # Horizontal double-rail fence
    t = blank_tile(0)
    for x in range(8):
        t[0][x] = 2
        t[1][x] = 9  # sunlit upper rail top
        t[2][x] = 8  # upper rail mid
        t[3][x] = 7  # upper rail underside
        t[4][x] = 1  # grass shadow between rails
        t[5][x] = 9  # lower rail top
        t[6][x] = 8  # lower rail mid
        t[7][x] = 1  # ground shadow
    # Periodic fence post in middle
    for y in range(1, 7):
        t[y][3] = 9
        t[y][4] = 8
        t[y][5] = 7
    add("FT_FENCE_H", t)

    # Vertical fence (left/right side of pen)
    t = blank_tile(0)
    for y in range(8):
        t[y][1] = 1
        t[y][2] = 9  # sunlit left edge
        t[y][3] = 8  # wood body
        t[y][4] = 8
        t[y][5] = 7  # dark right shadow
        t[y][6] = 1  # grass shadow
    # Cross-brace peg
    t[3][2] = 11
    t[3][3] = 9
    t[4][3] = 7
    add("FT_FENCE_V", t)

    # Fence corners (sturdy square corner post with brass cap!)
    def make_corner(east: bool, west: bool, north: bool, south: bool) -> list[list[int]]:
        t = blank_tile(0)
        if west:
            for x in range(0, 4):
                t[1][x] = 9; t[2][x] = 8; t[3][x] = 7
                t[5][x] = 9; t[6][x] = 8; t[7][x] = 1
        if east:
            for x in range(4, 8):
                t[1][x] = 9; t[2][x] = 8; t[3][x] = 7
                t[5][x] = 9; t[6][x] = 8; t[7][x] = 1
        if north:
            for y in range(0, 4):
                t[y][2] = 9; t[y][3] = 8; t[y][4] = 8; t[y][5] = 7
        if south:
            for y in range(4, 8):
                t[y][2] = 9; t[y][3] = 8; t[y][4] = 8; t[y][5] = 7
        # Sturdy square post center
        for y in range(1, 7):
            for x in range(1, 7):
                if y == 1 or x == 1:
                    t[y][x] = 11
                elif y == 6 or x == 6:
                    t[y][x] = 7
                else:
                    t[y][x] = 8 if ((x + y) & 1) else 9
        return t

    add("FT_FENCE_TL", make_corner(east=True, west=False, north=False, south=True))
    add("FT_FENCE_TR", make_corner(east=False, west=True, north=False, south=True))
    add("FT_FENCE_BL", make_corner(east=True, west=False, north=True, south=False))
    add("FT_FENCE_BR", make_corner(east=False, west=True, north=True, south=False))

    # Gate posts (top & bottom of pen gate opening, with iron hinge glint!)
    t_top = make_corner(east=False, west=False, north=True, south=False)
    t_top[6][3] = 12; t_top[6][4] = 12  # metal hinge bracket
    add("FT_GATE_TOP", t_top)

    t_bot = make_corner(east=False, west=False, north=False, south=True)
    t_bot[1][3] = 12; t_bot[1][4] = 12  # latch bracket
    add("FT_GATE_BOT", t_bot)

    # Closed Wooden Gate (distinct bright golden-timber barred gate when all 24 are penned!)
    t = blank_tile(0)
    for y in range(8):
        t[y][1] = 1
        t[y][2] = 11  # bright sunlit gate bar
        t[y][3] = 9
        t[y][4] = 8
        t[y][5] = 7
        t[y][6] = 1
    # Diagonal iron/wood cross-latch bar
    for k in range(8):
        t[k][min(6, 2 + (k >> 1))] = 11
    add("FT_GATE_SHUT", t)

    return tiles, ids


# ---------------------------------------------------------------------------
# 2. UI Tileset: Custom 4bpp Font + Barnwood Console + Icons + SHEEPDOG Logo
# ---------------------------------------------------------------------------

BIG_LOGO_LETTERS: dict[str, list[str]] = {
    "S": [
        ".#####.",
        "##...##",
        "##.....",
        ".#####.",
        ".....##",
        "##...##",
        ".#####.",
    ],
    "H": [
        "##...##",
        "##...##",
        "##...##",
        "#######",
        "##...##",
        "##...##",
        "##...##",
    ],
    "E": [
        "#######",
        "##.....",
        "##.....",
        "#####..",
        "##.....",
        "##.....",
        "#######",
    ],
    "P": [
        "######.",
        "##...##",
        "##...##",
        "######.",
        "##.....",
        "##.....",
        "##.....",
    ],
    "D": [
        "#####..",
        "##..##.",
        "##...##",
        "##...##",
        "##...##",
        "##..##.",
        "#####..",
    ],
    "O": [
        ".#####.",
        "##...##",
        "##...##",
        "##...##",
        "##...##",
        "##...##",
        ".#####.",
    ],
    "G": [
        ".#####.",
        "##...##",
        "##.....",
        "##..###",
        "##...##",
        "##...##",
        ".#####.",
    ],
}


def make_sheepdog_logo_bitmap() -> list[list[int]]:
    """Sculpted 256x40 (32x5 tiles) golden-wood SHEEPDOG banner logo."""
    W, H = 256, 40
    buf = [[0] * W for _ in range(H)]
    word = "SHEEPDOG"
    # Each letter is 7x7 logical pixels scaled 4x4 = 28x28 + 4px gap = 32px pitch -> 8*32 = 256px!
    scale_x, scale_y = 4, 4
    y0 = 4
    for li, ch in enumerate(word):
        glyph = BIG_LOGO_LETTERS[ch]
        x0 = li * 32 + 2
        # Bold dark drop shadow (+2, +3)
        for gy in range(7):
            for gx in range(7):
                if glyph[gy][gx] == "#":
                    for dy in range(scale_y):
                        for dx in range(scale_x):
                            py = y0 + gy * scale_y + dy + 3
                            px = x0 + gx * scale_x + dx + 2
                            if 0 <= px < W and 0 <= py < H:
                                buf[py][px] = 5
        # Sculpted golden-wood bevelled body
        for gy in range(7):
            for gx in range(7):
                if glyph[gy][gx] == "#":
                    for dy in range(scale_y):
                        for dx in range(scale_x):
                            py = y0 + gy * scale_y + dy
                            px = x0 + gx * scale_x + dx
                            if not (0 <= px < W and 0 <= py < H):
                                continue
                            # Crisp sculpted shading from top-cream to rich gold to warm bevel
                            rel_y = gy * scale_y + dy
                            if rel_y <= 3 or (dy == 0 and gy == 0):
                                c = 1
                            elif rel_y <= 13:
                                c = 2
                            elif rel_y <= 21:
                                c = 3
                            else:
                                c = 4
                            # Subtle horizontal retro scanline highlight
                            if dy == 0 and rel_y > 3 and rel_y < 20:
                                c = max(1, c - 1)
                            buf[py][px] = c
    return buf


def make_ui_tiles() -> tuple[list[list[list[int]]], dict[str, int], list[list[int]]]:
    tiles: list[list[list[int]]] = []
    ids: dict[str, int] = {}

    # 0..63: Custom bevelled 4bpp font (ASCII 32..95)
    for code in range(32, 96):
        tiles.append(make_font_tile(chr(code)))
    ids["UI_TRANS"] = 0

    def add(name: str, t: list[list[int]]) -> int:
        idx = len(tiles)
        tiles.append(t)
        ids[name] = idx
        return idx

    # Rustic barnwood HUD frame tiles (PAL_HUD: 1=well, 2=mahogany, 3=barnwood, 4=oak, 5=brass)
    t = blank_tile(3)
    for x in range(8):
        t[0][x] = 5; t[1][x] = 4; t[6][x] = 2; t[7][x] = 1
    t[3][3] = 5; t[4][3] = 2  # brass nail rivet
    add("UI_TOP_RIM", t)

    t = blank_tile(3)
    for x in range(8):
        t[0][x] = 1; t[1][x] = 2; t[6][x] = 4; t[7][x] = 2
    t[4][4] = 5
    add("UI_BOT_RIM", t)

    # Corners
    for cname, top, left in [("UI_CORNER_TL", True, True), ("UI_CORNER_TR", True, False),
                             ("UI_CORNER_BL", False, True), ("UI_CORNER_BR", False, False)]:
        t = blank_tile(3)
        for i in range(8):
            t[0 if top else 7][i] = 5 if top else 2
            t[i][0 if left else 7] = 5 if left else 2
        t[3 if top else 4][3 if left else 4] = 5  # corner brass stud
        add(cname, t)

    # Panel wall & recessed dark slate well
    t = blank_tile(3)
    for y in range(8):
        t[y][0] = 4; t[y][7] = 2
    add("UI_PANEL", t)

    t = blank_tile(1)
    for x in range(8):
        t[0][x] = 2
    add("UI_WELL", t)

    t = blank_tile(1)
    for y in range(8):
        t[y][0] = 3; t[y][1] = 2
    add("UI_WELL_L", t)

    t = blank_tile(1)
    for y in range(8):
        t[y][7] = 2; t[y][6] = 2
    add("UI_WELL_R", t)

    t = blank_tile(1)
    for y in range(8):
        t[y][3] = 4; t[y][4] = 2
    add("UI_DIV", t)

    t = blank_tile(3)
    for x in range(8):
        t[0][x] = 1; t[2][x] = 4; t[5][x] = 2; t[7][x] = 1
    t[3][2] = 5; t[3][6] = 5
    add("UI_RIVET_H", t)

    # Mini HUD icons (8x8 in PAL_HUD)
    def icon_from_art(art: list[str], cmap: dict[str, int]) -> list[list[int]]:
        return [[cmap.get(art[y][x], 0) for x in range(8)] for y in range(8)]

    # Cute mini sheep icon!
    add("UI_ICO_SHEEP", icon_from_art([
        "........",
        "..WWWW..",
        ".WWWWWW.",
        ".WWWWWWf",
        ".WWWWff.",
        "..WWWW..",
        "..f..f..",
        "........",
    ], {"W": 14, "f": 15}))

    # Clock icon (gold)
    add("UI_ICO_CLOCK", icon_from_art([
        "..GGGG..",
        ".G....G.",
        "G..G...G",
        "G..GG..G",
        "G......G",
        ".G....G.",
        "..GGGG..",
        "........",
    ], {"G": 11}))

    # Bark / Dog icon (cyan/gold)
    add("UI_ICO_BARK", icon_from_art([
        "........",
        "....C...",
        "..GG.C..",
        ".GGG..C.",
        "..GG.C..",
        "....C...",
        "........",
        "........",
    ], {"G": 11, "C": 13}))

    # Status LEDs
    for lname, col in [("UI_LED_GREEN", 10), ("UI_LED_GOLD", 11), ("UI_LED_RED", 12), ("UI_LED_CYAN", 13), ("UI_LED_OFF", 2)]:
        t = blank_tile(0)
        for y in range(2, 6):
            for x in range(2, 6):
                t[y][x] = col
        if col != 2:
            t[2][2] = 6
        add(lname, t)

    # Deduplicated 32x5 giant SHEEPDOG logo
    logo_bmp = make_sheepdog_logo_bitmap()
    logo_map: list[list[int]] = []
    cache: dict[tuple[int, ...], int] = {}
    for tr in range(5):
        row_ids = []
        for tc in range(32):
            tile = [logo_bmp[tr * 8 + y][tc * 8:tc * 8 + 8] for y in range(8)]
            key = tuple(v for r in tile for v in r)
            if all(v == 0 for v in key):
                row_ids.append(0)
            elif key in cache:
                row_ids.append(cache[key])
            else:
                idx = len(tiles)
                tiles.append(tile)
                cache[key] = idx
                row_ids.append(idx)
        logo_map.append(row_ids)

    return tiles, ids, logo_map


# ---------------------------------------------------------------------------
# 3. Rich 4bpp Mode 5 Sprites (Facing Right; HFLIP for Left!)
# ---------------------------------------------------------------------------

def parse_sprite(art: list[str], cmap: dict[str, int]) -> list[list[int]]:
    return [[cmap.get(ch, 0) for ch in row] for row in art]


def make_sheep_frames() -> list[list[list[int]]]:
    """12x12 fluffy sheep x 5 frames: walk A, walk B, graze A, graze B, startled."""
    cm = {".": 0, "k": 1, "f": 2, "h": 3, "s": 4, "w": 5, "W": 6, "p": 7, "e": 8}
    walk_a = parse_sprite([
        "....kkkk....",
        "..kkWWWWkk..",
        ".kWWWWWWWWk.",
        ".kWWwwwwWWkf",
        "kWwwwwwwwkef",
        "kWwwwwwwwkff",
        ".kwwsssswkpf",
        ".ksssssskk..",
        "..kkkkkkk...",
        "..kk...kk...",
        ".kk.....kk..",
        "............",
    ], cm)
    walk_b = parse_sprite([
        "............",
        "....kkkk....",
        "..kkWWWWkk..",
        ".kWWWWWWWWkf",
        ".kWWwwwwWkef",
        "kWwwwwwwwkff",
        "kWwwsssswkpf",
        ".ksssssskk..",
        "..kkkkkkk...",
        "...kk.kk....",
        "...kk.kk....",
        "............",
    ], cm)
    graze_a = parse_sprite([
        "............",
        "...kkkkk....",
        ".kkWWWWWkk..",
        "kWWWWWWWWWk.",
        "kWWwwwwwwWk.",
        "kWwwwwwwwwkf",
        ".kwwsssswkef",
        ".ksssssskkff",
        "..kkkkkk..pf",
        "..kk..kk....",
        "..kk..kk....",
        "............",
    ], cm)
    graze_b = parse_sprite([
        "............",
        "............",
        "...kkkkk....",
        ".kkWWWWWkk..",
        "kWWWWWWWWWk.",
        "kWWwwwwwwWkf",
        "kWwwwwwwwkef",
        ".kwwsssswkff",
        ".ksssssskkpf",
        "..kk..kk....",
        "..kk..kk....",
        "............",
    ], cm)
    startled = parse_sprite([
        "........kk..",
        "..kkWWWWkef.",
        ".kWWWWWWkff.",
        ".kWWwwwwkpf.",
        "kWwwwwwwwk..",
        "kWwwsssswk..",
        ".ksssssskk..",
        "..kkkkkkk...",
        ".kk.....kk..",
        "kk.......kk.",
        "............",
        "............",
    ], cm)
    return [walk_a, walk_b, graze_a, graze_b, startled]


def make_dog_frames() -> list[list[list[int]]]:
    """16x12 Border Collie x 6 frames: gallop A/B, idle, rest, crouch, bark."""
    cm = {".": 0, "k": 1, "s": 2, "h": 3, "g": 4, "w": 5, "t": 6, "p": 7, "y": 8, "r": 9}
    gallop_a = parse_sprite([
        "..........kk....",
        ".........kskk...",
        "w.......ksstwk..",
        "ww...kkkssskwwk.",
        ".wk.ksshhssrkww.",
        "..kksstssssrkkp.",
        "..kssssskwwy....",
        "..kssk..kwwk....",
        ".kwwk....kwwk...",
        "kwwk......kww...",
        "................",
        "................",
    ], cm)
    gallop_b = parse_sprite([
        "................",
        "..........kk....",
        ".........kskk...",
        "w.......ksstwk..",
        "ww..kkkkssskwwk.",
        ".wkksshhsssrkww.",
        "..kssssssssrkkp.",
        "...kssskkwwy....",
        "....kwwkkww.....",
        "...kwwk..kww....",
        "................",
        "................",
    ], cm)
    idle = parse_sprite([
        "..........kk....",
        ".........kskk...",
        "w.......ksstwk..",
        ".w..kkkkssskwwk.",
        ".wkksshhsssrkww.",
        "..kssssssssrkkp.",
        "..kssssskwwy....",
        "..kss..kkww.....",
        "..kww..kww......",
        "..kww..kww......",
        "................",
        "................",
    ], cm)
    rest = parse_sprite([
        "................",
        "................",
        "................",
        "..........kk....",
        ".........kskk...",
        "..kkkkk.ksstwk..",
        ".ksshhskssskwwk.",
        "wssssssssssrwww.",
        "wwssssssssskwww.",
        ".kwwwwwwwwwwkk..",
        "................",
        "................",
    ], cm)
    crouch = parse_sprite([
        "................",
        "................",
        "................",
        "...........kk...",
        "w....kkkk.kskk..",
        "ww..kshhsksstwk.",
        ".wkksssssssrwww.",
        "..ksssssssrkwww.",
        "..kwwkkwwwy.....",
        ".kwwk...kwwk....",
        "................",
        "................",
    ], cm)
    bark = parse_sprite([
        "..........kk....",
        ".........kskwk..",
        "w.......ksstwwk.",
        ".w..kkkkssskwpp.",
        ".wkksshhsssrkpk.",
        "..kssssssssrkk..",
        "..kssssskwwy....",
        "..kss..kkww.....",
        ".kww....kww.....",
        ".kww....kww.....",
        "................",
        "................",
    ], cm)
    return [gallop_a, gallop_b, idle, rest, crouch, bark]


def make_wolf_frames() -> list[list[list[int]]]:
    """16x12 Prowling Grey Timber Wolf x 3 frames: lope A, lope B, snarl."""
    cm = {".": 0, "k": 1, "d": 2, "g": 3, "s": 4, "w": 5, "y": 6, "r": 7}
    lope_a = parse_sprite([
        "...........kk...",
        "..........kdkk..",
        "kk.......kddyk..",
        "kggk.kkkkddgggkk",
        ".kggkddddggssgwk",
        "..kkddgggsssskrk",
        "..kddgssswwk....",
        ".kddk...kggk....",
        "kggk.....kggk...",
        "ksk.......ksk...",
        "................",
        "................",
    ], cm)
    lope_b = parse_sprite([
        "................",
        "...........kk...",
        "..........kdkk..",
        "kk.......kddyk..",
        "kggkkkkkkddgggkk",
        ".kggdddddggssgwk",
        "..kkddgggsssskrk",
        "...kdgssswwk....",
        "....kggkkgg.....",
        "...ksk...ksk....",
        "................",
        "................",
    ], cm)
    snarl = parse_sprite([
        "...........kk...",
        "..........kdkk..",
        "kk.......kddywk.",
        "kggk.kkkkddggrrk",
        ".kggkddddggssrwk",
        "..kkddgggsssskk.",
        "..kddgssswwk....",
        "..kdk...kggk....",
        ".kggk...kggk....",
        ".ksk....ksk.....",
        "................",
        "................",
    ], cm)
    return [lope_a, lope_b, snarl]


def make_crow_frames() -> list[list[list[int]]]:
    """12x12 Mischievous Crow x 3 frames: wings up, wings down, oval ground shadow."""
    cm = {".": 0, "k": 1, "b": 2, "s": 3, "y": 4, "d": 10}
    up = parse_sprite([
        "..kk........",
        ".kbsk.......",
        "..kbsk..kk..",
        "...kbskkbkyy",
        "....kbbbbkk.",
        "..kkkbbbbk..",
        ".kbbssssk...",
        "..kkkkkk....",
        "............",
        "............",
        "............",
        "............",
    ], cm)
    down = parse_sprite([
        "............",
        "............",
        "........kk..",
        "....kkkkbkyy",
        "..kkbbbbbkk.",
        ".kbbsssssk..",
        "..kbskkbk...",
        "...kbsk.....",
        "....kbsk....",
        ".....kk.....",
        "............",
        "............",
    ], cm)
    shadow = parse_sprite([
        "............",
        "............",
        "............",
        "............",
        "...d.d.d....",
        "..d.d.d.d...",
        ".d.d.d.d.d..",
        "..d.d.d.d...",
        "...d.d.d....",
        "............",
        "............",
        "............",
    ], cm)
    return [up, down, shadow]


def make_hiker_frames() -> list[list[list[int]]]:
    """12x16 Clueless Hiker / Picnicker x 3 frames: stroll A, stroll B, startled jog."""
    cm = {".": 0, "k": 1, "b": 3, "y": 4, "r": 6, "R": 7, "p": 8, "n": 9}
    stroll_a = parse_sprite([
        "...yyyyyy...",
        ".yyyyyyyyyy.",
        "...kppppk...",
        "...kpkppk...",
        "..kkppppkk..",
        ".krrRRRRrkk.",
        ".krrRRRRrkn.",
        ".krrRRRRrkn.",
        ".krrbbbbk.n.",
        "..kkbbbbk.n.",
        "...kbbbbk.n.",
        "...kbb.bb.n.",
        "..kbb..bb.n.",
        "..knn..knn..",
        "..kkk..kkk..",
        "............",
    ], cm)
    stroll_b = parse_sprite([
        "............",
        "...yyyyyy...",
        ".yyyyyyyyyy.",
        "...kppppk...",
        "...kpkppk...",
        "..kkppppkk..",
        ".krrRRRRrkk.",
        ".krrRRRRrkn.",
        ".krrRRRRrkn.",
        ".krrbbbbk.n.",
        "..kkbbbbk.n.",
        "...kbbbbk.n.",
        "...kbb.bb.n.",
        "...knnknn...",
        "...kkkkkk...",
        "............",
    ], cm)
    startled = parse_sprite([
        "...yyyyyy...",
        ".yyyyyyyyyy.",
        "k..kppppk..k",
        "p..kpkppk..p",
        ".p.kppppk.p.",
        "..krRRRRrk..",
        ".krrRRRRrk..",
        ".krrRRRRrk..",
        ".krrbbbbk...",
        "..kkbbbbk...",
        "..kbb..bbk..",
        ".kbb....bbk.",
        ".knn....knn.",
        ".kkk....kkk.",
        "............",
        "............",
    ], cm)
    return [stroll_a, stroll_b, startled]


def make_fx_frames() -> list[list[list[int]]]:
    """12x12 FX sprites x 4 frames: bark pulse 1, bark pulse 2, alert !, pen star."""
    cm = {".": 0, "k": 1, "g": 4, "y": 5, "r": 6, "R": 7, "c": 11, "w": 12}
    bark1 = parse_sprite([
        "............",
        "....cc......",
        ".cc..cw.....",
        "..cw..wc....",
        "...wc..w....",
        "...wc..w....",
        "...wc..w....",
        "...wc..w....",
        "..cw..wc....",
        ".cc..cw.....",
        "....cc......",
        "............",
    ], cm)
    bark2 = parse_sprite([
        ".....cc.....",
        "..cc..cw....",
        "...cw..wc...",
        "....wc..wc..",
        "....wc...w..",
        "....wc...w..",
        "....wc...w..",
        "....wc...w..",
        "....wc..wc..",
        "...cw..wc...",
        "..cc..cw....",
        ".....cc.....",
    ], cm)
    alert = parse_sprite([
        "....kkkk....",
        "...kRRRRk...",
        "...kRyyRk...",
        "...kRyyRk...",
        "...kRrrRk...",
        "....krrk....",
        "....krrk....",
        ".....kk.....",
        "....kRRk....",
        "....krrk....",
        ".....kk.....",
        "............",
    ], cm)
    star = parse_sprite([
        ".....yy.....",
        ".....yy.....",
        "....gyyg....",
        "....gyyg....",
        "..ggwwwwgg..",
        "yywwwwwwwwyy",
        "yywwwwwwwwyy",
        "..ggwwwwgg..",
        "....gyyg....",
        "....gyyg....",
        ".....yy.....",
        ".....yy.....",
    ], cm)
    return [bark1, bark2, alert, star]


# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    GEN.mkdir(parents=True, exist_ok=True)

    # 1. Palettes binary (15 x 16 x 2 = 480 bytes)
    pal_bin = bytearray()
    pal_by_name: dict[str, list[tuple[int, int, int]]] = {}
    for pname, cols in PALETTES:
        full = list(cols) + [(0, 0, 0)] * (16 - len(cols))
        pal_by_name[pname] = full
        is_bg_pal = pname.startswith("PAL_FIELD")
        for idx, (r, g, b) in enumerate(full):
            # Plane 0 meadow palettes have opaque index 0 (base grass green); sprites/UI have transparent index 0!
            opaque = True if is_bg_pal else (idx != 0)
            pal_bin += struct.pack("<H", rgb555_a(r, g, b, opaque=opaque))
    (IMG / "palettes.bin").write_bytes(pal_bin)

    # 2. Field & UI tilesets
    field_tiles, field_ids = make_field_tiles()
    write_indexed_png(IMG / "tiles_field.png", hstack_frames(field_tiles), pal_by_name["PAL_FIELD"])

    ui_tiles, ui_ids, logo_map = make_ui_tiles()
    write_indexed_png(IMG / "tiles_ui.png", hstack_frames(ui_tiles), pal_by_name["PAL_HUD"])

    # 3. Sprite sheets
    sheets = [
        ("sheep", 12, 12, make_sheep_frames(), "PAL_SHEEP"),
        ("dog",   16, 12, make_dog_frames(),   "PAL_DOG"),
        ("wolf",  16, 12, make_wolf_frames(),  "PAL_WOLF"),
        ("crow",  12, 12, make_crow_frames(),  "PAL_HAZARD"),
        ("hiker", 12, 16, make_hiker_frames(), "PAL_HAZARD"),
        ("fx",    12, 12, make_fx_frames(),    "PAL_HAZARD"),
    ]
    for name, w, h, frames, pname in sheets:
        write_indexed_png(IMG / f"{name}.png", hstack_frames(frames), pal_by_name[pname])

    # 4. Emit src/gen/assets.h
    lines = [
        "/* Generated by tools/gen_art.py — do not edit by hand. */",
        "#ifndef SHEEPDOG_ASSETS_H",
        "#define SHEEPDOG_ASSETS_H",
        "",
        "#include <stdint.h>",
        "",
        "/* Palette IDs */",
    ]
    for i, (pname, _) in enumerate(PALETTES):
        lines.append(f"#define {pname:18s} {i}u")
    lines.append(f"#define PAL_COUNT          {len(PALETTES)}u")
    lines.append("")

    lines.append("/* Field Tileset (8x8 4bpp) */")
    lines.append(f"#define TILES_FIELD_COUNT       {len(field_tiles)}u")
    lines.append(f"#define TILES_FIELD_TOTAL_BYTES {len(field_tiles) * 32}u")
    for k, v in field_ids.items():
        lines.append(f"#define {k:18s} {v}u")
    lines.append("")

    lines.append("/* UI / Custom Font / Logo Tileset (8x8 4bpp) */")
    lines.append(f"#define TILES_UI_COUNT          {len(ui_tiles)}u")
    lines.append(f"#define TILES_UI_TOTAL_BYTES    {len(ui_tiles) * 32}u")
    for k, v in ui_ids.items():
        lines.append(f"#define {k:18s} {v}u")
    lines.append("")

    lines.append("/* Sprite Sheet Metrics (4bpp) */")
    for name, w, h, frames, _ in sheets:
        U = name.upper()
        fb = (w * h) // 2
        lines.append(f"#define {U}_W           {w}u")
        lines.append(f"#define {U}_H           {h}u")
        lines.append(f"#define {U}_FRAMES      {len(frames)}u")
        lines.append(f"#define {U}_FRAME_BYTES {fb}u")
        lines.append(f"#define {U}_TOTAL_BYTES {fb * len(frames)}u")
    lines.append("")

    lines.append("/* Giant 32x5 SHEEPDOG Title Logo Tilemap */")
    lines.append("#define LOGO_COLS 32u")
    lines.append("#define LOGO_ROWS 5u")
    lines.append("#ifdef ASSETS_DEFINE_LOGO")
    lines.append("static const uint8_t sheepdog_logo_map[LOGO_ROWS][LOGO_COLS] = {")
    for row in logo_map:
        lines.append("    {" + ",".join(f"{v:3d}" for v in row) + "},")
    lines.append("};")
    lines.append("#endif")
    lines.append("")
    lines.append("#endif /* SHEEPDOG_ASSETS_H */")
    (GEN / "assets.h").write_text("\n".join(lines) + "\n")

    print(f"Generated {len(PALETTES)} palettes, {len(field_tiles)} field tiles, {len(ui_tiles)} UI/font/logo tiles, {len(sheets)} sprite sheets!")


if __name__ == "__main__":
    main()

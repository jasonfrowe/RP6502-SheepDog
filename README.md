# SHEEPDOG — Herd Them Home (Picocomputer RP6502)

<!-- rp6502
preset: llvm-mos/Release
publish: RP6502_SheepDog.zip
frames: 50
-->
[![RP6502_SheepDog](https://jasonfrowe.github.io/RP6502-SheepDog/RP6502_SheepDog/screenshot.png)](https://jasonfrowe.github.io/RP6502-SheepDog/RP6502_SheepDog/)

A Picocomputer 6502 (**RP6502**) enhanced port of **Sheepdog** (originally created for the Atari 7800 + AstroCart MathUnit), rebuilt natively in C for the RP6502's 8 MHz 65C02 CPU, 320×240 3-plane 4bpp VGA graphics (**100% custom Mode 2 + Mode 5 — zero Mode 1 text**), **simultaneous triple-engine audio (OPL2 FM + 8-Channel Stereo PSG + 11 kHz Sampled PCM)**, USB keyboard/gamepad input, and persistent `SAVE:` best times.

![RP6502-SheepDog Animated Showcase](docs/sheepdog_showcase.gif)

📖 **Printable 5×7″ Instruction Booklet:** [SheepDog_RP6502_Manual_5x7.pdf](docs/manual/SheepDog_RP6502_Manual_5x7.pdf) ([HTML source](docs/manual/manual.html))

## Overview

You're a border collie herding a flock of **24 fluffy sheep** across a sunlit meadow of grass and wildflowers into a wooden pen against a 5:00 clock. Every sheep runs real-time **boids flocking rules** at 5 Hz — cohesion, alignment, separation, alarm propagation, and fear of the dog. **Bark** to turn a flock from afar (or scatter them up close — and chase off pasture hazards!); **Crouch** to stalk quietly near the narrow pen gate. Solid wooden fences shield your already-penned sheep while you run behind the pen to round up strays. Get all 24 sheep inside at once and the golden timber gate latches shut!

## RP6502 Enhancements Over Atari 7800

- **100% Custom 4bpp Mode 2 + Mode 5 Graphics (Zero Mode 1)**:
  - Painterly sunlit meadow of multi-tile grass tufts, clover, daisies, buttercups, and bluebells framed by leafy farm hedgerows, a worn dirt approach track, and a 3D-shaded timber pen with an animated latching gate.
  - Sculpted 4bpp golden-wood `SHEEPDOG` title logo over a live grazing meadow, rustic barnwood HUD plaque with live hazard LEDs, custom bevelled arcade pixel font with drop shadows, and a safe barnwood Pause / Quit confirmation dialog.
  - Expressive 4bpp Mode 5 sprites: animated fluffy sheep (walking, grazing, startled) + tan horned highland rams, 6-frame Border Collie (gallop, idle, resting, stealthy crouch, barking + directional acoustic sound arcs), prowling grey Timber Wolf, swooping Crows with ground shadows, gate-blocking Hiker, and floating `!` / pen sparkle FX.
- **Simultaneous Triple-Engine Audio (OPL2 + Stereo PSG + PCM)**:
  - **Yamaha OPL2 FM (7-channel music)**: 7 looping tracks built with `musicgen` + RPTracker's 256-patch `gm_bank` and Furnace — including a **unique soundtrack for every stage**, each with dynamic **5-stage pen-fill voice layering** opening a new instrument every 5 sheep penned:
    - `Title.vgm` — 6/8 G-major highland pastoral flute, harp & strings
    - **Stage 1 (`Field.vgm`)** — D-major acoustic fiddle & steel-guitar herding groove
    - **Stage 2 (`Hills.vgm`)** — A-major breezy accordion & banjo hill-country romp
    - **Stage 3 (`Highlands.vgm`)** — E-minor dramatic French horn, harp & contrabass pursuit
    - **Stage 4 (`Chaos.vgm`)** — D-minor frantic brass, harpsichord & slap-bass stampede
    - `Won.vgm` & `Over.vgm` — Celebratory trumpet/harp fanfare & twilight oboe/cello epilogue
  - **8-Channel Stereo PSG**: Spatially panned left/right by on-screen X position — rising D-major pentatonic pen chimes, stereo bark breath transient, wolf low sawtooth rumbles, crow flutter sweeps, hiker startle whistles, final-15s clock ticks, and peaceful stereo meadow birdsong.
  - **11,025 Hz Sampled PCM (`PCM:11025,8,1`)**: Formant-synthesized Border Collie barks (`WOOF!`), vibrating ewe & lamb bleats (`BAAA!`), wolf snarl-howls, crow `CAW-CAW!`, startled hiker shouts (`HEY!`), and wooden gate slam — streamed non-blocking from `ROM:pcm.bin` on top of OPL2 + PSG!
- **4 Escalating Stages** (each with its own lighting palette, soundtrack & persistent **Best Time** saved to `SAVE:sheepdog.dat`):
  1. **1. MEADOW** — Classic pure herding in a sunlit spring pasture.
  2. **2. HILLS** — Golden afternoon hills + **Swooping Crow** (flies right over fences and dives into the pen to scare penned sheep back out the gate — bark to shoo!) & **Gate-Blocking Hiker** (marches straight to the pen doorway and stops for 6 seconds blocking entry until you bark them off!).
  3. **3. HIGHLANDS** — Adds a **Prowling Timber Wolf** that charges into the flock and sends sheep scattering wildly at maximum panic speed — charge close or bark bravely to drive it back into the hedgerows!
  4. **4. CHAOS** — Windswept twilight pasture with faster Wolf, **2 Swooping Crows**, Gate-Blocking Hiker, and **2 Stubborn Horned Rams** in the flock that ignore normal dog proximity until you bark!

| Title Meadow | Sunlit Field & Pen | Chaos: Wolf, Hiker, Crow & Rams |
|---|---|---|
| ![Title](docs/shot_title.png) | ![Meadow](docs/shot_meadow.png) | ![Chaos](docs/shot_chaos.png) |

| Barnwood Pause Modal | All 24 Penned! |
|---|---|
| ![Pause](docs/shot_pause.png) | ![Won](docs/shot_won.png) |

## Controls

| Action | Gamepad | Keyboard |
|---|---|---|
| Run / Select Stage | D-Pad / Stick | Arrow Keys or `WASD` |
| Bark (double reach + shoo hazards) / Start | `A` / `R1` | `Z`, `J`, `Space`, or `Enter` |
| Crouch / Stalk quietly (hold) | `X` / `B` / `L1` | `X`, `C`, `K`, or `Shift` |
| Pause: a menu with a new field, and the title screen | `START` | `P` or `Esc` |
| Menus: choose, back | `A`, `B` | `Enter`, `Esc` |
| Leave the game, if started from the [Arcade](https://github.com/jasonfrowe/RP6502_Arcade) or another launcher | `QUIT`, on the title | `QUIT`, on the title |

## Building & Running

Requires **LLVM-MOS** (`mos-rp6502-clang`), **CMake 3.28+**, and **Python 3** (standard library only).

```bash
# Configure & build ROM + web player zip (fetches RP6502 emulator automatically)
cmake --preset llvm-mos/Release
cmake --build --preset llvm-mos/Release

# Play in the bundled RP6502 emulator
build/llvm-mos/release/RP6502_SheepDog/rp6502-emu \
    build/llvm-mos/release/RP6502_SheepDog/RP6502_SheepDog.rp6502

# Run automated headless playtest, boids/bark/hazard/audio & SAVE verification
python3 tools/playtest.py
```

### Regenerating Assets, Showcase GIF & 5×7″ Manual (optional)

```bash
python3 tools/gen_art.py     # 4bpp meadow tiles, custom font, SHEEPDOG logo, sprites, palettes
python3 tools/gen_pcm.py     # 11,025 Hz formant-synthesized PCM animal & farm SFX (music/pcm.bin)
python3 tools/gen_music.py   # 7-channel OPL2 soundtrack (music/fur/*.fur + music/*.vgm)
python3 tools/make_gif.py    # Animated showcase GIF (docs/sheepdog_showcase.gif)
python3 tools/make_manual.py # 16-page 5x7" PDF booklet (docs/manual/SheepDog_RP6502_Manual_5x7.pdf)
```

## License

GPL-3.0, matching the Atari 7800 Sheepdog original.

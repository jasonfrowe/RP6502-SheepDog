/* RP6502 XRAM Layout for SheepDog (OPL2 + Stereo PSG + PCM + Mode 2 & Mode 5 VGA) */

#ifndef XRAM_H
#define XRAM_H

#include <rp6502.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "gen/assets.h"

/* ------------------------------------------------------------------ */
/* Screen & Hardware Constants                                        */
/* ------------------------------------------------------------------ */

#define SCREEN_W   320
#define SCREEN_H   240
#define PLAY_Y0    24
#define PLAY_H     216
#define MAP_COLS   40
#define FULL_ROWS  30

#define KEYBOARD_NO_KEY 0
#define KEYBOARD_PRESSED(keys, code) ((keys)[(code) >> 3] & (1 << ((code) & 7)))
#define xreg_ria_keyboard(...) xreg(0, 0, 0, __VA_ARGS__)

typedef struct {
    uint8_t keys[32];
} keyboard_t;

#define GAMEPAD_PLAYERS        4
#define GAMEPAD_DPAD_UP        0x01
#define GAMEPAD_DPAD_DOWN      0x02
#define GAMEPAD_DPAD_LEFT      0x04
#define GAMEPAD_DPAD_RIGHT     0x08
#define GAMEPAD_FEAT_CONNECTED 0x80

#define GAMEPAD_BTN0_A         0x01
#define GAMEPAD_BTN0_B         0x02
#define GAMEPAD_BTN0_C         0x04
#define GAMEPAD_BTN0_X         0x08
#define GAMEPAD_BTN0_Y         0x10
#define GAMEPAD_BTN0_Z         0x20
#define GAMEPAD_BTN0_L1        0x40
#define GAMEPAD_BTN0_R1        0x80

#define GAMEPAD_BTN1_SELECT    0x04
#define GAMEPAD_BTN1_START     0x08

#define xreg_ria_gamepad(...) xreg(0, 0, 2, __VA_ARGS__)

typedef struct {
    uint8_t dpad;
    uint8_t sticks;
    uint8_t btn0;
    uint8_t btn1;
    int8_t lx, ly, rx, ry;
    uint8_t l2, r2;
} gamepad_player_t;

typedef struct {
    gamepad_player_t player[GAMEPAD_PLAYERS];
} gamepad_t;

/* ------------------------------------------------------------------ */
/* RIA Audio: OPL2 FM + 8-Channel Stereo PSG (plus PCM: device!)      */
/* ------------------------------------------------------------------ */

#define xreg_ria_psg(...) xreg(0, 1, 0, __VA_ARGS__)
#define xreg_ria_opl(...) xreg(0, 1, 1, __VA_ARGS__)

typedef struct {
    uint8_t reg[256];
} opl_t;

#define PSG_CHANNELS 8u
#define PSG_WAVE_SINE     0x00u
#define PSG_WAVE_SQUARE   0x10u
#define PSG_WAVE_SAW      0x20u
#define PSG_WAVE_TRIANGLE 0x30u
#define PSG_WAVE_NOISE    0x40u
#define PSG_GATE          0x01u
#define PSG_PAN(p)        ((uint8_t)(((int8_t)(p)) << 1))
#define PSG_FREQ_HZ(hz)   ((uint16_t)((uint32_t)(hz) * 3u))

typedef struct {
    uint16_t freq;         /* Hz * 3 */
    uint8_t duty;          /* 0..255 */
    uint8_t vol_attack;    /* hi nibble = peak atten (0 loud..15 off), lo = attack rate 0..15 */
    uint8_t vol_decay;     /* hi nibble = sustain atten (0..15), lo = decay rate 0..15 */
    uint8_t wave_release;  /* hi nibble = wave (0..4), lo = release rate 0..15 */
    uint8_t pan_gate;      /* bits 7..1 = signed pan (-63..63), bit 0 = gate */
    uint8_t unused;
} psg_channel_t;

typedef struct {
    psg_channel_t ch[PSG_CHANNELS];
} psg_t;

/* ------------------------------------------------------------------ */
/* VGA Modes and Configuration Structs (100% Mode 2 + Mode 5!)        */
/* ------------------------------------------------------------------ */

#define xreg_vga_canvas(...) xreg(1, 0, 0, __VA_ARGS__)
#define CANVAS_320X240 1

#define xreg_vga_mode2(...) xreg(1, 0, 1, 2, __VA_ARGS__)
#define MODE2_4BPP 0x02
#define MODE2_8X8  0x00

typedef struct {
    bool x_wrap;
    bool y_wrap;
    int16_t x_pos_px;
    int16_t y_pos_px;
    int16_t width_tiles;
    int16_t height_tiles;
    uint16_t xram_data_ptr;
    uint16_t xram_palette_ptr;
    uint16_t xram_tile_ptr;
} mode2_config_t;

#define xreg_vga_mode5(...) xreg(1, 0, 1, 5, __VA_ARGS__)
#define MODE5_4BPP   0x02
#define MODE5_CUSTOM 0x38
#define MODE5_HFLIP  0x10
#define MODE5_VFLIP  0x20

#define MODE5_SIZE(w, h) (uint8_t)(((((h) / 4) - 1) << 4) | (((w) / 4) - 1))

typedef struct {
    int16_t x_pos_px;
    int16_t y_pos_px;
    uint16_t xram_sprite_ptr;
    uint16_t palette_ptr;
    uint8_t width_height;
    uint8_t options;
} mode5_csprite_t;

/* ------------------------------------------------------------------ */
/* Sprite Slots & UI Bands                                            */
/* ------------------------------------------------------------------ */

#define SPR_TOTAL_COUNT 48
#define UI_BAND_COUNT   6

typedef struct {
    uint16_t c[16];
} palette_t;

/* ------------------------------------------------------------------ */
/* Full XRAM Layout                                                   */
/* ------------------------------------------------------------------ */

typedef struct {
    /* OPL2 registers MUST be page-aligned at 0x0000 */
    opl_t opl;

    /* 8-channel Stereo PSG registers (64 bytes) */
    psg_t psg;

    keyboard_t keyboard;
    gamepad_t gamepad;

    /* Video configuration structs */
    mode2_config_t field_cfg;
    mode2_config_t hud_bg_cfg;
    mode2_config_t ui_band_cfg[UI_BAND_COUNT];

    /* Hardware Mode 5 sprites */
    mode5_csprite_t spr[SPR_TOTAL_COUNT];

    /* Palettes */
    palette_t palettes[PAL_COUNT];

    /* 4bpp Tilesets loaded by ROM */
    uint8_t tiles_field[TILES_FIELD_TOTAL_BYTES];
    uint8_t tiles_ui[TILES_UI_TOTAL_BYTES];

    /* 4bpp Sprite sheets loaded by ROM */
    uint8_t img_sheep[SHEEP_TOTAL_BYTES];
    uint8_t img_dog[DOG_TOTAL_BYTES];
    uint8_t img_wolf[WOLF_TOTAL_BYTES];
    uint8_t img_crow[CROW_TOTAL_BYTES];
    uint8_t img_hiker[HIKER_TOTAL_BYTES];
    uint8_t img_fx[FX_TOTAL_BYTES];

    /* Tilemaps (filled dynamically in XRAM) */
    uint8_t map_field[FULL_ROWS][MAP_COLS];   /* 40x30: sunlit grass pasture & pen */
    uint8_t map_hud_bg[FULL_ROWS][MAP_COLS];  /* 40x30: barnwood HUD & pause modal */
    uint8_t map_ui[FULL_ROWS][MAP_COLS];      /* 40x30: custom 4bpp font, icons, logo */
} xram_layout_t;

#define XRAM_OPL          offsetof(xram_layout_t, opl)
_Static_assert((XRAM_OPL & 0xFF) == 0, "OPL2 must be on a page boundary");

#define XRAM_PSG          offsetof(xram_layout_t, psg)
#define XRAM_KEYBOARD     offsetof(xram_layout_t, keyboard)
#define XRAM_GAMEPAD      offsetof(xram_layout_t, gamepad)
#define XRAM_FIELD_CFG    offsetof(xram_layout_t, field_cfg)
#define XRAM_HUD_BG_CFG   offsetof(xram_layout_t, hud_bg_cfg)
#define XRAM_UI_BAND_CFG  offsetof(xram_layout_t, ui_band_cfg)
#define XRAM_SPR          offsetof(xram_layout_t, spr)
#define XRAM_PALETTES     offsetof(xram_layout_t, palettes)

#define XRAM_TILES_FIELD  offsetof(xram_layout_t, tiles_field)
#define XRAM_TILES_UI     offsetof(xram_layout_t, tiles_ui)

#define XRAM_IMG_SHEEP    offsetof(xram_layout_t, img_sheep)
#define XRAM_IMG_DOG      offsetof(xram_layout_t, img_dog)
#define XRAM_IMG_WOLF     offsetof(xram_layout_t, img_wolf)
#define XRAM_IMG_CROW     offsetof(xram_layout_t, img_crow)
#define XRAM_IMG_HIKER    offsetof(xram_layout_t, img_hiker)
#define XRAM_IMG_FX       offsetof(xram_layout_t, img_fx)

#define XRAM_MAP_FIELD    offsetof(xram_layout_t, map_field)
#define XRAM_MAP_HUD_BG   offsetof(xram_layout_t, map_hud_bg)
#define XRAM_MAP_UI       offsetof(xram_layout_t, map_ui)

#define PAL_ADDR(p)     (uint16_t)(XRAM_PALETTES + (uint16_t)(p) * sizeof(palette_t))
#define UI_BAND_ADDR(i) (uint16_t)(XRAM_UI_BAND_CFG + (uint16_t)(i) * sizeof(mode2_config_t))

_Static_assert(sizeof(xram_layout_t) <= 0xFF00u, "xram_layout_t exceeds XRAM budget");

#endif /* XRAM_H */

#include <rp6502.h>
#include <string.h>

#define ASSETS_DEFINE_LOGO
#include "gen/assets.h"
#include "video.h"

#define SPR_HIDDEN_Y (-64)

/* Pen tile coordinates (40x30 grid, matching flock.h physics!) */
#define PEN_COL0  26u
#define PEN_COL1  35u
#define PEN_ROW0   9u
#define PEN_ROW1  22u
#define GATE_ROW0 14u
#define GATE_ROW1 17u

mode5_csprite_t spr[SPR_TOTAL_COUNT];

static bool spr_dirty;
static mode2_config_t field_cfg;
static mode2_config_t hud_bg_cfg;
static mode2_config_t ui_band[UI_BAND_COUNT];
static uint8_t cur_field_pal;
static uint8_t row_buf[MAP_COLS];

static uint8_t char_to_tile(char c)
{
    if (c >= 'a' && c <= 'z')
        c = (char)(c - ('a' - 'A'));
    if (c >= 32 && c <= 95)
        return (uint8_t)(c - 32);
    return 0;
}

static void write_m2_cfg(mode2_config_t *cfg, uint16_t addr, int16_t y_px,
                         int16_t ht, uint16_t data_ptr, uint8_t pal, uint16_t tiles_ptr)
{
    cfg->x_wrap = false;
    cfg->y_wrap = false;
    cfg->x_pos_px = 0;
    cfg->y_pos_px = y_px;
    cfg->width_tiles = MAP_COLS;
    cfg->height_tiles = ht;
    cfg->xram_data_ptr = data_ptr;
    cfg->xram_palette_ptr = PAL_ADDR(pal);
    cfg->xram_tile_ptr = tiles_ptr;
    xram0_write(addr, cfg, sizeof(*cfg));
}

static void __attribute__((noinline)) reg_m2(uint16_t cfg_addr, uint8_t plane, int16_t y0, int16_t y1)
{
    xreg_vga_mode2(MODE2_4BPP | MODE2_8X8, cfg_addr, plane, y0, y1);
}

void video_init(void)
{
    xreg_vga_canvas(CANVAS_320X240);
    cur_field_pal = PAL_FIELD;

    write_m2_cfg(&field_cfg, XRAM_FIELD_CFG, 0, FULL_ROWS,
                 XRAM_MAP_FIELD, PAL_FIELD, XRAM_TILES_FIELD);
    write_m2_cfg(&hud_bg_cfg, XRAM_HUD_BG_CFG, 0, FULL_ROWS,
                 XRAM_MAP_HUD_BG, PAL_HUD, XRAM_TILES_UI);

    for (uint8_t i = 0; i < UI_BAND_COUNT; i++) {
        write_m2_cfg(&ui_band[i], UI_BAND_ADDR(i), 0, FULL_ROWS,
                     XRAM_MAP_UI, PAL_HUD, XRAM_TILES_UI);
    }

    spr_hide_all();
    ui_clear();
    hud_bg_init_game();
    video_commit();
}

void video_set_field_pal(uint8_t pal)
{
    if (pal != cur_field_pal) {
        cur_field_pal = pal;
        field_cfg.xram_palette_ptr = PAL_ADDR(pal);
        xram0_write((uint16_t)(XRAM_FIELD_CFG + offsetof(mode2_config_t, xram_palette_ptr)),
                    &field_cfg.xram_palette_ptr, 2);
    }
}

void video_set_ui_band_pal(uint8_t band, uint8_t pal)
{
    if (band >= UI_BAND_COUNT)
        return;
    uint16_t paddr = PAL_ADDR(pal);
    if (ui_band[band].xram_palette_ptr != paddr) {
        ui_band[band].xram_palette_ptr = paddr;
        xram0_write((uint16_t)(UI_BAND_ADDR(band) + offsetof(mode2_config_t, xram_palette_ptr)),
                    &paddr, 2);
    }
}

void video_set_mode(vid_mode_t mode)
{
    xreg_vga_canvas(CANVAS_320X240);
    if (mode != VID_PAUSE && mode != VID_END)
        spr_hide_all();

    if (mode == VID_TITLE) {
        /* Plane 0: Full sunlit grass meadow across all 240 scanlines */
        reg_m2(XRAM_FIELD_CFG, 0, 0, SCREEN_H);
        /* Plane 1: Grazing flock of 24 sheep & resting border collie */
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1, 0, SCREEN_H);
        /* Plane 2: Sculpted SHEEPDOG logo + multi-color title menu (6 bands, ZERO Mode 1!) */
        video_set_ui_band_pal(0, PAL_LOGO);      /* rows 0..7: giant SHEEPDOG logo */
        video_set_ui_band_pal(1, PAL_TXT_WHITE); /* rows 8..10: subtitle */
        video_set_ui_band_pal(2, PAL_TXT_GOLD);  /* rows 19..20: difficulty picker */
        video_set_ui_band_pal(3, PAL_TXT_CYAN);  /* rows 21..22: difficulty tagline */
        video_set_ui_band_pal(4, PAL_TXT_GREEN); /* rows 23..26: START and QUIT */
        video_set_ui_band_pal(5, PAL_TXT_GOLD);  /* rows 27..29: best time & credits */
        reg_m2(UI_BAND_ADDR(0), 2,   0,  64);
        reg_m2(UI_BAND_ADDR(1), 2,  64,  88);
        reg_m2(UI_BAND_ADDR(2), 2, 152, 168);
        reg_m2(UI_BAND_ADDR(3), 2, 168, 184);
        reg_m2(UI_BAND_ADDR(4), 2, 184, 216);
        reg_m2(UI_BAND_ADDR(5), 2, 216, 240);
    } else if (mode == VID_GAME) {
        /* Plane 0: Rustic barnwood HUD bar (0..24) + sunlit meadow & pen (24..240) */
        reg_m2(XRAM_HUD_BG_CFG, 0,  0,  24);
        reg_m2(XRAM_FIELD_CFG,  0, 24, 240);
        /* Plane 1: 48 Mode 5 sprites strictly clipped to pasture */
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1, 24, 240);
        /* Plane 2: Top custom 4bpp HUD text & icons */
        video_set_ui_band_pal(0, PAL_HUD);
        reg_m2(UI_BAND_ADDR(0), 2, 0, 24);
    } else if (mode == VID_PAUSE) {
        /* Plane 0: HUD + meadow above/below + barnwood pause modal (y=72..168) */
        reg_m2(XRAM_HUD_BG_CFG, 0,   0,  24);
        reg_m2(XRAM_FIELD_CFG,  0,  24,  72);
        reg_m2(XRAM_HUD_BG_CFG, 0,  72, 168);
        reg_m2(XRAM_FIELD_CFG,  0, 168, 240);
        /* Plane 1: Frozen sprites clipped outside pause modal */
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1,  24,  72);
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1, 168, 240);
        /* Plane 2: HUD + multi-color pause menu (6 bands) */
        video_set_ui_band_pal(0, PAL_HUD);
        video_set_ui_band_pal(1, PAL_TXT_GOLD);  /* rows 9..11: PAUSED */
        video_set_ui_band_pal(2, PAL_TXT_WHITE); /* rows 12..14: RESUME. pause_draw() lights the one that's chosen */
        video_set_ui_band_pal(3, PAL_TXT_WHITE); /* rows 15..16: NEW FIELD */
        video_set_ui_band_pal(4, PAL_TXT_WHITE); /* rows 17..20: TITLE SCREEN */
        reg_m2(UI_BAND_ADDR(0), 2,   0,  24);
        reg_m2(UI_BAND_ADDR(1), 2,  72,  96);
        reg_m2(UI_BAND_ADDR(2), 2,  96, 120);
        reg_m2(UI_BAND_ADDR(3), 2, 120, 136);
        reg_m2(UI_BAND_ADDR(4), 2, 136, 168);
    } else if (mode == VID_END) {
        /* Plane 0: HUD + live pasture + compact wooden banner at bottom (y=184..232) */
        reg_m2(XRAM_HUD_BG_CFG, 0,   0,  24);
        reg_m2(XRAM_FIELD_CFG,  0,  24, 184);
        reg_m2(XRAM_HUD_BG_CFG, 0, 184, 232);
        reg_m2(XRAM_FIELD_CFG,  0, 232, 240);
        /* Plane 1: Live flock happily grazing inside shut pen! */
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1,  24, 184);
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1, 232, 240);
        /* Plane 2: Top HUD + celebratory banner text */
        video_set_ui_band_pal(0, PAL_HUD);
        video_set_ui_band_pal(1, PAL_TXT_GOLD);  /* row 24: ALL PENNED! / TIME UP! */
        video_set_ui_band_pal(2, PAL_TXT_WHITE); /* row 26: time / new best */
        video_set_ui_band_pal(3, PAL_TXT_GREEN); /* row 27: prompt */
        reg_m2(UI_BAND_ADDR(0), 2,   0,  24);
        reg_m2(UI_BAND_ADDR(1), 2, 184, 204);
        reg_m2(UI_BAND_ADDR(2), 2, 204, 216);
        reg_m2(UI_BAND_ADDR(3), 2, 216, 232);
    }
    video_commit();
}

#define RGB555A(r, g, b) \
    ((uint16_t)(((((uint16_t)(b) >> 3) & 31u) << 11) | \
                ((((uint16_t)(g) >> 3) & 31u) << 6)  | \
                0x0020u | (((uint16_t)(r) >> 3) & 31u)))

void video_animate(uint8_t frame, vid_mode_t mode)
{
    if (mode == VID_TITLE) {
        /* Warm sunlit shimmer across giant SHEEPDOG logo (PAL_LOGO idx 1..2) */
        if ((frame & 7u) != 0)
            return;
        static const uint16_t c1[4] = {
            RGB555A(255, 248, 212), RGB555A(255, 255, 232),
            RGB555A(255, 255, 248), RGB555A(255, 255, 232),
        };
        static const uint16_t c2[4] = {
            RGB555A(248, 200, 48), RGB555A(255, 216, 68),
            RGB555A(255, 228, 88), RGB555A(255, 216, 68),
        };
        uint8_t k = (uint8_t)((frame >> 3) & 3u);
        uint16_t cols[2] = {c1[k], c2[k]};
        xram0_write((uint16_t)(PAL_ADDR(PAL_LOGO) + 2u), cols, sizeof(cols));
    }
}

void video_commit(void)
{
    if (spr_dirty) {
        xram0_write(XRAM_SPR, spr, sizeof(spr));
        spr_dirty = false;
    }
}

/* ------------------------------------------------------------------ */
/* Lush Sunlit Meadow Pasture & Wooden Pen Generator                  */
/* ------------------------------------------------------------------ */

static uint32_t field_hash(uint32_t s)
{
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
}

void field_build_meadow(bool with_pen, bool gate_shut, uint32_t seed)
{
    uint32_t s = seed ? seed : 0x78005EEDUL;
    uint8_t start_row = with_pen ? 3u : 0u;

    for (uint8_t r = 0; r < FULL_ROWS; r++) {
        for (uint8_t c = 0; c < MAP_COLS; c++) {
            s = field_hash(s + (uint32_t)r * 97u + (uint32_t)c * 31u);
            uint8_t v = (uint8_t)(s & 0xFFu);

            /* Default painterly grass meadow with wildflowers */
            uint8_t t;
            if (v < 28u)      t = FT_GRASS_0;
            else if (v < 58u) t = FT_GRASS_1;
            else if (v < 90u) t = FT_GRASS_2;
            else if (v < 126u) t = FT_GRASS_3;
            else if (v < 164u) t = FT_GRASS_4;
            else if (v < 210u) t = FT_GRASS_5;
            else if (v < 224u) t = FT_CLOVER;
            else if (v < 236u) t = FT_DAISY;
            else if (v < 247u) t = FT_BUTTERCUP;
            else               t = FT_BLUEBELL;

            /* Keep title text zones calm lush grass (no bright daisies behind letters!) */
            if (!with_pen && (r <= 9u || r >= 20u) && t >= FT_DAISY)
                t = (uint8_t)(FT_GRASS_0 + (v % 6u));

            /* Leafy farm hedgerow framing the meadow */
            if (with_pen && r >= start_row) {
                bool is_t = (r == start_row);
                bool is_b = (r == FULL_ROWS - 1u);
                bool is_l = (c == 0u);
                bool is_r = (c == MAP_COLS - 1u);
                if ((is_t || is_b) && (is_l || is_r)) t = FT_HEDGE_C;
                else if (is_t) t = FT_HEDGE_T;
                else if (is_b) t = FT_HEDGE_B;
                else if (is_l) t = FT_HEDGE_L;
                else if (is_r) t = FT_HEDGE_R;
            }

            /* Worn dirt approach & cozy straw pen floor + 3D wooden fences */
            if (with_pen) {
                if (c >= PEN_COL0 - 2u && c < PEN_COL0 && r >= GATE_ROW0 && r <= GATE_ROW1) {
                    t = (v & 1u) ? FT_PATH_0 : FT_PATH_1;
                } else if (c > PEN_COL0 && c < PEN_COL1 && r > PEN_ROW0 && r < PEN_ROW1) {
                    t = (v & 1u) ? FT_PEN_FLOOR_0 : FT_PEN_FLOOR_1;
                } else if (r == PEN_ROW0 && c == PEN_COL0) {
                    t = FT_FENCE_TL;
                } else if (r == PEN_ROW0 && c == PEN_COL1) {
                    t = FT_FENCE_TR;
                } else if (r == PEN_ROW1 && c == PEN_COL0) {
                    t = FT_FENCE_BL;
                } else if (r == PEN_ROW1 && c == PEN_COL1) {
                    t = FT_FENCE_BR;
                } else if ((r == PEN_ROW0 || r == PEN_ROW1) && c > PEN_COL0 && c < PEN_COL1) {
                    t = FT_FENCE_H;
                } else if (c == PEN_COL1 && r > PEN_ROW0 && r < PEN_ROW1) {
                    t = FT_FENCE_V;
                } else if (c == PEN_COL0 && r > PEN_ROW0 && r < PEN_ROW1) {
                    if (r == GATE_ROW0 - 1u) {
                        t = FT_GATE_TOP;
                    } else if (r == GATE_ROW1 + 1u) {
                        t = FT_GATE_BOT;
                    } else if (r >= GATE_ROW0 && r <= GATE_ROW1) {
                        t = gate_shut ? FT_GATE_SHUT : ((v & 1u) ? FT_PATH_0 : FT_PATH_1);
                    } else {
                        t = FT_FENCE_V;
                    }
                }
            }

            row_buf[c] = t;
        }
        xram0_write((uint16_t)(XRAM_MAP_FIELD + (uint16_t)r * MAP_COLS), row_buf, MAP_COLS);
    }
}

void field_set_gate(bool gate_shut)
{
    for (uint8_t r = GATE_ROW0; r <= GATE_ROW1; r++) {
        uint8_t t = gate_shut ? FT_GATE_SHUT : ((r & 1u) ? FT_PATH_0 : FT_PATH_1);
        xram0_poke8((uint16_t)(XRAM_MAP_FIELD + (uint16_t)r * MAP_COLS + PEN_COL0), t);
    }
}

/* ------------------------------------------------------------------ */
/* Barnwood HUD & Modal Backdrops                                     */
/* ------------------------------------------------------------------ */

static void write_hud_bg_row(uint8_t row, const uint8_t *tiles)
{
    xram0_write((uint16_t)(XRAM_MAP_HUD_BG + (uint16_t)row * MAP_COLS), tiles, MAP_COLS);
}

void hud_bg_init_game(void)
{
    /* Top rustic barnwood HUD plaque (rows 0..2, y=0..24) */
    row_buf[0] = UI_CORNER_TL;
    memset(&row_buf[1], UI_TOP_RIM, MAP_COLS - 2);
    row_buf[MAP_COLS - 1] = UI_CORNER_TR;
    write_hud_bg_row(0, row_buf);

    memset(row_buf, UI_WELL, MAP_COLS);
    row_buf[0] = UI_PANEL;
    row_buf[1] = UI_WELL_L;
    row_buf[MAP_COLS - 2] = UI_WELL_R;
    row_buf[MAP_COLS - 1] = UI_PANEL;
    row_buf[12] = UI_DIV;
    row_buf[23] = UI_DIV;
    row_buf[31] = UI_DIV;
    write_hud_bg_row(1, row_buf);

    row_buf[0] = UI_CORNER_BL;
    memset(&row_buf[1], UI_BOT_RIM, MAP_COLS - 2);
    row_buf[MAP_COLS - 1] = UI_CORNER_BR;
    write_hud_bg_row(2, row_buf);
}

void hud_bg_init_pause(void)
{
    /* Rustic wooden pause/quit confirmation box across rows 9..20 (y=72..168) */
    row_buf[0] = UI_CORNER_TL;
    memset(&row_buf[1], UI_TOP_RIM, MAP_COLS - 2);
    row_buf[MAP_COLS - 1] = UI_CORNER_TR;
    write_hud_bg_row(9, row_buf);

    for (uint8_t r = 10; r < 20; r++) {
        if (r == 11) {
            row_buf[0] = UI_PANEL;
            memset(&row_buf[1], UI_RIVET_H, MAP_COLS - 2);
            row_buf[MAP_COLS - 1] = UI_PANEL;
        } else {
            memset(row_buf, UI_WELL, MAP_COLS);
            row_buf[0] = UI_PANEL;
            row_buf[1] = UI_WELL_L;
            row_buf[MAP_COLS - 2] = UI_WELL_R;
            row_buf[MAP_COLS - 1] = UI_PANEL;
        }
        write_hud_bg_row(r, row_buf);
    }

    row_buf[0] = UI_CORNER_BL;
    memset(&row_buf[1], UI_BOT_RIM, MAP_COLS - 2);
    row_buf[MAP_COLS - 1] = UI_CORNER_BR;
    write_hud_bg_row(20, row_buf);
}

void hud_bg_init_end(void)
{
    /* Wooden victory / time-up plaque along bottom rows 23..28 (y=184..232) */
    row_buf[0] = UI_CORNER_TL;
    memset(&row_buf[1], UI_TOP_RIM, MAP_COLS - 2);
    row_buf[MAP_COLS - 1] = UI_CORNER_TR;
    write_hud_bg_row(23, row_buf);

    for (uint8_t r = 24; r < 28; r++) {
        memset(row_buf, UI_WELL, MAP_COLS);
        row_buf[0] = UI_PANEL;
        row_buf[1] = UI_WELL_L;
        row_buf[MAP_COLS - 2] = UI_WELL_R;
        row_buf[MAP_COLS - 1] = UI_PANEL;
        write_hud_bg_row(r, row_buf);
    }

    row_buf[0] = UI_CORNER_BL;
    memset(&row_buf[1], UI_BOT_RIM, MAP_COLS - 2);
    row_buf[MAP_COLS - 1] = UI_CORNER_BR;
    write_hud_bg_row(28, row_buf);
}

/* ------------------------------------------------------------------ */
/* Mode 5 Custom Sprites                                              */
/* ------------------------------------------------------------------ */

void spr_hide_all(void)
{
    for (uint8_t i = 0; i < SPR_TOTAL_COUNT; i++) {
        spr[i].x_pos_px = 0;
        spr[i].y_pos_px = SPR_HIDDEN_Y;
        spr[i].xram_sprite_ptr = XRAM_IMG_FX;
        spr[i].palette_ptr = PAL_ADDR(PAL_HAZARD);
        spr[i].width_height = MODE5_SIZE(12, 12);
        spr[i].options = MODE5_4BPP;
    }
    spr_dirty = true;
}

void spr_hide(uint8_t idx)
{
    if (idx < SPR_TOTAL_COUNT && spr[idx].y_pos_px != SPR_HIDDEN_Y) {
        spr[idx].y_pos_px = SPR_HIDDEN_Y;
        spr_dirty = true;
    }
}

void spr_place(uint8_t idx, uint16_t img_addr, uint8_t pal, uint8_t wh,
               uint8_t opt, int16_t x, int16_t y)
{
    if (idx >= SPR_TOTAL_COUNT)
        return;
    mode5_csprite_t *s = &spr[idx];
    if (x <= -32 || x >= SCREEN_W || y <= -32 || y >= SCREEN_H) {
        s->y_pos_px = SPR_HIDDEN_Y;
    } else {
        s->x_pos_px = x;
        s->y_pos_px = y;
        s->xram_sprite_ptr = img_addr;
        s->palette_ptr = PAL_ADDR(pal);
        s->width_height = wh;
        s->options = opt;
    }
    spr_dirty = true;
}

/* ------------------------------------------------------------------ */
/* Custom 4bpp UI Tilemap & Bevelled Arcade Font                      */
/* ------------------------------------------------------------------ */

void ui_clear(void)
{
    memset(row_buf, 0, MAP_COLS);
    for (uint8_t r = 0; r < FULL_ROWS; r++)
        xram0_write((uint16_t)(XRAM_MAP_UI + (uint16_t)r * MAP_COLS), row_buf, MAP_COLS);
}

void ui_clear_row(uint8_t row)
{
    if (row >= FULL_ROWS)
        return;
    memset(row_buf, 0, MAP_COLS);
    xram0_write((uint16_t)(XRAM_MAP_UI + (uint16_t)row * MAP_COLS), row_buf, MAP_COLS);
}

void ui_tile(uint8_t col, uint8_t row, uint8_t tile)
{
    if (col < MAP_COLS && row < FULL_ROWS)
        xram0_poke8((uint16_t)(XRAM_MAP_UI + (uint16_t)row * MAP_COLS + col), tile);
}

void ui_char(uint8_t col, uint8_t row, char ch)
{
    ui_tile(col, row, char_to_tile(ch));
}

void ui_str(uint8_t col, uint8_t row, const char *s)
{
    if (row >= FULL_ROWS || col >= MAP_COLS)
        return;
    uint8_t n = 0;
    while (*s && (uint8_t)(col + n) < MAP_COLS)
        row_buf[n++] = char_to_tile(*s++);
    if (n)
        xram0_write((uint16_t)(XRAM_MAP_UI + (uint16_t)row * MAP_COLS + col), row_buf, n);
}

void ui_center(uint8_t row, const char *s)
{
    uint8_t len = (uint8_t)strlen(s);
    uint8_t col = (len < MAP_COLS) ? (uint8_t)((MAP_COLS - len) >> 1) : 0;
    ui_clear_row(row);
    ui_str(col, row, s);
}

void ui_num(uint8_t col, uint8_t row, uint16_t val, uint8_t width, bool zero_pad)
{
    char buf[8];
    if (width > 7) width = 7;
    buf[width] = '\0';
    for (int8_t i = (int8_t)width - 1; i >= 0; i--) {
        if (val > 0 || i == (int8_t)width - 1 || zero_pad) {
            buf[i] = (char)('0' + (val % 10u));
            val /= 10u;
        } else {
            buf[i] = ' ';
        }
    }
    ui_str(col, row, buf);
}

void ui_draw_logo(uint8_t col0, uint8_t row0)
{
    for (uint8_t r = 0; r < LOGO_ROWS; r++) {
        xram0_write((uint16_t)(XRAM_MAP_UI + (uint16_t)(row0 + r) * MAP_COLS + col0),
                    sheepdog_logo_map[r], LOGO_COLS);
    }
}

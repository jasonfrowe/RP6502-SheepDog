#include <rp6502.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "flock.h"
#include "gen/assets.h"
#include "input.h"
#include "math_fixed.h"
#include "music.h"
#include "pcm.h"
#include "psg.h"
#include "save.h"
#include "video.h"
#include "xram.h"

/* ------------------------------------------------------------------ */
/* State Machine                                                      */
/* ------------------------------------------------------------------ */

#define TIME_LIMIT_SECS 300u /* 5:00 clock */

typedef enum {
    ST_TITLE = 0,
    ST_PLAY,
    ST_PAUSE,
    ST_WON,
    ST_OVER
} game_state_t;

static game_state_t g_state;
static uint8_t frame_cnt;
static uint8_t g_diff;
static uint8_t clk_sub;
static uint16_t clk_secs;
static uint8_t mus_stage;
static uint8_t bird_cd;
static bool hud_dirty;
static bool new_best;

/* Sprite slots (48 hardware Mode 5 sprites!) */
#define SPR_SHEEP_BASE  0u  /* 24 slots: 0..23 */
#define SPR_DOG        24u
#define SPR_BARK_FX    25u
#define SPR_WOLF       26u
#define SPR_HIKER      27u
#define SPR_CROW_SHAD  28u  /* 2 slots: 28..29 (underneath crows) */
#define SPR_CROW_BASE  30u  /* 2 slots: 30..31 */
#define SPR_POP_BASE   32u  /* 4 slots: 32..35 */

static const char *const diff_names[DIFF_COUNT] = {
    "1. MEADOW",
    "2. HILLS",
    "3. HIGHLANDS",
    "4. CHAOS"
};

static const char *const diff_short[DIFF_COUNT] = {
    "MEADOW",
    "HILLS ",
    "HIGHLD",
    "CHAOS "
};

static const char *const diff_desc[DIFF_COUNT] = {
    "CLASSIC FLOCK - PURE HERDING",
    "+ SWOOPING CROWS & HIKER",
    "+ PROWLING TIMBER WOLF",
    "WOLF + 2 CROWS + HIKER + RAMS"
};

static const uint8_t diff_pals[DIFF_COUNT] = {
    PAL_FIELD,
    PAL_FIELD_HILLS,
    PAL_FIELD_HILLS,
    PAL_FIELD_STORM
};

/* ------------------------------------------------------------------ */
/* Helpers                                                            */
/* ------------------------------------------------------------------ */

static void wait_vsync(void)
{
    uint8_t v = RIA.vsync;
    while (RIA.vsync == v)
        ;
}

static void fmt_mmss(char *dst, uint16_t total_secs)
{
    uint16_t m = total_secs / 60u;
    uint16_t s = total_secs % 60u;
    dst[0] = (char)('0' + (m / 10u));
    dst[1] = (char)('0' + (m % 10u));
    dst[2] = ':';
    dst[3] = (char)('0' + (s / 10u));
    dst[4] = (char)('0' + (s % 10u));
}

/* ------------------------------------------------------------------ */
/* Sprite Rendering (All 48 Mode 5 Hardware Sprites!)                 */
/* ------------------------------------------------------------------ */

static void render_sprites(void)
{
    /* 0..23: 24 Fluffy Sheep (plus Stubborn Horned Rams in PAL_RAM on CHAOS!) */
    for (uint8_t i = 0; i < NSHEEP; i++) {
        const sheep_t *s = &g_fl.sheep[i];
        uint8_t opt = (uint8_t)(MODE5_4BPP | (s->face ? MODE5_HFLIP : 0u));
        uint8_t pal = s->is_ram ? PAL_RAM : PAL_SHEEP;
        int16_t sx = (int16_t)(s->x >> 8) - 6;
        if (s->stun > 0u)
            sx += ((frame_cnt & 2u) ? 1 : -1); /* Visible trembling shiver while stunned! */
        spr_place((uint8_t)(SPR_SHEEP_BASE + i),
                  (uint16_t)(XRAM_IMG_SHEEP + (uint16_t)s->frame * SHEEP_FRAME_BYTES),
                  pal, MODE5_SIZE(SHEEP_W, SHEEP_H), opt,
                  sx, (int16_t)(s->y >> 8) - 6);
    }

    /* 24: Border Collie Sheepdog */
    const dog_t *d = &g_fl.dog;
    int16_t dx = (int16_t)(d->x >> 8);
    int16_t dy = (int16_t)(d->y >> 8);
    uint8_t dopt = (uint8_t)(MODE5_4BPP | (d->face ? MODE5_HFLIP : 0u));
    spr_place(SPR_DOG, (uint16_t)(XRAM_IMG_DOG + (uint16_t)d->frame * DOG_FRAME_BYTES),
              PAL_DOG, MODE5_SIZE(DOG_W, DOG_H), dopt, dx - 8, dy - 6);

    /* 25: Brief expanding forward acoustic bark wave */
    if (d->bark_t >= 30u) {
        uint8_t age = (uint8_t)(40u - d->bark_t); /* 0..10 */
        uint8_t bf = (age < 5u) ? 0u : 1u;
        int16_t reach_px = (int16_t)(10 + (age >> 1));
        int16_t bx = dx + (d->face ? -reach_px : reach_px) - 6;
        uint8_t bopt = (uint8_t)(MODE5_4BPP | (d->face ? MODE5_HFLIP : 0u));
        spr_place(SPR_BARK_FX, (uint16_t)(XRAM_IMG_FX + (uint16_t)bf * FX_FRAME_BYTES),
                  PAL_HAZARD, MODE5_SIZE(FX_W, FX_H), bopt, bx, dy - 7);
    } else {
        spr_hide(SPR_BARK_FX);
    }

    /* 26: Prowling Grey Timber Wolf */
    if (g_fl.wolf.active > 0u) {
        uint8_t wf = (g_fl.wolf.active == 2u) ? 2u : (uint8_t)((g_fl.wolf.step >> 3) & 1u);
        uint8_t wopt = (uint8_t)(MODE5_4BPP | (g_fl.wolf.face ? MODE5_HFLIP : 0u));
        spr_place(SPR_WOLF, (uint16_t)(XRAM_IMG_WOLF + (uint16_t)wf * WOLF_FRAME_BYTES),
                  PAL_WOLF, MODE5_SIZE(WOLF_W, WOLF_H), wopt,
                  (int16_t)(g_fl.wolf.x >> 8) - 8, (int16_t)(g_fl.wolf.y >> 8) - 6);
    } else {
        spr_hide(SPR_WOLF);
    }

    /* 27: Clueless Wandering Hiker */
    if (g_fl.hiker.active > 0u) {
        uint8_t hf;
        if (g_fl.hiker.active == 4u)
            hf = 2u; /* startled arms-up flee */
        else if (g_fl.hiker.active == 2u)
            hf = (uint8_t)(((g_fl.hiker.step >> 4) & 1u) ? 2u : 0u); /* waving/admiring view */
        else
            hf = (uint8_t)((g_fl.hiker.step >> 3) & 1u); /* walking */
        uint8_t hopt = (uint8_t)(MODE5_4BPP | (g_fl.hiker.face ? MODE5_HFLIP : 0u));
        spr_place(SPR_HIKER, (uint16_t)(XRAM_IMG_HIKER + (uint16_t)hf * HIKER_FRAME_BYTES),
                  PAL_HAZARD, MODE5_SIZE(HIKER_W, HIKER_H), hopt,
                  (int16_t)(g_fl.hiker.x >> 8) - 6, (int16_t)(g_fl.hiker.y >> 8) - 10);
    } else {
        spr_hide(SPR_HIKER);
    }

    /* 28..31: Swooping Crows + Ground Shadows */
    for (uint8_t i = 0; i < MAX_CROWS; i++) {
        const crow_t *c = &g_fl.crow[i];
        if (c->active > 0u) {
            int16_t cx = (int16_t)(c->x >> 8);
            int16_t cy = (int16_t)(c->y >> 8);
            uint8_t cf = (uint8_t)((c->step >> 3) & 1u);
            uint8_t copt = (uint8_t)(MODE5_4BPP | (c->face ? MODE5_HFLIP : 0u));
            spr_place((uint8_t)(SPR_CROW_SHAD + i),
                      (uint16_t)(XRAM_IMG_CROW + 2u * CROW_FRAME_BYTES),
                      PAL_HAZARD, MODE5_SIZE(CROW_W, CROW_H), MODE5_4BPP, cx - 6, cy + 8);
            spr_place((uint8_t)(SPR_CROW_BASE + i),
                      (uint16_t)(XRAM_IMG_CROW + (uint16_t)cf * CROW_FRAME_BYTES),
                      PAL_HAZARD, MODE5_SIZE(CROW_W, CROW_H), copt, cx - 6, cy - 8);
        } else {
            spr_hide((uint8_t)(SPR_CROW_SHAD + i));
            spr_hide((uint8_t)(SPR_CROW_BASE + i));
        }
    }

    /* 32..35: Floating FX Popups (Alert ! / Pen Star) */
    for (uint8_t i = 0; i < MAX_SPARKLES; i++) {
        const fx_pop_t *p = &g_fl.pops[i];
        if (p->life > 0u) {
            spr_place((uint8_t)(SPR_POP_BASE + i),
                      (uint16_t)(XRAM_IMG_FX + (uint16_t)p->kind * FX_FRAME_BYTES),
                      PAL_HAZARD, MODE5_SIZE(FX_W, FX_H), MODE5_4BPP, p->x - 6, p->y - 6);
        } else {
            spr_hide((uint8_t)(SPR_POP_BASE + i));
        }
    }
}

/* ------------------------------------------------------------------ */
/* HUD Rendering (100% Custom 4bpp Barnwood Console — ZERO Mode 1!)   */
/* ------------------------------------------------------------------ */

static void draw_game_hud(void)
{
    ui_clear_row(1);

    /* Penned counter with cute mini sheep icon */
    ui_tile(2, 1, UI_ICO_SHEEP);
    ui_str(3, 1, "PEN");
    ui_num(7, 1, g_fl.penned, 2, false);
    ui_str(9, 1, "/24");

    /* Active difficulty & live status LED */
    uint8_t led = UI_LED_GREEN;
    const char *tag = diff_short[g_diff];
    if (g_fl.wolf.active == 1u) {
        led = (frame_cnt & 8u) ? UI_LED_RED : UI_LED_OFF;
        tag = "WOLF! ";
    } else if ((g_fl.crow[0].active == 1u || g_fl.crow[0].active == 2u) ||
               (g_fl.crow[1].active == 1u || g_fl.crow[1].active == 2u)) {
        led = UI_LED_GOLD;
        tag = "CROW! ";
    } else if (g_fl.hiker.active >= 1u && g_fl.hiker.active <= 3u) {
        led = UI_LED_GOLD;
        tag = "HIKER ";
    }
    ui_tile(14, 1, led);
    ui_str(16, 1, tag);

    /* Dog action indicator */
    if (g_fl.dog.bark_t > 20u) {
        ui_tile(24, 1, UI_ICO_BARK);
        ui_str(25, 1, "BARK!");
    } else if (g_fl.dog.crouch) {
        ui_tile(24, 1, UI_LED_CYAN);
        ui_str(25, 1, "STALK");
    } else {
        ui_str(24, 1, "P:MENU");
    }

    /* Clock mm:ss */
    ui_tile(32, 1, UI_ICO_CLOCK);
    char tbuf[6];
    fmt_mmss(tbuf, clk_secs);
    tbuf[5] = '\0';
    ui_str(33, 1, tbuf);

    hud_dirty = false;
}

/* ------------------------------------------------------------------ */
/* Title Screen                                                       */
/* ------------------------------------------------------------------ */

static uint8_t choice; /* the row that's chosen, on the title and in the pause */

static bool launched; /* QUIT is there only if a launcher started us: without one, exit() stops a MiSTer, a Pocket, RetroArch or a web page for good */

static void title_draw_menu(void)
{
    ui_center(23, choice ? "START" : "> START <");
    if (launched)
        ui_center(25, choice ? "> QUIT <" : "QUIT");
}

static void title_draw_diff(void)
{
    char line[28];
    line[0] = '<'; line[1] = ' ';
    const char *nm = diff_names[g_diff];
    uint8_t k = 2u;
    while (*nm && k < 24u)
        line[k++] = *nm++;
    line[k++] = ' '; line[k++] = '>'; line[k] = '\0';

    ui_center(19, line);
    ui_center(21, diff_desc[g_diff]);

    uint16_t best = g_save.best_secs[g_diff];
    if (best != BEST_NONE) {
        char bbuf[20] = "BEST TIME: 00:00";
        fmt_mmss(&bbuf[11], best);
        ui_center(27, bbuf);
    } else {
        ui_center(27, "BEST TIME: --:--");
    }
    video_set_field_pal(diff_pals[g_diff]);
}

static void enter_title(void)
{
    g_state = ST_TITLE;
    psg_stop_all();
    pcm_stop();

    video_set_field_pal(diff_pals[g_diff]);
    field_build_meadow(false, false, 0x1707UL);
    flock_init(g_diff, true);
    ui_clear();
    video_set_mode(VID_TITLE);

    /* Giant 4bpp sculpted SHEEPDOG logo over sunlit pasture */
    ui_draw_logo(4, 1);
    ui_center(8, "HERD THEM HOME");
    title_draw_diff();
    choice = 0u;
    title_draw_menu();
    ui_center(29, "A/Z:BARK  X:CROUCH  START/P:PAUSE");

    music_set_mask(0x7Fu);
    music_play(MUS_TITLE);
    bird_cd = 90u;
}

static void start_field(void)
{
    g_save.last_diff = g_diff;
    save_store();

    g_state = ST_PLAY;
    clk_sub = 0u;
    clk_secs = 0u;
    mus_stage = 0xFFu;
    new_best = false;
    bird_cd = 120u;

    video_set_field_pal(diff_pals[g_diff]);
    field_build_meadow(true, false, rng_next());
    flock_init(g_diff, false);
    hud_bg_init_game();
    ui_clear();
    video_set_mode(VID_GAME);
    hud_dirty = true;
    draw_game_hud();
    render_sprites();

    /* Start stage-specific OPL2 track with bass + kick + hat; voices open every 5 sheep penned! */
    static const uint8_t stage_song[DIFF_COUNT] = {
        MUS_FIELD,     /* 1. MEADOW */
        MUS_HILLS,     /* 2. HILLS */
        MUS_HIGHLANDS, /* 3. HIGHLANDS */
        MUS_CHAOS      /* 4. CHAOS */
    };
    music_set_mask(0x54u);
    music_play(stage_song[g_diff]);
}

static void update_title(void)
{
    (void)rng_byte();
    flock_tick();
    render_sprites();

    /* Peaceful meadow birdsong chirps on stereo PSG */
    if (--bird_cd == 0u) {
        psg_meadow_bird((int16_t)(30 + rng_mod(240u)), rng_byte());
        bird_cd = (uint8_t)(150u + rng_mod(100u));
    }

    if (in_pressed & IN_LEFT) {
        g_diff = (g_diff == 0u) ? (DIFF_COUNT - 1u) : (uint8_t)(g_diff - 1u);
        psg_menu_tick();
        title_draw_diff();
    } else if (in_pressed & IN_RIGHT) {
        g_diff = (uint8_t)((g_diff + 1u) % DIFF_COUNT);
        psg_menu_tick();
        title_draw_diff();
    } else if (launched && (in_pressed & (IN_UP | IN_DOWN))) {
        choice ^= 1u;
        psg_menu_tick();
        title_draw_menu();
    } else if (launched && (in_pressed & IN_BACK)) { /* It only points at QUIT: nobody leaves by accident */
        choice = 1u;
        psg_menu_tick();
        title_draw_menu();
    } else if ((in_pressed & (IN_BARK | IN_PAUSE)) && !choice) {
        psg_menu_tick();
        start_field();
    } else if (in_pressed & IN_BARK) { /* Back to the monitor, or a launcher */
        psg_stop_all();
        pcm_stop();
        music_stop();
        exit(0);
    }
}

/* ------------------------------------------------------------------ */
/* Pause menu                                                         */
/* ------------------------------------------------------------------ */

#define PAUSE_ROWS 3u

static void pause_draw(void)
{
    static const char *const names[PAUSE_ROWS] = {"RESUME", "NEW FIELD", "TITLE SCREEN"};
    static const uint8_t rows[PAUSE_ROWS] = {13u, 15u, 18u};
    for (uint8_t i = 0u; i < PAUSE_ROWS; i++) {
        char line[20] = "> ";
        strcat(line, names[i]);
        strcat(line, " <");
        ui_center(rows[i], choice == i ? line : names[i]);
        video_set_ui_band_pal((uint8_t)(2u + i), choice == i ? PAL_TXT_GREEN : PAL_TXT_WHITE);
    }
}

static void enter_pause(void)
{
    psg_menu_tick();
    g_state = ST_PAUSE;
    hud_bg_init_pause();
    for (uint8_t r = 9u; r <= 20u; r++)
        ui_clear_row(r);
    ui_center(10, "PAUSED");
    video_set_mode(VID_PAUSE);
    choice = 0u;
    pause_draw();
}

static void resume(void)
{
    g_state = ST_PLAY;
    for (uint8_t r = 9u; r <= 20u; r++)
        ui_clear_row(r);
    hud_bg_init_game();
    video_set_mode(VID_GAME);
    hud_dirty = true;
    draw_game_hud();
    render_sprites();
}

static void update_pause(void)
{
    if (in_pressed & (IN_UP | IN_DOWN)) {
        psg_menu_tick();
        choice = (uint8_t)((choice + ((in_pressed & IN_DOWN) ? 1u : PAUSE_ROWS - 1u)) % PAUSE_ROWS);
        pause_draw();
    } else if ((in_pressed & (IN_PAUSE | IN_BACK)) || ((in_pressed & IN_BARK) && choice == 0u)) {
        psg_menu_tick();
        resume();
    } else if (in_pressed & IN_BARK) {
        psg_menu_tick();
        if (choice == 1u)
            start_field();
        else
            enter_title();
    }
}

/* ------------------------------------------------------------------ */
/* Victory & Time-Up Banner                                           */
/* ------------------------------------------------------------------ */

static uint8_t end_t; /* The last bark isn't an answer */

static void enter_end(bool won)
{
    g_state = won ? ST_WON : ST_OVER;
    if (won) {
        g_fl.gate_shut = 1u;
        field_set_gate(true);
        pcm_play(PCM_GATE, 9u);
        psg_win_chord();

        if (clk_secs < g_save.best_secs[g_diff]) {
            g_save.best_secs[g_diff] = clk_secs;
            new_best = true;
            save_store();
        }
        music_set_mask(0x7Fu);
        music_play(MUS_WON);
    } else {
        pcm_play(PCM_BLEAT_1, 6u);
        music_set_mask(0x7Fu);
        music_play(MUS_OVER);
    }

    hud_bg_init_end();
    for (uint8_t r = 23u; r <= 28u; r++)
        ui_clear_row(r);
    video_set_mode(VID_END);

    if (won) {
        video_set_ui_band_pal(1, PAL_TXT_GOLD);
        ui_center(24, new_best ? "ALL 24 PENNED - NEW BEST!" : "ALL 24 SHEEP PENNED!");
        char tline[26] = "TIME 00:00   ";
        fmt_mmss(&tline[5], clk_secs);
        const char *dn = diff_short[g_diff];
        uint8_t k = 13u;
        while (*dn && k < 24u)
            tline[k++] = *dn++;
        tline[k] = '\0';
        ui_center(26, tline);
    } else {
        video_set_ui_band_pal(1, PAL_TXT_RED);
        ui_center(24, "TIME UP - SUNSET ON THE HILLS");
        char pline[28] = "PENNED   /24  TRY AGAIN!";
        pline[7] = (g_fl.penned >= 10u) ? (char)('0' + (g_fl.penned / 10u)) : ' ';
        pline[8] = (char)('0' + (g_fl.penned % 10u));
        ui_center(26, pline);
    }
    ui_center(27, "A/Z: NEW FIELD   B/ESC: TITLE");
    end_t = 60u;
    draw_game_hud();
}

/* ------------------------------------------------------------------ */
/* Gameplay Loop & Adaptive 5-Stage OPL2 + PSG + PCM Audio Director   */
/* ------------------------------------------------------------------ */

static void update_field_music(void)
{
    /* Open 7-channel OPL2 layers every 5 sheep penned!
     * Bits: 0=lead, 1=arp, 2=bass, 3=pad, 4=kick, 5=snare, 6=hat */
    static const uint8_t stage_mask[5] = {
        0x54u, /*  0..4:  bass + kick + hat (gentle trot) */
        0x74u, /*  5..9:  + snare (lively groove) */
        0x7Cu, /* 10..14: + warm strings pad */
        0x7Eu, /* 15..19: + acoustic guitar comping */
        0x7Fu, /* 20..24: + joyful fiddle lead! */
    };
    uint8_t st = (uint8_t)(g_fl.penned / 5u);
    if (st > 4u) st = 4u;
    if (st != mus_stage) {
        mus_stage = st;
        music_set_mask(stage_mask[st]);
    }
}

static void dispatch_flock_audio(void)
{
    uint16_t ev = g_fl.events;
    int16_t ex = g_fl.ev_x;
    if (ev & FEV_BARK) {
        pcm_play((frame_cnt & 1u) ? PCM_BARK_1 : PCM_BARK_2, 7u);
        psg_bark_whistle(ex);
    }
    if (ev & FEV_WOLF_IN) {
        pcm_play(PCM_WOLF, 8u);
        psg_wolf_rumble(ex);
    }
    if (ev & FEV_WOLF_SHOO) {
        pcm_play(PCM_WOLF, 6u);
        psg_pen_chime(5u, ex);
    }
    if (ev & FEV_CROW_IN) {
        pcm_play(PCM_CROW, 5u);
        psg_crow_chirp(ex);
    }
    if (ev & FEV_CROW_SHOO) {
        psg_crow_chirp(ex);
    }
    if (ev & FEV_HIKER_SHOO) {
        pcm_play(PCM_HIKER, 6u);
        psg_hiker_boop(ex);
    }
    if (ev & FEV_PEN_INC) {
        psg_pen_chime(g_fl.penned, ex);
        if ((g_fl.penned & 3u) == 0u)
            pcm_play(PCM_BLEAT_2, 3u);
    }
    if (ev & FEV_BLEAT) {
        pcm_play((rng_byte() & 1u) ? PCM_BLEAT_1 : PCM_BLEAT_2, 2u);
    }
}

static void update_play(void)
{
    if (in_pressed & IN_PAUSE) {
        enter_pause();
        return;
    }

    g_fl.dog.joy = (uint8_t)(in_held & 0x0Fu);
    g_fl.dog.crouch = (in_held & IN_CROUCH) ? 1u : 0u;
    if (in_pressed & IN_BARK)
        g_fl.dog.bark_req = 1u;

    flock_tick();
    dispatch_flock_audio();
    render_sprites();

    /* Gentle stereo meadow birdsong when no wolf is prowling */
    if (g_fl.wolf.active == 0u && --bird_cd == 0u) {
        psg_meadow_bird((int16_t)(40 + rng_mod(240u)), rng_byte());
        bird_cd = (uint8_t)(200u + rng_mod(120u));
    }

    if (g_fl.penned != g_fl.prev_penned)
        hud_dirty = true;
    if ((frame_cnt & 7u) == 0u) {
        update_field_music();
        hud_dirty = true;
    }

    /* Check victory: all 24 sheep penned at once! */
    if (g_fl.penned == NSHEEP) {
        enter_end(true);
        return;
    }

    /* Count-up 60 Hz clock (stops at 5:00) */
    if (++clk_sub >= 60u) {
        clk_sub = 0u;
        clk_secs++;
        hud_dirty = true;
        if (clk_secs >= TIME_LIMIT_SECS - 15u && clk_secs < TIME_LIMIT_SECS)
            psg_clock_tick();
        if (clk_secs >= TIME_LIMIT_SECS) {
            enter_end(false);
            return;
        }
    }

    if (hud_dirty)
        draw_game_hud();
}

static void update_end(void)
{
    /* Keep the flock gently grazing inside the shut pen on victory! */
    g_fl.dog.joy = (uint8_t)(in_held & 0x0Fu);
    g_fl.dog.crouch = (in_held & IN_CROUCH) ? 1u : 0u;
    flock_tick();
    render_sprites();

    if (end_t) {
        end_t--;
    } else if (in_pressed & IN_BARK) {
        psg_menu_tick();
        start_field();
    } else if (in_pressed & (IN_BACK | IN_PAUSE)) {
        psg_menu_tick();
        enter_title();
    }
}

/* ------------------------------------------------------------------ */
/* Main Entry Point                                                   */
/* ------------------------------------------------------------------ */

int main(void)
{
    launched = ria_attr_get(RIA_ATTR_LAUNCHER) > 0;
    input_init();
    music_init();
    psg_init();
    pcm_init();
    save_load();
    video_init();

    g_diff = g_save.last_diff;
    enter_title();

    for (;;) {
        wait_vsync();
        frame_cnt++;

        input_update();
        music_update();
        psg_update();
        pcm_update();

        switch (g_state) {
        case ST_TITLE:
            update_title();
            video_animate(frame_cnt, VID_TITLE);
            break;
        case ST_PLAY:
            update_play();
            break;
        case ST_PAUSE:
            update_pause();
            break;
        case ST_WON:
        case ST_OVER:
            update_end();
            break;
        }

        video_commit();
    }
}

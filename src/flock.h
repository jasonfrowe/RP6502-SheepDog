/* Boids flock simulation, Border Collie herding, and 4-difficulty pasture hazards */

#ifndef SHEEPDOG_FLOCK_H
#define SHEEPDOG_FLOCK_H

#include <stdbool.h>
#include <stdint.h>

#define NSHEEP       24u
#define MAX_CROWS     2u
#define MAX_SPARKLES  4u

/* Difficulty levels */
#define DIFF_MEADOW    0u /* Classic flock, no hazards */
#define DIFF_HILLS     1u /* + Swooping Crow & Wandering Hiker */
#define DIFF_HIGHLANDS 2u /* + Prowling Timber Wolf */
#define DIFF_CHAOS     3u /* + Double Crows, Faster Wolf, Hiker & 2 Stubborn Rams */
#define DIFF_COUNT     4u

/* Pasture & Pen geometry (320x240 screen, 8x8 tile aligned!) */
#define FIELD_X0   14
#define FIELD_X1  306
#define FIELD_Y0   38
#define FIELD_Y1  226

#define PEN_X0    212
#define PEN_X1    284
#define PEN_Y0     76
#define PEN_Y1    180
#define PEN_CX    248
#define PEN_CY    128
#define GATE_Y0   112
#define GATE_Y1   144

/* Sound/event flags produced by flock_tick(), consumed by main.c */
#define FEV_BARK       0x0001u
#define FEV_BLEAT      0x0002u
#define FEV_PEN_INC    0x0004u
#define FEV_WOLF_IN    0x0008u
#define FEV_WOLF_SHOO  0x0010u
#define FEV_CROW_IN    0x0020u
#define FEV_CROW_SHOO  0x0040u
#define FEV_HIKER_IN   0x0080u
#define FEV_HIKER_SHOO 0x0100u

typedef struct {
    int32_t x;       /* 8.8 fixed-point center X */
    int32_t y;       /* 8.8 fixed-point center Y */
    int16_t vx;      /* 8.8 fixed-point px/frame */
    int16_t vy;
    uint8_t face;    /* 0=right, 1=left */
    uint8_t frame;   /* 0..4 */
    uint8_t alarm;   /* alarm timer */
    uint8_t in_pen;  /* 1 if inside pen */
    uint8_t is_ram;  /* 1 for stubborn horned ram on CHAOS */
    uint8_t stun;    /* >0: frozen in fright after wolf contact (frames left) */
} sheep_t;

typedef struct {
    int32_t x;
    int32_t y;
    int16_t vx;
    int16_t vy;
    uint8_t face;    /* 0=right, 1=left */
    uint8_t frame;   /* 0..5 */
    uint8_t bark_t;  /* active bark reach timer (40 frames) */
    uint8_t crouch;  /* 1 if holding crouch */
    uint8_t step;    /* animation step counter */
    uint8_t joy;     /* bit0=U, 1=D, 2=L, 3=R */
    uint8_t bark_req;
} dog_t;

typedef struct {
    uint8_t active;  /* 0=gone, 1=stalking, 2=fleeing from dog! */
    uint8_t face;
    uint8_t step;
    uint8_t alert_t;
    int32_t x;
    int32_t y;
    int16_t vx;
    int16_t vy;
    uint16_t timer;  /* stays active or respawn countdown */
} wolf_t;

typedef struct {
    uint8_t active;    /* 0=gone, 1=diving in, 2=circling flock, 3=leaving/shooed */
    uint8_t face;
    uint8_t step;
    uint8_t alert_t;
    int8_t  orbit_dir; /* +1 or -1 circling direction */
    int32_t x;
    int32_t y;
    int16_t vx;
    int16_t vy;
    uint16_t timer;    /* harass duration or respawn cooldown */
} crow_t;

typedef struct {
    uint8_t active;    /* 0=gone, 1=walking in, 2=pausing mid-field, 3=exiting, 4=shooed jogging */
    uint8_t face;
    uint8_t step;
    uint8_t alert_t;
    int32_t x;
    int32_t y;
    int16_t vx;
    int16_t vy;
    int16_t tx;        /* target waypoint X */
    int16_t ty;        /* target waypoint Y */
    uint16_t timer;    /* pause duration or respawn cooldown */
} hiker_t;

typedef struct {
    int16_t x;
    int16_t y;
    uint8_t life;
    uint8_t kind;    /* 2=alert !, 3=pen star */
} fx_pop_t;

typedef struct {
    sheep_t sheep[NSHEEP];
    dog_t dog;
    wolf_t wolf;
    crow_t crow[MAX_CROWS];
    hiker_t hiker;
    fx_pop_t pops[MAX_SPARKLES];

    uint8_t difficulty;
    uint8_t title_mode;
    uint8_t gate_shut;
    uint8_t penned;
    uint8_t prev_penned;
    uint8_t steer_idx;
    uint8_t tick;
    int16_t flock_gx;
    int16_t flock_gy;

    /* Events & spatial X for PSG/PCM audio */
    uint16_t events;
    int16_t ev_x;
    uint8_t bleat_cd;
} flock_state_t;

extern flock_state_t g_fl;

void flock_init(uint8_t difficulty, bool title_mode);
void flock_tick(void);
void flock_spawn_pop(int16_t x, int16_t y, uint8_t kind, uint8_t life);

#endif /* SHEEPDOG_FLOCK_H */

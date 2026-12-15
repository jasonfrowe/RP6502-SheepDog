#include <string.h>
#include "flock.h"
#include "math_fixed.h"
#include "xram.h"

flock_state_t g_fl;

/* Boids constants tuned for authentic Atari 7800 Sheepdog entropy on 320x240!
 * STEER_PER_FRAME = 2 updates each sheep at 5 Hz (every 12 frames = 0.2s),
 * preserving natural momentum, overshoot, and lively flock splitting. */
#define STEER_PER_FRAME 2u
#define NEAR_DIST       32
#define NMAX            6u
#define SEP_DIST        15
#define K_SEP           24
#define FEAR_NORM       54   /* ~4.5-5 sheep-lengths (matches 7800 manual) */
#define FEAR_CROUCH     26   /* creep right up to nudge gently without spooking! */
#define FEAR_BARK      104   /* nearly 2x normal reach for 2/3 second! */
#define ALARM_FRAMES   120u
#define V_RUN          320   /* 1.25 px/frame alarmed gallop */
#define V_PANIC        410   /* 1.60 px/frame sheer terror bolt from wolf! */
#define V_WALK          68   /* 0.27 px/frame calm grazing / crouch nudge */
#define V_WANDER        42   /* lively calm meandering on open meadow */
#define WANDER_CHANCE   20u  /* ~7.8% per steer -> sheep drift if left alone */
#define EDGE_MARGIN     18

/* Dog speeds (8.8 fixed-point px/frame) */
#define DOG_RUN        440   /* 1.72 px/frame */
#define DOG_DIAG       311
#define DOG_CROUCH     152   /* 0.59 px/frame */
#define DOG_CROUCH_D   107
#define BARK_FRAMES     40u  /* 2/3 second at 60 Hz (exact 7800 manual spec) */

static int16_t div_trunc_2(int16_t v)
{
    return (v < 0) ? (int16_t)((v + 1) >> 1) : (int16_t)(v >> 1);
}

static int16_t div_trunc_4(int16_t v)
{
    return (v < 0) ? (int16_t)((v + 3) >> 2) : (int16_t)(v >> 2);
}

static int16_t iabs16(int16_t v)
{
    return (v < 0) ? (int16_t)(-v) : v;
}

static bool point_in_pen_margin(int16_t x, int16_t y, int16_t pad)
{
    return (x >= PEN_X0 - pad && x <= PEN_X1 + pad &&
            y >= PEN_Y0 - pad && y <= PEN_Y1 + pad);
}

/* Solid top, bottom, and right wooden fences shield penned sheep when the dog
 * runs behind or around the pen to fetch strays! */
static bool dog_shielded_from_pen(int16_t dx, int16_t dy)
{
    if (dx >= PEN_X1 - 4) return true;
    if (dx >= PEN_X0 - 4 && (dy <= PEN_Y0 + 4 || dy >= PEN_Y1 - 4)) return true;
    return false;
}

void flock_spawn_pop(int16_t x, int16_t y, uint8_t kind, uint8_t life)
{
    for (uint8_t i = 0; i < MAX_SPARKLES; i++) {
        if (g_fl.pops[i].life == 0u) {
            g_fl.pops[i].x = x;
            g_fl.pops[i].y = y;
            g_fl.pops[i].kind = kind;
            g_fl.pops[i].life = life;
            return;
        }
    }
    g_fl.pops[0].x = x;
    g_fl.pops[0].y = y;
    g_fl.pops[0].kind = kind;
    g_fl.pops[0].life = life;
}

void flock_init(uint8_t difficulty, bool title_mode)
{
    memset(&g_fl, 0, sizeof(g_fl));
    g_fl.difficulty = difficulty;
    g_fl.title_mode = title_mode ? 1u : 0u;

    /* Scatter 24 sheep broadly across the pasture so the player must gather first! */
    int32_t gsx = 0, gsy = 0;
    for (uint8_t i = 0; i < NSHEEP; i++) {
        sheep_t *s = &g_fl.sheep[i];
        int16_t sx, sy;
        if (title_mode) {
            sx = (int16_t)(44 + rng_mod(232u));
            sy = (int16_t)(96 + rng_mod(76u));
        } else if (i < 4u) {
            /* 4 early stragglers wandering above/below the pen approach (never behind the far wall!) */
            sx = (int16_t)(148 + rng_mod(86u));
            sy = (i & 1u) ? (int16_t)(46 + rng_mod(20u)) : (int16_t)(192 + rng_mod(22u));
        } else {
            /* Main flock spread widely across the left and center meadow */
            sx = (int16_t)(24 + rng_mod(172u));
            sy = (int16_t)(48 + rng_mod(166u));
            if (point_in_pen_margin(sx, sy, 10))
                sx = (int16_t)(120 + rng_mod(70u));
        }
        s->x = (int32_t)sx << 8;
        s->y = (int32_t)sy << 8;
        s->face = rng_byte() & 1u;
        s->frame = (uint8_t)(2u + (rng_byte() & 1u)); /* calmly grazing */
        s->is_ram = (!title_mode && difficulty == DIFF_CHAOS && i < 2u) ? 1u : 0u;
        gsx += sx;
        gsy += sy;
    }

    g_fl.flock_gx = (int16_t)(gsx / (int32_t)NSHEEP);
    g_fl.flock_gy = (int16_t)(gsy / (int32_t)NSHEEP);

    /* Border Collie starts at bottom-left of pasture */
    g_fl.dog.x = (int32_t)(title_mode ? 44 : 34) << 8;
    g_fl.dog.y = (int32_t)(title_mode ? 156 : 204) << 8;
    g_fl.dog.face = 0u;
    g_fl.dog.frame = title_mode ? 3u : 2u; /* resting on title, alert on field */

    /* Paced initial hazard arrivals so each threat feels like a memorable event */
    g_fl.crow[0].timer = (difficulty == DIFF_CHAOS) ? 300u : 420u;
    g_fl.crow[1].timer = 660u;
    g_fl.hiker.timer   = (difficulty == DIFF_CHAOS) ? 390u : 540u;
    g_fl.wolf.timer    = (difficulty == DIFF_CHAOS) ? 510u : 720u;
}

/* Enforce pasture hedgerow bounds and 3D wooden pen fences */
static void hold_bounds_and_pen(int32_t *px, int32_t *py, int16_t *vx, int16_t *vy,
                                int16_t ox, int16_t oy, bool allow_pen)
{
    int16_t nx = (int16_t)(*px >> 8);
    int16_t ny = (int16_t)(*py >> 8);

    /* Outer farm hedgerow bounds */
    if (nx < FIELD_X0) {
        *px = (int32_t)FIELD_X0 << 8;
        *vx = div_trunc_2((int16_t)(-*vx));
        nx = FIELD_X0;
    } else if (nx > FIELD_X1) {
        *px = (int32_t)FIELD_X1 << 8;
        *vx = div_trunc_2((int16_t)(-*vx));
        nx = FIELD_X1;
    }
    if (ny < FIELD_Y0) {
        *py = (int32_t)FIELD_Y0 << 8;
        *vy = div_trunc_2((int16_t)(-*vy));
        ny = FIELD_Y0;
    } else if (ny > FIELD_Y1) {
        *py = (int32_t)FIELD_Y1 << 8;
        *vy = div_trunc_2((int16_t)(-*vy));
        ny = FIELD_Y1;
    }

    if (!allow_pen)
        return;

    /* Fast reject if nowhere near the wooden pen */
    if (nx < PEN_X0 - 10 || nx > PEN_X1 + 10 || ny < PEN_Y0 - 10 || ny > PEN_Y1 + 10)
        return;
    /* Fast accept if comfortably inside the pen */
    if (nx > PEN_X0 + 8 && nx < PEN_X1 - 8 && ny > PEN_Y0 + 8 && ny < PEN_Y1 - 8)
        return;

    const int16_t r = 6; /* fence half-thickness */

    /* Left fence at PEN_X0 (narrow 32px open gate at GATE_Y0..GATE_Y1 unless gate_shut!) */
    if (iabs16((int16_t)(nx - PEN_X0)) <= r && iabs16((int16_t)(ox - PEN_X0)) > r) {
        if (ny >= PEN_Y0 - r && ny <= PEN_Y1 + r) {
            bool in_gate = (!g_fl.gate_shut) && (ny >= GATE_Y0 + 2 && ny <= GATE_Y1 - 2);
            if (!in_gate) {
                *px = (int32_t)ox << 8;
                *vx = div_trunc_2((int16_t)(-*vx));
                nx = ox;
            }
        }
    }

    /* Right fence at PEN_X1 (solid) */
    if (iabs16((int16_t)(nx - PEN_X1)) <= r && iabs16((int16_t)(ox - PEN_X1)) > r) {
        if (ny >= PEN_Y0 - r && ny <= PEN_Y1 + r) {
            *px = (int32_t)ox << 8;
            *vx = div_trunc_2((int16_t)(-*vx));
            nx = ox;
        }
    }

    /* Top & Bottom fences at PEN_Y0 and PEN_Y1 */
    if (nx >= PEN_X0 - r && nx <= PEN_X1 + r) {
        if (iabs16((int16_t)(ny - PEN_Y0)) <= r && iabs16((int16_t)(oy - PEN_Y0)) > r) {
            *py = (int32_t)oy << 8;
            *vy = div_trunc_2((int16_t)(-*vy));
        } else if (iabs16((int16_t)(ny - PEN_Y1)) <= r && iabs16((int16_t)(oy - PEN_Y1)) > r) {
            *py = (int32_t)oy << 8;
            *vy = div_trunc_2((int16_t)(-*vy));
        }
    }
}

/* Immediate acoustic bark burst:
 * From afar (50..104 px) -> wakes & gently turns sheep away from the dog.
 * Close up (< 50 px)     -> sends sheep flying radially in every direction away! */
static void apply_bark_shockwave(int16_t dx_dog, int16_t dy_dog)
{
    bool shielded = dog_shielded_from_pen(dx_dog, dy_dog);
    for (uint8_t i = 0; i < NSHEEP; i++) {
        sheep_t *s = &g_fl.sheep[i];
        /* Stunned sheep are frozen in fright; penned sheep are shielded behind fences */
        if (s->stun > 0u || (s->in_pen && shielded))
            continue;
        int16_t sx = (int16_t)(s->x >> 8);
        int16_t sy = (int16_t)(s->y >> 8);
        int16_t ddx = (int16_t)(dx_dog - sx);
        int16_t ddy = (int16_t)(dy_dog - sy);
        uint16_t dist = hypot16(ddx, ddy);
        if (dist >= (uint16_t)FEAR_BARK)
            continue;
        /* Inside pen, only react mildly if dog is right at the gate or inside */
        if (s->in_pen && dist > 48u)
            continue;

        s->alarm = s->in_pen ? 48u : ALARM_FRAMES;
        uint8_t away = (uint8_t)(atan2_256(ddy, ddx) ^ 0x80u);
        int16_t burst;
        if (dist < 50u) {
            /* Close-up bark: explosive scatter outward in every direction! */
            int8_t jitter = (int8_t)((rng_byte() & 31u) - 16);
            away = (uint8_t)(away + (uint8_t)jitter);
            burst = (int16_t)(180 + (50 - (int16_t)dist) * 4);
        } else {
            /* Long-range bark: crisp, controlled turn away from the dog */
            burst = (int16_t)((FEAR_BARK - (int16_t)dist) * 2);
        }
        if (s->in_pen)
            burst = div_trunc_4(burst);
        s->vx = (int16_t)(s->vx + mul_cos256(away, burst));
        s->vy = (int16_t)(s->vy + mul_sin256(away, burst));

        /* Cap burst speed cleanly */
        uint16_t spd = hypot16(s->vx, s->vy);
        if (spd > (uint16_t)V_RUN) {
            uint8_t ang = atan2_256(s->vy, s->vx);
            s->vx = mul_cos256(ang, V_RUN);
            s->vy = mul_sin256(ang, V_RUN);
        }
    }
}

/* ------------------------------------------------------------------ */
/* Border Collie Movement & Barking                                   */
/* ------------------------------------------------------------------ */

static void update_dog(void)
{
    dog_t *d = &g_fl.dog;
    if (d->bark_t > 0u)
        d->bark_t--;

    if (g_fl.title_mode) {
        d->frame = 3u; /* peacefully resting on title meadow */
        return;
    }

    if (d->bark_req) {
        d->bark_req = 0u;
        d->bark_t = BARK_FRAMES;
        int16_t dx_dog = (int16_t)(d->x >> 8);
        int16_t dy_dog = (int16_t)(d->y >> 8);
        g_fl.events |= FEV_BARK;
        g_fl.ev_x = dx_dog;
        apply_bark_shockwave(dx_dog, dy_dog);
    }

    uint8_t j = d->joy;
    bool horiz = (j & 0x0Cu) != 0u;
    bool vert = (j & 0x03u) != 0u;
    int16_t spd = d->crouch
        ? ((horiz && vert) ? DOG_CROUCH_D : DOG_CROUCH)
        : ((horiz && vert) ? DOG_DIAG : DOG_RUN);

    int16_t desx = 0, desy = 0;
    if (j & 8u) { desx = spd;  d->face = 0u; }
    if (j & 4u) { desx = -spd; d->face = 1u; }
    if (j & 2u) { desy = spd; }
    if (j & 1u) { desy = -spd; }

    /* Smooth easing halfway toward desired velocity */
    d->vx = (int16_t)(d->vx + div_trunc_2((int16_t)(desx - d->vx)));
    d->vy = (int16_t)(d->vy + div_trunc_2((int16_t)(desy - d->vy)));

    int16_t ox = (int16_t)(d->x >> 8);
    int16_t oy = (int16_t)(d->y >> 8);
    d->x += d->vx;
    d->y += d->vy;
    hold_bounds_and_pen(&d->x, &d->y, &d->vx, &d->vy, ox, oy, true);

    /* Crisp animation: brief bark pose so galloping never looks frozen */
    if (d->bark_t >= BARK_FRAMES - (j ? 5u : 8u)) {
        d->frame = 5u; /* barking! */
    } else if (d->crouch) {
        d->frame = 4u; /* low stealthy border-collie eye crouch */
    } else if (j) {
        d->step++;
        d->frame = (uint8_t)((d->step >> 3) & 1u); /* gallop A/B */
    } else {
        d->frame = 2u; /* alert panting idle */
    }
}

/* ------------------------------------------------------------------ */
/* Difficulty Hazards: Swooping Crows, Wandering Hiker, Timber Wolf   */
/* ------------------------------------------------------------------ */

static void update_hazards(void)
{
    if (g_fl.title_mode || g_fl.difficulty == DIFF_MEADOW)
        return;

    int16_t dx_dog = (int16_t)(g_fl.dog.x >> 8);
    int16_t dy_dog = (int16_t)(g_fl.dog.y >> 8);
    bool dog_barking = (g_fl.dog.bark_t >= BARK_FRAMES - 16u);

    /* 1. Swooping & Circling Crows (Hills, Highlands, Chaos x2) */
    uint8_t ncrows = (g_fl.difficulty == DIFF_CHAOS) ? 2u : 1u;
    for (uint8_t i = 0; i < ncrows; i++) {
        crow_t *c = &g_fl.crow[i];
        if (c->alert_t > 0u) c->alert_t--;

        if (c->active == 0u) {
            if (c->timer > 0u) {
                c->timer--;
            } else {
                /* Launch a crow ONLY from the far left or top-left sky (NEVER from the right
                 * edge on top of the pen!) so the player always has fair warning to intercept it! */
                c->active = 1u;
                c->orbit_dir = (rng_byte() & 1u) ? 1 : -1;
                int16_t sx, sy;
                if (rng_byte() & 1u) {
                    sx = -8;
                    sy = (int16_t)(44 + rng_mod(140u));
                } else {
                    sx = (int16_t)(16 + rng_mod(96u));
                    sy = 26;
                }
                c->x = (int32_t)sx << 8;
                c->y = (int32_t)sy << 8;
                c->vx = 0;
                c->vy = 0;
                c->timer = (g_fl.difficulty == DIFF_CHAOS) ? 320u : 260u;
                g_fl.events |= FEV_CROW_IN;
                g_fl.ev_x = (sx < 16) ? 24 : ((sx > SCREEN_W - 16) ? (SCREEN_W - 24) : sx);
            }
        } else {
            c->step++;
            int16_t cx = (int16_t)(c->x >> 8);
            int16_t cy = (int16_t)(c->y >> 8);

            /* Bark near a diving/circling crow to shoo it up off the pasture! */
            if ((c->active == 1u || c->active == 2u) && dog_barking &&
                hypot16((int16_t)(cx - dx_dog), (int16_t)(cy - dy_dog)) < 96u) {
                c->active = 3u;
                c->vy = -440;
                c->vx = (cx < dx_dog) ? -320 : 320;
                c->face = (c->vx < 0) ? 1u : 0u;
                c->alert_t = 24u;
                flock_spawn_pop(cx, (int16_t)(cy - 10), 2u, 22u);
                g_fl.events |= FEV_CROW_SHOO;
                g_fl.ev_x = cx;
            }

            if (c->active == 1u || c->active == 2u) {
                /* Flies OVER the fences! Once sheep are penned, dive into the back of the pen
                 * to scare penned sheep straight back out through the open gate! */
                bool raid_pen = (g_fl.penned >= 2u) && ((i == 0u) || g_fl.penned >= 6u);
                int16_t tx = raid_pen ? (PEN_CX + 14) : g_fl.flock_gx;
                int16_t ty = raid_pen ? PEN_CY : g_fl.flock_gy;
                int16_t tdx = (int16_t)(tx - cx);
                int16_t tdy = (int16_t)(ty - cy);
                uint16_t td = hypot16(tdx, tdy);

                if (c->active == 1u && td < 28u)
                    c->active = 2u; /* Arrived over pen/flock: swoop & circle! */

                uint8_t ang = atan2_256(tdy, tdx);
                int16_t cspd = (g_fl.difficulty == DIFF_CHAOS) ? 350 : 300;
                if (c->active == 2u) {
                    /* Tight swooping orbit right over the pen/sheep! */
                    uint8_t bank = (td < 18u) ? 58u : 34u;
                    ang = (uint8_t)(ang + (c->orbit_dir > 0 ? bank : (uint8_t)(256u - bank)));
                    if (c->timer > 0u && --c->timer == 0u) {
                        /* Finished harassing: peel off toward nearest sky edge */
                        c->active = 3u;
                        c->vx = (cx < 160) ? -340 : 340;
                        c->vy = -260;
                    }
                }

                if (c->active != 3u) {
                    int16_t desx = mul_cos256(ang, cspd);
                    int16_t desy = mul_sin256(ang, cspd);
                    c->vx = (int16_t)(c->vx + div_trunc_4((int16_t)(desx - c->vx)));
                    c->vy = (int16_t)(c->vy + div_trunc_4((int16_t)(desy - c->vy)));
                }
                if (c->vx < -20) c->face = 1u;
                else if (c->vx > 20) c->face = 0u;
            }

            c->x += c->vx;
            c->y += c->vy;
            cx = (int16_t)(c->x >> 8);
            cy = (int16_t)(c->y >> 8);

            if (c->active == 3u && (cx < -20 || cx > SCREEN_W + 20 || cy < 16 || cy > SCREEN_H + 16)) {
                c->active = 0u;
                c->timer = (uint16_t)((g_fl.difficulty == DIFF_CHAOS ? 540u : 720u) + rng_mod(240u));
            }
        }
    }

    /* 2. Clueless Gate-Blocking Hiker (Hills, Highlands, Chaos)
     * Marches straight to the open pen entrance and plants themselves across the doorway,
     * blocking sheep from entering until the dog barks them away! */
    hiker_t *h = &g_fl.hiker;
    if (h->alert_t > 0u) h->alert_t--;
    if (h->active == 0u) {
        if (h->timer > 0u) {
            h->timer--;
        } else {
            h->active = 1u;
            uint8_t side = rng_mod(3u);
            int16_t sx, sy;
            if (side == 0u) {
                sx = FIELD_X0;
                sy = (int16_t)(64 + rng_mod(128u));
            } else if (side == 1u) {
                sx = (int16_t)(110 + rng_mod(100u));
                sy = FIELD_Y0;
            } else {
                sx = (int16_t)(110 + rng_mod(100u));
                sy = FIELD_Y1;
            }
            h->x = (int32_t)sx << 8;
            h->y = (int32_t)sy << 8;
            h->vx = 0;
            h->vy = 0;

            /* March directly to the pen gate entrance to block sheep from entering! */
            h->tx = PEN_X0 - 10;
            h->ty = (int16_t)(PEN_CY - 4 + rng_mod(9u));
            h->timer = 420u;
            g_fl.events |= FEV_HIKER_IN;
            g_fl.ev_x = sx;
        }
    } else {
        h->step++;
        int16_t hx = (int16_t)(h->x >> 8);
        int16_t hy = (int16_t)(h->y >> 8);
        uint16_t d_dog = hypot16((int16_t)(hx - dx_dog), (int16_t)(hy - dy_dog));

        /* Barking within 84px or dashing right up scares the hiker off the gate! */
        if (h->active != 4u && ((dog_barking && d_dog < 84u) || (!g_fl.dog.crouch && d_dog < 24u))) {
            h->active = 4u;
            uint8_t away = atan2_256((int16_t)(hy - dy_dog), (int16_t)(hx - dx_dog));
            h->vx = mul_cos256(away, 380);
            h->vy = mul_sin256(away, 380);
            if (h->vx > -80)
                h->vx = -320; /* Always jog back out into the meadow, never into the pen! */
            h->face = (h->vx < 0) ? 1u : 0u;
            h->alert_t = 30u;
            flock_spawn_pop(hx, (int16_t)(hy - 12), 2u, 26u);
            g_fl.events |= FEV_HIKER_SHOO;
            g_fl.ev_x = hx;
        }

        if (h->active == 1u) {
            /* Walking directly to the pen gate doorway */
            int16_t tdx = (int16_t)(h->tx - hx);
            int16_t tdy = (int16_t)(h->ty - hy);
            uint16_t td = hypot16(tdx, tdy);
            if (td < 10u || (h->timer > 0u && --h->timer == 0u)) {
                h->active = 2u;
                h->timer = 360u; /* Plants right across the pen entrance for 6 seconds! */
                h->vx = 0;
                h->vy = 0;
            } else {
                uint8_t ang = atan2_256(tdy, tdx);
                int16_t hspd = (g_fl.difficulty == DIFF_CHAOS) ? 180 : 155;
                h->vx = mul_cos256(ang, hspd);
                h->vy = mul_sin256(ang, hspd);
                if (h->vx < -16) h->face = 1u;
                else if (h->vx > 16) h->face = 0u;
                int16_t ox = hx, oy = hy;
                h->x += h->vx;
                h->y += h->vy;
                hold_bounds_and_pen(&h->x, &h->y, &h->vx, &h->vy, ox, oy, true);
            }
        } else if (h->active == 2u) {
            /* Blocking the pen entrance, waving & taking photos */
            if ((h->step & 31u) == 0u)
                h->face ^= 1u;
            if (h->timer > 0u && --h->timer == 0u) {
                h->active = 3u;
                /* Eventually wanders off toward top, bottom, or left edge */
                h->tx = (int16_t)(90 + rng_mod(80u));
                h->ty = (rng_byte() & 1u) ? 20 : (SCREEN_H + 12);
            }
        } else if (h->active == 3u) {
            /* Leisurely exiting the meadow */
            uint8_t ang = atan2_256((int16_t)(h->ty - hy), (int16_t)(h->tx - hx));
            h->vx = mul_cos256(ang, 155);
            h->vy = mul_sin256(ang, 155);
            if (h->vx < -16) h->face = 1u;
            else if (h->vx > 16) h->face = 0u;
            h->x += h->vx;
            h->y += h->vy;
        } else {
            /* Active == 4: startled jogging rapidly off-screen! */
            h->x += h->vx;
            h->y += h->vy;
        }

        hx = (int16_t)(h->x >> 8);
        hy = (int16_t)(h->y >> 8);
        if ((h->active == 3u || h->active == 4u) &&
            (hx < 4 || hx > SCREEN_W - 4 || hy < 28 || hy > SCREEN_H - 4)) {
            h->active = 0u;
            h->timer = (uint16_t)((g_fl.difficulty == DIFF_CHAOS ? 720u : 900u) + ((uint16_t)rng_mod(150u) << 1));
        }
    }

    /* 3. Prowling Grey Timber Wolf (Highlands & Chaos!)
     * Hunts right into the herd — sheep scatter in sheer terror! */
    if (g_fl.difficulty >= DIFF_HIGHLANDS) {
        wolf_t *w = &g_fl.wolf;
        if (w->alert_t > 0u) w->alert_t--;
        if (w->active == 0u) {
            if (w->timer > 0u) {
                w->timer--;
            } else {
                /* Wolf sneaks in from left, top, or bottom hedgerow! */
                w->active = 1u;
                uint8_t side = rng_mod(3u);
                int16_t wx = (side == 0u) ? 16 : (int16_t)(48 + rng_mod(170u));
                int16_t wy = (side == 1u) ? 38 : ((side == 2u) ? 224 : (int16_t)(70 + rng_mod(120u)));
                w->x = (int32_t)wx << 8;
                w->y = (int32_t)wy << 8;
                w->vx = 0;
                w->vy = 0;
                w->timer = (g_fl.difficulty == DIFF_CHAOS) ? 660u : 540u;
                g_fl.events |= FEV_WOLF_IN;
                g_fl.ev_x = wx;
            }
        } else {
            w->step++;
            int16_t wx = (int16_t)(w->x >> 8);
            int16_t wy = (int16_t)(w->y >> 8);
            uint16_t d_dog = hypot16((int16_t)(wx - dx_dog), (int16_t)(wy - dy_dog));

            /* Brave Border Collie chases the wolf off by running close or barking! */
            if (w->active == 1u && ((dog_barking && d_dog < 92u) || (!g_fl.dog.crouch && d_dog < 28u))) {
                w->active = 2u;
                w->alert_t = 32u;
                flock_spawn_pop(wx, (int16_t)(wy - 10), 2u, 26u);
                g_fl.events |= FEV_WOLF_SHOO;
                g_fl.ev_x = wx;
            }

            if (w->active == 1u) {
                /* Lock onto the nearest unpenned, unstunned sheep (or gate if 18+ penned!) */
                int16_t tx = (g_fl.penned >= 18u) ? (PEN_X0 - 6) : g_fl.flock_gx;
                int16_t ty = (g_fl.penned >= 18u) ? PEN_CY : g_fl.flock_gy;
                if (g_fl.penned < 18u) {
                    uint16_t best_d = 0xFFFFu;
                    for (uint8_t si = 0; si < NSHEEP; si++) {
                        const sheep_t *s = &g_fl.sheep[si];
                        if (s->in_pen || s->stun > 0u)
                            continue;
                        int16_t sx = (int16_t)(s->x >> 8);
                        int16_t sy = (int16_t)(s->y >> 8);
                        uint16_t sd = hypot16((int16_t)(sx - wx), (int16_t)(sy - wy));
                        if (sd < best_d) {
                            best_d = sd;
                            tx = sx;
                            ty = sy;
                        }
                    }
                }
                uint8_t ang = atan2_256((int16_t)(ty - wy), (int16_t)(tx - wx));
                int16_t wspd = (g_fl.difficulty == DIFF_CHAOS) ? 370 : 330;
                int16_t desx = mul_cos256(ang, wspd);
                int16_t desy = mul_sin256(ang, wspd);
                w->vx = (int16_t)(w->vx + div_trunc_4((int16_t)(desx - w->vx)));
                w->vy = (int16_t)(w->vy + div_trunc_4((int16_t)(desy - w->vy)));
                if (w->vx < -20) w->face = 1u;
                else if (w->vx > 20) w->face = 0u;

                int16_t ox = wx, oy = wy;
                w->x += w->vx;
                w->y += w->vy;
                hold_bounds_and_pen(&w->x, &w->y, &w->vx, &w->vy, ox, oy, true);

                /* Wolf contact STUNS unpenned sheep for 4 seconds (240 frames)! */
                wx = (int16_t)(w->x >> 8);
                wy = (int16_t)(w->y >> 8);
                for (uint8_t si = 0; si < NSHEEP; si++) {
                    sheep_t *s = &g_fl.sheep[si];
                    if (s->in_pen || s->stun > 0u)
                        continue;
                    int16_t sx = (int16_t)(s->x >> 8);
                    int16_t sy = (int16_t)(s->y >> 8);
                    if (hypot16((int16_t)(sx - wx), (int16_t)(sy - wy)) < 16u) {
                        s->stun = 240u; /* 4.0 seconds frozen in fright! */
                        s->vx = 0;
                        s->vy = 0;
                        s->frame = 4u;
                        flock_spawn_pop(sx, (int16_t)(sy - 8), 2u, 28u);
                        g_fl.events |= FEV_BLEAT;
                        g_fl.ev_x = sx;
                    }
                }

                if (w->timer > 0u && --w->timer == 0u)
                    w->active = 2u;
            } else {
                /* Flee rapidly away from the dog toward nearest hedgerow edge */
                uint8_t ang = atan2_256((int16_t)(wy - dy_dog), (int16_t)(wx - dx_dog));
                w->vx = mul_cos256(ang, 440);
                w->vy = mul_sin256(ang, 440);
                w->face = (w->vx < 0) ? 1u : 0u;
                w->x += w->vx;
                w->y += w->vy;
                wx = (int16_t)(w->x >> 8);
                wy = (int16_t)(w->y >> 8);
                if (wx < 6 || wx > SCREEN_W - 6 || wy < 28 || wy > SCREEN_H - 4) {
                    w->active = 0u;
                    w->timer = (uint16_t)((g_fl.difficulty == DIFF_CHAOS ? 840u : 1080u) + ((uint16_t)rng_mod(180u) << 1));
                }
            }
        }
    }
}

/* ------------------------------------------------------------------ */
/* Boids Steering for One Sheep                                       */
/* ------------------------------------------------------------------ */

static void steer_one(uint8_t idx)
{
    sheep_t *s = &g_fl.sheep[idx];
    if (s->stun > 0u) {
        s->vx = 0;
        s->vy = 0;
        s->frame = 4u;
        return;
    }
    int16_t cx = (int16_t)(s->x >> 8);
    int16_t cy = (int16_t)(s->y >> 8);

    int16_t sx = 0, sy = 0;
    int16_t ax = 0, ay = 0;
    int16_t px = 0, py = 0;
    uint8_t n = 0u;
    uint8_t max_alm = 0u;

    /* Scan neighbours within NEAR_DIST, up to NMAX (fences separate penned & meadow sheep!) */
    for (uint8_t j = 0; j < NSHEEP; j++) {
        if (j == idx)
            continue;
        const sheep_t *nb = &g_fl.sheep[j];
        if (nb->in_pen != s->in_pen)
            continue;
        int16_t dx = (int16_t)((nb->x >> 8) - cx);
        if (dx < -NEAR_DIST || dx > NEAR_DIST)
            continue;
        int16_t dy = (int16_t)((nb->y >> 8) - cy);
        if (dy < -NEAR_DIST || dy > NEAR_DIST)
            continue;

        n++;
        sx = (int16_t)(sx + dx);
        sy = (int16_t)(sy + dy);
        ax = (int16_t)(ax + nb->vx);
        ay = (int16_t)(ay + nb->vy);
        if (nb->alarm > max_alm)
            max_alm = nb->alarm;

        int16_t adx = iabs16(dx);
        int16_t ady = iabs16(dy);
        if (adx < SEP_DIST && ady < SEP_DIST) {
            int16_t push_x = (int16_t)(SEP_DIST - adx);
            int16_t push_y = (int16_t)(SEP_DIST - ady);
            if (dx > 0 || (dx == 0 && j > idx)) px = (int16_t)(px - push_x);
            else                                 px = (int16_t)(px + push_x);
            if (dy > 0 || (dy == 0 && j > idx)) py = (int16_t)(py - push_y);
            else                                 py = (int16_t)(py + push_y);
        }
        if (n >= NMAX)
            break;
    }

    int16_t fx = 0, fy = 0;

    /* 1. Fear of the Border Collie (disabled on title screen; pen fences shield penned sheep!) */
    if (!g_fl.title_mode) {
        int16_t dx_dog = (int16_t)(g_fl.dog.x >> 8);
        int16_t dy_dog = (int16_t)(g_fl.dog.y >> 8);
        bool shielded = s->in_pen && dog_shielded_from_pen(dx_dog, dy_dog);
        bool dog_crouching = (g_fl.dog.crouch != 0u && g_fl.dog.bark_t == 0u);
        int16_t reach = g_fl.dog.bark_t ? FEAR_BARK : (dog_crouching ? FEAR_CROUCH : FEAR_NORM);
        if (s->in_pen && reach > 40)
            reach = 40; /* Cozy penned sheep only stir if dog is right at/in the gate! */
        int16_t ddx = (int16_t)(dx_dog - cx);
        int16_t ddy = (int16_t)(dy_dog - cy);
        uint16_t dist = hypot16(ddx, ddy);
        if (!shielded && dist < (uint16_t)reach) {
            /* Stubborn Rams on CHAOS resist normal dog approach unless barking! */
            bool ram_resist = (s->is_ram && g_fl.dog.bark_t == 0u && dist > 18u);
            if (!ram_resist) {
                uint8_t away = (uint8_t)(atan2_256(ddy, ddx) ^ 0x80u);
                if (dog_crouching) {
                    /* Stealthy crouch nudge: calmly step aside at walking speed —
                     * NEVER triggers alarm, panic contagion, or running! */
                    int16_t mag = (int16_t)(((int16_t)reach - (int16_t)dist) * 6);
                    if (s->in_pen)
                        mag = div_trunc_2(mag);
                    fx = (int16_t)(fx + mul_cos256(away, mag));
                    fy = (int16_t)(fy + mul_sin256(away, mag));
                } else {
                    uint8_t prev_al = s->alarm;
                    s->alarm = s->in_pen ? 48u : ALARM_FRAMES;
                    /* Organic sheep individuality: slight scatter normally, wider panic if barked close-up! */
                    int8_t jitter;
                    int16_t mult = 8;
                    if (g_fl.dog.bark_t > 0u && dist < 50u && !s->in_pen) {
                        jitter = (int8_t)((rng_byte() & 31u) - 16);
                        mult = 10;
                    } else {
                        jitter = (int8_t)((rng_byte() & 15u) - 8);
                    }
                    away = (uint8_t)(away + (uint8_t)jitter);
                    int16_t mag = (int16_t)(((int16_t)reach - (int16_t)dist) * mult);
                    if (s->in_pen)
                        mag = div_trunc_2(mag);
                    else if (s->is_ram && g_fl.dog.bark_t == 0u)
                        mag = div_trunc_2(mag);
                    fx = (int16_t)(fx + mul_cos256(away, mag));
                    fy = (int16_t)(fy + mul_sin256(away, mag));
                    if (prev_al < 20u && g_fl.bleat_cd == 0u) {
                        g_fl.events |= FEV_BLEAT;
                        g_fl.ev_x = cx;
                        g_fl.bleat_cd = (uint8_t)(48u + rng_mod(45u));
                    }
                }
            }
        } else if (!s->in_pen && max_alm > 24u) {
            /* Alarm spreads through the open-meadow flock, slightly attenuated per hop */
            uint8_t spread = (uint8_t)(max_alm - 24u);
            if (spread > s->alarm)
                s->alarm = spread;
        }
    }

    /* 2. Fear of active hazards:
     * - Wolf: terrifying! Huge scatter radius, skips cohesion, panics at V_PANIC!
     * - Crow: flies OVER fences and scares penned sheep right back out the gate!
     * - Hiker: plants across the pen entrance, blocking sheep from entering! */
    bool wolf_panic = false;
    bool crow_flushing_pen = false;
    if (!g_fl.title_mode && g_fl.difficulty > DIFF_MEADOW) {
        if (g_fl.wolf.active == 1u) {
            int16_t wdx = (int16_t)((g_fl.wolf.x >> 8) - cx);
            int16_t wdy = (int16_t)((g_fl.wolf.y >> 8) - cy);
            uint16_t wd = hypot16(wdx, wdy);
            uint16_t w_reach = s->in_pen ? 74u : 112u;
            if (wd < w_reach) {
                wolf_panic = true;
                s->alarm = ALARM_FRAMES;
                int8_t scatter = (int8_t)((rng_byte() & 47u) - 24);
                uint8_t away = (uint8_t)((atan2_256(wdy, wdx) ^ 0x80u) + (uint8_t)scatter);
                int16_t mag = (int16_t)(((int16_t)w_reach - (int16_t)wd) * (s->in_pen ? 9 : 14));
                fx = (int16_t)(fx + mul_cos256(away, mag));
                fy = (int16_t)(fy + mul_sin256(away, mag));
            }
        }
        for (uint8_t c = 0; c < MAX_CROWS; c++) {
            if (g_fl.crow[c].active == 1u || g_fl.crow[c].active == 2u) {
                int16_t crx = (int16_t)(g_fl.crow[c].x >> 8);
                int16_t cry = (int16_t)(g_fl.crow[c].y >> 8);
                int16_t cdx = (int16_t)(crx - cx);
                int16_t cdy = (int16_t)(cry - cy);
                uint16_t cd = hypot16(cdx, cdy);
                if (cd < 78u) {
                    s->alarm = ALARM_FRAMES;
                    uint8_t away = (uint8_t)((atan2_256(cdy, cdx) ^ 0x80u) + (uint8_t)((rng_byte() & 15u) - 8));
                    int16_t mag = (int16_t)((78 - (int16_t)cd) * 11);
                    fx = (int16_t)(fx + mul_cos256(away, mag));
                    fy = (int16_t)(fy + mul_sin256(away, mag));
                    if (s->in_pen && crx >= PEN_X0) {
                        /* Crow swooping over the pen flushes sheep straight back out the open gate! */
                        crow_flushing_pen = true;
                        uint8_t out_ang = atan2_256((int16_t)(PEN_CY - cy), (int16_t)((PEN_X0 - 16) - cx));
                        fx = (int16_t)(fx + mul_cos256(out_ang, 260));
                        fy = (int16_t)(fy + mul_sin256(out_ang, 260));
                    }
                }
            }
        }
        if (!s->in_pen && g_fl.hiker.active >= 1u && g_fl.hiker.active <= 3u) {
            int16_t hx = (int16_t)(g_fl.hiker.x >> 8);
            int16_t hy = (int16_t)(g_fl.hiker.y >> 8);
            int16_t hdx = (int16_t)(hx - cx);
            int16_t hdy = (int16_t)(hy - cy);
            uint16_t hd = hypot16(hdx, hdy);
            if (hd < 88u) {
                if (s->alarm < 110u) s->alarm = 110u;
                uint8_t away = (uint8_t)((atan2_256(hdy, hdx) ^ 0x80u) + (uint8_t)((rng_byte() & 15u) - 8));
                int16_t mag = (int16_t)((88 - (int16_t)hd) * 12);
                fx = (int16_t)(fx + mul_cos256(away, mag));
                fy = (int16_t)(fy + mul_sin256(away, mag));
                /* Hiker planted at/near the pen entrance seals off entry completely! */
                if ((g_fl.hiker.active == 2u || hx >= PEN_X0 - 28) && cx < PEN_X0 + 6)
                    fx = (int16_t)(fx - 260);
            }
        }
    }

    /* Combine cohesion, alignment, separation, and flock/pen pull */
    int16_t desx = 0, desy = 0;
    if (n > 0u) {
        if (wolf_panic) {
            /* Pure wolf terror: every sheep for itself — scatter wildly instead of bunching! */
            desx = (int16_t)(desx + (px * (K_SEP + 8)));
            desy = (int16_t)(desy + (py * (K_SEP + 8)));
        } else {
            desx = (int16_t)(desx + ((sx / (int16_t)n) * 5) + (ax / (int16_t)n) + (px * K_SEP));
            desy = (int16_t)(desy + ((sy / (int16_t)n) * 5) + (ay / (int16_t)n) + (py * K_SEP));
        }
    }

    if (s->in_pen) {
        if (!crow_flushing_pen) {
            /* Cozy settling toward the back-middle of the pen (unless a crow is flushing it!) */
            int16_t ptx = PEN_CX + 10;
            int16_t pty = PEN_CY;
            desx = (int16_t)(desx + (int16_t)(ptx - cx));
            desy = (int16_t)(desy + div_trunc_2((int16_t)(pty - cy)));
            if (cx < PEN_X0 + 22)
                desx = (int16_t)(desx + (PEN_X0 + 22 - cx) * 6);
        }
    } else if (!wolf_panic) {
        desx = (int16_t)(desx + div_trunc_4((int16_t)(g_fl.flock_gx - cx)));
        desy = (int16_t)(desy + div_trunc_4((int16_t)(g_fl.flock_gy - cy)));
        bool hiker_near_gate = (g_fl.hiker.active >= 1u && g_fl.hiker.active <= 3u &&
                                (int16_t)(g_fl.hiker.x >> 8) >= PEN_X0 - 52);
        if (!g_fl.title_mode && !g_fl.gate_shut && !hiker_near_gate) {
            /* Subtle gate-threshold gravity ONLY on the narrow dirt patch directly in front
             * of the 32px opening — gently tips lined-up sheep inside without vacuuming! */
            if (cx >= PEN_X0 - 20 && cx <= PEN_X0 + 2 &&
                cy >= GATE_Y0 && cy <= GATE_Y1) {
                fx = (int16_t)(fx + 45);
                fy = (int16_t)(fy + (int16_t)(PEN_CY - cy));
            } else if (cx > PEN_X1 - 4) {
                /* Mild drift out of the narrow back lane behind the pen */
                fx = (int16_t)(fx - 45);
                fy = (int16_t)(fy + ((cy < PEN_CY) ? -30 : 30));
            }
        }
    }

    if (s->alarm == 0u) {
        desx = div_trunc_4(desx);
        desy = div_trunc_4(desy);
        uint8_t wch = s->in_pen ? 5u : WANDER_CHANCE;
        int16_t wspd = s->in_pen ? 16 : V_WANDER;
        if (rng_byte() < wch) {
            uint8_t a = rng_byte();
            fx = (int16_t)(fx + mul_cos256(a, wspd));
            fy = (int16_t)(fy + mul_sin256(a, wspd));
        }
    } else if (!s->in_pen && rng_byte() < 16u) {
        /* Subtle mid-run skittish weave on open meadow */
        uint8_t a = rng_byte();
        fx = (int16_t)(fx + mul_cos256(a, 38));
        fy = (int16_t)(fy + mul_sin256(a, 38));
    }

    desx = (int16_t)(desx + fx);
    desy = (int16_t)(desy + fy);

    /* Gently steer off outer hedgerow edges */
    if (cx < FIELD_X0 + EDGE_MARGIN)      desx = (int16_t)(desx + (FIELD_X0 + EDGE_MARGIN - cx) * 8);
    else if (cx > FIELD_X1 - EDGE_MARGIN) desx = (int16_t)(desx - (cx - (FIELD_X1 - EDGE_MARGIN)) * 8);

    int16_t ymin = g_fl.title_mode ? 88 : FIELD_Y0;
    int16_t ymax = g_fl.title_mode ? 172 : FIELD_Y1;
    if (cy < ymin + EDGE_MARGIN)          desy = (int16_t)(desy + (ymin + EDGE_MARGIN - cy) * 8);
    else if (cy > ymax - EDGE_MARGIN)     desy = (int16_t)(desy - (cy - (ymax - EDGE_MARGIN)) * 8);

    /* Smooth turn halfway toward desired velocity */
    s->vx = (int16_t)(s->vx + div_trunc_2((int16_t)(desx - s->vx)));
    s->vy = (int16_t)(s->vy + div_trunc_2((int16_t)(desy - s->vy)));

    /* Clamp speed cleanly: wolf panic sprints at V_PANIC, alarmed at V_RUN, calm at V_WALK */
    int16_t vmax = wolf_panic ? V_PANIC : (s->alarm ? V_RUN : V_WALK);
    uint16_t spd = hypot16(s->vx, s->vy);
    if (spd > (uint16_t)vmax && spd > 0u) {
        uint8_t ang = atan2_256(s->vy, s->vx);
        s->vx = mul_cos256(ang, vmax);
        s->vy = mul_sin256(ang, vmax);
        spd = (uint16_t)vmax;
    }

    /* Facing & animation frame */
    if (s->vx > 16)       s->face = 0u;
    else if (s->vx < -16) s->face = 1u;

    if (s->alarm >= ALARM_FRAMES - 18u && spd > 180u) {
        s->frame = 4u; /* startled bounding sheep! */
    } else if (spd < 36u) {
        s->frame = (uint8_t)(2u + (((g_fl.tick >> 4) + idx) & 1u)); /* peaceful grazing */
    } else {
        s->frame = (uint8_t)((((g_fl.tick >> 3) + idx) & 1u)); /* trotting */
    }
}

void flock_tick(void)
{
    g_fl.tick++;
    g_fl.events = 0u;
    if (g_fl.bleat_cd > 0u)
        g_fl.bleat_cd--;

    /* 1. Move Border Collie & active difficulty hazards */
    update_dog();
    update_hazards();

    /* 2. Steer STEER_PER_FRAME sheep in round-robin (5 Hz per sheep, matching 7800!) */
    for (uint8_t k = 0; k < STEER_PER_FRAME; k++) {
        steer_one(g_fl.steer_idx);
        if (++g_fl.steer_idx >= NSHEEP)
            g_fl.steer_idx = 0u;
    }

    /* 3. Move all 24 sheep & count penned sheep + unpenned flock centroid */
    int32_t gsx = 0, gsy = 0;
    uint8_t out_n = 0u;
    uint8_t pen_n = 0u;

    for (uint8_t i = 0; i < NSHEEP; i++) {
        sheep_t *s = &g_fl.sheep[i];
        int16_t ox = (int16_t)(s->x >> 8);
        int16_t oy = (int16_t)(s->y >> 8);

        if (s->stun > 0u) {
            s->stun--;
            s->vx = 0;
            s->vy = 0;
            s->frame = 4u;
        } else {
            s->x += s->vx;
            s->y += s->vy;
            hold_bounds_and_pen(&s->x, &s->y, &s->vx, &s->vy, ox, oy, !g_fl.title_mode);

            /* Hiker standing across the pen entrance seals off the entire doorway! */
            if (!g_fl.title_mode && g_fl.hiker.active == 2u && !s->in_pen) {
                int16_t hx = (int16_t)(g_fl.hiker.x >> 8);
                int16_t hy = (int16_t)(g_fl.hiker.y >> 8);
                int16_t sxn = (int16_t)(s->x >> 8);
                int16_t syn = (int16_t)(s->y >> 8);
                if (iabs16((int16_t)(sxn - hx)) < 22 && iabs16((int16_t)(syn - hy)) < 28) {
                    s->x = (int32_t)ox << 8;
                    if (s->vx > 0) s->vx = (int16_t)(-s->vx);
                }
            }
        }

        if (s->alarm > 0u) {
            uint8_t dec = s->in_pen ? 2u : 1u;
            s->alarm = (s->alarm > dec) ? (uint8_t)(s->alarm - dec) : 0u;
        }

        int16_t nx = (int16_t)(s->x >> 8);
        int16_t ny = (int16_t)(s->y >> 8);
        uint8_t was_in = s->in_pen;
        bool now_in = (!g_fl.title_mode) &&
                      (nx > PEN_X0 + 2 && nx < PEN_X1 - 2 && ny > PEN_Y0 + 2 && ny < PEN_Y1 - 2);
        s->in_pen = now_in ? 1u : 0u;

        if (now_in) {
            pen_n++;
            if (!was_in) {
                flock_spawn_pop(nx, (int16_t)(ny - 8), 3u, 22u);
                g_fl.events |= FEV_PEN_INC;
                g_fl.ev_x = nx;
            }
        } else {
            gsx += nx;
            gsy += ny;
            out_n++;
        }
    }

    g_fl.prev_penned = g_fl.penned;
    g_fl.penned = pen_n;
    if (out_n > 0u) {
        g_fl.flock_gx = (int16_t)(gsx / (int32_t)out_n);
        g_fl.flock_gy = (int16_t)(gsy / (int32_t)out_n);
    }

    /* 4. Tick floating FX sparkles & alert pops */
    for (uint8_t i = 0; i < MAX_SPARKLES; i++) {
        if (g_fl.pops[i].life > 0u) {
            g_fl.pops[i].life--;
            if ((g_fl.pops[i].life & 3u) == 0u)
                g_fl.pops[i].y--;
        }
    }
}

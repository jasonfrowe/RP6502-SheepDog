#include <rp6502.h>
#include <string.h>
#include "psg.h"
#include "xram.h"

/* 8-channel stereo PSG voice tracker */
static uint8_t voice_timer[PSG_CHANNELS];
static int8_t voice_pan[PSG_CHANNELS];
static int16_t voice_dfreq[PSG_CHANNELS];
static uint16_t voice_freq[PSG_CHANNELS];

/* 2-note pastoral meadow bird chirp sequencer on ch 6 */
static uint8_t bird_step;
static uint8_t bird_wait;
static int8_t bird_pan;
static uint16_t bird_f2;

/* 3-note sheep-penned arpeggio sparkle on ch 0 */
static uint8_t pen_step;
static uint8_t pen_wait;
static uint16_t pen_base_hz;
static int8_t pen_pan;

static int8_t pan_from_x(int16_t x)
{
    int16_t p = (int16_t)(((int32_t)(x - 160) * 56) / 160);
    if (p < -56) p = -56;
    if (p > 56)  p = 56;
    return (int8_t)p;
}

static void psg_trigger(uint8_t ch, uint16_t hz, uint8_t duty, uint8_t peak_atten,
                        uint8_t atk, uint8_t sus_atten, uint8_t dec,
                        uint8_t wave, uint8_t rel, int8_t pan, uint8_t dur, int16_t dfreq)
{
    if (ch >= PSG_CHANNELS)
        return;
    uint16_t base = (uint16_t)(XRAM_PSG + (uint16_t)ch * sizeof(psg_channel_t));
    /* Release gate first so re-trigger always restarts ADSR attack cleanly */
    xram0_poke8((uint16_t)(base + 6u), PSG_PAN(pan));

    psg_channel_t reg;
    reg.freq = PSG_FREQ_HZ(hz);
    reg.duty = duty;
    reg.vol_attack = (uint8_t)((peak_atten << 4) | (atk & 0x0Fu));
    reg.vol_decay = (uint8_t)((sus_atten << 4) | (dec & 0x0Fu));
    reg.wave_release = (uint8_t)((wave & 0xF0u) | (rel & 0x0Fu));
    reg.pan_gate = (uint8_t)(PSG_PAN(pan) | PSG_GATE);
    reg.unused = 0u;
    xram0_write(base, &reg, sizeof(reg));

    voice_freq[ch] = reg.freq;
    voice_dfreq[ch] = dfreq;
    voice_pan[ch] = pan;
    voice_timer[ch] = dur;
}

static void psg_release(uint8_t ch)
{
    uint16_t base = (uint16_t)(XRAM_PSG + (uint16_t)ch * sizeof(psg_channel_t));
    xram0_poke8((uint16_t)(base + 6u), PSG_PAN(voice_pan[ch]));
    voice_timer[ch] = 0;
    voice_dfreq[ch] = 0;
}

void psg_init(void)
{
    xreg_ria_psg(XRAM_PSG);
    psg_stop_all();
}

void psg_stop_all(void)
{
    psg_t zero;
    memset(&zero, 0, sizeof(zero));
    xram0_write(XRAM_PSG, &zero, sizeof(zero));
    memset(voice_timer, 0, sizeof(voice_timer));
    memset(voice_dfreq, 0, sizeof(voice_dfreq));
    bird_step = 0;
    pen_step = 0;
}

void psg_menu_tick(void)
{
    psg_trigger(1, 880u, 255u, 6u, 0u, 15u, 2u, PSG_WAVE_TRIANGLE, 2u, 0, 4u, 0);
}

void psg_pen_chime(uint8_t count, int16_t world_x)
{
    /* Rising D-major pentatonic sparkle as sheep enter the pen! */
    static const uint16_t pent[8] = {587u, 659u, 740u, 880u, 988u, 1175u, 1319u, 1480u};
    uint8_t idx = (uint8_t)(count & 7u);
    pen_base_hz = pent[idx];
    pen_pan = pan_from_x(world_x);
    pen_step = 2u;
    pen_wait = 4u;
    psg_trigger(0, pen_base_hz, 255u, 5u, 0u, 12u, 3u, PSG_WAVE_TRIANGLE, 4u, pen_pan, 5u, 0);
}

void psg_bark_whistle(int16_t world_x)
{
    /* Subtle crisp stereo-panned breath transient layered behind the PCM collie bark */
    psg_trigger(1, 520u, 255u, 10u, 0u, 15u, 1u, PSG_WAVE_NOISE, 1u, pan_from_x(world_x), 3u, 0);
}

void psg_wolf_rumble(int16_t world_x)
{
    /* Low menacing stereo-panned sawtooth rumble when a wolf prowls in */
    psg_trigger(2, 110u, 255u, 6u, 2u, 10u, 6u, PSG_WAVE_SAW, 7u, pan_from_x(world_x), 24u, -6);
}

void psg_crow_chirp(int16_t world_x)
{
    /* Stereo flutter sweep as a crow dives across the pasture */
    psg_trigger(3, 1240u, 160u, 8u, 0u, 14u, 3u, PSG_WAVE_SAW, 3u, pan_from_x(world_x), 10u, -90);
}

void psg_hiker_boop(int16_t world_x)
{
    /* Comedic rising whistle when the hiker gets startled */
    psg_trigger(3, 460u, 255u, 7u, 0u, 13u, 3u, PSG_WAVE_SINE, 4u, pan_from_x(world_x), 10u, 110);
}

void psg_clock_tick(void)
{
    /* Crisp high tick during final 15 seconds */
    psg_trigger(5, 1760u, 96u, 8u, 0u, 15u, 1u, PSG_WAVE_SQUARE, 1u, 0, 3u, 0);
}

void psg_meadow_bird(int16_t world_x, uint8_t variant)
{
    /* Delicate sunlit meadow birdsong chirps panned in stereo! */
    static const uint16_t b1[4] = {1976u, 2217u, 2489u, 1760u};
    static const uint16_t b2[4] = {2637u, 1976u, 2960u, 2349u};
    uint8_t v = (uint8_t)(variant & 3u);
    bird_pan = pan_from_x(world_x);
    bird_f2 = b2[v];
    bird_step = 1u;
    bird_wait = 6u;
    psg_trigger(6, b1[v], 255u, 10u, 0u, 14u, 2u, PSG_WAVE_SINE, 3u, bird_pan, 5u, 65);
}

void psg_win_chord(void)
{
    /* Warm celebratory stereo D-major triad chime across channels 4, 5, 7 */
    psg_trigger(4, 587u, 255u, 5u, 1u, 11u, 6u, PSG_WAVE_TRIANGLE, 8u, -40, 28u, 0);
    psg_trigger(5, 740u, 255u, 5u, 1u, 11u, 6u, PSG_WAVE_TRIANGLE, 8u,   0, 28u, 0);
    psg_trigger(7, 880u, 255u, 5u, 1u, 11u, 6u, PSG_WAVE_TRIANGLE, 8u,  40, 28u, 0);
}

void psg_update(void)
{
    for (uint8_t ch = 0; ch < PSG_CHANNELS; ch++) {
        if (voice_timer[ch] > 0u) {
            if (voice_dfreq[ch] != 0) {
                int32_t nf = (int32_t)voice_freq[ch] + voice_dfreq[ch];
                if (nf < 90) nf = 90;
                if (nf > 45000) nf = 45000;
                voice_freq[ch] = (uint16_t)nf;
                uint16_t base = (uint16_t)(XRAM_PSG + (uint16_t)ch * sizeof(psg_channel_t));
                xram0_write(base, &voice_freq[ch], 2);
            }
            if (--voice_timer[ch] == 0u)
                psg_release(ch);
        }
    }

    if (pen_step > 0u) {
        if (--pen_wait == 0u) {
            uint16_t hz = (pen_step == 2u) ? (uint16_t)((pen_base_hz * 5u) >> 2) : (uint16_t)((pen_base_hz * 3u) >> 1);
            psg_trigger(0, hz, 255u, 5u, 0u, 13u, 3u, PSG_WAVE_TRIANGLE, 5u, pen_pan, 6u, 0);
            pen_step--;
            pen_wait = 4u;
        }
    }

    if (bird_step > 0u) {
        if (--bird_wait == 0u) {
            psg_trigger(6, bird_f2, 255u, 10u, 0u, 14u, 2u, PSG_WAVE_SINE, 3u, bird_pan, 5u, -50);
            bird_step = 0u;
        }
    }
}

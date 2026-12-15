#ifndef SHEEPDOG_PSG_H
#define SHEEPDOG_PSG_H

#include <stdint.h>

void psg_init(void);
void psg_stop_all(void);
void psg_update(void);

/* Spatial stereo SFX & ambient meadow atmosphere on RP6502 8-ch PSG */
void psg_menu_tick(void);
void psg_pen_chime(uint8_t count, int16_t world_x);
void psg_bark_whistle(int16_t world_x);
void psg_wolf_rumble(int16_t world_x);
void psg_crow_chirp(int16_t world_x);
void psg_hiker_boop(int16_t world_x);
void psg_clock_tick(void);
void psg_meadow_bird(int16_t world_x, uint8_t variant);
void psg_win_chord(void);

#endif /* SHEEPDOG_PSG_H */

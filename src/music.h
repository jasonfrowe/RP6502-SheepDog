#ifndef SHEEPDOG_MUSIC_H
#define SHEEPDOG_MUSIC_H

#include <stdint.h>

#define MUS_NONE      0u
#define MUS_TITLE     1u
#define MUS_FIELD     2u
#define MUS_HILLS     3u
#define MUS_HIGHLANDS 4u
#define MUS_CHAOS     5u
#define MUS_WON       6u
#define MUS_OVER      7u

void music_init(void);
void music_play(uint8_t song_id);
void music_stop(void);
void music_set_mask(uint8_t voice_mask);
void music_update(void);
uint8_t music_current(void);

#endif /* SHEEPDOG_MUSIC_H */

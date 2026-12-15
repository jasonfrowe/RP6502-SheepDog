#ifndef SHEEPDOG_PCM_H
#define SHEEPDOG_PCM_H

#include <stdint.h>
#include "gen/pcm_ids.h"

void pcm_init(void);
void pcm_play(uint8_t clip_id, uint8_t priority);
void pcm_stop(void);
void pcm_update(void);

#endif /* SHEEPDOG_PCM_H */

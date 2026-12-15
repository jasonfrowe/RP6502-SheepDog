#ifndef SHEEPDOG_SAVE_H
#define SHEEPDOG_SAVE_H

#include <stdint.h>

#define SAVE_MAGIC0 'S'
#define SAVE_MAGIC1 'H'
#define SAVE_MAGIC2 'P'
#define SAVE_VER    1u
#define BEST_NONE   0xFFFFu

typedef struct {
    uint8_t magic[4];
    uint16_t best_secs[4]; /* Best completion time (seconds) per difficulty */
    uint8_t last_diff;
    uint8_t reserved;
} save_data_t;

extern save_data_t g_save;

void save_load(void);
void save_store(void);

#endif /* SHEEPDOG_SAVE_H */

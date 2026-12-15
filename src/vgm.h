#ifndef SHEEPDOG_VGM_H
#define SHEEPDOG_VGM_H

#include <stdbool.h>
#include <stdint.h>

#define VGM_BUFFER_SIZE 128

typedef struct {
    int fd;
    uint32_t data_offset;
    uint32_t loop_offset;
    bool has_loop;
    bool loop_enabled;
    bool reached_end;
    uint32_t wait_samples;
    uint8_t voice_mask; /* Bits 0..6 enable OPL2 channels 0..6 */
    uint16_t buffer_pos;
    uint16_t buffer_size;
    uint8_t buffer[VGM_BUFFER_SIZE];
} vgm_player_t;

bool vgm_open(vgm_player_t *player, const char *path);
bool vgm_restart(vgm_player_t *player);
void vgm_close(vgm_player_t *player);
void vgm_update(vgm_player_t *player, uint32_t sample_budget, bool *track_ended);

#endif /* SHEEPDOG_VGM_H */

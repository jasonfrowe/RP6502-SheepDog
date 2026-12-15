#include <fcntl.h>
#include <stdint.h>
#include <unistd.h>

#define PCM_DEFINE_TABLES
#include "pcm.h"

#define PCM_SEEK_SET 0
#define PCM_CHUNK    256u

static int pcm_fd = -1;
static int rom_fd = -1;
static uint16_t rem_bytes;
static uint8_t cur_pri;
static uint8_t pending_len;
static uint8_t pending_pos;
static uint8_t buf[PCM_CHUNK];

static void pcm_pump(void)
{
    if (pcm_fd < 0 || rom_fd < 0)
        return;

    if (pending_pos < pending_len) {
        uint8_t left = (uint8_t)(pending_len - pending_pos);
        int wrote = write(pcm_fd, &buf[pending_pos], left);
        if (wrote > 0)
            pending_pos = (uint8_t)(pending_pos + (uint8_t)wrote);
        if (pending_pos < pending_len)
            return;
        pending_pos = 0;
        pending_len = 0;
    }

    if (rem_bytes == 0u) {
        cur_pri = 0u;
        return;
    }

    uint16_t want = (rem_bytes > PCM_CHUNK) ? PCM_CHUNK : rem_bytes;
    int got = read(rom_fd, buf, want);
    if (got <= 0) {
        rem_bytes = 0u;
        cur_pri = 0u;
        return;
    }
    rem_bytes = (uint16_t)(rem_bytes - (uint16_t)got);

    int wrote = write(pcm_fd, buf, (uint16_t)got);
    if (wrote < 0)
        wrote = 0;
    if ((uint16_t)wrote < (uint16_t)got) {
        pending_pos = (uint8_t)wrote;
        pending_len = (uint8_t)got;
    }
    if (rem_bytes == 0u && pending_pos >= pending_len)
        cur_pri = 0u;
}

void pcm_init(void)
{
    pcm_fd = open("PCM:11025,8,1", O_WRONLY);
    rom_fd = open("ROM:pcm.bin", O_RDONLY);
    rem_bytes = 0u;
    cur_pri = 0u;
    pending_len = 0u;
    pending_pos = 0u;
}

void pcm_stop(void)
{
    rem_bytes = 0u;
    cur_pri = 0u;
    pending_len = 0u;
    pending_pos = 0u;
    if (pcm_fd >= 0)
        (void)lseek(pcm_fd, 0, PCM_SEEK_SET);
}

void pcm_play(uint8_t clip_id, uint8_t priority)
{
    if (pcm_fd < 0 || rom_fd < 0 || clip_id >= PCM_COUNT)
        return;
    if (cur_pri > 0u && priority < cur_pri)
        return;

    /* Flush ring buffer so high-priority bark/bleat/howl starts immediately */
    (void)lseek(pcm_fd, 0, PCM_SEEK_SET);
    if (lseek(rom_fd, (long)pcm_offsets[clip_id], PCM_SEEK_SET) < 0)
        return;

    rem_bytes = pcm_lengths[clip_id];
    cur_pri = priority;
    pending_len = 0u;
    pending_pos = 0u;

    /* Prime two chunks right away (~46ms headroom) */
    pcm_pump();
    pcm_pump();
}

void pcm_update(void)
{
    if (rem_bytes > 0u || pending_pos < pending_len)
        pcm_pump();
}

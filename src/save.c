#include <fcntl.h>
#include <string.h>
#include <unistd.h>
#include "save.h"

#define SAVE_PATH "SAVE:sheepdog.dat"

save_data_t g_save;

static void save_defaults(void)
{
    memset(&g_save, 0, sizeof(g_save));
    g_save.magic[0] = SAVE_MAGIC0;
    g_save.magic[1] = SAVE_MAGIC1;
    g_save.magic[2] = SAVE_MAGIC2;
    g_save.magic[3] = SAVE_VER;
    for (uint8_t i = 0; i < 4; i++)
        g_save.best_secs[i] = BEST_NONE;
    g_save.last_diff = 0u;
}

void save_load(void)
{
    save_defaults();
    int fd = open(SAVE_PATH, O_RDONLY);
    if (fd < 0)
        return;
    save_data_t tmp;
    int got = read(fd, &tmp, sizeof(tmp));
    close(fd);
    if (got == (int)sizeof(tmp) &&
        tmp.magic[0] == SAVE_MAGIC0 &&
        tmp.magic[1] == SAVE_MAGIC1 &&
        tmp.magic[2] == SAVE_MAGIC2 &&
        tmp.magic[3] == SAVE_VER) {
        g_save = tmp;
        if (g_save.last_diff >= 4u)
            g_save.last_diff = 0u;
    }
}

void save_store(void)
{
    int fd = open(SAVE_PATH, O_WRONLY | O_CREAT | O_TRUNC);
    if (fd < 0)
        return;
    (void)write(fd, &g_save, sizeof(g_save));
    close(fd);
}

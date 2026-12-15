#include <rp6502.h>
#include "opl.h"
#include "xram.h"

void opl_write(uint8_t reg, uint8_t val)
{
    xram0_poke8((uint16_t)(XRAM_OPL + reg), val);
}

void opl_init(void)
{
    for (uint16_t r = 0; r < 256; r++)
        opl_write((uint8_t)r, 0);
    opl_write(0x01, 0x20); /* Enable OPL2 waveform select */
}

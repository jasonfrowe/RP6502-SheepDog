#ifndef SHEEPDOG_OPL_H
#define SHEEPDOG_OPL_H

#include <stdint.h>

void opl_write(uint8_t reg, uint8_t val);
void opl_init(void);

#endif /* SHEEPDOG_OPL_H */

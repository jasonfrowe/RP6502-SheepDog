#ifndef SHEEPDOG_MATH_FIXED_H
#define SHEEPDOG_MATH_FIXED_H

#include <stdint.h>

extern const int16_t sin256_tbl[256];

static inline int16_t sin256(uint8_t a) { return sin256_tbl[a]; }
static inline int16_t cos256(uint8_t a) { return sin256_tbl[(uint8_t)(a + 64u)]; }

/* Overflow-safe 32-bit intermediate multiply for 16-bit llvm-mos targets */
static inline int16_t mul_cos256(uint8_t a, int16_t mag)
{
    return (int16_t)(((int32_t)cos256(a) * (int32_t)mag) >> 8);
}

static inline int16_t mul_sin256(uint8_t a, int16_t mag)
{
    return (int16_t)(((int32_t)sin256(a) * (int32_t)mag) >> 8);
}

uint8_t atan2_256(int16_t dy, int16_t dx);
uint16_t hypot16(int16_t dx, int16_t dy);

void rng_seed(uint32_t s);
uint32_t rng_next(void);
uint8_t rng_byte(void);
uint8_t rng_mod(uint8_t m);

#endif /* SHEEPDOG_MATH_FIXED_H */

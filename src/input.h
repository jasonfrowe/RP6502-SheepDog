#ifndef SHEEPDOG_INPUT_H
#define SHEEPDOG_INPUT_H

#include <stdint.h>

#define IN_UP      0x0001u
#define IN_DOWN    0x0002u
#define IN_LEFT    0x0004u
#define IN_RIGHT   0x0008u
#define IN_BARK    0x0010u /* Button 1 / Fire: Z, J, Space, Enter, Pad A */
#define IN_CROUCH  0x0020u /* Button 2 / Crouch: X, C, K, Shift, Pad B/X/Y */
#define IN_PAUSE   0x0040u /* Pause / Quit modal: P, Esc, Pad Start */
#define IN_RESTART 0x0080u /* Quick restart: R, Pad Select */
#define IN_YES     0x0100u /* Confirm Yes: Y */
#define IN_NO      0x0200u /* Confirm No: N */

extern uint16_t in_held;
extern uint16_t in_pressed;

void input_init(void);
void input_update(void);

#endif /* SHEEPDOG_INPUT_H */

#ifndef RUNTIME_LED_H
#define RUNTIME_LED_H

#include "runtime.h"

/** Reset battery hysteresis and maintenance progress tracking in foreground. */
void runtime_led_reset(void);

/** Select and apply patterns for the current mode. Call from foreground after
 * processing the mode and battery sample. now_ms is the wrapping HAL tick.
 */
void runtime_led_update(runtime_mode_t mode, uint32_t now_ms);

#endif

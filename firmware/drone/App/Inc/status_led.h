#ifndef STATUS_LED_H
#define STATUS_LED_H

#include <stdint.h>

typedef enum {
    STATUS_LED_WAITING,
    STATUS_LED_DISARMED,
    STATUS_LED_ARMED,
    STATUS_LED_MAINTENANCE,
    STATUS_LED_ESC_MAX,
} status_led_pattern_t;

typedef enum {
    INDICATOR_LED_OFF,
    INDICATOR_LED_RC_LOSS,
    INDICATOR_LED_IMU_FAULT,
    INDICATOR_LED_MOTOR_FAULT,
    INDICATOR_LED_OTHER_FAULT,
    INDICATOR_LED_MAINTENANCE_FAULT,
    INDICATOR_LED_LOW_BATTERY,
    INDICATOR_LED_CANCELLED,
    INDICATOR_LED_FACE_CAPTURED,
    INDICATOR_LED_COMPLETE,
} indicator_led_pattern_t;

/** Start a synchronized boot pulse on both LEDs after GPIO initialization.
 * @param now_ms Monotonic uptime in milliseconds, wrapping modulo 2^32.
 * Foreground, nonblocking.
 */
void status_led_startup(uint32_t now_ms);

/** Display persistent status on PE3 and a diagnostic or event on PE5.
 * @param status Persistent PE3 pattern.
 * @param indicator Persistent PE5 warning or fault, a one-shot event, or OFF.
 * Pass events once when they occur. OFF lets an active event finish.
 * @param now_ms Monotonic uptime in milliseconds, wrapping modulo 2^32.
 * Faults replace any active event and interrupt the boot pulse. Call regularly
 * from the same foreground context as startup. Nonblocking.
 */
void status_led_update(status_led_pattern_t status,
                       indicator_led_pattern_t indicator, uint32_t now_ms);

#endif

#ifndef APP_BATTERY_H
#define APP_BATTERY_H

#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint32_t sample_ms;
    uint16_t raw;
    uint16_t voltage_mv;
    uint16_t average_mv;
    uint8_t sample_count;
} app_battery_sample_t;

/** @brief Service battery acquisition after ADC initialization and calibration.
 * @param now_ms MCU uptime in milliseconds, wrapping modulo 2^32.
 * @return True when a new sample is available.
 * @note Call frequently from the foreground. Starts one conversion per 10 ms
 * without waiting for completion.
 */
bool app_battery_process(uint32_t now_ms);

/** @brief Copy the latest battery sample if it is recent enough to use.
 * @param now_ms MCU uptime in milliseconds, wrapping modulo 2^32.
 * @param[out] sample Non-NULL destination, unchanged when the result is false.
 * @return True if a sample was captured less than 100 ms ago.
 * @note Foreground only. The timestamp marks the conversion start.
 */
bool app_battery_get_sample(uint32_t now_ms, app_battery_sample_t *sample);

#endif

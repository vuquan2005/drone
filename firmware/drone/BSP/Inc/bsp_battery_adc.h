#ifndef BSP_BATTERY_ADC_H
#define BSP_BATTERY_ADC_H

#include <stdbool.h>
#include <stdint.h>

/** @brief Start one conversion on the initialized battery ADC.
 * @return True if the conversion started.
 * @note Foreground only. Complete or cancel a conversion before starting
 * another.
 */
bool bsp_battery_adc_start(void);

/** @brief Read one completed 12-bit conversion without waiting.
 * @param[out] raw Non-NULL pointer to the ADC code. Unchanged while pending.
 * @return True if a conversion completed and was read.
 * @note Foreground only. Call after a successful start.
 */
bool bsp_battery_adc_try_read(uint16_t *raw);

/** @brief Stop the battery ADC after a conversion timeout. Foreground only. */
void bsp_battery_adc_cancel(void);

#endif

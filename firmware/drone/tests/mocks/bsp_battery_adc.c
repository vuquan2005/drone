#include "bsp_battery_adc.h"

bool bsp_battery_adc_start(void) {
    /* These host fixtures have no battery ADC. */
    return false;
}

bool bsp_battery_adc_try_read(uint16_t *raw) {
    (void)raw;
    return false;
}

void bsp_battery_adc_cancel(void) {}

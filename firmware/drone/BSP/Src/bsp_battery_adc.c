#include "bsp_battery_adc.h"
#include "stm32f1xx_hal.h"

/* CubeMX initializes ADC1 before runtime starts. */
extern ADC_HandleTypeDef hadc1;

bool bsp_battery_adc_start(void) {
    return HAL_ADC_Start(&hadc1) == HAL_OK;
}

bool bsp_battery_adc_try_read(uint16_t *raw) {
    if (!__HAL_ADC_GET_FLAG(&hadc1, ADC_FLAG_EOC) ||
        HAL_ADC_PollForConversion(&hadc1, 0U) != HAL_OK) {
        return false;
    }
    *raw = (uint16_t)HAL_ADC_GetValue(&hadc1);
    return true;
}

void bsp_battery_adc_cancel(void) {
    (void)HAL_ADC_Stop(&hadc1);
}

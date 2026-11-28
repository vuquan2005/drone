#include "app_battery.h"
#include "bsp_battery_adc.h"

#define SAMPLE_PERIOD_MS 10U
#define CONVERSION_TIMEOUT_MS 2U
#define SAMPLE_MAX_AGE_MS 100U
#define FILTER_SAMPLES 10U
#define ADC_FULL_SCALE 4095U
/* Nominal 3.3 V reference and 33 kΩ / 10 kΩ divider: 3300 mV × 4.3. */
#define BATTERY_FULL_SCALE_MV 14190U

static uint32_t started_ms;
static uint32_t sum_raw;
static uint16_t history[FILTER_SAMPLES];
static app_battery_sample_t latest;
static uint8_t next;
static bool pending;

static void update_sample(uint16_t raw) {
    if (started_ms - latest.sample_ms >= SAMPLE_MAX_AGE_MS) {
        sum_raw = 0U;
        latest.sample_count = 0U;
        next = 0U;
    }
    if (latest.sample_count < FILTER_SAMPLES) {
        ++latest.sample_count;
    } else {
        sum_raw -= history[next];
    }
    history[next] = raw;
    sum_raw += raw;
    next = (next + 1U) % FILTER_SAMPLES;

    const uint32_t average_scale = ADC_FULL_SCALE * latest.sample_count;
    latest.sample_ms = started_ms;
    latest.raw = raw;
    latest.voltage_mv =
        (raw * BATTERY_FULL_SCALE_MV + ADC_FULL_SCALE / 2U) / ADC_FULL_SCALE;
    latest.average_mv =
        (sum_raw * BATTERY_FULL_SCALE_MV + average_scale / 2U) / average_scale;
}

bool app_battery_process(uint32_t now_ms) {
    if (pending) {
        uint16_t raw;
        if (bsp_battery_adc_try_read(&raw)) {
            pending = false;
            update_sample(raw);
            return true;
        }
        if (now_ms - started_ms >= CONVERSION_TIMEOUT_MS) {
            bsp_battery_adc_cancel();
            pending = false;
        }
    } else if (now_ms - started_ms >= SAMPLE_PERIOD_MS) {
        started_ms = now_ms;
        pending = bsp_battery_adc_start();
    }
    return false;
}

bool app_battery_get_sample(uint32_t now_ms, app_battery_sample_t *sample) {
    if (latest.sample_count == 0U ||
        now_ms - latest.sample_ms >= SAMPLE_MAX_AGE_MS) {
        return false;
    }
    *sample = latest;
    return true;
}

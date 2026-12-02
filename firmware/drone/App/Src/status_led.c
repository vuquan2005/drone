#include "status_led.h"
#include "bsp_status_led.h"

typedef struct {
    uint16_t on_ms;
    uint16_t gap_ms;
    uint16_t pause_ms;
    uint8_t pulses;
} blink_pattern_t;

static const blink_pattern_t status_patterns[] = {
    [STATUS_LED_WAITING] = {100U, 0U, 1900U, 1U},
    [STATUS_LED_DISARMED] = {500U, 0U, 500U, 1U},
    [STATUS_LED_MAINTENANCE] = {350U, 200U, 1200U, 2U},
    [STATUS_LED_ESC_MAX] = {100U, 0U, 100U, 1U},
};

static const blink_pattern_t indicator_patterns[] = {
    [INDICATOR_LED_RC_LOSS] = {120U, 120U, 1200U, 2U},
    [INDICATOR_LED_IMU_FAULT] = {120U, 120U, 1200U, 3U},
    [INDICATOR_LED_MOTOR_FAULT] = {120U, 120U, 1200U, 4U},
    [INDICATOR_LED_OTHER_FAULT] = {120U, 120U, 1200U, 5U},
    [INDICATOR_LED_MAINTENANCE_FAULT] = {120U, 120U, 1200U, 3U},
    [INDICATOR_LED_LOW_BATTERY] = {350U, 0U, 1200U, 1U},
    [INDICATOR_LED_CANCELLED] = {120U, 120U, 0U, 2U},
    [INDICATOR_LED_FACE_CAPTURED] = {180U, 0U, 0U, 1U},
    [INDICATOR_LED_COMPLETE] = {800U, 0U, 0U, 1U},
};

static enum { STARTUP_IDLE, STARTUP_PULSE, STARTUP_GAP } startup_phase;
static uint32_t startup_ms;
static bool status_active;
static bool status_on;
static uint32_t status_ms;
static status_led_pattern_t active_status;
static bool indicator_on;
static uint32_t indicator_ms;
static indicator_led_pattern_t active_indicator;

static void set_status(bool on) {
    if (on != status_on) {
        bsp_status_led_write(on);
        status_on = on;
    }
}

static void set_indicator(bool on) {
    if (on != indicator_on) {
        bsp_indicator_led_write(on);
        indicator_on = on;
    }
}

static bool blink_on(const blink_pattern_t *blink, uint32_t *start_ms,
                     uint32_t now_ms, bool *finished) {
    const uint32_t pulse_ms = (uint32_t)blink->on_ms + blink->gap_ms;
    const uint32_t group_ms = pulse_ms * blink->pulses - blink->gap_ms;
    uint32_t phase_ms = now_ms - *start_ms;
    *finished = false;
    if (blink->pause_ms != 0U) {
        phase_ms %= group_ms + blink->pause_ms;
        *start_ms = now_ms - phase_ms;
    } else if (phase_ms >= group_ms) {
        *finished = true;
        return false;
    }
    return phase_ms < group_ms && phase_ms % pulse_ms < blink->on_ms;
}

static bool is_fault(indicator_led_pattern_t pattern) {
    return pattern >= INDICATOR_LED_RC_LOSS &&
           pattern <= INDICATOR_LED_MAINTENANCE_FAULT;
}

static bool is_persistent(indicator_led_pattern_t pattern) {
    return is_fault(pattern) || pattern == INDICATOR_LED_LOW_BATTERY;
}

static void update_indicator(indicator_led_pattern_t indicator,
                             uint32_t now_ms) {
    if (indicator >= INDICATOR_LED_CANCELLED ||
        (indicator != active_indicator &&
         (is_persistent(indicator) || is_persistent(active_indicator)))) {
        active_indicator = indicator;
        indicator_ms = now_ms;
    }
    if (active_indicator == INDICATOR_LED_OFF) {
        if (startup_phase == STARTUP_IDLE) {
            set_indicator(false);
        }
        return;
    }

    bool finished;
    const bool on = blink_on(&indicator_patterns[active_indicator],
                             &indicator_ms, now_ms, &finished);
    if (startup_phase == STARTUP_IDLE) {
        set_indicator(on);
    }
    if (finished) {
        active_indicator = INDICATOR_LED_OFF;
    }
}

void status_led_startup(uint32_t now_ms) {
    startup_ms = now_ms;
    startup_phase = STARTUP_PULSE;
    status_active = false;
    active_indicator = INDICATOR_LED_OFF;
    set_status(true);
    set_indicator(true);
}

void status_led_update(status_led_pattern_t status,
                       indicator_led_pattern_t indicator, uint32_t now_ms) {
    if (is_fault(indicator)) {
        startup_phase = STARTUP_IDLE;
    }
    if (startup_phase == STARTUP_PULSE && now_ms - startup_ms >= 250U) {
        set_status(false);
        set_indicator(false);
        startup_phase = STARTUP_GAP;
        startup_ms = now_ms;
    }
    if (startup_phase == STARTUP_GAP && now_ms - startup_ms >= 150U) {
        startup_phase = STARTUP_IDLE;
    }
    update_indicator(indicator, now_ms);
    if (startup_phase != STARTUP_IDLE) {
        return;
    }

    if (!status_active || status != active_status) {
        status_active = true;
        active_status = status;
        status_ms = now_ms;
    }
    if (status == STATUS_LED_ARMED) {
        set_status(true);
        return;
    }

    bool finished;
    set_status(
        blink_on(&status_patterns[status], &status_ms, now_ms, &finished));
}

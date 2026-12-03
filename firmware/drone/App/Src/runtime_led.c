#include "runtime_led.h"
#include "app.h"
#include "app_battery.h"
#include "bsp_rtt.h"
#include "esc_calibration.h"
#include "flash_erase.h"
#include "imu_calibration.h"
#include "status_led.h"
#if DRONE_RTT
#include "flash_export.h"
#endif

#define BATTERY_WARNING_MV 10500U
#define BATTERY_WARNING_CLEAR_MV 10800U

static bool battery_low;
/* Only one maintenance mode can run per reset. */
static unsigned previous_maintenance_state;
static unsigned previous_imu_faces;

void runtime_led_reset(void) {
    battery_low = false;
    previous_maintenance_state = ~0U;
    previous_imu_faces = 0U;
}

static bool maintenance_state_changed(unsigned state) {
    const bool changed = state != previous_maintenance_state;
    previous_maintenance_state = state;
    return changed;
}

static indicator_led_pattern_t imu_calibration_indicator(void) {
    const imu_calibration_status_t status = imu_calibration_get_status();
    const bool changed = maintenance_state_changed(status.state);
    const bool new_face = (status.captured_faces & ~previous_imu_faces) != 0U;
    previous_imu_faces = status.captured_faces;

    switch (status.state) {
    case IMU_CALIBRATION_IDLE:
    case IMU_CALIBRATION_GYRO:
        return INDICATOR_LED_OFF;
    case IMU_CALIBRATION_ACCEL:
        return new_face ? INDICATOR_LED_FACE_CAPTURED : INDICATOR_LED_OFF;
    case IMU_CALIBRATION_DONE:
        return changed ? INDICATOR_LED_COMPLETE : INDICATOR_LED_OFF;
    case IMU_CALIBRATION_CANCELLED:
        return changed ? INDICATOR_LED_CANCELLED : INDICATOR_LED_OFF;
    case IMU_CALIBRATION_INIT_FAILED:
    case IMU_CALIBRATION_READ_FAILED:
    case IMU_CALIBRATION_TIMEOUT:
    case IMU_CALIBRATION_INVALID_ACCEL:
    case IMU_CALIBRATION_SAVE_FAILED:
        return INDICATOR_LED_MAINTENANCE_FAULT;
    }
    return INDICATOR_LED_MAINTENANCE_FAULT;
}

static indicator_led_pattern_t
maintenance_indicator(runtime_mode_t mode, status_led_pattern_t *pattern) {
    *pattern = STATUS_LED_MAINTENANCE;
    switch (mode) {
    case RUNTIME_IMU_CALIB:
        return imu_calibration_indicator();
    case RUNTIME_ESC_CALIB: {
        const esc_calibration_state_t state = esc_calibration_get_state();
        const bool changed = maintenance_state_changed(state);
        if (state == ESC_CALIBRATION_MAX) {
            *pattern = STATUS_LED_ESC_MAX;
        } else if (state == ESC_CALIBRATION_DONE && changed) {
            return INDICATOR_LED_COMPLETE;
        } else if (state == ESC_CALIBRATION_PWM_ERROR) {
            return INDICATOR_LED_MAINTENANCE_FAULT;
        } else if (state == ESC_CALIBRATION_ABORT_MIN) {
            if (esc_calibration_get_reason() != ESC_CALIBRATION_CANCELLED) {
                return INDICATOR_LED_MAINTENANCE_FAULT;
            }
            return changed ? INDICATOR_LED_CANCELLED : INDICATOR_LED_OFF;
        }
        break;
    }
    case RUNTIME_FLASH_ERASE: {
        const flash_erase_state_t state = flash_erase_get_state();
        const bool changed = maintenance_state_changed(state);
        if (state == FLASH_ERASE_ERROR) {
            return INDICATOR_LED_MAINTENANCE_FAULT;
        }
        if (state == FLASH_ERASE_DONE && changed) {
            return INDICATOR_LED_COMPLETE;
        }
        break;
    }
#if DRONE_RTT
    case RUNTIME_FLASH_EXPORT: {
        const flash_export_state_t state = flash_export_get_state();
        const bool changed = maintenance_state_changed(state);
        if (state == FLASH_EXPORT_ERROR || state == FLASH_EXPORT_ERASE_ERROR) {
            return INDICATOR_LED_MAINTENANCE_FAULT;
        }
        if ((state == FLASH_EXPORT_DONE || state == FLASH_EXPORT_ERASE_DONE) &&
            changed) {
            return INDICATOR_LED_COMPLETE;
        }
        break;
    }
#endif
    default:
        break;
    }
    return INDICATOR_LED_OFF;
}

static indicator_led_pattern_t battery_indicator(uint32_t now_ms) {
    app_battery_sample_t sample;
    if (!app_battery_get_sample(now_ms, &sample)) {
        battery_low = false;
    } else if (battery_low) {
        battery_low = sample.average_mv < BATTERY_WARNING_CLEAR_MV;
    } else {
        battery_low = sample.average_mv <= BATTERY_WARNING_MV;
    }
    return battery_low ? INDICATOR_LED_LOW_BATTERY : INDICATOR_LED_OFF;
}

static indicator_led_pattern_t
select_led_patterns(runtime_mode_t mode, status_led_pattern_t *pattern,
                    uint32_t now_ms) {
    if (mode == RUNTIME_BOOT_SELECT) {
        *pattern = STATUS_LED_WAITING;
        return battery_indicator(now_ms);
    }
    if (mode != RUNTIME_FLIGHT) {
        return maintenance_indicator(mode, pattern);
    }

    *pattern = STATUS_LED_DISARMED;
    app_status_t status;
    if (!app_get_status(&status))
        return INDICATOR_LED_OTHER_FAULT;
    if (!status.motor_ready || status.safety_reason == APP_SAFETY_PWM)
        return INDICATOR_LED_MOTOR_FAULT;
    if (!status.imu_initialized || status.safety_reason == APP_SAFETY_IMU ||
        (status.arm_state == APP_FAILSAFE && !status.imu_ready))
        return INDICATOR_LED_IMU_FAULT;
    if (status.arm_state == APP_FAILSAFE) {
        return status.safety_reason == APP_SAFETY_RC
                   ? INDICATOR_LED_RC_LOSS
                   : INDICATOR_LED_OTHER_FAULT;
    }
    if (status.arm_state == APP_ARMED) {
        *pattern = STATUS_LED_ARMED;
    }
    return battery_indicator(now_ms);
}

void runtime_led_update(runtime_mode_t mode, uint32_t now_ms) {
    status_led_pattern_t pattern;
    const indicator_led_pattern_t indicator =
        select_led_patterns(mode, &pattern, now_ms);
    status_led_update(pattern, indicator, now_ms);
}

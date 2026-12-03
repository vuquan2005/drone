#include "runtime.h"
#include "accel_calibration.h"
#include "app.h"
#include "app_battery.h"
#include "app_log.h"
#include "app_receiver.h"
#include "app_telemetry.h"
#include "bsp_motor_pwm.h"
#include "esc_calibration.h"
#include "flash_erase.h"
#include "imu_calibration.h"
#include "main.h"
#include "status_led.h"
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
#include "flash_export.h"
#endif
#include <stddef.h>

#define FLIGHT_CONFIRM_MS 500U
#define CRSF_STATUS_PERIOD_MS 500U
#define CRSF_ATTITUDE_PERIOD_MS 500U
#define CRSF_BATTERY_PERIOD_MS 500U
#define CRSF_TX_GUARD_MS 2U
#define BATTERY_WARNING_MV 10500U
#define BATTERY_WARNING_CLEAR_MV 10800U

static runtime_mode_t mode;
static bool battery_low;
static bool flight_pending;
static uint32_t flight_first_frame_ms;
static app_command_telemetry_mode_t flight_telemetry_mode;
static app_command_t command;
static app_receiver_sample_t receiver_sample;
static uint32_t receiver_sequence;
static uint32_t last_crsf_status_ms;
static uint32_t last_crsf_attitude_ms;
static uint32_t last_crsf_battery_ms;
/* Only one maintenance mode can run per reset. */
static unsigned previous_maintenance_state;
static unsigned previous_imu_faces;
#if APP_TELEMETRY_ENABLED
static uint32_t last_receiver_ms;
#endif
#if APP_TELEMETRY_RTT_ENABLED
static uint32_t last_config_poll_ms;
#endif

void runtime_init(void) {
    mode = RUNTIME_BOOT_SELECT;
    battery_low = false;
    flight_pending = false;
    command = (app_command_t){0};
    receiver_sample = (app_receiver_sample_t){0};
    receiver_sequence = 0U;
    previous_maintenance_state = ~0U;
    previous_imu_faces = 0U;
    /* Establish safe outputs only; the selected mode owns PWM startup. */
    bsp_motor_pwm_stop();
    bsp_rtt_init();
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
    flash_export_init();
#endif
    app_telemetry_init();
    app_log_init(HAL_GetTick);
    app_receiver_init();
    last_crsf_status_ms = HAL_GetTick();
    last_crsf_attitude_ms = last_crsf_status_ms;
    last_crsf_battery_ms = last_crsf_status_ms;
#if APP_TELEMETRY_ENABLED
    last_receiver_ms = last_crsf_status_ms;
#endif
#if APP_TELEMETRY_RTT_ENABLED
    last_config_poll_ms = last_crsf_status_ms;
#endif
    APP_LOG_INFO("runtime", "boot_select state=waiting_for_rc");
}

bool runtime_mode_supported(void) {
    return mode == RUNTIME_FLIGHT || mode == RUNTIME_ESC_CALIB ||
           mode == RUNTIME_IMU_CALIB || mode == RUNTIME_FLASH_ERASE ||
           mode == RUNTIME_FLASH_EXPORT;
}

runtime_mode_t runtime_get_mode(void) {
    return mode;
}

bool runtime_get_command(app_command_t *out) {
    if (out == NULL) {
        return false;
    }
    *out = command;
    return true;
}

static runtime_mode_t select_mode(void) {
#if DRONE_DEBUG_FORCE_FLIGHT
    // return RUNTIME_FLIGHT; // For debugging, force flight mode without RC
#endif
    if (!command.valid) {
        return RUNTIME_BOOT_SELECT;
    }
    if (command.esc_calibration_requested &&
        command.telemetry_mode == APP_COMMAND_TELEMETRY_STREAM) {
        return RUNTIME_FLASH_ERASE;
    }
    if (command.imu_calibration_requested) {
        return RUNTIME_IMU_CALIB;
    }
    if (command.esc_calibration_requested) {
        return RUNTIME_ESC_CALIB;
    }
    if (command.telemetry_mode == APP_COMMAND_TELEMETRY_STREAM) {
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
        return RUNTIME_FLASH_EXPORT;
#else
        return RUNTIME_BOOT_SELECT;
#endif
    }
    return RUNTIME_FLIGHT;
}

static const char *crsf_flight_status_label(void) {
    app_status_t status;
    (void)app_get_status(&status);
    switch (status.arm_state) {
    case APP_DISARMED:
        return status.safety_reason == APP_SAFETY_IDLE_TIMEOUT ? "IDLE TIMEOUT"
                                                               : "DISARMED";
    case APP_ARMED:
        return "ARMED";
    case APP_FAILSAFE:
        switch (status.safety_reason) {
        case APP_SAFETY_IMU:
            return status.imu_initialized ? "FS IMU" : "IMU INIT";
        case APP_SAFETY_RC:
            return "FS RC";
        case APP_SAFETY_PWM:
            return "FS PWM";
        case APP_SAFETY_CONTROL:
            return "FS CTRL";
        default:
            return "FAILSAFE";
        }
    }
    return "FAILSAFE";
}

static const char *crsf_imu_calibration_label(char *progress) {
    const imu_calibration_status_t status = imu_calibration_get_status();
    switch (status.state) {
    case IMU_CALIBRATION_IDLE:
        return "IMU CAL";
    case IMU_CALIBRATION_GYRO:
        return "IMU GYRO";
    case IMU_CALIBRATION_ACCEL: {
        unsigned count = 0U;
        unsigned next_face = ACCEL_CAL_NO_FACE;
        for (unsigned face = 0U; face < ACCEL_CAL_NO_FACE; face++) {
            if ((status.captured_faces & (1U << face)) != 0U) {
                count++;
            } else if (next_face == ACCEL_CAL_NO_FACE) {
                next_face = face;
            }
        }
        if (next_face == ACCEL_CAL_NO_FACE)
            return "ACC 6/6";
        /* The face enum lists the positive and negative faces of each axis. */
        progress[0] = "XYZ"[next_face / 2U];
        progress[1] = next_face % 2U == 0U ? '+' : '-';
        progress[3] = (char)('0' + count);
        return progress;
    }
    case IMU_CALIBRATION_DONE:
        return "IMU DONE";
    case IMU_CALIBRATION_RC_LOST:
        return "IMU RC";
    case IMU_CALIBRATION_CANCELLED:
        return "IMU STOP";
    case IMU_CALIBRATION_INIT_FAILED:
        return "IMU INIT";
    case IMU_CALIBRATION_READ_FAILED:
        return "IMU READ";
    case IMU_CALIBRATION_TIMEOUT:
        return "IMU TIME";
    case IMU_CALIBRATION_INVALID_ACCEL:
        return "ACC ERR";
    case IMU_CALIBRATION_SAVE_FAILED:
        return "SAVE ERR";
    }
    return NULL;
}

static const char *crsf_status_label(char *imu_progress) {
    switch (mode) {
    case RUNTIME_BOOT_SELECT:
        if (flight_pending)
            return "WAIT FLIGHT";
        return command.valid ? "WAIT SD" : "WAIT RC";
    case RUNTIME_FLASH_EXPORT:
        return "EXPORT";
    case RUNTIME_FLIGHT:
        return crsf_flight_status_label();
    case RUNTIME_ESC_CALIB:
        switch (esc_calibration_get_state()) {
        case ESC_CALIBRATION_IDLE:
        case ESC_CALIBRATION_READY:
            return "ESC READY";
        case ESC_CALIBRATION_MAX:
            return "ESC MAX";
        case ESC_CALIBRATION_MIN:
            return "ESC MIN";
        case ESC_CALIBRATION_DONE:
            return "ESC DONE";
        case ESC_CALIBRATION_ABORT_MIN:
            return "ESC ABORT";
        case ESC_CALIBRATION_PWM_ERROR:
            return "ESC PWM ERR";
        }
        break;
    case RUNTIME_FLASH_ERASE:
        switch (flash_erase_get_state()) {
        case FLASH_ERASE_WAIT:
            return "ERASE WAIT";
        case FLASH_ERASE_BUSY:
            return "ERASING";
        case FLASH_ERASE_DONE:
            return "ERASE DONE";
        case FLASH_ERASE_ERROR:
            return "ERASE ERR";
        }
        break;
    case RUNTIME_IMU_CALIB:
        return crsf_imu_calibration_label(imu_progress);
    }
    return NULL;
}

static void process_crsf_telemetry(uint32_t now_ms) {
    const uint32_t status_age_ms = now_ms - last_crsf_status_ms;
    if (status_age_ms >= CRSF_STATUS_PERIOD_MS) {
        last_crsf_status_ms = now_ms;
        char imu_progress[] = "X+ 0/6";
        (void)app_receiver_send_flight_mode(crsf_status_label(imu_progress));
        return;
    }

    /* Leave the interrupt-driven UART free around Flight Mode frames. */
    if (status_age_ms < CRSF_TX_GUARD_MS ||
        status_age_ms > CRSF_STATUS_PERIOD_MS - CRSF_TX_GUARD_MS)
        return;

    if (mode == RUNTIME_FLIGHT &&
        now_ms - last_crsf_attitude_ms >= CRSF_ATTITUDE_PERIOD_MS) {
        last_crsf_attitude_ms = now_ms;
        float body_to_ned[4];
        if (app_get_attitude(body_to_ned))
            (void)app_receiver_send_attitude(body_to_ned);
        return;
    }

    if (now_ms - last_crsf_battery_ms >= CRSF_BATTERY_PERIOD_MS &&
        now_ms - last_crsf_attitude_ms >= CRSF_TX_GUARD_MS) {
        last_crsf_battery_ms = now_ms;
        app_battery_sample_t battery;
        if (app_battery_get_sample(now_ms, &battery))
            (void)app_receiver_send_battery_voltage(battery.average_mv);
    }
}

#if APP_TELEMETRY_RTT_ENABLED
static void process_config_requests(uint32_t now_ms) {
    if (mode == RUNTIME_BOOT_SELECT || now_ms - last_config_poll_ms < 20U)
        return;
    last_config_poll_ms = now_ms;
    uint32_t id;
    if (!app_telemetry_poll_config_request(&id))
        return;
    app_config_t config = {0};
    switch (mode) {
    case RUNTIME_FLIGHT:
        config = app_get_config();
        break;
    case RUNTIME_IMU_CALIB:
        config = imu_calibration_get_config();
        break;
    case RUNTIME_ESC_CALIB:
        config.mode = APP_CONFIG_ESC_CALIB;
        break;
    case RUNTIME_BOOT_SELECT:
    case RUNTIME_FLASH_ERASE:
    case RUNTIME_FLASH_EXPORT:
        return;
    }
    (void)app_telemetry_write_config(id, &config);
}
#endif

static void process_mode(void) {
    const uint32_t previous_frame_ms = command.last_frame_ms;
    const bool receiver_updated =
        app_receiver_update_sample(&receiver_sample, &receiver_sequence);
    if (receiver_updated) {
        (void)app_command_decode(&receiver_sample, &command);
    }
#if DRONE_FLASH_RECORD
    if (mode == RUNTIME_FLIGHT) {
        const bool requested =
            command.telemetry_mode == APP_COMMAND_TELEMETRY_RECORD;
        if (command.valid && !requested)
            app_telemetry_flush_recording_imu();
        app_flash_recorder_update(command.valid, requested, HAL_GetTick());
    }
#endif
    if (mode == RUNTIME_BOOT_SELECT) {
        const runtime_mode_t requested = select_mode();
        if (requested == RUNTIME_FLIGHT) {
            if (receiver_updated) {
                const uint32_t frame_ms = command.last_frame_ms;
                /* RX timestamps keep queued frames from aging into a
                 * confirmation. */
                if (!flight_pending ||
                    frame_ms - previous_frame_ms >= APP_RECEIVER_TIMEOUT_MS ||
                    command.telemetry_mode != flight_telemetry_mode) {
                    flight_pending = true;
                    flight_first_frame_ms = frame_ms;
                    flight_telemetry_mode = command.telemetry_mode;
                } else if (frame_ms - flight_first_frame_ms >=
                           FLIGHT_CONFIRM_MS) {
                    mode = RUNTIME_FLIGHT;
                }
            }
        } else {
            flight_pending = false;
            mode = requested;
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
            if (mode == RUNTIME_BOOT_SELECT && flash_export_poll_boot_request())
                mode = RUNTIME_FLASH_EXPORT;
#endif
        }
#if APP_LOG_ENABLED(APP_LOG_LEVEL_INFO)
        static const char *const mode_names[] = {
            [RUNTIME_FLIGHT] = "flight",
            [RUNTIME_ESC_CALIB] = "esc_calib",
            [RUNTIME_IMU_CALIB] = "imu_calib",
            [RUNTIME_FLASH_ERASE] = "flash_erase",
            [RUNTIME_FLASH_EXPORT] = "flash_export",
        };
        if (mode != RUNTIME_BOOT_SELECT)
            APP_LOG_INFO("runtime", "selected mode=%s", mode_names[mode]);
#endif
        if (mode == RUNTIME_FLIGHT) {
            /* Initialization can block; poll fresh RC before dispatch. */
            app_init();
#if DRONE_FLASH_RECORD
            app_flash_recorder_init(HAL_GetTick());
#endif
            return;
        }
        if (mode == RUNTIME_ESC_CALIB) {
            esc_calibration_init();
            return;
        }
        if (mode == RUNTIME_FLASH_ERASE) {
            flash_erase_rc_init();
            return;
        }
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
        if (mode == RUNTIME_FLASH_EXPORT)
            return;
#endif
        if (mode == RUNTIME_IMU_CALIB) {
            imu_calibration_init();
            /* The sensor init can outlast the RC snapshot. Require a frame
             * decoded by a later poll before qualifying calibration. */
            command = (app_command_t){0};
            return;
        }
    }
#if APP_TELEMETRY_ENABLED
    const uint32_t now = HAL_GetTick();
    if (mode != RUNTIME_FLASH_EXPORT &&
        (uint32_t)(now - last_receiver_ms) >= 50U) {
        last_receiver_ms = now;
        (void)app_telemetry_write_receiver(&receiver_sample, now);
    }
#endif
    switch (mode) {
    case RUNTIME_FLIGHT:
        app_process(&command);
        break;
    case RUNTIME_ESC_CALIB:
        esc_calibration_process(&command);
        break;
    case RUNTIME_IMU_CALIB:
        imu_calibration_process(&command);
        break;
    case RUNTIME_FLASH_ERASE:
        flash_erase_rc_process(&command, HAL_GetTick());
        break;
    case RUNTIME_FLASH_EXPORT:
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
        flash_export_process(HAL_GetTick());
        process_crsf_telemetry(HAL_GetTick());
#endif
        return;
    case RUNTIME_BOOT_SELECT:
        break;
    }
    app_telemetry_process_imu();
#if DRONE_FLASH_RECORD
    if (mode == RUNTIME_FLIGHT)
        app_flash_recorder_process(HAL_GetTick(), app_get_config);
#endif
#if APP_TELEMETRY_RTT_ENABLED
    process_config_requests(now);
#endif
    process_crsf_telemetry(HAL_GetTick());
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
    case IMU_CALIBRATION_RC_LOST:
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
maintenance_indicator(status_led_pattern_t *pattern) {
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
#if defined(DRONE_RUNTIME_FLASH_EXPORT)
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
select_led_patterns(status_led_pattern_t *pattern, uint32_t now_ms) {
    if (mode == RUNTIME_BOOT_SELECT) {
        *pattern = STATUS_LED_WAITING;
        return battery_indicator(now_ms);
    }
    if (mode != RUNTIME_FLIGHT) {
        return maintenance_indicator(pattern);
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

void runtime_process(void) {
    process_mode();
    const uint32_t now_ms = HAL_GetTick();
#if APP_TELEMETRY_ENABLED
    app_battery_sample_t sample;
    if (app_battery_process(now_ms) && mode != RUNTIME_FLASH_EXPORT &&
        app_battery_get_sample(now_ms, &sample))
        (void)app_telemetry_write_battery(&sample);
#else
    (void)app_battery_process(now_ms);
#endif
    status_led_pattern_t pattern;
    const indicator_led_pattern_t indicator =
        select_led_patterns(&pattern, now_ms);
    status_led_update(pattern, indicator, now_ms);
}

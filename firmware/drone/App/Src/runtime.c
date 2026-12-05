#include "runtime.h"
#include "app.h"
#include "app_battery.h"
#include "app_flash_recorder.h"
#if DRONE_FLASH_RECORD
#include "app_flash_journal.h"
#endif
#include "app_log.h"
#include "app_receiver.h"
#include "app_telemetry.h"
#include "bsp_motor_pwm.h"
#include "esc_calibration.h"
#include "flash_erase.h"
#include "imu_calibration.h"
#include "main.h"
#include "runtime_crsf_status.h"
#include "runtime_led.h"
#if DRONE_RTT
#include "flash_export.h"
#endif
#include <stddef.h>

#define BOOT_MODE_CONFIRM_MS 500U
#define CRSF_STATUS_PERIOD_MS 500U
#define CRSF_ATTITUDE_PERIOD_MS 500U
#define CRSF_BATTERY_PERIOD_MS 500U
#define CRSF_TX_GUARD_MS 2U

static runtime_mode_t mode;
typedef struct {
    runtime_mode_t candidate;
    app_command_switch_t maintenance_sc;
    uint32_t first_frame_ms;
    app_command_telemetry_mode_t telemetry_mode;
} boot_confirmation_t;

static boot_confirmation_t boot_confirmation;
static app_command_t command;
static app_receiver_sample_t receiver_sample;
static uint32_t receiver_sequence;
static uint32_t last_crsf_status_ms;
static uint32_t last_crsf_attitude_ms;
static uint32_t last_crsf_battery_ms;
#if APP_TELEMETRY_ENABLED
static uint32_t last_receiver_ms;
#endif
#if APP_TELEMETRY_RTT_ENABLED
static uint32_t last_config_poll_ms;
#endif

void runtime_init(void) {
    mode = RUNTIME_BOOT_SELECT;
    boot_confirmation = (boot_confirmation_t){0};
    command = (app_command_t){0};
    receiver_sample = (app_receiver_sample_t){0};
    receiver_sequence = 0U;
    runtime_led_reset();
    /* Establish safe outputs only; the selected mode owns PWM startup. */
    bsp_motor_pwm_stop();
    bsp_rtt_init();
#if DRONE_RTT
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
    if (!command.valid) {
        return RUNTIME_BOOT_SELECT;
    }
    if (command.maintenance_switch_high &&
        command.telemetry_mode == APP_COMMAND_TELEMETRY_STREAM) {
        return RUNTIME_FLASH_ERASE;
    }
    if (command.maintenance_switch_high) {
        return command.flight_mode_switch == APP_COMMAND_SWITCH_MIDDLE
                   ? RUNTIME_IMU_CALIB
                   : RUNTIME_ESC_CALIB;
    }
    if (command.telemetry_mode == APP_COMMAND_TELEMETRY_STREAM) {
#if DRONE_RTT
        return RUNTIME_FLASH_EXPORT;
#else
        return RUNTIME_BOOT_SELECT;
#endif
    }
    return RUNTIME_FLIGHT;
}

static void process_crsf_telemetry(uint32_t now_ms) {
    const uint32_t status_age_ms = now_ms - last_crsf_status_ms;
    if (status_age_ms >= CRSF_STATUS_PERIOD_MS) {
        last_crsf_status_ms = now_ms;
        char imu_progress[RUNTIME_CRSF_PROGRESS_SIZE];
        (void)app_receiver_send_flight_mode(runtime_crsf_status_label(
            mode, boot_confirmation.candidate != RUNTIME_BOOT_SELECT,
            command.valid, imu_progress));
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
        if (app_battery_get_sample(now_ms, &battery)) {
            uint32_t capacity = 0U;
#if DRONE_FLASH_RECORD
            // Temporarily publish flash usage percent through Capa.
            if (mode == RUNTIME_FLIGHT)
                capacity = app_flash_journal_used_percent();
#endif
            (void)app_receiver_send_battery_voltage(battery.average_mv,
                                                    capacity);
        }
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

static bool update_receiver(void) {
    const bool updated =
        app_receiver_update_sample(&receiver_sample, &receiver_sequence);
    if (updated)
        (void)app_command_decode(&receiver_sample, &command);
    return updated;
}

static runtime_mode_t select_boot_mode(bool receiver_updated,
                                       uint32_t previous_frame_ms) {
    const runtime_mode_t requested = select_mode();
    if (requested == RUNTIME_BOOT_SELECT) {
        boot_confirmation.candidate = RUNTIME_BOOT_SELECT;
#if DRONE_RTT
        if (flash_export_poll_boot_request())
            return RUNTIME_FLASH_EXPORT;
#endif
        return requested;
    }
    if (!receiver_updated)
        return RUNTIME_BOOT_SELECT;

    /* Use RX timestamps so queued frames cannot age into confirmation. */
    const uint32_t frame_ms = command.last_frame_ms;
    const app_command_switch_t maintenance_sc = command.maintenance_switch_high
                                                    ? command.flight_mode_switch
                                                    : APP_COMMAND_SWITCH_LOW;
    if (requested != boot_confirmation.candidate ||
        maintenance_sc != boot_confirmation.maintenance_sc ||
        frame_ms - previous_frame_ms >= APP_RECEIVER_TIMEOUT_MS ||
        command.telemetry_mode != boot_confirmation.telemetry_mode) {
        boot_confirmation = (boot_confirmation_t){
            .candidate = requested,
            .maintenance_sc = maintenance_sc,
            .first_frame_ms = frame_ms,
            .telemetry_mode = command.telemetry_mode,
        };
    }
    return frame_ms - boot_confirmation.first_frame_ms >= BOOT_MODE_CONFIRM_MS
               ? requested
               : RUNTIME_BOOT_SELECT;
}

static void enter_mode(runtime_mode_t selected) {
    mode = selected;
#if APP_LOG_ENABLED(APP_LOG_LEVEL_INFO)
    static const char *const mode_names[] = {
        [RUNTIME_FLIGHT] = "flight",
        [RUNTIME_ESC_CALIB] = "esc_calib",
        [RUNTIME_IMU_CALIB] = "imu_calib",
        [RUNTIME_FLASH_ERASE] = "flash_erase",
        [RUNTIME_FLASH_EXPORT] = "flash_export",
    };
    APP_LOG_INFO("runtime", "selected mode=%s", mode_names[mode]);
#endif
    switch (mode) {
    case RUNTIME_FLIGHT:
        app_init();
        app_flash_recorder_init(HAL_GetTick());
        break;
    case RUNTIME_ESC_CALIB:
        esc_calibration_init();
        break;
    case RUNTIME_IMU_CALIB:
        imu_calibration_init();
        /* Use only RC decoded after sensor initialization to cancel. */
        command = (app_command_t){0};
        break;
    case RUNTIME_FLASH_ERASE:
        flash_erase_rc_init();
        break;
    case RUNTIME_BOOT_SELECT:
    case RUNTIME_FLASH_EXPORT:
        break;
    }
}

static void update_recording_request(void) {
    const bool requested =
        command.telemetry_mode == APP_COMMAND_TELEMETRY_RECORD;
    if (command.valid && !requested)
        app_telemetry_flush_recording_imu();
    app_flash_recorder_update(command.valid, requested, HAL_GetTick());
}

static void process_mode(void) {
    if (mode == RUNTIME_FLIGHT)
        update_recording_request();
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
#if DRONE_RTT
        flash_export_process(HAL_GetTick());
        process_crsf_telemetry(HAL_GetTick());
#endif
        return;
    case RUNTIME_BOOT_SELECT:
        break;
    }
    app_telemetry_process_imu();
    if (mode == RUNTIME_FLIGHT)
        app_flash_recorder_process(HAL_GetTick(), app_get_config);
#if APP_TELEMETRY_RTT_ENABLED
    process_config_requests(now);
#endif
    process_crsf_telemetry(HAL_GetTick());
}

void runtime_process(void) {
    const uint32_t previous_frame_ms = command.last_frame_ms;
    const bool receiver_updated = update_receiver();
    const runtime_mode_t selected =
        mode == RUNTIME_BOOT_SELECT
            ? select_boot_mode(receiver_updated, previous_frame_ms)
            : mode;
    /* Initialization can block. Dispatch on the next poll with fresh RC. */
    if (selected != mode)
        enter_mode(selected);
    else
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
    runtime_led_update(mode, now_ms);
}

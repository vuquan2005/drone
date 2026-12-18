#include "app.h"
#include "app_imu.h"
#include "app_log.h"
#include "app_motor.h"
#include "app_rate.h"
#include "app_safety.h"
#include "app_telemetry.h"
#include "bsp_board.h"
#include "bsp_time.h"
#include "flight_control.h"
#include "imu_calibration_store.h"
#include "main.h"
#include <stddef.h>

#define IMU_TIMEOUT_US 20000U
#define RATE_GYRO_LPF_HZ 50U
#define MAHONY_ACCEL_LPF_HZ 30U
#define MAHONY_HZ 200U
#define ATTITUDE_CONTROL_HZ 100U
#define MAHONY_KP_PER_S 0.25f
#define MAHONY_RECOVERY_KP_PER_S 2.5f
#define MAHONY_RECOVERY_GYRO_LIMIT_RADPS 0.2617994f /* 15 deg/s */
#define MAHONY_RECOVERY_QUIET_US 250000U
#define MAHONY_KI_PER_S2 0.0f
#define ATTITUDE_KP_PER_S 4.14f
#define ATTITUDE_MAX_ANGLE_RAD (20.0f * 0.01745329252f)
#define GRAVITY_MIN_MPS2 (0.9f * 9.80665f)
#define GRAVITY_MAX_MPS2 (1.1f * 9.80665f)
#define RATE_INTEGRAL_LIMIT 0.15f
#define RATE_D_FILTER_TAU_S 0.010f
#define RATE_OUTPUT_LIMIT 1.0f
#define RATE_ROLL_MAX_RADPS 1.512f
#define RATE_PITCH_MAX_RADPS 1.512f
#define RATE_YAW_MAX_RADPS 1.512f
#define RATE_HZ 400U
#define RATE_PERIOD_US (1000000U / RATE_HZ)

_Static_assert(BSP_IMU_ODR_HZ % RATE_HZ == 0U && 1000000U % RATE_HZ == 0U,
               "Rate updates require whole IMU samples and microseconds");

_Static_assert(RATE_GYRO_LPF_HZ <= UINT8_MAX &&
                   MAHONY_ACCEL_LPF_HZ <= UINT8_MAX,
               "CONFIG stores LPF cutoffs in whole Hz");
_Static_assert(MAHONY_RECOVERY_QUIET_US % 1000U == 0U &&
                   MAHONY_RECOVERY_QUIET_US / 1000U <= UINT16_MAX,
               "CONFIG stores Mahony quiet time in whole ms");
_Static_assert(BSP_IMU_ODR_HZ >= MAHONY_HZ && BSP_IMU_ODR_HZ % MAHONY_HZ == 0U,
               "Mahony updates require an integer IMU decimation factor");
_Static_assert(MAHONY_HZ >= ATTITUDE_CONTROL_HZ &&
                   MAHONY_HZ % ATTITUDE_CONTROL_HZ == 0U,
               "Attitude control requires an integer Mahony decimation factor");

static app_imu_t imu;
static flight_control_t control;
static app_command_t command;
#if DRONE_ENABLE_RATE_TRIM
#define RATE_TRIM_FRACTION 0.25f
static app_rate_config_t base_rate_config;
#endif
static bool imu_initialized;
static bool imu_calibration_from_flash;
static bool pwm_ready;
static bool rate_failed;
static app_safety_t safety;
#if APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
static bool last_arm_requested;
static bool attitude_reported;
#endif
#if APP_TELEMETRY_ENABLED || APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
static uint32_t last_control_ms;
#endif
#if APP_TELEMETRY_ENABLED
static uint32_t last_stats_ms;
static uint32_t last_tilt_sequence;
#endif

static bool imu_failed(bsp_imu_result_t status) {
    return status != BSP_IMU_OK && status != BSP_IMU_NO_DATA;
}

#if APP_LOG_ENABLED(APP_LOG_LEVEL_ERROR)
static bsp_imu_result_t last_imu_status;

static void log_imu_transition(bsp_imu_result_t status) {
    if (imu_failed(status) && status != last_imu_status) {
        APP_LOG_ERROR("imu", "read failed status=%d driver=%d", (int)status,
                      (int)imu.sensor.driver_error);
    } else if (!imu_failed(status) && imu_failed(last_imu_status)) {
        APP_LOG_INFO("imu", "read recovered");
    }
    last_imu_status = status;
}

static void log_imu_init(void) {
    last_imu_status = imu.status;
    if (imu_failed(imu.status)) {
        APP_LOG_ERROR("imu", "initialization failed status=%d driver=%d",
                      (int)imu.status, (int)imu.sensor.driver_error);
    } else {
        APP_LOG_INFO("imu", "initialized id=0x%02x",
                     (unsigned)imu.sensor.device.chip_id);
    }
}
#else
static inline void log_imu_transition(bsp_imu_result_t status) {
    (void)status;
}

static inline void log_imu_init(void) {}
#endif

static void init_motor(void) {
    pwm_ready = app_motor_init();
    if (pwm_ready) {
        APP_LOG_INFO("pwm", "initialized");
    } else {
        APP_LOG_ERROR("pwm", "initialization failed");
    }
}

static void init_imu(void) {
    imu_calibration_from_flash = false;
    imu_initialized = app_imu_init(&imu, bsp_board_imu_config()) == BSP_IMU_OK;
#if defined(DRONE_IMU_BMI160)
    /* Body FRD mean from the last 5 s of telemetry_20261119_023330. */
    imu.calibration = (app_imu_calibration_t){
        .gyro_bias_radps = {-0.001541997f, -0.004106014f, -0.005377476f}};
#endif
    log_imu_init();
    if (imu.status != BSP_IMU_OK) {
        return;
    }
    imu_calibration_from_flash =
        imu_calibration_load(imu.sensor.device.chip_id, &imu.calibration);
    APP_LOG_INFO("imu", "calibration_applied source=%s accel_enabled=%u",
                 imu_calibration_from_flash ? "flash" : "default",
                 (unsigned)imu.calibration.accel_valid);
}

app_config_t app_get_config(void) {
    return (app_config_t){
        .mode = APP_CONFIG_FLIGHT,
        .imu = &imu,
        .calibration_from_flash = imu_calibration_from_flash,
        .rate = control.rate.configured ? &control.rate.config : NULL,
        .imu_timeout_us = IMU_TIMEOUT_US,
        .mahony_hz = MAHONY_HZ,
        .attitude_hz = ATTITUDE_CONTROL_HZ,
        .gyro_lpf_hz = RATE_GYRO_LPF_HZ,
        .accel_lpf_hz = MAHONY_ACCEL_LPF_HZ,
        .recovery_quiet_ms = MAHONY_RECOVERY_QUIET_US / 1000U,
        .recovery_kp_per_s = MAHONY_RECOVERY_KP_PER_S,
        .recovery_gyro_limit_radps = MAHONY_RECOVERY_GYRO_LIMIT_RADPS,
        .mahony_kp_per_s = MAHONY_KP_PER_S,
        .mahony_ki_per_s2 = MAHONY_KI_PER_S2,
        .attitude_kp_per_s = ATTITUDE_KP_PER_S,
        .attitude_max_rad = ATTITUDE_MAX_ANGLE_RAD,
        .gravity_min_mps2 = GRAVITY_MIN_MPS2,
        .gravity_max_mps2 = GRAVITY_MAX_MPS2,
    };
}

bool app_configure_rate(const app_rate_config_t *config) {
    /* Reconfiguration revokes motor permission immediately. */
    safety = (app_safety_t){0};
    if (pwm_ready) {
        const norm_q15_t zero[APP_MOTOR_COUNT] = {0};
        if (!app_motor_set_all(zero)) {
            pwm_ready = false;
            app_motor_stop();
        }
    }
    if (!flight_control_configure_rate(&control, config))
        return false;
#if DRONE_ENABLE_RATE_TRIM
    base_rate_config = control.rate.config;
#endif
    return true;
}

bool app_get_rate_result(mixer_result_t *result) {
    if (result == NULL)
        return false;
    *result = control.rate.mixer;
    return control.rate.valid;
}

static void process_imu(void) {
    const bsp_imu_result_t status = app_imu_poll(&imu);
    log_imu_transition(status);
    if (imu_failed(status))
        flight_control_invalidate_imu(&control);
    if (status == BSP_IMU_OK) {
        const flight_control_imu_sample_t sample = {
            .t_read_us = imu.sample.t_read_us,
            .gyro_radps = {imu.sample.gyro_radps[0], imu.sample.gyro_radps[1],
                           imu.sample.gyro_radps[2]},
            .accel_mps2 = {imu.sample.accel_mps2[0], imu.sample.accel_mps2[1],
                           imu.sample.accel_mps2[2]},
        };
        flight_control_push_imu(&control, &sample);
    }
}

static bool imu_healthy(void) {
    return flight_control_imu_healthy(&control, bsp_time_now_us());
}

app_arm_state_t app_get_arm_state(void) {
    return safety.state;
}

static bool process_rate(void) {
    const bool use_attitude =
        command.flight_mode_switch != APP_COMMAND_SWITCH_LOW;
    flight_control_setpoint_t setpoint = {
        .valid = command.valid,
        .mode = use_attitude ? FLIGHT_CONTROL_MODE_ATTITUDE
                             : FLIGHT_CONTROL_MODE_RATE,
    };
    if (command.valid) {
        if (use_attitude) {
            const float angle_per_q15 = ATTITUDE_MAX_ANGLE_RAD / NORM_Q15_ONE;
            setpoint.tilt_rad[0] = command.roll * angle_per_q15;
            setpoint.tilt_rad[1] = command.pitch * angle_per_q15;
        }
        if (flight_control_rate_due(&control)) {
            const float *max_rate = control.rate.config.max_rate_radps;
            setpoint.throttle = (float)command.throttle / NORM_Q15_ONE;
            setpoint.rate_radps[2] =
                ((float)command.yaw / NORM_Q15_ONE) * max_rate[2];
            if (!use_attitude) {
                setpoint.rate_radps[0] =
                    ((float)command.roll / NORM_Q15_ONE) * max_rate[0];
                setpoint.rate_radps[1] =
                    ((float)command.pitch / NORM_Q15_ONE) * max_rate[1];
            }
        }
    }
    const flight_control_step_result_t result =
        flight_control_step(&control, bsp_time_now_us(), &setpoint);
    rate_failed = result == FLIGHT_CONTROL_ERROR;
    return result == FLIGHT_CONTROL_OUTPUT_READY;
}

#if APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
static void log_arm_result(app_arm_state_t previous, app_safety_reason_t reason,
                           bool pwm_failed) {
    static const char *const reason_names[] = {
        [APP_SAFETY_RC] = "rc_invalid",
        [APP_SAFETY_IMU] = "imu_unhealthy",
        [APP_SAFETY_CONTROL] = "control_unhealthy",
        [APP_SAFETY_PWM] = "pwm_failure",
        [APP_SAFETY_ARM_OFF_REQUIRED] = "arm_off_required",
        [APP_SAFETY_THROTTLE_HIGH] = "throttle_high",
    };
    const bool new_request =
        command.valid && command.arm_requested && !last_arm_requested;
    /* A lost RC link does not establish that the switch went OFF. */
    if (command.valid)
        last_arm_requested = command.arm_requested;
    if (pwm_failed)
        return;
    if (previous == APP_ARMED && safety.state == APP_FAILSAFE) {
        APP_LOG_WARN("arm", "failsafe reason=%s", reason_names[reason]);
    } else if (reason == APP_SAFETY_IDLE_TIMEOUT) {
        APP_LOG_WARN("arm", "disarmed reason=idle_timeout");
    } else if (previous == APP_ARMED && safety.state == APP_DISARMED) {
        APP_LOG_INFO("arm", "disarmed");
    } else if (previous != APP_ARMED && safety.state == APP_ARMED) {
        APP_LOG_INFO("arm", "armed");
    } else if (new_request && reason != APP_SAFETY_OK) {
        APP_LOG_WARN("arm", "rejected reason=%s", reason_names[reason]);
    }
}
#else
static inline void log_arm_result(app_arm_state_t previous,
                                  app_safety_reason_t reason, bool pwm_failed) {
    (void)previous;
    (void)reason;
    (void)pwm_failed;
}
#endif

#if DRONE_ENABLE_RATE_TRIM
static float rate_trim_scale(norm_q15_t trim) {
    return 1.0f + RATE_TRIM_FRACTION * trim / NORM_Q15_ONE;
}

static void apply_rate_trim(void) {
    const float roll_pitch_scale = rate_trim_scale(command.analog_aux[0]);
    const float yaw_scale = rate_trim_scale(command.analog_aux[1]);
    const float rate_scale = rate_trim_scale(command.analog_aux[2]);
    const float kp_scale[RATE_AXIS_COUNT] = {roll_pitch_scale, roll_pitch_scale,
                                             yaw_scale};
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        control.rate.config.axis[i].kp =
            base_rate_config.axis[i].kp * kp_scale[i];
        control.rate.config.max_rate_radps[i] =
            base_rate_config.max_rate_radps[i] * rate_scale;
    }
}
#endif

static void process_motor(void) {
    const app_arm_state_t previous = safety.state;
    const uint32_t now_ms = HAL_GetTick();
    const app_safety_reason_t reason = app_safety_update(
        &safety, &command, imu_healthy(),
        control.rate.configured && !rate_failed, pwm_ready, now_ms);
    if (previous != safety.state &&
        (previous == APP_ARMED || safety.state == APP_ARMED)) {
#if DRONE_ENABLE_RATE_TRIM
        if (safety.state == APP_ARMED)
            apply_rate_trim();
#endif
        flight_control_reset_controller(&control);
    }
    norm_q15_t output[APP_MOTOR_COUNT] = {0};
    if (safety.state == APP_ARMED && command.throttle > APP_ARM_THROTTLE_MAX) {
        /* Bench approximation: normalized thrust -> ESC command is linear.
         * PWM channels PB6..PB9 map to the confirmed M1..M4 wiring. */
        (void)flight_control_get_motors(&control, output);
    } else if (safety.state == APP_ARMED) {
        /* Mixer can raise collective at zero throttle; bypass it at idle. */
        flight_control_reset_controller(&control);
    }
    const bool pwm_failed = pwm_ready && !app_motor_set_all(output);
    if (pwm_failed) {
        pwm_ready = false;
        app_motor_stop();
        app_safety_update(&safety, &command, imu_healthy(), false, false,
                          now_ms);
        flight_control_reset_controller(&control);
        APP_LOG_ERROR(
            "arm",
            "failsafe reason=pwm_failure outputs disabled until app_init");
    }
    log_arm_result(previous, reason, pwm_failed);
    flight_control_allow_recovery(&control, safety.state == APP_DISARMED);
}

#if APP_TELEMETRY_ENABLED || APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
static void process_diagnostics(void) {
#if APP_TELEMETRY_ENABLED
    const flight_control_tilt_sample_t *tilt = &control.tilt;
    if (tilt->sequence != last_tilt_sequence) {
        last_tilt_sequence = tilt->sequence;
        const app_attitude_control_sample_t sample = {
            .t_control_us = tilt->t_control_us,
            .t_estimate_us = tilt->t_estimate_us,
            .body_to_ned = {tilt->body_to_ned[0], tilt->body_to_ned[1],
                            tilt->body_to_ned[2], tilt->body_to_ned[3]},
            .target_rad = {tilt->target_rad[0], tilt->target_rad[1]},
            .tilt_error = {tilt->result.tilt_error[0],
                           tilt->result.tilt_error[1]},
            .rate_radps = {tilt->result.rate_radps[0],
                           tilt->result.rate_radps[1]},
            .valid = tilt->valid,
        };
        (void)app_telemetry_write_attitude_control(&sample);
    }
#endif
    const uint32_t now = HAL_GetTick();
    if ((uint32_t)(now - last_control_ms) >= 50U) {
        last_control_ms = now;
#if APP_TELEMETRY_RTT_ENABLED
        if (control.rate.configured)
            (void)app_telemetry_write_rate(&control.rate);
#endif
        float q[4];
        uint32_t estimate_us;
        const bool fresh = flight_control_get_attitude(
            &control, bsp_time_now_us(), q, &estimate_us);
#if APP_TELEMETRY_ENABLED
        if (fresh) {
            (void)app_telemetry_write_attitude(q, estimate_us);
        }
#endif
#if APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
        if (fresh != attitude_reported) {
            if (fresh)
                APP_LOG_INFO("attitude",
                             "estimate_state filter=mahony state=ready");
            else
                APP_LOG_WARN("attitude",
                             "estimate_state filter=mahony state=unavailable");
            attitude_reported = fresh;
        }
#endif
    }
#if APP_TELEMETRY_ENABLED
    if ((uint32_t)(now - last_stats_ms) >= 1000U) {
        last_stats_ms = now;
        (void)app_telemetry_write_stats(now, imu.sample_count,
                                        imu.read_error_count);
    }
#endif
}
#else
static inline void process_diagnostics(void) {}
#endif

bool app_get_status(app_status_t *status) {
    if (status == NULL)
        return false;
    *status = (app_status_t){.imu_initialized = imu_initialized,
                             .imu_ready = imu_healthy(),
                             .motor_ready = pwm_ready,
                             .arm_state = safety.state,
                             .safety_reason = safety.reason};
    return true;
}

bool app_get_attitude(float body_to_ned[4]) {
    return flight_control_get_attitude(&control, bsp_time_now_us(), body_to_ned,
                                       NULL);
}

void app_init(void) {
    const flight_control_config_t config = {
        .imu_hz = BSP_IMU_ODR_HZ,
        .mahony_hz = MAHONY_HZ,
        .attitude_hz = ATTITUDE_CONTROL_HZ,
        .imu_timeout_us = IMU_TIMEOUT_US,
        .gyro_lpf_hz = RATE_GYRO_LPF_HZ,
        .accel_lpf_hz = MAHONY_ACCEL_LPF_HZ,
        .mahony_kp_per_s = MAHONY_KP_PER_S,
        .mahony_ki_per_s2 = MAHONY_KI_PER_S2,
        .recovery_kp_per_s = MAHONY_RECOVERY_KP_PER_S,
        .recovery_gyro_limit_radps = MAHONY_RECOVERY_GYRO_LIMIT_RADPS,
        .recovery_quiet_us = MAHONY_RECOVERY_QUIET_US,
        .attitude_kp_per_s = ATTITUDE_KP_PER_S,
        .gravity_min_mps2 = GRAVITY_MIN_MPS2,
        .gravity_max_mps2 = GRAVITY_MAX_MPS2,
    };
    (void)flight_control_init(&control, &config);
    command = (app_command_t){0};
    pwm_ready = false;
    safety = (app_safety_t){0};
#if APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
    last_arm_requested = false;
    attitude_reported = false;
#endif
#if DRONE_RATE_CONTROL
    /* Bench gains only; motor permission is owned by the arm/failsafe state.
     */
    const app_rate_config_t rate_config = {
        .axis = {{.kp = 0.093f,
                  .ki = 0.485f,
                  .kd = 0.00180f,
                  .integral_limit = RATE_INTEGRAL_LIMIT,
                  .output_limit = RATE_OUTPUT_LIMIT,
                  .d_filter_tau_s = RATE_D_FILTER_TAU_S},
                 {.kp = 0.094f,
                  .ki = 0.504f,
                  .kd = 0.00254f,
                  .integral_limit = RATE_INTEGRAL_LIMIT,
                  .output_limit = RATE_OUTPUT_LIMIT,
                  .d_filter_tau_s = RATE_D_FILTER_TAU_S},
                 {.kp = 0.1164f,
                  .ki = 0.973f,
                  .integral_limit = RATE_INTEGRAL_LIMIT,
                  .output_limit = RATE_OUTPUT_LIMIT}},
        .max_rate_radps = {RATE_ROLL_MAX_RADPS, RATE_PITCH_MAX_RADPS,
                           RATE_YAW_MAX_RADPS},
        .period_us = RATE_PERIOD_US};
    if (app_configure_rate(&rate_config)) {
        APP_LOG_INFO("rate", "configured");
    } else {
        APP_LOG_ERROR("rate", "configuration_failed");
    }
#endif
    init_motor();
    init_imu();
#if APP_TELEMETRY_ENABLED || APP_LOG_ENABLED(APP_LOG_LEVEL_WARN)
    last_control_ms = HAL_GetTick();
#endif
#if APP_TELEMETRY_ENABLED
    last_stats_ms = last_control_ms;
    last_tilt_sequence = 0;
#endif
}

void app_process(const app_command_t *input) {
    command = input != NULL && input->valid ? *input : (app_command_t){0};
    process_imu();
    const bool rate_updated = process_rate();
    process_motor();
#if DRONE_FLASH_RECORD
    if (!control.rate.valid)
        app_telemetry_flush_recording_rate();
    else if (rate_updated)
        app_telemetry_queue_rate(&control.rate);
#else
    (void)rate_updated;
#endif
#if APP_TELEMETRY_ENABLED
    if (imu.sample_valid)
        app_telemetry_queue_imu(&imu.sample, imu.sample_count);
#endif
    process_diagnostics();
}

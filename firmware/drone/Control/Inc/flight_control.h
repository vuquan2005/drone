#ifndef FLIGHT_CONTROL_H
#define FLIGHT_CONTROL_H

#include "attitude_controller.h"
#include "flight_rate.h"
#include "imu_lowpass.h"
#include "mahony.h"

typedef struct {
    uint32_t t_read_us;
    float gyro_radps[3]; /* Body FRD. */
    float accel_mps2[3]; /* Body FRD. */
} flight_control_imu_sample_t;

typedef enum {
    FLIGHT_CONTROL_MODE_RATE,
    FLIGHT_CONTROL_MODE_ATTITUDE,
} flight_control_mode_t;

typedef struct {
    bool valid;
    flight_control_mode_t mode;
    float throttle;      /* Normalized [0, 1]. */
    float rate_radps[3]; /* Body FRD; only yaw used in attitude mode. */
    float tilt_rad[2];   /* Roll and pitch targets in attitude mode. */
} flight_control_setpoint_t;

typedef enum {
    FLIGHT_CONTROL_WAITING,
    FLIGHT_CONTROL_OUTPUT_READY,
    FLIGHT_CONTROL_INPUT_UNAVAILABLE,
    FLIGHT_CONTROL_ERROR,
} flight_control_step_result_t;

typedef struct {
    uint32_t imu_hz, mahony_hz, attitude_hz, imu_timeout_us;
    float gyro_lpf_hz, accel_lpf_hz;
    float mahony_kp_per_s, mahony_ki_per_s2, attitude_kp_per_s;
    float gravity_min_mps2, gravity_max_mps2;
    float recovery_kp_per_s, recovery_gyro_limit_radps;
    uint32_t recovery_quiet_us;
} flight_control_config_t;

typedef struct {
    uint32_t sequence, t_control_us, t_estimate_us;
    float body_to_ned[4], target_rad[2];
    attitude_control_result_t result;
    bool valid;
} flight_control_tilt_sample_t;

/** Caller-owned storage. Serialize all calls and modify state through the API.
 */
typedef struct {
    flight_control_config_t config;
    imu_lowpass_t lowpass;
    mahony_t attitude;
    flight_rate_t rate;
    flight_control_tilt_sample_t tilt;
    float gyro_delta_rad[3];
    uint32_t imu_us, attitude_sample_us, estimate_us, attitude_updates;
    uint32_t tilt_attitude_updates, intervals;
    uint32_t imu_samples_per_estimate, estimates_per_tilt;
    uint32_t imu_samples_per_rate, rate_samples;
    uint32_t recovery_quiet_elapsed_us;
    bool imu_available, imu_pending, attitude_valid, have_tilt;
    bool recovery_allowed, recovery_quiet;
} flight_control_t;

/** Initialize estimation and scheduling. Configure rate separately before use.
 */
bool flight_control_init(flight_control_t *state,
                         const flight_control_config_t *config);

/** Copy rate configuration and clear previous rate output and tilt target. */
bool flight_control_configure_rate(flight_control_t *state,
                                   const flight_rate_config_t *config);

/** Allow faster tilt convergence while disarmed. Call after safety changes.
 * Disabling recovery immediately clears the quiet period. A zero configured
 * quiet time disables recovery.
 */
void flight_control_allow_recovery(flight_control_t *state, bool allowed);

/** Consume a calibrated body-FRD sample with a wrapping microsecond timestamp.
 */
void flight_control_push_imu(flight_control_t *state,
                             const flight_control_imu_sample_t *sample);

/** Return whether a pending sample is due for rate processing.
 * This checks cadence only. Call step even when false to handle freshness,
 * tilt updates and invalid commands. Call before step consumes the sample. */
bool flight_control_rate_due(const flight_control_t *state);

/** Evaluate freshness and run due loops using the latest sample and command.
 * now_us shares the sample clock. WAITING may preserve a prior motor result. */
flight_control_step_result_t
flight_control_step(flight_control_t *state, uint32_t now_us,
                    const flight_control_setpoint_t *setpoint);

/** Mark a sensor read failure and discard filter/estimator validity. */
void flight_control_invalidate_imu(flight_control_t *state);

/** Reset rate history and mixer output, preserving the estimator and tilt. */
void flight_control_reset_controller(flight_control_t *state);

/** Return whether an IMU sample is available within the configured timeout. */
bool flight_control_imu_healthy(const flight_control_t *state, uint32_t now_us);

/** Copy the last valid logical M1–M4 thrust commands. */
bool flight_control_get_motors(const flight_control_t *state,
                               norm_q15_t motor_q15[4]);

/** Copy a fresh attitude and optionally its sample timestamp. */
bool flight_control_get_attitude(const flight_control_t *state, uint32_t now_us,
                                 float body_to_ned[4], uint32_t *t_estimate_us);
#endif

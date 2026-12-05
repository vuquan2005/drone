#ifndef FLIGHT_RATE_H
#define FLIGHT_RATE_H

#include "mixer.h"
#include "rate_controller.h"

/** Explicit caller-supplied gains and positive maximum body FRD rates (rad/s).
 * No flight-tuned defaults. */
typedef struct {
    rate_axis_config_t axis[RATE_AXIS_COUNT];
    float max_rate_radps[RATE_AXIS_COUNT];
    uint32_t
        period_us; /**< Minimum spacing of consumed samples, [1,20000] us. */
} flight_rate_config_t;

/** Foreground-owned computational pipeline; no motor permission or I/O.
 * Zero initialize before use. valid describes only the latest calculation.
 * Mixer motors are normalized thrust, not calibrated ESC commands. */
typedef struct {
    flight_rate_config_t config;
    rate_controller_t controller;
    mixer_result_t mixer;
    float residual[RATE_AXIS_COUNT];
    float setpoint_radps[RATE_AXIS_COUNT];
    float gyro_frd_radps[RATE_AXIS_COUNT];
    float output[RATE_AXIS_COUNT];
    uint32_t dt_us;
    uint32_t previous_us;
    bool configured, have_time, valid;
} flight_rate_t;

/** Validate/copy configuration and reset all state. NULL/invalid config
 * disables the pipeline. Returns false on invalid input. Nonblocking,
 * foreground only; pointers must be valid and distinct. No hardware access. */
bool flight_rate_configure(flight_rate_t *state,
                           const flight_rate_config_t *config);

/** Clear dynamic state/output, preserving configuration; NULL is a no-op. */
void flight_rate_reset(flight_rate_t *state);

/** Consume one sample using physical body-rate targets and normalized thrust.
 * Targets must be finite and within the configured limits. The first sample
 * primes the clock. A false result leaves have_time set only when priming. */
bool flight_rate_step(flight_rate_t *state, float throttle,
                      const float target_radps[3], const float gyro_radps[3],
                      uint32_t time_us);
#endif

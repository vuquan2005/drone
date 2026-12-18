#include "flight_control.h"
#include <math.h>
#include <stddef.h>
#include <string.h>

bool flight_control_init(flight_control_t *state,
                         const flight_control_config_t *config) {
    if (!state || !config || !config->attitude_hz || !config->mahony_hz ||
        config->imu_hz < config->mahony_hz ||
        config->mahony_hz < config->attitude_hz ||
        config->imu_hz % config->mahony_hz ||
        config->mahony_hz % config->attitude_hz || !config->imu_timeout_us)
        return false;
    *state = (flight_control_t){
        .config = *config,
        .imu_samples_per_estimate = config->imu_hz / config->mahony_hz,
        .estimates_per_tilt = config->mahony_hz / config->attitude_hz,
    };
    imu_lowpass_init(&state->lowpass, config->imu_hz, config->gyro_lpf_hz,
                     config->accel_lpf_hz);
    return true;
}

bool flight_control_configure_rate(flight_control_t *state,
                                   const flight_rate_config_t *config) {
    state->have_tilt = false;
    if (!flight_rate_configure(&state->rate, config))
        return false;
    /* Lock integer ratios to the IMU so timestamp jitter cannot skip a step. */
    const uint64_t samples = (uint64_t)config->period_us * state->config.imu_hz;
    state->imu_samples_per_rate =
        samples % 1000000U == 0U ? samples / 1000000U : 0U;
    state->rate_samples = 0U;
    return true;
}

void flight_control_reset_controller(flight_control_t *state) {
    flight_rate_reset(&state->rate);
}

static void clear_recovery_quiet(flight_control_t *state) {
    state->recovery_quiet = false;
    state->recovery_quiet_elapsed_us = 0U;
}

void flight_control_allow_recovery(flight_control_t *state, bool allowed) {
    state->recovery_allowed = allowed;
    if (!allowed)
        clear_recovery_quiet(state);
}

void flight_control_invalidate_imu(flight_control_t *state) {
    state->imu_available = false;
    state->imu_pending = false;
    state->attitude_valid = false;
    state->lowpass.initialized = false;
    clear_recovery_quiet(state);
    flight_control_reset_controller(state);
}

bool flight_control_imu_healthy(const flight_control_t *state,
                                uint32_t now_us) {
    return state->imu_available &&
           now_us - state->imu_us <= state->config.imu_timeout_us;
}

static bool attitude_fresh(const flight_control_t *state, uint32_t now_us) {
    return state->attitude_valid &&
           now_us - state->estimate_us <= state->config.imu_timeout_us;
}

static bool gravity_is_usable(const flight_control_t *state) {
    const float *accel = state->lowpass.accel_mps2;
    const float accel_sq =
        accel[0] * accel[0] + accel[1] * accel[1] + accel[2] * accel[2];
    const float min = state->config.gravity_min_mps2;
    const float max = state->config.gravity_max_mps2;
    return accel_sq >= min * min && accel_sq <= max * max;
}

static void update_recovery_quiet(flight_control_t *state,
                                  const flight_control_imu_sample_t *sample,
                                  uint32_t interval_us, bool gravity_usable) {
    const uint32_t quiet_us = state->config.recovery_quiet_us;
    if (!state->recovery_allowed || !quiet_us || !gravity_usable) {
        clear_recovery_quiet(state);
        return;
    }
    const float limit = state->config.recovery_gyro_limit_radps;
    for (unsigned axis = 0; axis < 3U; ++axis) {
        if (!(fabsf(sample->gyro_radps[axis]) <= limit)) {
            clear_recovery_quiet(state);
            return;
        }
    }
    if (state->recovery_quiet) {
        const uint32_t remaining = quiet_us - state->recovery_quiet_elapsed_us;
        state->recovery_quiet_elapsed_us +=
            interval_us < remaining ? interval_us : remaining;
    }
    state->recovery_quiet = true;
}

static void update_attitude(flight_control_t *state,
                            const flight_control_imu_sample_t *sample,
                            bool gravity_usable) {
    const uint32_t elapsed_us = sample->t_read_us - state->estimate_us;
    const bool initialize =
        !state->attitude_valid || elapsed_us > state->config.imu_timeout_us;
    if (!initialize) {
        const uint32_t interval_us =
            sample->t_read_us - state->attitude_sample_us;
        if (interval_us == 0U)
            return;
        /* Retain the rotation from each sample interval when decimating. */
        const float interval_s = interval_us * 1e-6f;
        for (unsigned axis = 0; axis < 3U; ++axis) {
            state->gyro_delta_rad[axis] +=
                sample->gyro_radps[axis] * interval_s;
        }
        state->attitude_sample_us = sample->t_read_us;
        if (++state->intervals < state->imu_samples_per_estimate)
            return;
    }

    const float *accel = state->lowpass.accel_mps2;
    if (initialize) {
        state->have_tilt = false;
        state->attitude_valid =
            gravity_usable && mahony_init(&state->attitude, accel);
    } else {
        const float dt_s = elapsed_us * 1e-6f;
        const float inverse_dt = 1.0f / dt_s;
        float mean_gyro_radps[3];
        for (unsigned axis = 0; axis < 3U; ++axis) {
            mean_gyro_radps[axis] = state->gyro_delta_rad[axis] * inverse_dt;
        }
        const bool recovering =
            state->recovery_quiet &&
            state->recovery_quiet_elapsed_us >= state->config.recovery_quiet_us;
        const float kp = recovering ? state->config.recovery_kp_per_s
                                    : state->config.mahony_kp_per_s;
        state->attitude_valid = mahony_update(
            &state->attitude, mean_gyro_radps, gravity_usable ? accel : NULL,
            dt_s, kp, state->config.mahony_ki_per_s2);
    }
    state->intervals = 0U;
    for (unsigned axis = 0; axis < 3U; ++axis) {
        state->gyro_delta_rad[axis] = 0.0f;
    }
    state->attitude_sample_us = sample->t_read_us;
    state->estimate_us = sample->t_read_us;
    if (state->attitude_valid)
        state->attitude_updates++;
}

void flight_control_push_imu(flight_control_t *state,
                             const flight_control_imu_sample_t *sample) {
    const uint32_t interval_us = sample->t_read_us - state->imu_us;
    if (interval_us > state->config.imu_timeout_us) {
        state->lowpass.initialized = false;
        clear_recovery_quiet(state);
    }
    if (!state->lowpass.initialized || interval_us != 0U)
        imu_lowpass_update(&state->lowpass, sample->gyro_radps,
                           sample->accel_mps2, interval_us * 1e-6f);
    if (interval_us && state->rate_samples < state->imu_samples_per_rate)
        state->rate_samples++;
    state->imu_us = sample->t_read_us;
    state->imu_available = true;
    state->imu_pending = true;
    const bool gravity_usable = gravity_is_usable(state);
    update_recovery_quiet(state, sample, interval_us, gravity_usable);
    update_attitude(state, sample, gravity_usable);
}

static bool update_tilt(flight_control_t *state, uint32_t now_us,
                        const float tilt_rad[2]) {
    if (!attitude_fresh(state, now_us)) {
        state->have_tilt = false;
        return false;
    }
    if (!state->have_tilt ||
        state->attitude_updates - state->tilt_attitude_updates >=
            state->estimates_per_tilt) {
        flight_control_tilt_sample_t *tilt = &state->tilt;
        tilt->valid = attitude_controller_step(
            state->attitude.q, tilt_rad[0], tilt_rad[1],
            state->config.attitude_kp_per_s, &tilt->result);
        tilt->sequence++;
        tilt->t_control_us = now_us;
        tilt->t_estimate_us = state->estimate_us;
        memcpy(tilt->body_to_ned, state->attitude.q, sizeof tilt->body_to_ned);
        memcpy(tilt->target_rad, tilt_rad, sizeof tilt->target_rad);
        state->tilt_attitude_updates = state->attitude_updates;
        state->have_tilt = true;
    }
    return state->tilt.valid;
}

bool flight_control_rate_due(const flight_control_t *state) {
    const flight_rate_t *rate = &state->rate;
    if (!state->imu_pending || !rate->configured)
        return false;
    if (!rate->have_time)
        return true;
    if (state->imu_samples_per_rate)
        return state->rate_samples >= state->imu_samples_per_rate;
    return state->imu_us - rate->previous_us >= rate->config.period_us;
}

flight_control_step_result_t
flight_control_step(flight_control_t *state, uint32_t now_us,
                    const flight_control_setpoint_t *setpoint) {
    const bool rate_due = flight_control_rate_due(state);
    state->imu_pending = false;
    const bool attitude_mode =
        setpoint && setpoint->mode == FLIGHT_CONTROL_MODE_ATTITUDE;
    if (!attitude_mode)
        state->have_tilt = false;
    if (!setpoint || !setpoint->valid ||
        !flight_control_imu_healthy(state, now_us)) {
        state->have_tilt = false;
        flight_control_reset_controller(state);
        return FLIGHT_CONTROL_INPUT_UNAVAILABLE;
    }
    flight_rate_t *rate = &state->rate;
    if (!rate->configured)
        return FLIGHT_CONTROL_WAITING;
    if (attitude_mode && !update_tilt(state, now_us, setpoint->tilt_rad)) {
        flight_control_reset_controller(state);
        return FLIGHT_CONTROL_ERROR;
    }
    if (!rate_due)
        return FLIGHT_CONTROL_WAITING;
    state->rate_samples = 0U;
    float target[3] = {setpoint->rate_radps[0], setpoint->rate_radps[1],
                       setpoint->rate_radps[2]};
    if (attitude_mode) {
        for (unsigned i = 0; i < 2; ++i) {
            const float limit = rate->config.max_rate_radps[i];
            target[i] =
                fmaxf(-limit, fminf(limit, state->tilt.result.rate_radps[i]));
        }
    }
    if (flight_rate_step(rate, setpoint->throttle, target,
                         state->lowpass.gyro_radps, state->imu_us))
        return FLIGHT_CONTROL_OUTPUT_READY;
    return rate->have_time ? FLIGHT_CONTROL_WAITING : FLIGHT_CONTROL_ERROR;
}

bool flight_control_get_motors(const flight_control_t *state,
                               norm_q15_t motor_q15[4]) {
    if (!motor_q15 || !state->rate.valid)
        return false;
    memcpy(motor_q15, state->rate.mixer.motor, sizeof state->rate.mixer.motor);
    return true;
}

bool flight_control_get_attitude(const flight_control_t *state, uint32_t now_us,
                                 float body_to_ned[4],
                                 uint32_t *t_estimate_us) {
    if (!body_to_ned || !attitude_fresh(state, now_us))
        return false;
    memcpy(body_to_ned, state->attitude.q, sizeof state->attitude.q);
    if (t_estimate_us)
        *t_estimate_us = state->estimate_us;
    return true;
}

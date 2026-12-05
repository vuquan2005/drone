#include "flight_rate.h"
#include <math.h>
#include <stddef.h>

void flight_rate_reset(flight_rate_t *state) {
    if (state == NULL)
        return;
    rate_controller_reset(&state->controller);
    state->mixer = (mixer_result_t){0};
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        state->residual[i] = 0.0f;
        state->setpoint_radps[i] = 0.0f;
        state->gyro_frd_radps[i] = 0.0f;
        state->output[i] = 0.0f;
    }
    state->dt_us = 0;
    state->previous_us = 0;
    state->have_time = false;
    state->valid = false;
}

bool flight_rate_configure(flight_rate_t *state,
                           const flight_rate_config_t *config) {
    if (state == NULL)
        return false;
    *state = (flight_rate_t){0};
    if (config == NULL || config->period_us == 0 || config->period_us > 20000U)
        return false;
    rate_controller_t probe = {0};
    float zero[RATE_AXIS_COUNT] = {0}, output[RATE_AXIS_COUNT];
    if (!rate_controller_step(&probe, config->axis, zero, zero, 0.001f, zero,
                              output))
        return false;
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        if (!isfinite(config->max_rate_radps[i]) ||
            config->max_rate_radps[i] <= 0.0f)
            return false;
    }
    state->config = *config;
    state->configured = true;
    return true;
}

bool flight_rate_step(flight_rate_t *state, float throttle,
                      const float target[3], const float gyro[3],
                      uint32_t time_us) {
    if (state == NULL)
        return false;
    state->valid = false;
    if (!state->configured || target == NULL || gyro == NULL ||
        !isfinite(throttle) || throttle < 0.0f || throttle > 1.0f)
        goto fail;
    float output[3];
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        if (!isfinite(target[i]) ||
            fabsf(target[i]) > state->config.max_rate_radps[i] ||
            !isfinite(gyro[i]))
            goto fail;
    }
    if (!state->have_time) {
        state->previous_us = time_us;
        state->have_time = true;
        return false;
    }
    const uint32_t elapsed_us = time_us - state->previous_us;
    if (elapsed_us == 0 || elapsed_us > 20000U)
        goto fail;
    state->previous_us = time_us;
    if (!rate_controller_step(&state->controller, state->config.axis, target,
                              gyro, elapsed_us * 1e-6f, state->residual,
                              output))
        goto fail;
    const mixer_command_t request = {.throttle = throttle,
                                     .roll = output[0],
                                     .pitch = output[1],
                                     .yaw = output[2]};
    if (!mixer_quad_x(&request, &state->mixer))
        goto fail;
    state->residual[0] = (float)state->mixer.residual.roll / NORM_Q15_ONE;
    state->residual[1] = (float)state->mixer.residual.pitch / NORM_Q15_ONE;
    state->residual[2] = (float)state->mixer.residual.yaw / NORM_Q15_ONE;
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        state->setpoint_radps[i] = target[i];
        state->gyro_frd_radps[i] = gyro[i];
        state->output[i] = output[i];
    }
    state->dt_us = elapsed_us;
    state->valid = true;
    return true;
fail:
    flight_rate_reset(state);
    return false;
}

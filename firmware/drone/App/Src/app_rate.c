#include "app_rate.h"
#include <math.h>
#include <stddef.h>

void app_rate_reset(app_rate_t *state) {
    flight_rate_reset(state);
}

bool app_rate_configure(app_rate_t *state, const app_rate_config_t *config) {
    return flight_rate_configure(state, config);
}

bool app_rate_step(app_rate_t *state, const app_command_t *command,
                   const float gyro_frd_radps[RATE_AXIS_COUNT],
                   uint32_t time_us) {
    return app_rate_step_with_tilt(state, command, NULL, gyro_frd_radps,
                                   time_us);
}

bool app_rate_step_with_tilt(app_rate_t *state, const app_command_t *command,
                             const float tilt_rate_radps[2],
                             const float gyro_frd_radps[RATE_AXIS_COUNT],
                             uint32_t time_us) {
    if (state == NULL)
        return false;
    state->valid = false;
    if (!state->configured || command == NULL || !command->valid ||
        gyro_frd_radps == NULL || command->throttle < 0 ||
        command->throttle > NORM_Q15_ONE)
        goto fail;
    const norm_q15_t stick[RATE_AXIS_COUNT] = {command->roll, command->pitch,
                                               command->yaw};
    float target[RATE_AXIS_COUNT];
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        if (stick[i] < -NORM_Q15_ONE || stick[i] > NORM_Q15_ONE ||
            !isfinite(gyro_frd_radps[i]))
            goto fail;
        const float limit = state->config.max_rate_radps[i];
        if (tilt_rate_radps != NULL && i < 2U) {
            if (!isfinite(tilt_rate_radps[i]))
                goto fail;
            target[i] = fmaxf(-limit, fminf(limit, tilt_rate_radps[i]));
        } else {
            target[i] = ((float)stick[i] / NORM_Q15_ONE) * limit;
        }
    }
    return flight_rate_step(state, (float)command->throttle / NORM_Q15_ONE,
                            target, gyro_frd_radps, time_us);
fail:
    app_rate_reset(state);
    return false;
}

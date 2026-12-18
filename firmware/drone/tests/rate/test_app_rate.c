#include "app_rate.h"
#include <assert.h>
#include <math.h>
#include <stdlib.h>

static void test_mixer_quantization_feedback(void) {
    flight_rate_t state = {0};
    flight_rate_config_t config = {.period_us = 1000};
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        config.axis[i] = (rate_axis_config_t){0, 0.03125f, 0, 0.5f, 1, 0};
        config.max_rate_radps[i] = 2;
    }
    const float gyro[3] = {0};
    for (unsigned axis = 0; axis < RATE_AXIS_COUNT; ++axis) {
        float target[3] = {0};
        target[axis] = 1.0f;
        assert(flight_rate_configure(&state, &config));
        assert(!flight_rate_step(&state, 0.5f, target, gyro, 0));
        assert(flight_rate_step(&state, 0.5f, target, gyro, 1000));
        assert(state.residual[axis] == 1.0f / NORM_Q15_ONE);
        assert(state.mixer.roll_pitch_scale == NORM_Q15_ONE);
        assert(state.mixer.yaw_scale == NORM_Q15_ONE);
        const float integral = state.controller.integral[axis];
        assert(integral > 0.0f);
        assert(flight_rate_step(&state, 0.5f, target, gyro, 2000));
        assert(state.controller.integral[axis] == 2.0f * integral);
    }
}

int main(void) {
    test_mixer_quantization_feedback();
    app_rate_t state = {0};
    app_rate_config_t config = {.period_us = 1000};
    for (unsigned i = 0; i < 3; ++i) {
        config.axis[i] = (rate_axis_config_t){1, 0, 0, 0.5f, 1, 0};
        config.max_rate_radps[i] = 2;
    }
    app_receiver_sample_t rc = {.connected = true};
    for (unsigned i = 0; i < CRSF_CHANNEL_COUNT; ++i)
        rc.channels[i] = 992;
    rc.channels[0] = 1811;
    rc.channels[1] = 1811;
    app_command_t command;
    assert(app_command_decode(&rc, &command));
    float gyro[3] = {1.75f, -1.75f, -0.125f};
    assert(!app_rate_step(&state, &command, gyro, 0));
    assert(app_rate_configure(&state, &config));
    /* Wrapped timestamps with full right roll and forward pitch sticks. */
    assert(!app_rate_step(&state, &command, gyro, UINT32_MAX - 499U));
    assert(app_rate_step(&state, &command, gyro, 500));
    assert(abs(state.mixer.achieved.roll - NORM_Q15_ONE / 4) <= 2);
    assert(abs(state.mixer.achieved.pitch + NORM_Q15_ONE / 4) <= 2);
    assert(abs(state.mixer.achieved.yaw - NORM_Q15_ONE / 8) <= 2);
    assert(state.valid);
    assert(state.dt_us == 1000);
    assert(state.setpoint_radps[0] == 2.0f);
    assert(state.setpoint_radps[1] == -2.0f);
    assert(state.gyro_frd_radps[1] == -1.75f);
    assert(state.output[0] == 0.25f);
    assert(!app_rate_step(&state, &command, gyro, 20501));
    assert(!state.have_time && !state.valid && state.mixer.motor[0] == 0);
    assert(!app_rate_step(&state, &command, gyro, 21000));
    assert(app_rate_step(&state, &command, gyro, 22000));
    command.valid = false;
    assert(!app_rate_step(&state, &command, gyro, 23000));
    assert(!state.controller.initialized && state.residual[0] == 0);
    assert(state.dt_us == 0 && state.setpoint_radps[0] == 0 &&
           state.output[0] == 0);
    command.valid = true;
    gyro[2] = NAN;
    assert(!app_rate_step(&state, &command, gyro, 24000));
    gyro[2] = 0;
    /* Allocator saturation is fed back and blocks further I growth. */
    command.roll = command.pitch = command.yaw = NORM_Q15_ONE;
    for (unsigned i = 0; i < 3; ++i) {
        config.axis[i].kp = 0.4f;
        config.axis[i].ki = 1;
        gyro[i] = 0;
    }
    assert(app_rate_configure(&state, &config));
    assert(!app_rate_step(&state, &command, gyro, 0));
    assert(app_rate_step(&state, &command, gyro, 1000));
    assert(state.residual[0] > 0 && state.residual[2] > 0);
    float integral = state.controller.integral[0];
    assert(integral > 0);
    assert(app_rate_step(&state, &command, gyro, 2000));
    assert(state.controller.integral[0] == integral);
    app_rate_reset(&state);
    const float tilt[2] = {3.0f, -0.75f};
    assert(!app_rate_step_with_tilt(&state, &command, tilt, gyro, 0));
    assert(app_rate_step_with_tilt(&state, &command, tilt, gyro, 1000));
    assert(state.setpoint_radps[0] == 2.0f);
    assert(state.setpoint_radps[1] == -0.75f);
    assert(state.setpoint_radps[2] == 2.0f);
    const float invalid_tilt[2] = {0.0f, NAN};
    assert(
        !app_rate_step_with_tilt(&state, &command, invalid_tilt, gyro, 2000));
    assert(!state.have_time && !state.valid);
    config.period_us = 0;
    assert(!app_rate_configure(&state, &config));
    config.period_us = 20001;
    assert(!app_rate_configure(&state, &config));
    config.period_us = 1000;
    config.max_rate_radps[2] = NAN;
    assert(!app_rate_configure(&state, &config));
    assert(!state.configured && !state.valid);
    return 0;
}

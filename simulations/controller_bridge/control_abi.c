#include "flight_control.h"
#include <stdlib.h>
#include <string.h>

/* The host ABI exchanges scalar values and arrays, and owns the opaque state.
 */
void *drone_control_create_configured(const float kp[3], const float ki[3],
                                      const float kd[3],
                                      const float max_rate_radps[3],
                                      uint32_t period_us, float mahony_kp,
                                      float mahony_ki, float accel_window_g,
                                      float attitude_kp) {
    flight_control_t *state = malloc(sizeof *state);
    if (!state)
        return NULL;
    const flight_control_config_t config = {
        .imu_hz = 800,
        .mahony_hz = 200,
        .attitude_hz = 100,
        .imu_timeout_us = 20000,
        .gyro_lpf_hz = 80.0f,
        .accel_lpf_hz = 30.0f,
        .mahony_kp_per_s = mahony_kp,
        .mahony_ki_per_s2 = mahony_ki,
        .attitude_kp_per_s = attitude_kp,
        .gravity_min_mps2 = (1.0f - accel_window_g) * 9.80665f,
        .gravity_max_mps2 = (1.0f + accel_window_g) * 9.80665f,
    };
    flight_rate_config_t rate = {.period_us = period_us};
    for (unsigned i = 0; i < RATE_AXIS_COUNT; ++i) {
        rate.max_rate_radps[i] = max_rate_radps[i];
        rate.axis[i] = (rate_axis_config_t){
            .kp = kp[i],
            .ki = ki[i],
            .kd = kd[i],
            .integral_limit = 0.15f,
            .output_limit = 1.0f,
            .d_filter_tau_s = 0.008f,
        };
    }
    if (!flight_control_init(state, &config) ||
        !flight_control_configure_rate(state, &rate)) {
        free(state);
        return NULL;
    }
    return state;
}

void *drone_control_create_with_mahony(const float kp[3], const float ki[3],
                                       const float kd[3],
                                       const float max_rate_radps[3],
                                       uint32_t period_us, float mahony_kp,
                                       float mahony_ki, float accel_window_g) {
    return drone_control_create_configured(kp, ki, kd, max_rate_radps,
                                           period_us, mahony_kp, mahony_ki,
                                           accel_window_g, 4.14f);
}

void *drone_control_create(const float kp[3], const float ki[3],
                           const float kd[3], const float max_rate_radps[3],
                           uint32_t period_us) {
    return drone_control_create_with_mahony(kp, ki, kd, max_rate_radps,
                                            period_us, 0.25f, 0.0f, 0.10f);
}

void drone_control_destroy(void *handle) {
    free(handle);
}

void drone_control_push_imu(void *handle, uint32_t t_read_us,
                            const float gyro_radps[3],
                            const float accel_mps2[3]) {
    flight_control_imu_sample_t sample = {.t_read_us = t_read_us};
    memcpy(sample.gyro_radps, gyro_radps, sizeof sample.gyro_radps);
    memcpy(sample.accel_mps2, accel_mps2, sizeof sample.accel_mps2);
    flight_control_push_imu(handle, &sample);
}

int32_t drone_control_step(void *handle, uint32_t now_us, int32_t valid,
                           int32_t attitude_mode, float throttle,
                           const float rate_radps[3], const float tilt_rad[2]) {
    flight_control_setpoint_t setpoint = {
        .valid = valid != 0,
        .mode = attitude_mode ? FLIGHT_CONTROL_MODE_ATTITUDE
                              : FLIGHT_CONTROL_MODE_RATE,
        .throttle = throttle,
    };
    memcpy(setpoint.rate_radps, rate_radps, sizeof setpoint.rate_radps);
    memcpy(setpoint.tilt_rad, tilt_rad, sizeof setpoint.tilt_rad);
    return (int32_t)flight_control_step(handle, now_us, &setpoint);
}

int32_t drone_control_get_motors(const void *handle, int32_t motor_q15[4]) {
    return flight_control_get_motors(handle, motor_q15);
}

void drone_control_invalidate_imu(void *handle) {
    flight_control_invalidate_imu(handle);
}

void drone_control_reset_controller(void *handle) {
    flight_control_reset_controller(handle);
}

typedef struct {
    uint32_t sample_us;
    uint32_t dt_us;
    float setpoint_radps[3];
    float gyro_radps[3];
    float pid[3];
    float residual[3];
    int32_t motors_q15[4];
} drone_control_rate_sample_t;

int32_t drone_control_get_rate_sample(const void *handle,
                                      drone_control_rate_sample_t *sample) {
    const flight_control_t *state = handle;
    const flight_rate_t *rate = &state->rate;
    if (!flight_control_get_motors(state, sample->motors_q15))
        return 0;
    sample->sample_us = rate->previous_us;
    sample->dt_us = rate->dt_us;
    memcpy(sample->setpoint_radps, rate->setpoint_radps,
           sizeof sample->setpoint_radps);
    memcpy(sample->gyro_radps, rate->gyro_frd_radps, sizeof sample->gyro_radps);
    memcpy(sample->pid, rate->output, sizeof sample->pid);
    memcpy(sample->residual, rate->residual, sizeof sample->residual);
    return 1;
}

int32_t drone_control_get_tilt_sample(const void *handle, uint32_t now_us,
                                      float values[10]) {
    const flight_control_t *state = handle;
    const flight_control_tilt_sample_t *tilt = &state->tilt;
    if (!state->have_tilt || !tilt->valid || tilt->t_control_us != now_us)
        return 0;
    memcpy(values, tilt->body_to_ned, sizeof tilt->body_to_ned);
    memcpy(values + 4, tilt->target_rad, sizeof tilt->target_rad);
    memcpy(values + 6, tilt->result.tilt_error, sizeof tilt->result.tilt_error);
    memcpy(values + 8, tilt->result.rate_radps, sizeof tilt->result.rate_radps);
    return 1;
}

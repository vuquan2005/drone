#include "runtime_crsf_status.h"
#include "accel_calibration.h"
#include "app.h"
#include "esc_calibration.h"
#include "flash_erase.h"
#include "imu_calibration.h"
#include <string.h>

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
        memcpy(progress, "X+ 0/6", RUNTIME_CRSF_PROGRESS_SIZE);
        progress[0] = "XYZ"[next_face / 2U];
        progress[1] = next_face % 2U == 0U ? '+' : '-';
        progress[3] = (char)('0' + count);
        return progress;
    }
    case IMU_CALIBRATION_DONE:
        return "IMU DONE";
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

const char *runtime_crsf_status_label(
    runtime_mode_t mode, bool flight_pending, bool command_valid,
    char imu_progress[static RUNTIME_CRSF_PROGRESS_SIZE]) {
    switch (mode) {
    case RUNTIME_BOOT_SELECT:
        if (flight_pending)
            return "WAIT FLIGHT";
        return command_valid ? "WAIT SD" : "WAIT RC";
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

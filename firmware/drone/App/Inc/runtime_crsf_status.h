#ifndef RUNTIME_CRSF_STATUS_H
#define RUNTIME_CRSF_STATUS_H

#include "runtime.h"

#define RUNTIME_CRSF_PROGRESS_SIZE 7U

/** Return the Flight Mode telemetry label for the current mode.
 * In BOOT_SELECT, flight_pending and command_valid describe RC selection.
 * imu_progress must point to writable storage for the IMU progress label.
 * The result is a string literal, imu_progress, or NULL for an unknown state.
 * Call from foreground. The buffer is not retained.
 */
const char *
runtime_crsf_status_label(runtime_mode_t mode, bool flight_pending,
                          bool command_valid,
                          char imu_progress[static RUNTIME_CRSF_PROGRESS_SIZE]);

#endif

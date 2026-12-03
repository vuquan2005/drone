#ifndef APP_COMMAND_H
#define APP_COMMAND_H

#include "app_receiver.h"
#include "normalized.h"

#define APP_COMMAND_ANALOG_AUX_COUNT 3U

/** Decoded position of a three-position RC switch. */
typedef enum {
    APP_COMMAND_SWITCH_LOW,
    APP_COMMAND_SWITCH_MIDDLE,
    APP_COMMAND_SWITCH_HIGH,
} app_command_switch_t;

/** Requested telemetry destination. */
typedef enum {
    APP_COMMAND_TELEMETRY_OFF,
    APP_COMMAND_TELEMETRY_STREAM,
    APP_COMMAND_TELEMETRY_RECORD,
} app_command_telemetry_mode_t;

/**
 * Decoded Jumper T20 model04 inputs. Axes and auxiliary inputs use
 * dimensionless Q15 (NORM_Q15_ONE = 32768). Forward stick maps to
 * negative FRD pitch.
 */
typedef struct {
    norm_q15_t roll;     /**< CH1, [-ONE, ONE], increases with channel value. */
    norm_q15_t pitch;    /**< CH2, [-ONE, ONE], decreases with channel value. */
    norm_q15_t yaw;      /**< CH4, [-ONE, ONE], increases with channel value. */
    norm_q15_t throttle; /**< CH3, [0, ONE], linear stick position. */

    bool arm_requested;                      /**< CH5/SA is HIGH. */
    bool arm_switch_low;                     /**< CH5/SA is LOW. */
    app_command_switch_t flight_mode_switch; /**< CH6/SC position. */
    bool maintenance_switch_high;            /**< CH7/SB is HIGH. */
    /** CH8/SD: LOW/MIDDLE/HIGH selects OFF/RECORD/STREAM. */
    app_command_telemetry_mode_t telemetry_mode;
    /** CH9–CH11, [-ONE, ONE]. Missing or out-of-range values give zero. */
    norm_q15_t analog_aux[APP_COMMAND_ANALOG_AUX_COUNT];

    uint32_t last_frame_ms; /**< Receiver HAL tick, modulo 2^32. */
    bool valid;             /**< Receiver input decoded successfully. */
} app_command_t;

/**
 * Decode a receiver snapshot without I/O or retained state.
 *
 * Stick axes and auxiliary inputs apply a rescaled deadband. Values within
 * the 11-bit range are clipped to nominal stick travel. Switch thresholds
 * are the midpoints between the nominal low, center and high values.
 *
 * @param sample Source snapshot. The receiver supplies freshness via
 *               connected. May be NULL.
 * @param command Output, which must not overlap sample. May be NULL.
 * @return true on success. A NULL or disconnected sample or any CH1–CH8
 *         value above 2047 returns false and zeroes the output. A NULL
 *         output returns false.
 */
bool app_command_decode(const app_receiver_sample_t *sample,
                        app_command_t *command);

#endif

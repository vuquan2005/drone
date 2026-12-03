#ifndef RUNTIME_H
#define RUNTIME_H

#include "app_command.h"

typedef enum {
    RUNTIME_BOOT_SELECT,
    RUNTIME_FLIGHT,
    RUNTIME_ESC_CALIB,
    RUNTIME_IMU_CALIB,
    RUNTIME_FLASH_ERASE,
    RUNTIME_FLASH_EXPORT,
} runtime_mode_t;

/** Initialize shared RC input and disable motor outputs before selection.
 * Requires initialized HAL, clocks, GPIO, UART/DMA and TIM4. Call once after
 * reset, from foreground; calling while a mode is active is unsupported.
 * Initializes shared RTT, logging and telemetry. Does not initialize the flight
 * App, IMU or start PWM.
 */
void runtime_init(void);

/** Poll RC once and dispatch the selected mode from serialized foreground.
 * Requires runtime_init. BOOT_SELECT waits for valid RC or an RTT ELISTS
 * request when runtime export is built in. A selectable RC request takes
 * priority and must remain stable across fresh frames for 500 ms. Loss of
 * valid RC or a gap at least as long as the RC timeout restarts confirmation.
 * SD changes always restart confirmation, as do SC changes with SB HIGH.
 * PWM stays off while selecting.
 * CH7/SB HIGH with CH8/SD HIGH selects FLASH_ERASE and keeps PWM off.
 * Otherwise, CH7/SB HIGH
 * with CH6/SC MIDDLE selects IMU_CALIB. Other CH7 HIGH requests select
 * ESC_CALIB. With CH7 below HIGH, CH8 HIGH selects FLASH_EXPORT with PWM
 * off when runtime flash export is built in, or waits in BOOT_SELECT
 * otherwise. CH8 OFF/RECORD select FLIGHT. Arm and throttle are ignored
 * during selection.
 * After boot selection, CH6/SC remains the flight-mode request in FLIGHT.
 * CH8/SD retains its telemetry request meaning after FLIGHT is selected.
 * Selection latches until reset. ESC_CALIB initializes its own PWM session;
 * IMU_CALIB keeps PWM off and continues sampling during RC loss. FLASH_ERASE
 * requires a separate RC confirmation. Flight App
 * initialization only occurs in FLIGHT. RTT receiver telemetry runs during
 * boot selection. CRSF status is
 * offered to UART every 500 ms across runtime modes, including boot selection.
 * In FLIGHT, fresh attitude is offered no more than once per 500 ms, with
 * priority for status. A fresh, averaged pack voltage is offered no more
 * than once per 500 ms across modes, after status and attitude. FLIGHT init
 * may block on IMU SPI; processing starts on the next poll with fresh RC.
 */
void runtime_process(void);

/** Return latched mode (BOOT_SELECT before selection). No I/O, foreground only.
 */
runtime_mode_t runtime_get_mode(void);

/** Whether the selected mode has an implementation.
 * False while waiting for selection. No I/O, serialized foreground only.
 * This is not flight health or motor permission; use app_get_status in FLIGHT.
 */
bool runtime_mode_supported(void);

/** Copy the latest decoded RC command; false only for NULL output.
 * Requires runtime_init. Check valid; no polling or age check is performed.
 * Nonblocking, serialized foreground only; output is not retained.
 */
bool runtime_get_command(app_command_t *command);

#endif

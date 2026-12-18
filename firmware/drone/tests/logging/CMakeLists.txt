cmake_minimum_required(VERSION 3.22)
project(logging_tests C)
set(CMAKE_C_STANDARD 11)
enable_testing()
set(FIRMWARE_ROOT ${CMAKE_CURRENT_SOURCE_DIR}/../..)
include(${FIRMWARE_ROOT}/cmake/imu.cmake)
set(FIXTURES_DIR ${FIRMWARE_ROOT}/../../protocol/fixtures)
foreach(level IN ITEMS 0 3 4)
    set(TARGET logging_${level}_tests)
    add_executable(${TARGET} test_logging.c)
    drone_imu_headers(${TARGET} ${DRONE_IMU})
    target_include_directories(
        ${TARGET} PRIVATE ../imu/mocks ${FIRMWARE_ROOT}/App/Inc ${FIRMWARE_ROOT}/Control/Inc
                          ${FIRMWARE_ROOT}/BSP/Inc ${FIRMWARE_ROOT}/Drivers/RTT)
    target_compile_options(${TARGET} PRIVATE -Wall -Wextra -Werror -UNDEBUG)
    target_compile_definitions(
        ${TARGET}
        PRIVATE DRONE_LOG_LEVEL=${level}
                RATE_FIXTURE_PATH="${FIXTURES_DIR}/rate_compact_v1.hex"
                ATTITUDE_FIXTURE_PATH="${FIXTURES_DIR}/attitude_v1.hex"
                ATTITUDE_CONTROL_FIXTURE_PATH="${FIXTURES_DIR}/attitude_control_compact_v1.hex"
                CONFIG_FIXTURE_PATH="${FIXTURES_DIR}/config_v2.hex"
                IMU_BATCH_FIXTURE_PATH="${FIXTURES_DIR}/imu_batch_v1.hex"
                RC_FIXTURE_PATH="${FIXTURES_DIR}/rc_compact_v1.hex"
                BATTERY_FIXTURE_PATH="${FIXTURES_DIR}/battery_v1.hex"
                RTT_STATS_FIXTURE_PATH="${FIXTURES_DIR}/rtt_stats_v1.hex")
    if(level GREATER 0)
        target_sources(
            ${TARGET}
            PRIVATE ${FIRMWARE_ROOT}/App/Src/app_command.c ${FIRMWARE_ROOT}/App/Src/app_config.c
                    ${FIRMWARE_ROOT}/App/Src/app_log.c ${FIRMWARE_ROOT}/App/Src/app_telemetry.c
                    ${FIRMWARE_ROOT}/BSP/Src/bsp_rtt.c ${FIRMWARE_ROOT}/Drivers/RTT/SEGGER_RTT.c)
        target_compile_definitions(${TARGET} PRIVATE DRONE_RTT=1 DRONE_TELEMETRY=1)
    endif()
    add_test(NAME ${TARGET} COMMAND ${TARGET})
endforeach()

set(APP_LOGGING_SOURCES
    test_app.c
    ${FIRMWARE_ROOT}/Control/Src/attitude_controller.c
    ${FIRMWARE_ROOT}/Control/Src/rate_controller.c
    ${FIRMWARE_ROOT}/Control/Src/imu_lowpass.c
    ${FIRMWARE_ROOT}/Control/Src/mahony.c
    ${FIRMWARE_ROOT}/Control/Src/flight_control.c
    ${FIRMWARE_ROOT}/Control/Src/flight_rate.c
    ${FIRMWARE_ROOT}/Control/Src/mixer.c
    ${FIRMWARE_ROOT}/App/Src/runtime.c
    ${FIRMWARE_ROOT}/App/Src/runtime_crsf_status.c
    ${FIRMWARE_ROOT}/App/Src/runtime_led.c
    ${FIRMWARE_ROOT}/App/Src/app_battery.c
    ../mocks/bsp_battery_adc.c
    ${FIRMWARE_ROOT}/App/Src/status_led.c
    ${FIRMWARE_ROOT}/App/Src/esc_calibration.c
    ${FIRMWARE_ROOT}/App/Src/app.c
    ${FIRMWARE_ROOT}/App/Src/app_rate.c
    ${FIRMWARE_ROOT}/App/Src/app_safety.c
    ${FIRMWARE_ROOT}/App/Src/app_command.c
    ${FIRMWARE_ROOT}/App/Src/app_motor.c
    ${FIRMWARE_ROOT}/App/Src/app_log.c
    ${FIRMWARE_ROOT}/BSP/Src/bsp_rtt.c
    ${FIRMWARE_ROOT}/Drivers/RTT/SEGGER_RTT.c)
foreach(test_target IN ITEMS app_logging_tests app_logging_trim_tests
                             app_logging_without_telemetry_tests)
    add_executable(${test_target} ${APP_LOGGING_SOURCES})
    drone_imu_headers(${test_target} ${DRONE_IMU})
    target_include_directories(
        ${test_target}
        PRIVATE mocks ../imu/mocks ${FIRMWARE_ROOT}/App/Inc ${FIRMWARE_ROOT}/Control/Inc
                ${FIRMWARE_ROOT}/BSP/Inc ${FIRMWARE_ROOT}/Drivers/RTT)
    target_compile_definitions(${test_target} PRIVATE DRONE_RTT=1 DRONE_LOG_LEVEL=3)
    if("${test_target}" STREQUAL "app_logging_trim_tests")
        target_compile_definitions(${test_target} PRIVATE DRONE_ENABLE_RATE_TRIM=1)
    endif()
    if(NOT "${test_target}" STREQUAL "app_logging_without_telemetry_tests")
        target_sources(${test_target} PRIVATE ${FIRMWARE_ROOT}/App/Src/app_config.c
                                              ${FIRMWARE_ROOT}/App/Src/app_telemetry.c)
        target_compile_definitions(${test_target} PRIVATE DRONE_TELEMETRY=1)
    else()
        target_compile_definitions(${test_target} PRIVATE DRONE_RATE_CONTROL=1)
    endif()
    target_compile_options(${test_target} PRIVATE -Wall -Wextra -Werror -UNDEBUG)
    target_link_libraries(${test_target} PRIVATE m)
    add_test(NAME ${test_target} COMMAND ${test_target})
endforeach()

cmake_minimum_required(VERSION 3.22)
project(drone_simulations C)

set(CONTROL_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../../firmware/drone/Control)
add_library(
    drone_control SHARED
    control_abi.c
    ${CONTROL_DIR}/Src/flight_control.c
    ${CONTROL_DIR}/Src/flight_rate.c
    ${CONTROL_DIR}/Src/imu_lowpass.c
    ${CONTROL_DIR}/Src/mahony.c
    ${CONTROL_DIR}/Src/attitude_controller.c
    ${CONTROL_DIR}/Src/rate_controller.c
    ${CONTROL_DIR}/Src/mixer.c)
target_compile_features(drone_control PRIVATE c_std_11)
if(MSVC)
    target_compile_options(drone_control PRIVATE /W4)
else()
    target_compile_options(drone_control PRIVATE -Wall -Wextra -Werror)
    target_link_libraries(drone_control PRIVATE m)
endif()
target_include_directories(drone_control PRIVATE ${CONTROL_DIR}/Inc)
set_target_properties(drone_control PROPERTIES WINDOWS_EXPORT_ALL_SYMBOLS ON)

cmake_minimum_required(VERSION 3.22)
project(drone_simulations C)

set(control ${CMAKE_CURRENT_SOURCE_DIR}/../../firmware/drone/Control)
add_library(
    drone_control SHARED
    control_abi.c
    ${control}/Src/flight_control.c
    ${control}/Src/flight_rate.c
    ${control}/Src/imu_lowpass.c
    ${control}/Src/mahony.c
    ${control}/Src/attitude_controller.c
    ${control}/Src/rate_controller.c
    ${control}/Src/mixer.c)
target_compile_features(drone_control PRIVATE c_std_11)
target_compile_options(drone_control PRIVATE -Wall -Wextra -Werror)
target_include_directories(drone_control PRIVATE ${control}/Inc)
target_link_libraries(drone_control PRIVATE m)

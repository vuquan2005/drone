"""Call the firmware controller with synthetic level IMU samples."""

import argparse
from pathlib import Path

from flight_control import FlightControl, StepResult

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()

    with FlightControl(args.library) as control:
        for t_us in range(0, 5001, 1250):
            control.push_imu(t_us, (0, 0, 0), (0, 0, -9.80665))
            result = control.step(t_us, throttle=0.5, attitude_mode=True)
            if result == StepResult.OUTPUT_READY:
                motors = control.get_motors()
                print(f"{t_us} µs | M1–M4 Q15 = {motors}")

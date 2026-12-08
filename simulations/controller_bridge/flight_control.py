"""ctypes interface to the C flight controller."""

import ctypes
from enum import IntEnum
from pathlib import Path


class StepResult(IntEnum):
    WAITING = 0
    OUTPUT_READY = 1
    INPUT_UNAVAILABLE = 2
    ERROR = 3


_Float3 = ctypes.c_float * 3
_Float2 = ctypes.c_float * 2
_Motors = ctypes.c_int32 * 4


class FlightControl:
    def __init__(
        self,
        library: Path,
        *,
        kp=(0.123, 0.124, 0.154),
        ki=(0.485, 0.504, 0.973),
        kd=(0.00250, 0.00254, 0.00250),
        max_rate_radps=(1.5, 1.5, 1.5),
        period_us=2000,
    ):
        self._lib = ctypes.CDLL(str(Path(library).resolve()))
        pointer = ctypes.c_void_p
        u32 = ctypes.c_uint32
        i32 = ctypes.c_int32
        f32 = ctypes.c_float
        signatures = {
            "create": (pointer, [_Float3, _Float3, _Float3, _Float3, u32]),
            "destroy": (None, [pointer]),
            "push_imu": (None, [pointer, u32, _Float3, _Float3]),
            "step": (i32, [pointer, u32, i32, i32, f32, _Float3, _Float2]),
            "get_motors": (i32, [pointer, _Motors]),
            "invalidate_imu": (None, [pointer]),
            "reset_controller": (None, [pointer]),
        }
        for name, (result, args) in signatures.items():
            function = getattr(self._lib, f"drone_control_{name}")
            function.restype = result
            function.argtypes = args
        self._handle = self._lib.drone_control_create(
            _Float3(*kp), _Float3(*ki), _Float3(*kd), _Float3(*max_rate_radps), period_us
        )
        if not self._handle:
            raise ValueError("Could not initialize flight control")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self._handle:
            self._lib.drone_control_destroy(self._handle)
            self._handle = None

    def _state(self):
        if not self._handle:
            raise RuntimeError("FlightControl is closed")
        return self._handle

    def push_imu(self, t_read_us, gyro_radps, accel_mps2):
        self._lib.drone_control_push_imu(
            self._state(), t_read_us, _Float3(*gyro_radps), _Float3(*accel_mps2)
        )

    def step(
        self,
        now_us,
        *,
        throttle,
        rate_radps=(0.0, 0.0, 0.0),
        tilt_rad=(0.0, 0.0),
        attitude_mode=False,
        valid=True,
    ):
        return StepResult(
            self._lib.drone_control_step(
                self._state(),
                now_us,
                valid,
                attitude_mode,
                throttle,
                _Float3(*rate_radps),
                _Float2(*tilt_rad),
            )
        )

    def get_motors(self):
        values = _Motors()
        if self._lib.drone_control_get_motors(self._state(), values):
            return tuple(values)
        return None

    def invalidate_imu(self):
        self._lib.drone_control_invalidate_imu(self._state())

    def reset_controller(self):
        self._lib.drone_control_reset_controller(self._state())

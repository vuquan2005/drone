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
_TiltValues = ctypes.c_float * 10
_Motors = ctypes.c_int32 * 4


class RateSample(ctypes.Structure):
    _fields_ = [
        ("sample_us", ctypes.c_uint32),
        ("dt_us", ctypes.c_uint32),
        ("setpoint_radps", _Float3),
        ("gyro_radps", _Float3),
        ("pid", _Float3),
        ("residual", _Float3),
        ("motors_q15", _Motors),
    ]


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
        mahony=None,
        attitude_kp=None,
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
        self._get_rate_sample = getattr(self._lib, "drone_control_get_rate_sample", None)
        if self._get_rate_sample is not None:
            self._get_rate_sample.restype = i32
            self._get_rate_sample.argtypes = [pointer, ctypes.POINTER(RateSample)]
        self._get_tilt_sample = getattr(self._lib, "drone_control_get_tilt_sample", None)
        if self._get_tilt_sample is not None:
            self._get_tilt_sample.restype = i32
            self._get_tilt_sample.argtypes = [pointer, u32, _TiltValues]
        self.config = {
            "kp": tuple(kp),
            "ki": tuple(ki),
            "kd": tuple(kd),
            "max_rate_radps": tuple(max_rate_radps),
            "period_us": period_us,
        }
        create_args = (
            *(_Float3(*self.config[key]) for key in ("kp", "ki", "kd", "max_rate_radps")),
            period_us,
        )
        if attitude_kp is not None:
            create = self._lib.drone_control_create_configured
            create.restype = pointer
            create.argtypes = [_Float3, _Float3, _Float3, _Float3, u32, f32, f32, f32, f32]
            self._handle = create(*create_args, *(mahony or (0.25, 0.0, 0.10)), attitude_kp)
        elif mahony is None:
            self._handle = self._lib.drone_control_create(*create_args)
        else:
            create_with_mahony = self._lib.drone_control_create_with_mahony
            create_with_mahony.restype = pointer
            create_with_mahony.argtypes = [_Float3, _Float3, _Float3, _Float3, u32, f32, f32, f32]
            self._handle = create_with_mahony(*create_args, *mahony)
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

    def get_rate_sample(self):
        """Return a snapshot of the latest valid PID output."""
        if self._get_rate_sample is None:
            raise RuntimeError("Rebuild controller_bridge to enable rate telemetry")
        sample = RateSample()
        if self._get_rate_sample(self._state(), ctypes.byref(sample)):
            return sample
        return None

    def get_tilt_sample(self, now_us):
        """Return the outer-loop sample produced at this control tick."""
        if self._get_tilt_sample is None:
            raise RuntimeError("Rebuild controller_bridge to enable attitude telemetry")
        values = _TiltValues()
        if self._get_tilt_sample(self._state(), now_us, values):
            return tuple(values)
        return None

    def invalidate_imu(self):
        self._lib.drone_control_invalidate_imu(self._state())

    def reset_controller(self):
        self._lib.drone_control_reset_controller(self._state())

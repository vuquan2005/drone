"""Load MuJoCo rate outputs and any IMU samples from older sessions."""

from collections import deque
import csv
import math

from records import RATE_FIELDS
from telemetry import TelemetryState

IMU_FIELDS = (
    *(f"imu_a{axis}_mps2" for axis in "xyz"),
    *(f"imu_g{axis}_radps" for axis in "xyz"),
)
RATE_VALUES = tuple(
    name.replace("gyro_", "gyro_filtered_", 1) if name.startswith("gyro_") else name
    for name in RATE_FIELDS[4:]
)
REQUIRED_FIELDS = {
    "segment",
    "t_sim_us",
    "event",
    "pid_sample_us",
    "pid_dt_us",
    *RATE_VALUES,
}


def _values(row, fields):
    values = tuple(float(row[field]) for field in fields)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("nonfinite telemetry value")
    return values


def read_mujoco_session(path):
    segments = {}
    last_time = {}
    logs = deque(maxlen=2000)
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not REQUIRED_FIELDS.issubset(reader.fieldnames):
            raise ValueError(f"{path.name}: unsupported MuJoCo CSV header")
        imu_columns = set(IMU_FIELDS).intersection(reader.fieldnames)
        if imu_columns and len(imu_columns) != len(IMU_FIELDS):
            raise ValueError(f"{path.name}: incomplete MuJoCo IMU header")
        for line_number, row in enumerate(reader, 2):
            if line_number > 1_000_001:
                raise ValueError("Session exceeds the 1,000,000-row viewing limit")
            try:
                if None in row or None in row.values():
                    raise ValueError("wrong column count")
                segment = int(row["segment"])
                stamp = int(row["t_sim_us"])
                if segment < 1 or not 0 <= stamp <= 0xFFFFFFFF or stamp < last_time.get(segment, 0):
                    raise ValueError("invalid segment or simulation timestamp")
                last_time[segment] = stamp
                if segment not in segments:
                    state = TelemetryState()
                    state.rc_snapshots = []
                    state.series.points = deque()
                    state.rate_points = deque()
                    state.config = {"source": "mujoco"}
                    segments[segment] = state
                state = segments[segment]
                if imu_columns and any(row[name] for name in IMU_FIELDS):
                    state.series.points.append((stamp / 1e6, *_values(row, IMU_FIELDS)))
                    state.series.received += 1
                if row["pid_sample_us"]:
                    sample_us = int(row["pid_sample_us"])
                    dt_us = int(row["pid_dt_us"])
                    if not 0 <= sample_us <= stamp or not 0 < dt_us <= 20000:
                        raise ValueError("invalid PID timestamp or interval")
                    axes = _values(row, RATE_VALUES)
                    if any(not 0 <= motor <= 1 for motor in axes[9:13]):
                        raise ValueError("invalid normalized motor thrust")
                    sequence = 0 if state.latest_rate is None else state.latest_rate[0] + 1
                    state.latest_rate = (sequence, sample_us, dt_us, 3, *axes)
                    state.rate_points.append((sample_us / 1e6, *axes))
                if row["event"]:
                    event_time = stamp / 1e6
                    state.rate_points.append((event_time, *(math.nan,) * 16))
                    logs.append(
                        f"MuJoCo segment {segment} · {event_time:.6f} s · {row['event']}".encode()
                    )
            except (ValueError, TypeError, OverflowError) as error:
                raise ValueError(f"{path.name}:{line_number}: {error}") from error
    if not segments:
        raise ValueError("No telemetry rows found in this folder")
    return segments, logs

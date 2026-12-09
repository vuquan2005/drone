"""Load measured stationary IMU noise for F450 simulation."""

import csv
from itertools import pairwise
import json
import math
from pathlib import Path

import numpy as np

DEFAULT_IMU_NOISE = Path(__file__).with_name("bmi160-stationary-noise.npz")


def read_default_noise():
    with np.load(DEFAULT_IMU_NOISE, allow_pickle=False) as profile:
        return profile["samples"]


def read_stationary_noise(path):
    """Convert calibrated BMI160 samples to zero-mean, body FRD noise at 800 Hz."""
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) < 2:
        raise ValueError("The stationary IMU CSV must contain at least two samples")
    segment = int(rows[0]["segment"])
    with path.with_name("config.jsonl").open(encoding="utf-8") as stream:
        configs = {int(cfg["segment"]): cfg for cfg in map(json.loads, stream)}
    config = configs[segment]["imu"]
    fields = ("accel_range_g", "gyro_range_dps", "axis_map", "accel_odr_hz", "gyro_odr_hz")
    if (
        int(config["axis_map"]) != 2
        or (config["accel_odr_hz"], config["gyro_odr_hz"]) != (800, 800)
        or any(
            int(row["segment"]) != segment
            or any(int(row[key]) != int(config[key]) for key in fields)
            for row in rows
        )
        or any(int(b["sequence"]) != int(a["sequence"]) + 1 for a, b in pairwise(rows))
    ):
        raise ValueError("Expected one continuous 800 Hz segment with axis_map 2")
    calibration = config["calibration"]
    if calibration["frame"] != "FRD":
        raise ValueError("Expected stationary calibration in body FRD")
    raw_columns = tuple(f"{sensor}{axis}_raw" for sensor in "ga" for axis in "xyz")
    samples = np.array([[int(row[key]) for key in raw_columns] for row in rows], dtype=float)
    samples *= (-1, 1, -1, -1, 1, -1)
    samples[:, :3] *= math.radians(config["gyro_range_dps"]) / 32768
    samples[:, :3] -= calibration["gyro_bias_radps"]
    samples[:, 3:] *= config["accel_range_g"] * 9.80665 / 32768
    if calibration["accel_enabled"]:
        samples[:, 3:] = (samples[:, 3:] - calibration["accel_bias_mps2"]) @ np.array(
            calibration["accel_matrix"]
        ).T
    # Keep the measured correlation and remove residual gyro bias and stationary gravity.
    samples -= samples.mean(axis=0)
    return samples

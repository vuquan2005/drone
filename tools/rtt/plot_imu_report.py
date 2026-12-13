"""Measure the selected BMI160 capture and replay the firmware LPF."""

import csv
import ctypes as ct
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from matplotlib.figure import Figure
import numpy as np

from plot_session import BLUE, ORANGE, TIME_LABEL, save

CONTROL = Path(__file__).resolve().parents[2] / "firmware/drone/Control"
WINDOW = (0.5, 2.5)
DISPLAY_WINDOW = (0.5, 0.75)
SAMPLE_HZ = 800
FIRMWARE_CUTOFFS = (80, 30)
GYRO_ACCEL_CUTOFFS = ((40, 15), FIRMWARE_CUTOFFS, (120, 60))
LPF_COLOURS = (BLUE, ORANGE, "#007A3D")
LPF_LINE = {"linestyle": "-", "linewidth": 0.8}
Vec = ct.c_float * 3


class FilterState(ct.Structure):
    _fields_ = [
        ("gyro", Vec),
        ("accel", Vec),
        ("accel_z1", Vec),
        ("accel_z2", Vec),
        ("gyro_tau_s", ct.c_float),
        ("accel_b0", ct.c_float),
        ("accel_a1", ct.c_float),
        ("accel_a2", ct.c_float),
        ("initialized", ct.c_bool),
    ]


@dataclass
class ImuCapture:
    time_us: np.ndarray
    uncalibrated: np.ndarray
    calibrated: np.ndarray
    timeout_us: int

    def interval(self, start, end):
        return (start <= self.time_us / 1e6) & (self.time_us / 1e6 < end)


def load_imu(directory):
    (path,) = directory.glob("imu_raw_*.csv")
    with path.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    configs = (directory / "config.jsonl").read_text(encoding="utf-8").splitlines()
    (config,) = map(json.loads, configs)
    imu = config["imu"]
    setup = {
        "segment": config["segment"],
        "axis_map": 2,
        "gyro_odr_hz": SAMPLE_HZ,
        "accel_odr_hz": SAMPLE_HZ,
        "gyro_range_dps": imu["gyro_range_dps"],
        "accel_range_g": imu["accel_range_g"],
    }
    stamp = np.array([int(row["t_read_us"]) for row in rows], dtype=np.int64)
    sequence = np.array([int(row["sequence"]) for row in rows], dtype=np.int64)
    if (
        len(rows) < 2
        or imu["model"] != "BMI160"
        or any(int(imu[key]) != expected for key, expected in setup.items() if key != "segment")
        or any(int(row[key]) != expected for row in rows for key, expected in setup.items())
        or np.any(np.diff(sequence) != 1)
        or np.any(np.diff(stamp) < 0)
        or stamp[-1] - stamp[0] < WINDOW[1] * 1e6
    ):
        raise ValueError(f"{path}: expected one continuous BMI160 segment covering the IMU window")

    columns = [f"{sensor}{axis}_raw" for sensor in "ga" for axis in "xyz"]
    uncalibrated = np.array([[int(row[key]) for key in columns] for row in rows], dtype=float)
    # Map 2 converts the mounted sensor axes to body FRD.
    uncalibrated *= (-1, 1, -1, -1, 1, -1)
    uncalibrated[:, :3] *= np.deg2rad(imu["gyro_range_dps"]) / 32768
    uncalibrated[:, 3:] *= imu["accel_range_g"] * 9.80665 / 32768
    calibrated = uncalibrated.copy()
    calibration = imu["calibration"]
    if calibration["frame"] != "FRD":
        raise ValueError(f"{path}: expected calibration in body FRD")
    calibrated[:, :3] -= calibration["gyro_bias_radps"]
    if calibration["accel_enabled"]:
        calibrated[:, 3:] = (calibrated[:, 3:] - calibration["accel_bias_mps2"]) @ np.array(
            calibration["accel_matrix"]
        ).T

    return ImuCapture(
        stamp - stamp[0],
        uncalibrated,
        calibrated,
        int(config["imu_timeout_us"]),
    )


def firmware_filter(directory):
    path = directory / "imu_lowpass.so"
    result = subprocess.run(
        [
            os.environ.get("CC", "cc"),
            "-shared",
            "-fPIC",
            "-O2",
            "-I",
            str(CONTROL / "Inc"),
            str(CONTROL / "Src/imu_lowpass.c"),
            "-lm",
            "-o",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise ValueError(f"Could not compile firmware IMU LPF:\n{result.stderr.strip()}")
    library = ct.CDLL(str(path))
    library.imu_lowpass_init.argtypes = [ct.POINTER(FilterState)] + [ct.c_float] * 3
    library.imu_lowpass_init.restype = None
    library.imu_lowpass_update.argtypes = [
        ct.POINTER(FilterState),
        ct.POINTER(ct.c_float),
        ct.POINTER(ct.c_float),
        ct.c_float,
    ]
    library.imu_lowpass_update.restype = None
    return library


def replay_filter(library, time_us, samples, cutoffs, timeout_us):
    state = FilterState()
    library.imu_lowpass_init(ct.byref(state), SAMPLE_HZ, *cutoffs)
    result = np.empty_like(samples)
    periods = np.diff(time_us, prepend=time_us[0])
    for index, (sample, period) in enumerate(zip(samples, periods)):
        if period > timeout_us:
            state.initialized = False
        if period or not state.initialized:
            library.imu_lowpass_update(
                ct.byref(state), Vec(*sample[:3]), Vec(*sample[3:]), period * 1e-6
            )
        result[index, :3] = state.gyro[:]
        result[index, 3:] = state.accel[:]
    return result


def gyro_bias_figure(output, capture):
    fig = Figure(figsize=(6.4, 3.9), layout="constrained")
    axes = fig.subplots(3, 1, sharex=True, sharey=True)
    mask = capture.interval(*WINDOW)
    time = capture.time_us[mask] / 1e6
    traces = (
        (capture.uncalibrated, "0.65", "Trước bù"),
        (capture.calibrated, BLUE, "Sau bù"),
    )
    for column, (axis, name) in enumerate(zip(axes, "xyz")):
        for samples, colour, label in traces:
            axis.plot(time, samples[mask, column] * 1e3, color=colour, linewidth=0.65, label=label)
        axis.axhline(0, color="0.25", linestyle="--", linewidth=0.65)
        axis.set_ylabel(rf"$\omega_{name}$ ($10^{{-3}}$ rad/s)")
        axis.grid(color="#dddddd", linewidth=0.5)
    axes[-1].set(xlabel=TIME_LABEL, xlim=WINDOW)
    axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncols=3, frameon=False)
    save(fig, output, "imu-gyro-bias")


def lpf_time_figure(output, capture, filtered_runs):
    fig = Figure(figsize=(6.4, 4.0), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    mask = capture.interval(*DISPLAY_WINDOW)
    time = capture.time_us[mask] / 1e6
    for axis, column, label in zip(
        axes, (0, 3), (r"$\Delta\omega_x$ (rad/s)", r"$\Delta a_x$ (m/s²)")
    ):
        before = capture.calibrated[mask, column]
        centre = before.mean()
        axis.plot(time, before - centre, color="0.65", linewidth=0.6, label="Trước LPF")
        for (cutoffs, filtered), colour in zip(filtered_runs, LPF_COLOURS):
            axis.plot(
                time,
                filtered[mask, column] - centre,
                color=colour,
                label=f"{cutoffs[0]}/{cutoffs[1]} Hz",
                **LPF_LINE,
            )
        axis.set_ylabel(label)
        axis.grid(color="#dddddd", linewidth=0.5)
    axes[-1].set(xlabel=TIME_LABEL, xlim=DISPLAY_WINDOW)
    axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncols=4, frameon=False, fontsize=8)
    save(fig, output, "imu-lpf-time")


def lpf_step_figure(output, time_us, step_runs):
    fig = Figure(figsize=(6.4, 3.5), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True, sharey=True)
    time_ms = (time_us - time_us[1]) / 1000
    for axis, column, label in zip(axes, (0, 3), (r"$y_\omega$", r"$y_a$")):
        for (cutoffs, response), colour in zip(step_runs, LPF_COLOURS):
            axis.plot(
                time_ms,
                response[:, column],
                color=colour,
                label=f"{cutoffs[0]}/{cutoffs[1]} Hz",
                **LPF_LINE,
            )
        axis.axhline(0.9, color="0.45", linewidth=0.8, zorder=1, label="90%")
        axis.set(ylabel=label)
        axis.grid(color="#dddddd", linewidth=0.5)
    axes[-1].set(xlabel=r"$t$ (ms)", xlim=(time_ms[0], 60))
    axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncols=4, frameon=False, fontsize=8)
    save(fig, output, "imu-lpf-step")


def render_imu_figures(output, capture):
    mask = capture.interval(*WINDOW)
    raw = capture.uncalibrated[mask]
    calibrated = capture.calibrated[mask]
    print(f"IMU before calibration: N={len(raw)}, mean={raw.mean(axis=0).tolist()}")
    print(
        f"IMU after calibration: mean={calibrated.mean(axis=0).tolist()}, "
        f"std={calibrated.std(axis=0, ddof=1).tolist()}"
    )
    gyro_bias_figure(output, capture)

    step_time = np.arange(160) * (1_000_000 // SAMPLE_HZ)
    step = np.ones((len(step_time), 6))
    step[0] = 0
    filtered_runs = []
    step_runs = []
    with TemporaryDirectory() as temporary:
        library = firmware_filter(Path(temporary))
        for cutoffs in GYRO_ACCEL_CUTOFFS:
            filtered = replay_filter(
                library, capture.time_us, capture.calibrated, cutoffs, capture.timeout_us
            )
            deviation = filtered[mask].std(axis=0, ddof=1)
            overall = [
                float(np.sqrt(np.mean(values**2))) for values in (deviation[:3], deviation[3:])
            ]
            response = replay_filter(library, step_time, step, cutoffs, capture.timeout_us)
            filtered_runs.append((cutoffs, filtered))
            step_runs.append((cutoffs, response))
            t90 = [
                int(step_time[np.flatnonzero(response[:, col] >= 0.9)[0]] - step_time[1]) / 1000
                for col in (0, 3)
            ]
            print(
                f"IMU LPF {cutoffs} Hz: std={deviation.tolist()}, RMS std={overall}, t90 (ms)={t90}"
            )
            if cutoffs == FIRMWARE_CUTOFFS:
                print(f"Gyro after compensation and LPF (rad/s): {filtered[mask, :3].mean(axis=0)}")
    lpf_time_figure(output, capture, filtered_runs)
    lpf_step_figure(output, step_time, step_runs)

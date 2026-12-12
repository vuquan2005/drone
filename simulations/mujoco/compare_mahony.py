"""Capture F450 IMU samples and compare Mahony settings on identical inputs."""

import argparse
import csv
from itertools import pairwise
import json
import math
import os
from pathlib import Path

import numpy as np

from simulations.controller_bridge.flight_control import FlightControl, StepResult
from simulations.mujoco.commands import ReplayCommands
from simulations.mujoco.imu_noise import read_stationary_noise
from simulations.mujoco.run_f450 import STEP_US, Simulation
from simulations.mujoco.telemetry_log import TRUE_ATTITUDE_COLUMNS, TelemetryLog

MODEL_DIR = Path(__file__).parent / "models"
REPLAY = Path(__file__).parent / "replays" / "pitch-disturbance.csv"
IMU_COLUMNS = ("t_sim_us", *(f"gyro_{a}_radps" for a in "xyz"), *(f"accel_{a}_mps2" for a in "xyz"))
DEFAULT_CONFIGS = ((0.25, 0.0, 0.10), (1.0, 0.0, 0.10), (2.0, 0.0, 0.05))


class CaptureControl(FlightControl):
    def __init__(self, library, writer):
        super().__init__(library)
        self.writer = writer

    def push_imu(self, t_read_us, gyro_radps, accel_mps2):
        super().push_imu(t_read_us, gyro_radps, accel_mps2)
        self.writer.writerow((t_read_us, *gyro_radps, *accel_mps2))


def capture(library, output, replay, model, duration_us):
    with (
        (output / "imu.csv").open("x", newline="") as imu,
        (output / "telemetry.csv").open("x", newline="") as telemetry,
    ):
        writer = csv.writer(imu)
        writer.writerow(IMU_COLUMNS)
        with CaptureControl(library, writer) as control:
            simulation = Simulation(
                control, ReplayCommands(replay), TelemetryLog(telemetry, True), model
            )
            for _ in range(duration_us // STEP_US):
                simulation.advance()
    (output / "capture.json").write_text(
        json.dumps(
            {"model": str(model), "replay": replay.read_text(), "duration_us": duration_us},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def tilt_deg(quaternion, *, flu=False):
    w, x, y, z = quaternion
    down_x = 2 * (x * z - w * y)
    down_y = 2 * (y * z + w * x)
    down_z = 1 - 2 * (x * x + y * y)
    pitch_sine = down_x if flu else -down_x
    return math.degrees(math.atan2(down_y, down_z)), math.degrees(
        math.asin(max(-1, min(1, pitch_sine)))
    )


def read_capture(source):
    with (source / "imu.csv").open(newline="") as stream:
        reader = csv.reader(stream)
        next(reader, None)
        imu = {int(row[0]): tuple(map(float, row[1:])) for row in reader}
    with (source / "telemetry.csv").open(newline="") as stream:
        truth = {
            int(row["t_sim_us"]): tilt_deg(
                tuple(float(row[k]) for k in TRUE_ATTITUDE_COLUMNS), flu=True
            )
            for row in csv.DictReader(stream)
            if all(row[k] for k in TRUE_ATTITUDE_COLUMNS)
        }
    if not imu or not truth:
        raise ValueError("Capture must contain IMU samples and ground-truth attitude")
    return imu, truth


def compare(library, imu, truth, config):
    result = []
    with FlightControl(library, mahony=config) as control:
        for t_us in range(0, max(imu) + STEP_US, STEP_US):
            if t_us in imu:
                sample = imu[t_us]
                control.push_imu(t_us, sample[:3], sample[3:])
            if t_us % 2000 == 0:
                status = control.step(t_us, throttle=0.0, attitude_mode=True)
                # Keep attitude loop timing even when there is no recorded truth at this tick.
                if status in (StepResult.INPUT_UNAVAILABLE, StepResult.ERROR) or t_us not in truth:
                    continue
                tilt = control.get_tilt_sample(t_us)
                if tilt is not None:
                    roll, pitch = tilt_deg(tilt[:4])
                    roll_true, pitch_true = truth[t_us]
                    result.append(
                        (
                            t_us,
                            roll_true,
                            pitch_true,
                            roll,
                            pitch,
                            roll - roll_true,
                            pitch - pitch_true,
                        )
                    )
    return result


def export_plot(runs, path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import pyqtgraph as pg
    from pyqtgraph.exporters import ImageExporter

    app = pg.mkQApp()
    pg.setConfigOption("foreground", "k")
    figure = pg.GraphicsLayoutWidget()
    figure.setBackground("w")
    figure.resize(1200, 760)
    for index, axis in enumerate(("Roll", "Pitch")):
        plot = figure.addPlot(row=index, col=0, title=f"{axis} estimation error")
        plot.setLabel("left", "Estimated − true", units="deg")
        plot.getAxis("left").enableAutoSIPrefix(False)
        plot.setLabel("bottom", "Simulation time", units="s")
        plot.showGrid(x=True, y=True, alpha=0.25)
        plot.addLegend(offset=(10, -10))
        for i, (config, rows) in enumerate(runs):
            kp, ki, window = config
            data = np.asarray(rows)
            plot.plot(
                data[:, 0] / 1e6,
                data[:, 5 + index],
                pen=pg.mkPen(pg.intColor(i, hues=max(6, len(runs)), maxValue=180), width=2),
                name=f"Kp {kp:g}, Ki {ki:g}, accel ±{100 * window:g}%",
            )
    figure.show()
    app.processEvents()
    ImageExporter(figure.scene()).export(str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--input", type=Path, help="reuse imu.csv and telemetry.csv from an earlier capture"
    )
    parser.add_argument("--replay", type=Path, help="command CSV to use for a new capture")
    parser.add_argument(
        "--duration-us", type=int, help="duration of a new capture, default 25000000"
    )
    parser.add_argument(
        "--stationary-imu",
        type=Path,
        help="add zero-mean noise from a stationary imu_raw CSV with sibling config.jsonl",
    )
    parser.add_argument(
        "--config", nargs=3, action="append", type=float, metavar=("KP", "KI", "WINDOW_G")
    )
    args = parser.parse_args()
    if args.input and (args.replay or args.duration_us is not None):
        parser.error("--replay and --duration-us apply only to a new capture")
    duration_us = 25_000_000 if args.duration_us is None else args.duration_us
    if not 0 < duration_us <= 0xFFFFFFFF or duration_us % STEP_US:
        parser.error("--duration-us must be a positive multiple of 250 within uint32")
    configs = args.config or DEFAULT_CONFIGS
    if any(
        not all(map(math.isfinite, (kp, ki, window))) or kp < 0 or ki < 0 or not 0 < window < 1
        for kp, ki, window in configs
    ):
        parser.error(
            "Kp and Ki must be finite and nonnegative, and WINDOW_G must be between 0 and 1"
        )
    noise = read_stationary_noise(args.stationary_imu) if args.stationary_imu else None
    args.output.mkdir(parents=True)
    source = args.input or args.output
    if args.input is None:
        capture(
            args.library,
            source,
            args.replay or REPLAY,
            MODEL_DIR / "f450-asymmetric.xml",
            duration_us,
        )
    imu, truth = read_capture(source)
    noise_metadata = None
    if noise is not None:
        if any(b - a != 1250 for a, b in pairwise(imu)):
            raise ValueError("Stationary noise requires an 800 Hz simulation IMU capture")
        imu = {
            t_us: tuple(values + noise[i % len(noise)])
            for i, (t_us, values) in enumerate(imu.items())
        }
        with (args.output / "imu-noisy.csv").open("x", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(IMU_COLUMNS)
            writer.writerows((t_us, *values) for t_us, values in imu.items())
        noise_metadata = {
            "source": str(args.stationary_imu.resolve()),
            "samples": len(noise),
            "sample_period_us": 1250,
            "mean_removed_per_axis": True,
            "repeated": len(imu) > len(noise),
        }
    columns = (
        "t_sim_us",
        "roll_true_deg",
        "pitch_true_deg",
        "roll_est_deg",
        "pitch_est_deg",
        "roll_error_deg",
        "pitch_error_deg",
    )
    runs = []
    for index, config in enumerate(configs, 1):
        rows = compare(args.library, imu, truth, config)
        if not rows:
            raise ValueError(f"Config {index} produced no aligned attitude estimates")
        runs.append((config, rows))
        with (args.output / f"config-{index}.csv").open("x", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(rows)
    (args.output / "comparison.json").write_text(
        json.dumps(
            {
                "source": str(source.resolve()),
                "stationary_noise": noise_metadata,
                "configs": [
                    {"csv": f"config-{i}.csv", "kp": kp, "ki": ki, "accel_window_g": window}
                    for i, (kp, ki, window) in enumerate(configs, 1)
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    export_plot(runs, args.output / "mahony-error.png")


if __name__ == "__main__":
    main()

"""Render the Chapter 4 figures from the original MuJoCo and STM32 CSV sessions."""

import argparse
import csv
from dataclasses import dataclass
import math
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
import numpy as np

from session_reader import read_session
from telemetry import attitude_degrees

ROOT = Path(__file__).resolve().parents[2]
# Colors from MATLAB's light-theme gem palette.
BLUE = "#0072BD"
ORANGE = "#D95319"
GREEN = "#77AC30"
PURPLE = "#7E2F8E"

BLUE_SOLID_LINE = (BLUE, "-")
SETPOINT_LINE = (ORANGE, (0, (5, 2)))
REQUESTED_LINE = (PURPLE, (0, (4, 1.6, 1.2, 1.6)))
TRUTH_LINE = (GREEN, "-")
CONTROL_LINES = (
    BLUE_SOLID_LINE,
    (ORANGE, "-"),
    TRUTH_LINE,
    (PURPLE, "-"),
)
THROTTLE_LINE = ("#303030", "-")
ANGLE_SYMBOLS = (r"\phi", r"\theta")
RATE_SYMBOLS = ("p", "q", "r")
TIME_LABEL = r"$t$ (s)"
KINDS = ("angle", "rate", "pid", "motor")
TRUTH_COLUMNS = tuple(f"true_q_flu_to_world_{axis}" for axis in "wxyz")


@dataclass(frozen=True)
class Session:
    directory: str
    archive: str
    start: float
    end: float
    segment: int = 1


# These are the exact windows used for the analysis in Chapter 4.
SIMULATIONS = {
    "ideal": (
        Session("raw/mujoco/udp-20261208-230620-407395", "raw.zip", 19, 22),
        Session("raw/mujoco/udp-20261208-212152-2811457", "raw.zip", 46, 53),
    ),
    "nonideal": (
        Session("raw/mujoco/udp-20261209-020956-1522591", "raw.zip", 9, 15),
        Session("raw/mujoco/udp-20261209-025900-1823509", "raw.zip", 23, 31),
    ),
}
EXPERIMENTS = {
    "stand": Session(
        "raw/export/flash_export_20261122_203244_859466/session_25340",
        "raw/archive/raw (1).zip",
        5,
        30,
    ),
    "frame": Session(
        "raw/export/flash_export_20261125_175341_561089/session_11353",
        "raw/archive/raw.zip",
        11,
        17.6,
    ),
    "flight": Session(
        "raw/export/flash_export_20261127_173403_625353/session_26001",
        "raw/archive/raw.zip",
        61.5,
        71.5,
    ),
}


@dataclass
class Run:
    limits: tuple[float, float]
    attitude: np.ndarray | None = None
    rate: np.ndarray | None = None
    truth: np.ndarray | None = None
    throttle: np.ndarray | None = None


def window(points, session, name, *, relative=False):
    data = np.array(points, dtype=float)
    if not len(data) or data[0, 0] > session.start or data[-1, 0] < session.end:
        raise ValueError(f"{session.directory}: {name} does not cover the requested window")
    data = data[(data[:, 0] >= session.start) & (data[:, 0] < session.end)]
    if not np.isfinite(data[:, 1:]).any():
        raise ValueError(f"{session.directory}: no valid {name} samples in the requested window")
    if relative:
        data[:, 0] -= session.start
    return data


def read_truth(path, segment):
    with path.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            if int(row["segment"]) == segment and row.get(TRUTH_COLUMNS[0]):
                q = [float(row[column]) for column in TRUTH_COLUMNS]
                # Express both frames with +Y to the right and +Z down.
                roll, pitch, _ = attitude_degrees((q[0], q[1], -q[2], -q[3]))
                yield int(row["t_sim_us"]) / 1e6, roll, pitch


def load_run(experiments, session, kinds, *, simulation=False, truth=False, throttle=False):
    with TemporaryDirectory() as temporary:
        directory = experiments / session.directory
        if not directory.is_dir():
            directory = Path(temporary)
            with ZipFile(experiments / session.archive) as archive:
                for member in archive.namelist():
                    path = PurePosixPath(member)
                    if path.parent.as_posix() == session.directory and path.suffix == ".csv":
                        (directory / path.name).write_bytes(archive.read(member))
        segments, _ = read_session(directory)
        if session.segment not in segments:
            raise ValueError(f"{session.directory}: segment {session.segment} not found")
        state = segments[session.segment]
        run = Run((session.start, session.end) if simulation else (0, session.end - session.start))
        if kinds & {"angle", "rate"}:
            run.attitude = window(
                state.attitude_control_points, session, "attitude", relative=not simulation
            )
        if kinds & {"rate", "pid", "motor"}:
            run.rate = window(state.rate_points, session, "rate", relative=not simulation)
        if truth and "angle" in kinds:
            run.truth = window(
                list(read_truth(directory / "telemetry.csv", session.segment)),
                session,
                "true attitude",
            )
        if throttle and "motor" in kinds:
            # Receiver uptime is in ms. Use the same MCU origin as the two control streams.
            first_ms = state.control_clock.origin_us / 1000
            run.throttle = window(
                [
                    (
                        ((sample.uptime_ms - first_ms + 2**31) % 2**32 - 2**31) / 1000,
                        min(1, max(0, (sample.ch3_raw - 172) / (1811 - 172))),
                    )
                    for _, sample in state.rc_snapshots
                ],
                session,
                "receiver throttle",
                relative=True,
            )
        return run


def plot(ax, run, ylabel, traces, *, xlabel=TIME_LABEL):
    for data, column, label, style, step in traces:
        color, linestyle = style
        ax.plot(
            data[:, 0],
            data[:, column],
            label=label,
            color=color,
            linestyle=linestyle,
            linewidth=0.95,
            drawstyle="steps-post" if step else "default",
        )
    ax.set(xlim=run.limits, xlabel=xlabel, ylabel=ylabel)
    ax.grid(color="#dddddd", linewidth=0.5)
    ax.tick_params(length=3, labelsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))


def legend(ax):
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(
        handles,
        labels,
        loc="lower right",
        bbox_to_anchor=(1, 1),
        ncols=len(labels),
        frameon=False,
        borderaxespad=0,
        columnspacing=1,
        fontsize=9,
    )


def angle(run, axis):
    symbol = ANGLE_SYMBOLS[axis]
    traces = [
        (run.attitude, 2 + 2 * axis, rf"$\hat{{{symbol}}}$", BLUE_SOLID_LINE, False),
        (run.attitude, 1 + 2 * axis, f"${symbol}_d$", SETPOINT_LINE, True),
    ]
    if run.truth is not None:
        traces.append((run.truth, 1 + axis, f"${symbol}$", TRUTH_LINE, False))
    return f"${symbol}$ (°)", traces


def rate(run, axis):
    symbol = RATE_SYMBOLS[axis]
    traces = [
        (run.rate, 4 + axis, rf"$\hat{{{symbol}}}$", BLUE_SOLID_LINE, False),
        (run.rate, 1 + axis, f"${symbol}_d$", SETPOINT_LINE, True),
    ]
    if axis < 2:
        traces.append(
            (run.attitude, 7 + axis, rf"${symbol}_{{\mathrm{{req}}}}$", REQUESTED_LINE, True)
        )
    return f"${symbol}$ (rad/s)", traces


def pid(run):
    traces = [
        (run.rate, 7 + i, rf"$u_{{\tau,{axis}}}$", CONTROL_LINES[i], False)
        for i, axis in enumerate("xyz")
    ]
    return r"$u_\tau$", traces


def motors(run):
    traces = [
        (run.rate, 10 + i, f"$u_{{f,{i + 1}}}$", style, False)
        for i, style in enumerate(CONTROL_LINES)
    ]
    ylabel = r"$u_f$"
    if run.throttle is not None:
        traces.append((run.throttle, 1, r"$u_{\mathrm{ga}}$", THROTTLE_LINE, True))
        ylabel = r"$u_f, u_{\mathrm{ga}}$"
    return ylabel, traces


def save(fig, output, name):
    FigureCanvasPdf(fig).print_pdf(output / f"{name}.pdf", metadata={"CreationDate": None})


def response(output, name, panels, *, ylim=None):
    shared_time = all(run is panels[0][0] for run, _ in panels)
    height = 1.25 * len(panels) + 0.25 if shared_time else 1.5 * len(panels)
    fig = Figure(figsize=(6.4, height), layout="constrained")
    axes = fig.subplots(len(panels), sharex=shared_time, squeeze=False).ravel()
    for ax, (run, (ylabel, traces)) in zip(axes, panels):
        xlabel = TIME_LABEL if not shared_time or ax is axes[-1] else ""
        plot(ax, run, ylabel, traces, xlabel=xlabel)
        if ylim is not None:
            ax.set_ylim(ylim)
    first_labels = set(axes[0].get_legend_handles_labels()[1])
    shared_legend = all(first_labels.issuperset(ax.get_legend_handles_labels()[1]) for ax in axes)
    for ax in axes[:1] if shared_legend else axes:
        legend(ax)
    save(fig, output, name)


def command_figure(output, simulations):
    fig = Figure(figsize=(6.4, 3.3), layout="constrained")
    axes = fig.subplots(2, 2, sharey=True)
    for row, runs in enumerate(simulations.values()):
        for column, run in enumerate(runs):
            traces = [
                (run.attitude, 1, r"$\phi_d$", BLUE_SOLID_LINE, True),
                (run.attitude, 3, r"$\theta_d$", SETPOINT_LINE, True),
            ]
            ax = axes[row, column]
            plot(
                ax,
                run,
                r"$\phi_d, \theta_d$ (°)" if column == 0 else "",
                traces,
                xlabel=TIME_LABEL if row == 1 else "",
            )
            ax.set(ylim=(-24, 24), yticks=(-20, 0, 20))
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncols=2, frameon=False, fontsize=9)
    save(fig, output, "mujoco-replay-commands")


def simulation_figures(output, simulations, kinds):
    if "angle" in kinds:
        command_figure(output, simulations)

    for condition, runs in simulations.items():
        prefix = f"mujoco-{condition}"
        if "angle" in kinds:
            response(
                output, f"{prefix}-angles", [(run, angle(run, i)) for i, run in enumerate(runs)]
            )
        if "rate" in kinds:
            response(output, f"{prefix}-rates", [(run, rate(run, i)) for i, run in enumerate(runs)])
            response(
                output,
                f"{prefix}-yaw-rate",
                [(run, rate(run, 2)) for run in runs],
                ylim=(-0.0075, 0.0075),
            )
        if "pid" in kinds:
            response(output, f"{prefix}-pid-output", [(run, pid(run)) for run in runs])
        if "motor" in kinds:
            response(output, f"{prefix}-motor-thrust", [(run, motors(run)) for run in runs])


def experiment_figures(output, experiments, kinds, *, report_layout):
    for name, run in experiments.items():
        prefix = f"experiment-{name}"
        if "angle" in kinds:
            response(output, f"{prefix}-angles", [(run, angle(run, i)) for i in range(2)])
        if "rate" in kinds:
            response(output, f"{prefix}-rates", [(run, rate(run, i)) for i in range(3)])
        if report_layout:
            response(output, f"{prefix}-pid-motors", [(run, pid(run)), (run, motors(run))])
        else:
            if "pid" in kinds:
                response(output, f"{prefix}-pid-output", [(run, pid(run))])
            if "motor" in kinds:
                response(output, f"{prefix}-motor-thrust", [(run, motors(run))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiments-dir", type=Path, default=ROOT / "experiments")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "report/figures/ch04")
    parser.add_argument(
        "--kind",
        choices=KINDS,
        nargs="+",
        action="extend",
        help="export only the selected signal groups (default: all Chapter 4 figures)",
    )
    args = parser.parse_args()
    kinds = set(args.kind or KINDS)
    try:
        simulations = {
            model: [
                load_run(
                    args.experiments_dir, session, kinds, simulation=True, truth=model == "nonideal"
                )
                for session in sessions
            ]
            for model, sessions in SIMULATIONS.items()
        }
        experiments = {
            name: load_run(args.experiments_dir, session, kinds, throttle=name == "frame")
            for name, session in EXPERIMENTS.items()
        }
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output_dir) as temporary:
            output = Path(temporary)
            simulation_figures(output, simulations, kinds)
            experiment_figures(output, experiments, kinds, report_layout=args.kind is None)
            for figure in sorted(output.glob("*.pdf")):
                figure.replace(args.output_dir / figure.name)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()

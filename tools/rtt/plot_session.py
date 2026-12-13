"""Plot attitude, rate, PID output or motor commands from one saved session."""

import argparse
import csv
from dataclasses import dataclass
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
import numpy as np

from records import RC_FIELDS, RcCompact
from session_reader import read_session
from telemetry import attitude_degrees

# Colors from MATLAB's light-theme gem palette.
BLUE = "#0072BD"
ORANGE = "#D95319"
GREEN = "#77AC30"
PURPLE = "#7E2F8E"

BLUE_SOLID_LINE = (BLUE, "-")
SETPOINT_LINE = (ORANGE, "-")
REQUESTED_LINE = (PURPLE, "--")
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


@dataclass
class Run:
    limits: tuple[float, float]
    attitude: np.ndarray | None = None
    rate: np.ndarray | None = None
    truth: np.ndarray | None = None
    throttle: np.ndarray | None = None


def read_truth(path, segment):
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        fields = set(reader.fieldnames or ())
        if not fields.intersection(TRUTH_COLUMNS):
            return
        if not fields.issuperset(TRUTH_COLUMNS):
            raise ValueError(f"{path}: incomplete true attitude columns")
        previous_roll = None
        for row in reader:
            if int(row["segment"]) == segment and any(row[column] for column in TRUTH_COLUMNS):
                q = [float(row[column]) for column in TRUTH_COLUMNS]
                if not all(math.isfinite(value) for value in q):
                    raise ValueError(f"{path}: nonfinite true attitude")
                # Change basis on both sides from FLU/+Z up to FRD/+Z down.
                # Conjugation by a half turn about X changes the Y and Z signs.
                roll, pitch, _ = attitude_degrees((q[0], q[1], -q[2], -q[3]))
                time = int(row["t_sim_us"]) / 1e6
                if previous_roll is not None and abs(roll - previous_roll) > 180:
                    yield time, math.nan, pitch
                yield time, roll, pitch
                previous_roll = roll


def read_simulation_throttle(path, segment):
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if "throttle" not in (reader.fieldnames or ()):
            return
        for line, row in enumerate(reader, 2):
            if int(row["segment"]) != segment:
                continue
            if row["throttle"]:
                throttle = float(row["throttle"])
                if not 0 <= throttle <= 1:
                    raise ValueError(f"{path}:{line}: throttle must be in [0, 1]")
                # Use the same sample time as the motor outputs from this row.
                time = int(row["pid_sample_us"] or row["t_sim_us"]) / 1e6
                yield time, throttle
            elif row["event"]:
                yield int(row["t_sim_us"]) / 1e6, math.nan


def read_throttle(state):
    origin = state.control_clock.origin_us
    if origin is None:
        return
    # Match the receiver uptime to the wrapping 32-bit control clock.
    legacy_ch3 = RC_FIELDS.index("ch3_raw")
    for _, sample in state.rc_snapshots:
        stamp = sample[1] * 1000
        delta = (stamp - origin + 2**31) % 2**32 - 2**31
        raw = sample.ch3_raw if isinstance(sample, RcCompact) else sample[legacy_ch3]
        yield delta / 1e6, min(1, max(0, (raw - 172) / (1811 - 172)))


def window(points, source, name, start, end, *, required, require_coverage):
    data = np.array(points, dtype=float)
    if require_coverage:
        # Rows marking resets or gaps break lines but provide no time coverage.
        stamps = data[np.isfinite(data[:, 1:]).any(axis=1), 0] if len(data) else ()
        if (
            not len(stamps)
            or (start is not None and min(stamps) > start)
            or (end is not None and max(stamps) < end)
        ):
            raise ValueError(f"{source}: {name} does not cover the requested window")
    if len(data):
        if start is not None:
            data = data[data[:, 0] >= start]
        if end is not None:
            data = data[data[:, 0] < end]
        if np.isfinite(data[:, 1:]).any():
            return data
    if required:
        raise ValueError(f"{source}: no valid {name} samples in the selected window")
    return None


def load_run(
    directory,
    kinds,
    *,
    segment=1,
    start=None,
    end=None,
    relative=False,
    truth=False,
    throttle=False,
    require_coverage=False,
):
    segments, _ = read_session(directory)
    if segment not in segments:
        raise ValueError(f"{directory}: segment {segment} not found")
    state = segments[segment]
    simulation_csv = directory / "telemetry.csv"
    streams = {}
    if kinds & {"angle", "rate"}:
        streams["attitude"] = window(
            state.attitude_control_points,
            directory,
            "attitude",
            start,
            end,
            required="angle" in kinds,
            require_coverage=require_coverage
            and ("angle" in kinds or bool(state.attitude_control_points)),
        )
    if kinds & {"rate", "pid", "motor"}:
        streams["rate"] = window(
            state.rate_points,
            directory,
            "rate",
            start,
            end,
            required=True,
            require_coverage=require_coverage,
        )
    if truth and "angle" in kinds:
        streams["truth"] = window(
            list(read_truth(simulation_csv, segment)),
            directory,
            "true attitude",
            start,
            end,
            required=require_coverage,
            require_coverage=require_coverage,
        )
    if throttle and "motor" in kinds:
        if simulation_csv.is_file():
            throttle_points = read_simulation_throttle(simulation_csv, segment)
        else:
            throttle_points = read_throttle(state)
        streams["throttle"] = window(
            list(throttle_points),
            directory,
            "throttle",
            start,
            end,
            required=require_coverage,
            require_coverage=require_coverage,
        )
    data = [values for values in streams.values() if values is not None]
    left = start if start is not None else min(values[:, 0].min() for values in data)
    right = end if end is not None else max(values[:, 0].max() for values in data)
    if relative:
        for values in data:
            values[:, 0] -= left
        return Run((0, right - left), **streams)
    return Run((left, right), **streams)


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
    if axis < 2 and run.attitude is not None:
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


def response(output, name, panels, *, ylims=None, figsize=None, sharex=False):
    shared_time = sharex or all(run is panels[0][0] for run, _ in panels)
    figsize = figsize or (6.4, 1.5 * len(panels) + 0.5)
    fig = Figure(figsize=figsize, layout="constrained")
    axes = fig.subplots(len(panels), sharex=shared_time, squeeze=False).ravel()
    for i, (ax, (run, (ylabel, traces))) in enumerate(zip(axes, panels)):
        xlabel = TIME_LABEL if not shared_time or ax is axes[-1] else ""
        plot(ax, run, ylabel, traces, xlabel=xlabel)
        if ylims is not None:
            ax.set_ylim(ylims[i])
    first_labels = set(axes[0].get_legend_handles_labels()[1])
    shared_legend = all(first_labels.issuperset(ax.get_legend_handles_labels()[1]) for ax in axes)
    for ax in axes[:1] if shared_legend else axes:
        legend(ax)
    save(fig, output, name)


def combined_response(output, name, panels, *, ylims=None):
    response(output, name, panels, ylims=ylims, figsize=(7, 1.4 * len(panels) + 0.4), sharex=True)


def session_figures(output, run, kinds, *, combined_name=None):
    figures = (
        ("angle", "angles", (angle, angle)),
        ("rate", "rates", (rate, rate, rate)),
        ("pid", "pid-output", (pid,)),
        ("motor", "motor-thrust", (motors,)),
    )
    combined_panels = []
    for kind, name, renderers in figures:
        if kind not in kinds:
            continue
        panels = []
        for axis, render in enumerate(renderers):
            ylabel, traces = render(run, axis) if kind in {"angle", "rate"} else render(run)
            traces = [trace for trace in traces if np.isfinite(trace[0][:, trace[1]]).any()]
            if traces:
                panels.append((run, (ylabel, traces)))
        if not panels:
            raise ValueError(f"no valid {kind} signals in the selected window")
        if combined_name is None:
            response(output, name, panels)
        else:
            combined_panels.extend(panels)
    if combined_panels:
        combined_response(output, combined_name, combined_panels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--session", type=Path, required=True, help="session directory or telemetry.csv"
    )
    parser.add_argument("--segment", type=int, default=1, help="segment number (default: 1)")
    parser.add_argument("--start", type=float, help="start time in seconds, inclusive")
    parser.add_argument("--end", type=float, help="end time in seconds, exclusive")
    parser.add_argument(
        "--kind",
        choices=KINDS,
        nargs="+",
        action="extend",
        help="signal groups (default: all four)",
    )
    parser.add_argument(
        "--combine", action="store_true", help="export the selected groups as session.pdf"
    )
    parser.add_argument("--output-dir", type=Path, default=Path("plots"))
    args = parser.parse_args()
    if args.segment < 1:
        parser.error("--segment must be positive")
    if not all(math.isfinite(t) for t in (args.start, args.end) if t is not None):
        parser.error("--start and --end must be finite")
    if args.start is not None and args.end is not None and args.start >= args.end:
        parser.error("--start must be less than --end")

    source = args.session
    if source.is_dir():
        directory = source
    elif source.name == "telemetry.csv" and source.is_file():
        directory = source.parent
    else:
        parser.error("--session must be a session directory or a MuJoCo telemetry.csv file")

    simulation = (directory / "telemetry.csv").is_file()
    kinds = set(args.kind or KINDS)
    try:
        run = load_run(
            directory,
            kinds,
            segment=args.segment,
            start=args.start,
            end=args.end,
            truth=simulation,
            throttle=True,
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output_dir) as temporary:
            output = Path(temporary)
            session_figures(output, run, kinds, combined_name="session" if args.combine else None)
            for figure in sorted(output.glob("*.pdf")):
                print(figure.replace(args.output_dir / figure.name))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()

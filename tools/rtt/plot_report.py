"""Render the Chapter 4 figures from the original MuJoCo and STM32 CSV sessions."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from matplotlib.figure import Figure
import numpy as np

from plot_imu_report import WINDOW as IMU_WINDOW, load_imu, render_imu_figures
from plot_session import (
    BLUE_SOLID_LINE,
    KINDS,
    REQUESTED_LINE,
    Run,
    SETPOINT_LINE,
    TRUTH_LINE,
    angle,
    combined_response,
    load_run,
    motors,
    pid,
    rate,
    response,
    save,
    session_figures,
)

ROOT = Path(__file__).resolve().parents[2]
REPORT_FIGURES = ROOT / "report/figures/ch04"


@dataclass(frozen=True)
class Session:
    directory: str
    archive: str
    start: float
    end: float
    segment: int = 1


AXES = ("roll", "pitch")
TUNING_WINDOW = (2, 7.5)
TUNING_DIRECTORY = "raw/mujoco/tuning-f450-20261212"
TUNING_ARCHIVE = "raw/archive/mujoco-tuning-f450-20261212.zip"
TUNING_LINES = (BLUE_SOLID_LINE, TRUTH_LINE, REQUESTED_LINE)
RATE_SWEEP_GAINS = ("0.05", "0.10", "0.15", "0.20", "0.25", "0.35", "0.50", "0.70")
RATE_SWEEP_DIRECTORY = "raw/mujoco/rate-sweep-20261212"
RATE_SWEEP_ARCHIVE = "raw/archive/mujoco-rate-sweep-20261212.zip"
ATTITUDE_CASES = ("low", "baseline", "high")
ATTITUDE_DIRECTORY = "raw/mujoco/attitude-common-kp-20261212"
ATTITUDE_ARCHIVE = "raw/archive/mujoco-attitude-common-kp-20261212.zip"


def tuning_session(directory):
    return Session(f"{TUNING_DIRECTORY}/{directory}", TUNING_ARCHIVE, *TUNING_WINDOW)


def rate_sweep_session(directory):
    return Session(f"{RATE_SWEEP_DIRECTORY}/{directory}", RATE_SWEEP_ARCHIVE, *TUNING_WINDOW)


def attitude_session(directory):
    return Session(f"{ATTITUDE_DIRECTORY}/{directory}", ATTITUDE_ARCHIVE, *TUNING_WINDOW)


def common_pid_session(model, axis):
    return Session(
        f"raw/mujoco/common-pid-ideal-imu-20261213/{model}-{axis}",
        "raw/archive/mujoco-common-pid-ideal-imu-20261213.zip",
        *TUNING_WINDOW,
    )


# These are the exact windows used for the analysis in Chapter 4.
SIMULATIONS = {
    "ideal": tuple(common_pid_session("f450", axis) for axis in AXES),
    "nonideal": tuple(common_pid_session("f450-asymmetric", axis) for axis in AXES),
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
    "moving": Session(
        "raw/export/flash_export_20261218_191712_367053/session_32448",
        "raw/archive/flash-export-20261218-session-32448.zip",
        11,
        21,
    ),
    "flight": Session(
        "raw/export/flash_export_20261218_191712_367053/session_32448",
        "raw/archive/flash-export-20261218-session-32448.zip",
        8.9,
        11.9,
    ),
}

IMU_SESSION = Session("raw/telemetry/telemetry_20261203_133805", "raw.zip", *IMU_WINDOW)


@contextmanager
def session_files(experiments, session, patterns=("*.csv",)):
    directory = experiments / session.directory
    if directory.is_dir():
        yield directory
        return
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        with ZipFile(experiments / session.archive) as archive:
            for member in archive.namelist():
                path = PurePosixPath(member)
                if path.parent.as_posix() == session.directory and any(
                    path.match(pattern) for pattern in patterns
                ):
                    (directory / path.name).write_bytes(archive.read(member))
        yield directory


def load_report_run(experiments, session, kinds, *, simulation=False, truth=False, throttle=False):
    with session_files(experiments, session) as directory:
        return load_run(
            directory,
            kinds,
            segment=session.segment,
            start=session.start,
            end=session.end,
            relative=not simulation,
            truth=truth,
            throttle=throttle,
            require_coverage=True,
        )


def print_rate_metrics(label, rates):
    rmse = []
    settling = []
    overshoot = []
    for i, samples in enumerate(rates):
        command, measured = samples[:, [1 + i, 4 + i]].T
        active = np.isfinite(command) & (command != 0)
        error = measured - command
        rmse.append(np.sqrt(np.mean(error[active] ** 2)))
        for sign in (1, -1):
            pulse = np.flatnonzero(sign * command > 0)
            if not len(pulse) or not np.isfinite(measured[pulse]).all():
                raise ValueError(f"Missing rate-tuning pulse for {label}")
            outside = np.flatnonzero(np.abs(error[pulse]) > 0.1 * np.abs(command[pulse]))
            first = outside[-1] + 1 if len(outside) else 0
            settling.append(
                (samples[pulse[first], 0] - samples[pulse[0], 0]) * 1000
                if first < len(pulse)
                else None
            )
            overshoot.append(np.max(100 * sign * error[pulse] / np.abs(command[pulse])))
    slowest = "not settled" if None in settling else f"{max(settling):.2f} ms"
    print(
        f"Rate Kp {label}: pulse RMSE roll/pitch {rmse[0]:.3f}/{rmse[1]:.3f} rad/s, "
        f"settling {slowest}, overshoot {max(overshoot):.2f}%"
    )


def rate_gain_sweep_metrics(experiments):
    for gain in RATE_SWEEP_GAINS:
        rates = [
            load_report_run(
                experiments,
                rate_sweep_session(f"{gain}-{axis}"),
                {"rate"},
                simulation=True,
            ).rate
            for axis in AXES
        ]
        print_rate_metrics(gain, rates)


def rate_pulse_details(output, panels):
    fig = Figure(figsize=(6.4, 3.9), layout="constrained")
    axes = fig.subplots(2, 2, sharex=True)
    for row_axes, (_, (ylabel, traces)) in zip(axes, panels):
        command, column, _, _, _ = traces[0]
        row_axes[0].set_ylabel(ylabel)
        for axis, sign in zip(row_axes, (1, -1)):
            pulse = np.flatnonzero(sign * command[:, column] > 0)
            if not len(pulse) or pulse[-1] + 1 == len(command):
                raise ValueError("The rate-tuning window must contain each complete command pulse")
            start = command[pulse[0], 0]
            end = (command[pulse[-1] + 1, 0] - start) * 1000
            value = command[pulse[0], column]
            axis.fill_between(
                (0, end),
                value - 0.1 * abs(value),
                value + 0.1 * abs(value),
                color="0.9",
                label="Dải ±10%",
            )
            for i, (data, signal, label, style, step) in enumerate(traces):
                time = (data[:, 0] - start) * 1000
                keep = (time >= -30) & (time <= end + 30)
                colour, linestyle = style
                axis.plot(
                    time[keep],
                    data[keep, signal],
                    color=colour,
                    linestyle=linestyle,
                    linewidth=0.9,
                    label=label if i else "Giá trị đặt",
                    drawstyle="steps-post" if step else "default",
                )
            axis.set_axisbelow(True)
            axis.grid(color="#dddddd", linewidth=0.5)
            axis.tick_params(labelsize=8)
    axes[-1, 0].set(xlim=(-20, 420), xticks=(0, 100, 200, 300, 400))
    fig.supxlabel(r"$t-t_0$ (ms)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncols=5, frameon=False, fontsize=8)
    save(fig, output, "mujoco-tuning-rate-pulses")


def controller_tuning_figure(output, experiments, stage):
    is_rate = stage == "rate"
    cases = RATE_SWEEP_GAINS[:3] if is_rate else ATTITUDE_CASES
    session_for = rate_sweep_session if is_rate else attitude_session
    labels = (
        tuple(f"{gain} s/rad" for gain in cases)
        if is_rate
        else (r"$3.00\,\mathrm{s}^{-1}$", r"$4.14\,\mathrm{s}^{-1}$", r"$5.50\,\mathrm{s}^{-1}$")
    )
    panels = []
    for i, axis in enumerate(AXES):
        runs = [
            load_report_run(
                experiments,
                session_for(f"{condition}-{axis}"),
                {"rate"} if is_rate else {"angle"},
                simulation=True,
                truth=not is_rate,
            )
            for condition in cases
        ]
        run = runs[1]
        if is_rate:
            symbol = ("p", "q")[i]
            unit = "rad/s"
            command_data, command_column = run.rate, 1 + i
            traces = [(trial.rate, 4 + i) for trial in runs]
        else:
            symbol = (r"\phi", r"\theta")[i]
            unit = "°"
            command_data, command_column = run.attitude, 1 + 2 * i
            traces = [(trial.truth, 1 + i) for trial in runs]
        command = (command_data, command_column, "$" + symbol + "_d$", SETPOINT_LINE, True)
        measured = [
            (data, column, label, style, False)
            for (data, column), label, style in zip(traces, labels, TUNING_LINES)
        ]
        panels.append((run, (f"${symbol}$ ({unit})", [command, *measured])))
    response(output, f"mujoco-tuning-{stage}", panels)
    if is_rate:
        rate_pulse_details(output, panels)


def mahony_tuning_figure(output, experiments):
    panels = []
    for axis, symbol in zip(AXES, (r"\phi", r"\theta")):
        traces = []
        with session_files(experiments, tuning_session(f"mahony/{axis}")) as directory:
            for i, (kp, style) in enumerate(zip(("0.25", "1.00", "2.00"), TUNING_LINES), 1):
                data = np.genfromtxt(directory / f"config-{i}.csv", delimiter=",", names=True)
                time = data["t_sim_us"] / 1e6
                start, end = TUNING_WINDOW
                keep = (start <= time) & (time < end)
                error = np.column_stack((time[keep], data[f"{axis}_error_deg"][keep]))
                if not len(error) or not np.isfinite(error).all():
                    raise ValueError(f"Invalid Mahony error samples for {axis}, Kp={kp}")
                traces.append((error, 1, "$" + kp + r"\,\mathrm{s}^{-1}$", style, False))
        panels.append((Run(TUNING_WINDOW), (f"$\\hat{{{symbol}}}-{symbol}$ (°)", traces)))
    response(output, "mujoco-tuning-mahony", panels)


def command_figure(output, runs):
    panels = []
    for run in runs:
        traces = [
            (run.attitude, 1, r"$\phi_d$", BLUE_SOLID_LINE, True),
            (run.attitude, 3, r"$\theta_d$", SETPOINT_LINE, True),
        ]
        panels.append((run, (r"$\phi_d, \theta_d$ (°)", traces)))
    response(output, "mujoco-replay-commands", panels, ylims=[(-15, 15)] * len(panels))


def combined_simulation_figures(output, simulations, kinds):
    renderers = {
        "angle": angle,
        "rate": rate,
        "pid": lambda run, axis: pid(run),
        "motor": lambda run, axis: motors(run),
    }
    panels = {
        f"mujoco-{condition}-{axis_name}": [
            (kind, run, renderers[kind](run, axis)) for kind in KINDS if kind in kinds
        ]
        for condition, runs in simulations.items()
        for axis, (axis_name, run) in enumerate(zip(AXES, runs))
    }
    limits = {"angle": (-15, 15)}
    for kind in kinds - {"angle"}:
        values = np.concatenate(
            [
                data[:, column]
                for trial_panels in panels.values()
                for group, _, (_, traces) in trial_panels
                if group == kind
                for data, column, *_ in traces
            ]
        )
        values = values[np.isfinite(values)]
        if not len(values):
            raise ValueError(f"no finite MuJoCo {kind} signals in the selected window")
        lower, upper = values.min(), values.max()
        margin = 0.05 * (upper - lower or abs(upper) or 1)
        limits[kind] = (lower - margin, upper + margin)

    for name, trial_panels in panels.items():
        combined_response(
            output,
            name,
            [(run, panel) for _, run, panel in trial_panels],
            ylims=[limits[kind] for kind, _, _ in trial_panels],
        )


def simulation_figures(output, simulations, kinds, *, report_layout, combine):
    for axis, ideal, nonideal in zip(
        ("roll", "pitch"), simulations["ideal"], simulations["nonideal"]
    ):
        if "angle" in kinds and not np.array_equal(
            ideal.attitude[:, [0, 1, 3]], nonideal.attitude[:, [0, 1, 3]], equal_nan=True
        ):
            raise ValueError(f"MuJoCo {axis} trials have different angle commands or timestamps")
        if "motor" in kinds and not np.array_equal(
            ideal.throttle, nonideal.throttle, equal_nan=True
        ):
            raise ValueError(f"MuJoCo {axis} trials have different throttle commands or timestamps")
    if not report_layout:
        if "angle" in kinds:
            command_figure(output, simulations["ideal"])
        if "rate" in kinds:
            for condition, runs in simulations.items():
                response(
                    output,
                    f"mujoco-{condition}-yaw-rate",
                    [(run, rate(run, 2)) for run in runs],
                    ylims=[(-0.0075, 0.0075)] * len(runs),
                )
    if combine:
        combined_simulation_figures(output, simulations, kinds)
        return

    for condition, runs in simulations.items():
        prefix = f"mujoco-{condition}"
        if "angle" in kinds:
            response(
                output,
                f"{prefix}-angles",
                [(run, angle(run, i)) for i, run in enumerate(runs)],
                ylims=[(-15, 15)] * len(runs),
            )
        if "rate" in kinds and (not report_layout or condition == "nonideal"):
            response(output, f"{prefix}-rates", [(run, rate(run, i)) for i, run in enumerate(runs)])
        if not report_layout and "pid" in kinds:
            response(output, f"{prefix}-pid-output", [(run, pid(run)) for run in runs])
        if "motor" in kinds:
            response(output, f"{prefix}-motor-thrust", [(run, motors(run)) for run in runs])


def experiment_figures(output, experiments, kinds, *, report_layout, combine):
    for name, run in experiments.items():
        prefix = f"experiment-{name}"
        if combine:
            selected = kinds & {"angle", "motor"} if report_layout and name == "moving" else kinds
            session_figures(output, run, selected, combined_name=prefix)
            continue
        if "angle" in kinds:
            response(output, f"{prefix}-angles", [(run, angle(run, i)) for i in range(2)])
        if report_layout and name == "moving":
            response(output, f"{prefix}-motor-thrust", [(run, motors(run))])
            continue
        if "rate" in kinds:
            response(output, f"{prefix}-rates", [(run, rate(run, i)) for i in range(3)])
        if report_layout:
            response(output, f"{prefix}-pid-motors", [(run, pid(run)), (run, motors(run))])
        else:
            if "pid" in kinds:
                response(output, f"{prefix}-pid-output", [(run, pid(run))])
            if "motor" in kinds:
                response(output, f"{prefix}-motor-thrust", [(run, motors(run))])


def report_figure_group(name):
    if name.startswith(("imu-", "mujoco-tuning-mahony")):
        return "imu"
    if name.startswith("mujoco-"):
        return "simulation"
    if name.startswith(("experiment-stand", "experiment-frame")):
        return "gimbal"
    return "flight"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiments-dir", type=Path, default=ROOT / "experiments")
    parser.add_argument("--output-dir", type=Path, default=REPORT_FIGURES)
    parser.add_argument(
        "--kind",
        choices=(*KINDS, "imu"),
        nargs="+",
        action="extend",
        help="export only the selected signal groups (default: all Chapter 4 figures)",
    )
    parser.add_argument(
        "--combine",
        action=argparse.BooleanOptionalAction,
        help="combine signal groups into one PDF per STM32 or MuJoCo trial",
    )
    args = parser.parse_args()
    report_layout = args.kind is None
    combine = report_layout if args.combine is None else args.combine
    kinds = set(args.kind or (*KINDS, "imu"))
    imu_requested = "imu" in kinds
    kinds.discard("imu")
    simulation_kinds = kinds - {"pid"} if report_layout else kinds
    try:
        simulations = (
            {
                model: [
                    load_report_run(
                        args.experiments_dir,
                        session,
                        (
                            simulation_kinds - {"rate"}
                            if report_layout and not combine and model == "ideal"
                            else simulation_kinds
                        ),
                        simulation=True,
                        truth=True,
                        throttle=True,
                    )
                    for session in sessions
                ]
                for model, sessions in SIMULATIONS.items()
            }
            if kinds
            else {}
        )
        experiments = (
            {
                name: load_report_run(args.experiments_dir, session, kinds, throttle=True)
                for name, session in EXPERIMENTS.items()
            }
            if kinds
            else {}
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        report_destination = args.output_dir.resolve() == REPORT_FIGURES
        with TemporaryDirectory(dir=args.output_dir) as temporary:
            output = Path(temporary)
            if not report_layout and "rate" in kinds:
                controller_tuning_figure(output, args.experiments_dir, "rate")
                rate_gain_sweep_metrics(args.experiments_dir)
            if "angle" in kinds:
                mahony_tuning_figure(output, args.experiments_dir)
            if not report_layout and "angle" in kinds:
                controller_tuning_figure(output, args.experiments_dir, "attitude")
            if kinds:
                simulation_figures(
                    output,
                    simulations,
                    simulation_kinds,
                    report_layout=report_layout,
                    combine=combine,
                )
                experiment_figures(
                    output, experiments, kinds, report_layout=report_layout, combine=combine
                )
            if imu_requested:
                with session_files(
                    args.experiments_dir, IMU_SESSION, ("imu_raw_*.csv", "config.jsonl")
                ) as directory:
                    capture = load_imu(directory)
                render_imu_figures(output, capture)
            figures = sorted(output.glob("*.pdf"))
            for figure in figures:
                destination = args.output_dir
                if report_destination:
                    destination /= report_figure_group(figure.stem)
                    destination.mkdir(exist_ok=True)
                figure.replace(destination / figure.name)
        print(f"Wrote {len(figures)} PDF figures to {args.output_dir}")
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()

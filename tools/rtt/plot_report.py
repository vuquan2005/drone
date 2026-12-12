"""Render the Chapter 4 figures from the original MuJoCo and STM32 CSV sessions."""

import argparse
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from matplotlib.figure import Figure

from plot_session import (
    BLUE_SOLID_LINE,
    KINDS,
    SETPOINT_LINE,
    TIME_LABEL,
    angle,
    load_run,
    motors,
    pid,
    plot,
    rate,
    response,
    save,
)

ROOT = Path(__file__).resolve().parents[2]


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


def load_report_run(experiments, session, kinds, *, simulation=False, truth=False, throttle=False):
    with TemporaryDirectory() as temporary:
        directory = experiments / session.directory
        if not directory.is_dir():
            directory = Path(temporary)
            with ZipFile(experiments / session.archive) as archive:
                for member in archive.namelist():
                    path = PurePosixPath(member)
                    if path.parent.as_posix() == session.directory and path.suffix == ".csv":
                        (directory / path.name).write_bytes(archive.read(member))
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
                load_report_run(
                    args.experiments_dir,
                    session,
                    kinds,
                    simulation=True,
                    truth=model == "nonideal",
                    throttle=True,
                )
                for session in sessions
            ]
            for model, sessions in SIMULATIONS.items()
        }
        experiments = {
            name: load_report_run(args.experiments_dir, session, kinds, throttle=name == "frame")
            for name, session in EXPERIMENTS.items()
        }
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output_dir) as temporary:
            output = Path(temporary)
            simulation_figures(output, simulations, kinds)
            experiment_figures(output, experiments, kinds, report_layout=args.kind is None)
            figures = sorted(output.glob("*.pdf"))
            for figure in figures:
                figure.replace(args.output_dir / figure.name)
        print(f"Wrote {len(figures)} PDF figures to {args.output_dir}")
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()

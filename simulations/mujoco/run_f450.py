"""Run the F450 with the host flight controller and record its response."""

import argparse
from contextlib import ExitStack
import json
import math
from pathlib import Path
from queue import Empty, SimpleQueue
import socket
from time import monotonic, sleep

import mujoco
import numpy as np

from simulations.controller_bridge.flight_control import FlightControl, StepResult
from simulations.mujoco.commands import ReplayCommands, UdpCommands
from simulations.mujoco.flight_overlay import set_initial_camera, update_flight_overlay
from simulations.mujoco.imu_noise import (
    DEFAULT_IMU_NOISE,
    read_default_noise,
    read_stationary_noise,
)

from simulations.mujoco.telemetry_log import (
    MOTOR_COLUMNS,
    TILT_COLUMNS,
    TRUE_ATTITUDE_COLUMNS,
    TelemetryLog,
)

STEP_US = 250
FRD = np.array([1, -1, -1])
DEFAULT_MODEL = Path(__file__).parent / "models" / "f450.xml"


class Simulation:
    def __init__(self, control, commands, log, model_path=DEFAULT_MODEL, *, imu_noise=None):
        self.model = mujoco.MjModel.from_xml_path(str(model_path))
        self.model.opt.timestep = STEP_US / 1_000_000
        self.data = mujoco.MjData(self.model)
        self.control = control
        self.commands = commands
        self.log = log
        self.imu_noise = imu_noise
        self.body_id = self.model.body("frame").id
        self.body_velocity = np.empty(6)
        self.motor_ids = [self.model.actuator(f"thrust_{i}").id for i in range(1, 5)]
        self.max_thrust = self.model.actuator_ctrlrange[self.motor_ids, 1]
        self.segment = 0
        self.tick = 0
        self.has_output = False
        self.reset()

    def stop(self, event):
        fields = {}
        if self.has_output:
            fields = {"event": event, **dict.fromkeys(MOTOR_COLUMNS, 0)}
        self.has_output = False
        self.control.reset_controller()
        self.data.ctrl[:] = 0
        return fields

    def stop_and_log(self, event):
        self.log.write(self.tick * STEP_US, self.segment, self.stop(event))

    def reset(self):
        self.stop_and_log("reset")
        self.segment += 1
        self.tick = 0
        self.control.invalidate_imu()
        self.commands.clear()
        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)

    def update_control(self, t_us):
        command, source = self.commands.read(t_us)
        result = self.control.step(
            t_us,
            throttle=command.throttle,
            rate_radps=command.rate_radps,
            tilt_rad=command.tilt_rad or (0.0, 0.0),
            attitude_mode=command.tilt_rad is not None,
            valid=command.enable,
        )
        if not command.enable:
            reason = source if source in ("timeout", "no_command") else "disabled"
            return self.stop(reason)
        if result in (StepResult.INPUT_UNAVAILABLE, StepResult.ERROR):
            return self.stop(result.name.lower())
        tilt = self.control.get_tilt_sample(t_us) if command.tilt_rad is not None else None
        fields = {}
        if tilt is not None:
            fields.update(zip(TILT_COLUMNS, tilt))
            fields.update(zip(TRUE_ATTITUDE_COLUMNS, self.data.xquat[self.body_id]))
        if result != StepResult.OUTPUT_READY:
            return fields
        sample = self.control.get_rate_sample()
        if sample is None:
            raise RuntimeError("Controller reported output without a rate sample")
        motors = np.clip(np.asarray(sample.motors_q15) / 32768, 0, 1)
        self.data.ctrl[self.motor_ids] = motors * self.max_thrust
        self.has_output = True
        mujoco.mj_objectVelocity(
            self.model,
            self.data,
            mujoco.mjtObj.mjOBJ_BODY,
            self.body_id,
            self.body_velocity,
            1,
        )
        true_rate = self.body_velocity[:3] * FRD
        fields.update(self.log.rate_fields(sample, command, source, motors, true_rate, self.data))
        return fields

    def advance(self):
        t_us = self.tick * STEP_US
        imu_due = self.tick % 5 == 0
        control_due = self.tick % 8 == 0
        if imu_due or control_due:
            # Evaluate sensors and contacts at the current simulation timestamp.
            mujoco.mj_forward(self.model, self.data)
        if imu_due:
            gyro = self.data.sensor("imu_gyro").data * FRD
            accel = self.data.sensor("imu_accel").data * FRD
            if self.imu_noise is not None:
                sample = self.imu_noise[(self.tick // 5) % len(self.imu_noise)]
                gyro += sample[:3]
                accel += sample[3:]
            self.control.push_imu(t_us, gyro, accel)
        if control_due:
            self.log.write(t_us, self.segment, self.update_control(t_us))
        mujoco.mj_step(self.model, self.data)
        self.tick += 1


def run(sim, window, keys, limit):
    realtime = window is not None or isinstance(sim.commands, UdpCommands)
    running = window is None
    epoch = monotonic()
    while window is None or window.is_running():
        while True:
            try:
                key = keys.get_nowait()
            except Empty:
                break
            if key == ord("R"):
                running = False
                sim.reset()
            elif key == ord("P"):
                running = not running
                if not running:
                    sim.stop_and_log("pause")
                if isinstance(sim.commands, UdpCommands):
                    sim.commands.read(0)
                    sim.commands.clear()
                epoch = monotonic() - sim.tick * STEP_US / 1_000_000
        if running:
            # Use 16/17 ms batches and pace them against the simulation clock.
            next_frame = (sim.tick * 60 * STEP_US) // 1_000_000 + 1
            target = (next_frame * 1_000_000 + 60 * STEP_US - 1) // (60 * STEP_US)
            for _ in range(sim.tick, min(limit, target)):
                sim.advance()
            if sim.tick >= limit:
                if window is not None:
                    update_flight_overlay(window, sim.data, False)
                    window.sync()
                break
            if realtime:
                sleep(max(0.0, epoch + sim.tick * STEP_US / 1_000_000 - monotonic()))
        else:
            if isinstance(sim.commands, UdpCommands):
                sim.commands.read(0)
                sim.commands.clear()
            sleep(1 / 60)
        if window is not None:
            update_flight_overlay(window, sim.data, running)
            window.sync()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--session-dir", type=Path)
    output.add_argument("--csv", type=Path)
    parser.add_argument("--log-state", action="store_true")
    parser.add_argument("--replay", type=Path)
    noise_args = parser.add_mutually_exclusive_group()
    noise_args.add_argument(
        "--stationary-imu",
        type=Path,
        help="override the built-in noise with a stationary imu_raw CSV",
    )
    noise_args.add_argument("--ideal-imu", action="store_true", help="disable measured IMU noise")
    parser.add_argument("--mahony", nargs=3, type=float, metavar=("KP", "KI", "WINDOW_G"))
    for gain in ("kp", "ki", "kd"):
        parser.add_argument(f"--rate-{gain}", nargs=3, type=float, metavar=("ROLL", "PITCH", "YAW"))
    parser.add_argument("--attitude-kp", type=float)
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--duration-us", type=int, default=10_000_000)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    if not 0 < args.duration_us <= 0xFFFFFFFF or args.duration_us % STEP_US:
        parser.error("--duration-us must be a positive multiple of 250 within uint32")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")
    if args.mahony is not None:
        kp, ki, window_g = args.mahony
        if not all(map(math.isfinite, args.mahony)) or min(kp, ki) < 0 or not 0 < window_g < 1:
            parser.error("--mahony requires nonnegative KP and KI and 0 < WINDOW_G < 1")
    rate_gains = {}
    for gain in ("kp", "ki", "kd"):
        values = getattr(args, f"rate_{gain}")
        if values is not None:
            if not all(math.isfinite(value) and value >= 0 for value in values):
                parser.error(f"--rate-{gain} requires three finite, nonnegative gains")
            rate_gains[gain] = values
    if args.attitude_kp is not None and not (
        math.isfinite(args.attitude_kp) and args.attitude_kp > 0
    ):
        parser.error("--attitude-kp requires a finite, positive gain")
    if args.ideal_imu:
        imu_noise = None
    elif args.stationary_imu is not None:
        imu_noise = read_stationary_noise(args.stationary_imu)
    else:
        imu_noise = read_default_noise()
    keys = SimpleQueue()
    with ExitStack() as stack:
        control = stack.enter_context(
            FlightControl(
                args.library, mahony=args.mahony, attitude_kp=args.attitude_kp, **rate_gains
            )
        )
        if args.replay:
            commands = ReplayCommands(args.replay)
        else:
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind(("127.0.0.1", args.port))
            sock.setblocking(False)
            commands = UdpCommands(sock)
        csv_path = args.csv
        if args.session_dir:
            args.session_dir.mkdir(parents=True)
            csv_path = args.session_dir / "telemetry.csv"
        stream = stack.enter_context(csv_path.open("x", newline="", encoding="utf-8"))
        log = TelemetryLog(stream, args.log_state)
        sim = Simulation(control, commands, log, args.model, imu_noise=imu_noise)
        config = {
            "schema_version": 1,
            "source": "mujoco",
            "model": args.model.name,
            "center_of_mass_flu_m": sim.model.body_ipos[sim.body_id].tolist(),
            "motor_max_thrust_n": sim.max_thrust.tolist(),
            "physics_step_us": STEP_US,
            "imu_period_us": 5 * STEP_US,
            "bridge_call_period_us": 8 * STEP_US,
            "duration_us": args.duration_us,
            "controller": control.config,
            "initial_qpos": sim.data.qpos.tolist(),
            "initial_qvel": sim.data.qvel.tolist(),
        }
        if args.mahony is not None:
            config["mahony"] = {"kp": kp, "ki": ki, "accel_window_g": window_g}
        if args.attitude_kp is not None:
            config["attitude_kp_per_s"] = args.attitude_kp
        if imu_noise is not None:
            noise_source = args.stationary_imu or DEFAULT_IMU_NOISE
            config["stationary_noise"] = {
                "source": str(noise_source.resolve()),
                "samples": len(imu_noise),
                "sample_period_us": 5 * STEP_US,
                "mean_removed_per_axis": True,
                "start_index": 0,
                "repeat": True,
            }
        else:
            config["stationary_noise"] = None
        if args.replay:
            config["replay"] = args.replay.read_text(encoding="utf-8")
        else:
            config["udp_port"] = args.port
        with csv_path.with_suffix(".json").open("x", encoding="utf-8") as metadata:
            json.dump(config, metadata, indent=2)
            metadata.write("\n")
        window = None
        if not args.headless:
            from mujoco import viewer

            window = stack.enter_context(
                viewer.launch_passive(sim.model, sim.data, key_callback=keys.put)
            )
            set_initial_camera(window, sim.model, sim.data)
            print("P: run or pause | R: reset and pause", flush=True)
        try:
            run(sim, window, keys, args.duration_us // STEP_US)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

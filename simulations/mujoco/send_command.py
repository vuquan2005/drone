"""Send a fixed setpoint or Linux joystick input to the MuJoCo runner."""

import argparse
from contextlib import ExitStack
from dataclasses import asdict
from itertools import repeat
import json
import math
import os
import socket
import struct
import sys
from time import monotonic, sleep

from simulations.mujoco.commands import Command, DISABLED, MAX_TILT_RAD

JOYSTICK_EVENT = struct.Struct("=IhBB")


def axis_value(value, deadzone):
    value = max(-1.0, value / 32767)
    magnitude = max(0.0, abs(value) - deadzone) / (1 - deadzone)
    return magnitude if value >= 0 else -magnitude


def joystick_commands(
    device,
    axes,
    throttle_axis,
    enable_button,
    invert,
    deadzone,
    attitude,
    edgetx_t20=False,
    preview=False,
):
    positions = {}
    buttons = {}
    while True:
        changed = False
        while True:
            try:
                event = os.read(device, JOYSTICK_EVENT.size)
            except BlockingIOError:
                break
            if not event:
                raise OSError("Joystick disconnected")
            _, value, kind, index = JOYSTICK_EVENT.unpack(event)
            kind &= 0x7F  # Include the initial state events from Linux joydev.
            if kind == 1:
                buttons[index] = bool(value)
                changed = True
            elif kind == 2:
                positions[index] = value
                changed = True
        if preview and changed:
            print(json.dumps({"axes": positions, "buttons": buttons}, sort_keys=True), flush=True)
        if edgetx_t20:
            # DA-Drone routes SC to CH6 in Classic USB mode.
            enabled = 5 in positions
            use_attitude = positions.get(5, 0) >= -16383
        else:
            enabled = buttons.get(enable_button, False)
            use_attitude = attitude
        if not enabled or not all(axis in positions for axis in (*axes, throttle_axis)):
            yield DISABLED
            continue
        roll, pitch, yaw = (
            (-1 if name in invert else 1) * axis_value(positions[axis], deadzone)
            for name, axis in zip(("roll", "pitch", "yaw"), axes)
        )
        throttle = axis_value(positions[throttle_axis], 0)
        if "throttle" in invert:
            throttle = -throttle
        if use_attitude:
            tilt = (roll * MAX_TILT_RAD, pitch * MAX_TILT_RAD)
            rates = (0.0, 0.0, yaw * 1.5)
        else:
            tilt = None
            rates = (roll * 1.5, pitch * 1.5, yaw * 1.5)
        yield Command(True, (throttle + 1) / 2, rates, tilt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=9000)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--throttle", type=float)
    source.add_argument("--joystick", metavar="DEVICE")
    parser.add_argument("--rates", type=float, nargs=3, default=(0.0, 0.0, 0.0))
    parser.add_argument("--attitude", action="store_true", help="Map joystick roll/pitch to angles")
    parser.add_argument(
        "--edgetx-t20", action="store_true", help="Use the DA-Drone Classic USB channel layout"
    )
    parser.add_argument(
        "--preview", action="store_true", help="Print changed joystick commands without sending UDP"
    )
    parser.add_argument("--tilt-deg", type=float, nargs=2, metavar=("ROLL", "PITCH"))
    parser.add_argument("--duration", type=float, default=3.0, help="Seconds in fixed command mode")
    parser.add_argument("--axes", type=int, nargs=3, default=(3, 4, 0), metavar="AXIS")
    parser.add_argument("--throttle-axis", type=int, default=1)
    parser.add_argument("--enable-button", type=int, default=0)
    parser.add_argument("--invert", nargs="*", choices=("roll", "pitch", "yaw", "throttle"))
    parser.add_argument("--deadzone", type=float, default=0.05)
    args = parser.parse_args()
    if args.joystick and sys.platform != "linux":
        parser.error("--joystick requires Linux joydev; use virtual_joystick on this platform")
    if (args.edgetx_t20 or args.preview) and not args.joystick:
        parser.error("--edgetx-t20 and --preview require --joystick")
    if args.edgetx_t20 and args.attitude:
        parser.error("With --edgetx-t20, SC selects rate or attitude")
    if args.attitude and not args.joystick:
        parser.error("Use --tilt-deg for a fixed attitude command")
    if args.tilt_deg is not None and args.joystick:
        parser.error("Use --attitude for joystick attitude commands")
    if not 1 <= args.port <= 65535 or not 0 <= args.deadzone < 1:
        parser.error("Invalid port or deadzone")
    if not math.isfinite(args.duration) or args.duration <= 0:
        parser.error("--duration must be positive and finite")
    address = ("127.0.0.1", args.port)

    with ExitStack() as stack:
        if not args.preview:
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))

        def send(command):
            sock.sendto(json.dumps(asdict(command)).encode("utf-8"), address)

        if args.joystick:
            device = os.open(args.joystick, os.O_RDONLY | os.O_NONBLOCK)
            stack.callback(os.close, device)
            commands = joystick_commands(
                device,
                (0, 1, 3) if args.edgetx_t20 else args.axes,
                2 if args.edgetx_t20 else args.throttle_axis,
                args.enable_button,
                args.invert if args.invert is not None else ("pitch",) if args.edgetx_t20 else (),
                args.deadzone,
                args.attitude,
                args.edgetx_t20,
                args.preview,
            )
            deadline = float("inf")
        else:
            try:
                tilt = None if args.tilt_deg is None else tuple(map(math.radians, args.tilt_deg))
                command = Command(True, args.throttle, tuple(args.rates), tilt)
            except ValueError as error:
                parser.error(str(error))
            commands = repeat(command)
            deadline = monotonic() + args.duration
        previous = None
        try:
            while monotonic() < deadline:
                command = next(commands)
                if args.preview:
                    if command != previous:
                        print(json.dumps(asdict(command)), flush=True)
                        previous = command
                else:
                    send(command)
                sleep(0.02)
        except KeyboardInterrupt:
            pass
        finally:
            if not args.preview:
                send(DISABLED)


if __name__ == "__main__":
    main()

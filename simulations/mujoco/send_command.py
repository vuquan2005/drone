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
from time import monotonic, sleep

from simulations.mujoco.commands import Command, DISABLED, MAX_TILT_RAD

JOYSTICK_EVENT = struct.Struct("=IhBB")


def axis_value(value, deadzone):
    value = max(-1.0, value / 32767)
    magnitude = max(0.0, abs(value) - deadzone) / (1 - deadzone)
    return magnitude if value >= 0 else -magnitude


def joystick_commands(device, axes, throttle_axis, enable_button, invert, deadzone, attitude):
    positions = {}
    buttons = {}
    while True:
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
            elif kind == 2:
                positions[index] = value
        if not buttons.get(enable_button) or not all(
            axis in positions for axis in (*axes, throttle_axis)
        ):
            yield DISABLED
            continue
        roll, pitch, yaw = (
            (-1 if name in invert else 1) * axis_value(positions[axis], deadzone)
            for name, axis in zip(("roll", "pitch", "yaw"), axes)
        )
        throttle = axis_value(positions[throttle_axis], 0)
        if "throttle" in invert:
            throttle = -throttle
        if attitude:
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
    parser.add_argument("--tilt-deg", type=float, nargs=2, metavar=("ROLL", "PITCH"))
    parser.add_argument("--duration", type=float, default=3.0, help="Seconds in fixed command mode")
    parser.add_argument("--axes", type=int, nargs=3, default=(3, 4, 0), metavar="AXIS")
    parser.add_argument("--throttle-axis", type=int, default=1)
    parser.add_argument("--enable-button", type=int, default=0)
    parser.add_argument(
        "--invert", nargs="*", choices=("roll", "pitch", "yaw", "throttle"), default=[]
    )
    parser.add_argument("--deadzone", type=float, default=0.05)
    args = parser.parse_args()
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
        sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))

        def send(command):
            sock.sendto(json.dumps(asdict(command)).encode("utf-8"), address)

        if args.joystick:
            device = os.open(args.joystick, os.O_RDONLY | os.O_NONBLOCK)
            stack.callback(os.close, device)
            commands = joystick_commands(
                device,
                args.axes,
                args.throttle_axis,
                args.enable_button,
                args.invert,
                args.deadzone,
                args.attitude,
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
        try:
            while monotonic() < deadline:
                send(next(commands))
                sleep(0.02)
        except KeyboardInterrupt:
            pass
        finally:
            send(DISABLED)


if __name__ == "__main__":
    main()

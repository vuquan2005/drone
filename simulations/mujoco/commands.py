"""Setpoints for the local simulator command channel and replay files."""

import csv
from dataclasses import dataclass
import json
import math
import socket
from time import monotonic

MAX_TILT_RAD = math.radians(20)


@dataclass(frozen=True)
class Command:
    enable: bool
    throttle: float
    rate_radps: tuple[float, float, float]
    tilt_rad: tuple[float, float] | None = None

    def __post_init__(self):
        if (
            type(self.enable) is not bool
            or len(self.rate_radps) != 3
            or not all(
                type(value) in (int, float) and math.isfinite(value)
                for value in (self.throttle, *self.rate_radps)
            )
            or not 0 <= self.throttle <= 1
            or any(abs(value) > 1.5 for value in self.rate_radps)
        ):
            raise ValueError("Expected enable, throttle in [0, 1], and three rates in ±1.5 rad/s")
        if self.tilt_rad is not None and (
            len(self.tilt_rad) != 2
            or not all(
                type(value) in (int, float) and abs(value) <= MAX_TILT_RAD
                for value in self.tilt_rad
            )
            or self.rate_radps[:2] != (0, 0)
        ):
            raise ValueError("Attitude requires two angles in ±20° and zero roll/pitch rates")


DISABLED = Command(False, 0.0, (0.0, 0.0, 0.0))


class UdpCommands:
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.clear()

    def clear(self):
        self.latest = DISABLED
        self.received_at = None

    def read(self, _t_us):
        for _ in range(256):
            try:
                packet = self.sock.recv(4096)
            except BlockingIOError:
                break
            try:
                payload = json.loads(packet)
                tilt = payload.get("tilt_rad") if isinstance(payload, dict) else None
                command = Command(
                    payload["enable"],
                    payload["throttle"],
                    tuple(payload["rate_radps"]),
                    None if tilt is None else tuple(tilt),
                )
            except (ValueError, TypeError, KeyError, OverflowError):
                continue
            self.latest = command
            self.received_at = monotonic()
        if self.received_at is None:
            return DISABLED, "no_command"
        if monotonic() - self.received_at > 0.250:
            return DISABLED, "timeout"
        return self.latest, "udp"


class ReplayCommands:
    def __init__(self, path):
        self.rows = []
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                t_us = int(row["t_sim_us"])
                if t_us < 0 or (self.rows and t_us <= self.rows[-1][0]):
                    raise ValueError(
                        "Replay timestamps must be nonnegative and strictly increasing"
                    )
                enable = {"0": False, "1": True}[row["enable"]]
                tilt_fields = (row.get("roll_rad"), row.get("pitch_rad"))
                if any(value not in (None, "") for value in tilt_fields):
                    tilt = tuple(float(value or "") for value in tilt_fields)
                    rates = (0.0, 0.0, float(row["yaw_radps"]))
                else:
                    tilt = None
                    rates = tuple(float(row[f"{axis}_radps"]) for axis in ("roll", "pitch", "yaw"))
                self.rows.append((t_us, Command(enable, float(row["throttle"]), rates, tilt)))
        self.clear()

    def clear(self):
        self.index = 0
        self.latest = DISABLED

    def read(self, t_us):
        while self.index < len(self.rows) and self.rows[self.index][0] <= t_us:
            self.latest = self.rows[self.index][1]
            self.index += 1
        return self.latest, "replay"

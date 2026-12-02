"""Capture and display Arduino thrust-test telemetry on Linux."""

import argparse
import csv
import os
import select
import sys
from datetime import datetime, timezone
from pathlib import Path

BAUD_RATE = 115200
HEADER = ("time_ms", "pwm_us", "raw", "tare_raw", "force_N")
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "experiments/raw/thrust"
COMMANDS = {"s": b"s", "t": b"t", "0": b"0", "x": b"x"}


def parse_sample(line):
    fields = line.split(",")
    if len(fields) != len(HEADER) or tuple(fields) == HEADER:
        return None

    try:
        time_ms, pwm_us, raw = map(int, fields[:3])
        tare_raw = int(fields[3]) if fields[3] else None
        if fields[4]:
            float(fields[4])
    except ValueError:
        return None

    delta = str(raw - tare_raw) if tare_raw is not None else "—"
    force = f"{fields[4]} N" if fields[4] else "—"
    print(f"{time_ms / 1000:9.3f} s  PWM {pwm_us:4d} µs  Δraw {delta:>9}  F {force}")
    return fields


def capture(port, csv_file, raw_file):
    writer = csv.writer(csv_file)
    writer.writerow(HEADER)
    pending = b""
    stdin_fd = sys.stdin.fileno()
    print("Nhập lệnh rồi nhấn Enter: s đo, t tare, 0/x dừng, q thoát.", flush=True)

    while True:
        readable, _, _ = select.select([port, stdin_fd], [], [])
        if stdin_fd in readable:
            typed = os.read(stdin_fd, 4096)
            command = typed.decode(errors="replace").strip()
            if not typed or command == "q":
                break
            if command in COMMANDS:
                port.write(COMMANDS[command])
            elif command:
                print("Lệnh hợp lệ: s, t, 0, x, q.", flush=True)

        if port in readable:
            chunk = port.read(4096)
            raw_file.write(chunk)
            lines = (pending + chunk).split(b"\n")
            pending = lines.pop()
            for record in lines:
                line = record.decode("utf-8", errors="replace").rstrip("\r")
                sample = parse_sample(line)
                if sample is not None:
                    writer.writerow(sample)
                elif line and line != ",".join(HEADER):
                    print(line)
            csv_file.flush()
            raw_file.flush()
            sys.stdout.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "port", nargs="?", default="/dev/ttyUSB0", help="Arduino serial port (default: %(default)s)"
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    try:
        import serial
    except ImportError:
        parser.exit(1, "Thiếu pyserial. Chạy bằng uv run --with pyserial.\n")

    try:
        with serial.Serial(
            args.port, BAUD_RATE, timeout=0, write_timeout=1, exclusive=True
        ) as port:
            try:
                session = args.output_dir / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
                session.mkdir(parents=True)
                print(f"Thư mục log: {session}", flush=True)
                with (
                    (session / "samples.csv").open("x", newline="", encoding="utf-8") as csv_file,
                    (session / "serial.log").open("xb") as raw_file,
                ):
                    capture(port, csv_file, raw_file)
            finally:
                port.write(b"0")
    except KeyboardInterrupt:
        return 0
    except OSError as error:
        parser.exit(1, f"Lỗi ghi log hoặc giao tiếp serial: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

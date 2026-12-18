"""Saved-session timing, validation and unit conversion."""

import csv
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rtt"))
from mujoco_session import IMU_FIELDS, RATE_VALUES
from records import ATTITUDE_CONTROL, ATTITUDE_CONTROL_COLUMNS, RATE
from session_reader import read_session
from telemetry import TelemetryState
from session_writer import IMU_RAW_COLUMNS, RATE_FIELDS, RC_COLUMNS


class SessionReaderTests(unittest.TestCase):
    def test_mujoco_session_uses_sample_time_and_breaks_rate_on_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.csv"
            columns = (
                "segment",
                "t_sim_us",
                "event",
                "pid_sample_us",
                "pid_dt_us",
                "throttle",
                *IMU_FIELDS,
                *RATE_VALUES,
            )
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, columns)
                writer.writeheader()
                writer.writerow(
                    {
                        "segment": 1,
                        "t_sim_us": 3750,
                        **dict(zip(IMU_FIELDS, (0, 0, -9.81, 0.1, 0, 0))),
                    }
                )
                writer.writerow(
                    {
                        "segment": 1,
                        "t_sim_us": 4000,
                        "pid_sample_us": 3750,
                        "pid_dt_us": 2500,
                        "throttle": 0.4,
                        **dict(zip(RATE_VALUES, (0.3, 0, 0, 0.08, 0, 0, *([0] * 10)))),
                    }
                )
                writer.writerow({"segment": 1, "t_sim_us": 6000, "event": "timeout"})
                writer.writerow({"segment": 2, "t_sim_us": 0, **dict.fromkeys(IMU_FIELDS, 0)})
            segments, logs = read_session(path.parent)

        self.assertEqual(list(segments), [1, 2])
        self.assertEqual(list(segments[1].series.points), [(0.00375, 0, 0, -9.81, 0.1, 0, 0)])
        self.assertEqual(segments[1].rate_points[0][:5], (0.00375, 0.3, 0, 0, 0.08))
        self.assertEqual(segments[1].rate_points[1][0], 0.006)
        self.assertTrue(math.isnan(segments[1].rate_points[1][1]))
        throttle = segments[1].throttle_points()
        self.assertEqual(throttle[0], (0.00375, 0.4))
        self.assertEqual(throttle[1][0], 0.006)
        self.assertTrue(math.isnan(throttle[1][1]))
        self.assertEqual(segments[2].throttle_points(), [])
        self.assertIn(b"timeout", logs[0])

    def test_control_streams_share_mcu_time_live_and_saved(self):
        rate_origin = 2**32 - 1000
        rate_rows = [
            (1, rate_origin, 2000, 3, *([0.0] * 16)),
            (2, 2000, 2000, 3, *([0.0] * 16)),
        ]
        attitude_rows = [
            (1, 500, 300, 1, 1, *([0.0] * 9)),
            (2, 1500, 1300, 1, 1, *([0.0] * 9)),
        ]
        live = TelemetryState()
        for second, (rate, attitude) in enumerate(zip(rate_rows, attitude_rows)):
            # Receive the outer loop first, with unrelated host spacing.
            self.assertIsNotNone(live.feed((1, 7, ATTITUDE_CONTROL.pack(*attitude)), 10 + second))
            self.assertIsNotNone(live.feed((1, 5, RATE.pack(*rate)), 10.1 + second))

        self.assertEqual([p[0] for p in live.rate_points], [-0.0015, 0.0015])
        self.assertEqual([p[0] for p in live.attitude_control_points], [0, 0.001])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            for name, header, rows in (
                ("rate", ("segment", *RATE_FIELDS), rate_rows),
                ("attitude_control", ATTITUDE_CONTROL_COLUMNS, attitude_rows),
            ):
                with (path / f"{name}_20261119.csv").open("w", newline="") as source:
                    writer = csv.writer(source)
                    writer.writerow(header)
                    writer.writerows((1, *row) for row in rows)
            saved, _ = read_session(path)

        self.assertEqual([p[0] for p in saved[1].rate_points], [0, 0.003])
        self.assertEqual([p[0] for p in saved[1].attitude_control_points], [0.0015, 0.0025])
        live.new_connection()
        self.assertIsNotNone(live.feed((1, 5, RATE.pack(*rate_rows[1])), 42))
        self.assertEqual(live.rate_points[0][0], 0)

    def test_rate_reset_rows_break_traces_without_resetting_time(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "rate_20261119.csv"
            with path.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(("segment", *RATE_FIELDS))
                for seq, stamp, dt, flags in (
                    (1, 0, 0, 1),
                    (2, 2**32 - 150000, 2000, 3),
                    (3, 0, 0, 1),
                    (4, 0, 0, 1),
                    (5, 0, 2000, 3),
                    (6, 50000, 2000, 3),
                    (7, 0, 0, 1),
                ):
                    writer.writerow((1, seq, stamp, dt, flags, *([0.0] * 16)))
            segments, _ = read_session(root)
            points = segments[1].rate_points
            self.assertEqual([point[0] for point in points], [0, 0, 0, 0, 0.15, 0.2, 0.2])
            self.assertEqual(
                [all(math.isnan(value) for value in point[1:]) for point in points],
                [True, False, True, True, False, False, True],
            )

    def test_full_history_wrap_gap_segments_and_raw_units(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            with (path / "imu_raw_20261118_000000.csv").open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(IMU_RAW_COLUMNS)
                writer.writerows(
                    [
                        (1, 1, 2**32 - 1000, 0, *([1000] * 6), 16, 2, 2000, 400, 400),
                        (1, 3, 11000000, 0, *([2000] * 6), 16, 2, 2000, 400, 400),
                        (2, 1, 100, 0, *([3000] * 6), 16, 2, 2000, 400, 400),
                    ]
                )
            with (path / "imu_raw_20261118.csv").open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(IMU_RAW_COLUMNS)
                writer.writerow((3, 1, 100, 0, 16384, 16384, 0, 0, 0, 0, 2, 1, 250, 400, 400))
            with (path / "rate_20261118.csv").open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(("segment", *RATE_FIELDS))
                for seq, stamp, flags in [(1, 100, 3), (3, 12000100, 1)]:
                    writer.writerow((1, seq, stamp, 2000, flags, *([0.0] * 16)))
            segments, _ = read_session(path)
            self.assertEqual(sorted(segments), [1, 2, 3])
            points = segments[1].series.points
            self.assertEqual(len(points), 3)
            self.assertEqual(points[0][0], 0)
            self.assertAlmostEqual(points[-1][0], 11.001)
            self.assertTrue(math.isnan(points[1][1]))
            self.assertEqual(segments[1].series.missing, 1)
            self.assertAlmostEqual(segments[3].series.points[0][1], 9.80665)
            self.assertAlmostEqual(segments[3].series.points[0][2], 9.80665)
            rate = segments[1].rate_points
            self.assertEqual(len(rate), 3)
            self.assertEqual(rate[-1][0], 12)
            self.assertTrue(math.isnan(rate[-1][1]))

    def test_rc_history_wrap_and_segment_isolation(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "rc_20261118.csv"
            with path.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(RC_COLUMNS)
                writer.writerows(
                    [
                        (1, 1, 2**32 - 25, 0, 1, *([172] * 16)),
                        (1, 3, 75, 50, 0, *([1811] * 16)),
                        (2, 1, 10, 5, 1, *([992] * 16)),
                    ]
                )
            segments, _ = read_session(root)
            self.assertEqual([t for t, _ in segments[1].rc_snapshots], [0, 0.1])
            self.assertEqual(segments[1].rc_snapshots[0][1][4], 172)
            self.assertEqual(segments[1].rc_snapshots[1][1][3], 0)
            self.assertEqual(len(segments[2].rc_snapshots), 1)
            self.assertEqual(segments[2].rc_snapshots[0][0], 0)
            state = segments[1]
            state.control_clock.seconds("rate", 2**32 - 1000)
            throttle = state.throttle_points()
            self.assertEqual(throttle[0], (-0.024, 0))
            self.assertAlmostEqual(throttle[-1][0], 0.076)
            self.assertTrue(math.isnan(throttle[-1][1]))

    def test_retired_csv_is_ignored_and_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            legacy = path / "imu_20261118.csv"
            original = b"retired SI header\nretired sample\n"
            legacy.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "No telemetry"):
                read_session(root)
            with (path / "imu_raw_20261118.csv").open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(IMU_RAW_COLUMNS)
                writer.writerow((1, 1, 100, 0, 0, 0, 2048, 0, 0, 0, 16, 2, 2000, 400, 400))
            segments, _ = read_session(root)
            self.assertEqual(segments[1].series.received, 1)
            self.assertAlmostEqual(segments[1].series.points[0][3], -9.80665)
            self.assertEqual(legacy.read_bytes(), original)

    def test_rejects_bad_rows_and_empty_sessions(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "No telemetry"):
                read_session(root)
            path = Path(root) / "imu_raw_20261118.csv"
            with path.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(IMU_RAW_COLUMNS)
                writer.writerow((1, 1))
            with self.assertRaisesRegex(ValueError, "imu_raw_20261118.csv:2"):
                read_session(root)

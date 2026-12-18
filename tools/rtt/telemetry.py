"""Telemetry validation and session state, independent of Qt and recording."""

from collections import deque
import math

from records import (
    ATTITUDE,
    ATTITUDE_CONTROL,
    ATTITUDE_CONTROL_COMPACT_TYPE,
    BATTERY,
    BATTERY_LEGACY,
    BATTERY_TYPE,
    BatterySample,
    ImuSeries,
    RC,
    RC_COMPACT,
    RC_FIELDS,
    RcCompact,
    RTT_STATS,
    RATE,
    RATE_BATCH_TYPE,
    RATE_COMPACT_TYPE,
    rate_batch_samples,
    decode_compact_attitude_control,
    decode_compact_rate,
)

# Nominal CRSF endpoints used by the firmware command decoder.
RC_MIN, RC_CENTER, RC_MAX = 172, 992, 1811
LEGACY_CH3 = RC_FIELDS.index("ch3_raw")


def normalized_throttle(sample):
    raw = sample.ch3_raw if isinstance(sample, RcCompact) else sample[LEGACY_CH3]
    return (min(RC_MAX, max(RC_MIN, raw)) - RC_MIN) / (RC_MAX - RC_MIN)


def attitude_degrees(q):
    w, x, y, z = q
    return (
        math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))),
        math.degrees(math.asin(max(-1, min(1, 2 * (w * y - z * x))))),
        math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))),
    )


class ControlClock:
    """Unwrap the shared 32-bit MCU clock independently for each stream."""

    def __init__(self):
        self.origin_us = None
        self.latest_us = {}

    def seconds(self, stream, stamp=None):
        if stamp is not None:
            if self.origin_us is None:
                self.origin_us = stamp
            previous = self.latest_us.get(stream, self.origin_us)
            half = 2**31
            delta = (stamp - previous + half) % (2 * half) - half
            self.latest_us[stream] = previous + delta
        if self.origin_us is None:
            return 0.0
        return (self.latest_us.get(stream, self.origin_us) - self.origin_us) / 1e6


class TelemetryState:
    """Track mixed streams and return accepted records for display and capture.

    The caller supplies host monotonic seconds for freshness and receive rate.
    IMU and Rate batches return a list of CSV rows, one per sample.
    Reconnects and suspected MCU resets start a new segment while preserving
    cumulative host counters. Snapshot counters and plots reset together.
    """

    def __init__(self):
        self.series = ImuSeries()
        self.arrivals = deque(maxlen=20000)
        self.segment = 0
        self.config = None
        self.latest_rate = self.rate_received_at = self.rate_last = None
        self.rate_points = deque(maxlen=5000)
        self.control_clock = ControlClock()
        self.reset_attitude()
        self.reset_receiver()
        self.simulation_throttle_points = None
        self.battery_points = deque(maxlen=1100)
        self.reset_battery()
        self.latest_stats = None
        self.stats_last = None
        self.stats_received = 0
        self.stats_received_at = None

    def new_connection(self):
        self.config = None
        self.latest_rate = self.rate_received_at = self.rate_last = None
        self.rate_points = deque(maxlen=5000)
        self.control_clock = ControlClock()
        self.reset_attitude()
        self.reset_receiver()
        self.reset_battery()
        self.latest_stats = self.stats_last = self.stats_received_at = None
        self.segment += 1
        self.series.new_connection()
        self.arrivals.clear()

    def reset_battery(self):
        self.latest_battery = self.battery_received_at = None
        self.battery_elapsed_ms = 0
        self.battery_points.clear()

    def reset_receiver(self):
        self.latest_rc = self.rc_last = self.rc_received_at = self.rc_start_ms = None
        self.rc_snapshots = deque(maxlen=512)

    def throttle_points(self):
        if self.simulation_throttle_points is not None:
            return self.simulation_throttle_points
        origin = self.control_clock.origin_us
        if origin is None or self.rc_start_ms is None:
            return []
        # The receiver uptime is in ms. Place its first snapshot on the wrapping
        # control clock, then use the unwrapped receiver elapsed time.
        half = 2**31
        offset = (self.rc_start_ms * 1000 - origin + half) % (2 * half) - half
        points = []
        previous_seq = None
        for elapsed, sample in self.rc_snapshots:
            t = elapsed + offset / 1e6
            connected = sample.flags & 1 if isinstance(sample, RcCompact) else sample[3]
            if previous_seq is not None and (sample[0] - previous_seq) % 2**32 > 1:
                points.append((t, math.nan))
            points.append((t, normalized_throttle(sample) if connected else math.nan))
            previous_seq = sample[0]
        return points

    def reset_attitude(self):
        self.latest_attitude = self.attitude_received_at = None
        self.attitude_points = deque(maxlen=250)
        self.attitude_snapshots = []
        self.attitude_start = None
        self.latest_attitude_control = self.attitude_control_received_at = None
        self.attitude_control_points = deque(maxlen=2000)

    def feed_attitude_control(self, kind, payload, received_at):
        if kind == ATTITUDE_CONTROL_COMPACT_TYPE:
            values = decode_compact_attitude_control(payload)
        else:
            values = (
                ATTITUDE_CONTROL.unpack(payload) if len(payload) == ATTITUDE_CONTROL.size else None
            )
        if values is None:
            self.series.invalid += 1
            return
        seq, stamp, _, flags = values[:4]
        q = values[4:8]
        if (
            flags not in (0, 1)
            or not 0.99 <= sum(v * v for v in q) <= 1.01
            or not all(math.isfinite(v) for v in values[8:])
        ):
            self.series.invalid += 1
            return
        gap = False
        if self.latest_attitude_control is not None:
            ds = (seq - self.latest_attitude_control[0]) % 2**32
            dt = (stamp - self.latest_attitude_control[1]) % 2**32
            if ds >= 2**31 or dt >= 2**31:
                self.series.resets += 1
                self.new_connection()
            elif ds == 0:
                self.series.invalid += 1
                return
            else:
                gap = ds > 1 or dt > 50000
        t = self.control_clock.seconds("attitude", stamp)
        roll, pitch, _ = attitude_degrees(q)
        target_roll, target_pitch = map(math.degrees, values[8:10])
        correction = values[10:] if flags else (math.nan,) * 4
        points = self.attitude_control_points
        if points and (gap or abs(roll - points[-1][2]) > 180):
            points.append((t, *((math.nan,) * 8)))
        points.append((t, target_roll, roll, target_pitch, pitch, *correction))
        self.latest_attitude_control = values
        self.attitude_control_received_at = received_at
        return "attitude_control", values

    def feed_rc(self, kind, payload, received_at):
        compact = kind == 8
        wire = RC_COMPACT if compact else RC
        if len(payload) != wire.size:
            self.series.invalid += 1
            return
        values = wire.unpack(payload)
        if compact:
            flags = values[-1]
            channels = values[3:-1]
            invalid_flags = (
                flags & 0x80
                or (flags != 0 and not flags & 1)
                or ((flags >> 3) & 3) == 3
                or ((flags >> 5) & 3) == 3
            )
        else:
            channels = values[4:]
            invalid_flags = values[3] > 1
        if invalid_flags or any(value > 2047 for value in channels):
            self.series.invalid += 1
            return
        if self.rc_last is not None:
            ds = (values[0] - self.rc_last[0]) % 2**32
            dt = (values[1] - self.rc_last[1]) % 2**32
            if ds >= 2**31 or dt >= 2**31:
                self.series.resets += 1
                self.new_connection()
            elif ds == 0:
                self.series.invalid += 1
                return
        self.rc_last = values[:2]
        self.latest_rc = RcCompact(*values) if compact else values
        self.rc_received_at = received_at
        elapsed = 0
        if self.rc_snapshots:
            previous_elapsed, previous_sample = self.rc_snapshots[-1]
            elapsed = previous_elapsed + (values[1] - previous_sample[1]) % 2**32 / 1000
        else:
            self.rc_start_ms = values[1]
        self.rc_snapshots.append((elapsed, self.latest_rc))
        return ("rc_compact" if compact else "rc"), values

    def feed_battery(self, payload, received_at):
        if len(payload) == BATTERY.size:
            sample = BatterySample(*BATTERY.unpack(payload))
        elif len(payload) == BATTERY_LEGACY.size:
            _, stamp, raw, _, average, count = BATTERY_LEGACY.unpack(payload)
            if raw > 4095 or not 1 <= count <= 10:
                self.series.invalid += 1
                return
            sample = BatterySample(stamp, average)
        else:
            self.series.invalid += 1
            return
        if self.latest_battery is not None:
            dt = (sample.sample_ms - self.latest_battery.sample_ms) % 2**32
            if dt >= 2**31:
                self.series.resets += 1
                self.new_connection()
            elif dt == 0:
                self.series.invalid += 1
                return
            else:
                self.battery_elapsed_ms += dt
                if dt > 250:
                    self.battery_points.append((self.battery_elapsed_ms / 1000, math.nan))
        self.battery_points.append((self.battery_elapsed_ms / 1000, sample.mv / 1000))
        self.latest_battery = sample
        self.battery_received_at = received_at
        return "battery", sample

    def _track_rate(self, values, received_at):
        gap = False
        if self.rate_last is not None:
            ds = (values[0] - self.rate_last) % 2**32
            gap = 1 < ds < 2**31
            if ds == 0:
                self.series.invalid += 1
                return
            if ds >= 2**31:
                self.series.resets += 1
                self.new_connection()
        stamp = None if values[1:4] == (0, 0, 1) else values[1]
        previous = self.control_clock.latest_us.get("rate")
        if stamp is not None and previous is not None and (stamp - previous) % 2**32 >= 2**31:
            self.series.resets += 1
            self.new_connection()
        t = self.control_clock.seconds("rate", stamp)
        axes = values[4:20] if values[3] & 2 else (float("nan"),) * 16
        if gap:
            self.rate_points.append((t, *([math.nan] * 16)))
        self.rate_points.append((t, *axes))
        while self.rate_points and self.rate_points[0][0] < t - 10:
            self.rate_points.popleft()
        self.rate_last = values[0]
        self.latest_rate = values
        self.rate_received_at = received_at
        return True

    def feed(self, line, received_at):
        if line[:2] == (1, BATTERY_TYPE):
            return self.feed_battery(line[2], received_at)
        if line[0] == 1 and line[1] in (7, ATTITUDE_CONTROL_COMPACT_TYPE):
            return self.feed_attitude_control(line[1], line[2], received_at)
        if line[:2] == (1, 6):
            if len(line[2]) != ATTITUDE.size:
                self.series.invalid += 1
                return
            values = ATTITUDE.unpack(line[2])
            q = values[2:]
            if not 0.99 <= sum(v * v for v in q) <= 1.01:
                self.series.invalid += 1
                return
            gap = False
            if self.latest_attitude is not None:
                ds = (values[0] - self.latest_attitude[0]) % 2**32
                dt = (values[1] - self.latest_attitude[1]) % 2**32
                if ds >= 2**31 or dt >= 2**31:
                    self.series.resets += 1
                    self.new_connection()
                elif ds == 0:
                    self.series.invalid += 1
                    return
                else:
                    gap = ds > 1 or dt > 150000
            if self.attitude_start is None:
                self.attitude_start = received_at
            t = received_at - self.attitude_start
            angles = attitude_degrees(q)
            if self.attitude_points and (
                gap or any(abs(a - b) > 180 for a, b in zip(angles, self.attitude_points[-1][1:]))
            ):
                self.attitude_points.append((t, math.nan, math.nan, math.nan))
            self.attitude_points.append((t, *angles))
            self.latest_attitude = values
            self.attitude_received_at = received_at
            return "attitude", values

        if line[0] == 1 and line[1] in (5, RATE_COMPACT_TYPE):
            if line[1] == RATE_COMPACT_TYPE:
                values = decode_compact_rate(line[2])
            else:
                values = RATE.unpack(line[2]) if len(line[2]) == RATE.size else None
            if (
                values is None
                or values[3] not in (1, 3)
                or not all(math.isfinite(x) for x in values[4:])
                or (values[3] == 3 and not 0 < values[2] <= 20000)
                or any(abs(x) > 1 for x in values[10:13])
                or any(not 0 <= x <= 1 for x in values[13:17])
            ):
                self.series.invalid += 1
                return
            if self._track_rate(values, received_at):
                return "rate", values
            return
        if line[:2] == (1, RATE_BATCH_TYPE):
            samples = rate_batch_samples(line[2])
            if not samples:
                self.series.invalid += 1
                return
            for sample in samples:
                if not self._track_rate(sample, received_at):
                    return
            return "rate_batch", samples
        if line[0] == 1 and line[1] in (3, 8):
            return self.feed_rc(line[1], line[2], received_at)
        if line[0] == 1 and line[1] == 2:
            if len(line[2]) != RTT_STATS.size:
                self.series.invalid += 1
                return
            values = RTT_STATS.unpack(line[2])
            if self.stats_last is not None:
                ds = (values[0] - self.stats_last[0]) % 2**32
                dt = (values[1] - self.stats_last[1]) % 2**32
                if ds >= 2**31 or dt >= 2**31:
                    self.series.resets += 1
                    self.new_connection()
                elif ds == 0:
                    self.series.invalid += 1
                    return
            self.stats_last = values[:2]
            self.latest_stats = values
            self.stats_received_at = received_at
            self.stats_received += 1
            return "stats", values
        resets = self.series.resets
        samples = self.series.feed_samples(line)
        if samples:
            if self.series.resets != resets:
                self.config = None
                self.latest_rate = self.rate_received_at = self.rate_last = None
                self.rate_points.clear()
                self.reset_attitude()
                self.control_clock = ControlClock()
                self.reset_receiver()
                self.reset_battery()
                self.segment += 1
                self.latest_stats = self.stats_last = self.stats_received_at = None
            self.arrivals.extend([received_at] * len(samples))
            return ("imu_batch", samples) if line[1] == 9 else ("imu_raw", samples[0])

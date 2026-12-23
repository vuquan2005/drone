"""Flash image transfer and journal decoding without Qt or a board."""

import csv
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rtt"))
import flash_export as export
from config_record import decode_config_reply
from records import Frames, rate_batch_samples
from session_reader import read_session

FIXTURES = Path(__file__).resolve().parents[2] / "protocol" / "fixtures"


def message(kind, request, index, payload):
    frame = export.HEADER.pack(b"DRE!", 1, kind, len(payload), request, index) + payload
    return frame + export.U32.pack(zlib.crc32(frame))


def journal(kind, index, session, uptime, payload=b""):
    prefix = struct.pack("<4sBBHIII", b"DRJ!", 1, kind, len(payload), index, session, uptime)
    crc = zlib.crc32(payload, zlib.crc32(prefix))
    return (prefix + export.U32.pack(crc) + payload).ljust(export.PAGE_BYTES, b"\xff")


def journal_v2(kind, index, session, uptime, payload=b"", first=255):
    prefix = struct.pack(
        "<4sBBBBHHI", b"DRJ!", 2, kind, len(payload), first, index, session, uptime
    )
    crc = zlib.crc32(payload, zlib.crc32(prefix))
    return (prefix + export.U32.pack(crc) + payload).ljust(export.PAGE_BYTES, b"\xff")


def compact(wire):
    return bytes((wire[5], len(wire) - 12)) + wire[8:-4]


def transfer(request, pages, invalid=0, crc_flip=0):
    yield message(export.BEGIN, request, 0, struct.pack("<II", 256, 65536))
    crc = 0
    for index, payload in pages:
        yield message(export.PAGE, request, index, payload)
        crc = zlib.crc32(export.U32.pack(index) + payload, crc)
    yield message(
        export.END,
        request,
        export.PAGE_COUNT,
        struct.pack("<III", len(pages), invalid, crc ^ crc_flip),
    )


def session_listing(request, rows):
    yield message(export.BEGIN, request, 0, struct.pack("<II", 256, 65536))
    crc = 0
    for first, last, uptime, complete in rows:
        payload = struct.pack("<III", last, uptime, complete)
        yield message(export.SESSION, request, first, payload)
        crc = zlib.crc32(export.U32.pack(first) + payload, crc)
    yield message(export.END, request, export.PAGE_COUNT, struct.pack("<III", len(rows), 0, crc))


class FakeSocket:
    def __init__(self, chunks):
        self.chunks = iter(chunks)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def sendall(self, data):
        self.command = data

    def recv(self, size):
        return next(self.chunks, b"")

    def settimeout(self, timeout):
        pass


class TestFlashExport(unittest.TestCase):
    def test_shared_v2_fixture(self):
        image = bytes.fromhex((FIXTURES / "journal_v2_split.hex").read_text())
        records = export.FlashRecords(0)
        decoded = []
        for index in range(4):
            page = image[index * 256 : (index + 1) * 256]
            version, kind, session, _, payload, first = export.journal_record(page, index)
            self.assertEqual((version, session), (2, 0))
            if kind == export.PAGE:
                decoded.extend(records.feed(index, payload, first))
            elif kind == export.END:
                self.assertEqual(struct.unpack("<III", payload), (1, 2, 0))
        self.assertEqual(decoded, [(1, 9, bytes(233)), (1, 13, struct.pack("<IH", 100, 12472))])
        self.assertFalse(records.pending)
        self.assertEqual(records.errors, 0)

    def test_v2_split_header_and_payload(self):
        rate = compact(bytes.fromhex((FIXTURES / "rate_batch_v1.hex").read_text()))
        config = compact(bytes.fromhex((FIXTURES / "config_v2.hex").read_text()))
        records = export.FlashRecords(0)
        # Split even the two-byte record header.
        self.assertEqual(list(records.feed(1, config + rate[:1], 0)), [(1, 10, config[2:])])
        self.assertEqual(list(records.feed(2, rate[1:60], 255)), [])
        self.assertEqual(list(records.feed(3, rate[60:], 255)), [(1, 14, rate[2:])])
        self.assertEqual(records.errors, 0)
        self.assertFalse(records.pending)

    def test_v2_malformed_page_and_record(self):
        payload = bytes((13, 255))
        page = journal_v2(export.PAGE, 1, 0, 0, payload, 0)
        corrupted = bytearray(page)
        corrupted[20] ^= 1
        self.assertIsNone(export.journal_record(corrupted, 1))
        self.assertIsNone(
            export.journal_record(journal_v2(export.PAGE, 1, 0, 0, payload, len(payload)), 1)
        )
        records = export.FlashRecords(0)
        self.assertEqual(list(records.feed(1, payload, 0)), [])
        self.assertEqual(records.errors, 1)
        battery = compact(bytes.fromhex((FIXTURES / "battery_v1.hex").read_text()))
        self.assertEqual(list(records.feed(2, battery, 0)), [(1, 13, battery[2:])])
        self.assertFalse(records.pending)

    def test_v2_recovery_and_mixed_versions(self):
        config = bytes.fromhex((FIXTURES / "config_v2.hex").read_text())
        rate = bytes.fromhex((FIXTURES / "rate_batch_v1.hex").read_text())
        record = compact(rate)
        pages = {
            0: journal(export.BEGIN, 0, 0, 0),
            1: journal(export.PAGE, 1, 0, 0, rate),
            2: journal(export.END, 2, 0, 1, struct.pack("<III", 1, 1, 0)),
            3: journal_v2(export.BEGIN, 3, 3, 2),
            4: journal_v2(export.PAGE, 4, 3, 2, compact(config) + record[:1], 0),
            6: journal_v2(export.PAGE, 6, 3, 3, record[100:] + record[:10], len(record) - 100),
            7: journal_v2(export.PAGE, 7, 3, 4, record[10:], 255),
            8: journal_v2(export.END, 8, 3, 5, struct.pack("<III", 1, 3, 0)),
        }
        with tempfile.TemporaryDirectory() as directory:
            image = io.BytesIO()
            export.write_image(image, pages, True)
            image.seek(0)
            root = Path(directory)
            stats = export.decode_sessions(image, root)
            self.assertEqual(stats["sessions"], 2)
            old = root / "session_00000"
            new = root / "session_00003"
            self.assertEqual(
                (old / "rate_00000.csv").read_bytes(), (new / "rate_00003.csv").read_bytes()
            )
            self.assertTrue((new / "config.jsonl").is_file())
            info = json.loads((new / "session.json").read_text())
            self.assertEqual(info["status"], "closed")
            self.assertGreater(info["invalid_telemetry"], 0)

    def test_flash_tilt_restores_type12_using_session_gain(self):
        config = bytes.fromhex((FIXTURES / "config_v2.hex").read_text())
        old = bytes.fromhex((FIXTURES / "attitude_control_compact_v1.hex").read_text())
        short = old[8:-12]
        self.assertIsNone(export.expand_flash_tilt(short, None))
        self.assertIsNone(export.expand_flash_tilt(short[:-1], None))
        invalid = short[:8] + bytes(2) + short[10:]
        self.assertEqual(export.expand_flash_tilt(invalid, None), invalid + bytes(8))
        wire = struct.pack("<4sBBH", b"DRT!", 1, 15, 42) + short
        wire += export.U32.pack(zlib.crc32(wire))
        with tempfile.TemporaryDirectory() as directory:
            session = export.FlightSession(Path(directory), 1, 0)
            session.write_data(wire)
            self.assertEqual(session.info["invalid_telemetry"], 1)
            session.write_data(config)
            self.assertEqual(export.expand_flash_tilt(short, session.config), old[8:-4])
            session.write_data(wire)
            session.finish()
            with next(session.directory.glob("attitude_control_*.csv")).open() as f:
                (row,) = csv.DictReader(f)
            self.assertEqual(float(row["rate_request_x_radps"]), 0.5)
            self.assertEqual(float(row["rate_request_y_radps"]), -0.25)

    def test_rate_batch_export_and_viewer(self):
        wire = bytes.fromhex((FIXTURES / "rate_batch_v1.hex").read_text())
        with tempfile.TemporaryDirectory() as directory:
            session = export.FlightSession(Path(directory), 1, 0)
            session.write_data(wire)
            session.finish()
            self.assertEqual(session.info["invalid_telemetry"], 0)
            with next(session.directory.glob("rate_*.csv")).open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([int(r["sequence"]) for r in rows], [0, 1, 2, 3])
            self.assertEqual(
                [int(r["t_sample_us"]) for r in rows], [2**32 - 1000, 1501, 4003, 6506]
            )
            self.assertEqual([int(r["dt_us"]) for r in rows], [2500, 2501, 2502, 2503])
            self.assertEqual(float(rows[0]["motor_4_thrust_norm"]), 1)
            self.assertEqual(float(rows[0]["i_roll"]), 3277 / 32767)
            self.assertEqual(float(rows[0]["i_pitch"]), -3277 / 32767)
            self.assertEqual(float(rows[0]["i_yaw"]), 0)
            segments, _ = read_session(session.directory)
            self.assertEqual(len(segments[1].rate_points), 4)

    def test_rate_batch_lengths_and_invalid_samples(self):
        wire = bytes.fromhex((FIXTURES / "rate_batch_v1.hex").read_text())
        payload = wire[8:-4]
        for n in range(1, 5):
            self.assertEqual(len(rate_batch_samples(payload[: 8 + 52 * n])), n)
        for broken in (
            payload[:8],
            payload[:-1],
            payload + bytes(52),
            payload[:8] + bytes(2) + payload[10:],
            payload[:-2] + b"\x00\x80",
        ):
            self.assertFalse(rate_batch_samples(broken))
        wrap = bytes([255]) * 4 + payload[4:]
        self.assertEqual([r[0] for r in rate_batch_samples(wrap)], [2**32 - 1, 0, 1, 2])

    def test_config_versions(self):
        frames = Frames()
        wire = b"".join(bytes.fromhex((FIXTURES / f"config_v{v}.hex").read_text()) for v in (1, 2))
        legacy, current = [p for _, _, p in frames.feed(wire)]
        old, new = decode_config_reply(legacy), decode_config_reply(current)
        self.assertEqual(frames.errors, 0)
        self.assertEqual(old[0], new[0])
        self.assertEqual(old[1]["schema_version"], 1)
        self.assertNotIn("gyro_lpf_hz", old[1])
        self.assertNotIn("recovery_quiet_us", old[1]["mahony"])
        self.assertEqual(new[1]["schema_version"], 2)
        self.assertEqual(new[1]["rate"], old[1]["rate"])
        self.assertNotEqual(new[1]["config_sha256"], old[1]["config_sha256"])
        self.assertEqual(new[1]["gyro_lpf_hz"], 50)
        self.assertEqual(new[1]["accel_lpf_hz"], 30)
        self.assertEqual(new[1]["mahony"]["recovery_quiet_us"], 250000)
        self.assertEqual(new[1]["mahony"]["recovery_kp_per_s"], 2.5)
        self.assertAlmostEqual(new[1]["mahony"]["recovery_gyro_limit_radps"], 0.2617994)
        with self.assertRaises(ValueError):
            decode_config_reply(current[:-1])
        with self.assertRaises(ValueError):
            decode_config_reply(current[:-4] + struct.pack("<f", float("nan")))

    def test_session_list_checks_order_count_and_crc(self):
        rows = [(3, 6, 100, False), (0, 2, 20, True)]
        frames = list(session_listing(0x22, rows))
        self.assertEqual(export.receive_session_list(frames, 0x22, lambda: None), rows)
        with self.assertRaisesRegex(ValueError, "incomplete or corrupt"):
            export.receive_session_list([frames[0], frames[1], frames[-1]], 0x22, lambda: None)
        with self.assertRaisesRegex(ValueError, "overlapping"):
            export.receive_session_list(
                session_listing(0x22, [(3, 6, 100, False), (0, 3, 20, True)]), 0x22, lambda: None
            )

    def test_fragmented_export_preserves_legacy_pages_and_extracts_sessions(self):
        imu = bytes.fromhex((FIXTURES / "imu_batch_v1.hex").read_text())
        config = bytes.fromhex((FIXTURES / "config_v2.hex").read_text())
        battery = bytes.fromhex((FIXTURES / "battery_v1.hex").read_text())
        unknown = b"legacy".ljust(256, b"\xff")
        pages = [
            (3, unknown),
            (5, journal(export.BEGIN, 5, 5, 100)),
            (6, journal(export.PAGE, 6, 5, 110, config)),
            (7, journal(export.PAGE, 7, 5, 120, imu + battery)),
            (8, journal(export.END, 8, 5, 130, struct.pack("<III", 2, 3, 0))),
            (9, journal(export.PAGE, 9, 5, 140, imu)),
            (
                export.PAGE_COUNT - 1,
                journal(export.BEGIN, export.PAGE_COUNT - 1, export.PAGE_COUNT - 1, 150),
            ),
        ]
        stale = list(transfer(6, [(0, unknown)]))
        wire = b"noise" + b"".join((*stale[1:], *transfer(7, pages, invalid=1)))
        image = io.BytesIO()
        received = {}
        count, invalid, crc = export.receive_pages(
            (wire[i : i + 17] for i in range(0, len(wire), 17)), 7, received
        )
        self.assertEqual(crc, export.page_checksum(received))
        export.write_image(image, received, complete=True)
        self.assertEqual(image.tell(), 16 * 1024 * 1024)
        self.assertEqual(count, len(pages))
        self.assertEqual(invalid, 1)
        image.seek(0)
        self.assertEqual(image.read(768), export.ERASED_PAGE * 3)
        self.assertEqual(image.read(256), unknown)
        image.seek(0)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(
                export.decode_sessions(image, root),
                {"sessions": 2, "interrupted_sessions": 1, "orphan_pages": 1},
            )
            saved = root / "session_00005"
            with (saved / "imu_raw_00005.csv").open(newline="") as imu_csv:
                rows = list(csv.DictReader(imu_csv))
            self.assertEqual(len(rows), imu[19])
            self.assertTrue(all(row["gyro_odr_hz"] == "800" for row in rows))
            config = json.loads((saved / "config.jsonl").read_text())
            self.assertIn("config_sha256", config)
            self.assertEqual(config["gyro_lpf_hz"], 50)
            self.assertEqual(config["mahony"]["recovery_quiet_us"], 250000)
            info = json.loads((saved / "session.json").read_text())
            self.assertEqual((info["status"], info["written_frames"]), ("closed", 3))
            info = json.loads((root / "session_65535" / "session.json").read_text())
            self.assertEqual(info["status"], "interrupted")

            segments, _ = read_session(saved)
            self.assertEqual(segments[1].series.received, imu[19])
            self.assertEqual(segments[1].latest_battery, (1020, 12472))

    def test_live_parser_skips_nested_telemetry_from_a_stale_export(self):
        imu = bytes.fromhex((FIXTURES / "imu_batch_v1.hex").read_text())
        page = journal(export.PAGE, 1, 0, 120, imu)
        stale = message(export.PAGE, 7, 1, page)
        parser = Frames()
        self.assertEqual(list(parser.feed(stale[:64])), [])
        self.assertEqual(list(parser.feed(stale[64:] + imu)), list(Frames().feed(imu)))
        self.assertEqual(parser.errors, 0)

    def test_rejects_truncation_and_out_of_order_pages(self):
        pages = [(1, b"a" * 256), (2, b"b" * 256)]
        begin, first, second, end = transfer(8, pages)
        with self.assertRaisesRegex(EOFError, "before flash export END"):
            export.receive_pages((begin, first), 8, {})
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            export.receive_pages((begin, second, first, end), 8, {})

    def test_recovers_complementary_attempts_and_logs_crc_errors(self):
        pages = [(1, b"a" * 256), (2, b"b" * 256)]
        begin, first, second, end = transfer(8, pages)
        corrupt = second[:-1] + bytes([second[-1] ^ 1])
        other_begin, _, other_second, other_end = transfer(9, pages)
        sockets = [
            FakeSocket([begin, first, corrupt, end]),
            FakeSocket([]),
            FakeSocket([other_begin, other_second, other_end]),
            FakeSocket([]),
        ]
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(export.secrets, "randbits", side_effect=[8, 9]),
            patch.object(export.socket, "create_connection", side_effect=sockets),
        ):
            out = Path(directory) / "export"
            stats = export.export("localhost", 9090, 9091, 5, out, attempts=2)
            self.assertEqual((stats["pages_sent"], stats["attempts"]), (2, 2))
            self.assertEqual(stats["request_id"], 9)
            with (out / "flash.bin").open("rb") as image:
                self.assertEqual(image.read(768), export.ERASED_PAGE + pages[0][1] + pages[1][1])
            log = (out / "export.log").read_text()
            self.assertIn("crc_errors=1 recovered=1/2", log)
            self.assertIn("crc_errors=0 recovered=2/2", log)
            self.assertIn("complete pages=2", log)
            self.assertFalse((out / "flash.bin.part").exists())

    def test_requests_only_missing_pages_and_keeps_original_erase_id(self):
        pages = [(1, b"a" * 256), (2, b"b" * 256), (257, b"c" * 256)]
        begin, first, second, _, end = transfer(8, pages)
        damaged = second[:-1] + bytes([second[-1] ^ 1])
        bits = sum(1 << index for index, _ in pages)
        bitmap = message(export.BITMAP, 8, 0, bits.to_bytes(256, "little"))
        initial = FakeSocket([begin, first, damaged, bitmap, end])
        repair = FakeSocket([*transfer(9, pages[1:2]), *transfer(10, pages[2:])])
        control = FakeSocket([])
        commands = []
        control.sendall = commands.append
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(export.secrets, "randbits", side_effect=[8, 9, 10]),
            patch.object(
                export.socket,
                "create_connection",
                side_effect=[initial, FakeSocket([]), repair, control],
            ),
        ):
            out = Path(directory) / "export"
            stats = export.export("localhost", 9090, 9091, 5, out, attempts=2)
            self.assertEqual(stats["request_id"], 8)
            self.assertEqual(stats["attempts"], 2)
            export.verify_saved_image(out / "flash.bin", stats)
            self.assertIn("repair_requested=2 repaired=2", (out / "export.log").read_text())
        self.assertEqual(
            commands,
            [
                b"EXMISS00000009000000080000000004" + b"00" * 31,
                b"EXMISS0000000a000000080000010002" + b"00" * 31,
            ],
        )

    def test_missing_bitmap_fragment_includes_unreceived_addresses(self):
        masks = dict(export.repair_masks({0: 0b110}, {1: b"a", 2048: b"c"}, 3))
        self.assertEqual(masks[0], 0b100)
        self.assertNotIn(256, masks)
        self.assertEqual(masks[2048], (1 << 256) - 2)

    def test_repairs_a_selected_range_without_downloading_it_again(self):
        pages = [(16, b"a" * 256), (17, b"b" * 256)]
        begin, first, second, end = transfer(8, pages)
        damaged = second[:-1] + bytes([second[-1] ^ 1])
        bitmap = message(export.BITMAP, 8, 0, (3 << 16).to_bytes(256, "little"))
        select_control, repair_control = FakeSocket([]), FakeSocket([])
        sockets = [
            FakeSocket([begin, first, damaged, bitmap, end]),
            select_control,
            FakeSocket(transfer(9, pages[1:])),
            repair_control,
        ]
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(export.secrets, "randbits", side_effect=[8, 9]),
            patch.object(export.socket, "create_connection", side_effect=sockets),
        ):
            out = Path(directory) / "export"
            stats = export.export(
                "localhost", 9090, 9091, 5, out, attempts=2, session_id=16, last_page=17
            )
            export.verify_saved_image(out / "session.bin", stats)
            self.assertEqual(stats["request_id"], 8)
            self.assertIn("repair_requested=1 repaired=1", (out / "export.log").read_text())
        self.assertEqual(select_control.command, b"EXRANG000000080000001000000011")
        self.assertEqual(
            repair_control.command,
            b"EXMISS000000090000000800000000000002" + b"00" * 29,
        )

    def test_repair_keeps_valid_pages_when_batch_end_is_lost(self):
        pages = {}
        received = {}

        def exchange(command, request, batch):
            batch[2] = b"a" * export.PAGE_BYTES
            raise TimeoutError("lost END")

        self.assertEqual(
            export.repair_pages(exchange, 8, 9, [(0, 0b100)], pages, received, 1),
            (1, 1),
        )
        self.assertEqual(pages, {2: b"a" * export.PAGE_BYTES})
        self.assertEqual(pages, received)

    def test_erase_checks_saved_image_before_connecting(self):
        pages = {1: b"a" * export.PAGE_BYTES}
        stats = {
            "request_id": 8,
            "pages_sent": 1,
            "stream_crc32": f"{export.page_checksum(pages):08x}",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (root / "flash.bin").open("w+b") as image:
                export.write_image(image, pages, complete=True)
                image.seek(export.PAGE_BYTES)
                image.write(b"b")
            with (
                patch.object(export.socket, "create_connection") as connect,
                self.assertRaisesRegex(ValueError, "flash.bin"),
            ):
                export.erase("localhost", 9090, 9091, root, stats, Event())
            connect.assert_not_called()
            self.assertIn("erase_not_sent request=00000008", (root / "export.log").read_text())

    def test_erase_log_distinguishes_missing_result_from_board_error(self):
        stats = {"request_id": 8, "pages_sent": 0, "stream_crc32": "00000000"}
        for statuses, outcome in (
            ((), "erase_unconfirmed request=00000008 reason=no_ack"),
            ((export.ERASE_STARTED,), "erase_unconfirmed request=00000008 reason=no_result"),
            (
                (export.ERASE_STARTED, export.ERASE_FAILED),
                "erase_failed request=00000008 reason=board_error",
            ),
        ):
            with self.subTest(statuses=statuses), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with (root / "flash.bin").open("wb") as image:
                    export.write_image(image, {}, complete=True)
                data = FakeSocket(
                    message(export.ERASE_STATUS, 8, export.PAGE_COUNT, export.U32.pack(status))
                    for status in statuses
                )
                control = FakeSocket([])
                with (
                    patch.object(export.socket, "create_connection", side_effect=[data, control]),
                    self.assertRaises(ValueError),
                ):
                    export.erase("localhost", 9090, 9091, root, stats, Event())
                self.assertEqual(control.command, b"ERASE!00000008")
                lines = (root / "export.log").read_text().splitlines()
                self.assertEqual(lines[0].split(maxsplit=1)[1], "erase_sent request=00000008")
                if statuses:
                    self.assertEqual(
                        lines[1].split(maxsplit=1)[1], "erase_acknowledged request=00000008"
                    )
                self.assertEqual(lines[-1].split(maxsplit=1)[1], outcome)

    def test_never_finalizes_inconsistent_export(self):
        pages = [(1, b"a" * 256), (2, b"b" * 256)]
        begin, first, _, end = transfer(8, pages)
        next_begin, _, next_second, next_end = transfer(9, pages, crc_flip=1)
        duplicate = message(export.PAGE, 9, 1, b"c" * 256)
        same_end = list(transfer(9, pages))[-1]
        for second_attempt, error in (
            ([], "count or CRC"),
            ([next_begin, next_second, next_end], "END changed"),
            ([next_begin, duplicate, same_end], "page 1 changed"),
        ):
            with (
                self.subTest(error=error),
                tempfile.TemporaryDirectory() as directory,
                patch.object(export.secrets, "randbits", side_effect=[8, 9]),
            ):
                out = Path(directory) / "export"
                sockets = [FakeSocket([begin, first, end]), FakeSocket([])]
                if second_attempt:
                    sockets.extend([FakeSocket(second_attempt), FakeSocket([])])
                with (
                    patch.object(export.socket, "create_connection", side_effect=sockets),
                    self.assertRaisesRegex(ValueError, error),
                ):
                    export.export("localhost", 9090, 9091, 5, out, attempts=len(sockets) // 2)
                self.assertTrue((out / "flash.bin.part").is_file())
                self.assertFalse((out / "flash.bin").exists())
                self.assertIn("failed", (out / "export.log").read_text())

    def test_empty_end_without_begin_is_retried(self):
        first = list(transfer(8, []))
        second = list(transfer(9, []))
        sockets = [FakeSocket(first[1:]), FakeSocket([]), FakeSocket(second), FakeSocket([])]
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(export.secrets, "randbits", side_effect=[8, 9]),
            patch.object(export.socket, "create_connection", side_effect=sockets),
        ):
            out = Path(directory) / "export"
            stats = export.export("localhost", 9090, 9091, 5, out, attempts=2)
            self.assertEqual((stats["pages_sent"], stats["attempts"]), (0, 2))
            log = (out / "export.log").read_text()
            self.assertIn("received matching END before BEGIN", log)
            self.assertIn("attempt=2 request=00000009 begin_received", log)

    def test_command_and_incomplete_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for complete in (False, True):
                with self.subTest(complete=complete):
                    wire = list(transfer(0xF1, []))
                    data = FakeSocket(wire if complete else wire[:-1])
                    control = FakeSocket([])
                    out = root / str(complete)
                    with (
                        patch.object(export.secrets, "randbits", return_value=0xF1),
                        patch.object(
                            export.socket, "create_connection", side_effect=[data, control]
                        ),
                    ):
                        if complete:
                            stats = export.export("localhost", 9090, 9091, 5, out, attempts=1)
                            self.assertEqual(stats["sessions"], 0)
                        else:
                            with self.assertRaisesRegex(ValueError, "before flash export END"):
                                export.export("localhost", 9090, 9091, 5, out, attempts=1)
                    self.assertEqual(control.command, b"EXPORT000000f1")
                    self.assertEqual((out / "flash.bin").is_file(), complete)
                    self.assertEqual((out / "flash.bin.part").is_file(), not complete)


if __name__ == "__main__":
    unittest.main()

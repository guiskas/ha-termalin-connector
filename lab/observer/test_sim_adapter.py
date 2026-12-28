"""HAOS-024-OBS-002: simulated adapter, private reference, finite UTC ticks."""
import datetime as dt
import errno
import json
import os
import stat
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import observer as o
import sim_adapter as a

START = o.timestamp("2026-01-02T00:00:00Z")
PRE = START - dt.timedelta(minutes=5)
KEY = b"\x42" * 32  # explicitly synthetic, never production
NAME = "SYNTHETIC_PRIVATE_NAME"
ID = "00000000-0000-4000-8000-000000000001"
BOOT = 1234567890123456
SECRET = "SYNTHETIC_TOKEN_DO_NOT_STORE"


def fixture():
    return {
        "transport": "connected", "exit_code": 0, "duration_ms": 100,
        "inventory": {"name": NAME, "id": ID, "online": True, "ip": "192.0.2.1"},
        "host": {"arch": "amd64", "hassos": "18.4", "homeassistant": "2026.12.3",
                 "supervisor": "2026.12.4", "state": "running", "boot_timestamp": BOOT},
        "connector": {"version": "0.2.3", "state": "started", "boot": "auto",
                      "protected": True, "rating": 7, "watchdog": True, "enabled": True,
                      "token_empty": True, "auto_update": False, "token": SECRET},
        "ssh": {"version": "24.2.1", "state": "started", "boot": "auto", "protected": True,
                "user": SECRET},
        "stats": {"cpu_percent": 0.1, "memory_usage": 4 * 1024**2},
        "logs": {"status": "available", "window": "partial", "agent_version": "0.2.13",
                 "counts": {"tunnel_up": 1, "tunnel_down": 0}, "raw": SECRET},
        "raw_output": SECRET,
    }


class Clock:
    def __init__(self, value=PRE):
        self.value = value

    def __call__(self):
        return self.value


class AdapterSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "private"
        self.j = o.Journal(self.path)
        self.j.initialize(o.iso(START))
        self.clock = Clock()
        self.source = Mock(side_effect=fixture)
        self.s = a.SimulatedScheduler(self.j, KEY, self.clock, self.source)

    def tearDown(self):
        self.temp.cleanup()

    def baseline(self):
        self.assertEqual(self.s.capture_baseline()["outcome"], "PASS")

    def to_slot(self, i):
        self.clock.value = START + o.HOUR * (i-1) + dt.timedelta(minutes=5)

    def last(self):
        return self.j.snapshot(self.clock.value)[0]["records"][-1]

    def test_adapter_allowlist_and_reference_private(self):
        self.baseline()
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PASS")
        doc, _ = self.j.snapshot(self.clock.value)
        ref = (self.path / a.REF_FILE).read_bytes()
        combined = o.encode(doc) + ref
        for secret in (NAME, ID, str(BOOT), SECRET, "192.0.2.1"):
            self.assertNotIn(secret.encode(), combined)
        self.assertNotIn(KEY.hex().encode(), combined)
        self.assertNotIn(b'"tags"', o.encode(doc))
        self.assertEqual(self.last()["fields"]["token_empty"], True)
        self.assertEqual(self.last()["fields"]["identity_match"], "match")
        parsed = json.loads(ref)
        self.assertEqual(set(parsed["tags"]), set(a.PRIVATE))
        self.assertEqual(len(set(parsed["tags"].values())), 3)
        self.assertEqual(os.stat(self.path / a.REF_FILE).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.path / ".scheduler.lock").st_mode & 0o777, 0o600)

    def test_adapter_all_three_private_deviations(self):
        self.baseline()
        for i, field in enumerate(a.PRIVATE, 1):
            raw = fixture()
            if field == "name":
                raw["inventory"]["name"] = "OTHER_SYNTHETIC"
            elif field == "identity":
                raw["inventory"]["id"] = "00000000-0000-4000-8000-000000000002"
            else:
                raw["host"]["boot_timestamp"] += 1
            self.source.side_effect = lambda v=raw: v
            self.to_slot(i)
            self.assertEqual(self.s.tick()["outcome"], "FAIL")
            self.assertEqual(self.last()["fields"][field + "_match"], "changed")

    def test_adapter_missing_and_malformed_private_no_match(self):
        self.baseline()
        raw = fixture()
        raw["inventory"]["name"] = "\x00bad"
        raw["inventory"]["id"] = "not-a-uuid"
        raw["host"]["boot_timestamp"] = True
        self.source.side_effect = lambda: raw
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PARTIAL")
        self.assertEqual([self.last()["fields"][f + "_match"] for f in a.PRIVATE], ["unknown"] * 3)

    def test_adapter_offline_inventory_is_not_current_identity(self):
        self.baseline()
        raw = fixture()
        raw["inventory"]["online"] = False
        self.source.side_effect = lambda: raw
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PARTIAL")
        self.assertEqual(self.last()["fields"]["identity_match"], "unknown")
        self.assertEqual(self.last()["fields"]["name_match"], "unknown")
        self.assertEqual(self.last()["fields"]["boot_match"], "match")

    def test_adapter_uuid_canonicalization(self):
        raw = fixture()
        raw["inventory"]["id"] = "abcdefab-0000-4000-8000-000000000001"
        self.source.side_effect = lambda: raw
        self.baseline()
        raw["inventory"]["id"] = raw["inventory"]["id"].upper()
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PASS")

    def test_adapter_no_token_value_fallback(self):
        self.baseline()
        raw = fixture()
        raw["connector"].pop("token_empty")
        raw["connector"]["token"] = ""
        self.source.side_effect = lambda: raw
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PARTIAL")
        self.assertIsNone(self.last()["fields"]["token_empty"])

    def test_adapter_untrusted_types_and_logs_are_separate(self):
        self.baseline()
        raw = fixture()
        raw["stats"]["memory_usage"] = True
        raw["connector"]["protected"] = "true"
        raw["logs"]["status"] = "empty"
        self.source.side_effect = lambda: raw
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PARTIAL")
        row = self.last()
        self.assertIsNone(row["fields"]["memory_bytes"])
        self.assertIsNone(row["fields"]["protected"])
        self.assertIsNone(row["fields"]["agent_version"])
        self.assertEqual(row["logs"]["status"], "empty")
        self.assertIsNone(row["logs"]["counts"]["tunnel_up"])

    def test_adapter_explicit_nonempty_token_fails(self):
        self.baseline()
        raw = fixture()
        raw["connector"]["token_empty"] = False
        self.source.side_effect = lambda: raw
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "FAIL")

    def test_adapter_transport_exceptions(self):
        self.baseline()
        for i, (exc, expected, transport) in enumerate((
            (a.ConnectionFailure(SECRET), "UNREACHABLE", "unreachable"),
            (a.ConnectionTimeout(SECRET), "UNREACHABLE", "connection_timeout"),
            (a.CommandTimeout(SECRET), "PARTIAL", "command_timeout"),
            (RuntimeError(SECRET), "PARTIAL", "unknown"),
        ), 1):
            self.source.side_effect = exc
            self.to_slot(i)
            self.assertEqual(self.s.tick()["outcome"], expected)
            row = self.last()
            self.assertEqual(row["transport"], transport)
            self.assertTrue(all(v is None for v in row["fields"].values()))
            self.assertNotIn(SECRET, json.dumps(row))

    def test_adapter_nonzero_exit_clears_stale_fields(self):
        self.baseline()
        raw = fixture()
        raw["exit_code"] = 1
        self.source.side_effect = lambda: raw
        self.to_slot(1)
        self.assertEqual(self.s.tick()["outcome"], "PARTIAL")
        self.assertTrue(all(v is None for v in self.last()["fields"].values()))

    def test_reference_failed_baseline_not_pinned(self):
        for bad in ("transport", "identity", "profile"):
            raw = fixture()
            if bad == "transport":
                raw["transport"] = "unreachable"
            elif bad == "identity":
                raw["inventory"].pop("id")
            else:
                raw["connector"]["version"] = "0.2.4"
            self.source.side_effect = lambda v=raw: v
            self.assertEqual(self.s.capture_baseline()["result"], "baseline_rejected")
            self.assertFalse((self.path / a.REF_FILE).exists())
        self.source.side_effect = fixture
        self.baseline()

    def test_reference_no_automatic_capture(self):
        self.to_slot(1)
        self.assertEqual(self.s.tick()["result"], "baseline_required")
        self.assertEqual(self.s.capture_baseline()["result"], "initial_window_closed")
        self.source.assert_not_called()

    def test_reference_restart_same_key_and_no_repin(self):
        self.baseline()
        ref = (self.path / a.REF_FILE).read_bytes()
        self.to_slot(1)
        restarted = a.SimulatedScheduler(o.Journal(self.path), KEY, self.clock, self.source)
        self.assertEqual(restarted.tick()["outcome"], "PASS")
        raw = fixture()
        raw["inventory"]["name"] = "CHANGED_SYNTHETIC"
        self.source.side_effect = lambda: raw
        self.to_slot(2)
        self.assertEqual(restarted.tick()["outcome"], "FAIL")
        self.assertEqual((self.path / a.REF_FILE).read_bytes(), ref)

    def test_reference_wrong_key_and_tamper_no_read(self):
        self.baseline()
        count = self.source.call_count
        self.to_slot(1)
        wrong = a.SimulatedScheduler(self.j, b"\x43" * 32, self.clock, self.source)
        self.assertEqual(wrong.tick(), {"result": "error", "code": "INVALID_REFERENCE"})
        path = self.path / a.REF_FILE
        ref = json.loads(path.read_bytes())
        ref["tags"]["name"] = "0" * 64
        path.write_bytes(o.encode(ref))
        self.assertEqual(self.s.tick(), {"result": "error", "code": "INVALID_REFERENCE"})
        self.assertEqual(self.source.call_count, count)

    def test_reference_missing_after_baseline_fails_closed(self):
        self.baseline()
        (self.path / a.REF_FILE).unlink()
        self.to_slot(1)
        self.assertEqual(self.s.tick(), {"result": "error", "code": "REFERENCE_MISSING"})
        self.assertEqual(self.source.call_count, 1)

    def test_reference_symlink_rejected(self):
        self.baseline()
        ref = self.path / a.REF_FILE
        saved = self.path / "saved"
        ref.rename(saved)
        ref.symlink_to(saved)
        self.to_slot(1)
        self.assertEqual(self.s.tick()["result"], "error")
        self.assertEqual(self.source.call_count, 1)

    def test_reference_campaign_binding(self):
        self.baseline()
        other = self.path.parent / "other"
        j = o.Journal(other)
        j.initialize(o.iso(START + o.HOUR))
        ref = other / a.REF_FILE
        ref.write_bytes((self.path / a.REF_FILE).read_bytes())
        ref.chmod(0o600)
        s = a.SimulatedScheduler(j, KEY, self.clock, self.source)
        self.assertEqual(s.capture_baseline(), {"result": "error", "code": "INVALID_REFERENCE"})

    def test_reference_journal_commit_recovery_without_repin(self):
        with patch.object(self.j, "atomic", side_effect=o.JournalError("WRITE_FAILED")):
            self.assertEqual(self.s.capture_baseline(), {"result": "error", "code": "WRITE_FAILED"})
        ref = (self.path / a.REF_FILE).read_bytes()
        raw = fixture()
        raw["host"]["boot_timestamp"] += 1
        self.source.side_effect = lambda: raw
        self.assertEqual(self.s.capture_baseline()["result"], "baseline_changed")
        self.assertEqual((self.path / a.REF_FILE).read_bytes(), ref)
        self.source.side_effect = fixture
        self.baseline()

    def test_reference_write_failure_leaves_no_baseline(self):
        with patch.object(a.os, "replace", side_effect=OSError(errno.ENOSPC, SECRET)):
            self.assertEqual(self.s.capture_baseline(), {"result": "error", "code": "REFERENCE_WRITE_FAILED"})
        self.assertFalse((self.path / a.REF_FILE).exists())
        self.assertFalse(list(self.path.glob(".reference-*.tmp")))
        self.assertEqual(self.j.snapshot(PRE)[0]["records"], [])
        self.baseline()

    def test_reference_uncertain_after_replace_recovers_explicitly(self):
        real = a.os.fsync
        def fsync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError(errno.EIO, SECRET)
            return real(fd)
        with patch.object(a.os, "fsync", side_effect=fsync):
            self.assertEqual(self.s.capture_baseline(), {"result": "error", "code": "REFERENCE_WRITE_UNCERTAIN"})
        before = (self.path / a.REF_FILE).read_bytes()
        self.assertEqual(self.j.snapshot(PRE)[0]["records"], [])
        self.baseline()
        self.assertEqual((self.path / a.REF_FILE).read_bytes(), before)

    def test_reference_no_token_or_key_in_exported_error(self):
        self.baseline()
        self.to_slot(1)
        self.source.side_effect = RuntimeError(SECRET + KEY.hex())
        result = self.s.tick()
        self.assertEqual(result["outcome"], "PARTIAL")
        doc = self.j.snapshot(self.clock.value)[0]
        self.assertNotIn(SECRET, json.dumps(result) + json.dumps(doc))
        self.assertNotIn(KEY.hex(), json.dumps(result) + json.dumps(doc))

    def test_scheduler_48_slots_plus_initials_and_finish(self):
        self.baseline()
        self.assertEqual(self.s.capture_extra(1)["outcome"], "PASS")
        self.assertEqual(self.s.tick()["result"], "not_due")
        for i in range(1, 49):
            self.to_slot(i)
            self.assertEqual(self.s.tick()["outcome"], "PASS")
        report = self.j.snapshot(self.clock.value)[1]
        self.assertTrue(report["full_operational_pass"])
        self.assertEqual(report["counts"]["PASS"], 48)
        self.assertEqual(report["retained_initial_samples"], 2)
        self.clock.value = START + o.HOUR * 48
        self.assertEqual(self.s.tick()["result"], "finished")
        self.assertEqual(self.source.call_count, 50)

    def test_scheduler_restart_does_not_backfill_or_retry(self):
        self.baseline()
        self.to_slot(1)
        self.source.side_effect = a.ConnectionFailure(SECRET)
        self.assertEqual(self.s.tick()["outcome"], "UNREACHABLE")
        self.source.side_effect = fixture
        r = a.SimulatedScheduler(o.Journal(self.path), KEY, self.clock, self.source)
        self.assertEqual(r.tick()["result"], "duplicate_preserved")
        self.to_slot(4)
        self.assertEqual(r.tick()["outcome"], "PASS")
        summary = self.j.snapshot(self.clock.value)[1]
        self.assertEqual(summary["counts"]["MISSING"], 2)
        self.assertEqual(summary["counts"]["UNREACHABLE"], 1)
        self.assertEqual(summary["counts"]["PASS"], 1)
        self.assertEqual(summary["future_slots"], 44)
        self.assertEqual(self.source.call_count, 3)

    def test_scheduler_busy_skips_source(self):
        self.baseline()
        self.to_slot(1)
        with a.scheduler_lock(self.path):
            self.assertEqual(self.s.tick()["result"], "busy")
        self.assertEqual(self.source.call_count, 1)
        self.assertEqual(self.s.tick()["outcome"], "PASS")

    def test_scheduler_boundary_crossing_never_reassigned(self):
        self.baseline()
        self.clock.value = START + o.HOUR - dt.timedelta(seconds=1)
        def boundary():
            self.clock.value = START + o.HOUR
            return fixture()
        self.source.side_effect = boundary
        self.assertEqual(self.s.tick()["result"], "crossed_slot")
        self.assertEqual(self.j.snapshot(self.clock.value)[1]["counts"]["MISSING"], 2)
        self.source.side_effect = fixture
        self.assertEqual(self.s.tick()["outcome"], "PASS")
        self.assertEqual(self.last()["index"], 2)

    def test_scheduler_clock_regression_drops_attempt(self):
        self.baseline()
        self.to_slot(1)
        def rewind():
            self.clock.value -= dt.timedelta(seconds=1)
            return fixture()
        self.source.side_effect = rewind
        self.assertEqual(self.s.tick()["result"], "clock_regression")
        self.assertEqual(self.j.snapshot(self.clock.value)[1]["counts"]["MISSING"], 1)

    def test_scheduler_invalid_clock_no_poll(self):
        self.baseline()
        self.clock.value = dt.datetime(2026, 1, 2)
        self.assertEqual(self.s.tick(), {"result": "error", "code": "INVALID_CLOCK"})
        self.assertEqual(self.source.call_count, 1)

    def test_scheduler_interruption_leaves_missing(self):
        self.baseline()
        self.to_slot(1)
        self.source.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.s.tick()
        self.assertEqual(self.j.snapshot(self.clock.value)[1]["counts"]["MISSING"], 1)
        self.source.side_effect = fixture
        # Still the same open slot: no committed record exists, so explicit tick is valid.
        self.assertEqual(self.s.tick()["outcome"], "PASS")


if __name__ == "__main__":
    unittest.main()

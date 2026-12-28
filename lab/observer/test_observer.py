"""OBS-001–005: deterministic synthetic data; no real endpoints."""
import datetime as dt
import errno
import json
import multiprocessing as mp
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import observer as o

START = o.timestamp("2026-01-02T00:00:00Z")
FINAL = START + o.HOUR * 47 + dt.timedelta(minutes=5)


def sample(i=1, kind="slot", **changes):
    actual = START + o.HOUR * (i-1) + dt.timedelta(minutes=5) if kind == "slot" else START - dt.timedelta(minutes=5)
    data = {"kind": kind, "index": i, "observed_utc": o.iso(actual),
            "duration_ms": 100, "transport": "connected", "exit_code": 0,
            "fields": {**o.EXPECTED, "cpu_percent": 0.1, "memory_bytes": 4 * 1024**2,
                       "agent_version": "0.2.13"},
            "logs": {"status": "available", "window": "partial",
                     "counts": {"tunnel_up": 1, "tunnel_down": 0}}}
    data.update(changes)
    return data


def worker(path, i, queue):
    try:
        queue.put(o.Journal(path).ingest(sample(i), FINAL)["result"])
    except Exception:
        queue.put("error")


class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "private"
        self.j = o.Journal(self.path)
        self.j.initialize(o.iso(START))

    def tearDown(self):
        self.temp.cleanup()

    def snap(self, now=FINAL):
        return self.j.snapshot(now)

    # OBS-001
    def test_001_full_48_and_initials(self):
        self.j.ingest(sample(0, "baseline"), FINAL)
        self.j.ingest(sample(1, "extra"), FINAL)
        for i in range(1, 49):
            result = self.j.ingest(sample(i), FINAL)
            self.assertEqual(result["outcome"], "PASS")
        doc, s = self.snap()
        self.assertEqual(len(doc["records"]), 50)
        self.assertEqual(s["counts"], {"PASS": 48, "FAIL": 0, "UNREACHABLE": 0, "PARTIAL": 0, "MISSING": 0})
        self.assertEqual(s["technical_complete_slots"], 48)
        self.assertEqual(s["retained_initial_samples"], 2)
        self.assertTrue(s["full_operational_pass"])
        self.assertEqual(s["coverage_percent"]["technical_planned"], 100)
        self.assertEqual(s["coverage_percent"]["logs_available_due"], 100)
        self.assertEqual(s["max_memory_bytes"], 4194304)

    def test_001_retry_preserves_first_failure(self):
        self.j.ingest(sample(1, transport="unreachable", exit_code=None), FINAL)
        self.assertEqual(self.j.ingest(sample(1), FINAL)["result"], "duplicate_preserved")
        doc, s = self.snap()
        self.assertEqual(len(doc["records"]), 1)
        self.assertEqual(s["counts"]["UNREACHABLE"], 1)

    def test_001_future_and_late_slots(self):
        with self.assertRaisesRegex(o.JournalError, "FUTURE_SAMPLE"):
            self.j.ingest(sample(2), START)
        wrong = sample(1, observed_utc=o.iso(START + o.HOUR))
        with self.assertRaisesRegex(o.JournalError, "OUTSIDE_SLOT"):
            self.j.ingest(wrong, FINAL)
        _, s = self.snap(START - dt.timedelta(seconds=1))
        self.assertEqual((s["due_slots"], s["future_slots"], s["counts"]["MISSING"]), (0, 48, 0))

    def test_001_missing_baseline_blocks_full_pass(self):
        for i in range(1, 49):
            self.j.ingest(sample(i), FINAL)
        self.assertFalse(self.snap()[1]["full_operational_pass"])

    # OBS-002
    def test_002_distinct_outcomes_and_metrics(self):
        self.j.ingest(sample(1), FINAL)
        bad = sample(2)
        bad["fields"]["identity_match"] = "changed"
        bad["fields"]["cpu_percent"] = 0.7
        self.j.ingest(bad, FINAL)
        self.j.ingest(sample(3, transport="unreachable", exit_code=None), FINAL)
        self.j.ingest(sample(4, transport="connection_timeout", exit_code=None), FINAL)
        self.j.ingest(sample(5, transport="command_timeout", exit_code=None), FINAL)
        self.j.ingest(sample(6, exit_code=1), FINAL)
        partial = sample(7)
        partial["fields"].pop("token_empty")
        self.j.ingest(partial, FINAL)
        doc, s = self.snap()
        self.assertEqual(s["counts"], {"PASS": 1, "FAIL": 1, "UNREACHABLE": 2, "PARTIAL": 3, "MISSING": 41})
        self.assertEqual(s["technical_complete_slots"], 2)
        self.assertEqual(s["max_cpu_percent"], 0.7)
        for row in doc["records"]:
            if row["transport"] != "connected" or row["exit_code"] != 0:
                self.assertTrue(all(v is None for v in row["fields"].values()))
                self.assertEqual(row["logs"]["status"], "not_checked")

    def test_002_deviation_not_hidden_by_partial(self):
        data = sample()
        data["fields"]["protected"] = False
        data["fields"]["memory_bytes"] = None
        self.j.ingest(data, FINAL)
        row = self.snap()[0]["records"][0]
        self.assertEqual(row["outcome"], "FAIL")
        self.assertFalse(row["technical_complete"])

    def test_002_missing_duration_is_partial(self):
        self.j.ingest(sample(duration_ms=None), FINAL)
        self.assertEqual(self.snap()[1]["counts"]["PARTIAL"], 1)

    def test_002_log_error_is_separate(self):
        self.j.ingest(sample(logs={"status": "error"}), FINAL)
        _, s = self.snap()
        self.assertEqual(s["counts"]["PASS"], 1)
        self.assertEqual(s["log_status_counts"]["error"], 1)

    # OBS-003
    def test_003_allowlist_and_secrets(self):
        secret = "SYNTHETIC_SECRET_DO_NOT_STORE"
        raw = sample(token=secret, raw_logs=secret, private_id=secret)
        raw["fields"].update({"name": secret, "connector_version": secret,
                              "token_empty": secret, "cpu_percent": True, "memory_bytes": -1,
                              "identity_match": secret, "ssh_version": "192.0.2.1",
                              "ha_state": "\x1b[31m" + secret})
        raw["logs"]["line"] = secret
        raw["logs"]["counts"]["tunnel_up"] = secret
        self.j.ingest(raw, FINAL)
        obj, s = self.snap()
        payload = o.encode(obj)
        self.assertNotIn(secret.encode(), payload)
        self.assertNotIn(b"192.0.2.1", payload)
        self.assertNotIn(b"raw_logs", payload)
        row = obj["records"][0]
        for k in ("connector_version", "token_empty", "cpu_percent", "memory_bytes", "identity_match", "ssh_version", "ha_state"):
            self.assertIsNone(row["fields"][k])
        self.assertIsNone(row["logs"]["counts"]["tunnel_up"])
        self.assertEqual(s["counts"]["PARTIAL"], 1)

    def test_003_unknown_enum_is_not_success(self):
        r = sample()
        r["fields"]["name_match"] = "unknown"
        self.j.ingest(r, FINAL)
        self.assertEqual(self.snap()[1]["counts"]["PARTIAL"], 1)

    def test_003_decode_duplicate_and_nonfinite(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'\xff'):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(o.JournalError, "INVALID_JSON"):
                    o.decode(raw)

    def test_003_invalid_cli_does_not_echo(self):
        secret = "SYNTHETIC_SECRET_DO_NOT_ECHO"
        script = str(Path(o.__file__).resolve())
        for argv, data in [(["ingest", secret], b""), (["ingest"], b'{"kind":"' + secret.encode() + b'"}'),
                           (["ingest"], b"x" * (o.MAX_INPUT + 1))]:
            r = subprocess.run([sys.executable, script, "--directory", str(self.path), *argv],
                               input=data, capture_output=True, check=False)
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn(secret.encode(), r.stdout + r.stderr)
            self.assertLess(len(r.stderr), 120)

    # OBS-004
    def test_004_permissions_and_restart(self):
        self.j.ingest(sample(), FINAL)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o700)
        for name in ("journal.json", ".lock"):
            self.assertEqual(stat.S_IMODE((self.path / name).stat().st_mode), 0o600)
        self.assertEqual(o.Journal(self.path).snapshot(FINAL)[1]["counts"]["PASS"], 1)

    def test_004_age_rotation_and_duplicate_tombstone(self):
        now = START + o.HOUR * 2
        j = o.Journal(self.path, age=3600)
        self.j.ingest(sample(1), START + dt.timedelta(minutes=5))
        doc, s = j.snapshot(now)
        self.assertEqual(doc["evicted"]["age"], 1)
        self.assertEqual(s["evicted_due"], 1)
        self.assertEqual(s["never_recorded_due"], 2)
        self.assertEqual(j.ingest(sample(1), now)["result"], "duplicate_preserved")
        self.assertEqual(j.snapshot(now)[1]["counts"]["MISSING"], 3)

    def test_004_count_rotation(self):
        j = o.Journal(self.path, count=2)
        for i in (1, 2, 3):
            j.ingest(sample(i), FINAL)
        doc, s = j.snapshot(FINAL)
        self.assertEqual(len(doc["records"]), 2)
        self.assertEqual(doc["evicted"]["count"], 1)
        self.assertEqual(s["evicted_due"], 1)

    def test_004_byte_rotation(self):
        j = o.Journal(self.path, size=3000)
        for i in range(1, 8):
            j.ingest(sample(i), FINAL)
        doc, s = j.snapshot(FINAL)
        self.assertGreater(doc["evicted"]["size"], 0)
        self.assertLessEqual((self.path / "journal.json").stat().st_size, 3000)
        self.assertEqual(s["evicted_due"] + s["retained_slots"], 7)

    def test_004_failed_replace_preserves_committed(self):
        self.j.ingest(sample(1), FINAL)
        before = (self.path / "journal.json").read_bytes()
        with patch.object(o.os, "replace", side_effect=OSError(errno.ENOSPC, "SECRET")):
            with self.assertRaisesRegex(o.JournalError, "^WRITE_FAILED$"):
                self.j.ingest(sample(2), FINAL)
        self.assertEqual((self.path / "journal.json").read_bytes(), before)
        self.assertEqual(list(self.path.glob(".journal-*.tmp")), [])
        self.assertEqual(self.snap()[1]["counts"]["PASS"], 1)

    def test_004_uncertain_after_replace_no_duplicate(self):
        real = o.os.fsync
        def fsync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError(errno.EIO, "synthetic")
            return real(fd)
        with patch.object(o.os, "fsync", side_effect=fsync):
            with self.assertRaisesRegex(o.JournalError, "^WRITE_UNCERTAIN$"):
                self.j.ingest(sample(1), FINAL)
        self.assertEqual(self.j.ingest(sample(1), FINAL)["result"], "duplicate_preserved")
        self.assertEqual(self.snap()[1]["retained_slots"], 1)

    def test_004_abandoned_temporary_is_recovered(self):
        self.j.ingest(sample(), FINAL)
        tmp = self.path / (".journal-" + "0" * 24 + ".tmp")
        tmp.touch(mode=0o600)
        tmp.write_bytes(b"partial")
        self.assertEqual(self.snap()[1]["counts"]["PASS"], 1)
        self.assertFalse(tmp.exists())

    def test_004_concurrent_writers(self):
        ctx = mp.get_context("spawn")
        queue = ctx.Queue()
        workers = [ctx.Process(target=worker, args=(self.path, i, queue)) for i in (1, 2, 3, 1, 3, 4)]
        for p in workers:
            p.start()
        try:
            results = [queue.get(timeout=15) for _ in workers]
            self.assertEqual(results.count("recorded"), 4)
            self.assertEqual(results.count("duplicate_preserved"), 2)
        finally:
            for p in workers:
                p.join(5)
                if p.is_alive():
                    p.terminate()
                    p.join()
            queue.close()
        self.assertEqual(self.snap()[1]["counts"]["PASS"], 4)

    def test_004_symlink_and_insecure_mode_rejected(self):
        target = self.path / "journal.json"
        saved = self.path / "saved.json"
        target.rename(saved)
        target.symlink_to(saved)
        with self.assertRaises(OSError):
            self.snap()
        target.unlink()
        saved.rename(target)
        target.chmod(0o644)
        with self.assertRaisesRegex(o.JournalError, "UNSAFE_STORAGE"):
            self.snap()

    def test_004_clock_rollback_fails_closed(self):
        self.j.ingest(sample(1), FINAL)
        before = (self.path / "journal.json").read_bytes()
        with self.assertRaisesRegex(o.JournalError, "CLOCK_ROLLBACK"):
            self.snap(START)
        self.assertEqual((self.path / "journal.json").read_bytes(), before)

    def test_004_corrupted_journal_not_overwritten(self):
        self.j.ingest(sample(), FINAL)
        path = self.path / "journal.json"
        obj = json.loads(path.read_bytes())
        obj["records"][0]["raw_secret"] = "synthetic"
        path.write_bytes(o.encode(obj))
        before = path.read_bytes()
        with self.assertRaisesRegex(o.JournalError, "CORRUPT"):
            self.j.ingest(sample(2), FINAL)
        self.assertEqual(path.read_bytes(), before)

    # OBS-005
    def test_005_log_states_and_non_additive_counts(self):
        for i, status in enumerate(("available", "available", "empty", "error", "not_checked"), 1):
            self.j.ingest(sample(i, logs={"status": status, "window": "partial",
                                          "counts": {"tunnel_up": 5, "wrapper_error": 0}}), FINAL)
        doc, s = self.snap()
        self.assertEqual(s["log_status_counts"], {"available": 2, "empty": 1, "error": 1, "not_checked": 1})
        self.assertEqual(s["log_missing_slots"], 43)
        self.assertIsNone(s["event_totals"])
        for row in doc["records"][2:]:
            self.assertTrue(all(v is None for v in row["logs"]["counts"].values()))
            self.assertEqual(row["logs"]["window"], "unknown")
        self.assertEqual(s["counts"]["PASS"], 5)

    def test_005_out_of_order_and_unknown_counts(self):
        self.j.ingest(sample(3, logs={"status": "available", "window": "partial", "counts": {}}), FINAL)
        self.j.ingest(sample(1, logs={"status": "available", "window": "unknown", "counts": {"wrapper_error": -1}}), FINAL)
        self.j.ingest(sample(2, logs={"status": "available", "window": "complete", "counts": {"tunnel_down": 0}}), FINAL)
        doc, s = self.snap()
        self.assertEqual([r["index"] for r in doc["records"]], [1, 2, 3])
        self.assertIsNone(doc["records"][0]["logs"]["counts"]["wrapper_error"])
        self.assertEqual(doc["records"][1]["logs"]["counts"]["tunnel_down"], 0)
        self.assertIsNone(doc["records"][2]["logs"]["counts"]["tunnel_down"])
        self.assertIsNone(s["event_totals"])

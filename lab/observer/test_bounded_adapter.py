"""OBS-003: actual local subprocess deadline, cancellation and integration tests."""
import contextlib
import datetime as dt
import io
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import observer as o
import sim_adapter as a
import bounded_adapter as b
from fixture_worker import CANARY, fixture
from test_sim_adapter import Clock, START, PRE, KEY


class FrameTests(unittest.TestCase):
    def test_strict_utf8_json_object(self):
        for frame in (b"", b"[]", b"null", b"{}{}", b'{"a":1,"a":2}',
                      b'{"a":{"x":1,"x":2}}', b'{"x":NaN}', b'{"x":Infinity}',
                      b'{"x":1e999}', b'{"x":"\xff"}', b"[" * 2000,
                      b" " * (b.MAX_FRAME + 1)):
            with self.subTest(frame=frame[:32]):
                with self.assertRaises(o.JournalError):
                    b.decode_frame(frame)
        self.assertEqual(b.decode_frame(b'{"x":1.5}\n'), {"x": 1.5})

    def test_exact_frame_limit(self):
        self.assertEqual(b.decode_frame(b"{}" + b" " * (b.MAX_FRAME - 2)), {})

    def test_project_drop_unneeded_data_and_measured_duration(self):
        projected = b.project(fixture(), 14)
        encoded = o.encode(projected)
        for value in (CANARY, "192.0.2.3", "raw_output", '"token"', '"user"', '"raw"'):
            self.assertNotIn(value.encode(), encoded)
        self.assertEqual(projected["duration_ms"], 14)
        self.assertEqual(projected["connector"]["token_empty"], True)

    def test_project_values_not_inferred(self):
        raw = fixture()
        raw["connector"]["token_empty"] = "true"
        raw["stats"]["memory_usage"] = False
        raw["logs"]["status"] = "empty"
        projected = b.project(raw, 4)
        self.assertIsNone(projected["connector"]["token_empty"])
        self.assertIsNone(projected["stats"]["memory_usage"])
        self.assertIsNone(projected["logs"]["counts"]["tunnel_up"])
        self.assertNotIn("agent_version", projected["logs"])

    def test_project_invalid_inventory_and_stale_fields(self):
        raw = fixture()
        raw["inventory"]["online"] = False
        p = b.project(raw, 1)
        self.assertIsNone(p["inventory"]["id"])
        self.assertIsNone(p["inventory"]["name"])
        raw["exit_code"] = 1
        self.assertEqual(set(b.project(raw, 1)), {"transport", "exit_code", "duration_ms"})


class WorkerTests(unittest.TestCase):
    def run_child(self, mode, timeout=2, cancel=None, after_spawn=None):
        source = b.BoundedFixtureSource(mode, timeout=timeout, cancel=cancel)
        real = b.subprocess.Popen
        procs = []
        def tracked(*args, **kwargs):
            proc = real(*args, **kwargs)
            procs.append(proc)
            if after_spawn is not None:
                after_spawn()
            return proc
        with patch.object(b.subprocess, "Popen", side_effect=tracked):
            result = source()
        self.assertEqual(len(procs), 1)
        self.assertIsNotNone(procs[0].returncode)
        self.assertTrue(procs[0].stdout.closed)
        # waitpid confirms no unreaped direct child remains.
        with self.assertRaises(ChildProcessError):
            os.waitpid(procs[0].pid, os.WNOHANG)
        return source.last_result, result

    def test_success_and_duration_measured(self):
        status, r = self.run_child("pass")
        self.assertEqual(status, "completed")
        self.assertEqual(r["exit_code"], 0)
        self.assertLess(r["duration_ms"], 2500)
        self.assertNotEqual(r["duration_ms"], 999999)

    def test_actual_timeout_kills_and_reaps(self):
        before = time.monotonic()
        status, r = self.run_child("hang", .15)
        self.assertEqual(status, "deadline")
        self.assertEqual(r["transport"], "command_timeout")
        self.assertLess(time.monotonic() - before, 2)
        self.assertIsNone(r["exit_code"])

    def test_eof_without_exit_is_bounded(self):
        status, r = self.run_child("early_eof", .15)
        self.assertEqual(status, "deadline")
        self.assertEqual(r["transport"], "command_timeout")

    def test_cancellation_before_spawn(self):
        event = threading.Event()
        event.set()
        source = b.BoundedFixtureSource(cancel=event)
        with patch.object(b.subprocess, "Popen") as popen:
            r = source()
        popen.assert_not_called()
        self.assertEqual(source.last_result, "cancelled")
        self.assertEqual(r["transport"], "unknown")

    def test_cancel_during_blocked_child(self):
        event = threading.Event()
        timer = threading.Timer(.12, event.set)
        before = time.monotonic()
        try:
            status, r = self.run_child("hang", 3, event, timer.start)
        finally:
            timer.cancel()
            if timer.ident is not None:
                timer.join()
        self.assertEqual(status, "cancelled")
        self.assertEqual(r["transport"], "unknown")
        self.assertLess(time.monotonic() - before, 2)

    def test_over_cap_kills_and_reaps(self):
        status, r = self.run_child("oversize")
        self.assertEqual(status, "output_limit")
        self.assertEqual(r["transport"], "unknown")

    def test_stderr_discarded_no_deadlock(self):
        status, r = self.run_child("stderr")
        self.assertEqual(status, "completed")
        self.assertNotIn(CANARY.encode(), o.encode(r))

    def test_invalid_frames_fail_closed(self):
        for mode in ("invalid_json", "duplicate", "invalid_utf8", "trailing", "nonfinite", "not_object"):
            with self.subTest(mode=mode):
                status, r = self.run_child(mode)
                self.assertEqual(status, "invalid_frame")
                self.assertEqual(set(r), {"transport", "exit_code", "duration_ms"})

    def test_nonzero_worker_exit_discard_success_frame(self):
        status, r = self.run_child("nonzero")
        self.assertEqual(status, "worker_exit")
        self.assertEqual(r["transport"], "unknown")
        self.assertIsNone(r["exit_code"])
        self.assertNotIn("host", r)

    def test_spawn_exception_no_text_leak(self):
        source = b.BoundedFixtureSource()
        with patch.object(b.subprocess, "Popen", side_effect=OSError(CANARY)):
            r = source()
        self.assertEqual(source.last_result, "worker_error")
        self.assertNotIn(CANARY.encode(), o.encode(r))

    def test_invalid_inputs_never_spawn(self):
        with patch.object(b.subprocess, "Popen") as popen:
            for kw in ({"scenario":"not-a-scenario"}, {"timeout":0}, {"timeout":True},
                       {"timeout":float("inf")}, {"timeout":11}, {"cancel":"no"}):
                with self.subTest(kw=kw):
                    with self.assertRaises(o.JournalError):
                        b.BoundedFixtureSource(**kw)
            source = b.BoundedFixtureSource()
            source.scenario = "invalid"
            self.assertEqual(source()["transport"], "unknown")
            self.assertEqual(source.last_result, "invalid_scenario")
        popen.assert_not_called()

    def test_explicit_child_environment_and_no_shell(self):
        source = b.BoundedFixtureSource()
        real = b.subprocess.Popen
        with patch.dict(os.environ, {"OBS003_PRIVATE_TEST_VARIABLE":CANARY}):
            with patch.object(b.subprocess, "Popen", wraps=real) as p:
                self.assertEqual(source()["transport"], "connected")
            args, kw = p.call_args
        self.assertEqual(args[0][1:3], ["-I", "-B"])
        self.assertFalse(kw.get("shell", False))
        self.assertEqual(kw["env"], {"LANG":"C.UTF-8"})
        self.assertTrue(kw["close_fds"])
        self.assertEqual(kw["stdin"], b.subprocess.DEVNULL)
        self.assertEqual(kw["stderr"], b.subprocess.DEVNULL)

    def test_cleanup_uncertainty_blocks_next_worker(self):
        # Simulate the wait reporting an OS timeout AFTER a real kill/reap.
        # This verifies the latch without leaving any actual child alive.
        real = b.subprocess.Popen
        source = b.BoundedFixtureSource("hang", timeout=.1)
        def tracked(*args, **kwargs):
            proc = real(*args, **kwargs)
            wait = proc.wait
            def pretend_timeout(*a, **k):
                wait(*a, **k)
                raise b.subprocess.TimeoutExpired("synthetic-worker", .5)
            proc.wait = pretend_timeout
            return proc
        with patch.object(b.subprocess, "Popen", side_effect=tracked) as popen:
            result = source()
            self.assertEqual(source.last_result, "cleanup_failed")
            self.assertEqual(result["transport"], "unknown")
            source()
            self.assertEqual(popen.call_count, 1)

    def test_direct_concurrent_use_does_not_spawn(self):
        source = b.BoundedFixtureSource()
        self.assertTrue(source._active.acquire())
        try:
            with patch.object(b.subprocess, "Popen") as popen:
                self.assertEqual(source()["transport"], "unknown")
            popen.assert_not_called()
        finally:
            source._active.release()


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name) / "journal"
        self.j = o.Journal(self.dir)
        self.j.initialize(o.iso(START))
        self.clock = Clock(PRE)
        self.source = b.BoundedFixtureSource()
        self.scheduler = a.SimulatedScheduler(self.j, KEY, self.clock, self.source)

    def tearDown(self):
        self.temp.cleanup()

    def baseline(self):
        self.assertEqual(self.scheduler.capture_baseline()["outcome"], "PASS")

    def at(self, i):
        self.clock.value = START + o.HOUR * (i - 1) + dt.timedelta(minutes=1)

    def test_full_campaign_real_local_workers_injected_clock(self):
        self.baseline()
        self.assertEqual(self.scheduler.capture_extra(1)["outcome"], "PASS")
        for i in range(1, 49):
            self.at(i)
            self.assertEqual(self.scheduler.tick()["outcome"], "PASS")
        doc, summary = self.j.snapshot(self.clock.value)
        self.assertEqual(len(doc["records"]), 50)
        self.assertEqual(summary["counts"]["PASS"], 48)
        self.assertTrue(summary["full_operational_pass"])

    def test_mixed_slots_immutable_failures_and_resume(self):
        self.baseline()
        modes = (("hang", "PARTIAL"), ("unreachable", "UNREACHABLE"),
                 ("changed", "FAIL"), ("missing_token", "PARTIAL"),
                 ("stale", "PARTIAL"), ("empty_logs", "PASS"))
        for i, (mode, outcome) in enumerate(modes, 1):
            self.at(i)
            self.source.scenario = mode
            self.source.timeout = .15 if mode == "hang" else 2
            self.assertEqual(self.scheduler.tick()["outcome"], outcome)
        self.source.scenario = "pass"
        self.clock.value = START + o.HOUR * 5 + dt.timedelta(minutes=2)
        self.assertEqual(self.scheduler.tick()["result"], "duplicate_preserved")
        # Resume at slot 8, leaving slot 7 MISSING.
        self.at(8)
        self.scheduler = a.SimulatedScheduler(self.j, KEY, self.clock, self.source)
        self.assertEqual(self.scheduler.tick()["outcome"], "PASS")
        doc, summary = self.j.snapshot(self.clock.value)
        self.assertEqual(summary["counts"], {"PASS":2,"FAIL":1,"UNREACHABLE":1,"PARTIAL":3,"MISSING":1})
        self.assertEqual(summary["future_slots"], 40)
        # Timeout had no stale successful metrics.
        row = next(r for r in doc["records"] if r["key"] == "slot:1")
        self.assertEqual(row["transport"], "command_timeout")
        self.assertTrue(all(v is None for v in row["fields"].values()))

    def test_cancel_is_partial_no_repair_or_replace(self):
        self.baseline()
        self.at(1)
        self.source.cancel.set()
        self.assertEqual(self.scheduler.tick()["outcome"], "PARTIAL")
        self.source.cancel.clear()
        self.assertEqual(self.scheduler.tick()["result"], "duplicate_preserved")
        row = self.j.snapshot(self.clock.value)[0]["records"][-1]
        self.assertEqual(row["transport"], "unknown")
        self.assertIsNone(row["exit_code"])

    def test_rejected_baseline_does_not_pin(self):
        self.source.scenario = "nonzero"
        self.assertEqual(self.scheduler.capture_baseline()["result"], "baseline_rejected")
        self.assertFalse((self.dir / a.REF_FILE).exists())
        self.at(1)
        self.assertEqual(self.scheduler.tick()["result"], "baseline_required")

    def test_secret_canaries_absent_from_journal_and_export(self):
        self.baseline()
        self.at(1)
        self.source.scenario = "stderr"
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(self.scheduler.tick()["outcome"], "PASS")
        doc, summary = self.j.snapshot(self.clock.value)
        exported = o.encode({"journal":doc, "summary":summary})
        all_bytes = exported + (self.dir / a.REF_FILE).read_bytes() + out.getvalue().encode() + err.getvalue().encode()
        raw = fixture()
        for value in (CANARY, "192.0.2.3", raw["inventory"]["id"],
                      raw["inventory"]["name"], str(raw["host"]["boot_timestamp"]), KEY.hex()):
            self.assertNotIn(value.encode(), all_bytes)
        self.assertNotIn(b'"tags"', exported)

    def test_crossed_slot_discards_even_completed_worker(self):
        self.baseline()
        self.at(1)
        def crosses():
            raw = self.source()
            self.at(2)
            return raw
        self.scheduler.source = crosses
        self.assertEqual(self.scheduler.tick()["result"], "crossed_slot")
        self.assertEqual(self.j.snapshot(self.clock.value)[1]["retained_slots"], 0)


if __name__ == "__main__":
    unittest.main()

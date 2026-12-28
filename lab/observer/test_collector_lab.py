"""OBS-005 local subprocess/pipe fault injection and full collector integration."""
import datetime as dt
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import observer as o
import sim_adapter as a
import integration_contract as c
import collector_lab as lab
from fake_ha_cli import CANARY, NAME, BOOT
from test_sim_adapter import Clock, START, PRE, KEY

ID="00000000-0000-4000-8000-000000000006"
SINCE=1767225600
UNTIL=SINCE+3600
NOW="2026-01-01T23:55:00Z"


def row():
    return {"id":ID,"name":NAME,"online":True,"login_user":"SYNTHETIC_LOGIN",
            "policy":"full","allowedCommands":[],"ownerNote":"fixture "+CANARY,
            "ip":"192.0.2.5"}


def approved(r,now=NOW):
    return {"approved":True,"scope":"manual_read_only","approved_at":now,
            "expires_at":o.iso(o.timestamp(now)+dt.timedelta(seconds=900)),
            "binding":c.review_binding(r,lab.PLAN)}


def collect(modes=None,**kwargs):
    return lab.FixtureCollector(**kwargs).collect(modes=modes,since_epoch=SINCE,until_epoch=UNTIL)


def readout(r):
    return o.decode(r["reply"]["output"])


class PipeTests(unittest.TestCase):
    def run_child(self, mode, *, input_bytes=None, cap=4096, duration=1, cancel=None, after_spawn=None):
        cancel=cancel or threading.Event()
        real=lab.subprocess.Popen
        procs=[]
        def tracked(*args,**kwargs):
            p=real(*args,**kwargs)
            procs.append(p)
            if after_spawn:
                after_spawn()
            return p
        with patch.object(lab.subprocess,"Popen",side_effect=tracked):
            r=lab._pump([lab.sys.executable,"-I","-B",str(lab.FAKE),"ha_info",mode],
                        input_bytes,cap,time.monotonic()+duration,cancel)
        self.assertEqual(len(procs),1)
        self.assertIsNotNone(procs[0].returncode)
        self.assertTrue(procs[0].stdout.closed)
        if procs[0].stdin is not None:
            self.assertTrue(procs[0].stdin.closed)
        with self.assertRaises(ChildProcessError):
            os.waitpid(procs[0].pid,os.WNOHANG)
        return r

    def test_success_stdout_transient(self):
        r=self.run_child("ok")
        self.assertEqual(r.status,"ok")
        self.assertIn(CANARY.encode(),r.output)  # raw synthetic bytes stay in runner memory
        self.assertNotIn(CANARY,repr(r))

    def test_nonzero_discards_valid_stdout(self):
        r=self.run_child("nonzero")
        self.assertEqual(r.status,"nonzero")
        self.assertEqual(r.exit_code,17)
        self.assertIsNone(r.output)

    def test_read_cap_kills_reaps(self):
        r=self.run_child("oversize",cap=1024)
        self.assertEqual(r.status,"output_limit")
        self.assertIsNone(r.output)

    def test_hang_kills_reaps(self):
        start=time.monotonic()
        r=self.run_child("hang",duration=.12)
        self.assertEqual(r.status,"timeout")
        self.assertIsNone(r.output)
        self.assertLess(time.monotonic()-start,2)

    def test_eof_does_not_mean_exit(self):
        r=self.run_child("early_eof",duration=.12)
        self.assertEqual(r.status,"timeout")

    def test_cancel_during_read_reaped(self):
        e=threading.Event()
        timer=threading.Timer(.09,e.set)
        try:
            r=self.run_child("hang",cancel=e,after_spawn=timer.start)
        finally:
            timer.cancel()
            if timer.ident is not None:
                timer.join()
        self.assertEqual(r.status,"cancelled")

    def test_stderr_not_captured_and_no_deadlock(self):
        r=self.run_child("stderr")
        self.assertEqual(r.status,"ok")
        self.assertLess(len(r.output),4096)

    def test_broken_input_pipe_discards_output(self):
        # A fixed fixture deliberately closes stdin before consuming a large input.
        r=self.run_child("stdin_closed",input_bytes=b"x"*(256*1024))
        self.assertEqual(r.status,"input_pipe_error")
        self.assertIsNone(r.output)

    def test_deadline_while_large_input_blocked(self):
        r=self.run_child("hang",input_bytes=b"x"*(256*1024),duration=.12)
        self.assertEqual(r.status,"timeout")
        self.assertIsNone(r.output)

    def test_cancellation_before_spawn(self):
        e=threading.Event();e.set()
        with patch.object(lab.subprocess,"Popen") as p:
            r=lab._pump(["not-used"],None,100,time.monotonic()+1,e)
        p.assert_not_called()
        self.assertEqual(r.status,"cancelled")

    def test_spawn_error_fixed_diagnostic(self):
        with patch.object(lab.subprocess,"Popen",side_effect=OSError(CANARY)):
            r=lab._pump(["not-used"],None,100,time.monotonic()+1,threading.Event())
        self.assertEqual(r.status,"worker_error")
        self.assertNotIn(CANARY,repr(r))

    def test_cleanup_uncertainty_no_output(self):
        # Inject a reported timeout *after* actually reaping the real child.
        real=lab.subprocess.Popen
        def tracked(*args,**kwargs):
            p=real(*args,**kwargs)
            wait=p.wait
            def pretend(*a,**k):
                wait(*a,**k)
                raise lab.subprocess.TimeoutExpired("synthetic",.5)
            p.wait=pretend
            return p
        with patch.object(lab.subprocess,"Popen",side_effect=tracked):
            result=lab._pump([lab.sys.executable,"-I","-B",str(lab.FAKE),"ha_info","hang"],
                             None,4096,time.monotonic()+.1,threading.Event())
        self.assertEqual(result.status,"cleanup_failed")
        self.assertIsNone(result.output)


class CollectorTests(unittest.TestCase):
    def test_all_six_reads_and_jq(self):
        r=collect()
        self.assertEqual(r["reason"],"projected")
        self.assertEqual(r["sections"],{**dict.fromkeys(lab.SECTIONS,"ok"),"projection":"ok"})
        p=readout(r)
        self.assertEqual(p["host"]["boot_timestamp"],BOOT)
        self.assertIs(p["connector"]["token_empty"],True)
        self.assertEqual(p["stats"]["memory_usage"],7401472)
        for val in (CANARY,NAME,"192.0.2.5","authorized_keys","options","environment","machine_id","ssh_user"):
            self.assertNotIn(val.encode(),r["reply"]["output"])

    def test_failed_section_does_not_poison_other_reads(self):
        r=collect({"stats":"nonzero"})
        self.assertEqual(r["reason"],"projected")
        self.assertEqual(r["sections"]["stats"],"nonzero")
        self.assertTrue(all(v is None for v in readout(r)["stats"].values()))
        self.assertTrue(readout(r)["connector"]["token_empty"])

    def test_invalid_source_frames(self):
        for mode in ("invalid_json","duplicate","invalid_utf8","trailing","nonfinite","not_object","empty"):
            with self.subTest(mode=mode):
                r=collect({"stats":mode})
                self.assertEqual(r["sections"]["stats"],"invalid_frame")
                self.assertTrue(all(v is None for v in readout(r)["stats"].values()))

    def test_non_ok_envelope_discarded(self):
        r=collect({"connector":"error_envelope"})
        self.assertEqual(r["sections"]["connector"],"source_error")
        self.assertTrue(all(v is None for v in readout(r)["connector"].values()))

    def test_read_oversize_partial(self):
        r=collect({"host_info":"oversize"})
        self.assertEqual(r["sections"]["host_info"],"output_limit")
        self.assertIsNone(readout(r)["host"]["boot_timestamp"])

    def test_per_read_deadline_partial(self):
        r=collect({"stats":"hang"},per_read=.18,total=5)
        self.assertEqual(r["sections"]["stats"],"timeout")
        self.assertEqual(r["reason"],"projected")
        self.assertIsNone(readout(r)["stats"]["memory_usage"])

    def test_global_deadline_no_frame(self):
        r=collect({"ha_info":"hang"},per_read=2,total=.12)
        self.assertEqual(r["reason"],"timeout")
        self.assertEqual(r["reply"]["transport"],"command_timeout")
        self.assertNotIn("output",r["reply"])
        self.assertEqual(set(r["sections"]),{"ha_info"})

    def test_global_cancel_no_frame(self):
        event=threading.Event();event.set()
        with patch.object(lab.subprocess,"Popen") as p:
            r=collect(cancel=event)
        p.assert_not_called()
        self.assertEqual(r["reason"],"cancelled")
        self.assertNotIn("output",r["reply"])

    def test_masked_or_forged_token_semantics_unknown(self):
        for mode in ("token_masked","forged_semantics","token_missing"):
            with self.subTest(mode=mode):
                p=readout(collect({"connector":mode}))
                self.assertIsNone(p["connector"]["token_empty"])

    def test_nonempty_token_only_boolean(self):
        r=collect({"connector":"token_nonempty"})
        self.assertIs(readout(r)["connector"]["token_empty"],False)
        self.assertNotIn(CANARY.encode(),r["reply"]["output"])

    def test_json_integer_precision_guard(self):
        p=readout(collect({"host_info":"precision_edge"}))
        self.assertIsNone(p["host"]["boot_timestamp"])

    def test_type_alias_not_coerced_and_zero_preserved(self):
        p=readout(collect({"connector":"wrong_type","stats":"zero_stats"}))
        self.assertIsNone(p["connector"]["rating"])
        self.assertIsNone(p["connector"]["protected"])
        self.assertIsNone(p["connector"]["watchdog"])
        self.assertEqual(p["stats"],{"cpu_percent":0,"memory_usage":0})

    def test_logs_window_recognized_lines_not_events(self):
        logs=readout(collect())["logs"]
        self.assertEqual(logs["window"],"partial")
        self.assertEqual(logs["counts"],{"agent_start":1,"identity_reuse":1,
                                         "tunnel_up":1,"tunnel_down":0,"wrapper_error":1})

    def test_empty_and_untimestamped_logs(self):
        for mode,expected in (("empty","empty"),("log_no_time","available")):
            p=readout(collect({"logs":mode}))["logs"]
            self.assertEqual(p["status"],expected)
            self.assertEqual(p["window"],"unknown")
            self.assertTrue(all(v is None for v in p["counts"].values()))

    def test_invalid_log_line_bounds_and_encoding(self):
        for mode in ("log_long_line","log_many_lines","log_unterminated","invalid_utf8","nonzero","oversize"):
            with self.subTest(mode=mode):
                r=collect({"logs":mode})
                p=readout(r)["logs"]
                self.assertEqual(p["status"],"error")
                self.assertTrue(all(v is None for v in p["counts"].values()))

    def test_large_valid_log_input_pumps_to_real_jq(self):
        r=collect({"logs":"log_large_valid"})
        self.assertEqual(r["reason"],"projected")
        self.assertEqual(readout(r)["logs"]["counts"]["wrapper_error"],250)
        self.assertNotIn(CANARY.encode(),r["reply"]["output"])

    def test_jq_missing_no_projection(self):
        with patch.object(lab.shutil,"which",return_value=None):
            r=collect()
        self.assertEqual(r["reason"],"jq_unavailable")
        self.assertNotIn("output",r["reply"])

    def test_jq_nonzero_no_raw(self):
        with tempfile.TemporaryDirectory() as d:
            script=Path(d)/"test.jq"
            script.write_text('error("'+CANARY+'")')
            with patch.object(c,"PROJECTION",script):
                r=collect()
        self.assertEqual(r["reason"],"nonzero")
        self.assertNotIn("output",r["reply"])
        self.assertNotIn(CANARY,repr(r))

    def test_jq_stream_output_cap(self):
        with tempfile.TemporaryDirectory() as d:
            script=Path(d)/"test.jq"
            script.write_text('"x" * 20000')
            with patch.object(c,"PROJECTION",script):
                r=collect()
        self.assertEqual(r["reason"],"output_limit")
        self.assertNotIn("output",r["reply"])

    def test_jq_extra_field_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            script=Path(d)/"test.jq"
            script.write_text('{"secret":"'+CANARY+'"}')
            with patch.object(c,"PROJECTION",script):
                r=collect()
        self.assertEqual(r["reason"],"invalid_projection")
        self.assertNotIn(CANARY,repr(r))

    def test_envelope_limit_no_jq(self):
        # Artificially smaller cap for the real fixed collector path.
        with patch.object(c,"MAX_INPUT",100):
            r=collect()
        self.assertEqual(r["reason"],"envelope_limit")
        self.assertNotIn("projection",r["sections"])

    def test_cleanup_failure_latches_collector(self):
        collector=lab.FixtureCollector()
        with patch.object(lab,"_pump",return_value=lab.LocalRun("cleanup_failed")) as pump:
            r=collector.collect(since_epoch=SINCE,until_epoch=UNTIL)
            self.assertEqual(r["reason"],"cleanup_failed")
            r=collector.collect(since_epoch=SINCE,until_epoch=UNTIL)
            self.assertEqual(r["reason"],"cleanup_failed")
            self.assertEqual(pump.call_count,1)

    def test_concurrent_use_blocked(self):
        x=lab.FixtureCollector()
        x._active.acquire()
        try:
            with patch.object(lab.subprocess,"Popen") as p:
                r=x.collect(since_epoch=SINCE,until_epoch=UNTIL)
            p.assert_not_called()
            self.assertEqual(r["reason"],"busy")
        finally:
            x._active.release()

    def test_invalid_mode_and_window_never_spawn(self):
        with patch.object(lab.subprocess,"Popen") as p:
            for modes in ({"ha_info":"ls"},{"other":"ok"},"ok",{"stats":True}):
                with self.assertRaises(o.JournalError):
                    collect(modes)
            with self.assertRaises(o.JournalError):
                lab.FixtureCollector().collect(since_epoch=UNTIL,until_epoch=SINCE)
        p.assert_not_called()

    def test_environment_no_shell_or_secret(self):
        real=lab.subprocess.Popen
        with patch.dict(os.environ,{"OBS005_PRIVATE":CANARY}):
            with patch.object(lab.subprocess,"Popen",wraps=real) as p:
                r=collect()
        self.assertEqual(r["reason"],"projected")
        self.assertEqual(p.call_count,7)
        for call in p.call_args_list:
            args,kw=call
            self.assertFalse(kw.get("shell",False))
            self.assertEqual(kw["env"],{"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TZ":"UTC"})
            self.assertTrue(kw["close_fds"])
            self.assertEqual(kw["stderr"],lab.subprocess.DEVNULL)
            self.assertNotIn(CANARY,repr(args))


class ReviewedTests(unittest.TestCase):
    def run_reviewed(self, r=None, approval=None, clock=None, modes=None, collector=None):
        r=row() if r is None else r
        return (collector or lab.FixtureCollector()).collect_reviewed(
            rows=[r],pinned=ID,inventory_at=NOW,clock=clock or (lambda:NOW),
            approval=approved(r) if approval is None else approval,
            since_epoch=SINCE,until_epoch=UNTIL,modes=modes)

    def test_denial_spawns_nothing_and_not_attempted(self):
        r=row();r["policy"]="readonly"
        with patch.object(lab.subprocess,"Popen") as p:
            result=self.run_reviewed(r)
        p.assert_not_called()
        self.assertEqual(result["reason"],"NOT_ATTEMPTED")
        self.assertIsNone(result["sample"])

    def test_manual_approval_exact_plan(self):
        r=row();r["policy"]="allowlist";r["allowedCommands"]=list(lab.PLAN)
        result=self.run_reviewed(r)
        self.assertTrue(result["decision"]["allowed"])
        self.assertEqual(result["reason"],"PROJECTED_READ")
        r["allowedCommands"].pop()
        with patch.object(lab.subprocess,"Popen") as p:
            self.assertIsNone(self.run_reviewed(r)["sample"])
        p.assert_not_called()

    def test_review_changed_midread_discards_sample(self):
        r=row();approve=approved(r)
        times=iter([NOW,NOW])
        def clock():
            v=next(times)
            if getattr(clock,"called",False):
                r["ownerNote"]="changed synthetic"
            clock.called=True
            return v
        result=self.run_reviewed(r,approve,clock)
        self.assertIsNone(result["sample"])
        self.assertEqual(result["reason"],"POST_REVIEW_INVALID")

    def test_stale_after_read_discards_sample(self):
        times=iter([NOW,o.iso(o.timestamp(NOW)+dt.timedelta(seconds=61))])
        result=self.run_reviewed(clock=lambda:next(times))
        self.assertEqual(result["reason"],"POST_REVIEW_INVALID")
        self.assertIsNone(result["sample"])

    def test_no_fake_outage_when_collector_deadline(self):
        result=self.run_reviewed(modes={"ha_info":"hang"},
                                 collector=lab.FixtureCollector(per_read=1,total=.12))
        self.assertEqual(result["sample"]["transport"],"command_timeout")
        self.assertIsNone(result["sample"]["exit_code"])

    def test_full_real_local_process_campaign_injected_clock(self):
        with tempfile.TemporaryDirectory() as d:
            journal=o.Journal(Path(d)/"j")
            journal.initialize(o.iso(START))
            clock=Clock(PRE)
            target=row()
            collector=lab.FixtureCollector()
            def fresh():
                instant=o.iso(clock.value)
                result=collector.collect_reviewed(rows=[target],pinned=ID,inventory_at=instant,
                    clock=lambda:o.iso(clock.value),approval=approved(target,instant),
                    since_epoch=SINCE,until_epoch=UNTIL)
                self.assertTrue(result["decision"]["allowed"])
                self.assertIsNotNone(result["sample"])
                return result["sample"]
            scheduler=a.SimulatedScheduler(journal,KEY,clock,fresh)
            self.assertEqual(scheduler.capture_baseline()["outcome"],"PASS")
            self.assertEqual(scheduler.capture_extra(1)["outcome"],"PASS")
            for i in range(48):
                clock.value=START+o.HOUR*i+dt.timedelta(minutes=1)
                self.assertEqual(scheduler.tick()["outcome"],"PASS")
            doc,summary=journal.snapshot(clock.value)
            self.assertEqual(len(doc["records"]),50)
            self.assertTrue(summary["full_operational_pass"])
            export=o.encode({"journal":doc,"summary":summary})
            for v in (CANARY,NAME,ID,str(BOOT),KEY.hex(),"192.0.2.5","SYNTHETIC_LOGIN"):
                self.assertNotIn(v.encode(),export)

    def test_changed_boot_and_partial_derive_distinct_outcomes(self):
        base=self.run_reviewed()["sample"]
        campaign={"start_utc":o.iso(START),"slots":48}
        ref=a.make_reference(base,KEY,campaign)
        for modes,expected in (({"host_info":"changed_boot"},"FAIL"),
                               ({"stats":"nonzero"},"PARTIAL"),
                               ({"connector":"token_nonempty"},"FAIL")):
            raw=self.run_reviewed(modes=modes)["sample"]
            record=a.adapt(raw,KEY,ref,campaign,"slot",1,START)
            self.assertEqual(o.normalize(record,START,48,START)["outcome"],expected)


if __name__=="__main__":
    unittest.main()

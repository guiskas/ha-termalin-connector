"""OBS-004 actual local jq projection, synthetic policy gate and integration."""
import copy
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import observer as o
import sim_adapter as a
import integration_contract as c
from test_sim_adapter import Clock, START, PRE, KEY

SECRET = "OBS004_SYNTHETIC_SECRET_DO_NOT_EXPORT"
NAME = "OBS004_SYNTHETIC_NAME"
ID = "00000000-0000-4000-8000-000000000004"
OTHER = "00000000-0000-4000-8000-000000000005"
BOOT = 1234567890123456
NOW = "2026-01-01T23:55:00Z"
# Deliberately not commands. Never dispatch these fixture plan labels.
PLAN = ("OBS004_FIXTURE_PREFLIGHT_NOT_A_COMMAND", "OBS004_FIXTURE_SAMPLE_NOT_A_COMMAND")
SINCE = int(o.timestamp("2026-01-01T00:00:00Z").timestamp())
UNTIL = SINCE + 3600


def ok(data):
    return {"result":"ok","data":data}


def row():
    return {"id":ID,"name":NAME,"online":True,"login_user":"SYNTHETIC_LOGIN",
            "policy":"full","allowedCommands":[],"ownerNote":"Synthetic review.\n"+SECRET,
            "ip":"192.0.2.4","tags":["synthetic"]}


def approve(r, plan=PLAN):
    return {"approved":True,"scope":"manual_read_only","approved_at":"2026-01-01T23:50:00Z",
            "expires_at":"2026-01-02T00:05:00Z","binding":c.review_binding(r, plan)}


def fixture():
    raw = {"schema":1,"since_epoch":SINCE,"until_epoch":UNTIL,
            "ha_info":ok({"arch":"amd64","hassos":"18.4","homeassistant":"2026.12.3",
                          "supervisor":"2026.12.4","state":"running","hostname":SECRET}),
            "host_info":ok({"boot_timestamp":BOOT,"machine_id":SECRET,"ip":"192.0.2.4"}),
            "connector":ok({"version":"0.2.3","state":"started","boot":"auto","protected":True,
                            "rating":7,"watchdog":True,"auto_update":False,
                            "options":{"enabled":True,"token":"","ssh_user":SECRET,
                                       "target":"192.0.2.4:22","connector_name":NAME},
                            "environment":{"TOKEN":SECRET}}),
            "ssh":ok({"version":"24.2.1","state":"started","boot":"auto","protected":True,
                      "options":{"authorized_keys":[SECRET]}}),
            "stats":ok({"cpu_percent":0.09,"memory_usage":7401472,"other":SECRET}),
            "logs":ok(["2026-01-01 00:01:00 UTC termalin-agent 0.2.13 started in container mode ("+SECRET+")",
                       "2026-01-01T00:01:01Z [OK] Reusing enrolled identity (no token).",
                       "2026-01-01T00:01:03Z tunnel up",
                       "2026-01-01T00:03:00Z [ERROR] No SSH handshake at "+SECRET+". Check the SSH app, port and network. Token not used.",
                       "2026-01-01T00:03:01Z [ERROR] unknown agent diagnostic "+SECRET,
                       "2026-01-01T00:04:00Z arbitrary "+SECRET,
                       "2025-12-31T23:59:59Z tunnel down",
                       "2026-01-01T01:00:01Z tunnel down",
                       "[ERROR] no timestamp "+SECRET]),
            "unknown":SECRET}
    raw["connector"]["token_semantics"]="exact"  # synthetic only, NOT authorization for live semantics
    return raw


def projected(raw=None):
    return o.decode(c.local_project(o.encode(fixture() if raw is None else raw)))


class ProjectionTests(unittest.TestCase):
    def test_allowed_fields_and_no_canaries(self):
        p = projected()
        self.assertEqual(p["host"]["boot_timestamp"],BOOT)
        self.assertTrue(p["connector"]["token_empty"])
        self.assertFalse(p["connector"]["auto_update"])
        self.assertEqual(p["stats"]["memory_usage"],7401472)
        buf=o.encode(p)
        for val in (SECRET,NAME,ID,"192.0.2.4","ssh_user","authorized_keys","options","environment","machine_id","raw"):
            self.assertNotIn(val.encode(),buf)

    def test_token_nonempty_only_boolean(self):
        raw=fixture()
        raw["connector"]["data"]["options"]["token"]=SECRET
        p=projected(raw)
        self.assertIs(p["connector"]["token_empty"],False)
        self.assertNotIn(SECRET.encode(),o.encode(p))

    def test_token_missing_null_wrong_type_not_empty(self):
        for v in (None,False,0,[],{}):
            with self.subTest(v=v):
                raw=fixture()
                raw["connector"]["data"]["options"]["token"]=v
                self.assertIsNone(projected(raw)["connector"]["token_empty"])
        raw=fixture()
        del raw["connector"]["data"]["options"]["token"]
        self.assertIsNone(projected(raw)["connector"]["token_empty"])

    def test_token_unverified_or_masked_semantics_unknown(self):
        for semantics in (None,"masked",False):
            raw=fixture()
            raw["connector"]["token_semantics"]=semantics
            raw["connector"]["data"]["options"]["token"]="********"
            self.assertIsNone(projected(raw)["connector"]["token_empty"])
        raw=fixture()
        del raw["connector"]["token_semantics"]
        self.assertIsNone(projected(raw)["connector"]["token_empty"])

    def test_failed_section_discards_stale_fields(self):
        raw=fixture()
        raw["connector"]["result"]="error"
        raw["stats"]["result"]="error"
        self.assertTrue(all(v is None for v in projected(raw)["connector"].values()))
        self.assertTrue(all(v is None for v in projected(raw)["stats"].values()))

    def test_wrong_types_not_coerced_and_range(self):
        raw=fixture()
        raw["connector"]["data"].update({"version":SECRET,"protected":"true","rating":True,"watchdog":0})
        raw["host_info"]["data"]["boot_timestamp"]=2**53
        raw["stats"]["data"].update({"cpu_percent":-1,"memory_usage":1.5})
        p=projected(raw)
        for key in ("version","protected","rating","watchdog"):
            self.assertIsNone(p["connector"][key])
        self.assertIsNone(p["host"]["boot_timestamp"])
        self.assertIsNone(p["stats"]["cpu_percent"])
        self.assertIsNone(p["stats"]["memory_usage"])

    def test_false_and_zero_preserved(self):
        raw=fixture()
        raw["connector"]["data"].update({"protected":False,"watchdog":False,"rating":0})
        raw["connector"]["data"]["options"]["enabled"]=False
        raw["stats"]["data"].update({"cpu_percent":0,"memory_usage":0})
        p=projected(raw)
        for k in ("enabled","watchdog","protected"):
            self.assertIs(p["connector"][k],False)
        self.assertEqual(p["connector"]["rating"],0)
        self.assertEqual(p["stats"]["cpu_percent"],0)
        self.assertEqual(p["stats"]["memory_usage"],0)

    def test_window_counts_and_version_only(self):
        p=projected()["logs"]
        self.assertEqual(p["window"],"partial")
        self.assertEqual(p["agent_version"],"0.2.13")
        self.assertEqual(p["counts"],{"agent_start":1,"identity_reuse":1,"tunnel_up":1,
                                      "tunnel_down":0,"wrapper_error":1})
        self.assertNotIn(SECRET.encode(),o.encode(p))

    def test_unknown_error_not_attributed_to_wrapper(self):
        raw=fixture()
        raw["logs"]=ok(["2026-01-01T00:01:00Z [ERROR] unknown " + SECRET])
        p=projected(raw)["logs"]
        self.assertEqual(p["window"],"partial")
        self.assertEqual(p["counts"]["wrapper_error"],0)
        self.assertNotIn(SECRET.encode(),o.encode(p))

    def test_empty_error_and_not_checked(self):
        for status,data,expected in (("ok",[],"empty"),("error",[SECRET],"error"),
                                     ("not_checked",[SECRET],"not_checked"),("ok",SECRET,"error")):
            with self.subTest(status=status,data=type(data)):
                raw=fixture()
                raw["logs"]={"result":status,"data":data}
                p=projected(raw)["logs"]
                self.assertEqual(p["status"],expected)
                self.assertEqual(p["window"],"unknown")
                self.assertTrue(all(v is None for v in p["counts"].values()))

    def test_unparseable_outside_or_invalid_timestamp_not_zero(self):
        raw=fixture()
        raw["logs"]=ok(["tunnel up","2026-01-32T00:01:00Z tunnel up",
                        "2026-01-01T01:00:01Z tunnel up","2026-01-01T00:59:99Z tunnel up"])
        p=projected(raw)["logs"]
        self.assertEqual(p["status"],"available")
        self.assertEqual(p["window"],"unknown")
        self.assertTrue(all(v is None for v in p["counts"].values()))

    def test_bad_window_and_log_caps(self):
        for lines in (["x"]*1025,["x"*2049],[False],["2026-01-01T00:01:00Z tunnel up\n"+SECRET]):
            raw=fixture()
            raw["logs"]=ok(lines)
            self.assertEqual(projected(raw)["logs"]["status"],"error")
        raw=fixture()
        raw["since_epoch"]=UNTIL
        self.assertEqual(projected(raw)["logs"]["status"],"error")

    def test_repeated_lines_are_literal_counts_not_deduplicated(self):
        raw=fixture()
        raw["logs"]=ok(["2026-01-01T00:01:00Z tunnel up"]*2)
        p=projected(raw)["logs"]
        self.assertEqual(p["counts"]["tunnel_up"],2)
        self.assertEqual(p["window"],"partial")

    def test_multiple_agent_versions_unknown(self):
        raw=fixture()
        raw["logs"]["data"].append("2026-01-01T00:05:00Z termalin-agent 0.2.14 started")
        p=projected(raw)["logs"]
        self.assertEqual(p["counts"]["agent_start"],2)
        self.assertIsNone(p["agent_version"])

    def test_malformed_and_oversize_fixture_rejected(self):
        for frame in (b"",b"{}{}",b'{"schema":1,"schema":1}',b'{"schema":1,"x":1e999}',
                      b'{"schema":true}',b'{"schema":1,"x":"\xff"}',b" "*(c.MAX_INPUT+1)):
            with self.subTest(frame=frame[:32]):
                with self.assertRaises(o.JournalError):
                    c.local_project(frame)

    def test_reject_extra_projection_field_and_type_alias(self):
        p=projected()
        p["connector"]["token"]=SECRET
        with self.assertRaises(o.JournalError):
            c.checked_projection(p)
        p=projected()
        p["connector"]["rating"]=True
        with self.assertRaises(o.JournalError):
            c.checked_projection(p)

    def test_complete_log_window_cannot_be_claimed(self):
        p=projected()
        p["logs"]["window"]="complete"
        with self.assertRaises(o.JournalError):
            c.checked_projection(p)

    def test_inconsistent_log_claims_rejected(self):
        for value in (1025,0):
            p=projected()
            p["logs"]["counts"]["agent_start"]=value
            with self.assertRaises(o.JournalError):
                c.checked_projection(p)

    def test_jq_error_is_fixed_and_no_raw(self):
        import subprocess
        with patch.object(c.subprocess,"run",side_effect=subprocess.TimeoutExpired(SECRET,2)):
            try:
                c.local_project(o.encode(fixture()))
            except o.JournalError as exc:
                import traceback
                self.assertEqual(str(exc),"PROJECTION_FAILED")
                self.assertNotIn(SECRET,"".join(traceback.format_exception(exc)))
            else:
                self.fail("expected failure")


class GateTests(unittest.TestCase):
    def decide(self,r=None,*,rows=None,pinned=ID,commands=PLAN,at=NOW,now=NOW,approval=None):
        r=row() if r is None else r
        return c.preflight([r] if rows is None else rows,pinned,commands,at,now,
                           approve(r,commands) if approval is None else approval)

    def test_approved_full_exact_target(self):
        r=row()
        other=row();other["id"]=OTHER
        d=self.decide(r,rows=[other,r])
        self.assertEqual(d,{"allowed":True,"reason":"REVIEWED_FIXTURE_PLAN"})

    def test_readonly_denied_even_with_approval(self):
        r=row();r["policy"]="readonly"
        self.assertEqual(self.decide(r)["reason"],"COMMANDS_FORBIDDEN")

    def test_allowlist_exact_not_prefix_or_substring(self):
        r=row();r["policy"]="allowlist";r["allowedCommands"]=list(PLAN)
        self.assertTrue(self.decide(r)["allowed"])
        r["allowedCommands"]=[PLAN[0],PLAN[1]+"_suffix"]
        self.assertEqual(self.decide(r)["reason"],"PLAN_NOT_ALLOWLISTED")

    def test_no_fallback_to_same_name_or_other_id(self):
        r=row();r["id"]=OTHER
        self.assertEqual(self.decide(r)["reason"],"TARGET_NOT_UNIQUE")

    def test_duplicate_id_blocked(self):
        r=row()
        self.assertEqual(self.decide(r,rows=[r,copy.deepcopy(r)])["reason"],"TARGET_NOT_UNIQUE")

    def test_offline_or_unknown(self):
        for v in (False,None,"true"):
            r=row();r["online"]=v
            self.assertEqual(self.decide(r)["reason"],"TARGET_OFFLINE_OR_UNKNOWN")

    def test_stale_future_or_invalid_inventory(self):
        r=row()
        for value in ("2026-01-01T23:53:59Z","2026-01-01T23:55:01Z","invalid"):
            self.assertEqual(self.decide(r,at=value)["reason"],"INVENTORY_STALE")

    def test_boundary_inventory_60_seconds(self):
        self.assertTrue(self.decide(at="2026-01-01T23:54:00Z")["allowed"])

    def test_no_approval_or_wrong_scope(self):
        for approval in ({},{"approved":False},{"approved":True,"scope":"automatic"}):
            self.assertEqual(self.decide(approval=approval)["reason"],"REVIEW_REQUIRED")

    def test_expired_or_excessive_review(self):
        for value in ("2026-01-01T23:55:00Z","2026-01-02T00:05:01Z"):
            r=row();p=approve(r);p["expires_at"]=value
            self.assertEqual(self.decide(r,approval=p)["reason"],"REVIEW_EXPIRED")

    def test_note_policy_name_user_changes_require_review(self):
        for key,val in (("ownerNote","changed"),("policy","allowlist"),("name","renamed"),("login_user","other")):
            r=row();p=approve(r);r[key]=val
            if key=="policy":
                r["allowedCommands"]=list(PLAN)
            self.assertEqual(self.decide(r,approval=p)["reason"],"REVIEW_MISMATCH")

    def test_plan_changed_requires_review(self):
        r=row();p=approve(r)
        self.assertEqual(self.decide(r,commands=(PLAN[0],),approval=p)["reason"],"REVIEW_MISMATCH")

    def test_unknown_policy_note_or_user_fails_closed(self):
        for key,value,reason in (("policy","mystery","POLICY_UNVERIFIED"),("ownerNote",None,"NOTE_UNVERIFIED"),
                                 ("login_user",None,"TARGET_INVALID"),("allowedCommands",None,"POLICY_UNVERIFIED")):
            r=row();p=approve(r);r[key]=value
            self.assertEqual(self.decide(r,approval=p)["reason"],reason)

    def test_fixed_decisions_no_raw_metadata_or_binding(self):
        r=row();p=approve(r);r["ownerNote"]+=SECRET
        d=o.encode(self.decide(r,approval=p))
        for value in (SECRET,ID,NAME,p["binding"],"192.0.2.4","SYNTHETIC_LOGIN"):
            self.assertNotIn(value.encode(),d)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.r=row()
        self.approve=approve(self.r)
        self.good=c.local_project(o.encode(fixture()))

    def assemble(self,reply=None,approval=None,rows=None):
        if reply is None:
            reply={"transport":"connected","exit_code":0,"output":self.good}
        return c.assemble_fixture([self.r] if rows is None else rows,ID,PLAN,NOW,NOW,
                                  self.approve if approval is None else approval,reply,123)

    def test_denial_no_attempt_sample(self):
        result=self.assemble(approval={})
        self.assertIsNone(result["sample"])
        self.assertEqual(result["reason"],"NOT_ATTEMPTED")

    def test_success_maps_to_existing_adapter(self):
        result=self.assemble()
        self.assertEqual(result["reason"],"PROJECTED_READ")
        raw=result["sample"]
        campaign={"start_utc":o.iso(START),"slots":48}
        ref=a.make_reference(raw,KEY,campaign)
        rec=a.adapt(raw,KEY,ref,campaign,"baseline",0,PRE)
        self.assertEqual(o.normalize(rec,START,48,PRE)["outcome"],"PASS")

    def test_stale_failure_never_decodes_body(self):
        with patch.object(c.b,"decode_frame",side_effect=AssertionError("must not decode")):
            for transport,code in (("connected",1),("unreachable",0),("command_timeout",0),("unknown",0)):
                result=self.assemble({"transport":transport,"exit_code":code,"output":self.good})
                self.assertEqual(set(result["sample"]),{"transport","exit_code","duration_ms"})
                self.assertEqual(result["sample"]["exit_code"],1 if transport=="connected" else None)

    def test_invalid_response_partial_no_raw(self):
        for output in (b"",b"{}{}",b'{"token":"'+SECRET.encode()+b'"}',b"x"*(c.MAX_OUTPUT+1)):
            result=self.assemble({"transport":"connected","exit_code":0,"output":output})
            self.assertEqual(result["reason"],"INVALID_PROJECTION")
            self.assertNotIn("host",result["sample"])
            self.assertNotIn(SECRET.encode(),o.encode(result))

    def test_full_fixture_campaign(self):
        with tempfile.TemporaryDirectory() as d:
            journal=o.Journal(Path(d)/"j")
            journal.initialize(o.iso(START))
            clock=Clock(PRE)
            # Pure gate checks every sample; synthetic review refreshed in each tick.
            def fresh():
                instant=o.iso(clock.value)
                approval=approve(self.r)
                approval["approved_at"]=instant
                approval["expires_at"]=o.iso(clock.value+dt.timedelta(minutes=15))
                reply={"transport":"connected","exit_code":0,"output":c.local_project(o.encode(fixture()))}
                result=c.assemble_fixture([self.r],ID,PLAN,instant,instant,approval,reply,123)
                self.assertTrue(result["decision"]["allowed"])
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
            for value in (SECRET,NAME,ID,str(BOOT),KEY.hex(),"192.0.2.4","SYNTHETIC_LOGIN"):
                self.assertNotIn(value.encode(),export)

    def test_partial_section_and_token_not_empty_derive_outcome(self):
        raw=self.assemble()["sample"]
        campaign={"start_utc":o.iso(START),"slots":48}
        ref=a.make_reference(raw,KEY,campaign)
        for mode,expected in (("missing","PARTIAL"),("not_empty","FAIL")):
            v=fixture()
            if mode=="missing":
                del v["connector"]["data"]["options"]["token"]
            else:
                v["connector"]["data"]["options"]["token"]=SECRET
            sample=self.assemble({"transport":"connected","exit_code":0,"output":c.local_project(o.encode(v))})["sample"]
            rec=a.adapt(sample,KEY,ref,campaign,"slot",1,START)
            self.assertEqual(o.normalize(rec,START,48,START)["outcome"],expected)


if __name__=="__main__":
    unittest.main()

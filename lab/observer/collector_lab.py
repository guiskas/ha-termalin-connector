"""OBS-005: end-to-end fixed local fake CLI collector. NO live dispatch.

The raw fixture reads and envelope exist only in process memory. The jq frame
is strictly checked before assembly. No remote command, shell or real HA binary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import threading
import time

import observer as o
import bounded_adapter as b
import integration_contract as c
from fake_ha_cli import SECTIONS, MODES

FAKE = Path(__file__).resolve().with_name("fake_ha_cli.py")
PLAN = tuple("OBS005_FIXTURE_"+s.upper()+"_NOT_A_COMMAND" for s in SECTIONS)
READ_LIMIT = 32 * 1024
LOG_LIMIT = 64 * 1024
POLL = .025
REAP = .5
# Marker set by the fixed fixture contract, never by the raw CLI response.
EXACT_TOKEN_FIXTURES = frozenset(("ok","stderr","token_nonempty","token_missing","wrong_type","stdin_closed"))


@dataclass(frozen=True)
class LocalRun:
    status: str
    exit_code: int | None = None
    # Raw output is transient and excluded even from repr.
    output: bytes | None = field(default=None, repr=False)


def stopped(deadline, cancel):
    if cancel.is_set():
        return "cancelled"
    if time.monotonic() >= deadline:
        return "timeout"
    return None


def _pump(argv, input_bytes, cap, deadline, cancel):
    """Private runner; callers use only the fixed fixture and fixed jq argv.

    Bounded bidirectional nonblocking pipes; no stderr capture or shell.
    A failure never returns partial stdout. Kill/reap owned direct child only.
    """
    state = stopped(deadline, cancel)
    if state:
        return LocalRun(state)
    proc = None
    buf = bytearray()
    sent = 0
    rc = None
    state = "worker_error"
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                close_fds=True, bufsize=0,
                                env={"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TZ":"UTC"})
        out_fd = proc.stdout.fileno()
        os.set_blocking(out_fd, False)
        with selectors.DefaultSelector() as sel:
            sel.register(out_fd, selectors.EVENT_READ, "read")
            in_fd = None
            if proc.stdin is not None:
                in_fd = proc.stdin.fileno()
                os.set_blocking(in_fd, False)
                if input_bytes:
                    sel.register(in_fd, selectors.EVENT_WRITE, "write")
                else:
                    proc.stdin.close()
            while sel.get_map():
                state = stopped(deadline, cancel)
                if state:
                    break
                for key, _ in sel.select(max(0,min(POLL,deadline-time.monotonic()))):
                    state = stopped(deadline,cancel)
                    if state:
                        break
                    if key.data == "read":
                        try:
                            part = os.read(out_fd,min(8192,cap+1-len(buf)))
                        except BlockingIOError:
                            continue
                        if not part:
                            sel.unregister(out_fd)
                        elif len(buf)+len(part) > cap:
                            state = "output_limit"
                            break
                        else:
                            buf.extend(part)
                    else:
                        try:
                            n = os.write(in_fd,input_bytes[sent:sent+8192])
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            state = "input_pipe_error"
                            break
                        if n <= 0:
                            state = "input_pipe_error"
                            break
                        sent += n
                        if sent == len(input_bytes):
                            sel.unregister(in_fd)
                            proc.stdin.close()
                if state:
                    break
            else:
                # A child can close stdout before it exits.
                while proc.poll() is None and not stopped(deadline,cancel):
                    cancel.wait(max(0,min(POLL,deadline-time.monotonic())))
                state = stopped(deadline,cancel)
                if not state:
                    rc = proc.returncode
                    state = "ok" if rc == 0 else "nonzero"
                if state == "ok" and input_bytes is not None and sent != len(input_bytes):
                    state = "input_pipe_error"
    except (OSError,ValueError,RuntimeError):
        state = "worker_error"
    finally:
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=REAP)
            except (OSError,subprocess.TimeoutExpired):
                state = "cleanup_failed"
            finally:
                for pipe in (proc.stdin,proc.stdout):
                    if pipe is not None and not pipe.closed:
                        try:
                            pipe.close()
                        except OSError:
                            state = "cleanup_failed"
    if state == "ok":
        state = stopped(deadline,cancel) or state
    if state == "ok":
        return LocalRun(state,0,bytes(buf))
    return LocalRun(state,rc if state == "nonzero" else None)


def _strict_object(frame):
    try:
        value = json.loads(frame.decode("utf-8","strict"),object_pairs_hook=o.unique_pairs,
                           parse_constant=lambda _:o.fail("INVALID_JSON"),parse_float=b.finite_float)
    except (o.JournalError,ValueError,UnicodeError,RecursionError,OverflowError):
        return None
    return value if type(value) is dict else None


def _section(name, mode, frame):
    """Normalize hypothetical successful CLI outputs; no raw stdout in reasons."""
    if name == "logs":
        try:
            body=frame.decode("utf-8","strict")
        except UnicodeError:
            return {"result":"error"},"invalid_frame"
        if body and (not body.endswith("\n") or "\r" in body or "\0" in body):
            return {"result":"error"},"invalid_frame"
        lines=body[:-1].split("\n") if body else []
        if len(lines)>1024 or any(len(line)>2048 for line in lines):
            return {"result":"error"},"invalid_frame"
        return {"result":"ok","data":lines},"ok"
    raw=_strict_object(frame)
    if raw is None:
        return {"result":"error"},"invalid_frame"
    if raw.get("result") != "ok" or type(raw.get("data")) is not dict:
        return {"result":"error"},"source_error"
    data=raw["data"]
    # jq numbers use finite precision; validate exact integer fields before jq.
    for key, lo, hi in {"host_info":(("boot_timestamp",1,2**53-1),),
                         "connector":(("rating",0,8),),
                         "stats":(("memory_usage",0,2**53-1),)}.get(name,()):
        data[key]=o.integer(data.get(key),lo,hi)
    result={"result":"ok","data":data}
    if name=="connector" and mode in EXACT_TOKEN_FIXTURES:
        result["token_semantics"]="exact"
    return result,"ok"


class FixtureCollector:
    """Fixed local modes only; never searches for or executes the real HA CLI.

    Runs one independent subprocess for each section, then actual local jq.
    A section error is partial data; budget/cancellation/cleanup uncertainty or
    failed projection discards the whole projected frame.
    """
    def __init__(self, *, per_read=1.0, total=5.0, cancel=None):
        if any(type(x) not in (int,float) or not math.isfinite(x) or not .05<=x<=15
               for x in (per_read,total)):
            o.fail("INVALID_DEADLINE")
        if cancel is not None and not isinstance(cancel,threading.Event):
            o.fail("INVALID_CANCEL")
        self.per_read=float(per_read)
        self.total=float(total)
        self.cancel=cancel if cancel is not None else threading.Event()
        self._active=threading.Lock()
        self._blocked=False

    @staticmethod
    def _mode_map(modes):
        if modes is None:
            modes={}
        if type(modes) is not dict or any(type(k) is not str or k not in SECTIONS or
                                        type(v) is not str or v not in MODES for k,v in modes.items()):
            o.fail("INVALID_FIXTURE_PLAN")
        return {key:modes.get(key,"ok") for key in SECTIONS}

    def collect(self, *, modes=None, since_epoch, until_epoch):
        modes=self._mode_map(modes)
        if (o.integer(since_epoch,0,4102444800) is None or
            o.integer(until_epoch,0,4102444800) is None or since_epoch>=until_epoch):
            o.fail("INVALID_WINDOW")
        if not self._active.acquire(blocking=False):
            return {"reply":{"transport":"unknown","exit_code":None},"duration_ms":0,
                    "sections":{},"reason":"busy"}
        try:
            return self._collect(modes,since_epoch,until_epoch)
        finally:
            self._active.release()

    def _collect(self,modes,since,until):
        start=time.monotonic()
        deadline=start+self.total
        diagnostics={}
        envelope={"schema":1,"since_epoch":since,"until_epoch":until}

        def finish(reason,run=None):
            if reason=="cleanup_failed":
                self._blocked=True
            if reason=="projected":
                reply={"transport":"connected","exit_code":0,"output":run}
            elif reason=="timeout":
                reply={"transport":"command_timeout","exit_code":None}
            else:
                reply={"transport":"unknown","exit_code":None}
            return {"reply":reply,"duration_ms":max(0,round((time.monotonic()-start)*1000)),
                    "sections":diagnostics,"reason":reason}

        if self._blocked:
            return finish("cleanup_failed")
        for section in SECTIONS:
            early=stopped(deadline,self.cancel)
            if early:
                return finish(early)
            mode=modes[section]
            run=_pump([sys.executable,"-I","-B",str(FAKE),section,mode],None,
                       LOG_LIMIT if section=="logs" else READ_LIMIT,
                       min(deadline,time.monotonic()+self.per_read),self.cancel)
            diagnostics[section]=run.status
            if run.status=="cleanup_failed":
                return finish("cleanup_failed")
            early=stopped(deadline,self.cancel)
            if early:
                return finish(early)
            if run.status != "ok":
                envelope[section]={"result":"error"}  # never decode stale/partial output
                continue
            envelope[section],diagnostics[section]=_section(section,mode,run.output)
        try:
            frame=o.encode(envelope)
        except (ValueError,TypeError,RecursionError,OverflowError):
            return finish("invalid_envelope")
        if not 0<len(frame)<=c.MAX_INPUT:
            return finish("envelope_limit")
        jq=shutil.which("jq")  # trusted lab PATH; production binary provenance is not established
        if jq is None:
            return finish("jq_unavailable")
        run=_pump([jq,"-c","-e","-s","-f",str(c.PROJECTION)],frame,c.MAX_OUTPUT,
                  deadline,self.cancel)
        diagnostics["projection"]=run.status
        if run.status != "ok":
            return finish(run.status)
        try:
            projected=o.encode(c.checked_projection(b.decode_frame(run.output)))
        except (o.JournalError,ValueError,TypeError,RecursionError,OverflowError):
            diagnostics["projection"]="invalid_frame"
            return finish("invalid_projection")
        if len(projected)>c.MAX_OUTPUT:
            return finish("output_limit")
        early=stopped(deadline,self.cancel)
        if early:
            return finish(early)
        return finish("projected",projected)

    def collect_reviewed(self, *, rows, pinned, inventory_at, clock, approval,
                         since_epoch, until_epoch, modes=None):
        """Check hypothetical manual gate before and after the LOCAL fixture run.

        If denied or expired/changed afterwards, return no sample. Caller must
        not invoke the journal for a denial. No live discovery or approval exists.
        """
        gate=c.preflight(rows,pinned,PLAN,inventory_at,clock(),approval)
        if not gate["allowed"]:
            return {"decision":gate,"reason":"NOT_ATTEMPTED","sample":None,"sections":{}}
        run=self.collect(modes=modes,since_epoch=since_epoch,until_epoch=until_epoch)
        result=c.assemble_fixture(rows,pinned,PLAN,inventory_at,clock(),approval,
                                  run["reply"],run["duration_ms"])
        if result["sample"] is None:
            result["reason"]="POST_REVIEW_INVALID"
        result["sections"]=run["sections"]
        result["collector_reason"]=run["reason"]
        return result

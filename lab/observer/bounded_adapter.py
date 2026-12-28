"""OBS-003: bounded LOCAL fixture runner, not a live transport or sandbox."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import selectors
import subprocess
import sys
import threading
import time

import observer as o
import sim_adapter as a
from fixture_worker import SCENARIOS

MAX_FRAME = 64 * 1024
POLL_SECONDS = 0.025
REAP_SECONDS = 0.5
WORKER = Path(__file__).resolve().with_name("fixture_worker.py")


def finite_float(s):
    v = float(s)
    if not math.isfinite(v):
        o.fail("INVALID_JSON")
    return v


def decode_frame(data):
    """One bounded UTF-8 JSON object; no duplicate keys or nonfinite numbers."""
    if type(data) is not bytes or not 0 < len(data) <= MAX_FRAME:
        o.fail("INVALID_FRAME")
    try:
        raw = json.loads(data.decode("utf-8", errors="strict"),
                         object_pairs_hook=o.unique_pairs,
                         parse_constant=lambda _: o.fail("INVALID_JSON"),
                         parse_float=finite_float)
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        o.fail("INVALID_FRAME")
    if type(raw) is not dict:
        o.fail("INVALID_FRAME")
    return raw


def project(raw, duration):
    """Allowlist the transient adapter input; never pass arbitrary worker fields."""
    transport = o.choice(raw.get("transport"), o.TRANSPORTS) or "unknown"
    code = o.integer(raw.get("exit_code"), 0, 255)
    result = {"transport": transport, "exit_code": code, "duration_ms": duration}
    if transport != "connected" or code != 0:
        return result
    for field, (group, name) in a.FIELD_MAP.items():
        result.setdefault(group, {})[name] = o.field_value(field, a.get(raw, group, name))
    values = a.private_values(raw)
    result["inventory"] = {"online": o.boolean(a.get(raw, "inventory", "online")),
                           "id": values["identity"], "name": values["name"]}
    result["host"]["boot_timestamp"] = values["boot"]
    logs = o.normalize_logs(raw.get("logs"))
    if logs["status"] == "available":
        logs["agent_version"] = o.version(a.get(raw, "logs", "agent_version"))
    result["logs"] = logs
    return result


class BoundedFixtureSource:
    """Callable for SimulatedScheduler. Fixed scenarios, no arbitrary argv.

    last_result is a fixed local diagnostic, NOT durable evidence or a remote
    status. Cancelled or invalid runs return unknown/PARTIAL; deadline returns
    command_timeout/PARTIAL. First committed failure remains immutable.
    """
    def __init__(self, scenario="pass", *, timeout=2.0, cancel=None):
        if type(scenario) is not str or scenario not in SCENARIOS:
            o.fail("INVALID_SCENARIO")
        if type(timeout) not in (int, float) or not 0.05 <= timeout <= 10 or not math.isfinite(timeout):
            o.fail("INVALID_DEADLINE")
        if cancel is not None and not isinstance(cancel, threading.Event):
            o.fail("INVALID_CANCEL")
        self.scenario, self.timeout = scenario, float(timeout)
        self.cancel = cancel if cancel is not None else threading.Event()
        self.last_result = "not_run"
        self._blocked = False
        self._active = threading.Lock()

    def __call__(self):
        # The scheduler serializes its instances; prevent direct concurrent use.
        if not self._active.acquire(blocking=False):
            return {"transport": "unknown", "duration_ms": 0}
        try:
            return self._run()
        finally:
            self._active.release()

    def _run(self):
        started = time.monotonic()
        deadline = started + self.timeout
        proc = None
        buf = bytearray()

        def stopped():
            if self.cancel.is_set():
                return "cancelled"
            if time.monotonic() >= deadline:
                return "deadline"
            return None

        def duration():
            return min(3600000, max(0, round((time.monotonic() - started) * 1000)))

        def finish(status, raw=None):
            self.last_result = status
            if status == "completed":
                return project(raw, duration())
            return {"transport": "command_timeout" if status == "deadline" else "unknown",
                    "exit_code": None, "duration_ms": duration()}

        if self._blocked:
            return finish("cleanup_failed")
        early = stopped()
        if early:
            return finish(early)
        if type(self.scenario) is not str or self.scenario not in SCENARIOS:
            return finish("invalid_scenario")
        status = "worker_error"
        raw = None
        try:
            # Script and scenario are fixed and supplied by the code, not user data.
            # No shell, inherited environment secrets, stdin, stderr capture or key.
            proc = subprocess.Popen([sys.executable, "-I", "-B", str(WORKER), self.scenario],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, close_fds=True,
                                    env={"LANG": "C.UTF-8"}, bufsize=0)
            fd = proc.stdout.fileno()
            os.set_blocking(fd, False)
            with selectors.DefaultSelector() as sel:
                sel.register(fd, selectors.EVENT_READ)
                eof = False
                while not eof:
                    status = stopped()
                    if status:
                        break
                    events = sel.select(max(0, min(POLL_SECONDS, deadline - time.monotonic())))
                    if not events:
                        continue
                    status = stopped()
                    if status:
                        break
                    try:
                        chunk = os.read(fd, min(8192, MAX_FRAME + 1 - len(buf)))
                    except BlockingIOError:
                        continue
                    if not chunk:
                        eof = True
                    elif len(buf) + len(chunk) > MAX_FRAME:
                        status = "output_limit"
                        break
                    else:
                        buf.extend(chunk)
                if eof:
                    # EOF does not mean exit. Never block indefinitely in wait().
                    while proc.poll() is None and not stopped():
                        self.cancel.wait(max(0, min(POLL_SECONDS, deadline - time.monotonic())))
                    status = stopped()
                    if not status:
                        if proc.returncode != 0:
                            status = "worker_exit"
                        else:
                            try:
                                raw = decode_frame(bytes(buf))
                                status = stopped() or "completed"
                            except o.JournalError:
                                status = "invalid_frame"
        except (OSError, ValueError, RuntimeError):
            status = "worker_error"
        finally:
            # Only the direct, owned fixture child; the fixed worker never forks.
            # Kill and reap on all paths, with bounded extra cleanup time.
            if proc is not None:
                try:
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait(timeout=REAP_SECONDS)
                except (OSError, subprocess.TimeoutExpired):
                    status = "cleanup_failed"
                    self._blocked = True
                finally:
                    if proc.stdout is not None:
                        proc.stdout.close()
            buf.clear()
        if status == "completed":
            status = stopped() or status
        return finish(status, raw)

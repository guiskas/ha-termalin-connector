"""Experimental, offline-only evidence journal. No transport or scheduler."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import json
import math
import os
import re
import secrets
import stat
import sys
from pathlib import Path

UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
MAX_AGE = 7 * 86400
MAX_RECORDS = 512
MAX_BYTES = 512 * 1024
MAX_INPUT = 64 * 1024
MAX_SLOTS = 512
MAX_EXTRAS = 16
SCHEMA = 1
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){1,2}\Z")
TEMP = re.compile(r"\.journal-[0-9a-f]{24}\.tmp\Z")
OUTCOMES = ("PASS", "FAIL", "UNREACHABLE", "PARTIAL", "MISSING")
TRANSPORTS = ("connected", "unreachable", "connection_timeout", "command_timeout", "unknown")
LOG_STATES = ("available", "empty", "error", "not_checked")
EVENTS = ("agent_start", "identity_reuse", "tunnel_up", "tunnel_down", "wrapper_error")
COMPARE = ("match", "changed", "unknown")
STATES = ("started", "stopped", "starting", "error", "unknown")
# Explicit reference profile for the experimental 0.2.3 acceptance exercise.
# The adapter, not this journal, must perform comparisons against its private baseline.
EXPECTED = {
    "arch": "amd64", "haos_version": "18.4", "core_version": "2026.12.3",
    "supervisor_version": "2026.12.4", "connector_version": "0.2.3",
    "ssh_version": "24.2.1", "ha_state": "running", "connector_state": "started",
    "ssh_state": "started", "boot": "auto", "ssh_boot": "auto",
    "enabled": True, "watchdog": True, "protected": True, "ssh_protected": True,
    "auto_update": False, "rating": 7, "token_empty": True,
    "name_match": "match", "identity_match": "match", "boot_match": "match",
}
REQUIRED = tuple(EXPECTED) + ("cpu_percent", "memory_bytes")
FIELDS = REQUIRED + ("agent_version",)


class JournalError(Exception):
    """Fixed diagnostic codes only; never interpolate input or OS errors."""


def fail(code):
    raise JournalError(code)


def utc_now():
    return dt.datetime.now(UTC).replace(microsecond=0)


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
        fail("INVALID_TIMESTAMP")
    try:
        return dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        fail("INVALID_TIMESTAMP")


def iso(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def integer(v, lo, hi):
    return v if type(v) is int and lo <= v <= hi else None


def number(v, lo, hi):
    if type(v) not in (int, float) or not lo <= v <= hi or not math.isfinite(v):
        return None
    return v


def choice(v, allowed):
    return v if type(v) is str and v in allowed else None


def mapping(v):
    return v if type(v) is dict else {}


def version(v):
    return v if type(v) is str and VERSION.fullmatch(v) else None


def boolean(v):
    return v if type(v) is bool else None


def field_value(key, v):
    if key.endswith("_version"):
        return version(v)
    if key.endswith("_match"):
        return choice(v, COMPARE)
    if key == "arch":
        return choice(v, ("amd64", "aarch64"))
    if key == "ha_state":
        return choice(v, ("running", "starting", "stopped", "error", "unknown"))
    if key in ("connector_state", "ssh_state"):
        return choice(v, STATES)
    if key in ("boot", "ssh_boot"):
        return choice(v, ("auto", "manual"))
    if key == "rating":
        return integer(v, 0, 8)
    if key == "cpu_percent":
        return number(v, 0, 10000)
    if key == "memory_bytes":
        return integer(v, 0, 2**53 - 1)
    return boolean(v)


def normalize_logs(raw):
    raw = mapping(raw)
    status = choice(raw.get("status"), LOG_STATES) or ("error" if raw else "not_checked")
    # Counts describe only a supplied, available window; never sum windows.
    window = choice(raw.get("window"), ("complete", "partial", "unknown")) or "unknown"
    if status != "available":
        window = "unknown"
    counts = mapping(raw.get("counts"))
    return {"status": status, "window": window,
            "counts": {key: integer(counts.get(key), 0, 2**31 - 1)
                       if status == "available" else None for key in EVENTS}}


def derive(transport, exit_code, fields, duration):
    complete = transport == "connected" and exit_code == 0 and duration is not None and all(
        fields[key] is not None and fields[key] != "unknown" for key in REQUIRED)
    if transport in ("unreachable", "connection_timeout"):
        return "UNREACHABLE", False
    if transport != "connected" or exit_code != 0:
        return "PARTIAL", False
    deviation = any(fields[k] is not None and fields[k] != "unknown" and fields[k] != expected
                    for k, expected in EXPECTED.items())
    deviation |= fields["agent_version"] not in (None, "0.2.13")
    return ("FAIL" if deviation else ("PASS" if complete else "PARTIAL")), complete


def key_for(kind, index, slots):
    if kind == "baseline" and type(index) is int and index == 0:
        return "baseline"
    if kind == "extra" and integer(index, 1, MAX_EXTRAS) is not None:
        return f"extra:{index}"
    if kind == "slot" and integer(index, 1, slots) is not None:
        return f"slot:{index}"
    fail("INVALID_SAMPLE_KEY")


def normalize(raw, start, slots, now):
    if type(raw) is not dict:
        fail("INVALID_INPUT")
    kind = choice(raw.get("kind"), ("slot", "baseline", "extra"))
    index = raw.get("index")
    key = key_for(kind, index, slots)
    actual = timestamp(raw.get("observed_utc"))
    planned = start + HOUR * (index - 1) if kind == "slot" else None
    if actual > now:
        fail("FUTURE_SAMPLE")
    if kind == "slot" and not planned <= actual < planned + HOUR:
        fail("OUTSIDE_SLOT")
    if kind != "slot" and actual >= start:
        fail("INITIAL_AFTER_START")
    transport = choice(raw.get("transport"), TRANSPORTS) or "unknown"
    code = integer(raw.get("exit_code"), 0, 255)
    source = mapping(raw.get("fields"))
    fields = {k: field_value(k, source.get(k)) for k in FIELDS}
    logs = normalize_logs(raw.get("logs"))
    # Failed/unconfirmed transport must not smuggle stale successful metrics.
    if transport != "connected" or code != 0:
        fields = dict.fromkeys(FIELDS)
        logs = normalize_logs({"status": "not_checked"})
    duration = integer(raw.get("duration_ms"), 0, 3600000)
    outcome, complete = derive(transport, code, fields, duration)
    return {"key": key, "kind": kind, "index": index,
            "planned_utc": iso(planned) if planned else None, "observed_utc": iso(actual),
            "duration_ms": duration,
            "transport": transport, "exit_code": code, "fields": fields, "logs": logs,
            "outcome": outcome, "technical_complete": complete}


def unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            fail("INVALID_JSON")
        result[key] = value
    return result


def decode(data):
    try:
        return json.loads(data, object_pairs_hook=unique_pairs,
                          parse_constant=lambda _: fail("INVALID_JSON"))
    except (ValueError, UnicodeError, RecursionError):
        fail("INVALID_JSON")


def encode(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def check_fd(fd, mode, directory=False):
    st = os.fstat(fd)
    valid = stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink == 1
    if not valid or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) != mode:
        fail("UNSAFE_STORAGE")


class Journal:
    """One private POSIX directory and campaign; all access serialized by flock."""
    def __init__(self, path, *, age=MAX_AGE, count=MAX_RECORDS, size=MAX_BYTES):
        self.path = Path(path)
        # Smaller limits are injectable for testing; production CLI uses defaults.
        if not (integer(age, 1, MAX_AGE) and integer(count, 1, MAX_RECORDS)
                and integer(size, 1024, MAX_BYTES)):
            fail("INVALID_LIMIT")
        self.age, self.count, self.size = age, count, size

    @contextlib.contextmanager
    def locked(self, create=False):
        if create:
            try:
                self.path.mkdir(mode=0o700)
            except FileExistsError:
                pass
        dfd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            check_fd(dfd, 0o700, True)
            lfd = os.open(".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                          0o600, dir_fd=dfd)
            try:
                check_fd(lfd, 0o600)
                fcntl.flock(lfd, fcntl.LOCK_EX)
                # A crash before replace can leave only an uncommitted temp.
                for name in os.listdir(dfd):
                    if TEMP.fullmatch(name):
                        st = os.stat(name, dir_fd=dfd, follow_symlinks=False)
                        if stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o600 and st.st_nlink == 1:
                            os.unlink(name, dir_fd=dfd)
                yield dfd
            finally:
                os.close(lfd)
        finally:
            os.close(dfd)

    def atomic(self, dfd, data):
        name = f".journal-{secrets.token_hex(12)}.tmp"
        renamed = False
        # Do not unlink a colliding file if exclusive create fails.
        created = False
        try:
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=dfd)
            created = True
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, "journal.json", src_dir_fd=dfd, dst_dir_fd=dfd)
            renamed = True
            os.fsync(dfd)
        except OSError:
            fail("WRITE_UNCERTAIN" if renamed else "WRITE_FAILED")
        finally:
            if created and not renamed:
                try:
                    os.unlink(name, dir_fd=dfd)
                except OSError:
                    pass  # next locked access removes an abandoned safe temp

    def initialize(self, start, slots=48):
        start = timestamp(start)
        if integer(slots, 1, MAX_SLOTS) is None:
            fail("INVALID_SCHEDULE")
        with self.locked(create=True) as dfd:
            try:
                os.stat("journal.json", dir_fd=dfd, follow_symlinks=False)
            except FileNotFoundError:
                self.atomic(dfd, encode({"schema": SCHEMA, "start_utc": iso(start), "slots": slots,
                    "seen": [], "records": [], "evicted": {"age": 0, "count": 0, "size": 0}}))
            else:
                fail("ALREADY_INITIALIZED")

    def read(self, dfd, now):
        fd = os.open("journal.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        with os.fdopen(fd, "rb") as stream:
            check_fd(stream.fileno(), 0o600)
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            fail("CORRUPT_JOURNAL")
        obj = decode(data)
        try:
            if type(obj) is not dict or set(obj) != {"schema", "start_utc", "slots", "seen", "records", "evicted"} or type(obj["schema"]) is not int or obj["schema"] != SCHEMA:
                fail("CORRUPT_JOURNAL")
            start = timestamp(obj["start_utc"])
            slots = integer(obj["slots"], 1, MAX_SLOTS)
            if slots is None:
                fail("CORRUPT_JOURNAL")
            allowed = {"baseline"} | {f"extra:{i}" for i in range(1, MAX_EXTRAS + 1)} | {f"slot:{i}" for i in range(1, slots + 1)}
            seen, records, evicted = obj["seen"], obj["records"], obj["evicted"]
            if type(seen) is not list or any(type(k) is not str or k not in allowed for k in seen) or len(seen) != len(set(seen)):
                fail("CORRUPT_JOURNAL")
            if type(records) is not list or len(records) > MAX_RECORDS or len(records) > len(seen):
                fail("CORRUPT_JOURNAL")
            if type(evicted) is not dict or set(evicted) != {"age", "count", "size"} or any(integer(v, 0, len(allowed)) is None for v in evicted.values()):
                fail("CORRUPT_JOURNAL")
            keys = set()
            for row in records:
                clean = normalize(row, start, slots, now)
                # Exact canonical comparison rejects extra fields and bool/int type aliases.
                if encode(row) != encode(clean) or clean["key"] in keys or clean["key"] not in seen:
                    fail("CORRUPT_JOURNAL")
                keys.add(clean["key"])
            if sum(evicted.values()) != len(seen) - len(keys):
                fail("CORRUPT_JOURNAL")
        except (JournalError, TypeError, KeyError, ValueError, OverflowError):
            fail("CORRUPT_OR_CLOCK_ROLLBACK")
        return obj, start, slots

    def prune(self, obj, now):
        kept = []
        for row in obj["records"]:
            if (now - timestamp(row["observed_utc"])).total_seconds() >= self.age:
                obj["evicted"]["age"] += 1
            else:
                kept.append(row)
        obj["records"] = sorted(kept, key=lambda row: (row["observed_utc"], row["key"]))
        for reason, over in (("count", lambda: len(obj["records"]) > self.count),
                             ("size", lambda: len(encode(obj)) > self.size)):
            while obj["records"] and over():
                obj["records"].pop(0)
                obj["evicted"][reason] += 1
        if len(encode(obj)) > self.size:
            fail("METADATA_LIMIT")

    def ingest(self, raw, now=None):
        now = now or utc_now()
        with self.locked() as dfd:
            obj, start, slots = self.read(dfd, now)
            before = encode(obj)
            record = normalize(raw, start, slots, now)
            self.prune(obj, now)
            key = record["key"]
            if key in obj["seen"]:
                if encode(obj) != before:
                    self.atomic(dfd, encode(obj))
                return {"result": "duplicate_preserved"}
            if (now - timestamp(record["observed_utc"])).total_seconds() >= self.age:
                fail("EXPIRED_SAMPLE")
            obj["seen"].append(key)
            obj["records"].append(record)
            self.prune(obj, now)
            self.atomic(dfd, encode(obj))
            return {"result": "recorded", "outcome": record["outcome"],
                    "retained": any(r["key"] == key for r in obj["records"])}

    def snapshot(self, now=None):
        now = now or utc_now()
        with self.locked() as dfd:
            obj, start, slots = self.read(dfd, now)
            before = encode(obj)
            self.prune(obj, now)
            if encode(obj) != before:
                self.atomic(dfd, encode(obj))
            return obj, summarize(obj, start, slots, now)


def summarize(obj, start, slots, now):
    due = max(0, min(slots, int((now - start) // HOUR) + 1))
    keys = {f"slot:{i}" for i in range(1, due + 1)}
    rows = [r for r in obj["records"] if r["key"] in keys]
    counts = {k: sum(row["outcome"] == k for row in rows) for k in OUTCOMES}
    counts["MISSING"] = due - len(rows)
    logs = {k: sum(row["logs"]["status"] == k for row in rows) for k in LOG_STATES}
    technical = sum(r["technical_complete"] for r in rows)
    # Maxima only from retained, successful command reads (including observed deviations).
    def maximum(key):
        values = [row["fields"][key] for row in rows if row["fields"][key] is not None]
        return max(values) if values else None
    baseline_pass = any(r["kind"] == "baseline" and r["outcome"] == "PASS" for r in obj["records"])
    def pct(n, denominator):
        return round(n * 100 / denominator, 2) if denominator else None
    return {"planned_slots": slots, "due_slots": due, "future_slots": slots - due,
            "retained_slots": len(rows), "technical_complete_slots": technical,
            "coverage_percent": {"retained_due": pct(len(rows), due),
                                 "technical_due": pct(technical, due),
                                 "logs_available_due": pct(logs["available"], due),
                                 "retained_planned": pct(len(rows), slots),
                                 "technical_planned": pct(technical, slots)},
            "counts": counts, "log_status_counts": logs, "log_missing_slots": counts["MISSING"],
            "never_recorded_due": len(keys - set(obj["seen"])),
            "evicted_due": len(keys & set(obj["seen"])) - len(rows),
            "retained_initial_samples": sum(r["kind"] != "slot" for r in obj["records"]),
            "evicted": obj["evicted"], "max_cpu_percent": maximum("cpu_percent"),
            "max_memory_bytes": maximum("memory_bytes"),
            "event_totals": None, "baseline_pass": baseline_pass,
            "full_operational_pass": baseline_pass and due == slots and counts["PASS"] == slots}


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '{"error":"INVALID_ARGUMENTS"}\n')


def main():
    parser = SafeParser(description="Offline evidence journal; no network access.")
    parser.add_argument("--directory", required=True, type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("--start", required=True)
    init.add_argument("--slots", type=int, default=48)
    sub.add_parser("ingest")
    sub.add_parser("summary")
    sub.add_parser("export")
    args = parser.parse_args()
    try:
        j = Journal(args.directory)
        if args.action == "init":
            j.initialize(args.start, args.slots)
            out = {"result": "initialized"}
        elif args.action == "ingest":
            data = sys.stdin.buffer.read(MAX_INPUT + 1)
            if len(data) > MAX_INPUT:
                fail("INPUT_LIMIT")
            out = j.ingest(decode(data))
        else:
            obj, summary = j.snapshot()
            out = summary if args.action == "summary" else {"summary": summary, "journal": obj}
        sys.stdout.buffer.write(encode(out))
        return 0
    except JournalError as exc:
        # JournalError originates exclusively from fixed codes.
        sys.stderr.buffer.write(encode({"error": str(exc)}))
        return 1
    except (OSError, ValueError, OverflowError, TypeError, RecursionError):
        sys.stderr.buffer.write(encode({"error": "STORAGE_OR_INPUT_ERROR"}))
        return 1


if __name__ == "__main__":
    sys.exit(main())

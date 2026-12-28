"""HAOS-024-OBS-002: simulated adapter and manually driven UTC scheduler.

No network, shell commands, credentials, daemon or real scheduling.
The fixture producer and the reference key are trusted inputs, not remote authentication.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import hashlib
import hmac
import os
import re
import secrets
import unicodedata
import uuid

import observer as o

REF_FILE = "reference.json"
REF_LIMIT = 4096
REF_TEMP = re.compile(r"\.reference-[0-9a-f]{24}\.tmp\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
PRIVATE = ("name", "identity", "boot")
FIELD_MAP = {
    "arch": ("host", "arch"), "haos_version": ("host", "hassos"),
    "core_version": ("host", "homeassistant"), "supervisor_version": ("host", "supervisor"),
    "ha_state": ("host", "state"),
    "connector_version": ("connector", "version"), "connector_state": ("connector", "state"),
    "boot": ("connector", "boot"), "protected": ("connector", "protected"),
    "rating": ("connector", "rating"), "watchdog": ("connector", "watchdog"),
    "enabled": ("connector", "enabled"), "token_empty": ("connector", "token_empty"),
    "auto_update": ("connector", "auto_update"),
    "ssh_version": ("ssh", "version"), "ssh_state": ("ssh", "state"),
    "ssh_boot": ("ssh", "boot"), "ssh_protected": ("ssh", "protected"),
    "cpu_percent": ("stats", "cpu_percent"), "memory_bytes": ("stats", "memory_usage"),
}


class SimulatedTransportError(Exception):
    """Fixture-only transport signal; arbitrary exception text is discarded."""


class ConnectionFailure(SimulatedTransportError):
    pass


class ConnectionTimeout(SimulatedTransportError):
    pass


class CommandTimeout(SimulatedTransportError):
    pass


def get(raw, group, field):
    return o.mapping(o.mapping(raw).get(group)).get(field)


def private_values(raw):
    name = get(raw, "inventory", "name")
    if type(name) is not str or not 1 <= len(name) <= 128 or not name.strip() or any(
            unicodedata.category(c).startswith("C") for c in name):
        name = None
    identity = get(raw, "inventory", "id")
    if type(identity) is str and re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", identity):
        identity = str(uuid.UUID(identity))
    else:
        identity = None
    # An offline or missing discovery observation cannot establish current name/ID.
    if get(raw, "inventory", "online") is not True:
        name = identity = None
    boot = o.integer(get(raw, "host", "boot_timestamp"), 1, 2**63 - 1)
    return {"name": name, "identity": identity, "boot": boot}


def check_key(key):
    if type(key) is not bytes or len(key) != 32:
        o.fail("INVALID_REFERENCE_KEY")


def mac(key, domain, body):
    # Domain separation prevents reuse of a field tag as the envelope MAC.
    return hmac.new(key, domain + b"\0" + o.encode(body), hashlib.sha256).hexdigest()


def tag(key, campaign, field, value):
    return mac(key, b"obs-reference-field-v1", {"campaign": campaign, "field": field, "value": value})


def make_reference(raw, key, campaign):
    check_key(key)
    values = private_values(raw)
    if any(v is None for v in values.values()):
        o.fail("PRIVATE_BASELINE_INCOMPLETE")
    body = {"schema": 1, "campaign": campaign, "tags": {
        field: tag(key, campaign, field, values[field]) for field in PRIVATE}}
    return {**body, "mac": mac(key, b"obs-reference-envelope-v1", body)}


def verify_reference(ref, key, campaign):
    check_key(key)
    if type(ref) is not dict or set(ref) != {"schema", "campaign", "tags", "mac"}:
        o.fail("INVALID_REFERENCE")
    if type(ref["schema"]) is not int or ref["schema"] != 1 or o.encode(ref["campaign"]) != o.encode(campaign):
        o.fail("INVALID_REFERENCE")
    tags = ref["tags"]
    if type(tags) is not dict or set(tags) != set(PRIVATE):
        o.fail("INVALID_REFERENCE")
    if any(type(v) is not str or not HEX.fullmatch(v) for v in [*tags.values(), ref["mac"]]):
        o.fail("INVALID_REFERENCE")
    body = {k: ref[k] for k in ("schema", "campaign", "tags")}
    if not hmac.compare_digest(ref["mac"], mac(key, b"obs-reference-envelope-v1", body)):
        o.fail("INVALID_REFERENCE")
    return ref


def safe_read(source):
    try:
        raw = source()
        return o.mapping(raw)
    except ConnectionFailure:
        return {"transport": "unreachable"}
    except ConnectionTimeout:
        return {"transport": "connection_timeout"}
    except CommandTimeout:
        return {"transport": "command_timeout"}
    except Exception:
        # Unknown failure is PARTIAL, never a fabricated network diagnosis.
        return {"transport": "unknown"}


def adapt(raw, key, ref, campaign, kind, index, observed):
    """Produce only the observer's typed contract, never raw fixture output."""
    verify_reference(ref, key, campaign)
    raw = o.mapping(raw)
    transport = o.choice(raw.get("transport"), o.TRANSPORTS) or "unknown"
    exit_code = o.integer(raw.get("exit_code"), 0, 255)
    duration = o.integer(raw.get("duration_ms"), 0, 3600000)
    fields = dict.fromkeys(o.FIELDS)
    logs = o.normalize_logs(None)
    if transport == "connected" and exit_code == 0:
        fields.update({k: o.field_value(k, get(raw, *path)) for k, path in FIELD_MAP.items()})
        for field, value in private_values(raw).items():
            fields[field + "_match"] = "unknown" if value is None else (
                "match" if hmac.compare_digest(tag(key, campaign, field, value), ref["tags"][field]) else "changed")
        logs = o.normalize_logs(raw.get("logs"))
        if logs["status"] == "available":
            fields["agent_version"] = o.version(get(raw, "logs", "agent_version"))
    return {"kind": kind, "index": index, "observed_utc": o.iso(observed),
            "transport": transport, "exit_code": exit_code, "duration_ms": duration,
            "fields": fields, "logs": logs}


def read_reference(dfd, key, campaign):
    try:
        fd = os.open(REF_FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as stream:
        o.check_fd(stream.fileno(), 0o600)
        data = stream.read(REF_LIMIT + 1)
    if len(data) > REF_LIMIT:
        o.fail("INVALID_REFERENCE")
    return verify_reference(o.decode(data), key, campaign)


def write_reference(dfd, ref):
    """Caller holds scheduler lock; never re-pin or overwrite an existing reference."""
    try:
        os.stat(REF_FILE, dir_fd=dfd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        o.fail("REFERENCE_ALREADY_EXISTS")
    data = o.encode(ref)
    if len(data) > REF_LIMIT:
        o.fail("INVALID_REFERENCE")
    name = f".reference-{secrets.token_hex(12)}.tmp"
    created = renamed = False
    try:
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=dfd)
        created = True
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, REF_FILE, src_dir_fd=dfd, dst_dir_fd=dfd)
        renamed = True
        os.fsync(dfd)
    except OSError:
        o.fail("REFERENCE_WRITE_UNCERTAIN" if renamed else "REFERENCE_WRITE_FAILED")
    finally:
        if created and not renamed:
            try:
                os.unlink(name, dir_fd=dfd)
            except OSError:
                pass


@contextlib.contextmanager
def scheduler_lock(path):
    dfd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        o.check_fd(dfd, 0o700, True)
        fd = os.open(".scheduler.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                     0o600, dir_fd=dfd)
        try:
            o.check_fd(fd, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield None
                return
            # Remove only safely owned abandoned reference temp files.
            import stat
            for name in os.listdir(dfd):
                if REF_TEMP.fullmatch(name):
                    st = os.stat(name, dir_fd=dfd, follow_symlinks=False)
                    if stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o600 and st.st_nlink == 1:
                        os.unlink(name, dir_fd=dfd)
            yield dfd
        finally:
            os.close(fd)
    finally:
        os.close(dfd)


def checked_clock(clock):
    now = clock()
    if type(now) is not dt.datetime or now.tzinfo is None or now.utcoffset() != dt.timedelta(0) or now.microsecond:
        o.fail("INVALID_CLOCK")
    return now.astimezone(o.UTC)


def slot_at(start, slots, now):
    if now < start:
        return None
    index = int((now - start) // o.HOUR) + 1
    return index if index <= slots else None


class SimulatedScheduler:
    """One explicit tick at a time; no timer, retry, backfill, or remote I/O."""
    def __init__(self, journal, key, clock, source):
        check_key(key)
        self.journal, self._key, self.clock, self.source = journal, key, clock, source

    def _invoke(self, kind, index=None):
        # The key remains supplied by the caller in memory; no environment/argv/file lookup.
        try:
            with scheduler_lock(self.journal.path) as dfd:
                if dfd is None:
                    return {"result": "busy"}
                return self._step(dfd, kind, index)
        except o.JournalError as exc:
            # Codes originate in the journal and adapter; do not emit arbitrary exceptions.
            allowed = {
                "INVALID_REFERENCE_KEY", "PRIVATE_BASELINE_INCOMPLETE", "INVALID_REFERENCE",
                "REFERENCE_ALREADY_EXISTS", "REFERENCE_WRITE_FAILED", "REFERENCE_WRITE_UNCERTAIN",
                "REFERENCE_MISSING", "INVALID_CLOCK", "UNSAFE_STORAGE", "INVALID_JSON",
                "INVALID_TIMESTAMP", "CORRUPT_JOURNAL", "CORRUPT_OR_CLOCK_ROLLBACK",
                "WRITE_FAILED", "WRITE_UNCERTAIN", "METADATA_LIMIT", "EXPIRED_SAMPLE",
                "INVALID_SAMPLE_KEY", "FUTURE_SAMPLE", "OUTSIDE_SLOT", "INITIAL_AFTER_START",
            }
            return {"result": "error", "code": str(exc) if str(exc) in allowed else "INTERNAL_ERROR"}
        except Exception:
            return {"result": "error", "code": "STORAGE_OR_INPUT_ERROR"}

    def capture_baseline(self):
        return self._invoke("baseline", 0)

    def capture_extra(self, index):
        return self._invoke("extra", index)

    def tick(self):
        return self._invoke("slot")

    def _step(self, dfd, kind, index):
        begin = checked_clock(self.clock)
        doc, summary = self.journal.snapshot(begin)
        campaign = {"start_utc": doc["start_utc"], "slots": doc["slots"]}
        start = o.timestamp(campaign["start_utc"])
        slots = campaign["slots"]
        ref = read_reference(dfd, self._key, campaign)
        if "baseline" in doc["seen"] and ref is None:
            o.fail("REFERENCE_MISSING")
        if kind == "slot":
            index = slot_at(start, slots, begin)
            if index is None:
                return {"result": "not_due" if begin < start else "finished"}
        elif begin >= start:
            return {"result": "initial_window_closed"}
        key = o.key_for(kind, index, slots)
        if key in doc["seen"]:
            return {"result": "duplicate_preserved"}
        if kind != "baseline" and (ref is None or not summary["baseline_pass"]):
            return {"result": "baseline_required"}
        raw = safe_read(self.source)
        end = checked_clock(self.clock)
        if end < begin:
            return {"result": "clock_regression"}
        if kind == "slot" and slot_at(start, slots, end) != index:
            return {"result": "crossed_slot"}
        if kind != "slot" and end >= start:
            return {"result": "initial_window_closed"}
        if kind == "baseline":
            # Never pin from an unsuccessful/partial baseline or silently rotate a pinned identity.
            if raw.get("transport") != "connected" or o.integer(raw.get("exit_code"), 0, 255) != 0:
                return {"result": "baseline_rejected"}
            try:
                candidate = make_reference(raw, self._key, campaign)
            except o.JournalError:
                return {"result": "baseline_rejected"}
            if ref is None:
                ref = candidate
            elif not hmac.compare_digest(ref["mac"], candidate["mac"]):
                return {"result": "baseline_changed"}
            record = adapt(raw, self._key, ref, campaign, kind, index, end)
            if o.normalize(record, start, slots, end)["outcome"] != "PASS":
                return {"result": "baseline_rejected"}
            if read_reference(dfd, self._key, campaign) is None:
                # Pin first. On interrupted journal commit, re-present exactly the pinned baseline.
                write_reference(dfd, ref)
        else:
            record = adapt(raw, self._key, ref, campaign, kind, index, end)
        return self.journal.ingest(record, end)

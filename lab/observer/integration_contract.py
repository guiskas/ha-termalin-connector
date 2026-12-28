"""OBS-004: offline target projection and hypothetical approval gate.

No Termalin client, network, HA CLI, command renderer, secret lookup or dispatch.
The normalized discovery/tool reply contracts are synthetic, NOT verified API schemas.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
from pathlib import Path
import re
import shutil
import subprocess
import uuid

import observer as o
import sim_adapter as a
import bounded_adapter as b

MAX_INPUT = 256 * 1024
MAX_OUTPUT = 16 * 1024
FRESH_SECONDS = 60
REVIEW_SECONDS = 900
PROJECTION = Path(__file__).resolve().with_name("server_projection.jq")
GROUPS = ("host", "connector", "ssh", "stats", "logs")
SHAPE = {group: {field: key for key, (g, field) in a.FIELD_MAP.items() if g == group}
         for group in GROUPS[:-1]}
SHAPE["host"]["boot_timestamp"] = None


def canonical_id(value):
    if type(value) is not str:
        return None
    try:
        return value if str(uuid.UUID(value)) == value else None
    except (ValueError, AttributeError):
        return None


def bounded_text(value, size, empty=False):
    return (type(value) is str and (empty or bool(value.strip())) and len(value) <= size
            and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def parse_time(value):
    try:
        if type(value) is not str:
            return None
        return o.timestamp(value)
    except o.JournalError:
        return None


def target_row(rows, pinned):
    if not canonical_id(pinned) or type(rows) is not list or len(rows) > 1024:
        return None
    matches = [r for r in rows if type(r) is dict and r.get("id") == pinned]
    return matches[0] if len(matches) == 1 else None


def review_binding(row, commands):
    """Private SHA-256 binding to reviewed normalized metadata + exact plan.

    A digest is not an approval signature; caller must independently obtain
    human authorization. Never expose it or the inputs in public evidence.
    """
    if type(row) is not dict or not canonical_id(row.get("id")):
        o.fail("TARGET_INVALID")
    if not bounded_text(row.get("name"), 128) or not bounded_text(row.get("login_user"), 128):
        o.fail("TARGET_INVALID")
    # Owner notes can legitimately have newlines. Never interpret them as commands.
    note = row.get("ownerNote")
    if type(note) is not str or len(note) > 8192:
        o.fail("NOTE_UNVERIFIED")
    policy = o.choice(row.get("policy"), ("full", "allowlist", "readonly"))
    rules = row.get("allowedCommands")
    if policy is None or type(rules) is not list or len(rules) > 256 or any(
            not bounded_text(x, 8192) for x in rules):
        o.fail("POLICY_UNVERIFIED")
    if type(commands) is not tuple or not 1 <= len(commands) <= 8 or any(
            not bounded_text(x, 8192) for x in commands):
        o.fail("PLAN_INVALID")
    data = {"id":row["id"], "name":row["name"], "login_user":row["login_user"],
            "ownerNote":note, "policy":policy, "allowedCommands":rules,
            "commands":commands, "scope":"manual_read_only"}
    return hashlib.sha256(o.encode(data)).hexdigest()


def preflight(rows, pinned, commands, inventory_at, now, approval):
    """Conservative manual-only gate; returns fixed decisions, never dispatches."""
    def deny(reason):
        return {"allowed":False, "reason":reason}
    now, received = parse_time(now), parse_time(inventory_at)
    if now is None or received is None or not 0 <= (now-received).total_seconds() <= FRESH_SECONDS:
        return deny("INVENTORY_STALE")
    row = target_row(rows, pinned)
    if row is None:
        return deny("TARGET_NOT_UNIQUE")
    if row.get("online") is not True:
        return deny("TARGET_OFFLINE_OR_UNKNOWN")
    try:
        binding = review_binding(row, commands)
    except o.JournalError as exc:
        return deny(str(exc))
    if row["policy"] == "readonly":
        return deny("COMMANDS_FORBIDDEN")
    if row["policy"] == "allowlist" and any(c not in row["allowedCommands"] for c in commands):
        return deny("PLAN_NOT_ALLOWLISTED")
    if type(approval) is not dict or approval.get("approved") is not True or approval.get("scope") != "manual_read_only":
        return deny("REVIEW_REQUIRED")
    start, expires = parse_time(approval.get("approved_at")), parse_time(approval.get("expires_at"))
    if start is None or expires is None or not 0 < (expires-start).total_seconds() <= REVIEW_SECONDS or not start <= now < expires:
        return deny("REVIEW_EXPIRED")
    digest = approval.get("binding")
    if type(digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", digest) or not hmac.compare_digest(binding, digest):
        return deny("REVIEW_MISMATCH")
    return {"allowed":True, "reason":"REVIEWED_FIXTURE_PLAN"}


def same(value, normalized):
    return o.encode(value) == o.encode(normalized)


def checked_projection(raw):
    """Reject extra/malformed response fields rather than silently accepting them."""
    if type(raw) is not dict or set(raw) != {"schema", *GROUPS} or type(raw["schema"]) is not int or raw["schema"] != 1:
        o.fail("INVALID_PROJECTION")
    for group, fields in SHAPE.items():
        row = raw[group]
        if type(row) is not dict or set(row) != set(fields):
            o.fail("INVALID_PROJECTION")
        for field, key in fields.items():
            value = row[field]
            valid = (o.integer(value, 1, 2**53-1) if key is None else o.field_value(key, value))
            if not same(value, valid):
                o.fail("INVALID_PROJECTION")
    logs = raw["logs"]
    if type(logs) is not dict or set(logs) != {"status","window","agent_version","counts"}:
        o.fail("INVALID_PROJECTION")
    normalized = o.normalize_logs(logs)
    version = logs["agent_version"]
    if not same({k:logs[k] for k in normalized}, normalized) or logs["window"] == "complete":
        o.fail("INVALID_PROJECTION")
    if version != o.version(version) or (version is not None and logs["window"] != "partial"):
        o.fail("INVALID_PROJECTION")
    if logs["window"] == "partial":
        if logs["status"] != "available" or any(v is None for v in logs["counts"].values()):
            o.fail("INVALID_PROJECTION")
        if sum(logs["counts"].values()) > 1024 or (version is not None and logs["counts"]["agent_start"] == 0):
            o.fail("INVALID_PROJECTION")
    elif version is not None or any(v is not None for v in logs["counts"].values()):
        o.fail("INVALID_PROJECTION")
    return raw


def local_project(frame):
    """Run only the fixed jq filter on synthetic bytes in this local lab."""
    if type(frame) is not bytes or not 0 < len(frame) <= MAX_INPUT:
        o.fail("PROJECTION_INPUT_LIMIT")
    # Strict source duplicate/nonfinite validation here is a lab guard.
    # A future target must independently guarantee trusted single JSON producers.
    import json
    try:
        raw = json.loads(frame.decode("utf-8"), object_pairs_hook=o.unique_pairs,
                         parse_constant=lambda _: o.fail("INVALID_JSON"), parse_float=b.finite_float)
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        raise o.JournalError("PROJECTION_INPUT_INVALID") from None
    if type(raw) is not dict or type(raw.get("schema")) is not int or raw["schema"] != 1:
        o.fail("PROJECTION_INPUT_INVALID")
    jq = shutil.which("jq")
    if not jq:
        o.fail("JQ_UNAVAILABLE")
    try:
        p = subprocess.run([jq,"-c","-e","-s","-f",str(PROJECTION)], input=frame,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=2, check=False, env={"LANG":"C.UTF-8","TZ":"UTC"})
    except (OSError, subprocess.TimeoutExpired):
        raise o.JournalError("PROJECTION_FAILED") from None
    if p.returncode != 0 or len(p.stdout) > MAX_OUTPUT:
        o.fail("PROJECTION_FAILED")
    try:
        return o.encode(checked_projection(b.decode_frame(p.stdout)))
    except (o.JournalError, ValueError, TypeError, RecursionError, OverflowError):
        raise o.JournalError("PROJECTION_FAILED") from None


def assemble_fixture(rows, pinned, commands, inventory_at, now, approval, reply, duration_ms):
    """Combine confirmed synthetic discovery with a normalized mock reply.

    For denied preflight there is NO attempted sample. The caller must not
    invoke the scheduler with a fabricated network failure. No live dispatch.
    """
    gate = preflight(rows, pinned, commands, inventory_at, now, approval)
    if not gate["allowed"]:
        return {"decision":gate, "reason":"NOT_ATTEMPTED", "sample":None}
    raw = o.mapping(reply)
    transport = o.choice(raw.get("transport"), o.TRANSPORTS) or "unknown"
    exit_code = o.integer(raw.get("exit_code"), 0, 255) if transport == "connected" else None
    duration = o.integer(duration_ms, 0, 3600000)
    sample = {"transport":transport, "exit_code":exit_code, "duration_ms":duration}
    result = {"decision":gate, "reason":"READ_INCOMPLETE", "sample":sample}
    if transport != "connected" or exit_code != 0:
        return result  # stale output never decoded
    output = raw.get("output")
    if type(output) is not bytes or not 0 < len(output) <= MAX_OUTPUT:
        result["reason"] = "INVALID_PROJECTION"
        return result
    try:
        projected = checked_projection(b.decode_frame(output))
    except (o.JournalError, ValueError, TypeError, RecursionError, OverflowError):
        result["reason"] = "INVALID_PROJECTION"
        return result
    row = target_row(rows, pinned)
    sample.update({group:projected[group] for group in GROUPS})
    sample["inventory"] = {"name":row["name"], "id":row["id"], "online":True}
    result["reason"] = "PROJECTED_READ"  # not PASS: scheduler derives outcome
    return result

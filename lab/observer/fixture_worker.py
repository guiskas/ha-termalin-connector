"""Fixed synthetic subprocess scenarios for OBS-003. No remote commands or network."""
import json
import os
import sys
import time

# Synthetic canaries only. Never replace with live identifiers or credentials.
CANARY = "OBS003_SYNTHETIC_SECRET_DO_NOT_EXPORT"


def fixture():
    return {
        "transport": "connected", "exit_code": 0, "duration_ms": 999999,
        "inventory": {"name": "OBS003_SYNTHETIC_NAME",
                      "id": "00000000-0000-4000-8000-000000000003",
                      "online": True, "ip": "192.0.2.3"},
        "host": {"arch": "amd64", "hassos": "18.4", "homeassistant": "2026.12.3",
                 "supervisor": "2026.12.4", "state": "running",
                 "boot_timestamp": 1234567890123456},
        "connector": {"version": "0.2.3", "state": "started", "boot": "auto",
                      "protected": True, "rating": 7, "watchdog": True, "enabled": True,
                      "token_empty": True, "auto_update": False, "token": CANARY},
        "ssh": {"version": "24.2.1", "state": "started", "boot": "auto",
                "protected": True, "user": CANARY},
        "stats": {"cpu_percent": 0.1, "memory_usage": 4 * 1024**2},
        "logs": {"status": "available", "window": "partial", "agent_version": "0.2.13",
                 "counts": {"tunnel_up": 1, "tunnel_down": 0}, "raw": CANARY},
        "raw_output": CANARY,
    }


SCENARIOS = frozenset(("pass", "changed", "partial", "unreachable", "stale",
                       "hang", "early_eof", "oversize", "stderr", "invalid_json",
                       "duplicate", "invalid_utf8", "trailing", "nonfinite",
                       "not_object", "nonzero", "missing_token", "empty_logs"))


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in SCENARIOS:
        return 2
    mode = sys.argv[1]
    raw = fixture()
    if mode == "hang":
        # A partial frame must never become evidence.
        os.write(1, b'{"transport":"connected",')
        time.sleep(60)
    elif mode == "early_eof":
        os.close(1)
        time.sleep(60)
    elif mode == "oversize":
        # A finite producer larger than the parent's cap.
        os.write(1, b"x" * (128 * 1024))
    elif mode == "stderr":
        sys.stderr.write(CANARY * 10000)
    elif mode == "invalid_json":
        os.write(1, b'{"raw":"'+CANARY.encode()+b'"')
        return 0
    elif mode == "duplicate":
        os.write(1, b'{"transport":"connected","transport":"unreachable"}')
        return 0
    elif mode == "invalid_utf8":
        os.write(1, b'{"raw":"\xff"}')
        return 0
    elif mode == "trailing":
        os.write(1, b"{}{}")
        return 0
    elif mode == "nonfinite":
        os.write(1, b'{"stats":{"cpu_percent":1e999}}')
        return 0
    elif mode == "not_object":
        os.write(1, b"[]")
        return 0
    elif mode == "nonzero":
        print(json.dumps(raw), flush=True)
        sys.stderr.write(CANARY)
        return 17
    elif mode == "changed":
        raw["inventory"]["id"] = "00000000-0000-4000-8000-000000000004"
    elif mode == "partial":
        raw["stats"].pop("memory_usage")
    elif mode == "unreachable":
        raw = {"transport": "unreachable"}
    elif mode == "stale":
        raw["exit_code"] = 1  # stale metrics still present, discarded by parent
    elif mode == "missing_token":
        raw["connector"].pop("token_empty")
        raw["connector"]["token"] = ""
    elif mode == "empty_logs":
        raw["logs"]["status"] = "empty"
    print(json.dumps(raw, allow_nan=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

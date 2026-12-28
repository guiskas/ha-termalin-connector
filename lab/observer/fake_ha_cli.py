"""OBS-005 fixed synthetic CLI, never imports or invokes HA/SSH/Termalin."""
import json
import os
import sys
import time

CANARY = "OBS005_SYNTHETIC_SECRET_DO_NOT_EXPORT"
NAME = "OBS005_SYNTHETIC_NAME"
BOOT = 1234567890123456
SECTIONS = ("ha_info", "host_info", "connector", "ssh", "stats", "logs")
MODES = frozenset(("ok", "nonzero", "hang", "early_eof", "oversize", "stderr",
                   "invalid_json", "duplicate", "invalid_utf8", "trailing", "nonfinite",
                   "not_object", "error_envelope", "empty", "wrong_type", "token_nonempty",
                   "token_masked", "token_missing", "forged_semantics", "changed_boot",
                   "zero_stats", "log_no_time", "log_long_line", "log_many_lines",
                   "log_unterminated", "log_large_valid", "stdin_closed", "precision_edge"))


def payload(section):
    return {
        "ha_info": {"arch":"amd64","hassos":"18.4","homeassistant":"2026.12.3",
                    "supervisor":"2026.12.4","state":"running","hostname":CANARY},
        "host_info": {"boot_timestamp":BOOT,"machine_id":CANARY,"ip":"192.0.2.5"},
        "connector": {"version":"0.2.3","state":"started","boot":"auto","protected":True,
                      "rating":7,"watchdog":True,"auto_update":False,
                      "options":{"enabled":True,"token":"","ssh_user":CANARY,
                                 "target":"192.0.2.5:22","connector_name":NAME},
                      "environment":{"TOKEN":CANARY}},
        "ssh": {"version":"24.2.1","state":"started","boot":"auto","protected":True,
                "options":{"authorized_keys":[CANARY]}},
        "stats": {"cpu_percent":0.09,"memory_usage":7401472,"other":CANARY},
        "logs": ["2026-01-01T00:01:00Z termalin-agent 0.2.13 started in container mode ("+CANARY+")",
                 "2026-01-01T00:01:01Z [OK] Reusing enrolled identity (no token).",
                 "2026-01-01T00:01:03Z tunnel up",
                 "2026-01-01T00:03:00Z [ERROR] No SSH handshake at "+CANARY+". Check the SSH app, port and network. Token not used.",
                 "2026-01-01T00:03:01Z [ERROR] unknown "+CANARY,
                 "2025-12-31T23:59:59Z tunnel down",
                 "2026-01-01T01:00:01Z tunnel down",
                 "untimestamped "+CANARY],
    }[section]


def emit(section, body):
    if section == "logs":
        sys.stdout.write("\n".join(body)+("\n" if body else ""))
    else:
        sys.stdout.write(json.dumps({"result":"ok","data":body,"token_semantics":"exact",
                                    "unknown":CANARY}, allow_nan=False)+"\n")
    sys.stdout.flush()


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in SECTIONS or sys.argv[2] not in MODES:
        return 2
    section, mode = sys.argv[1:]
    body = payload(section)
    if mode == "hang":
        os.write(1, b'partial '+CANARY.encode())
        time.sleep(60)
    if mode == "early_eof":
        os.close(1)
        time.sleep(60)
    if mode == "oversize":
        os.write(1, (CANARY+"\n").encode() * 10000)
        return 0
    if mode == "stderr":
        sys.stderr.write(CANARY * 10000)
    if mode == "nonzero":
        emit(section, body)  # looks successful but exit status must win
        sys.stderr.write(CANARY)
        return 17
    if mode == "invalid_json":
        os.write(1, b'{"raw":"'+CANARY.encode()+b'"')
        return 0
    if mode == "duplicate":
        os.write(1, b'{"result":"ok","result":"error","data":{}}')
        return 0
    if mode == "invalid_utf8":
        os.write(1, b'\xff\n')
        return 0
    if mode == "trailing":
        os.write(1, b'{}{}')
        return 0
    if mode == "nonfinite":
        os.write(1, b'{"result":"ok","data":{"cpu_percent":1e999}}')
        return 0
    if mode == "not_object":
        os.write(1, b'[]')
        return 0
    if mode == "error_envelope":
        print(json.dumps({"result":"error","data":body,"message":CANARY}))
        return 0
    if mode == "empty":
        return 0
    if mode == "stdin_closed":
        os.close(0)
        emit(section, body)
        time.sleep(.15)
        return 0
    if section == "connector":
        if mode == "token_nonempty":
            body["options"]["token"] = CANARY
        elif mode in ("token_masked","forged_semantics"):
            body["options"]["token"] = "********"
        elif mode == "token_missing":
            del body["options"]["token"]
        elif mode == "wrong_type":
            body.update({"rating":True,"protected":"true","watchdog":0})
    if section == "host_info" and mode == "changed_boot":
        body["boot_timestamp"] += 1
    if section == "host_info" and mode == "precision_edge":
        # jq number representation must not round a fractional/out-of-range value into an integer.
        os.write(1,b'{"result":"ok","data":{"boot_timestamp":9007199254740990.5}}\n')
        return 0
    if section == "stats" and mode == "zero_stats":
        body.update({"cpu_percent":0,"memory_usage":0})
    if section == "logs":
        if mode == "log_no_time":
            body = ["untimestamped "+CANARY]
        elif mode == "log_long_line":
            body = ["x"*2049+CANARY]
        elif mode == "log_many_lines":
            body = ["x"]*1025
        elif mode == "log_large_valid":
            body = ["2026-01-01T00:03:00Z [ERROR] No SSH handshake at "+CANARY+"x"*60+". Check the SSH app, port and network. Token not used."]*250
        elif mode == "log_unterminated":
            sys.stdout.write("2026-01-01T00:01:03Z tunnel up")
            sys.stdout.flush()
            return 0
    emit(section,body)
    return 0


if __name__ == "__main__":
    sys.exit(main())

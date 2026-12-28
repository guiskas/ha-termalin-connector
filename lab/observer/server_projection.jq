# OBS-004: candidate target-side projection, tested on synthetic envelopes ONLY.
# Run with jq -c -e -s -f, never emit raw input/stderr in a live collector.
def obj: if type == "object" then . else {} end;
def datum: obj | if .result == "ok" and (.data | type) == "object" then .data else {} end;
def enum($values): . as $v | if type == "string" and ($values | index($v)) != null then $v else null end;
def ver: if type == "string" and test("^(0|[1-9][0-9]{0,3})(\\.(0|[1-9][0-9]{0,3})){1,2}$") and (test("[\\r\\n]") | not) then . else null end;
def bool: if type == "boolean" then . else null end;
def num($lo;$hi): if type == "number" and . >= $lo and . <= $hi then . else null end;
def int($lo;$hi): num($lo;$hi) | if . != null and floor == . then . else null end;
def states: enum(["started","stopped","starting","error","unknown"]);
def mode: enum(["auto","manual"]);
def token_empty: if type == "string" then . == "" else null end;
def counts_null: {agent_start:null,identity_reuse:null,tunnel_up:null,tunnel_down:null,wrapper_error:null};
def log_result($status): {status:$status,window:"unknown",agent_version:null,counts:counts_null};
def stamp:
  try (capture("^(?<ymd>[0-9]{4}-[0-9]{2}-[0-9]{2})[ T](?<hms>[0-9]{2}:[0-9]{2}:[0-9]{2})(?:Z| UTC) (?<msg>.*)$") // null)
  catch null
  | if . == null then null else
      (.ymd + "T" + .hms + "Z") as $iso
      | (try ($iso | fromdateiso8601) catch null) as $epoch
      | if $epoch == null or ($epoch | todateiso8601) != $iso then null
        else {epoch:$epoch,msg:.msg} end
    end;
# Keep only an event code plus a version when the start line is recognized.
def wrapper_error:
  . as $m
  | (["[ERROR] Home Assistant options are unavailable.",
      "[ERROR] Invalid persistent directory.",
      "[ERROR] Invalid identity path.",
      "[ERROR] Saved identity is inaccessible; no new enrollment attempted.",
      "[ERROR] Invalid connector name. Use up to 80 characters without control characters.",
      "[ERROR] Invalid token or official enrollment URL format.",
      "[ERROR] Invalid SSH target. Use host[:port] or [IPv6]:port.",
      "[ERROR] Manual mode requires an SSH target.",
      "[ERROR] Enter the configured SSH login username. Token not used.",
      "[ERROR] SSH preflight passed. Enrollment requires a token or official install URL."]
     | index($m)) != null
     or ($m | startswith("[ERROR] No SSH handshake at ") and endswith(". Check the SSH app, port and network. Token not used."));
def event:
  .msg as $m
  | if $m == "tunnel up" then {kind:"tunnel_up",version:null}
    elif $m == "tunnel down" then {kind:"tunnel_down",version:null}
    elif $m == "[OK] Reusing enrolled identity (no token)." then {kind:"identity_reuse",version:null}
    elif ($m | wrapper_error) then {kind:"wrapper_error",version:null}
    elif ($m | test("^termalin-agent (0|[1-9][0-9]{0,3})\\.(0|[1-9][0-9]{0,3})(\\.(0|[1-9][0-9]{0,3}))? started( |$)")) then
      {kind:"agent_start",version:($m | capture("^termalin-agent (?<v>[0-9.]+) started").v | ver)}
    else {kind:null,version:null} end;
def log_summary($since;$until):
  obj as $l
  | if $l.result == "not_checked" then log_result("not_checked")
    elif $l.result != "ok" then log_result("error")
    elif ($l.data | type) != "array" then log_result("error")
    elif ($l.data | length) > 1024 then log_result("error")
    elif any($l.data[]; if type == "string" then length > 2048 or test("[\\r\\n]") else true end) then log_result("error")
    elif $since == null or $until == null or $since >= $until then log_result("error")
    elif ($l.data | length) == 0 then log_result("empty")
    else
      [$l.data[] | stamp | select(. != null and .epoch >= $since and .epoch <= $until) | event] as $e
      | if ($e | length) == 0 then log_result("available")
        else ([$e[] | select(.kind=="agent_start") | .version | select(. != null)] | unique) as $versions
          | {status:"available",window:"partial",
             agent_version:(if ($versions|length)==1 then $versions[0] else null end),
             counts:({agent_start:0,identity_reuse:0,tunnel_up:0,tunnel_down:0,wrapper_error:0}
               | reduce $e[] as $x (. ; if $x.kind != null then .[$x.kind] += 1 else . end))}
        end
    end;
# Slurp exactly one envelope; no output for malformed or multiple inputs.
if length != 1 or (.[0] | type) != "object" or .[0].schema != 1 then error("INVALID_ENVELOPE") else .[0] end
| . as $root
| ($root.ha_info | datum) as $ha
| ($root.host_info | datum) as $host
| ($root.connector | datum) as $app
| ($root.ssh | datum) as $ssh
| ($root.stats | datum) as $stats
| {schema:1,
   host:{arch:($ha.arch | enum(["amd64","aarch64"])),
         hassos:($ha.hassos|ver),homeassistant:($ha.homeassistant|ver),
         supervisor:($ha.supervisor|ver),
         state:($ha.state|enum(["running","starting","stopped","error","unknown"])),
         boot_timestamp:($host.boot_timestamp|int(1;9007199254740991))},
   connector:{version:($app.version|ver),state:($app.state|states),boot:($app.boot|mode),
              protected:($app.protected|bool),rating:($app.rating|int(0;8)),
              watchdog:($app.watchdog|bool),enabled:($app.options|obj|.enabled|bool),
              token_empty:(if ($root.connector|obj|.token_semantics) == "exact" then ($app.options|obj|.token|token_empty) else null end),auto_update:($app.auto_update|bool)},
   ssh:{version:($ssh.version|ver),state:($ssh.state|states),boot:($ssh.boot|mode),
        protected:($ssh.protected|bool)},
   stats:{cpu_percent:($stats.cpu_percent|num(0;10000)),memory_usage:($stats.memory_usage|int(0;9007199254740991))},
   logs:($root.logs | log_summary(($root.since_epoch|int(0;4102444800));($root.until_epoch|int(0;4102444800))))}

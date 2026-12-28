# HAOS-024-OBS-005 — bounded offline collector rehearsal

**Laboratory only / Solo laboratorio.** This phase exercises the complete *local* collector pipeline with an intentionally fake HA CLI and real local jq. No Termalin tools, Home Assistant CLI on HAOS, SSH, server, credentials, actual authorization, job, timer, app/wrapper change or release. The fixture labels are not candidate shell commands. Python on the real HAOS installation is neither assumed nor required by this rehearsal.

## Reproduce

From this directory (Linux, Python 3.10+ and local jq):

```sh
python3 -m unittest -v test_observer test_sim_adapter test_bounded_adapter test_integration_contract test_collector_lab
```

Validated on Linux AMD64, Python 3.12.16 and jq 1.7: **161/161 tests, 117 regression + 44 new**, broken down into 12 direct process/pipe tests, 25 collector tests and 7 reviewed integration tests. A full synthetic campaign used 48/48 PASS slots plus baseline and extra (50 records), each with six separate fake CLI child processes and one local jq projection. UTC clock and approvals are injected fixtures: no 48-hour wall clock run, live metrics or physical ARM64 testing. The synthetic window is reused in the campaign; no unique log-event or availability inference.

## Fixed collector pipeline

1. A manual-only synthetic preflight binds six non-executable fixture labels, target UUID, login context, owner note, policy and exact allowlist. It must pass before starting any child. Denial means **no attempt/sample**, not UNREACHABLE.
2. Six independent local fake CLI calls simulate system info, host info, connector info, SSH info, stats and logs. Fixed executable is the sibling Python fixture, with fixed section and allowlisted mode. No arbitrary command/executable/target arguments, no shell, inherited environment secrets, live HA binary, key or remote invocation. The fake CLI deliberately emits synthetic private canaries. Its result/data shape is hypothetical, not a confirmed HA API.
3. Each read is separately bounded; require exit 0 and valid frame. JSON source accepts one strict UTF-8 object with no duplicate keys or nonfinite numbers and result=ok/data object. Failed source, nonzero exit, malformed source, overflow and local per-read timeout discard that section, even if stdout resembles a successful response. Other sections can finish within the remaining budget. Integer boot marker, rating and memory are checked as exact Python ints before jq (not booleans or rounded floats); no coercion of zero/false. A token-empty boolean is computed only for the trusted exact **fixture mode**, never from an unverified marker in stdout; unknown/masked/missing -> null, nonempty exact -> false. Live semantics still unverified.
4. Logs are LF-terminated complete lines, strict UTF-8, max 1024 lines and 2048 characters/line. Empty is distinct from error; unterminated final line, embedded CR/NUL, bad encoding or limit exceedance discards the log section. Existing jq projection accepts only known timestamped events in its supplied partial UTC window; no raw lines, no full-window or live tunnel claim, no de-duplication, no generic wrapper ERROR attribution. Repeated matching lines are counted as lines, not unique events.
5. Compose the in-memory envelope and send it through a nonblocking stdin pipe to fixed local jq (`server_projection.jq`). Require successful exit and strict complete projected object; validate exact schema and cap again before passing it on. jq nonzero, failure to start or invalid/oversized projection returns no frame. No raw-data fallback. The mock reply is explicitly not real Termalin connectivity; the existing assembler and journal derive PASS, FAIL, PARTIAL from the synthetic data.
6. Recheck manual fixture review at completion. Expired freshness or changed policy/note/binding invalidates the sample (no journal ingestion). This checks supplied in-memory metadata and clock, not a fresh remote inventory, so real preflight/dispatch races remain unresolved. The fixture caller must obtain collection result before supplying an attempted sample to the journal; a denied gate is not routed through the scheduler as a fabricated error. The fixture runner is not an unattended scheduler. Real orchestrator must also avoid issuing a collection for already committed slots.

## Limits and failure semantics

| Limit | Laboratory default / cap |
| --- | --- |
| Per fake CLI read | 1 s monotonic budget |
| Entire collector | 5 s monotonic budget |
| Configurable budgets | 0.05–15 s each |
| Raw JSON stdout per section | 32 KiB, streaming |
| Raw log stdout | 64 KiB, streaming |
| Composed envelope | 256 KiB, checked before jq |
| Projected stdout | 16 KiB, streaming and exact-schema check |
| Poll interval / cleanup wait | 25 ms / up to 0.5 s per owned child |

The runner handles stdin and stdout with selectors, including blocked input, broken pipe, overflow and child stdout EOF before exit. stderr is sent to DEVNULL, not captured, printed or stored. Child stdout is transient, discarded on any unsuccessful invocation, and excluded from runner repr. Only the directly owned fake CLI/jq process is killed/reaped; verified real reaping in fault cases, while uncertainty was simulated **after** real reap and blocks subsequent collection on that instance. Cancellation, global timeout, cleanup uncertainty and projection failure discard the entire frame; no stale metrics. Per-read timeout remains a failed section if the total budget permits further work. Local process deadlines/cancellation are not proof of network outage or remote command termination. No network/process-tree sandbox, kernel-stall guarantee or hard RSS bound: process creation, synchronous JSON encode/decode, scheduling and bounded cleanup may exceed a nominal deadline. Source buffers and raw composed envelopes stay in memory; no claim of secure erasure. The trusted local jq path is resolved from the lab PATH; production binary provenance has not been validated.

The projected frame includes a private boot marker needed for comparison, and assembled fixture sample also includes private inventory inputs; they must not be exposed as public evidence. The existing journal only retains comparison enums, with HMAC reference and key local. Tests search exported synthetic journal/summary and projected frame for canaries, identifiers, private values and raw configuration/log fields. This is not a guarantee against a malicious authorized source encoding information in permitted fields or against malicious local binaries. Real server-side filtering must be enforced before tool output crosses the target boundary. No raw CLI output or secret may be printed in a future live collector. A live response unexpectedly containing private data must be treated as a security incident; stop, do not persist or retry.

## Pilot readiness: proposed next step, not authorized

| Gate | State after OBS-005 |
| --- | --- |
| Offline fixed collector, local subprocess and pipe / frame fault injection | PASS |
| Synthetic manual policy gate before collection and post-collection review | PASS |
| Mock journal integration and 48 injected slots | PASS |
| A-01 owner-specific manual read-only preflight authorization | Pending |
| A-02 fresh real discovery, identity, login, owner note and policy review | Pending |
| A-03 actual CLI capability/shape, safe exact command and target-side caps | Pending |
| A-04 authorized single real sample, no raw response | Pending |
| A-05/06 real private reference/key custody and supervised trial | Pending |
| A-07/08 48-hour real pilot and closure | Pending |

Recommended OBS-006: prepare and request separate permission for a narrowly scoped **single discovery/preflight**, initially only `hosts_list` to confirm the privately pinned connector and policy; do not execute any SSH command unless its exact read-only scope is separately reviewed and approved. If policy, owner notes, login, capabilities or target identity prohibit reads or are uncertain, stop, no workarounds. Future verified collector must use real target CLI/transport contract, no synthetic approval, no test key, no unfiltered output, and verify remote cancellation and bounds independently. No production modification, restart, permission change, token use, installation, new enrollment, timer, other server, app upgrade or release is implied. Existing 0.2.3 live stability evidence and the public app remain unchanged.

## Español

Colector offline completo con seis procesos CLI ficticios y jq local, límites de tiempo/salida por lectura y global, tuberías no bloqueantes, errores tipificados y descarte de salida parcial. La prueba de 48 franjas es sintética con reloj inyectado; no son 48 horas reales. No se conectó con HAOS/Termalin. El preflight previo y posterior usa aprobación exclusivamente ficticia; quedan pendientes autorización real, CLI/API real, filtrado remoto, custodia, cancelación, piloto y ARM64 físico. La publicación del resumen sintético de esta fase se mantiene en esta guía experimental y README de laboratorio; TESTING.md histórico no se reescribe sin autorización específica para esa rama.

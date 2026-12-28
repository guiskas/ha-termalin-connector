# Validation status — 2026-12-28

## 0.2.3 — branding and documentation

The release retains the 0.2.2 enrollment and connection behavior and agent 0.2.13. The approved artwork is exported to transparent 128 × 128 and 250 × 100 PNG assets. CI validates artwork dimensions and continues the native AMD64/ARM64 checks. Physical AMD64 HAOS validation (26 December 2026): **PASS** for the already installed public 0.2.3 app on HAOS 18.4, Core 2026.12.3, Supervisor 2026.12.4, agent 0.2.13 and Advanced SSH & Web Terminal 24.2.1. Native CI also passed [AMD64 and ARM64](https://github.com/guiskas/ha-termalin-connector/actions/runs/51986953974).

| Check | Result |
| --- | --- |
| App 0.2.3 started, same existing cloud name and identity, token empty | PASS |
| Live SSH/MCP commands, Supervisor read access | PASS — exit code 0 |
| Full HAOS reboot authorized by owner; host boot timestamp changed | PASS |
| Automatic start of Connector and SSH app, both protected | PASS |
| Reconnection under same identity and name, no manual start or re-enrollment | PASS |
| Watchdog enabled, automatic updates disabled, security rating 7/8 | Observed |
| HAOS state returned to running | PASS |

Observed on 26 December: 68 seconds from successful reboot request to agent reconnect, approximately 55 seconds from the first observed offline state to reconnect (sampling-based, not precise downtime). Startup logs showed `Reusing enrolled identity (no token)`, UID 10001 and `tunnel up`. Existing SSH configuration was reused; fresh enrollment and fresh SSH discovery were not repeated. The new artwork's appearance in the physical HA UI was not visually verified.

### HAOS-023-STABILITY-001 — 48-hour observation (closed 2026-12-28)

**Final observed control: PASS; overall evidence: partial.** Observation window: 26 December 2026 20:22 to 28 December 2026 20:22 CET. There were 48 scheduled hourly read-only checks, from 26 December 21:22 to 28 December 20:22. The final control actually sampled at 20:28:00 CET and completed at 20:28:34 CET. The schedule finished.

| Evidence | Result |
| --- | --- |
| Hourly execution records available for review | 25/48 (52.08%), all recorded completed, 27 December 20:22 to 28 December 20:22 CET; earlier 23 records not returned |
| Individual full technical result available for direct review | Final control only: 1/48 (2.08%); successful SSH read, exit code 0 |
| Summary of all controls | Closing report reports 48/48 operational successes, no confirmed outages or unexpected HAOS reboots; not independently auditable from the limited history |
| Selected numerical observations | Eight hourly RAM points reported in the closing summary (checks 5, 10, 23, 30, 35, 40, 45, 48); not complete individual technical records |
| Baseline and extra initial sample (not hourly checks) | 26 December 20:21:49 and 20:25:16 CET, CPU 0% each; RAM 7,401,472 and 7,155,712 bytes (7.06 and 6.82 MiB) |
| Host and connector at final control | HAOS 18.4/Core 2026.12.3/Supervisor 2026.12.4, AMD64, running; Connector 0.2.3 started, enabled, auto boot, watchdog and protection enabled, rating 7/8; token empty (boolean only), automatic updates disabled |
| Identity and host boot marker | Same name, identity and boot timestamp as baseline at final control |
| SSH app | 24.2.1 started, automatic boot, protection enabled |
| Final resources | CPU 0%, RAM 3,059,712 bytes (2.92 MiB) |
| Reported observed maxima | CPU 0.09%; RAM 7,421,952 bytes (7.08 MiB), from closing summary, not independently recomputed across all 48 samples |
| Logs and errors | Initial retained logs showed one agent start, identity reuse and tunnel up, zero tunnel downs or wrapper errors. Closing report says logs available at 3/48 hourly checks, empty from check 4 onward. Final log query returned no lines; agent version, tunnel-event counts and wrapper errors over the full interval cannot be reconfirmed. |

The initial extra observation is not one of the 48 scheduled checks. A completed execution record does not establish a successful technical check. The final live SSH session confirms connectivity at that moment; the unchanged endpoint identity and boot marker are consistent with persistence, but hourly polling and incomplete logs cannot exclude brief outages, connector restarts or errors between samples. No inaccessible checks are reported in the closing summary; their absence cannot be independently established for all 48 checks. No continuous-availability, uptime-percentage or full security-audit claim is made. The final test is operationally successful at the observed endpoint, with incomplete historical evidence for the full interval. No private identifiers, network addresses, credentials or raw logs are published.

Physical ARM64 HAOS, fresh real enrollment with the customizable name and visual confirmation of the installed artwork remain pending.

### HAOS-023-STABILITY-002 — documentation closure and observability plan (2026-12-28)

**Documentation complete; implementation and new tests pending.** Reviewed the current 0.2.3 wrapper, configuration and CI against the limited 48-hour evidence above. The published version remains 0.2.3 experimental. The [bilingual observability plan](wiki/Observability.md) defines a proposed external read-only observer, bounded private evidence retention, explicit unknown/failure handling, and seven acceptance tests (OBS-001–007). A possible 0.2.4 wrapper change is a later, conditional design; it does not assert live tunnel state. No HAOS change, new test run, release or continuous-availability claim is made in this phase.

### HAOS-024-OBS-001 — offline observer prototype (laboratory branch)

**PASS in synthetic Linux x86_64 laboratory, 25/25 unit tests and separate CLI smoke.** Python 3.12.16; standard library only. Source and reproducible commands: [lab/observer](lab/observer/README.md). No connection to HAOS or Termalin; no real scheduler, remote adapter, service installation, wrapper change, release or continuous-availability claim.

| Acceptance group | Result |
| --- | --- |
| OBS-001 — scheduled slots, baseline/extra, retries | PASS (4 tests): 48/48 synthetic slots plus two separate initial records; first attempt retained, future/late rejected, baseline required for full pass |
| OBS-002 — technical outcomes | PASS (4): PASS/FAIL/UNREACHABLE/PARTIAL/MISSING, command vs connection timeout, complete/partial metrics, separate log error |
| OBS-003 — format and privacy | PASS (4): allowlist, invalid/unknown values, duplicate keys/nonfinite JSON, CLI errors and oversized input |
| OBS-004 — journal durability and bounded retention | PASS (11): mode and restart, age/count/size pruning, concurrent writers, mocked ENOSPC and post-replace fsync error, temporary recovery, corruption/clock rollback and symlink protection |
| OBS-005 — log availability and overlapping windows | PASS (2): empty/error/not_checked null event counts, no global event aggregation, out-of-order samples |
| OBS-006 — wrapper regression | Not exercised here; wrapper unchanged |
| OBS-007 — authorized physical pilot | Pending; no live deployment |

CLI smoke exercised init, ingest baseline, ingest slot, duplicate, summary and export. The 48-slot isolated synthetic success case retained 50 records (48 slots + 2 initial); a separate mixed case retained 7/48, with 1 PASS, 1 FAIL, 2 UNREACHABLE, 3 PARTIAL and 41 MISSING. Neither is a real 48-hour observation. Simulated disk errors are not physical power-loss testing.

Design decisions: strict within-hour timestamps, first recorded attempt preserved, fixed 0.2.3 AMD64 reference profile, optional agent version, null unknown counts, private journal 0700/0600 with lock/atomic replace and bounded committed bytes. Retention pruning happens on access; no idle background expiry without a future authorized scheduler. The journal trusts typed values and private-baseline comparisons from its future adapter; it has no actual remote transport and does not infer a live tunnel. No publication to main or app version change in this phase.

### HAOS-024-OBS-002 — simulated adapter and slot scheduler (2026-12-28)

**PASS in offline laboratory only: 53/53 unit tests (25 journal regression + 28 new).** Linux AMD64, Python 3.12.16; standard library only. Derived branch `lab/haos-024-obs-002` (not merged into main). No live HAOS, Termalin, SSH, credentials, background scheduler, deployment, release or add-on/wrapper changes. No physical ARM64 run.

| New test group | Result |
| --- | --- |
| Typed simulated adapter (including inaccessible, incomplete, hostile or inconsistent input) | 10/10 PASS |
| Private reference authentication, persistence and comparison | 11/11 PASS |
| Explicit UTC slot scheduler, concurrency and recovery | 7/7 PASS |
| OBS-001 regression | 25/25 PASS |

The synthetic full campaign records 48/48 hourly PASS slots plus baseline and extra (50 records). In a separate synthetic recovery scenario: first slot UNREACHABLE, duplicate skipped; jump to slot 4 PASS, two MISSING and 44 future slots. The clock is injected, not a 48-hour wall-clock run. Storage failure tests simulate errors, not physical disk or power failures.

The adapter consumes typed fixtures, not a wire protocol. Identity, name and boot marker are compared against an explicitly pinned baseline with separate authenticated HMAC-SHA256 tags, using a caller-supplied 32-byte key (synthetic in tests). Raw references, key and tags are not exported. The private file is permission-restricted; missing, altered or wrong-key reference fails closed. It does not authenticate a remote host. Key custody and an authenticating live adapter remain future work.

Manual ticks only evaluate the current open UTC slot, without backfill or replacement of a committed failure. Scheduler lock serializes cooperating instances; late or clock-regressed observations are discarded. Typed timeout errors are simulated: no enforced timeout, transport, OS-level scheduling or continuous monitoring. No proof of availability or reconstruction of the earlier 0.2.3 observation is claimed. See [simulation and limits](lab/observer/SIMULATION.md).

### HAOS-024-OBS-003 — bounded local fixture integration (2026-12-28)

**PASS in offline laboratory: 78/78 unit tests (53 regression + 25 new).** Linux AMD64, Python 3.12.16; standard library only. Derived branch `lab/haos-024-obs-003`, not merged into main. No access to HAOS, Termalin, SSH or other servers; no real key, timer, service, app/wrapper change or release.

| Group | Result |
| --- | --- |
| Strict frame and typed field projection | 5/5 PASS |
| Local worker timeout, cancellation, output cap, errors and cleanup | 14/14 PASS |
| Scheduler/journal end-to-end integration | 6/6 PASS |
| OBS-001 and OBS-002 regression | 53/53 PASS |

Fixed local fixture worker, no arbitrary command/shell or inherited environment, one UTF-8 JSON object at most 64 KiB, duplicate/nonfinite/malformed input rejected. Actual local child deadline, cancel, and reap tested; nonzero worker exit and failed/invalid transport discard successful-looking stale values. Cancellation and local deadline map to PARTIAL, not a confirmed outage. The v1 journal does not store detailed local reason codes. Timeout bounds the worker read/wait loop with up to 0.5 s cleanup wait; not the entire scheduler, OS spawn or kernel stalls. Fixed worker never forks and is not a sandbox or remote cancellation mechanism. Cleanup uncertainty was fault-injected after actual reap.

Full synthetic campaign: 48/48 PASS, 50 records including baseline/extra, real local child executions with an injected UTC clock (not 48 real hours). Mixed scenario: 7/8 due slots retained, 2 PASS, 1 FAIL (synthetic identity change), 1 UNREACHABLE, 3 PARTIAL, 1 MISSING, 40 future. Separate five-run local timings: 150 ms deadline elapsed 153/153/153 ms min/median/max; cancellation 100 ms after spawn elapsed 104/110/123 ms from start. Small local samples only, not a hard bound or HAOS latency.

Key custody and service-manager scheduling are **proposals only**; live authorization, authenticating target and server-side filtering, real cancellation, physical ARM64 and pilot pending. No new evidence of the prior real 0.2.3 observation. See [robustness, reproduction and limits](lab/observer/ROBUSTNESS.md).

### HAOS-024-OBS-004 — candidate target projection and manual integration gate (2026-12-28)

**PASS in offline laboratory: 117/117 unit tests (78 regression + 39 new).** Linux AMD64, Python 3.12.16 and jq 1.7. No live Termalin/SSH/HAOS calls, deployment, app or wrapper change, or release.

| Group | Result |
| --- | --- |
| Local jq projection, log-window and frame validation | 19/19 PASS |
| Synthetic manual preflight policy/review gate | 14/14 PASS |
| Mock reply and journal integration | 6/6 PASS |
| OBS-001 through OBS-003 regression | 78/78 PASS |

The local filter used synthetic data only. It returns a token-empty boolean only for a verified exact string; unknown or masked semantics return null. Recognized timestamped log lines are counted only within a partial window, not as unique events or continuous availability. The preflight blocks unauthorized, stale or ambiguous targets and changed policy/review. Synthetic 48/48 slots passed (50 records including baseline and extra), with an injected clock and fixture-only approvals, not a 48-hour wall-clock run. No physical ARM64 testing. The real collector, verified target API/CLI, server-side bounds, actual authorization, remote cancellation and real pilot remain pending.

See [integration contract and acceptance checklist](lab/observer/INTEGRATION.md).

## 0.2.2 — connector display name

The native CI suite checks the default name HAOS, explicitly configured and empty names, a custom Unicode name with spaces, invalid controls and length, and unchanged persisted identity even when a different enrollment name is configured. Name changes are supplied only during first enrollment via TERMALIN_NAME; no automatic renaming or cloud re-enrollment is attempted. [CI run](https://github.com/guiskas/ha-termalin-connector/actions/runs/51875263857): both AMD64 and ARM64 native jobs passed, with 59 passing check messages each. The in-place update was validated on physical HAOS AMD64; fresh cloud registration with 0.2.2 remains pending.

Existing connector rename (real HAOS AMD64, 0.2.1): PASS. Changed only the display name in the Termalin account's Connector settings; the server remained online with the same identifier, unchanged access policy and empty token. A fresh MCP command succeeded; no new enrollment or restart was needed. Private display names and identifiers are omitted.

## 0.2.2 — real HAOS AMD64 in-place update (2026-12-26)

Environment: HAOS 18.4, Core 2026.12.3, Supervisor 2026.12.4, physical AMD64 (generic-x86-64), Termalin Agent 0.2.13. Public GitHub repository app, updated from the already enrolled 0.2.1 installation.

| Check | Result |
| --- | --- |
| Installed version 0.2.2, app started and enabled | PASS |
| Existing custom Termalin display name preserved | PASS |
| Same connector identifier as before update | PASS |
| Enrollment token remains empty | PASS |
| Existing identity reused; no re-enrollment | PASS |
| Outbound tunnel online after update | PASS |
| Live SSH/MCP session and Supervisor read access | PASS — exit code 0 |
| Start-on-boot setting preserved (auto) | PASS |
| SSH app started, auto boot, protection enabled | PASS |
| Connector protection enabled and security rating 7/8 | PASS |
| Watchdog enabled; automatic app updates disabled | Observed configuration |
| Full HAOS reboot specifically on 0.2.2 | PASS — autonomous reconnection under same name and identity, token empty, live MCP commands work |
| Fresh enrollment using default HAOS or custom name on real HAOS 0.2.2 | Pending |
| Physical HAOS ARM64 and 48-hour stability test | Pending |

The configured first-enrollment name was HAOS while the existing custom cloud display name remained unchanged. Startup logs confirmed `Reusing enrolled identity (no token)` and `tunnel up`. A fresh live session ran read-only SSH/MCP diagnostics successfully. No credentials, permissions or app settings were changed during verification. The watchdog was observed enabled, unlike the historical 0.2.1 test. Automatic-start configuration retention was verified during the update. A subsequent full host reboot changed the boot timestamp; the connector went offline and returned online without manual startup after 49 seconds of observed disconnection. The same custom name and identifier were retained, token remained empty, the SSH app started automatically, protection remained enabled, and a fresh SSH/MCP command returned exit code 0. Logs confirmed `Reusing enrolled identity (no token)` and `tunnel up`. Private network information, names and identifiers are omitted.

## 0.2.1 — real HAOS AMD64 validation (2026-12-26)

Environment: physical HAOS AMD64 (`generic-x86-64`), HAOS 18.4, Core 2026.12.3, Supervisor 2026.12.4, Advanced SSH & Web Terminal 24.2.1, Termalin Agent 0.2.13. Public repository installation, not the local prototype. Network addresses, identity values, tokens, CA lines and private logs are deliberately omitted.

| Check | Result |
| --- | --- |
| Install public app from GitHub | PASS |
| Automatic discovery of running SSH app and configured port | PASS |
| Real SSH host-key handshake | PASS |
| Missing token rejected before enrollment | PASS |
| Registration with Termalin and outbound tunnel | PASS |
| SSH authentication and real MCP commands / Supervisor read access | PASS |
| Token cleared and app restarted; same connector identity returns | PASS |
| Protection enabled; security rating 7/8 | PASS |
| Supervisor start-on-boot setting | PASS — explicitly set to auto; manual remains the packaged default |
| Full HAOS reboot and autonomous reconnection (no manual app start) | PASS — same identity, token empty, SSH/MCP commands work |
| Physical HAOS ARM64 installation, enrollment, reconnect | Pending compatible test device |

The opt-in boot setting was changed from manual to auto with explicit authorization; the SSH app already had automatic startup enabled. A full host reboot was issued and the host boot timestamp changed. The connector went offline and then returned online under the same identity without a manual start. A fresh MCP session confirmed auto boot, started state, protection enabled, rating 7/8, enabled=true and empty token; startup logs showed `Reusing enrolled identity (no token)` and `tunnel up`. The SSH server app also started. Watchdog remained disabled; no credentials or other server settings were changed.

The public app is experimental; these results cover the tested installation only. No HAOS ARM64 hardware or alternative SSH-app configuration was exercised on real HAOS.

## 0.2.1 — native CI (2026-12-26)

The native AMD64 and ARM64 workflow includes synthetic Supervisor responses (both supported SSH apps, alternate port, stopped/missing/disabled apps, ambiguous selection and missing gateway), manual target validation, credential isolation and guard tests. A separate disposable fixture image starts a real OpenSSH server on loopback with networking disabled, verifying the actual host-key exchange and rejection after shutdown. The production image does not include that server. [Corrected CI run](https://github.com/guiskas/ha-termalin-connector/actions/runs/51860528785), commit `45ac0e1160151d471d4e216ccb41a2265b691cc4`: PASS on native AMD64 and ARM64, 47 passing check messages each, image architecture and official agent version verified. The [first run](https://github.com/guiskas/ha-termalin-connector/actions/runs/51860436125) failed because the Alpine package name was incorrect; `openssh-client-common` fixed the build. Real HAOS discovery and cloud enrollment are validated separately above, not by the synthetic fixtures.

## Historical 0.1.2 / 0.2.0 validation — 2026-12-25

Test environment: HAOS 18.4, Core 2026.12.3, Supervisor 2026.12.4, AMD64. No private network values, connector IDs, real tokens or identity data are included. Upstream image index was fetched from GHCR and both platform-specific manifests were checked: Linux AMD64 and Linux ARM64, agent 0.2.13, UID/GID 10001, container mode enabled.

| Check | 0.1.2 private prototype (AMD64) | 0.2.0 candidate (AMD64) |
| --- | --- | --- |
| Supervisor local app discovery and installation | PASS | PASS |
| Official AMD64 binary execution | PASS | PASS (agent version printed in offline enrollment guard) |
| Non-root agent and dedicated data directory | PASS | PASS (offline CI with synthetic identity) |
| Data persistence across restarts and update | PASS | Pending |
| DNS, HTTPS, SSH connectivity | PASS | Pending live enabled run |
| Enrollment, tunnel, certificate authentication and MCP diagnostics | PASS | Pending |
| Shell syntax and synthetic token normalization (3 acceptance, 7 rejection) | PASS (prototype suite) | PASS |
| Build and start with enabled=false, no token | PASS | PASS |
| Missing token rejected; invalid synthetic URL rejected | Not tested | PASS |
| Reconnect registered identity with token cleared | PASS | PASS in offline mock CI; real enrollment pending |
| Start on boot setting | Configured and verified after app restart; full HAOS reboot not tested | Available, manual default |
| GHCR upstream ARM64 manifest and container metadata | N/A | PASS |
| ARM64 Docker build and real binary execution | N/A | PASS, native ARM64 GitHub Actions runner |
| HAOS ARM64 installation, enrollment, reconnect | N/A | Pending compatible test device |
| GitHub Actions | Not run | PASS on both native runners |
| Public source repository | N/A | Published (experimental; no stable release tag) |

The candidate was installed as a distinct local app. With no registration token and with its connector disabled, startup logged `Connector disabled`. It also correctly rejected a missing token and an invalid synthetic URL; Supervisor marked the intentionally failed run `error`, then recovered after restoring disabled defaults and starting again. At that point in testing, the local candidate was stopped with its token empty and the private enrolled connector was not replaced. Do not equate these offline guards with real enrollment of the public candidate or ARM64 hardware testing.

## Native CI — 2026-12-25

- [Run 1](https://github.com/guiskas/ha-termalin-connector/actions/runs/51854322785): both builds, architecture checks and real binary checks passed. The mock identity test failed because `su-exec` resets `HOME` for the numeric UID. No real credentials were used.
- [Run 2](https://github.com/guiskas/ha-termalin-connector/actions/runs/51854500427), commit `fb76bd977428794ad00a219946d8f4c30538607e`: PASS on native AMD64 and ARM64 after explicitly restoring `HOME` and `XDG_CONFIG_HOME` after privilege reduction. Both jobs emitted 17 passing shell/guard checks, verified the architecture, ran official agent version 0.2.13, and verified synthetic identity reuse and failure on inaccessible state with networking disabled. Cloud enrollment of 0.2.0 and physical HAOS ARM64 were not tested in this run.

# Validation status — 2026-12-26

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

### HAOS-023-STABILITY-001 — 48-hour observation

**In progress; no final result yet.** Started after HAOS returned to running on 26 December 2026 at 20:22 CET; 48 hourly read-only checks scheduled, final check 28 December at 20:22 CET. Baseline: CPU 0%, memory 7.06 MiB. Additional initial observation at 20:25 CET: CPU 0%, memory 6.82 MiB, same boot marker/name/identity, one agent start/identity reuse/tunnel up, no tunnel down or wrapper errors in the retained post-reboot logs. This extra observation is not one of the 48 scheduled checks. The final report will give actual valid sample count, observed incidents and limitations; hourly sampling cannot demonstrate continuous availability. No private identifiers, network addresses, credentials or raw logs are published.

Physical ARM64 HAOS, fresh real enrollment with the customizable name, visual confirmation of the installed artwork and final stability assessment remain pending.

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

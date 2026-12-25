# Validation status — 2026-12-25

## 0.2.1 validation

The native AMD64 and ARM64 workflow includes synthetic Supervisor responses (both supported SSH apps, alternate port, stopped/missing/disabled apps, ambiguous selection and missing gateway), manual target validation, credential isolation and guard tests. A separate disposable fixture image starts a real OpenSSH server on loopback with networking disabled, verifying the actual host-key exchange and rejection after shutdown. The production image does not include that server. See the [CI workflow](https://github.com/guiskas/ha-termalin-connector/actions/workflows/ci.yml) for results. Real HAOS Supervisor discovery, cloud enrollment and real HAOS ARM64 are not covered by the synthetic fixtures.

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

The candidate was installed as a distinct local app. With no registration token and with its connector disabled, startup logged `Connector disabled`. It also correctly rejected a missing token and an invalid synthetic URL; Supervisor marked the intentionally failed run `error`, then recovered after restoring disabled defaults and starting again. The candidate is stopped with its token empty. The private enrolled connector remains operational and was not replaced. Do not equate these offline guards with real enrollment of the public candidate or ARM64 hardware testing.

## Native CI — 2026-12-25

- [Run 1](https://github.com/guiskas/ha-termalin-connector/actions/runs/51854322785): both builds, architecture checks and real binary checks passed. The mock identity test failed because `su-exec` resets `HOME` for the numeric UID. No real credentials were used.
- [Run 2](https://github.com/guiskas/ha-termalin-connector/actions/runs/51854500427), commit `fb76bd977428794ad00a219946d8f4c30538607e`: PASS on native AMD64 and ARM64 after explicitly restoring `HOME` and `XDG_CONFIG_HOME` after privilege reduction. Both jobs emitted 17 passing shell/guard checks, verified the architecture, ran official agent version 0.2.13, and verified synthetic identity reuse and failure on inaccessible state with networking disabled. Cloud enrollment and physical HAOS ARM64 have not been tested.

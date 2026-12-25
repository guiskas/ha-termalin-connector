# Validation status — 2026-12-25

Test environment: HAOS 18.4, Core 2026.12.3, Supervisor 2026.12.4, AMD64. No private network values, connector IDs, real tokens or identity data are included. Upstream image index was fetched from GHCR and both platform-specific manifests were checked: Linux AMD64 and Linux ARM64, agent 0.2.13, UID/GID 10001, container mode enabled.

| Check | 0.1.2 private prototype (AMD64) | 0.2.0 candidate (AMD64) |
| --- | --- | --- |
| Supervisor local app discovery and installation | PASS | PASS |
| Official AMD64 binary execution | PASS | PASS (agent version printed in offline enrollment guard) |
| Non-root agent and dedicated data directory | PASS | Wrapper implemented, runtime check pending |
| Data persistence across restarts and update | PASS | Pending |
| DNS, HTTPS, SSH connectivity | PASS | Pending live enabled run |
| Enrollment, tunnel, certificate authentication and MCP diagnostics | PASS | Pending |
| Shell syntax and synthetic token normalization (3 acceptance, 7 rejection) | PASS (prototype suite) | PASS |
| Build and start with enabled=false, no token | PASS | PASS |
| Missing token rejected; invalid synthetic URL rejected | Not tested | PASS |
| Reconnect registered identity with token cleared | PASS | Pending real enrollment; mock test prepared for CI |
| Start on boot setting | Configured and verified after app restart; full HAOS reboot not tested | Available, manual default |
| GHCR upstream ARM64 manifest and container metadata | N/A | PASS |
| ARM64 Docker build and real binary execution | N/A | Pending native GitHub Actions runner |
| HAOS ARM64 installation, enrollment, reconnect | N/A | Pending compatible test device |
| GitHub Actions | Not run | Native AMD64 + ARM64 workflow prepared, not run |
| Public repository release | N/A | Pending |

The candidate was installed as a distinct local app. With no registration token and with its connector disabled, startup logged `Connector disabled`. It also correctly rejected a missing token and an invalid synthetic URL; Supervisor marked the intentionally failed run `error`, then recovered after restoring disabled defaults and starting again. The candidate is stopped with its token empty. The private enrolled connector remains operational and was not replaced. Do not equate these offline guards with real enrollment of the public candidate or ARM64 hardware testing.

# Changelog

## 0.2.0 — experimental release candidate

- Clean public configuration, disabled by default, no site-specific defaults.
- Accept a raw enrollment token or official enrollment URL.
- Start without exposing the token in command arguments or wrapper logs.
- Reuse existing agent identity without providing a registration token.
- Keep the official agent pinned to version 0.2.13 for AMD64 and ARM64.
- Verify stored identity before starting; do not enroll again if the existing identity is inaccessible.
- Configurable start on boot; disabled by default for new installs.
- Neutral public name and independent creator attribution.
- Documentation, automated shell tests and native multi-architecture build and smoke workflow.

Private prototype 0.1.2 validated HAOS AMD64 execution, persistent data, registration, reconnection without token and MCP. This public release candidate requires separate real HAOS ARM64 testing.

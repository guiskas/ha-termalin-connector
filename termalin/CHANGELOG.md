# Changelog

## 0.2.3 — experimental

- Add the permitted Termalin mascot within a blue house as app icon and horizontal logo.
- Clearly identify the app as unofficial and community-maintained in the store listing; keep the slug, identity and configuration unchanged.
- Link to Termalin’s official website; document artwork restrictions separately from the MIT code license.
- Highlight clearing the enrollment token and explain the pinned upstream agent update process.
- Record the successful full HAOS AMD64 reboot and automatic reconnection in 0.2.2.
- Validate the two PNG assets in CI; retain native AMD64 and ARM64 build and smoke checks.

## 0.2.2 — experimental

- Default to HAOS for new Termalin connector registrations; allow a custom display name.
- Pass the name to the official agent through TERMALIN_NAME only on first enrollment.
- Preserve existing identity and ignore enrollment-only name changes for registered connectors.
- Validate names before enrollment and test default, custom, invalid and persisted-identity cases on AMD64 and ARM64.

## 0.2.1 — experimental

- Detect the official Terminal & SSH and Advanced SSH & Web Terminal apps and their configured ports using the Supervisor default API role.
- Check that the selected SSH app is started and has a network port; reject ambiguous selection and offer manual override.
- Require a successful SSH host-key handshake before first enrollment; no login or token consumption on failure.
- Allow manual host without port (defaults to 22), preserve explicit 0.2.0 targets and reuse saved identities unchanged.
- Keep username manual: Supervisor restricts reading other apps' options to broader privileged roles.
- Never install/start/change another app automatically; strip Supervisor API credentials before launching the agent.
- Add synthetic discovery and connectivity checks to native AMD64/ARM64 CI.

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

# Termalin Connector for Home Assistant

[Español](README.es.md) · [Project wiki / Wiki del proyecto](wiki/README.md)

[![Validate connector app](https://github.com/guiskas/ha-termalin-connector/actions/workflows/ci.yml/badge.svg)](https://github.com/guiskas/ha-termalin-connector/actions/workflows/ci.yml)

An unofficial, community-maintained Home Assistant OS app that runs the official [Termalin](https://termal.in) Connector as a non-root process, using persistent app data. A protected SSH app provides optional terminal/MCP access to Home Assistant; the Connector itself publishes no inbound port.

**Experimental 0.2.3, AMD64 and ARM64 (Home Assistant `aarch64`).** This is an independent community project, not affiliated with or supported by Termalin or Home Assistant. The public 0.2.1 app has passed installation from GitHub, automatic SSH discovery, real cloud enrollment, SSH/MCP commands, and reconnection with the same identity after clearing the token on AMD64 HAOS 18.4. The opt-in start-on-boot setting was also validated with a full HAOS reboot: the same identity reconnected automatically without a token or manual app start. Both native AMD64 and ARM64 CI jobs passed [the 0.2.1 workflow](https://github.com/guiskas/ha-termalin-connector/actions/runs/51860528785) with 47 passing check messages each. Real HAOS ARM64 installation and enrollment remain unverified. See [test status](TESTING.md).

Version 0.2.2 adds a configurable connector display name (default HAOS) for new registrations. An in-place update from 0.2.1 on physical AMD64 HAOS passed: the existing custom display name, connector identity, empty token and automatic startup setting were preserved; the outbound tunnel and live SSH/MCP commands worked after the update. Protection remained enabled. Both [0.2.2 native CI jobs](https://github.com/guiskas/ha-termalin-connector/actions/runs/51875263857) passed with 59 check messages each. A full HAOS reboot was also tested on 0.2.2: the same identity and name reconnected automatically without a token or manual app start (49 seconds observed offline); live SSH/MCP commands succeeded. Fresh cloud registration with 0.2.2 and physical ARM64 HAOS remain pending.

Version 0.2.3 has now been validated on physical AMD64 HAOS: existing name and identity, empty token, protected SSH/MCP access and autonomous reconnection after a full reboot were confirmed. The observed offline interval was approximately 55 seconds. [Native AMD64/ARM64 CI](https://github.com/guiskas/ha-termalin-connector/actions/runs/51986953974) passed. The 48-hour read-only observation closed on 28 December 2026: the final control passed with the same identity and host boot marker, protected SSH and an empty token. The closing summary reports 48/48 successful operational checks, but only 25 execution records and the final full technical result are directly reviewable; historical log coverage is incomplete. This is not a continuous-availability claim. Physical ARM64 HAOS and fresh enrollment remain pending. See [validation details](TESTING.md).

The [observability plan](wiki/Observability.md#english) proposes a private, bounded record of successful, failed and missing checks for future tests (HAOS-023-STABILITY-002). It is documentation only; no new feature or 0.2.4 release is available yet.

## Install

**Important: clear the one-time enrollment token after successful registration, restart the app and confirm that the same identity reconnects.** Keep the token and persistent identity private.

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fguiskas%2Fha-termalin-connector)

1. Home Assistant → Settings → Apps → Install app → menu → Repositories.
2. Add `https://github.com/guiskas/ha-termalin-connector` and find Termalin Connector for Home Assistant.
3. Install and start a supported SSH app with its network port enabled. In the connector, leave the SSH target blank for automatic discovery (0.2.1) or enter an explicit target. Enter the SSH login username and enrollment token, enable and start manually. An SSH handshake is required before enrollment. Follow the [app documentation](termalin/DOCS.md).

For unpublished local testing, copy the `termalin` directory into the local apps folder exposed by the SSH app (commonly `/local_apps` or `/addons`), refresh the app store, then install. Do not replace an already enrolled prototype without planning identity migration. The app builds locally from a pinned, multi-architecture upstream OCI index.

## Connector updates

The agent is pinned to Termalin Connector 0.2.13 via a reviewed multi-architecture image digest. Upstream agent updates are delivered when the community add-on publishes an updated version and you install that app update (or enable Home Assistant's optional automatic app updates). The agent does not independently self-update inside the container.

## Development

Run `sh tests/test_helpers.sh` from the repository root. CI performs shell and token checks, separate native AMD64/ARM64 Docker builds, binary version verification, and offline startup/identity tests with synthetic data. These are not a substitute for real HAOS ARM64 testing or cloud enrollment testing.

## Author

Created by [guiskas](https://github.com/guiskas). Independent community project.

### AI-assisted development

This add-on was developed with the assistance of OpenAI's ChatGPT, including implementation, documentation, test preparation and troubleshooting. The project is directed and maintained by its human creator, and the published code and test results are subject to review and verification. AI assistance is not a guarantee of correctness or security.

## Upstream and licensing

The wrapper and documentation are MIT-licensed. The Dockerfile uses the upstream Termalin image as a build input; this repository does not include or relicense its proprietary agent binary. See the [official Connector documentation](https://termal.in/connector-docker/) and [upstream repository](https://github.com/termalinapp/termalin) for its terms and usage. Home Assistant documentation: https://contributors.home-assistant.io/apps/first-app/.

The adapted Termalin mascot is used with permission, solely for this unofficial community add-on. The artwork is not covered by the MIT license or licensed for other products or items sold. See [branding and artwork terms](BRANDING.md). Pre-built image redistribution is not included in this candidate; the Supervisor builds locally.

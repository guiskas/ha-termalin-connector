# Termalin Connector for Home Assistant

[Español](README.es.md)

[![Validate connector app](https://github.com/guiskas/ha-termalin-connector/actions/workflows/ci.yml/badge.svg)](https://github.com/guiskas/ha-termalin-connector/actions/workflows/ci.yml)

An unofficial Home Assistant OS app that runs the official Termalin Connector as a non-root process, using persistent app data. A protected SSH app provides optional terminal/MCP access to Home Assistant; the Connector itself publishes no inbound port.

**Experimental 0.2.2, AMD64 and ARM64 (Home Assistant `aarch64`).** This is an independent community project, not affiliated with or supported by Termalin or Home Assistant. The public 0.2.1 app has passed installation from GitHub, automatic SSH discovery, real cloud enrollment, SSH/MCP commands, and reconnection with the same identity after clearing the token on AMD64 HAOS 18.4. The opt-in start-on-boot setting was also validated with a full HAOS reboot: the same identity reconnected automatically without a token or manual app start. Both native AMD64 and ARM64 CI jobs passed [the 0.2.1 workflow](https://github.com/guiskas/ha-termalin-connector/actions/runs/51860528785) with 47 passing check messages each. Real HAOS ARM64 installation and enrollment remain unverified. See [test status](TESTING.md).

Version 0.2.2 adds a configurable connector display name (default HAOS) for new registrations. Existing identities are preserved and are not automatically renamed; the live validation above refers to 0.2.1.

## Install

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fguiskas%2Fha-termalin-connector)

1. Home Assistant → Settings → Apps → Install app → menu → Repositories.
2. Add `https://github.com/guiskas/ha-termalin-connector` and find Termalin Connector for Home Assistant.
3. Install and start a supported SSH app with its network port enabled. In the connector, leave the SSH target blank for automatic discovery (0.2.1) or enter an explicit target. Enter the SSH login username and enrollment token, enable and start manually. An SSH handshake is required before enrollment. Follow the [app documentation](termalin/DOCS.md).

For unpublished local testing, copy the `termalin` directory into the local apps folder exposed by the SSH app (commonly `/local_apps` or `/addons`), refresh the app store, then install. Do not replace an already enrolled prototype without planning identity migration. The app builds locally from a pinned, multi-architecture upstream OCI index.

## Development

Run `sh tests/test_helpers.sh` from the repository root. CI performs shell and token checks, separate native AMD64/ARM64 Docker builds, binary version verification, and offline startup/identity tests with synthetic data. These are not a substitute for real HAOS ARM64 testing or cloud enrollment testing.

## Author

Created by [guiskas](https://github.com/guiskas). Independent community project.

## Upstream and licensing

The wrapper and documentation are MIT-licensed. The Dockerfile uses the upstream Termalin image as a build input; this repository does not include or relicense its proprietary agent binary. See the [official Connector documentation](https://termal.in/connector-docker/) and [upstream repository](https://github.com/termalinapp/termalin) for its terms and usage. Home Assistant documentation: https://contributors.home-assistant.io/apps/first-app/.

The app icon is original neutral artwork (see `scripts/make_icon.py`), not the Termalin trademark. Pre-built image redistribution is not included in this candidate; the Supervisor builds locally.

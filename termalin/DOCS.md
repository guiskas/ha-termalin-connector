# Termalin Connector for Home Assistant (experimental)

Unofficial, community-maintained app for Home Assistant OS. It wraps the official [Termalin](https://termal.in) Connector container binary. It does not install a server on the Home Assistant host.

**Important: clear the one-time enrollment token after successful registration, restart this app and verify that the same identity reconnects.**

## Configuration

| Option | Meaning |
| --- | --- |
| `enabled` | Explicitly start the connector; false by default. |
| `token` | One-time enrollment token or the exact `https://termal.in/i/<token>` install URL. |
| `connector_name` | Display name in Termalin for new enrollments (default `HAOS`). Up to 80 characters without control characters; surrounding spaces are trimmed. Empty uses HAOS. |
| `ssh_mode` | `auto` (default) detects a supported, running SSH app; `manual` requires a target. |
| `target` | Leave blank for auto detection, or enter a reachable SSH host or host:port (port 22 if omitted). A nonempty target always overrides discovery to preserve 0.2.0 configurations. |
| `ssh_user` | Exact login user configured on the target SSH server. Enter it manually. |

1. Install and start a supported SSH server app with its network port enabled, or provide an existing reachable SSH server. Keep its protection on and do not enable new privileges.
2. Obtain an enrollment token from [Termalin](https://termal.in/account). Enter the token or URL locally. Choose auto or manual, enter the SSH username, enable the connector and start it. The startup log shows the destination and handshake result before enrollment. To check SSH without enrolling, leave the token empty and start with enabled=true: preflight runs and startup stops with an explicit missing-token notice.
3. Check the log for enrollment and `tunnel up`. For SSH, add the **single** `cert-authority,principals=...` line printed by the connector to the target SSH app's authorized keys without removing existing keys. Use the actual SSH login username. Do not configure a global host CA or publish port 22 to the internet.
4. Configure the minimum access policy in Termalin, ideally an allowlist of diagnostic commands; only then authorize SSH access. The SSH app may grant substantial access to HA configuration and Supervisor even while protection is enabled.
5. Clear the enrollment token in the app configuration after successful registration and restart the connector. Confirm the same connector identity returns online. Start on boot is opt-in.

## Connector display name

From 0.2.2, new enrollments use HAOS by default instead of the container hostname. A custom name can contain spaces and Unicode. It is passed to the official agent as `TERMALIN_NAME` at first enrollment. This does not change the app slug, container hostname or saved identity. For an already enrolled connector the field is ignored; the app never edits the saved agent configuration or re-enrolls to rename it.

To rename an existing connector, open your Termalin account → Servers → select the existing Connector → Settings → Name → Save. Change only the name, not the login user, credentials or access policy. This procedure was verified on an enrolled 0.2.1 HAOS AMD64 connector: the identifier and MCP access remained unchanged, with no restart or re-enrollment. No new token is required.

## Automatic detection

Auto mode checks the two known app slugs (Terminal & SSH and Advanced SSH & Web Terminal), their state, and their configured SSH port through the Supervisor API. A running app with its port enabled is required; the web terminal alone is insufficient. The detected target uses the HA host's internal Docker gateway and published SSH port. If both are running with enabled ports, discovery stops and asks for a manual target. For other SSH servers, different installations or unsupported network layouts, use manual mode.

The standard Home Assistant configuration form remains static while the connector is stopped; detected values appear in its startup log, not as rewritten options. The Supervisor's default role cannot read other apps' options (which may contain passwords), so the username is intentionally manual. The preflight uses SSH host-key exchange without authenticating or modifying known_hosts. It checks SSH reachability, not the username, certificate trust or permissions; those are verified after registration and CA authorization. No SSH app is installed, started or reconfigured automatically.

## Start on boot

Once enrollment and SSH/MCP commands work, clear the token, restart the app manually and verify that the same connector identity returns online. Then enable **Start on boot** on the app's Information page; this overrides the manual boot default without changing the app code. Ensure the SSH server app also starts automatically. Leave the connector's `enabled` option set to true. A full HAOS reboot interrupts automations and remote access; schedule it only when safe. After reboot, verify the connector is started, the token remains empty, the same identity is online, and commands succeed. Watchdog and automatic updates are separate settings and need not be enabled for this procedure.

## Existing identity

The upstream agent saves enrollment under `/data/termalin/termalin-agent`. This app deliberately ignores first-enrollment inputs after the identity exists. Changing the target in the app options is **not** a supported migration operation. For a different target, create a new connector with a fresh identity. Do not copy an enrolled identity to another installation or operate two instances with the same identity.

An existing local experimental installation under a different slug is separate from this repository app. Installing this app does not import it. Keep the working local instance until the new release is validated; do not remove its data accidentally.

## Security and rollback

The app requests the default Supervisor API role for read-only discovery calls; it does not request manager/admin. Supervisor credentials are removed before launching the unprivileged SSH probe and agent.

The token field masks text in the UI, but Supervisor stores options on disk and may include them in backups. Treat the token, identity directory and backups as sensitive. Do not publish logs containing private credentials. The app does not need a Docker socket, host networking, added privileges or inbound ports. Its startup wrapper runs as container root only to set permissions in its own `/data/termalin` folder, then drops to UID/GID 10001 before invoking the agent. The SSH target itself is a distinct security boundary.

To disconnect, stop or disable the app. For permanent revocation, remove the Connector from your Termalin account and remove only its corresponding CA authorization line from the SSH app, then restart that SSH app. Uninstall only after confirming whether you need the persisted identity or a backup. Never share the identity files.

## Limitations

AMD64 and ARM64 (`aarch64` in Home Assistant). Both upstream platforms have been verified in the official OCI manifest; real HAOS ARM64 enrollment remains to be validated. No 32-bit ARM support in this release. No host OS installation or automatic SSH configuration. The Termalin service and a compatible account are required for cloud/MCP access. No guarantee of support by Termalin or Home Assistant. The official agent is pinned to 0.2.13 using a reviewed upstream multi-platform image digest. Users receive agent updates when a new add-on version is published and installed; optional Home Assistant app auto-updates can install those releases. Do not update the agent from inside the container.

## Artwork

The adapted mascot is used with Termalin’s permission exclusively for this unofficial community add-on. See [branding and artwork terms](https://github.com/guiskas/ha-termalin-connector/blob/main/BRANDING.md).

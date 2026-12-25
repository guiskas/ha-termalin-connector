# Termalin Connector for Home Assistant (experimental)

Unofficial community app for Home Assistant OS. It wraps the official Termalin Connector container binary. It does not install a server on the Home Assistant host.

## Configuration

| Option | Meaning |
| --- | --- |
| `enabled` | Explicitly start the connector; false by default. |
| `token` | One-time enrollment token or the exact `https://termal.in/i/<token>` install URL. |
| `target` | SSH server reachable from the app, e.g. `192.0.2.10:22` (documentation-only address; replace it). |
| `ssh_user` | Login user configured on the target SSH server. |

1. Install and start an SSH app if terminal, CLI or MCP access is required. Keep its protection on and do not enable new privileges.
2. Obtain an enrollment token from [Termalin](https://termal.in/account). Enter the token or URL locally. Configure the target and username, enable the connector and start it.
3. Check the log for enrollment and `tunnel up`. For SSH, add the **single** `cert-authority,principals=...` line printed by the connector to the target SSH app's authorized keys without removing existing keys. Use the actual SSH login username. Do not configure a global host CA or publish port 22 to the internet.
4. Configure the minimum access policy in Termalin, ideally an allowlist of diagnostic commands; only then authorize SSH access. The SSH app may grant substantial access to HA configuration and Supervisor even while protection is enabled.
5. Clear the enrollment token in the app configuration after successful registration and restart the connector. Confirm the same connector identity returns online. Start on boot is opt-in.

## Existing identity

The upstream agent saves enrollment under `/data/termalin/termalin-agent`. This app deliberately ignores first-enrollment inputs after the identity exists. Changing the target in the app options is **not** a supported migration operation. For a different target, create a new connector with a fresh identity. Do not copy an enrolled identity to another installation or operate two instances with the same identity.

An existing local experimental installation under a different slug is separate from this repository app. Installing this app does not import it. Keep the working local instance until the new release is validated; do not remove its data accidentally.

## Security and rollback

The token field masks text in the UI, but Supervisor stores options on disk and may include them in backups. Treat the token, identity directory and backups as sensitive. Do not publish logs containing private credentials. The app does not need a Docker socket, host networking, added privileges or inbound ports. Its startup wrapper runs as container root only to set permissions in its own `/data/termalin` folder, then drops to UID/GID 10001 before invoking the agent. The SSH target itself is a distinct security boundary.

To disconnect, stop or disable the app. For permanent revocation, remove the Connector from your Termalin account and remove only its corresponding CA authorization line from the SSH app, then restart that SSH app. Uninstall only after confirming whether you need the persisted identity or a backup. Never share the identity files.

## Limitations

AMD64 and ARM64 (`aarch64` in Home Assistant). Both upstream platforms have been verified in the official OCI manifest; real HAOS ARM64 enrollment remains to be validated. No 32-bit ARM support in this release. No host OS installation or automatic SSH configuration. The Termalin service and a compatible account are required for cloud/MCP access. No guarantee of support by Termalin or Home Assistant. For updates, rebuild with a reviewed upstream multi-platform image digest; do not update the agent from inside the container.

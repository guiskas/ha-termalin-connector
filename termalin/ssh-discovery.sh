#!/bin/sh
# Read only the two known SSH apps; no broad enumeration or option changes.
supervisor_get() {
    [ -n "${SUPERVISOR_TOKEN:-}" ] || return 1
    printf 'Authorization: Bearer %s\n' "$SUPERVISOR_TOKEN" | \
        curl -q --noproxy '*' -fsS --connect-timeout 3 --max-time 6 \
        -H @- "http://supervisor/$1"
}

valid_port() {
    case "$1" in ''|*[!0-9]*) return 1 ;; esac
    [ "${#1}" -le 5 ] && [ "$1" -ge 1 ] && [ "$1" -le 65535 ]
}

# The explicit target is a host[:port] or [IPv6]:port. No URL or shell syntax.
parse_target() {
    case "$1" in
        \[*\]:*) ssh_host="${1%]:*}"; ssh_host="${ssh_host#[}"; ssh_port="${1##*:}"
            printf '%s\n' "$ssh_host" | grep -Eq '^[0-9A-Fa-f:]+$' || return 1
            case "$ssh_host" in *:*) ;; *) return 1 ;; esac
            ssh_target="[$ssh_host]:$ssh_port" ;;
        *:*) ssh_host="${1%:*}"; ssh_port="${1##*:}"
            printf '%s\n' "$ssh_host" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$' || return 1
            ssh_target="$ssh_host:$ssh_port" ;;
        *) ssh_host="$1"; ssh_port=22
            printf '%s\n' "$ssh_host" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$' || return 1
            ssh_target="$ssh_host:$ssh_port" ;;
    esac
    # Reject embedded whitespace/newlines even if grep matched one line.
    case "$ssh_host" in *[!A-Za-z0-9.:-]*) return 1 ;; esac
    valid_port "$ssh_port"
}

valid_user() {
    case "$1" in ''|*[!A-Za-z0-9_.-]*|-*) return 1 ;; esac
}

discover_ssh() {
    selected=''
    for slug in a0d7b954_ssh core_ssh; do
        if ! info=$(supervisor_get "addons/$slug/info" 2>/dev/null); then
            echo "[WARN] $slug: unavailable or not installed." >&2
            continue
        fi
        if ! printf '%s' "$info" | jq -e --arg slug "$slug" '.result == "ok" and .data.slug == $slug and .data.state == "started"' >/dev/null 2>&1; then
            echo "[WARN] $slug: not started." >&2
            continue
        fi
        port=$(printf '%s' "$info" | jq -er '.data.network["22/tcp"] | select(type == "number" and floor == .)' 2>/dev/null) || {
            echo "[WARN] $slug: SSH network port disabled or missing." >&2
            continue
        }
        valid_port "$port" || continue
        if [ -n "$selected" ]; then
            echo '[ERROR] Multiple SSH apps are running. Set an explicit target and username.' >&2
            return 1
        fi
        selected="$slug"
        selected_port="$port"
    done
    if [ -z "$selected" ]; then
        echo '[ERROR] No supported running SSH app with an enabled port. Install/start one or enter a manual target.' >&2
        return 1
    fi
    # Both supported apps publish their configured port on the HA host.
    # Use the host-side Docker gateway, not an address from the user LAN.
    network=$(supervisor_get network/info 2>/dev/null) || {
        echo '[ERROR] Cannot read Supervisor network information; use manual target.' >&2
        return 1
    }
    gateway=$(printf '%s' "$network" | jq -er 'select(.result == "ok") | .data.docker.gateway | select(type == "string")' 2>/dev/null) || {
        echo '[ERROR] No Docker gateway reported; use manual target.' >&2
        return 1
    }
    case "$gateway" in ''|*[!0-9.]*) echo '[ERROR] No IPv4 Docker gateway; use manual target.' >&2; return 1 ;; esac
    parse_target "$gateway:$selected_port" || return 1
    echo "[OK] Detected SSH app $selected at $ssh_target." >&2
    # The default Supervisor role intentionally cannot see other apps' options.
    # Ask for the configured username instead of guessing or requesting manager.
}

probe_ssh() {
    # Read a real SSH host key (no passwords, login or trust-store updates).
    # Clear Supervisor credentials before launching the unprivileged probe.
    su-exec 10001:10001 env -u SUPERVISOR_TOKEN -u HASSIO_TOKEN \
        ssh-keyscan -T 5 -p "$ssh_port" "$ssh_host" 2>/dev/null | \
        grep -Eq '^[^#[:space:]]+[[:space:]]+(ssh-|ecdsa-)[^[:space:]]+[[:space:]]+[A-Za-z0-9+/=]+'
}

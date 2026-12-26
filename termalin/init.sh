#!/bin/sh
set -eu
umask 077
. /usr/local/bin/helpers.sh
. /usr/local/bin/ssh-discovery.sh

DIR=/data/termalin
OPTIONS=/data/options.json
STATE="$DIR/termalin-agent/config.json"

if [ ! -r "$OPTIONS" ]; then
    echo '[ERROR] Home Assistant options are unavailable.'
    exit 1
fi

enabled=$(jq -er '.enabled | if type == "boolean" then tostring else error("invalid enabled") end' "$OPTIONS")
echo '=== Termalin Connector for Home Assistant 0.2.3 ==='
if [ "$enabled" != true ]; then
    echo '[OK] Connector disabled. Enable it in the app configuration to start.'
    exit 0
fi

if [ -L "$DIR" ] || { [ -e "$DIR" ] && [ ! -d "$DIR" ]; }; then
    echo '[ERROR] Invalid persistent directory.'
    exit 1
fi
mkdir -p "$DIR"
chown 10001:10001 "$DIR"
chmod 700 "$DIR"
cd "$DIR"
export HOME="$DIR" XDG_CONFIG_HOME="$DIR"
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
su-exec 10001:10001 env -u SUPERVISOR_TOKEN -u HASSIO_TOKEN termalin-agent version

if [ -L "$DIR/termalin-agent" ] || [ -L "$STATE" ]; then
    echo '[ERROR] Invalid identity path.'
    exit 1
fi

if [ -e "$STATE" ]; then
    if [ ! -f "$STATE" ] || [ ! -s "$STATE" ] || ! su-exec 10001:10001 /bin/sh -c 'test -r "$1"' sh "$STATE"; then
        echo '[ERROR] Saved identity is inaccessible; no new enrollment attempted.'
        exit 1
    fi
    # Enrollment settings are one-time inputs. The official agent loads its
    # identity and destination from its own persistent configuration.
    unset TERMALIN_TOKEN TERMALIN_TARGET TERMALIN_USER TERMALIN_NAME
    echo '[OK] Reusing enrolled identity (no token).'
else
    # A display name is an enrollment input, not a local identity or hostname.
    # Validate in jq before shell substitution (which cannot represent NUL).
    if ! connector_name=$(jq -er '
        .connector_name |
        if . == null then "HAOS"
        elif type != "string" then error("invalid connector name type")
        elif (explode | any(. < 32 or (. >= 127 and . <= 159))) then error("invalid connector name characters")
        else gsub("^ +| +$"; "") |
            if length == 0 then "HAOS"
            elif length > 80 then error("connector name too long")
            else . end
        end
    ' "$OPTIONS" 2>/dev/null); then
        echo '[ERROR] Invalid connector name. Use up to 80 characters without control characters.'
        exit 1
    fi
    raw=$(jq -er '.token // "" | if type == "string" then . else error("invalid token type") end' "$OPTIONS")
    if ! token=$(normalize_token "$raw"); then
        echo '[ERROR] Invalid token or official enrollment URL format.'
        exit 1
    fi
    unset raw
    target=$(jq -er '.target // "" | if type == "string" then . else error("invalid target type") end' "$OPTIONS")
    user=$(jq -er '.ssh_user // "" | if type == "string" then . else error("invalid username type") end' "$OPTIONS")
    mode=$(jq -er '.ssh_mode // "auto" | select(. == "auto" or . == "manual")' "$OPTIONS")
    if [ -n "$target" ]; then
        # Preserve explicitly configured targets from 0.2.0 upgrades.
        if ! parse_target "$target"; then
            echo '[ERROR] Invalid SSH target. Use host[:port] or [IPv6]:port.'
            exit 1
        fi
    elif [ "$mode" = auto ]; then
        discover_ssh || exit 1
    else
        echo '[ERROR] Manual mode requires an SSH target.'
        exit 1
    fi
    if ! probe_ssh; then
        echo "[ERROR] No SSH handshake at $ssh_target. Check the SSH app, port and network. Token not used."
        exit 1
    fi
    echo "[OK] SSH handshake at $ssh_target."
    if ! valid_user "$user"; then
        echo '[ERROR] Enter the configured SSH login username. Token not used.'
        exit 1
    fi
    if [ -z "$token" ]; then
        echo '[ERROR] SSH preflight passed. Enrollment requires a token or official install URL.'
        exit 1
    fi
    # The upstream agent receives the token through its environment, not argv.
    export TERMALIN_TOKEN="$token" TERMALIN_TARGET="$ssh_target" TERMALIN_USER="$user" TERMALIN_NAME="$connector_name"
    unset token
    echo '[INFO] Starting enrollment with the official agent.'
fi

# Never pass the Supervisor API token to the upstream connector.
unset SUPERVISOR_TOKEN HASSIO_TOKEN

echo '[INFO] Starting Termalin Connector as UID 10001.'
# su-exec sets HOME itself (to / when the numeric UID has no passwd entry).
# Restore the intended directories after privilege reduction, without putting
# the enrollment token in the argument list.
exec su-exec 10001:10001 env HOME="$DIR" XDG_CONFIG_HOME="$DIR" \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt termalin-agent run

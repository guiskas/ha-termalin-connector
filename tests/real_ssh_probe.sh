#!/bin/sh
# Test the production key exchange against real OpenSSH on loopback only.
set -eu
. /usr/local/bin/ssh-discovery.sh
mkdir -p /run/sshd
ssh-keygen -A
/usr/sbin/sshd -D -e -o ListenAddress=127.0.0.1 -o PasswordAuthentication=no -o PermitRootLogin=no -p 2222 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
parse_target 127.0.0.1:2222
attempt=0
until probe_ssh; do
    attempt=$((attempt + 1))
    [ "$attempt" -lt 5 ] || exit 1
    sleep 1
done
echo 'PASS: actual OpenSSH host-key exchange'
kill "$server"
wait "$server" || true
if probe_ssh; then echo 'FAIL: stopped SSH server accepted'; exit 1; fi
echo 'PASS: stopped real SSH server rejected'

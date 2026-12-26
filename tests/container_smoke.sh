#!/bin/sh
# Runs exclusively inside a disposable, offline test container with /data tmpfs.
set -eu
test "$TERMALIN_CONTAINER" = 1
init=/usr/local/bin/init.sh
state=/data/termalin/termalin-agent/config.json

# Simulate the documented Supervisor API and SSH host-key exchange without
# external network access. No real credentials or identity are used.
cat > /usr/local/bin/curl <<'MOCK'
#!/bin/sh
set -eu
test "${SUPERVISOR_TOKEN:-}" = synthetic_supervisor
IFS= read -r header
test "$header" = 'Authorization: Bearer synthetic_supervisor'
for last; do :; done
case "$last" in
  http://supervisor/addons/a0d7b954_ssh/info)
    case "${SCENARIO:-advanced}" in
      absent|official) exit 22 ;;
      stopped) echo '{"result":"ok","data":{"slug":"a0d7b954_ssh","state":"stopped","network":{"22/tcp":2222}}}' ;;
      noport) echo '{"result":"ok","data":{"slug":"a0d7b954_ssh","state":"started","network":{"22/tcp":null}}}' ;;
      *) echo '{"result":"ok","data":{"slug":"a0d7b954_ssh","state":"started","network":{"22/tcp":2222},"options":{}}}' ;;
    esac ;;
  http://supervisor/addons/core_ssh/info)
    case "${SCENARIO:-advanced}" in
      official|both) echo '{"result":"ok","data":{"slug":"core_ssh","state":"started","network":{"22/tcp":22},"options":{}}}' ;;
      *) echo '{"result":"ok","data":{"slug":"core_ssh","state":"unknown"}}' ;;
    esac ;;
  http://supervisor/network/info)
    test "${SCENARIO:-advanced}" != badgateway || { echo '{"result":"ok","data":{"docker":{}}}'; exit 0; }
    echo '{"result":"ok","data":{"docker":{"gateway":"172.30.32.1"}}}' ;;
  *) exit 99 ;;
esac
MOCK
cat > /usr/local/bin/ssh-keyscan <<'MOCK'
#!/bin/sh
set -eu
test "$(id -u)" = 10001
test -z "${SUPERVISOR_TOKEN+x}"
test -z "${HASSIO_TOKEN+x}"
test "$1" = -T
test "$2" = 5
test "$3" = -p
case "${SCENARIO:-advanced}" in
  unreachable) exit 1 ;;
  notssh) echo 'HTTP/1.1 200 OK'; exit 0 ;;
esac
test "$4" = "${EXPECT_PORT:-22}"
test "$5" = "${EXPECT_HOST:-test.invalid}"
echo "$5 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA"
MOCK
chmod 755 /usr/local/bin/curl /usr/local/bin/ssh-keyscan
export SUPERVISOR_TOKEN=synthetic_supervisor HASSIO_TOKEN=synthetic_legacy

printf '%s\n' '{"enabled":false,"token":""}' > /data/options.json
sh "$init"
test ! -e "$state"
echo 'PASS: disabled without enrollment'

printf '%s\n' '{"enabled":true,"token":"","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
if sh "$init" > /tmp/guard.log 2>&1; then echo 'FAIL: missing token accepted'; exit 1; fi
grep -F 'SSH preflight passed. Enrollment requires a token' /tmp/guard.log
echo 'PASS: missing token rejected'

printf '%s\n' '{"enabled":true,"token":"https://invalid.example/i/synthetic","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
if sh "$init"; then echo 'FAIL: invalid URL accepted'; exit 1; fi
echo 'PASS: invalid URL rejected'

# Only in the isolated disposable container, replace the binary with a mock
# to test wrapper environment and UID/GID without real enrollment or secrets.
cat > /usr/local/bin/termalin-agent <<'MOCK'
#!/bin/sh
set -eu
test "$(id -u)" = 10001
test "$(id -g)" = 10001
test -z "${SUPERVISOR_TOKEN+x}"
test -z "${HASSIO_TOKEN+x}"
case "$1" in
  version) echo 'mock version'; exit 0 ;;
  run) ;;
  *) exit 1 ;;
esac
test "$HOME" = /data/termalin
test "$XDG_CONFIG_HOME" = /data/termalin
test "$SSL_CERT_FILE" = /etc/ssl/certs/ca-certificates.crt
if [ -f "$HOME/termalin-agent/config.json" ]; then
  test -z "${TERMALIN_TOKEN+x}"
  test -z "${TERMALIN_TARGET+x}"
  test -z "${TERMALIN_USER+x}"
  test -z "${TERMALIN_NAME+x}"
  test -r "$HOME/termalin-agent/config.json"
  echo 'PASS: persisted identity started without enrollment variables'
else
  test "$TERMALIN_TOKEN" = synthetic_token
  test "$TERMALIN_TARGET" = "${EXPECT_TARGET:-test.invalid:22}"
  test "$TERMALIN_USER" = tester
  test "$TERMALIN_NAME" = "${EXPECT_NAME:-HAOS}"
  echo 'PASS: normalized token and target passed to non-root agent'
fi
MOCK
chmod 755 /usr/local/bin/termalin-agent

printf '%s\n' '{"enabled":true,"token":"https://termal.in/i/synthetic_token","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
sh "$init"
echo 'PASS: missing name uses HAOS default'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","connector_name":"HAOS","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
sh "$init"
echo 'PASS: explicit HAOS name'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","connector_name":"","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
sh "$init"
echo 'PASS: empty name falls back to HAOS'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","connector_name":"  HAOS Salón  ","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
EXPECT_NAME='HAOS Salón' sh "$init"
echo 'PASS: custom Unicode name with spaces passed to agent'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","ssh_mode":"auto","target":"test.invalid","ssh_user":"tester"}' > /data/options.json
sh "$init"
echo 'PASS: explicit legacy target takes priority and defaults to port 22'

printf '%s\n' '{"enabled":true,"token":"synthetic_token","ssh_mode":"auto","target":"","ssh_user":"tester"}' > /data/options.json
SCENARIO=advanced EXPECT_HOST=172.30.32.1 EXPECT_PORT=2222 EXPECT_TARGET=172.30.32.1:2222 sh "$init"
echo 'PASS: advanced SSH custom port discovered'
SCENARIO=official EXPECT_HOST=172.30.32.1 EXPECT_PORT=22 EXPECT_TARGET=172.30.32.1:22 sh "$init"
echo 'PASS: official SSH detected'

reject_start() {
    if SCENARIO="$1" sh "$init" > /tmp/guard.log 2>&1; then
        echo "FAIL: $1 accepted"; exit 1
    fi
    grep -F "$2" /tmp/guard.log
    if grep -F 'Starting enrollment' /tmp/guard.log; then exit 1; fi
    echo "PASS: $1 failed before enrollment"
}
reject_start absent 'No supported running SSH app'
reject_start stopped 'not started'
reject_start noport 'SSH network port disabled'
reject_start both 'Multiple SSH apps'
reject_start badgateway 'No Docker gateway reported'

printf '%s\n' '{"enabled":true,"token":"synthetic_token","ssh_mode":"manual","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
reject_start unreachable 'No SSH handshake'
reject_start notssh 'No SSH handshake'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","ssh_mode":"manual","target":"test.invalid:22","ssh_user":""}' > /data/options.json
reject_start advanced 'Enter the configured SSH login username'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","ssh_mode":"manual","target":"","ssh_user":"tester"}' > /data/options.json
reject_start advanced 'Manual mode requires an SSH target'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","ssh_mode":"manual","target":"http://test.invalid:22","ssh_user":"tester"}' > /data/options.json
reject_start advanced 'Invalid SSH target'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","connector_name":"bad\nname","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
reject_start advanced 'Invalid connector name'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","connector_name":"bad\u0000name","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
reject_start advanced 'Invalid connector name'
printf '%s\n' '{"enabled":true,"token":"synthetic_token","connector_name":42,"target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
reject_start advanced 'Invalid connector name'
jq -n '{enabled:true,token:"synthetic_token",connector_name:("x"*81),target:"test.invalid:22",ssh_user:"tester"}' > /data/options.json
reject_start advanced 'Invalid connector name'

mkdir -p "$(dirname "$state")"
printf '%s\n' '{}' > "$state"
chown 10001:10001 "$(dirname "$state")" "$state"
chmod 700 "$(dirname "$state")"
chmod 600 "$state"
printf '%s\n' '{"enabled":true,"token":"","connector_name":"New display name"}' > /data/options.json
identity_before=$(sha256sum "$state")
TERMALIN_TOKEN=should_not_be_used TERMALIN_TARGET=should_not_be_used TERMALIN_USER=should_not_be_used TERMALIN_NAME=should_not_be_used sh "$init"
test "$identity_before" = "$(sha256sum "$state")"
echo 'PASS: configured name change preserves existing identity file and omits enrollment variables'

chmod 000 "$state"
if sh "$init"; then echo 'FAIL: unreadable identity was accepted'; exit 1; fi
echo 'PASS: inaccessible existing identity fails closed'

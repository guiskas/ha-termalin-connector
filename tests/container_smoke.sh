#!/bin/sh
# Runs exclusively inside a disposable, offline test container with /data tmpfs.
set -eu
test "$TERMALIN_CONTAINER" = 1
init=/usr/local/bin/init.sh
state=/data/termalin/termalin-agent/config.json

printf '%s\n' '{"enabled":false,"token":""}' > /data/options.json
sh "$init"
test ! -e "$state"
echo 'PASS: disabled without enrollment'

printf '%s\n' '{"enabled":true,"token":"","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
if sh "$init"; then echo 'FAIL: missing token accepted'; exit 1; fi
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
  test -r "$HOME/termalin-agent/config.json"
  echo 'PASS: persisted identity started without enrollment variables'
else
  test "$TERMALIN_TOKEN" = synthetic_token
  test "$TERMALIN_TARGET" = test.invalid:22
  test "$TERMALIN_USER" = tester
  echo 'PASS: normalized token and target passed to non-root agent'
fi
MOCK
chmod 755 /usr/local/bin/termalin-agent

printf '%s\n' '{"enabled":true,"token":"https://termal.in/i/synthetic_token","target":"test.invalid:22","ssh_user":"tester"}' > /data/options.json
sh "$init"
mkdir -p "$(dirname "$state")"
printf '%s\n' '{}' > "$state"
chown 10001:10001 "$(dirname "$state")" "$state"
chmod 700 "$(dirname "$state")"
chmod 600 "$state"
printf '%s\n' '{"enabled":true,"token":""}' > /data/options.json
TERMALIN_TOKEN=should_not_be_used TERMALIN_TARGET=should_not_be_used TERMALIN_USER=should_not_be_used sh "$init"

chmod 000 "$state"
if sh "$init"; then echo 'FAIL: unreadable identity was accepted'; exit 1; fi
echo 'PASS: inaccessible existing identity fails closed'

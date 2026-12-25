#!/bin/sh
set -eu
. ./termalin/helpers.sh
. ./termalin/ssh-discovery.sh

assert_token() {
    result=$(normalize_token "$1")
    [ "$result" = "$2" ] || { echo 'FAIL: normalization mismatch'; exit 1; }
    echo 'PASS: accepted token format'
}
reject_token() {
    if normalize_token "$1" >/dev/null; then
        echo 'FAIL: unsafe token format accepted'; exit 1
    fi
    echo 'PASS: rejected invalid token format'
}
assert_token '' ''
assert_token 'synthetic_0123-ab' 'synthetic_0123-ab'
assert_token 'https://termal.in/i/synthetic_0123-ab' 'synthetic_0123-ab'
reject_token 'https://example.invalid/i/synthetic'
reject_token 'http://termal.in/i/synthetic'
reject_token 'https://termal.in/i/synthetic?extra=true'
reject_token 'https://termal.in/i/'
reject_token 'https://termal.in/i/synthetic.ps1'
reject_token 'synthetic;command'
reject_token 'synthetic with spaces'
sh -n termalin/init.sh
sh -n termalin/helpers.sh
sh -n termalin/ssh-discovery.sh
sh -n tests/container_smoke.sh
echo 'PASS: shell syntax'
assert_target() {
    parse_target "$1"
    [ "$ssh_target" = "$2" ]
    echo 'PASS: target normalized'
}
reject_target() {
    if parse_target "$1"; then echo 'FAIL: invalid target accepted'; exit 1; fi
    echo 'PASS: invalid target rejected'
}
assert_target 'test.invalid' 'test.invalid:22'
assert_target 'test.invalid:2222' 'test.invalid:2222'
assert_target '[2001:db8::1]:22' '[2001:db8::1]:22'
reject_target 'test.invalid:0'
reject_target 'test.invalid:65536'
reject_target 'test.invalid:-1'
reject_target 'http://test.invalid:22'
reject_target '-option:22'
reject_target 'test.invalid:22;cmd'
reject_target 'test.invalid:'
reject_target 'test.invalid
other.invalid:22'
valid_user tester
if valid_user '-root'; then exit 1; fi
echo 'PASS: login name validated'

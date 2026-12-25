#!/bin/sh
set -eu
. ./termalin/helpers.sh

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
sh -n tests/container_smoke.sh
echo 'PASS: shell syntax'

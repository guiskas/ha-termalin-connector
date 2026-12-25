#!/bin/sh
# Normalize a raw enrollment token or an exact official HTTPS install URL.
# No network calls, shell evaluation, or token logging.
normalize_token() {
    value=$1
    case "$value" in
        '') return 0 ;;
        https://termal.in/i/*) value=${value#https://termal.in/i/} ;;
    esac
    case "$value" in
        ''|*[!A-Za-z0-9_-]*) return 1 ;;
        *) printf '%s' "$value" ;;
    esac
}

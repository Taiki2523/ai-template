#!/bin/sh
set -eu

if [ "$#" -lt 2 ]; then
    echo 'Usage: run-check.sh LOG COMMAND [ARGS...]' >&2
    exit 2
fi

log=$1
shift
# Open the log first so a failed redirection is not reported as a test failure.
exec 3>"$log"
if "$@" >&3 2>&1 3>&-; then
    printf 'PASS (0) — %s\n' "$log"
else
    status=$?
    printf 'FAIL (%s) — %s\n' "$status" "$log" >&2
    exit "$status"
fi

#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

mode=${1:-local}
case "$mode" in
    local|ci) ;;
    *) echo 'Usage: harness/verify.sh [local|ci]' >&2; exit 2 ;;
esac

log=$(mktemp)
trap 'rm -f "$log"' EXIT
trap 'exit 1' HUP INT TERM
count=0
result=0
while IFS= read -r command || [ -n "$command" ]; do
    case "$command" in ''|'#'*) continue ;; esac
    case "$command" in *[![:space:]]*) ;; *) continue ;; esac
    case "$command" in
        'shared: '*) command=${command#shared: } ;;
        'ci: '*)
            [ "$mode" = ci ] || continue
            command=${command#ci: } ;;
        *) [ "$mode" = local ] || continue ;;
    esac
    count=$((count + 1))
    if sh -ec "$command" </dev/null >"$log" 2>&1; then
        echo "check $count PASS (0)"
    else
        code=$?
        printf 'check %s FAIL (%s): %s\n' "$count" "$code" "$command" >&2
        cat "$log" >&2
        result=1
    fi
done < harness/checks
if [ "$count" -eq 0 ]; then
    echo 'FAIL: 必須チェックが未設定' >&2
    exit 1
fi
exit "$result"

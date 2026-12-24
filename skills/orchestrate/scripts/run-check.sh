#!/bin/sh
# Run one deterministic check and print its receipt, in one call.
#
#   run-check.sh --log FILE [--tail N] [state-id options and pathspecs] --cmd 'COMMAND'
#
# Takes the state id (state-id.sh, same options) right before and right after COMMAND, which runs
# with sh -c in the repo root. The full output goes to FILE. On success the script prints only the
# receipt line. On failure it prints the last N lines of output first (default 30). If the two state
# ids differ, the check changed its own inputs: the receipt is invalid and the script exits 3.
# Otherwise it exits with the exit code of COMMAND.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
log= tail=30 cmd=
n=$#
while [ "$n" -gt 0 ]; do
  a=$1; shift; n=$((n - 1))
  case $a in
    --log) log=$1; shift; n=$((n - 1)) ;;
    --tail) tail=$1; shift; n=$((n - 1)) ;;
    --cmd) cmd=$1; shift; n=$((n - 1)) ;;
    *) set -- "$@" "$a" ;;
  esac
done
[ -n "$log" ] && [ -n "$cmd" ] || { echo "need --log and --cmd" >&2; exit 2; }
mkdir -p "$(dirname "$log")"
log=$(cd "$(dirname "$log")" && pwd)/$(basename "$log")
before=$(sh "$here/state-id.sh" "$@")
rc=0
(cd "$(git rev-parse --show-toplevel)" && sh -c "$cmd") > "$log" 2>&1 || rc=$?
after=$(sh "$here/state-id.sh" "$@")
last=$(awk 'NF { l = $0 } END { print l }' "$log")
if [ "$before" != "$after" ]; then
  echo "receipt: invalid, the check changed its inputs: $before -> $after | log: $log"
  exit 3
fi
[ "$rc" -eq 0 ] || tail -n "$tail" "$log"
echo "receipt: $cmd | exit $rc: $last | state: $after | log: $log"
exit "$rc"

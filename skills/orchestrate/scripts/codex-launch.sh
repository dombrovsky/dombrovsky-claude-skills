#!/bin/sh
# Start or resume an independent Codex orchestrator session, and record it in a new run folder.
#
#   codex-launch.sh --runs DIR --prompt-file FILE --workspace DIR --sandbox MODE --model ID --effort LEVEL
#   codex-launch.sh --runs DIR --prompt-file FILE --workspace DIR --model ID --effort LEVEL --resume SESSION_ID
#   Optional: --codex PATH (default: codex on PATH)
#
# The prompt goes to Codex on stdin, so no shell expands or splits it. The script prints
# "run-dir: <path>" at once, "session-id: <id>" as soon as Codex reports it, and "exit-code: <n>"
# at the end. The run folder holds prompt.md, command.txt, events.jsonl, session-id, result.md,
# stderr.log and exit-code. It needs a Codex version with exec --effort (tested: 0.180.0).
set -eu
codex=codex runs= prompt= workspace= sandbox= model= effort= resume=
while [ $# -gt 0 ]; do
  case $1 in
    --runs) runs=$2 ;; --prompt-file) prompt=$2 ;; --workspace) workspace=$2 ;;
    --sandbox) sandbox=$2 ;; --model) model=$2 ;; --effort) effort=$2 ;;
    --resume) resume=$2 ;; --codex) codex=$2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift 2
done
fail() { echo "$1" >&2; exit 2; }
[ -n "$runs" ] && [ -f "$prompt" ] && [ -d "$workspace" ] || fail "need --runs, --prompt-file and --workspace"
[ -n "$model" ] && [ -n "$effort" ] || fail "need --model and --effort, also to resume"
[ -n "$resume" ] || [ -n "$sandbox" ] || fail "need --sandbox"

workspace=$(cd "$workspace" && { pwd -W 2>/dev/null || pwd; })
if [ -n "$resume" ]; then
  help=$("$codex" exec resume --help 2>&1) || fail "codex exec resume --help failed: $help"
else
  help=$("$codex" exec --help 2>&1) || fail "codex exec --help failed: $help"
fi
for need in '--json' '--output-last-message' '--effort '; do
  case $help in *"$need"*) ;; *) fail "this Codex has no exec $need. Update Codex." ;; esac
done

mkdir -p "$runs"
run="$runs/$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir "$run" || fail "run folder exists: $run"
run=$(cd "$run" && { pwd -W 2>/dev/null || pwd; })
cp "$prompt" "$run/prompt.md"
echo "run-dir: $run"

# Resume passes the model and the effort again, so that they never fall back to a default.
if [ -n "$resume" ]; then
  set -- exec resume --json -m "$model" --effort "$effort" -o "$run/result.md" "$resume" -
else
  set -- exec --json -m "$model" --effort "$effort" -s "$sandbox" -C "$workspace" -o "$run/result.md" -
fi
printf '%s\n' "$codex $*" > "$run/command.txt"

cd "$workspace"
{ rc=0; "$codex" "$@" < "$run/prompt.md" 2> "$run/stderr.log" || rc=$?; echo "$rc" > "$run/exit-code"; } |
while IFS= read -r line; do
  printf '%s\n' "$line" >> "$run/events.jsonl"
  case $line in
    *'"thread.started"'*)
      id=$(printf '%s\n' "$line" | sed -n 's/.*"thread_id":"\([^"]*\)".*/\1/p')
      if [ -n "$id" ] && [ ! -s "$run/session-id" ]; then
        printf '%s\n' "$id" > "$run/session-id"
        echo "session-id: $id"
      fi ;;
  esac
done
code=$(cat "$run/exit-code" 2>/dev/null || echo unknown)
echo "exit-code: $code"
[ "$code" = 0 ]

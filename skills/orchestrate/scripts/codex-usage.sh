#!/bin/sh
# Print measured token use per agent of one Codex session, from its rollout files.
#
#   codex-usage.sh SESSION_ID [--home CODEX_HOME]
#
# Runs codex-usage.py, which documents the rules and the output. Needs python3 (or python 3).
# codex-usage.ps1 gives the same output without Python.
here=$(cd "$(dirname "$0")" && pwd)
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(sys.version_info < (3, 6))' 2>/dev/null; then
    exec "$py" "$here/codex-usage.py" "$@"
  fi
done
echo "codex-usage.sh needs python3. Use codex-usage.ps1, or record the metrics as unknown." >&2
exit 2

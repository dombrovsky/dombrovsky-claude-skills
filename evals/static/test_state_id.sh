#!/bin/sh
# Deterministic tests for skills/orchestrate/scripts/state-id and run-check, sh and PowerShell.
# Needs git. Compares the PowerShell script too when pwsh is on PATH.
here=$(cd "$(dirname "$0")" && pwd)
scripts="$here/../../skills/orchestrate/scripts"
sid() { sh "$scripts/state-id.sh" "$@"; }
if command -v pwsh >/dev/null 2>&1; then
  ps1="$scripts/state-id.ps1"
  command -v cygpath >/dev/null 2>&1 && ps1=$(cygpath -w "$ps1")
  psid() {
    # Map the sh options to PowerShell parameters.
    ex= in= sc=
    while [ $# -gt 0 ]; do
      case $1 in
        --exclude) ex="$ex${ex:+,}'$2'"; shift 2 ;;
        --include) in="$in${in:+,}'$2'"; shift 2 ;;
        *) sc="$sc '$1'"; shift ;;
      esac
    done
    pwsh -NoProfile -Command "& '$ps1' ${ex:+-Exclude $ex} ${in:+-Include $in} $sc"
  }
else
  psid() { echo skip; }
fi
fails=0
same() { if [ "$1" = "$2" ]; then echo "PASS $3"; else echo "FAIL $3: '$1' vs '$2'"; fails=$((fails+1)); fi; }
differ() { if [ "$1" != "$2" ]; then echo "PASS $3"; else echo "FAIL $3: both '$1'"; fails=$((fails+1)); fi; }
agree() { p=$(psid "$@"); [ "$p" = skip ] && { echo "SKIP sh and PowerShell agree (no pwsh)"; return; }; same "$(sid "$@")" "$p" "sh and PowerShell agree: ${*:-whole repo}"; }

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cd "$tmp" && git init -q r && cd r
git config user.email test@example.com && git config user.name test
git config core.autocrlf false && git config core.fileMode false
mkdir -p src plans
printf 'a\n' > src/a.txt && printf 'b\n' > src/b.txt && printf '.env\n' > .gitignore && printf '# plan\n' > plans/plan.md
git add -A && git commit -qm base

i0=$(sid)
same "$i0" "$(sid)" "same state gives the same id"
agree
index_before=$(git hash-object .git/index)
printf 'a2\n' > src/a.txt; i1=$(sid)
differ "$i0" "$i1" "tracked edit changes the id"
same "$index_before" "$(git hash-object .git/index)" "real index is unchanged"
same " M src/a.txt" "$(git status --short)" "working tree status is unchanged"
git checkout -q -- src/a.txt

# Independently reported: LF to CRLF with core.autocrlf left the id unchanged.
git config core.autocrlf true
printf 'a\r\n' > src/a.txt
differ "$i0" "$(sid)" "line-ending change LF to CRLF changes the id"
agree
printf 'a\n' > src/a.txt; git config core.autocrlf false
same "$i0" "$(sid)" "restoring the file restores the id"

# Independently reported: an assume-unchanged file was not hashed.
git update-index --assume-unchanged src/b.txt; printf 'b2\n' > src/b.txt
differ "$i0" "$(sid)" "edit to an assume-unchanged file changes the id"
printf 'b\n' > src/b.txt; git update-index --no-assume-unchanged src/b.txt

# Independently reported: a ledger update invalidated receipts.
ix=$(sid --exclude plans)
printf '# plan\n| S1 | done |\n' > plans/plan.md
same "$ix" "$(sid --exclude plans)" "ledger edit does not change the id when the plan folder is excluded"
differ "$i0" "$(sid)" "ledger edit changes the id when the plan folder is in scope"
agree --exclude plans
git checkout -q -- plans/plan.md

printf 'u\n' > src/new.txt
differ "$i0" "$(sid)" "untracked file changes the id"
rm src/new.txt
printf 'S=1\n' > .env
same "$i0" "$(sid)" "ignored file is not in the id by default"
e1=$(sid --include .env); printf 'S=2\n' > .env
differ "$e1" "$(sid --include .env)" "ignored file passed with --include changes the id"
agree --include .env
rm .env
differ "$(sid --include .env)" "$e1" "a missing --include file changes the id"

rm src/b.txt
differ "$i0" "$(sid)" "deleting a tracked file changes the id"
agree
git checkout -q -- src/b.txt
git mv src/b.txt src/c.txt
differ "$i0" "$(sid)" "renaming a file changes the id"
git mv src/c.txt src/b.txt
same "$i0" "$(sid)" "undoing the rename restores the id"

git update-index --chmod=+x src/a.txt
differ "$i0" "$(sid)" "mode change in the index changes the id when core.fileMode is false"
agree
git update-index --chmod=-x src/a.txt

s0=$(sid src); printf '# other\n' > README.md
same "$s0" "$(sid src)" "a file outside the scope does not change the scoped id"
agree src
rm README.md

git config core.fileMode true; chmod +x src/a.txt
if [ -x src/a.txt ] && [ "$(git config core.fileMode)" = true ]; then
  t0=$(sid); chmod -x src/a.txt
  if [ ! -x src/a.txt ]; then differ "$t0" "$(sid)" "executable bit on disk changes the id when core.fileMode is true"
  else echo "SKIP executable bit on disk (the file system ignores chmod)"; fi
else
  echo "SKIP executable bit on disk (the file system ignores chmod)"
fi
git config core.fileMode false

# run-check: one call gives the receipt, the log holds the full output.
rc_out=$(sh "$scripts/run-check.sh" --log "$tmp/logs/ok.log" --exclude plans --cmd 'echo line1; echo all passed')
same "receipt: echo line1; echo all passed | exit 0: all passed | state: $(sid --exclude plans) | log: $tmp/logs/ok.log" \
  "$(echo "$rc_out" | sed "s#$(cd "$tmp" && pwd)#$tmp#")" "run-check prints one receipt line with the state id"
same "2" "$(wc -l < "$tmp/logs/ok.log" | tr -d ' ')" "run-check writes the full output to the log"
rc_out=$(sh "$scripts/run-check.sh" --log "$tmp/logs/bad.log" --tail 2 --cmd 'seq 1 50; echo FAILED x; exit 4'); rc=$?
same "4" "$rc" "run-check exits with the code of the check"
same "3" "$(echo "$rc_out" | wc -l | tr -d ' ')" "a failed check prints only the tail of its output and the receipt"
echo "$rc_out" | head -1 | grep -qx 50 && echo "PASS the tail holds the last lines" || { echo "FAIL tail: $rc_out"; fails=$((fails+1)); }
rc_out=$(sh "$scripts/run-check.sh" --log "$tmp/logs/inv.log" --cmd 'echo changed > src/a.txt'); rc=$?
git checkout -q -- src/a.txt
same "3" "$rc" "a check that changes its own inputs exits 3"
case $rc_out in "receipt: invalid"*) echo "PASS the receipt is marked invalid" ;; *) echo "FAIL invalid: $rc_out"; fails=$((fails+1)) ;; esac
if command -v pwsh >/dev/null 2>&1; then
  rcp="$scripts/run-check.ps1"; command -v cygpath >/dev/null 2>&1 && rcp=$(cygpath -w "$rcp")
  p_out=$(pwsh -NoProfile -File "$rcp" -Log "$tmp/logs/ps.log" -Exclude plans -Cmd 'Write-Output line1; Write-Output "all passed"')
  case $p_out in "receipt: Write-Output line1; Write-Output \"all passed\" | exit 0: all passed | state: $(sid --exclude plans) | log: "*)
    echo "PASS run-check.ps1 prints the same receipt format and state id" ;; *) echo "FAIL ps receipt: $p_out"; fails=$((fails+1)) ;; esac
  pwsh -NoProfile -File "$rcp" -Log "$tmp/logs/ps-bad.log" -Tail 2 -Cmd '1..50; exit 4' > /dev/null; same "4" "$?" "run-check.ps1 exits with the code of the check"
  pwsh -NoProfile -File "$rcp" -Log "$tmp/logs/ps-inv.log" -Cmd 'Set-Content src/a.txt changed' > /dev/null; rc=$?
  git checkout -q -- src/a.txt
  same "3" "$rc" "run-check.ps1 exits 3 when the check changes its inputs"
fi

same "0" "$(find .git -name '*state-id*' | wc -l | tr -d ' ')" "no temporary file is left in .git"
echo "failures: $fails"
[ "$fails" -eq 0 ]

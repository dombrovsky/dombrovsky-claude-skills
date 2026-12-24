#!/bin/sh
# Print an id for the files that a check reads, as they are on disk now.
#
#   state-id.sh [--exclude PATHSPEC]... [--include FILE]... [PATHSPEC]...
#
# PATHSPEC limits the scope (default: the whole repo). The scope holds every tracked file and every
# untracked file that git does not ignore. --exclude removes a pathspec, for example the plan folder.
# --include adds a file that git ignores but the check reads, for example .env.
#
# Each file is hashed from its raw bytes, so line-ending changes and files marked assume-unchanged
# or skip-worktree count. A deleted tracked file, a rename and a mode change also change the id.
# The mode is the executable bit on disk, or the index mode when core.fileMode is false.
# The real index and the working tree are not changed. Paths with a newline or a tab are not
# supported.
set -eu
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
: > "$tmp/includes"
scoped=no
n=$#
while [ "$n" -gt 0 ]; do
  a=$1; shift; n=$((n - 1))
  case $a in
    --exclude) set -- "$@" ":(exclude)$1"; shift; n=$((n - 1)) ;;
    --include) printf '%s\n' "$1" >> "$tmp/includes"; shift; n=$((n - 1)) ;;
    *) set -- "$@" "$a"; scoped=yes ;;
  esac
done
[ "$scoped" = yes ] || set -- . "$@"
cd "$(git rev-parse --show-toplevel)"

git ls-files -z -c -o --exclude-standard -- "$@" | tr '\0' '\n' > "$tmp/listed"
cat "$tmp/listed" "$tmp/includes" | LC_ALL=C sort -u > "$tmp/paths"
filemode=$(git config --bool core.fileMode || echo true)
git ls-files -s -z | tr '\0' '\n' | awk -F'\t' '{ split($1, a, " "); print $2 "\t" a[1] }' > "$tmp/index-modes"

: > "$tmp/kinds"; : > "$tmp/files"
while IFS= read -r p; do
  [ -n "$p" ] || continue
  if [ "$filemode" = true ] && [ -L "$p" ]; then
    printf '%s\tlink\t%s\n' "$p" "$(printf '%s' "$(readlink "$p")" | git hash-object --stdin)" >> "$tmp/kinds"
  elif [ -f "$p" ]; then
    if [ "$filemode" = true ]; then
      if [ -x "$p" ]; then x=100755; else x=100644; fi
    else
      x=index
    fi
    printf '%s\tfile\t%s\n' "$p" "$x" >> "$tmp/kinds"
    printf '%s\0' "$p" >> "$tmp/files"
  else
    printf '%s\tmissing\t-\n' "$p" >> "$tmp/kinds"
  fi
done < "$tmp/paths"
if [ -s "$tmp/files" ]; then
  xargs -0 git hash-object --no-filters -- < "$tmp/files" > "$tmp/hashes"
else
  : > "$tmp/hashes"
fi

awk -F'\t' -v modes="$tmp/index-modes" -v hashes="$tmp/hashes" '
  BEGIN { while ((getline line < modes) > 0) { split(line, m, "\t"); im[m[1]] = m[2] } }
  $2 == "file"    { getline h < hashes; mode = $3; if (mode == "index") mode = ($1 in im) ? im[$1] : "100644"; print mode " " h " " $1; next }
  $2 == "link"    { print "120000 " $3 " " $1; next }
  $2 == "missing" { print "000000 deleted " $1 }
' "$tmp/kinds" > "$tmp/manifest"
git hash-object --no-filters "$tmp/manifest"

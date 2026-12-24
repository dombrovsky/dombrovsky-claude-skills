# Print an id for the files that a check reads, as they are on disk now.
#
#   state-id.ps1 [-Exclude PATHSPEC,...] [-Include FILE,...] [PATHSPEC]...
#
# PATHSPEC limits the scope (default: the whole repo). The scope holds every tracked file and every
# untracked file that git does not ignore. -Exclude removes pathspecs, for example the plan folder.
# -Include adds files that git ignores but the check reads, for example .env.
#
# Each file is hashed from its raw bytes, so line-ending changes and files marked assume-unchanged
# or skip-worktree count. A deleted tracked file, a rename and a mode change also change the id.
# The mode is the executable bit on disk, or the index mode when core.fileMode is false.
# The real index and the working tree are not changed. Paths with a newline or a tab are not
# supported. The output equals state-id.sh for the same arguments.
[CmdletBinding(PositionalBinding = $false)]
param([string[]] $Exclude = @(), [string[]] $Include = @(), [Parameter(ValueFromRemainingArguments)] [string[]] $Scope = @())
$ErrorActionPreference = 'Stop'
$utf8 = [System.Text.UTF8Encoding]::new($false)
$savedOut = [Console]::OutputEncoding
[Console]::OutputEncoding = $utf8
try {
    Push-Location -LiteralPath (git rev-parse --show-toplevel)
    $specs = @($Scope | Where-Object { $_ })
    if ($specs.Count -eq 0) { $specs = @('.') }
    $specs += @($Exclude | ForEach-Object { ":(exclude)$_" })
    $listed = ((git ls-files -z -c -o --exclude-standard -- @specs) -join '') -split "`0" | Where-Object { $_ }
    $paths = [System.Collections.Generic.SortedSet[string]]::new([StringComparer]::Ordinal)
    foreach ($p in @($listed) + @($Include)) { if ($p) { [void]$paths.Add($p) } }
    $fileMode = (git config --bool core.fileMode); if (-not $fileMode) { $fileMode = 'true' }
    $indexModes = @{}
    foreach ($entry in (((git ls-files -s -z) -join '') -split "`0")) {
        if ($entry -match '^(\d+) \S+ \d+\t(.+)$') { $indexModes[$Matches[2]] = $Matches[1] }
    }
    $lines = [System.Collections.Generic.List[string]]::new()
    $files = [System.Collections.Generic.List[string]]::new()
    $fileModes = [System.Collections.Generic.List[string]]::new()
    $order = [System.Collections.Generic.List[object]]::new()
    foreach ($p in $paths) {
        $item = Get-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
        if ($fileMode -eq 'true' -and $item -and $item.LinkType -eq 'SymbolicLink') {
            $hash = ($item.Target | Select-Object -First 1) | ForEach-Object {
                $f = [System.IO.Path]::GetTempFileName(); [System.IO.File]::WriteAllText($f, $_, $utf8)
                git hash-object --no-filters -- $f; Remove-Item -LiteralPath $f }
            $order.Add(@('line', "120000 $hash $p"))
        } elseif ($item -and -not $item.PSIsContainer) {
            if ($fileMode -eq 'true') {
                $x = if ($item.UnixFileMode -band [System.IO.UnixFileMode]::UserExecute) { '100755' } else { '100644' }
            } elseif ($indexModes.ContainsKey($p)) { $x = $indexModes[$p] } else { $x = '100644' }
            $order.Add(@('file', $files.Count)); $files.Add($p); $fileModes.Add($x)
        } else {
            $order.Add(@('line', "000000 deleted $p"))
        }
    }
    $hashes = [System.Collections.Generic.List[string]]::new()
    for ($i = 0; $i -lt $files.Count; $i += 200) {
        $chunk = $files.GetRange($i, [Math]::Min(200, $files.Count - $i))
        foreach ($h in (git hash-object --no-filters -- @chunk)) { $hashes.Add($h) }
    }
    foreach ($o in $order) {
        if ($o[0] -eq 'file') { $lines.Add("$($fileModes[$o[1]]) $($hashes[$o[1]]) $($files[$o[1]])") }
        else { $lines.Add($o[1]) }
    }
    $manifest = [System.IO.Path]::GetTempFileName()
    try {
        $text = if ($lines.Count) { ($lines -join "`n") + "`n" } else { '' }
        [System.IO.File]::WriteAllText($manifest, $text, $utf8)
        git hash-object --no-filters -- $manifest
    } finally { Remove-Item -LiteralPath $manifest -ErrorAction SilentlyContinue }
} finally {
    Pop-Location
    [Console]::OutputEncoding = $savedOut
}

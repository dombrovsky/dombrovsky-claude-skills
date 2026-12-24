# Run one deterministic check and print its receipt, in one call.
#
#   run-check.ps1 -Log FILE [-Tail N] [-Exclude PATHSPEC,...] [-Include FILE,...] -Cmd 'COMMAND' [PATHSPEC]...
#
# Takes the state id (state-id.ps1, same options) right before and right after COMMAND, which runs
# in a child PowerShell in the repo root. The full output goes to FILE. On success the script prints
# only the receipt line. On failure it prints the last N lines of output first (default 30). If the
# two state ids differ, the check changed its own inputs: the receipt is invalid and the script exits
# 3. Otherwise it exits with the exit code of COMMAND. The receipt line has the format of
# run-check.sh.
[CmdletBinding(PositionalBinding = $false)]
param(
    [Parameter(Mandatory)] [string] $Log, [Parameter(Mandatory)] [string] $Cmd, [int] $Tail = 30,
    [string[]] $Exclude = @(), [string[]] $Include = @(),
    [Parameter(ValueFromRemainingArguments)] [string[]] $Scope = @()
)
$ErrorActionPreference = 'Stop'
$stateId = Join-Path $PSScriptRoot 'state-id.ps1'
$dir = Split-Path -Parent $Log
if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
$Log = Join-Path (Resolve-Path -LiteralPath ($(if ($dir) { $dir } else { '.' }))).Path (Split-Path -Leaf $Log)
$state = @{ Exclude = $Exclude; Include = $Include }
$before = & $stateId @state @Scope
$shell = (Get-Process -Id $PID).Path
Push-Location -LiteralPath (git rev-parse --show-toplevel)
try {
    & $shell -NoProfile -Command $Cmd *> $Log
    $rc = $LASTEXITCODE
} finally { Pop-Location }
$after = & $stateId @state @Scope
$last = @(Get-Content -LiteralPath $Log | Where-Object { $_.Trim() }) | Select-Object -Last 1
if ($before -ne $after) {
    Write-Output "receipt: invalid, the check changed its inputs: $before -> $after | log: $Log"
    exit 3
}
if ($rc -ne 0) { Get-Content -LiteralPath $Log -Tail $Tail }
Write-Output "receipt: $Cmd | exit ${rc}: $last | state: $after | log: $Log"
exit $rc

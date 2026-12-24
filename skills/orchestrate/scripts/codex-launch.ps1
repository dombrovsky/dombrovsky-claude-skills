# Start or resume an independent Codex orchestrator session, and record it in a new run folder.
#
#   codex-launch.ps1 -Runs DIR -PromptFile FILE -Workspace DIR -Sandbox MODE -Model ID -Effort LEVEL
#   codex-launch.ps1 -Runs DIR -PromptFile FILE -Workspace DIR -Model ID -Effort LEVEL -Resume SESSION_ID
#   Optional: -Codex PATH (default: codex on PATH)
#
# The prompt goes to Codex on stdin, so no shell expands or splits it. The script prints
# "run-dir: <path>" at once, "session-id: <id>" as soon as Codex reports it, and "exit-code: <n>"
# at the end. The run folder holds prompt.md, command.txt, events.jsonl, session-id, result.md,
# stderr.log and exit-code. It needs a Codex version with exec --effort (tested: 0.180.0).
param(
    [Parameter(Mandatory)] [string] $Runs,
    [Parameter(Mandatory)] [string] $PromptFile,
    [Parameter(Mandatory)] [string] $Workspace,
    [string] $Sandbox, [string] $Model, [string] $Effort, [string] $Resume,
    [string] $Codex = 'codex'
)
$ErrorActionPreference = 'Stop'
function Fail($message) { [Console]::Error.WriteLine($message); exit 2 }
if (-not (Test-Path -LiteralPath $PromptFile -PathType Leaf)) { Fail 'need -PromptFile' }
if (-not (Test-Path -LiteralPath $Workspace -PathType Container)) { Fail 'need -Workspace' }
if (-not ($Model -and $Effort)) { Fail 'need -Model and -Effort, also to resume' }
if (-not $Resume -and -not $Sandbox) { Fail 'need -Sandbox' }

$Workspace = (Resolve-Path -LiteralPath $Workspace).Path
if ($Resume) { $help = (& $Codex exec resume --help 2>&1 | Out-String) }
else { $help = (& $Codex exec --help 2>&1 | Out-String) }
foreach ($need in '--json', '--output-last-message', '--effort ') {
    if (-not $help.Contains($need)) { Fail "this Codex has no exec $need. Update Codex." }
}

New-Item -ItemType Directory -Force -Path $Runs | Out-Null
$run = Join-Path (Resolve-Path -LiteralPath $Runs).Path ("{0}-{1}" -f [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ'), $PID)
if (Test-Path -LiteralPath $run) { Fail "run folder exists: $run" }
New-Item -ItemType Directory -Path $run | Out-Null
Copy-Item -LiteralPath $PromptFile -Destination (Join-Path $run 'prompt.md')
Write-Output "run-dir: $run"

$result = Join-Path $run 'result.md'
# Resume passes the model and the effort again, so that they never fall back to a default.
if ($Resume) {
    $arguments = @('exec', 'resume', '--json', '-m', $Model, '--effort', $Effort, '-o', $result, $Resume, '-')
} else {
    $arguments = @('exec', '--json', '-m', $Model, '--effort', $Effort, '-s', $Sandbox, '-C', $Workspace, '-o', $result, '-')
}
Set-Content -LiteralPath (Join-Path $run 'command.txt') -Value ("$Codex " + ($arguments -join ' '))

$events = Join-Path $run 'events.jsonl'
$sessionFile = Join-Path $run 'session-id'
$utf8 = [System.Text.UTF8Encoding]::new($false)
$saved = [Console]::InputEncoding, $OutputEncoding
[Console]::InputEncoding = $utf8; $OutputEncoding = $utf8
Push-Location -LiteralPath $Workspace
try {
    $text = [System.IO.File]::ReadAllText((Join-Path $run 'prompt.md'), $utf8)
    $text | & $Codex @arguments 2> (Join-Path $run 'stderr.log') | ForEach-Object {
        [System.IO.File]::AppendAllText($events, $_ + "`n", $utf8)
        if (-not (Test-Path -LiteralPath $sessionFile) -and $_ -match '"type":"thread\.started".*"thread_id":"([^"]+)"') {
            [System.IO.File]::WriteAllText($sessionFile, $Matches[1] + "`n", $utf8)
            Write-Output "session-id: $($Matches[1])"
        }
    }
    $code = $LASTEXITCODE
} finally {
    Pop-Location
    [Console]::InputEncoding, $OutputEncoding = $saved
}
Set-Content -LiteralPath (Join-Path $run 'exit-code') -Value $code
Write-Output "exit-code: $code"
exit $code

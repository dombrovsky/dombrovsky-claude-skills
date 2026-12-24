# Print measured token use per agent of one Codex session, from its rollout files.
#
#   codex-usage.ps1 SESSION_ID [-CodexHome DIR]
#
# Same rules and output as codex-usage.py, which documents them. Needs no Python.
param([Parameter(Mandatory, Position = 0)] [string] $SessionId, [string] $CodexHome)
$ErrorActionPreference = 'Stop'
$U = 'unknown'
$cols = 'input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens'
if ($SessionId -notmatch '^[\w-]+$') { [Console]::Error.WriteLine('need SESSION_ID (letters, digits, - and _)'); exit 2 }
if (-not $CodexHome) { $CodexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' } }
$sessions = Join-Path $CodexHome 'sessions'
if (-not (Test-Path -LiteralPath $sessions -PathType Container)) { [Console]::Error.WriteLine("no sessions folder in $CodexHome"); exit 2 }

function Label($value, $default) {
    $v = if ($value) { [string]$value } else { $default }
    $v = $v -replace '[^\w/.:-]', '_'
    if ($v.Length -gt 80) { $v = $v.Substring(0, 80) }
    $v
}
function FromJson([string] $line) { try { $line | ConvertFrom-Json } catch { $null } }
function FirstRecord($path) {
    $r = [System.IO.StreamReader]::new($path, [System.Text.Encoding]::UTF8)
    try { FromJson $r.ReadLine() } finally { $r.Dispose() }
}
function Num($obj, $key) {
    if ($null -eq $obj) { return $null }
    $v = $obj.$key
    if ($v -is [int] -or $v -is [long] -or $v -is [int64]) { [long]$v } else { $null }
}
function Meta($rec) { if ($rec -and $rec.type -eq 'session_meta' -and $rec.payload) { $rec.payload } else { $null } }
function AgentOf($meta) {
    $spawn = $null
    if ($meta.source -is [pscustomobject] -and $meta.source.subagent -is [pscustomobject]) { $spawn = $meta.source.subagent.thread_spawn }
    $path = if ($meta.agent_path) { $meta.agent_path } elseif ($spawn -and $spawn.agent_path) { $spawn.agent_path } else { $null }
    if ($path) { return Label $path '/root/unknown' }
    if ($meta.id -eq $SessionId -and -not $meta.parent_thread_id) { return '/root' }
    $kind = if ($meta.thread_source) { $meta.thread_source }
            elseif ($meta.source -is [pscustomobject]) { @($meta.source.PSObject.Properties.Name)[0] } else { $meta.source }
    'other:' + (Label $kind 'unknown')
}

$files = @(Get-ChildItem -LiteralPath $sessions -Recurse -File -Filter 'rollout-*.jsonl' |
    Sort-Object { $_.FullName -replace '\\', '/' } -CaseSensitive)
$roots = @($files | Where-Object { $_.Name.EndsWith("-$SessionId.jsonl") })
$rootMeta = if ($roots) { Meta (FirstRecord $roots[0].FullName) } else { $null }
if (-not $rootMeta) { [Console]::Error.WriteLine("no rollout for session $SessionId in $sessions"); exit 1 }
$started = [datetime]::MinValue
$ts = $rootMeta.timestamp
if ($ts -is [datetime]) { $started = $ts.ToUniversalTime().AddSeconds(-60) }
elseif ($ts -is [string] -and $ts.Length -ge 19) {
    $parsed = [datetime]::MinValue
    if ([datetime]::TryParseExact($ts.Substring(0, 19), 'yyyy-MM-ddTHH:mm:ss', [cultureinfo]::InvariantCulture,
            [System.Globalization.DateTimeStyles]'AssumeUniversal,AdjustToUniversal', [ref]$parsed)) { $started = $parsed.AddSeconds(-60) }
}

$rows = [ordered]@{}
$seen = @{}
foreach ($f in $files) {
    $isRoot = $roots.FullName -contains $f.FullName
    if (-not $isRoot -and $f.LastWriteTimeUtc -lt $started) { continue }
    $real = (Resolve-Path -LiteralPath $f.FullName).ProviderPath
    if ($seen.ContainsKey($real)) { continue }
    $meta = Meta (FirstRecord $f.FullName)
    if (-not $meta -or ($meta.session_id -ne $SessionId -and $meta.id -ne $SessionId)) { continue }
    $seen[$real] = $true
    $name = AgentOf $meta
    if (-not $rows.Contains($name)) {
        $rows[$name] = @{ models = [System.Collections.Generic.List[string]]::new(); efforts = [System.Collections.Generic.List[string]]::new()
            events = 0; peak = 0; peakKnown = $true; segments = [System.Collections.Generic.List[object]]::new()
            restarts = 0; compactions = 0; skipped = 0; forked = $false; files = 0 }
    }
    $r = $rows[$name]; $r.files++
    if ($meta.forked_from_id) { $r.forked = $true }
    $prev = $null; $first = $true; $lastLine = $null; $lastRead = $true
    foreach ($line in [System.IO.File]::ReadLines($f.FullName)) {
        if ($first) { $first = $false; continue }
        if (-not $line.Trim()) { continue }
        $lastLine = $line
        $lastRead = $line.Contains('turn_context') -or $line.Contains('token_count') -or $line.Contains('compacted')
        if (-not $lastRead) { continue }
        $rec = FromJson $line
        if ($null -eq $rec) { $r.skipped++; continue }
        $p = $rec.payload
        if ($rec.type -eq 'turn_context' -and $p) {
            foreach ($k in 'model', 'effort') {
                $list = $r["${k}s"]
                if ($p.$k -is [string]) { $v = Label $p.$k $U; if (-not $list.Contains($v)) { $list.Add($v) } }
            }
        } elseif ($rec.type -eq 'compacted') {
            $r.compactions++
        } elseif ($rec.type -eq 'event_msg' -and $p -and $p.type -eq 'token_count' -and $p.info) {
            $total = $p.info.total_token_usage; $last = $p.info.last_token_usage
            $t = Num $total 'total_tokens'
            if ($null -eq $t -or $t -eq $prev) { continue }
            if ($null -eq $prev -or $t -lt $prev) {
                if ($null -ne $prev) { $r.restarts++ }
                $start = @{}
                foreach ($k in $cols) { $a = Num $total $k; $b = Num $last $k; $start[$k] = if ($null -ne $a -and $null -ne $b) { $a - $b } else { $null } }
                $r.segments.Add(@{ start = $start; end = $null })
            }
            $end = @{}; foreach ($k in $cols) { $end[$k] = Num $total $k }
            $r.segments[$r.segments.Count - 1].end = $end
            $prev = $t; $r.events++
            $li = Num $last 'input_tokens'
            if ($null -eq $li) { $r.peakKnown = $false } elseif ($li -gt $r.peak) { $r.peak = $li }
        }
    }
    if (-not $lastRead -and $null -eq (FromJson $lastLine)) { $r.skipped++ }
}

'agent | model | effort | token events | peak input | input | cached | output | reasoning | notes'
$order = @($rows.Keys | Sort-Object @{ e = { $_ -ne '/root' } }, @{ e = { $_.StartsWith('other:') } }, @{ e = { $_ } } -CaseSensitive)
$cells = [ordered]@{}
foreach ($name in $order) {
    $r = $rows[$name]
    $vals = @($r.events)
    $vals += if ($r.events -and $r.peakKnown) { $r.peak } else { $U }
    foreach ($k in $cols) {
        $sum = [long]0; $known = $r.events -gt 0
        foreach ($s in $r.segments) { if ($null -eq $s.end[$k] -or $null -eq $s.start[$k]) { $known = $false } else { $sum += $s.end[$k] - $s.start[$k] } }
        $vals += if ($known) { $sum } else { $U }
    }
    $cells[$name] = $vals
    $notes = @()
    if ($r.files -gt 1) { $notes += "files $($r.files)" }
    foreach ($k in 'restarts', 'compactions', 'skipped') { if ($r[$k]) { $notes += "$k $($r[$k])" } }
    if ($r.forked) { $notes += 'forked, may hold copied history' }
    $m = if ($r.models.Count) { $r.models -join ',' } else { $U }; $e = if ($r.efforts.Count) { $r.efforts -join ',' } else { $U }
    (@($name, $m, $e) + $vals + @($(if ($notes) { $notes -join '; ' } else { '-' }))) -join ' | '
}
$kids = @($cells.Keys | Where-Object { $_.StartsWith('/root/') })
$sum = foreach ($i in 0..5) {
    $col = @($kids | ForEach-Object { $cells[$_][$i] })
    if ($col.Count -eq 0) { 0 } elseif ($col -contains $U) { $U }
    elseif ($i -eq 1) { ($col | Measure-Object -Maximum).Maximum } else { ($col | Measure-Object -Sum).Sum }
}
(@('children', '-', '-') + $sum + @('-')) -join ' | '
$nested = @($kids | Where-Object { $_ -match '^/root/[^/]+/' })
"nested: $(if ($nested) { $nested -join ', ' } else { 'none' })"

# Final checks of runner/run.ps1 (dot-sourced): client logs into the run folder, shot lines vs frames, result lines, exit flag.

# default = the bot library's shot line "<PREFIX> shot <name> code <N>"; a Python-style (?P<code>...) group is accepted too
$DefaultShotPattern = '^\S+ shot \S+ code (?<code>\d+)\b'

function Save-ClientLogs([string]$P, [string]$Out) {
  Copy-Item -LiteralPath (Join-Path $P 'logs\nwclientLog1.txt') -Destination $Out -ErrorAction SilentlyContinue
  Copy-Item -Path (Join-Path $P 'logs\nwengineLog*.txt') -Destination $Out -ErrorAction SilentlyContinue   # script VM errors
}

# every shot line of the bot needs its own code and a sig_<code>.png frame. Returns @{ Verdict = PASS|FAIL|SKIP; Line }
function Test-ShotLines([string]$Out, [string]$Pattern, [string]$BotLog = 'nwclientLog1.txt') {
  if (-not $Pattern) { $Pattern = $DefaultShotPattern }
  $rx = New-Object regex ($Pattern -replace '\(\?P<', '(?<')
  $log = Join-Path $Out $BotLog
  if (-not (Test-Path -LiteralPath $log)) { $log = @(Get-ChildItem -LiteralPath $Out -Recurse -Filter $BotLog -ErrorAction SilentlyContinue | Sort-Object FullName | ForEach-Object { $_.FullName })[0] }
  if (-not $log) { return @{ Verdict = 'SKIP'; Line = "POSTCHECK SKIP missing_shots: no $BotLog under $Out" } }
  $shots = @()
  foreach ($ln in [IO.File]::ReadAllLines($log)) {
    $msg = $ln -replace '^\[[^\]]*\] ?', ''
    $m = $rx.Match($msg)
    if ($m.Success) { $shots += , @([int]$m.Groups['code'].Value, $msg.Substring(0, [Math]::Min(70, $msg.Length))) }
  }
  if (-not $shots) { return @{ Verdict = 'SKIP'; Line = "POSTCHECK SKIP missing_shots: no shot line matches $Pattern" } }
  $frames = @{}
  foreach ($f in Get-ChildItem -LiteralPath $Out -Recurse -Filter 'sig_*.png' -ErrorAction SilentlyContinue) {
    if ($f.BaseName -match '^sig_(\d+)[a-z]?$') { $n = [int]$Matches[1]; $frames[$n] = 1 + [int]$frames[$n] }
  }
  $count = @{}; foreach ($s in $shots) { $count[$s[0]] = 1 + [int]$count[$s[0]] }
  $twice = @($count.Keys | Where-Object { $count[$_] -gt 1 } | Sort-Object)
  # a code shot n times needs n frames; the occurrences after the frames ran out are the ones without a frame
  $seen = @{}; $missing = @()
  foreach ($s in $shots) { $seen[$s[0]] = 1 + [int]$seen[$s[0]]; if ($seen[$s[0]] -gt [int]$frames[$s[0]]) { $missing += "$($s[0]) ($($s[1]))" } }
  if ($twice -or $missing) {
    $parts = @()
    if ($missing) { $parts += "$($missing.Count) of $($shots.Count) shots without a frame: " + ($missing -join '; ') }
    if ($twice) { $parts += 'codes used twice (a later shot overwrites or is saved as the earlier one): ' + (($twice | ForEach-Object { "$_ x$($count[$_])" }) -join ', ') }
    return @{ Verdict = 'FAIL'; Line = 'POSTCHECK FAIL missing_shots: ' + ($parts -join ' | ') }
  }
  @{ Verdict = 'PASS'; Line = "POSTCHECK PASS missing_shots: $($shots.Count) shots, every one with its own code and frame" }
}

# result lines (also appended to the bot log <Out>/<BotLog> with a [runner hh:mm:ss] prefix); returns @{ Fail; Lines }
# InputFailed / InputSkipped: sdl batches or bot requests that failed or were skipped (-Clicks dry sends none: 0, 0)
# BotLog: the log with the bot's lines, nwclientLog1.txt; in server mode the server log slice nwserverLog1.txt
# Touched: $false / '' = not touched; text (where it tripped, user state) or $true = input_touched_user
function Get-RunResult([string]$Out, [string]$Pattern, [bool]$Done, [int]$NCodes, $Touched,
  [int]$InputFailed = 0, [int]$InputSkipped = 0, [string]$ClientExit = '', [string]$ServerFail = '', [string]$BotLog = 'nwclientLog1.txt') {
  $r = Test-ShotLines $Out $Pattern $BotLog
  $lines = @($r.Line); $fail = $r.Verdict -eq 'FAIL'
  if ($Touched) { $fail = $true; $lines += 'FAIL input_touched_user: the test client was the foreground window while input was injected' + $(if ($Touched -is [string]) { " ($Touched)" }) }
  if ($InputFailed -or $InputSkipped) { $fail = $true; $lines += "FAIL input_refused: $InputFailed failed, $InputSkipped skipped" }
  if ($ClientExit) { $fail = $true; $lines += "FAIL client_exited: $ClientExit" }
  if ($ServerFail) { $fail = $true; $lines += "FAIL server: $ServerFail" }
  if (-not $Done) { $fail = $true; $lines += "FAIL runner_done: bot did not signal the end (codes read: $NCodes)" }
  $log = Join-Path $Out $BotLog
  $botFail = @(if (Test-Path -LiteralPath $log) { [IO.File]::ReadAllLines($log) | Where-Object { ($_ -replace '^\[[^\]]*\] ?', '') -match '^\S+ FAIL \S' } })
  if ($botFail) { $fail = $true; $lines += "FAIL bot_checks: $($botFail.Count) FAIL line(s) of the bot in $BotLog" }
  if (Test-Path -LiteralPath $log) { Add-Content -LiteralPath $log ($lines | ForEach-Object { "[runner $(Get-Date -Format 'HH:mm:ss')] $_" }) }
  @{ Fail = $fail; Lines = $lines }
}

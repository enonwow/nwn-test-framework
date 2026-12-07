# Final checks of runner/run.ps1 (dot-sourced): client logs into the run folder, then the verdict: the bot result
# (tools/result_from_log.py), engine and script errors (tools/log_errors.py), shot lines vs frames (tools/shots_check.py),
# input requests vs served requests and frames, the tested module's identity, runner failures. One place: Get-RunResult,
# which writes <Out>\result.txt (first line "RESULT PASS|FAIL ...", then every FAIL line).

$NwntfRepo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Save-ClientLogs([string]$P, [string]$Out) {
  Copy-Item -LiteralPath (Join-Path $P 'logs\nwclientLog1.txt') -Destination $Out -ErrorAction SilentlyContinue
  Copy-Item -Path (Join-Path $P 'logs\nwengineLog*.txt') -Destination $Out -ErrorAction SilentlyContinue   # script VM errors
}

# a framework tool's exit code and output lines (stdout only: stderr stays on the console)
function Invoke-NwntfTool([string]$Name, [string[]]$ToolArgs) {
  $o = @(& $NwntfPython -B (Join-Path $NwntfRepo "tools\$Name") @ToolArgs | ForEach-Object { "$_" })
  @{ Code = $LASTEXITCODE; Lines = $o }
}

function Get-BotLines([string]$Log) {
  if (-not (Test-Path -LiteralPath $Log)) { return @() }
  @([IO.File]::ReadAllLines($Log) | ForEach-Object { $_ -replace '^\[[^\]]*\] ?', '' })
}

# the bot's log prefix: the first word of its last SUMMARY line (StSummary), else STLOG
function Get-BotPrefix([string]$Log) {
  $pre = 'STLOG'
  foreach ($m in Get-BotLines $Log) { if ($m -match '^(\S+) SUMMARY \d+ checks, \d+ FAIL') { $pre = $Matches[1] } }
  $pre
}

# every shot line of the bot needs its own code and a sig_<code>.png frame: tools/shots_check.py, the one implementation
# (also when nothing was read: a missing or empty bot log, a wrong prefix or -ShotPattern is a FAIL). Returns @{ Verdict; Line }
function Test-ShotLines([string]$Out, [string]$Pattern, [string]$BotLog = 'nwclientLog1.txt', [string]$Prefix = '') {
  $log = Join-Path $Out $BotLog
  if (-not $Prefix) { $Prefix = Get-BotPrefix $log }
  $a = @($Out, $log, '--prefix', $Prefix); if ($Pattern) { $a += '--pattern', $Pattern }
  $r = Invoke-NwntfTool shots_check.py $a
  $line = @($r.Lines | Where-Object { $_ -like 'POSTCHECK *' })[-1]
  if (-not $line) { $line = "POSTCHECK FAIL missing_shots: tools/shots_check.py gave no verdict (exit $($r.Code))" }
  @{ Verdict = $(if ($r.Code -eq 0) { 'PASS' } else { 'FAIL' }); Line = $line }
}

# every bot request line "<PREFIX> click <id> <name> at ..." (StClick) needs a request the runner served ($Served: id ->
# name) and its frame click_<id>_<name>.png; requests left in the DB at done and an unreadable DB fail too
function Test-InputRequests([string]$Log, [string]$Out, [string]$Prefix, $Served, [int]$Pending, [string]$DbError) {
  $rx = "^$([regex]::Escape($Prefix)) click (\d+) (\S+) at "
  $asked = @(Get-BotLines $Log | ForEach-Object { if ($_ -match $rx) { "$($Matches[1]) $($Matches[2])" } })
  $unserved = @($asked | Where-Object { $i, $n = $_ -split ' ', 2; -not $Served -or $Served[$i] -ne $n })
  $noFrame = @($asked | ForEach-Object { $i, $n = $_ -split ' ', 2; Get-FrameName click $i $n } | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Out $_)) })
  if ($unserved) { "FAIL input_unserved: $($unserved.Count) of $($asked.Count) bot request(s) not served by the runner (run without -Clicks, or not read): $($unserved -join ', ')" }
  if ($noFrame) { "FAIL missing_click_frame: $($noFrame -join ', ')" }
  if ($Pending) { "FAIL input_pending: $Pending request(s) still queued when the bot signalled done" }
  if ($DbError) { "FAIL input_db_unreadable: $DbError" }
}

# the run's verdict; returns @{ Fail; Lines } and writes <Out>\result.txt. The lines are also appended to the bot log
# <Out>/<BotLog> with a [runner hh:mm:ss] prefix (tools/analysis_check.py reads them there).
# InputFailed / InputSkipped: sdl batches or bot requests that failed or were skipped (-Clicks dry sends none: 0, 0)
# BotLog: the log with the bot's lines, nwclientLog1.txt; in server mode the server log slice nwserverLog1.txt
# Touched: $false / '' = not touched; text (where it tripped, user state) or $true = input_touched_user
# More: Prefix (else from the SUMMARY line), Served / Pending / DbError (input requests), ModSha / BuildId (identity;
#   with BuildId and without Server the client log must hold st_boot's "NWNTF client entered <BuildId>"), Server,
#   FrameFails, Crash (crash report names), Baseline (tools/log_errors.py --baseline)
function Get-RunResult([string]$Out, [string]$Pattern, [bool]$Done, [int]$NCodes, $Touched,
  [int]$InputFailed = 0, [int]$InputSkipped = 0, [string]$ClientExit = '', [string]$ServerFail = '', [string]$BotLog = 'nwclientLog1.txt', [hashtable]$More = @{}) {
  $log = Join-Path $Out $BotLog
  $prefix = if ($More.Prefix) { $More.Prefix } else { Get-BotPrefix $log }
  $r = Test-ShotLines $Out $Pattern $BotLog $prefix
  $lines = @($r.Line)
  if ($Touched) { $lines += 'FAIL input_touched_user: the test client was the foreground window while the bot ran or input was injected' + $(if ($Touched -is [string]) { " ($Touched)" }) }
  if ($InputFailed -or $InputSkipped) { $lines += "FAIL input_refused: $InputFailed failed, $InputSkipped skipped" }
  $lines += @(Test-InputRequests $log $Out $prefix $More.Served ([int]$More.Pending) "$($More.DbError)")
  if ($ClientExit) { $lines += "FAIL client_exited: $ClientExit" }
  if ($More.Crash) { $lines += "FAIL client_crashed: crash report(s) in the profile: $($More.Crash -join ', ')" }
  if ($ServerFail) { $lines += "FAIL server: $ServerFail" }
  if (-not $Done) { $lines += "FAIL runner_done: bot did not signal the end (codes read: $NCodes)" }
  if ($More.FrameFails) { $lines += "FAIL frame_save: $(@($More.FrameFails).Count) frame(s) not saved: $($More.FrameFails -join '; ')" }
  if ($More.ContainsKey('BuildId') -and -not $More.Server) {
    $in = @(Get-BotLines (Join-Path $Out 'nwclientLog1.txt') | ForEach-Object { if ($_ -match '^NWNTF client entered ?(\S*)') { $Matches[1] } })
    if (-not $More.BuildId -or $in -notcontains $More.BuildId) { $lines += "FAIL module_identity: st_boot logged build $(if ($in) { $in -join ', ' } else { 'nothing' }), want $(if ($More.BuildId) { $More.BuildId } else { 'an id (no <Mod>.id)' })" }
  }
  $bot = Invoke-NwntfTool result_from_log.py @($log, '--prefix', $prefix, '--out', (Join-Path $Out 'bot_result.txt'))
  if ($bot.Code -ne 0) { $lines += "FAIL bot_checks: $(@($bot.Lines)[-1])" }
  # a blank engine log or server slice is normal (nothing logged); the bot log's own emptiness is a bot_checks FAIL
  foreach ($f in @(Get-ChildItem -LiteralPath $Out -Filter 'nw*Log*.txt' | Where-Object { [IO.File]::ReadAllText($_.FullName).Trim() } | Sort-Object Name)) {
    $a = @($f.FullName, '--prefix', $prefix); if ($More.Baseline) { $a += '--baseline', $More.Baseline }
    $e = Invoke-NwntfTool log_errors.py $a
    if ($e.Code -ne 0) { $lines += "FAIL log_errors: $($f.Name): $((@($e.Lines | Where-Object { $_ -like 'LOGERR FAIL *' }) | Select-Object -First 10) -join '; ')" }
  }
  $fails = @($lines | Where-Object { $_ -match '^(POSTCHECK )?FAIL ' })
  $verdict = "RESULT $(if ($fails) { 'FAIL' } else { 'PASS' }) fails=$($fails.Count) prefix=$prefix module_sha256=$(if ($More.ModSha) { $More.ModSha } else { '-' }) build=$(if ($More.BuildId) { $More.BuildId } else { '-' })"
  $botFails = @(Get-Content -LiteralPath (Join-Path $Out 'bot_result.txt') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^\S+ FAIL \S' -and $_ -notmatch '^RESULT ' })   # its own RESULT line is not a second verdict
  [IO.File]::WriteAllLines((Join-Path $Out 'result.txt'), [string[]](@($verdict) + $fails + $botFails))
  $lines += $verdict
  if (Test-Path -LiteralPath $log) { Add-Content -LiteralPath $log ($lines | ForEach-Object { "[runner $(Get-Date -Format 'HH:mm:ss')] $_" }) }
  @{ Fail = [bool]$fails; Lines = $lines }
}

# a throw that ends run.ps1 after the run folder was made: result.txt and runner.log still end in a FAIL verdict
# ($Ident: "prefix=.. module_sha256=.. build=..")
function Write-RunnerError([string]$Out, [string]$Msg, [string]$Ident) {
  $old = @(Get-Content -LiteralPath (Join-Path $Out 'result.txt') -ErrorAction SilentlyContinue | Select-Object -Skip 1)
  $fails = @($old) + "FAIL runner_error: $Msg"
  [IO.File]::WriteAllLines((Join-Path $Out 'result.txt'), [string[]](@("RESULT FAIL fails=$($fails.Count) $Ident") + $fails))
  Add-Content -LiteralPath (Join-Path $Out 'runner.log') "ERROR: $Msg", 'RUNNER EXIT 1' -Encoding UTF8
}

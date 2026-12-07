<#
.SYNOPSIS
Runs one in-game test: an own NWN client on an isolated profile, the bot's pixel codes become shots, exit 0 or 1.
.DESCRIPTION
powershell -File runner/run.ps1 -Profile <name> -Module <name> -Mod <file.mod> [-Hak a.hak,b.hak]
  [-LinkHak name,..] [-Tlk name,..] [-Language en] [-Out <dir>] [-Scale 1.3] [-Width 1280 -Height 960] [-X px -Y px]
  [-Timeout 300] [-Clicks dry|sdl] [-SdlPlan plan.json] [-ShotPattern '<regex with (?<code>\d+)>'] [-Diag [-Every 15]]
  [-Frames 40] [-Record 10] [-Baseline <file>] [-Server]
-Server: the client joins the server of nwntf.json's "server" block (+connect) instead of loading -Mod itself; the
  runner starts it when it is not up (deploys -Mod first), joins without OS focus, reads the bot lines from the server
  log slice nwserverLog1.txt and stops only a server it started (skills/nwn-test-server). One run per server address.
Settings come from nwntf.json in the repo root (checked by tools/config.py). A relative -Profile is a name under
profiles_dir; -Out (a folder below runs_dir) defaults to runs_dir\<module>_<profile>_ui<scale>_<w>x<h>; it is emptied
at start only when new, empty or marked by an earlier run (.nwntf-run). -X/-Y default to the test monitor's work area + 20.
-Mod needs its <Mod>.id (tools/make_test_mod.py); the HAKs / custom TLK the module loads must be in the profile. -Timeout
also bounds the wait for the first code when given (default 120 s) and every injector call. -Baseline: accepted
missing_resource lines (tools/log_errors.py --baseline). NWNTF_PYTHON = interpreter.
Pixel code at client (25,25): (255, n*10, 255) n = 1..21 -> sig_<n>.png; (255, n*10, 128) -> sig_1NN.png;
  22 = video film.mp4 (only with -Diag), 23 = burst_<k>.png (one frame without -Diag), 24 = done.
-Clicks dry: one shot click_<id>_<name>.png per bot request, no input. -Clicks sdl: requests become events in this
  client's own SDL queue (input/sdl_input.py), only for a game exe listed in qualified_exe_sha256 (python tools/qualify.py).
The user's mouse, keyboard and focus are never used; the test client in the foreground while the bot runs fails the run.
One run per profile at a time (lock file in the profile). The runner's output is also kept in <Out>\runner.log, whose
last line is "RUNNER EXIT <code>". <Out>\result.txt: "RESULT PASS|FAIL fails=<n> prefix=<P> module_sha256=<hex>
build=<id>", then every FAIL line. Exit 0 = the bot signalled done and its result passed (tools/result_from_log.py),
no engine or script error (tools/log_errors.py), every shot and request with its frame, the tested build entered, no
input failed; otherwise exit 1 with FAIL lines (input_refused, input_unserved, client_exited, runner_done, ...).
#>
param(
  [Parameter(Mandatory = $true)][string]$Profile,
  [Parameter(Mandatory = $true)][string]$Module,
  [Parameter(Mandatory = $true)][string]$Mod,
  [string[]]$Hak = @(), [string[]]$LinkHak = @(), [string[]]$Tlk = @(), [string]$Language = '',
  [string]$Out = '', [string]$Scale = '1.0', [int]$Width = 1280, [int]$Height = 960, [int]$X = [int]::MinValue, [int]$Y = [int]::MinValue,
  [int]$Timeout = 300, [int]$Frames = 40, [int]$Record = 10, [int]$Every = 15, [string]$Baseline = '',
  [ValidateSet('', 'dry', 'sdl')][string]$Clicks = '', [string]$SdlPlan = '', [string]$ShotPattern = '', [switch]$Diag, [switch]$Server
)
$ErrorActionPreference = 'Stop'
# powershell -File passes "a,b" as one string
$Hak = @($Hak -split ',' | Where-Object { $_ }); $LinkHak = @($LinkHak -split ',' | Where-Object { $_ }); $Tlk = @($Tlk -split ',' | Where-Object { $_ })
foreach ($lib in 'win32', 'profile', 'signal', 'clicks', 'postcheck', 'server') { . (Join-Path $PSScriptRoot "lib\$lib.ps1") }
# the module name goes into the client's command line and the SDL identity record unquoted: one plain word
if ($Module -notmatch '^[\w.-]+$' -or $Module.Contains('..')) { throw "-Module is a plain module name (letters, digits, _ . -; no spaces, paths or '..'): $Module" }
if ($Scale -notmatch '^\d(\.\d+)?$') { throw "-Scale is a number like 1.0 or 1.3 (dot, not comma): $Scale" }
$repo = Split-Path -Parent $PSScriptRoot
$cfg = Read-NwntfConfig (Join-Path $repo 'nwntf.json')
Assert-NwntfConfig (Join-Path $repo 'nwntf.json')
$exe = Get-GameExe $cfg
$sha = Get-Sha256 $exe
$inject = $Clicks -eq 'sdl' -or $Server   # server mode presses Play through the injector
if ($inject -and -not (Test-QualifiedExe $sha $cfg) -and $env:NWNTF_QUALIFY_RUN -ne '1') { throw "input injection refused: game exe sha256 $sha is not in qualified_exe_sha256 of nwntf.json (qualify this build with: python tools/qualify.py)" }
$mon = Get-TestMonitor $cfg.test_monitor
if ($X -eq [int]::MinValue) { $X = $mon.WorkingArea.X + 20 }
if ($Y -eq [int]::MinValue) { $Y = $mon.WorkingArea.Y + 20 }
if ($Profile -notmatch '^[\w.-]+$' -or $Profile -match '^\.+$') { throw "-Profile is a folder name under profiles_dir, not a path: $Profile" }   # never a real game home
$P = Join-Path $cfg.profiles_dir $Profile
$P = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($P)   # absolute: nwmain starts in the game folder
if (-not $Out) { $Out = Join-Path $cfg.runs_dir "$Module`_$Profile`_ui$Scale`_${Width}x$Height" }   # per profile: parallel runs
$Out = Resolve-RunFolder $Out $cfg.runs_dir   # absolute: .NET Shot() resolves against the process cwd
$modSha = Get-Sha256 $Mod   # what was tested: in runner.log and result.txt
$modId = if (Test-Path -LiteralPath "$Mod.id") { "$(Get-Content -LiteralPath "$Mod.id" -Raw)".Trim() }   # tools/make_test_mod.py
if ($modId -notmatch '^[0-9a-f]{12}$') { throw "no build id in $Mod.id: build the test module with tools/make_test_mod.py (a run must know which build it tests)" }
$ident = "prefix=- module_sha256=$modSha build=$modId"
if ($Server) { $srv = Get-ServerConfig $cfg $repo $Mod $Out }   # refuses a quote in -Mod / -Out
$lock = Lock-Profile $P; $srvLock = $null; $outReady = $false
trap { Unlock-Profile $lock; Unlock-Profile $srvLock; if ($outReady) { Write-RunnerError $Out "$_" $ident }; break }   # a throw before the client's finally frees profile and server
if ($Server) { $srvLock = Lock-Server $srv $cfg.runs_dir }
Clear-RunFolder $Out; $outReady = $true
. {   # dot-sourced (this scope): every output line also goes to <Out>\runner.log
"game exe sha256 $sha"
"module sha256 $modSha build $modId"
Clear-ProfileState $P
$one = Initialize-Profile $P (Join-Path $PSScriptRoot 'profile-template') $Width $Height $X $Y $Scale $Language
"ui scale $Scale, window ${Width}x$Height at $X,$Y on $($mon.DeviceName) (runner dpi awareness: $NwntfDpi; physical pixels)"
Add-ProfileContent $P $Module $Mod $Hak $LinkHak $Tlk $cfg.nwn_home
if (-not $Server) { Assert-ModuleContent $P $Mod }   # a server sends its HAKs its own way (nwsync or -LinkHak)
if ($Server) { Set-ServerPlayer $srv $P }   # player name and test character
if (-not $Server) { $cdb = Initialize-ClickDb "$P\database" $Clicks $Out } elseif ($srv.database_dir) { $cdb = Initialize-ClickDb $srv.database_dir $Clicks $Out -Shared }
elseif ($Clicks) { throw 'server mode with -Clicks needs server.database_dir (where the server keeps campaign databases)' }
$sdlN = 0; $sdlFail = 0; $sdlSkip = 0; $inputTouched = ''; $sdlParked = $false; $clientExit = ''; $serverFail = ''; $proc = $null; $sv = $null
$served = @{}; $cdbErr = 0; $cdbRun = 0; $cdbDead = ''; $pending = 0; $frameFails = @(); $crash = @()
if ($inject) { Initialize-Sdl $SdlPlan }   # everything that can throw comes before the client starts
$fg0 = [HW]::GetForegroundWindow()
"user foreground before start: $fg0"
$done = $false; $last = 0; $nCodes = 0; $clast = 0
$firstLimit = if ($PSBoundParameters.ContainsKey('Timeout')) { $Timeout } else { 120 }   # an explicit -Timeout also waits for the first code
try {   # the client starts inside the try: any later throw ends in the finally that closes it
  $clientArgs = @('-userdirectory', $P, '+TestNewModule', $Module)
  if ($Server) {
    $sv = @{}; Start-NwntfServer $srv $Mod $Out $sv | Out-Null; $sv.Lines   # made first: the finally sees a half-started server
    if ($sv.Fail) { $serverFail = $sv.Fail; throw "server: $serverFail" }
    $addr = Get-ServerAddress $srv $Out; "server address $addr"
    $clientArgs = @('-userdirectory', $P, '+connect', $addr) + @(if ($srv.password) { '+password', $srv.password })
  }
  $proc = Get-Process -Id ([HW]::StartNoActivate($exe, (($clientArgs | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join ' '), (Split-Path -Parent $exe)))
  "pid $($proc.Id)"
  $t0 = Get-Date
  $sdlStart = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()   # after the start: the injector checks start <= this <= start + 30 s
  $h = [IntPtr]::Zero
  for ($i = 0; $i -lt 60 -and $h -eq [IntPtr]::Zero -and -not $proc.HasExited; $i++) { Start-Sleep -Milliseconds 500; $proc.Refresh(); $h = $proc.MainWindowHandle }
  if ($proc.HasExited) { $clientExit = 'the game client exited before its window appeared'; throw $clientExit }
  if ($h -eq [IntPtr]::Zero) { throw 'no window' }
  [HW]::SetWindowPos($h, [IntPtr]::Zero, $X, $Y, 0, 0, 0x0001 -bor 0x0004 -bor 0x0010) | Out-Null   # NOSIZE|NOZORDER|NOACTIVATE
  $c = New-Object HW+RECT; [HW]::GetClientRect($h, [ref]$c) | Out-Null
  "client $($c.R)x$($c.B)"
  Restore-UserForeground $fg0   # the game may take the foreground while it starts: handed back once, before the bot begins
  if ($Server) {
    $j = Invoke-ServerJoin $sv.Marks[0] $firstLimit $Scale 10 12 $modId; $j.Lines
    if (-not $j.Ok) { $serverFail = if ($j.Fail) { $j.Fail } else { 'the client did not enter the module (join)' }; throw $serverFail }
    $t0 = Get-Date   # the run's limits count from the entry
  }
  $cnext = 0; $nextPeriodic = 20
  while (-not $done -and ((Get-Date) - $t0).TotalSeconds -lt $Timeout) {
    Start-Sleep -Milliseconds 40
    $el = [int]((Get-Date) - $t0).TotalSeconds
    if ($proc.HasExited) { $clientExit = "the game client exited after ${el}s, before the bot signalled done"; break }
    Assert-UserUntouched "while the bot runs (${el}s)"   # every mode: the user's keys must never reach the test client
    if ($Diag -and $el -ge $nextPeriodic) { Save-Frame (Get-FrameName periodic $el) | Out-Null; $nextPeriodic = $el + $Every }   # evidence when no code ever shows
    if ($Clicks -and (Get-Date).Ticks -ge $cnext) { $cnext = (Get-Date).AddMilliseconds(250).Ticks; Invoke-ClickRequests }
    $code = Read-SignalCode
    if ($last -eq 0 -and $code -le 0 -and $el -gt $firstLimit) { "no first signal code within $firstLimit s (signal window not found); stopping"; break }
    if ($code -le 0 -or $code -eq $last) { continue }
    Invoke-SignalCode $code $el
  }
  "finished done=$done after $([int]((Get-Date) - $t0).TotalSeconds)s"
  if ($Clicks -and $done) { $pending = Get-PendingRequests }
} catch { "ERROR: $_" } finally {
  if ($Clicks -eq 'sdl') { "sdl user before client close: $(Get-UserState)" }
  if ($proc) {
    Stop-Client $proc ([bool]$Server)
    Start-Sleep 3
    if ($Clicks -eq 'sdl') { "sdl user after client close (exited $($proc.HasExited)): $(Get-UserState)" }
  }
  Restore-UiScale $P $one
  Save-ClientLogs $P $Out
  $crash = @(Get-ChildItem -LiteralPath "$P\crashreport" -File -Recurse -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
  if ($sv) { Close-NwntfServer $srv $sv $Out }
  Remove-HakCopies $P $Hak
  if ($Clicks) { "click requests: $($served.Count) served, $pending pending, $cdbErr DB read error(s)" }
  $more = @{ Served = $served; Pending = $pending; DbError = $cdbDead; ModSha = $modSha; BuildId = $modId; Server = [bool]$Server; FrameFails = $frameFails; Crash = $crash; Baseline = $Baseline }
  $res = Get-RunResult $Out $ShotPattern $done $nCodes $inputTouched $sdlFail $sdlSkip $clientExit $serverFail $(if ($Server) { 'nwserverLog1.txt' } else { 'nwclientLog1.txt' }) $more
  $res.Lines
  if ($inject) { "sdl: $sdlN batches, $sdlFail failed, $sdlSkip skipped"; Remove-Item $sdlPol, "$P\.nwntf-input-journal.json" -Force -ErrorAction SilentlyContinue; $env:NWNTF_INPUT_POLICY_FILE = $null }
  Unlock-Profile $lock; Unlock-Profile $srvLock
  "out $Out"
}
} | ForEach-Object { $_; Add-Content -LiteralPath "$Out\runner.log" "$_" -Encoding UTF8 }
$exitCode = if ($res -and -not $res.Fail) { 0 } else { 1 }
"RUNNER EXIT $exitCode" | ForEach-Object { $_; Add-Content -LiteralPath "$Out\runner.log" $_ -Encoding UTF8 }   # the last line: a contract (mcp_server)
exit $exitCode

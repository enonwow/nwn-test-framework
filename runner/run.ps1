<#
.SYNOPSIS
Runs one in-game test: an own NWN client on an isolated profile, the bot's pixel codes become shots, exit 0 or 1.
.DESCRIPTION
powershell -File runner/run.ps1 -Profile <name|dir> -Module <name> -Mod <file.mod> [-Hak a.hak,b.hak]
  [-LinkHak name,..] [-Tlk name,..] [-Language en] [-Out <dir>] [-Scale 1.3] [-Width 1280 -Height 960] [-X px -Y px]
  [-Timeout 300] [-Clicks dry|sdl] [-SdlPlan plan.json] [-ShotPattern '<regex with (?<code>\d+)>'] [-Diag [-Every 15]]
Settings come from nwntf.json in the repo root (check with: python tools/doctor.py). A relative -Profile is a name
under profiles_dir; -Out defaults to runs_dir\<module>_ui<scale>_<w>x<h>. -X/-Y default to the test monitor's work area + 20.
Pixel code at client (25,25): (255, n*10, 255) n = 1..21 -> sig_<n>.png; (255, n*10, 128) -> sig_1NN.png;
  22 = video film.mp4 (only with -Diag), 23 = burst_<k>.png (one frame without -Diag), 24 = done.
-Clicks dry: one shot click_<id>_<name>.png per bot request, no input. -Clicks sdl: requests become events in this
  client's own SDL queue (input/sdl_input.py), only for a game exe listed in qualified_exe_sha256 (python tools/qualify.py).
The user's mouse, keyboard and focus are never used. One run per profile at a time (lock file in the profile).
Exit 0 = the bot signalled done and every shot line has a frame; otherwise exit 1 with FAIL lines.
#>
param(
  [Parameter(Mandatory = $true)][string]$Profile,
  [Parameter(Mandatory = $true)][string]$Module,
  [Parameter(Mandatory = $true)][string]$Mod,
  [string[]]$Hak = @(), [string[]]$LinkHak = @(), [string[]]$Tlk = @(), [string]$Language = '',
  [string]$Out = '', [string]$Scale = '1.0', [int]$Width = 1280, [int]$Height = 960, [int]$X = [int]::MinValue, [int]$Y = [int]::MinValue,
  [int]$Timeout = 300, [int]$Frames = 40, [int]$Record = 10, [int]$Every = 15,
  [ValidateSet('', 'dry', 'sdl')][string]$Clicks = '', [string]$SdlPlan = '', [string]$ShotPattern = '', [switch]$Diag
)
$ErrorActionPreference = 'Stop'
# powershell -File passes "a,b" as one string
$Hak = @($Hak -split ',' | Where-Object { $_ }); $LinkHak = @($LinkHak -split ',' | Where-Object { $_ }); $Tlk = @($Tlk -split ',' | Where-Object { $_ })
foreach ($lib in 'win32', 'profile', 'signal', 'clicks', 'postcheck') { . (Join-Path $PSScriptRoot "lib\$lib.ps1") }
$repo = Split-Path -Parent $PSScriptRoot
$cfg = Read-NwntfConfig (Join-Path $repo 'nwntf.json')
$exe = Get-GameExe $cfg
$sha = Get-Sha256 $exe
"game exe sha256 $sha"
if ($Clicks -eq 'sdl' -and -not (Test-QualifiedExe $sha $cfg) -and $env:NWNTF_QUALIFY_RUN -ne '1') { throw "input injection refused: game exe sha256 $sha is not in qualified_exe_sha256 of nwntf.json (qualify this build with: python tools/qualify.py)" }
$mon = Get-TestMonitor $cfg.test_monitor
if ($X -eq [int]::MinValue) { $X = $mon.WorkingArea.X + 20 }
if ($Y -eq [int]::MinValue) { $Y = $mon.WorkingArea.Y + 20 }
if ($Profile -notmatch '^[\w.-]+$' -or $Profile -match '^\.+$') { throw "-Profile is a folder name under profiles_dir, not a path: $Profile" }   # never a real game home
$P = Join-Path $cfg.profiles_dir $Profile
$P = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($P)   # absolute: nwmain starts in the game folder
if (-not $Out) { $Out = Join-Path $cfg.runs_dir "$Module`_ui$Scale`_${Width}x$Height" }
$Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)   # .NET Shot() resolves against the process cwd
$runsRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($cfg.runs_dir).TrimEnd('\') + '\'
if (-not $Out.StartsWith($runsRoot, [StringComparison]::OrdinalIgnoreCase) -or $Out.Contains('..')) { throw "-Out must be a folder under runs_dir ($runsRoot): the run folder is emptied at start" }
$lock = Lock-Profile $P
trap { Unlock-Profile $lock; break }   # a throw before the client's finally frees the profile

$one = Initialize-Profile $P (Join-Path $PSScriptRoot 'profile-template') $Width $Height $X $Y $Scale $Language
"ui scale $Scale, window ${Width}x$Height at $X,$Y on $($mon.DeviceName)"
Add-ProfileContent $P $Module $Mod $Hak $LinkHak $Tlk $cfg.nwn_home
New-Item -ItemType Directory -Force $Out | Out-Null
Remove-Item "$Out\*" -Recurse -Force -ErrorAction SilentlyContinue
$cdb = Initialize-ClickDb $P $Clicks $Out

$fg0 = [HW]::GetForegroundWindow()
"user foreground before start: $fg0"
$nwnBin = Split-Path -Parent $exe
$proc = Get-Process -Id ([HW]::StartNoActivate($exe, "-userdirectory `"$P`" +TestNewModule $Module", $nwnBin))
"pid $($proc.Id)"
$t0 = Get-Date
$sdlN = 0; $sdlFail = 0; $inputTouched = $false; $sdlParked = $false
if ($Clicks -eq 'sdl') {
  $sdlStart = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
  $sdlPol = Join-Path $Out 'sdl_policy.json'
  $pol = @{ version = 1; user_dir = $P; executable_sha256 = $sha; monitor = $mon.DeviceName; enabled = $true }
  if ($mon.Primary) { $pol.allow_primary = $true }   # the injector admits the primary monitor only with this key
  $pol | ConvertTo-Json -Compress | Set-Content $sdlPol -Encoding ASCII
  $env:NWNTF_INPUT_POLICY_FILE = $sdlPol
  $sdlChild = Join-Path $repo 'input\sdl_input.py'
  $plan = if ($SdlPlan) { Get-Content $SdlPlan -Raw | ConvertFrom-Json } else { $null }
}
$done = $false; $last = 0; $nCodes = 0; $clast = 0
try {
  $h = [IntPtr]::Zero
  for ($i = 0; $i -lt 60 -and $h -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 500; $proc.Refresh(); $h = $proc.MainWindowHandle }
  if ($h -eq [IntPtr]::Zero) { throw 'no window' }
  [HW]::SetWindowPos($h, [IntPtr]::Zero, $X, $Y, 0, 0, 0x0001 -bor 0x0004 -bor 0x0010) | Out-Null   # NOSIZE|NOZORDER|NOACTIVATE
  $c = New-Object HW+RECT; [HW]::GetClientRect($h, [ref]$c) | Out-Null
  "client $($c.R)x$($c.B)"
  # the game may still take the foreground while it starts: hand it back once, before the bot begins
  for ($i = 0; $i -lt 15; $i++) {
    if ([HW]::FgPid() -eq [uint32]$proc.Id) { "foreground: the client took it at start; handed back to $fg0 ok=$([HW]::HandBack($fg0))"; break }   # scan-ok: one hand-back after client start
    Start-Sleep -Milliseconds 200
  }
  $cnext = 0; $nextPeriodic = 20
  while (-not $done -and ((Get-Date) - $t0).TotalSeconds -lt $Timeout) {
    Start-Sleep -Milliseconds 40
    $el = [int]((Get-Date) - $t0).TotalSeconds
    if ($Diag -and $el -ge $nextPeriodic) { Save-Frame (Get-FrameName periodic $el) | Out-Null; $nextPeriodic = $el + $Every }   # evidence when no code ever shows
    if ($Clicks -and (Get-Date).Ticks -ge $cnext) { $cnext = (Get-Date).AddMilliseconds(250).Ticks; Invoke-ClickRequests }
    $code = Read-SignalCode
    if ($last -eq 0 -and $code -le 0 -and $el -gt 120) { "no first signal code within 120 s (signal window not found); stopping instead of waiting for -Timeout"; break }
    if ($code -le 0 -or $code -eq $last) { continue }
    Invoke-SignalCode $code $el
  }
  "finished done=$done after $([int]((Get-Date) - $t0).TotalSeconds)s"
} catch { "ERROR: $_" } finally {
  if ($Clicks -eq 'sdl') { "sdl user before client close: $(Get-UserState)" }
  $proc.Refresh(); if (-not $proc.HasExited -and $proc.Path -like '*nwmain.exe') { $proc.CloseMainWindow() | Out-Null; Start-Sleep 2; if (-not $proc.HasExited) { $proc.Kill() } }
  Start-Sleep 3
  if ($Clicks -eq 'sdl') { "sdl user after client close (exited $($proc.HasExited)): $(Get-UserState)" }
  Restore-UiScale $P $one
  Save-ClientLogs $P $Out
  Remove-HakCopies $P $Hak
  $res = Get-RunResult $Out $ShotPattern $done $nCodes $inputTouched
  $res.Lines
  if ($Clicks -eq 'sdl') { "sdl: $sdlN batches, $sdlFail failed"; Remove-Item $sdlPol, "$P\.nwntf-input-journal.json" -Force -ErrorAction SilentlyContinue; $env:NWNTF_INPUT_POLICY_FILE = $null }
  Unlock-Profile $lock
  "out $Out"
}
if ($res.Fail) { exit 1 }
exit 0

<#
.SYNOPSIS
Runs the capability suite once and writes skills/nwn-test/references/capabilities.md.
.DESCRIPTION
powershell -ExecutionPolicy Bypass -File suites/capability/run_suite.ps1 -Module <src.mod> [-Clicks sdl|dry] [-Profile capability] [-Timeout 600] [-Out <dir>]
Builds the test copy (tools/make_test_mod.py) into <runs_dir>\mods\cap.mod, runs runner/run.ps1 once (-Out: its run folder, default the runner's), judges it with
tools/result_from_log.py, then writes the matrix with gen_caps.py. Only -Clicks sdl writes the committed
capabilities.md; a dry run writes capabilities.md into its run folder. The run-level rows come from the runner output of this same run.
Uses only the framework's public interface. Exit 0 when nothing failed (build, runner, bot checks, generator).
#>
param(
  [Parameter(Mandatory = $true)][string]$Module,
  [ValidateSet('sdl', 'dry')][string]$Clicks = 'sdl',
  [string]$Profile = 'capability',
  [int]$Timeout = 600,
  [string]$Out = ''
)
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$cfgJson = & python -B (Join-Path $repo 'tools\config.py')
if ($LASTEXITCODE -ne 0) { "SUITE FAIL config: $cfgJson"; exit 1 }
$mod = Join-Path ((($cfgJson -join "`n") | ConvertFrom-Json).runs_dir) 'mods\cap.mod'
New-Item -ItemType Directory -Force (Split-Path -Parent $mod) | Out-Null

$bots = @(Get-ChildItem (Join-Path $PSScriptRoot '*.nss') | ForEach-Object { '--bot'; $_.FullName })
& python -B (Join-Path $repo 'tools\make_test_mod.py') --module $Module @bots --entry cap_main --out $mod
if ($LASTEXITCODE -ne 0) { 'SUITE FAIL make_test_mod'; exit 1 }

$runner = Join-Path $repo 'runner\run.ps1'
$lines = @(& powershell -NoProfile -ExecutionPolicy Bypass -File $runner -Profile $Profile -Module cap -Mod $mod `
    -Clicks $Clicks -Timeout $Timeout @(if ($Out) { '-Out', $Out }) 2>&1 | ForEach-Object { "$_" })
$runExit = $LASTEXITCODE
$lines
$outDir = ($lines | Where-Object { $_ -like 'out *' } | Select-Object -Last 1) -replace '^out ', ''
$sha = ($lines | Where-Object { $_ -like 'game exe sha256 *' } | Select-Object -First 1) -replace '^game exe sha256 ', ''
if (-not $outDir -or -not $sha) { 'SUITE FAIL no run folder or exe sha256 in the runner output'; exit 1 }
$log = Join-Path $outDir 'nwclientLog1.txt'
& python -B (Join-Path $repo 'tools\result_from_log.py') $log --prefix CAP
$resExit = $LASTEXITCODE

# run-level rows, from this run's runner output only
$text = $lines -join "`n"
$shotOk = ($text -match 'POSTCHECK PASS missing_shots') -and (Test-Path (Join-Path $outDir 'sig_1.png'))
$rows = @(
  $(if ($shotOk) { 'run_shot_on_signal=PASS:sig_1.png saved, POSTCHECK PASS missing_shots' }
    else { 'run_shot_on_signal=FAIL:no sig_1.png or POSTCHECK not PASS' }),
  $(if ($text -match 'finished done=True') { 'run_done_code=PASS:runner saw the done code' }
    else { 'run_done_code=FAIL:runner did not see the done code' }),
  $(if ($text -match 'took it at start; not handed back') { 'run_no_focus_start=FAIL:client took the foreground at start and kept it' }
    elseif ($text -match 'took it at start') { 'run_no_focus_start=UNSUPPORTED:client took the foreground at start, runner handed it back' }
    else { 'run_no_focus_start=PASS:client did not take the foreground' }),
  $(if ($Clicks -ne 'sdl') { 'run_no_peripherals=NOT_RUN:no input in a dry run' }
    elseif ($text -match 'input_touched_user') { 'run_no_peripherals=FAIL:runner reported input_touched_user' }
    else { 'run_no_peripherals=PASS:sdl input only, no input_touched_user' })
)
$runArgs = @($rows | ForEach-Object { '--run'; $_ })
# the setup the matrix is proven for: runner line "ui scale S, window WxH ...", exe version, doctor's display scale WARN
if ($text -match 'ui scale (\S+), window (\d+x\d+)') { $runArgs += '--ui-scale', $Matches[1], '--window', $Matches[2] }
$cfg = ($cfgJson -join "`n") | ConvertFrom-Json
$ver = (Get-Item (Join-Path $cfg.nwn_root 'bin\win32\nwmain.exe')).VersionInfo.FileVersion
if ($ver) { $runArgs += '--game-version', $ver }
$doc = (& python -B (Join-Path $repo 'tools\doctor.py') 2>&1) -join "`n"
if ($doc -match 'display scale (\d+)%') { $runArgs += '--display-scale', "$($Matches[1])%" }
elseif ($doc -match 'DOCTOR (PASS|WARN) test_monitor') { $runArgs += '--display-scale', '100%' }
$caps = if ($Clicks -eq 'sdl') { Join-Path $repo 'skills\nwn-test\references\capabilities.md' } else { Join-Path $outDir 'capabilities.md' }
& python -B (Join-Path $PSScriptRoot 'gen_caps.py') $log --exe-sha $sha --out $caps @runArgs
$genExit = $LASTEXITCODE

if ($runExit -ne 0 -or $resExit -ne 0 -or $genExit -ne 0) {
  "SUITE FAIL runner=$runExit result=$resExit generator=$genExit matrix=$caps"
  exit 1
}
"SUITE PASS matrix=$caps"
exit 0

<#
.SYNOPSIS
In-game fault injection: every case of tests/faults/cases.json must fail the way it says.
.DESCRIPTION
powershell -ExecutionPolicy Bypass -File tests/faults/run_all.ps1 -Module <src.mod> [-Profile faults] [-Case name,..] [-Out <dir>]
Per case: a test copy of -Module with the case's bots (tools/make_test_mod.py) and one run of runner/run.ps1 (-Clicks
and -Timeout from the case) into <Out>\<case> (-Out: a folder below runs_dir, default runs_dir\faults). The case holds
when the runner's exit code equals "exit" and every regex of "expect" matches a line of the runner output or of the
run's result.txt (the runner's verdict). Case keys that plant a fault outside the bot: "id" (the test copy's .id is
overwritten: the client logs another build), "old_out" (the run folder holds a file and no .nwntf-run marker: refused
before the client starts), "add_hak" (module.ifo names a HAK the run does not give: refused before the client starts;
tests/faults/add_hak.py). Prints "FAULT PASS|FAIL <name>"; exit 1 when any case does not hold.
Cases with "clicks": "sdl" need a game exe listed in qualified_exe_sha256.
#>
param(
  [Parameter(Mandatory = $true)][string]$Module,
  [string]$Profile = 'faults',
  [string[]]$Case = @(),
  [string]$Out = ''
)
$ErrorActionPreference = 'Continue'   # native stderr lines are collected, not thrown
$Case = @($Case -split ',' | Where-Object { $_ })
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Module = (Resolve-Path -LiteralPath $Module).Path
$cfgText = (& python -B (Join-Path $repo 'tools\config.py')) -join "`n"
if ($LASTEXITCODE -ne 0) { "FAULT FAIL config: $cfgText"; exit 1 }
$runs = if ($Out) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out) } else { Join-Path ($cfgText | ConvertFrom-Json).runs_dir 'faults' }
New-Item -ItemType Directory -Force $runs | Out-Null
$cases = Get-Content -Raw (Join-Path $PSScriptRoot 'cases.json') | ConvertFrom-Json
$bad = 0; $n = 0

foreach ($c in $cases) {
  if ($Case -and $Case -notcontains $c.name) { continue }
  $n++
  $mod = Join-Path $runs "ft_$($c.name).mod"
  $out = Join-Path $runs $c.name
  $make = @((Join-Path $repo 'tools\make_test_mod.py'), '--module', $Module, '--entry', $c.entry, '--out', $mod)
  foreach ($b in $c.bots) { $make += @('--bot', (Join-Path $repo $b)) }
  $mk = (& python -B @make 2>&1 | ForEach-Object { "$_" }) -join "`n"
  if ($LASTEXITCODE -ne 0) { "FAULT FAIL $($c.name) : build failed: $mk"; $bad++; continue }
  if ($c.id) { Set-Content -LiteralPath "$mod.id" $c.id -Encoding ASCII }
  if ($c.add_hak) { & python -B (Join-Path $PSScriptRoot 'add_hak.py') $mod $c.add_hak | Out-Null }
  if ($c.old_out) {
    New-Item -ItemType Directory -Force $out | Out-Null
    Remove-Item -LiteralPath (Join-Path $out '.nwntf-run') -Force -ErrorAction SilentlyContinue
    Set-Content -LiteralPath (Join-Path $out 'old_evidence.txt') 'a file of an earlier run'
  }

  $run = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $repo 'runner\run.ps1'),
    '-Profile', $Profile, '-Module', "ft_$($c.name)", '-Mod', $mod, '-Out', $out)
  if ($c.clicks) { $run += @('-Clicks', $c.clicks) }
  if ($c.timeout) { $run += @('-Timeout', "$($c.timeout)") }
  $text = @(& powershell @run 2>&1 | ForEach-Object { "$_" })
  $code = $LASTEXITCODE
  $res = Join-Path $out 'result.txt'
  if (-not $c.old_out -and (Test-Path -LiteralPath $res)) { $text += @(Get-Content -LiteralPath $res) }
  if ($c.old_out -and -not (Test-Path -LiteralPath (Join-Path $out 'old_evidence.txt'))) { $text += 'old_folder: the old file was deleted' ; $code = -1 }
  $miss = @(@($c.expect) | Where-Object { $e = $_; -not @($text | Where-Object { $_ -match $e }).Count })
  if ($code -eq [int]$c.exit -and -not $miss) { "FAULT PASS $($c.name)" }
  else {
    $bad++
    "FAULT FAIL $($c.name) : exit $code (want $($c.exit)), missing: $(if ($miss) { $miss -join ' ; ' } else { '-' })"
    $text | Select-Object -Last 15 | ForEach-Object { "  $_" }
  }
}
if ($n -eq 0) { "FAULT FAIL no case selected"; exit 1 }
"FAULT SUMMARY $n cases, $bad FAIL"
if ($bad) { exit 1 }
exit 0

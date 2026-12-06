<#
.SYNOPSIS
In-game fault injection: every case of tests/faults/cases.json must fail the way it says.
.DESCRIPTION
powershell -ExecutionPolicy Bypass -File tests/faults/run_all.ps1 -Module <src.mod> [-Profile faults] [-Case name,..]
Per case: a test copy of -Module with the case's bots (tools/make_test_mod.py), one run of runner/run.ps1
(-Clicks and -Timeout from the case), then tools/result_from_log.py and tools/log_errors.py on the run's logs.
The case holds when the runner exit code equals "exit" and the regex "expect" matches the runner output,
result.txt or the log_errors output. Prints "FAULT PASS|FAIL <name>"; exit 1 when any case does not hold.
Cases with "clicks": "sdl" need a game exe listed in qualified_exe_sha256.
#>
param(
  [Parameter(Mandatory = $true)][string]$Module,
  [string]$Profile = 'faults',
  [string[]]$Case = @()
)
$ErrorActionPreference = 'Continue'   # native stderr lines are collected, not thrown
$Case = @($Case -split ',' | Where-Object { $_ })
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Module = (Resolve-Path -LiteralPath $Module).Path
$cfgText = (& python -B (Join-Path $repo 'tools\config.py')) -join "`n"
if ($LASTEXITCODE -ne 0) { "FAULT FAIL config: $cfgText"; exit 1 }
$runs = Join-Path ($cfgText | ConvertFrom-Json).runs_dir 'faults'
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

  $run = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $repo 'runner\run.ps1'),
    '-Profile', $Profile, '-Module', "ft_$($c.name)", '-Mod', $mod, '-Out', $out)
  if ($c.clicks) { $run += @('-Clicks', $c.clicks) }
  if ($c.timeout) { $run += @('-Timeout', "$($c.timeout)") }
  $text = @(& powershell @run 2>&1 | ForEach-Object { "$_" })
  $code = $LASTEXITCODE

  $log = Join-Path $out 'nwclientLog1.txt'
  if (Test-Path -LiteralPath $log) {
    $text += @(& python -B (Join-Path $repo 'tools\result_from_log.py') $log --prefix FAULT 2>&1 | ForEach-Object { "$_" })
    $res = Join-Path $out 'result.txt'
    if (Test-Path -LiteralPath $res) { $text += @(Get-Content -LiteralPath $res) }
  }
  foreach ($l in @(Get-ChildItem -LiteralPath $out -Filter 'nw*Log*.txt' -ErrorAction SilentlyContinue)) {
    $text += @(& python -B (Join-Path $repo 'tools\log_errors.py') $l.FullName --prefix FAULT 2>&1 | ForEach-Object { "$_" })
  }
  $found = @($text | Where-Object { $_ -match $c.expect }).Count -gt 0
  if ($code -eq [int]$c.exit -and $found) { "FAULT PASS $($c.name)" }
  else {
    $bad++
    "FAULT FAIL $($c.name) : exit $code (want $($c.exit)), expect '$($c.expect)' $(if ($found) { 'found' } else { 'missing' })"
    $text | Select-Object -Last 15 | ForEach-Object { "  $_" }
  }
}
if ($n -eq 0) { "FAULT FAIL no case selected"; exit 1 }
"FAULT SUMMARY $n cases, $bad FAIL"
if ($bad) { exit 1 }
exit 0

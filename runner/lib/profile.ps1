# Config, monitor, game exe, profile and lock helpers for runner/run.ps1 (dot-sourced).
$NwntfKeys = @('nwn_root', 'nwn_home', 'script_compiler', 'test_monitor', 'qualified_exe_sha256', 'profiles_dir', 'runs_dir')

# nwntf.json from the repo root; relative profiles_dir / runs_dir and server paths are taken from the file's folder
# (as tools/config.py does)
function Read-NwntfConfig([string]$Path) {
  $hint = 'check the setup with: python tools/doctor.py'
  if (-not (Test-Path -LiteralPath $Path)) { throw "config not found: $Path (copy nwntf.example.json to nwntf.json and fill it in; $hint)" }
  try { $c = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json } catch { throw "config is not valid JSON: $Path ($hint)" }
  if ($null -eq $c) { throw "config is empty: $Path ($hint)" }
  foreach ($k in $NwntfKeys) {
    if ($null -eq $c.PSObject.Properties[$k]) { throw "config key missing: $k in $Path ($hint)" }
    if ($k -ne 'qualified_exe_sha256' -and -not "$($c.$k)") { throw "config key empty: $k in $Path ($hint)" }
  }
  $root = Split-Path -Parent ((Resolve-Path -LiteralPath $Path).Path)
  foreach ($k in 'profiles_dir', 'runs_dir') { if (-not [IO.Path]::IsPathRooted($c.$k)) { $c.$k = Join-Path $root $c.$k } }
  if ($c.server) {
    foreach ($k in 'module_dir', 'database_dir', 'character', 'cdkey') { if ($c.server.$k -and -not [IO.Path]::IsPathRooted($c.server.$k)) { $c.server.$k = Join-Path $root $c.server.$k } }
    if ($c.server.logs) { $c.server.logs = @($c.server.logs | ForEach-Object { if ([IO.Path]::IsPathRooted($_)) { $_ } else { Join-Path $root $_ } }) }
  }
  $c
}

# tools/config.py, the one validator of nwntf.json, also refuses runs_dir / profiles_dir that are drive roots, overlap
# each other or overlap the game folders (the runner empties folders under them)
function Assert-NwntfConfig([string]$Path) {
  $o = @(& $NwntfPython -B (Join-Path $NwntfRepo 'tools\config.py') --config $Path) -join "`n"
  if ($LASTEXITCODE) { throw $o.Trim() }
}

# test_monitor: "primary" or a display device name such as \\.\DISPLAY2
function Get-TestMonitor([string]$Name) {
  $all = [System.Windows.Forms.Screen]::AllScreens
  if (-not $Name -or $Name -eq 'primary') { $m = @($all | Where-Object { $_.Primary }) } else { $m = @($all | Where-Object { $_.DeviceName -eq $Name }) }
  if (-not $m) { throw "test_monitor '$Name' not found; displays: $(@($all | ForEach-Object { $_.DeviceName }) -join ', ') (check the setup with: python tools/doctor.py)" }
  $m[0]
}

function Get-GameExe($Cfg) {
  $exe = Join-Path $Cfg.nwn_root 'bin\win32\nwmain.exe'
  if (-not (Test-Path -LiteralPath $exe)) { throw "game exe not found: $exe (config key nwn_root; check the setup with: python tools/doctor.py)" }
  $exe
}

function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }

function Test-QualifiedExe([string]$Sha, $Cfg) { @($Cfg.qualified_exe_sha256 | ForEach-Object { "$_".ToLowerInvariant() }) -contains $Sha }

# one run per profile: a lock file opened exclusively and deleted on close (also when the process dies); a leftover file
# that nobody holds open is removed and taken. $Busy: the refusal text (Lock-Server uses the same lock)
function Lock-Profile([string]$P, [string]$Busy = 'profile in use by another run') {
  New-Item -ItemType Directory -Force $P | Out-Null
  $f = Join-Path $P '.nwntf.lock'
  $open = { New-Object IO.FileStream($f, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::Read, 4096, [IO.FileOptions]::DeleteOnClose) }
  try { $s = & $open } catch {
    try { Remove-Item -LiteralPath $f -Force -ErrorAction Stop } catch { throw "${Busy}: $P (lock $f)" }
    try { $s = & $open } catch { throw "${Busy}: $P (lock $f)" }
  }
  $b = [Text.Encoding]::ASCII.GetBytes("pid $PID`r`n"); $s.Write($b, 0, $b.Length); $s.Flush()
  $s
}

function Unlock-Profile($Lock) { if ($Lock) { $Lock.Dispose() } }

# profile from runner/profile-template on first use; window size, position, UI scale and language patched per run.
# Returns the UI scale found before the patch (the game rewrites settings.tml; the run restores it).
function Initialize-Profile([string]$P, [string]$Template, [int]$Width, [int]$Height, [int]$X, [int]$Y, [string]$Scale, [string]$Language) {
  if (-not (Test-Path "$P\settings.tml")) {
    New-Item -ItemType Directory -Force "$P\hak", "$P\modules", "$P\localvault" | Out-Null
    Copy-Item "$Template\settings.tml" $P
  }
  New-Item -ItemType Directory -Force "$P\hak", "$P\modules", "$P\tlk" | Out-Null
  $st = Get-Content "$P\settings.tml" -Raw
  $st = $st -replace '(\[graphics\.window\.windowed\][\s\S]*?height = )\d+', "`${1}$Height" -replace '(\[graphics\.window\.windowed\][\s\S]*?width = )\d+', "`${1}$Width"
  $st = $st -replace '(position\][\s\S]*?x = )-?\d+', "`${1}$X" -replace '(position\][\s\S]*?y = )-?\d+', "`${1}$Y"
  if (([regex]::Matches($st, '(?m)^\tscale = ')).Count -ne 1) { throw "ui scale line not found once in $P\settings.tml" }
  $one = ([regex]::Match($st, '(?m)^\tscale = ([0-9.]+)')).Groups[1].Value
  $st = $st -replace '(?m)^(\tscale = )[0-9.]+', "`${1}$Scale"
  if ($Language) { $st = [regex]::Replace($st, '(\[game\.language\][^\[]*?override = )"[a-z]*"', "`${1}`"$Language`"") }
  Set-Content "$P\settings.tml" $st -NoNewline
  $one
}

# data a module or the game writes during a run (campaign DBs, character vaults, saves, unpacked module copies) goes
# before every run, so no check passes on an earlier run's data. Kept: settings.tml, nwn.ini, nwnplayer.ini,
# cryptographic_secret (made at first start), caches, nwsync, modules/hak/tlk/override/development content.
# crashreport: a report found after the run is this run's crash (FAIL client_crashed). The input journal of an earlier
# run (input/sdl_admission.py) goes too: a stale entry must not block or admit this run's requests.
$ProfileStateDirs = @('database', 'localvault', 'servervault', 'saves', 'currentgame', 'temp', 'tempclient', 'dmvault', 'crashreport')
function Clear-ProfileState([string]$P) {
  Remove-Item -LiteralPath (Join-Path $P '.nwntf-input-journal.json') -Force -ErrorAction SilentlyContinue
  foreach ($d in $ProfileStateDirs) {
    $f = Join-Path $P $d
    if (-not (Test-Path -LiteralPath $f)) { continue }
    if ((Get-Item -LiteralPath $f -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "profile folder $f is a link: not cleaned (make it a plain folder)" }
    Clear-Folder $f
  }
  "profile state cleared: $($ProfileStateDirs -join ', ')"
}

# empties a folder; a link inside (junction, symlink) is removed itself, never followed into its target
function Clear-Folder([string]$Dir) {
  foreach ($i in Get-ChildItem -LiteralPath $Dir -Force) {
    if ($i.PSIsContainer -and -not ($i.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Clear-Folder $i.FullName }
    if ($i.PSIsContainer) { [IO.Directory]::Delete($i.FullName, $false) } else { $i.Attributes = 'Normal'; [IO.File]::Delete($i.FullName) }
  }
}

function Restore-UiScale([string]$P, [string]$One) {
  ((Get-Content "$P\settings.tml" -Raw) -replace '(?m)^(\tscale = )[0-9.]+', "`${1}$One") | Set-Content "$P\settings.tml" -NoNewline
}

# one profile entry made again every run: the old entry is removed first, so a copy never writes through an earlier
# hard link into the user's file (removing a link leaves its source alone) and a stale entry is never reused
function Set-ProfileEntry([string]$Src, [string]$Dest, [switch]$Link) {
  if ((Resolve-Path -LiteralPath $Src).Path -eq $Dest) { return }   # the source already is the entry
  if (Test-Path -LiteralPath $Dest) { Remove-Item -LiteralPath $Dest -Force }
  if (-not $Link) { Copy-Item -LiteralPath $Src $Dest; return }
  try { New-Item -ItemType HardLink -Path $Dest -Target $Src -ErrorAction Stop | Out-Null }
  catch { throw "cannot hard-link $Src into the profile ($($_.Exception.Message)): a hard link needs profiles_dir on the volume of nwn_home; use -Hak <file> to copy a HAK instead" }
}

# the HAKs and custom TLK module.ifo names (tools/make_test_mod.py --content) must be in the profile before the client
# starts: given by -Hak / -LinkHak / -Tlk or left there by an earlier run. Else the client fails late and unclearly.
function Assert-ModuleContent([string]$P, [string]$Mod) {
  $line = "$(@(& $NwntfPython -B (Join-Path $NwntfRepo 'tools\make_test_mod.py') --content $Mod)[-1])"
  if ($line -notmatch '^CONTENT haks=(\S+) tlk=(\S+)$') { throw "cannot read the HAK / TLK list of ${Mod}: $line" }
  $haks = @($Matches[1] -split ',' | Where-Object { $_ -ne '-' }); $tlk = $Matches[2]
  $miss = @($haks | Where-Object { -not (Test-Path -LiteralPath "$P\hak\$_.hak") } | ForEach-Object { "hak $_" })
  if ($tlk -ne '-' -and -not (Test-Path -LiteralPath "$P\tlk\$tlk.tlk")) { $miss += "tlk $tlk" }
  if ($miss) { throw "the module loads $($miss -join ', ') but the profile has no such file: give them with -Hak <file>, -LinkHak <name> or -Tlk <name>" }
  "module content in the profile: $line"
}

# -Out: a folder below runs_dir, never runs_dir itself, no path part ending in a dot or space (Windows drops them, so
# "<runs_dir>\." or "<runs_dir>\x " would name another folder). Returns the full path.
function Resolve-RunFolder([string]$Out, [string]$RunsDir) {
  $root = [IO.Path]::GetFullPath($RunsDir).TrimEnd('\')
  $bad = @($Out -split '[\\/]' | Where-Object { $_ -match '[. ]$' })
  $full = [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)).TrimEnd('\')
  if ($bad -or -not $full.StartsWith("$root\", [StringComparison]::OrdinalIgnoreCase)) { throw "-Out must be a folder below runs_dir ($root), not runs_dir itself, with no path part ending in '.' or ' ': $Out (the run folder is emptied at start)" }
  $full
}

# empties the run folder only when it is new, empty or marked by this runner (.nwntf-run); a folder of anything else
# is refused, never emptied. Anything left after emptying (a file another process holds open) stops the run, so an
# old frame can never pass for a new one.
function Clear-RunFolder([string]$Out) {
  $mark = Join-Path $Out '.nwntf-run'
  if (Test-Path -LiteralPath $Out) {
    if ((Get-Item -LiteralPath $Out -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "-Out is a link: $Out (pick a plain folder under runs_dir)" }
    if (@(Get-ChildItem -LiteralPath $Out -Force).Count -and -not (Test-Path -LiteralPath $mark -PathType Leaf)) { throw "-Out $Out is not empty and has no .nwntf-run marker: not a run folder of this runner, so it is not emptied (pick a new folder, or empty it yourself)" }
    try { Clear-Folder $Out } catch { }   # what could not go is named below
  } else { New-Item -ItemType Directory -Force $Out | Out-Null }
  [IO.File]::WriteAllText($mark, "nwn-test-framework run folder: emptied by runner/run.ps1 at the start of every run`r`n")
  $left = @(Get-ChildItem -LiteralPath $Out -Force | Where-Object { $_.Name -ne '.nwntf-run' } | ForEach-Object { $_.Name })
  if ($left) { throw "run folder not emptied, still there: $($left -join ', ') (held open by another process?): $Out" }
}

# module and -Hak copied; -LinkHak / -Tlk hard-linked from nwn_home (read only, no large copies)
function Add-ProfileContent([string]$P, [string]$Module, [string]$Mod, [string[]]$Hak, [string[]]$LinkHak, [string[]]$Tlk, [string]$NwnHome) {
  Set-ProfileEntry $Mod "$P\modules\$Module.mod"
  foreach ($h in $Hak) { Set-ProfileEntry $h (Join-Path "$P\hak" (Split-Path $h -Leaf)) }
  foreach ($h in $LinkHak) {
    Set-ProfileEntry (Join-Path $NwnHome "hak\$h.hak") "$P\hak\$h.hak" -Link
    # a server names a HAK by its resref (16 characters at most): a longer name is looked up cut
    if ($h.Length -gt 16) { Set-ProfileEntry (Join-Path $NwnHome "hak\$h.hak") "$P\hak\$($h.Substring(0, 16)).hak" -Link }
  }
  foreach ($t in $Tlk) { Set-ProfileEntry (Join-Path $NwnHome "tlk\$t.tlk") "$P\tlk\$t.tlk" -Link }
  Remove-Item "$P\logs\*" -Force -ErrorAction SilentlyContinue
}

# The client at the end of a run. Server mode ends it at once: WM_CLOSE while joined crashes nwmain 89.8193.37 on its way
# out (a crash report on every server run); the vault is on the server, so nothing is lost.
function Stop-Client($Proc, [bool]$Kill) {
  $Proc.Refresh(); if ($Proc.HasExited -or $Proc.Path -notlike '*nwmain.exe') { return }
  if (-not $Kill) { $Proc.CloseMainWindow() | Out-Null; Start-Sleep 2; $Proc.Refresh() }
  if (-not $Proc.HasExited) { $Proc.Kill(); $Proc.WaitForExit(5000) | Out-Null }
}
# -Hak copies go after the run (made again by every run). Not hard links: a later copy onto a link would write into the source.
function Remove-HakCopies([string]$P, [string[]]$Hak) {
  foreach ($h in $Hak) { $c = Join-Path "$P\hak" (Split-Path $h -Leaf); if ((Resolve-Path $h -ErrorAction SilentlyContinue).Path -ne $c) { Remove-Item -LiteralPath $c -Force -ErrorAction SilentlyContinue } }
}

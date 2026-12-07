# Offline tests of runner/ (no game). usage: powershell -ExecutionPolicy Bypass -File tests/runner/run_tests.ps1
# Prints PASS|FAIL <name> per test; exit 1 on any FAIL.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
foreach ($lib in 'win32', 'profile', 'signal', 'clicks', 'postcheck', 'server') { . (Join-Path $root "runner\lib\$lib.ps1") }
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('nwntf-runner-tests-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $tmp | Out-Null
$script:fails = 0

# a test body returns $true or a failure message
function T([string]$Name, [scriptblock]$Body) {
  try { $r = @(& $Body)[-1] } catch { $r = "threw: $_" }
  if ($r -eq $true) { "PASS $Name" } else {
    "FAIL $Name : $r"; $script:fails++
    if ($env:GITHUB_ACTIONS) { "::error title=$Name::$((("$r") -replace '\s+', ' '))" }   # readable without the job log
  }
}
# '(cond) -or "msg"' is always $true in PowerShell: a body ends with '(cond) | Test-Ok "msg"' instead
function Test-Ok([string]$Msg) { process { if ($_) { $true } else { $Msg } } }
function Get-ThrowText([scriptblock]$Body) { try { & $Body | Out-Null; '' } catch { "$_" } }
function New-Config([hashtable]$Values) {
  $c = [ordered]@{ nwn_root = 'C:/G'; nwn_home = 'C:/H'; script_compiler = 'C:/c.exe'; test_monitor = 'primary'; qualified_exe_sha256 = @(); profiles_dir = 'profiles'; runs_dir = 'runs' }
  foreach ($k in $Values.Keys) { if ($null -eq $Values[$k]) { $c.Remove($k) } else { $c[$k] = $Values[$k] } }
  $f = Join-Path $tmp ("cfg-" + [guid]::NewGuid().ToString('N') + '.json'); $c | ConvertTo-Json | Set-Content $f; $f
}
function New-Frame([int]$W, [int]$H, [scriptblock]$Paint) {
  $b = New-Object Drawing.Bitmap $W, $H; $g = [Drawing.Graphics]::FromImage($b); $g.Clear([Drawing.Color]::FromArgb(40, 40, 40)); & $Paint $g; $g.Dispose(); $b
}
function Add-Square($g, [int]$X, [int]$Y, [int]$Code) {
  $col = if ($Code -gt 100) { [Drawing.Color]::FromArgb(255, ($Code - 100) * 10, 128) } else { [Drawing.Color]::FromArgb(255, $Code * 10, 255) }
  $g.FillRectangle((New-Object Drawing.SolidBrush $col), $X, $Y, 50, 50)
}

# FAILS WHEN: a missing nwntf.json does not give an error that names the file and points to tools/doctor.py
T 'config_missing_file' { $e = Get-ThrowText { Read-NwntfConfig (Join-Path $tmp 'none.json') }; ($e -match 'config not found' -and $e -match 'tools/doctor.py') | Test-Ok "got: $e" }
# FAILS WHEN: any required key can be left out without an error that names that key
T 'config_missing_key' {
  foreach ($k in $NwntfKeys) { $e = Get-ThrowText { Read-NwntfConfig (New-Config @{ $k = $null }) }; if ($e -notmatch "config key missing: $k " -or $e -notmatch 'tools/doctor.py') { return "key $k gave: $e" } }
  $true
}
# FAILS WHEN: an empty path value is accepted
T 'config_empty_key' { $e = Get-ThrowText { Read-NwntfConfig (New-Config @{ nwn_root = '' }) }; ($e -match 'config key empty: nwn_root') | Test-Ok "got: $e" }
# FAILS WHEN: a file that is not JSON is accepted or gives an unclear error
T 'config_invalid_json' { $f = Join-Path $tmp 'bad.json'; Set-Content $f '{ nope'; $e = Get-ThrowText { Read-NwntfConfig $f }; ($e -match 'not valid JSON' -and $e -match 'tools/doctor.py') | Test-Ok "got: $e" }
# FAILS WHEN: relative profiles_dir / runs_dir are not resolved against the config file's folder
T 'config_relative_dirs' { $c = Read-NwntfConfig (New-Config @{}); ($c.profiles_dir -eq (Join-Path $tmp 'profiles') -and $c.runs_dir -eq (Join-Path $tmp 'runs')) | Test-Ok "got $($c.profiles_dir) $($c.runs_dir)" }
# FAILS WHEN: an unknown monitor name is accepted
T 'config_unknown_monitor' { $e = Get-ThrowText { Get-TestMonitor '\\.\NO_SUCH_DISPLAY' }; ($e -match 'not found' -and $e -match 'tools/doctor.py') | Test-Ok "got: $e" }
# FAILS WHEN: the qualified exe list is compared case-sensitively or an unlisted sha passes
T 'qualified_exe' { $c = [pscustomobject]@{ qualified_exe_sha256 = @('ABCDEF') }; ((Test-QualifiedExe 'abcdef' $c) -and -not (Test-QualifiedExe '012345' $c)) | Test-Ok 'wrong answer' }

# FAILS WHEN: a corner square of code 1..21, 101..121, 22, 23 or 24 is not decoded to that code in every scan mode
T 'pixel_codes_corner' {
  foreach ($n in @(1..24) + @(101..121)) {
    $b = New-Frame 400 300 { param($g) Add-Square $g 0 0 $n }
    foreach ($md in 0, 1, 2) { $got = [HW]::Scan($b, 0, 0, 400, 300, $md); if ($got -ne $n) { return "code $n mode $md got $got" } }
    $b.Dispose()
  }
  $true
}
# FAILS WHEN: the corner check is shifted by the window border offset (dx, dy) of PrintWindow frames
T 'pixel_code_border_offset' { $b = New-Frame 420 340 { param($g) Add-Square $g 8 31 7 }; ([HW]::Scan($b, 8, 31, 400, 300, 0) -eq 7) | Test-Ok 'offset not applied' }
# FAILS WHEN: the whole-frame fallback runs in corner mode, misses a centred square, or takes code 24 as the first code
T 'pixel_code_fallback' {
  $b = New-Frame 800 600 { param($g) Add-Square $g 300 200 7 }
  if ([HW]::Scan($b, 0, 0, 800, 600, 0) -ne 0) { return 'mode 0 used the fallback' }
  if ([HW]::Scan($b, 0, 0, 800, 600, 1) -ne 7) { return 'mode 1 missed the centred square' }
  $b = New-Frame 800 600 { param($g) Add-Square $g 300 200 24 }
  if ([HW]::Scan($b, 0, 0, 800, 600, 1) -ne 0) { return 'done code accepted as first code' }
  ([HW]::Scan($b, 0, 0, 800, 600, 2) -eq 24) | Test-Ok 'mode 2 missed done'
}
# FAILS WHEN: loading-screen white, the background or single bright pixels are read as a code
T 'pixel_no_code' {
  $b = New-Frame 800 600 { param($g) $g.FillRectangle([Drawing.Brushes]::White, 0, 0, 60, 60) }
  if ([HW]::Scan($b, 0, 0, 800, 600, 2) -ne 0) { return 'white corner read as a code' }
  $b = New-Frame 800 600 { param($g) }
  $b.SetPixel(400, 300, [Drawing.Color]::FromArgb(255, 240, 255)); $b.SetPixel(406, 306, [Drawing.Color]::FromArgb(255, 240, 255))
  ([HW]::Scan($b, 0, 0, 800, 600, 2) -eq 0) | Test-Ok 'bright pixel pair read as a code'
}
# FAILS WHEN: an off-palette colour (G not 10*n within 2, or G ~0) in the corner is read as a code (old lenient branch: 24)
T 'pixel_lenient_no_code' {
  foreach ($col in @(@(250, 237, 250), @(250, 1, 128), @(250, 106, 250))) {
    $b = New-Frame 400 300 { param($g) $g.FillRectangle((New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb($col[0], $col[1], $col[2]))), 0, 0, 50, 50) }
    foreach ($md in 0, 1, 2) { $got = [HW]::Scan($b, 0, 0, 400, 300, $md); if ($got -ne 0) { return "$($col -join ',') mode $md got $got" } }
  }
  $true
}

# FAILS WHEN: a file name in the run folder changes (the bot log, shot checks and tools rely on them)
T 'frame_names' {
  $want = @{ 'sig_5.png' = @('sig', 5); 'sig_101.png' = @('sig', 101); 'burst_3.png' = @('burst', 3); 'periodic_40.png' = @('periodic', 40)
    'click_7_ok.png' = @('click', 7, 'ok'); 'click_7_ok_before.png' = @('click_before', 7, 'ok')
    'sig_2_1_x_before.png' = @('step_before', 'sig_2', 1, 'x'); 'sig_2_1_x_after.png' = @('step_after', 'sig_2', 1, 'x')
    'join_3_window.png' = @('join', 3, 'window') }
  foreach ($k in $want.Keys) { $a = $want[$k]; $got = Get-FrameName $a[0] $a[1] $a[2] $a[3]; if ($got -ne $k) { return "$($a -join ' ') gave $got, want $k" } }
  $true
}
# FAILS WHEN: text is not split into chunks of at most 16 characters, or characters are lost or reordered
T 'text_chunks' {
  $cases = @{ 'abc' = 1; ('x' * 16) = 1; ('y' * 17) = 2; ('0123456789' * 4) = 3 }
  foreach ($s in $cases.Keys) {
    $ch = @(Split-InputText $s 16)
    if ($ch.Count -ne $cases[$s] -or ($ch -join '') -ne $s -or @($ch | Where-Object { $_.Length -gt 16 }).Count) { return "'$s' gave $($ch.Count) chunks" }
  }
  (@(Split-InputText '' 16).Count -eq 0) | Test-Ok 'empty text gave chunks'
}
# FAILS WHEN: a second run can take a locked profile, a released lock cannot be taken again, or a leftover lock file blocks
T 'profile_lock' {
  $p = Join-Path $tmp 'lockprof'
  $l1 = Lock-Profile $p
  $e = Get-ThrowText { Lock-Profile $p }
  if ($e -notmatch 'profile in use') { Unlock-Profile $l1; return "second lock gave: $e" }
  Unlock-Profile $l1
  if (Test-Path (Join-Path $p '.nwntf.lock')) { return 'lock file left after release' }
  $l2 = Lock-Profile $p; Unlock-Profile $l2
  Set-Content (Join-Path $p '.nwntf.lock') 'stale'
  $l3 = Lock-Profile $p; Unlock-Profile $l3; $true
}
# FAILS WHEN: the template does not give exactly one patchable window size, position, UI scale and language entry
T 'profile_template_patch' {
  $p = Join-Path $tmp 'prof'; New-Item -ItemType Directory $p | Out-Null
  $one = Initialize-Profile $p (Join-Path $root 'runner\profile-template') 1024 768 -500 40 '1.3' 'de'
  $st = Get-Content "$p\settings.tml" -Raw
  foreach ($w in 'height = 768', 'width = 1024', 'x = -500', 'y = 40', "`tscale = 1.3", 'override = "de"') { if (-not $st.Contains($w)) { return "missing '$w'" } }
  Restore-UiScale $p $one
  ((Get-Content "$p\settings.tml" -Raw).Contains("`tscale = $one`n") -and (Test-Path "$p\hak") -and (Test-Path "$p\tlk")) | Test-Ok 'scale not restored or folders missing'
}
# FAILS WHEN: a -Hak copy onto an earlier -LinkHak entry of the same name writes into the user's file in nwn_home
T 'profile_link_then_copy' {
  $home0 = Join-Path $tmp 'home'; $p = Join-Path $tmp 'linkprof'; $o = Join-Path $tmp 'other'
  New-Item -ItemType Directory "$home0\hak", "$p\hak", "$p\tlk", "$p\modules", $o | Out-Null
  Set-Content "$home0\hak\x.hak" 'HOME'; Set-Content "$o\x.hak" 'OTHER'; Set-Content "$o\m.mod" 'MOD'
  Add-ProfileContent $p 'm' "$o\m.mod" @() @('x') @() $home0
  if ((Get-Content "$p\hak\x.hak") -ne 'HOME') { return 'link not made' }
  Add-ProfileContent $p 'm' "$o\m.mod" @("$o\x.hak") @() @() $home0
  $hm = Get-Content "$home0\hak\x.hak"; $pr = Get-Content "$p\hak\x.hak"
  ($hm -eq 'HOME' -and $pr -eq 'OTHER') | Test-Ok "home file now '$hm', profile entry '$pr'"
}
# FAILS WHEN: an unreadable bot request is not counted as failed, blocks the requests after it, or non-ASCII text breaks
T 'click_request_unreadable' {
  $p = Join-Path $tmp 'clickprof'; $o = Join-Path $tmp 'clickout'; New-Item -ItemType Directory $p, $o | Out-Null
  $script:cdb = Initialize-ClickDb $p 'dry' $o
  & $NwntfPython -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('insert into c values(1,1,1,0,0,0,?,?)', (b'\xff', 'bad')); c.execute('insert into c values(2,5,6,0,0,0,?,?)', ('Za'+chr(380)+'\tx', 'ok')); c.commit()" $script:cdb
  $script:Clicks = 'dry'; $script:clast = 0; $script:sdlFail = 0
  function Save-Frame([string]$Name) { $true }
  $log = @(Invoke-ClickRequests) -join ' / '
  ($script:sdlFail -eq 1 -and $script:clast -eq 2 -and $log -match "click 2 ok at 5,6 Za$([char]0x17c)") | Test-Ok "fail=$script:sdlFail last=$script:clast log: $log"
}
# FAILS WHEN: a later batch of one request carries another profile path or argument list than the first
T 'sdl_batch_same_identity' {
  $child = Join-Path $tmp 'echo_child.py'
  Set-Content $child -Encoding ASCII @'
import json, sys
try:
    bs = json.loads(sys.stdin.buffer.read())['batches']   # bytes: a BOM from the pipe is accepted, as in the injector
    for b in bs:
        r = b['record']
        print(json.dumps({'ok': r['args'] == bs[0]['record']['args'] and r['userDir'] == b['expected_user_dir'] == r['args'][1]}))
except Exception as e:   # shown in the FAIL line
    print(json.dumps({'ok': False, 'error': repr(e)}))
'@
  $P = Join-Path $tmp 'idprof'; $clientArgs = @('-userdirectory', $P, '+connect', 'h:1'); $exe = 'x.exe'; $sdlStart = 1; $sdlChild = $child
  $proc = [pscustomobject]@{ Id = 7 }; $c = [pscustomobject]@{ R = 10; B = 10 }; $script:sdlN = 0; $script:sdlFail = 0
  $log = @(Send-SdlBatch @(@('click', 1, 2, @{}), @('key', 1, 2, @{ key = 'End' }), @('text', 1, 2, @{ text = 'ab' }))) -join ' / '
  ($script:sdlFail -eq 0) | Test-Ok "fail=$script:sdlFail log: $log"
}
# FAILS WHEN: the template carries account data (keys, secrets, player names, server history)
T 'profile_template_clean' {
  $files = @(Get-ChildItem (Join-Path $root 'runner\profile-template') -Recurse -File)
  $bad = @($files | Where-Object { $_.Name -ne 'settings.tml' -or (Get-Content $_.FullName -Raw) -match '(?i)cdkey|secret|password|player|server|login' })
  ($bad.Count -eq 0) | Test-Ok "unexpected: $($bad.Name -join ', ')"
}
# FAILS WHEN: a shot line without its frame or a code used twice passes, a quoted shot line counts as a shot, a
# -ShotPattern matching nothing or a missing bot log is not a FAIL, or the runner and tools/shots_check.py disagree
T 'shot_lines' {
  $d = Join-Path $tmp 'shots'; New-Item -ItemType Directory $d | Out-Null; $log = Join-Path $d 'nwclientLog1.txt'
  Set-Content $log "[t] XLOG shot a code 1`n[t] XLOG NOTE x 1 us 1 after: shot a code 1`n[t] XLOG shot b code 2`n[t] XLOG SUMMARY 0 checks, 0 FAIL"
  Set-Content (Join-Path $d 'sig_1.png') ''
  $r = Test-ShotLines $d ''
  if ($r.Verdict -ne 'FAIL' -or $r.Line -notmatch '1 of 2 shots without a frame: b \(sig_2.png\)$') { return "1: $($r.Line)" }
  $py = @(& $NwntfPython -B (Join-Path $root 'tools\shots_check.py') $d $log --prefix XLOG)[-1]
  if ($py -ne $r.Line) { return "runner and shots_check.py differ: $($r.Line) / $py" }
  Set-Content (Join-Path $d 'sig_2.png') ''
  if ((Test-ShotLines $d '').Verdict -ne 'PASS') { return '2: not PASS' }
  Add-Content $log '[t] XLOG shot c code 2'
  $r = Test-ShotLines $d ''
  if ($r.Verdict -ne 'FAIL' -or $r.Line -notmatch 'twice') { return "3: $($r.Line)" }
  if ((Test-ShotLines $d '^NOPE (?P<code>\d+)').Verdict -ne 'FAIL') { return '4: a pattern matching nothing passed' }
  ((Test-ShotLines $d '' 'missing.txt').Verdict -eq 'FAIL') | Test-Ok '5: a missing bot log passed'
}
# FAILS WHEN: a run without the end code or with input_touched_user exits as a pass
T 'run_result_fail_lines' {
  $d = Join-Path $tmp 'empty'; New-Item -ItemType Directory $d | Out-Null
  $r = Get-RunResult $d '' $false 3 $true
  ($r.Fail -and ($r.Lines -match '^FAIL runner_done: .*codes read: 3') -and ($r.Lines -match '^FAIL input_touched_user')) | Test-Ok "got: $($r.Lines -join ' / ')"
}
# FAILS WHEN: a bot FAIL line in the client log leaves the run result green, or a clean log turns it red
T 'run_result_bot_fail' {
  $d = Join-Path $tmp 'botfail'; New-Item -ItemType Directory $d | Out-Null
  Set-Content (Join-Path $d 'nwclientLog1.txt') "[t] XLOG PASS a`n[t] XLOG FAIL b | why`n[t] XLOG SUMMARY 2 checks, 1 FAIL"
  $bad = Get-RunResult $d '' $true 1 $false
  Set-Content (Join-Path $d 'nwclientLog1.txt') "[t] XLOG PASS a | it said FAIL once`n[t] XLOG SUMMARY 1 checks, 0 FAIL"
  $good = Get-RunResult $d '' $true 1 $false
  ($bad.Fail -and ($bad.Lines -match '^FAIL bot_checks: RESULT FAIL checks=2 fail=1') -and -not $good.Fail) | Test-Ok "bad: $($bad.Lines -join ' / ') good: $($good.Lines -join ' / ')"
}
# FAILS WHEN: failed or skipped sdl input leaves the run green, a dry run (0, 0) turns red, or a client exit gives no line
T 'run_result_input_refused' {
  $d = Join-Path $tmp 'inputfail'; New-Item -ItemType Directory $d | Out-Null
  Set-Content (Join-Path $d 'nwclientLog1.txt') "[t] XLOG PASS a`n[t] XLOG SUMMARY 1 checks, 0 FAIL"
  $bad = Get-RunResult $d '' $true 1 $false 2 1
  $dry = Get-RunResult $d '' $true 1 $false 0 0
  $gone = Get-RunResult $d '' $true 1 $false 0 0 'gone'
  ($bad.Fail -and ($bad.Lines -match '^FAIL input_refused: 2 failed, 1 skipped$') -and -not $dry.Fail -and $gone.Fail -and
    ($gone.Lines -match '^FAIL client_exited: gone')) | Test-Ok "bad: $($bad.Lines -join ' / ') dry: $($dry.Lines -join ' / ')"
}
# FAILS WHEN: run.ps1 accepts a module name with a space, a path or '..', or a scale with a comma
T 'run_args_rejected' {
  $ErrorActionPreference = 'Continue'
  foreach ($a in @(@('-Module', 'a b', '-Scale', '1.0'), @('-Module', '..\x', '-Scale', '1.0'), @('-Module', 'm', '-Scale', '1,3'))) {
    $o = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'runner\run.ps1') -Profile x -Mod z @a 2>&1 | Out-String; $o = $o -replace '\r?\n', ''
    if ($LASTEXITCODE -eq 0 -or $o -notmatch 'is a plain module name|is a number like') { return "$($a -join ' ') exit $LASTEXITCODE : $o" }
  }
  $true
}
# FAILS WHEN: run.ps1 accepts an input mode other than sdl or dry (the removed window-message mode)
T 'clicks_mode_post_rejected' {
  $ErrorActionPreference = 'Continue'
  $o = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'runner\run.ps1') -Profile x -Module y -Mod z -Clicks post 2>&1 | Out-String; $o = $o -replace '\r?\n', ''   # the console wraps error text mid-word
  ($LASTEXITCODE -ne 0 -and $o -match 'ParameterArgumentValidationError') | Test-Ok "exit $LASTEXITCODE : $o"
}
# FAILS WHEN: a client started by the runner outlives a runner process that is killed (not only one ending in its finally),
# or the start changes the parent pid / command line the injector's identity guard checks
T 'client_dies_with_runner' {
  $pidFile = Join-Path $tmp 'child.pid'; $ping = Join-Path $env:SystemRoot 'System32\PING.EXE'
  $stub = ". '$root\runner\lib\win32.ps1'; [HW]::StartNoActivate('$ping', '-n 120 127.0.0.1', '$tmp') | Set-Content '$pidFile'; Start-Sleep 120"
  $runner = Start-Process powershell -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', $stub -PassThru -WindowStyle Hidden
  $cp = 0
  for ($i = 0; $i -lt 150 -and -not $cp; $i++) { Start-Sleep -Milliseconds 100; [int]::TryParse("$(Get-Content $pidFile -ErrorAction SilentlyContinue)".Trim(), [ref]$cp) | Out-Null }
  if (-not $cp) { Stop-Process -Id $runner.Id -Force -ErrorAction SilentlyContinue; return 'no child pid' }
  $w = Get-CimInstance Win32_Process -Filter "ProcessId=$cp"
  Stop-Process -Id $runner.Id -Force   # TerminateProcess: no finally, no trap runs in the runner
  $gone = $false; for ($i = 0; $i -lt 50 -and -not $gone; $i++) { Start-Sleep -Milliseconds 100; $gone = -not (Get-Process -Id $cp -ErrorAction SilentlyContinue) }
  if (-not $gone) { Stop-Process -Id $cp -Force -ErrorAction SilentlyContinue; return "child $cp alive 5 s after the runner was killed" }
  ($w.ParentProcessId -eq $runner.Id -and $w.CommandLine -eq "`"$ping`" -n 120 127.0.0.1") | Test-Ok "parent $($w.ParentProcessId) (runner $($runner.Id)), command line: $($w.CommandLine)"
}
# FAILS WHEN: the runner process is not per-monitor DPI aware after win32.ps1 loads (sizes and pixels would be virtualized
# on a scaled display while the game client is per-monitor aware)
T 'dpi_aware' {
  $o = & powershell -NoProfile -ExecutionPolicy Bypass -Command ". '$root\runner\lib\win32.ps1'; `$NwntfDpi" 2>&1 | Out-String
  ($o.Trim() -eq 'per-monitor v2') | Test-Ok "got: $o"
}
# FAILS WHEN: test data of an earlier run (campaign DB, vaults, saves) survives into the next run, the files the game made
# at first start (settings.tml, cryptographic_secret, nwn.ini) or other folders are removed, or a linked folder is followed
T 'profile_state_cleared' {
  $p = Join-Path $tmp 'stateprof'
  foreach ($d in 'database', 'localvault\sub', 'servervault\acct', 'saves', 'modules', 'override') { New-Item -ItemType Directory -Force "$p\$d" | Out-Null }
  New-Item -ItemType Directory -Force "$p\crashreport" | Out-Null   # and the input journal of an earlier run (A9)
  foreach ($f in 'database\camp.sqlite3', 'localvault\sub\pc.bic', 'servervault\acct\pc.bic', 'saves\s.sav', 'modules\m.mod', 'override\x.2da',
    'settings.tml', 'cryptographic_secret', 'nwn.ini', 'crashreport\old.dmp', '.nwntf-input-journal.json') { Set-Content "$p\$f" 'x' }
  $j = Join-Path $tmp 'junctarget'; New-Item -ItemType Directory $j | Out-Null; Set-Content "$j\keep.txt" 'x'
  New-Item -ItemType Junction -Path "$p\localvault\lnk" -Target $j | Out-Null   # a link inside: removed, never followed
  $line = Clear-ProfileState $p
  $left = @(Get-ChildItem $p -Recurse -File | ForEach-Object { $_.FullName.Substring($p.Length + 1) } | Sort-Object)
  $want = @('cryptographic_secret', 'modules\m.mod', 'nwn.ini', 'override\x.2da', 'settings.tml')
  if (($left -join ',') -ne ($want -join ',')) { return "left: $($left -join ', ')" }
  if (-not (Test-Path "$p\localvault") -or -not (Test-Path "$j\keep.txt") -or $line -notmatch '^profile state cleared: .*database') { return "folders, link target or line: $line" }
  Remove-Item "$p\saves" -Recurse -Force; New-Item -ItemType Junction -Path "$p\saves" -Target $j | Out-Null
  $e = Get-ThrowText { Clear-ProfileState $p }
  ($e -match 'is a link' -and (Test-Path "$j\keep.txt")) | Test-Ok "junction: $e"
}
# FAILS WHEN: runner code calls a window-message, focus, cursor or synthetic-input API (one marked foreground hand-back allowed)
T 'no_user_input_apis' {
  $api = 'PostMessage|SendMessage|SetForegroundWindow|AttachThreadInput|SetCursorPos|SendInput|keybd_event|mouse_event|BringWindowToTop'   # scan-ok: the banned names this test looks for
  $hits = @(Get-ChildItem (Join-Path $root 'runner') -Recurse -Filter *.ps1 | Select-String -Pattern $api | Where-Object { $_.Line -notmatch 'scan-ok: one hand-back after client start' })
  ($hits.Count -eq 0) | Test-Ok (($hits | ForEach-Object { "$($_.Filename):$($_.LineNumber)" }) -join ', ')
}
. (Join-Path $PSScriptRoot 'server_tests.ps1')   # server mode (runner/lib/server.ps1), same T / $tmp
. (Join-Path $PSScriptRoot 'verdict_tests.ps1')   # run folder guard, verdict, input reconciliation, identity

Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
if ($script:fails) { "FAIL: $script:fails test(s)"; exit 1 }
'PASS: all runner tests'
exit 0

# Offline tests that a runner PASS is trustworthy and the runner never destroys data: run folder guard, the verdict
# (result.txt, tools on the logs), input reconciliation, names, identity, module content, foreground, injector timeout.
# Dot-sourced by run_tests.ps1 (T, Test-Ok, Get-ThrowText, $tmp, $root). No game, no input, no focus change.

# a run folder with a clean bot log (prefix XLOG, one check, no shots)
function New-RunDir([string]$Name, [string]$Log = "[t] XLOG PASS a`n[t] XLOG SUMMARY 1 checks, 0 FAIL") {
  $d = Join-Path $tmp $Name; New-Item -ItemType Directory $d | Out-Null; Set-Content (Join-Path $d 'nwclientLog1.txt') $Log; $d
}

# FAILS WHEN: -Out may be runs_dir itself (also written "<runs>\", "<runs>\.", with a trailing space or dot), outside it
# (also a sibling "<runs>x"), or a nested child below runs_dir is refused
T 'run_folder_guard' {
  $runs = Join-Path $tmp 'runs'
  foreach ($bad in @($runs, "$runs\", "$runs\.", "$runs\x\..", "$runs\x ", "$runs\x.", "$runs\x\.\y", "${runs}x\a", (Join-Path $tmp 'other'))) {
    if ((Get-ThrowText { Resolve-RunFolder $bad $runs }) -notmatch '-Out must be a folder below runs_dir') { return "accepted: '$bad'" }
  }
  ((Resolve-RunFolder "$runs\a\b" "$runs\") -eq "$runs\a\b") | Test-Ok 'nested child refused'
}
# FAILS WHEN: a run folder that is not new, empty or marked by the runner is emptied, a marked one is not emptied, or a
# file that cannot be deleted (held open) is left behind without stopping the run
T 'run_folder_clear' {
  $o = Join-Path $tmp 'runs\keep'; New-Item -ItemType Directory $o | Out-Null; Set-Content "$o\precious.txt" 'x'
  if ((Get-ThrowText { Clear-RunFolder $o }) -notmatch 'no .nwntf-run marker' -or -not (Test-Path "$o\precious.txt")) { return 'unmarked folder emptied' }
  $n = Join-Path $tmp 'runs\new'; Clear-RunFolder $n
  if (-not (Test-Path "$n\.nwntf-run")) { return 'no marker in a new folder' }
  New-Item -ItemType Directory "$n\sub" | Out-Null; Set-Content "$n\sig_1.png" 'old'; Set-Content "$n\sub\x.txt" 'old'
  Clear-RunFolder $n
  if ((@(Get-ChildItem $n -Force).Name -join ',') -ne '.nwntf-run') { return "left: $(@(Get-ChildItem $n -Force).Name -join ',')" }
  Set-Content "$n\sig_2.png" 'old'; $held = [IO.File]::Open("$n\sig_2.png", 'Open', 'Read', 'None')
  try { $e = Get-ThrowText { Clear-RunFolder $n } } finally { $held.Dispose() }
  ($e -match 'run folder not emptied, still there: sig_2.png') | Test-Ok "held file: $e"
}
# FAILS WHEN: the runner's verdict does not end in result.txt (RESULT line with identity, then every FAIL line), engine or
# script errors in any log, a crash report, a frame not saved, or the wrong build in the client log leave the run green
T 'run_result_verdict' {
  $d = New-RunDir 'verdict' "[t] NWNTF client entered aaaaaaaaaaaa`n[t] XLOG PASS a`n[t] XLOG SUMMARY 1 checks, 0 FAIL"
  $id = @{ ModSha = ('ab' * 32); BuildId = 'aaaaaaaaaaaa' }
  Set-Content (Join-Path $d 'nwengineLog1.txt') ''   # empty: skipped, not a FAIL
  $ok = Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' $id
  $first = @(Get-Content (Join-Path $d 'result.txt'))[0]
  if ($ok.Fail -or $first -ne "RESULT PASS fails=0 prefix=XLOG module_sha256=$('ab' * 32) build=aaaaaaaaaaaa") { return "clean: $first / $($ok.Lines -join ' / ')" }
  Set-Content (Join-Path $d 'nwengineLog1.txt') '[t] Script st_x, OID: 1, ERROR: TOO MANY INSTRUCTIONS'
  $bad = Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' ($id + @{ Crash = @('c.dmp'); FrameFails = @('sig_1.png: boom') })
  $res = @(Get-Content (Join-Path $d 'result.txt'))
  foreach ($w in '^FAIL log_errors: nwengineLog1.txt: LOGERR FAIL 1: too_many_instructions', '^FAIL client_crashed: .*c.dmp', '^FAIL frame_save: 1 frame\(s\) not saved: sig_1.png: boom') {
    if (-not ($res -match $w)) { return "missing '$w' in result.txt: $($res -join ' / ')" }
  }
  if (-not $bad.Fail -or $res[0] -notmatch '^RESULT FAIL fails=3 ') { return "verdict: $($res[0])" }
  Remove-Item (Join-Path $d 'nwengineLog1.txt')
  # the bot's own FAIL lines follow, but its "RESULT FAIL checks=.." tail is no second RESULT line (readers take one)
  Add-Content (Join-Path $d 'nwclientLog1.txt') '[t] XLOG FAIL b | x'
  Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' $id | Out-Null
  $res = @(Get-Content (Join-Path $d 'result.txt'))
  if (@($res -match '^RESULT ').Count -ne 1 -or -not ($res -match '^XLOG FAIL b')) { return "bot lines in result.txt: $($res -join ' / ')" }
  Set-Content (Join-Path $d 'nwclientLog1.txt') "[t] NWNTF client entered aaaaaaaaaaaa`n[t] XLOG PASS a`n[t] XLOG SUMMARY 1 checks, 0 FAIL"
  $other = Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' @{ ModSha = ('ab' * 32); BuildId = 'bbbbbbbbbbbb' }
  ($other.Fail -and ($other.Lines -match '^FAIL module_identity: st_boot logged build aaaaaaaaaaaa, want bbbbbbbbbbbb')) | Test-Ok "identity: $($other.Lines -join ' / ')"
}
# FAILS WHEN: a known missing resource named in -Baseline still fails the run, or the baseline hides a script error
T 'run_result_baseline' {
  $d = New-RunDir 'baseline'; $b = Join-Path $tmp 'baseline.txt'; Set-Content $b 'tx_old'
  Set-Content (Join-Path $d 'nwengineLog1.txt') '[t] Unable to load texture tx_old'
  if ((Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' @{ Baseline = $b }).Fail) { return 'baselined resource failed the run' }
  Add-Content (Join-Path $d 'nwengineLog1.txt') '[t] Script error: tx_old'
  (Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' @{ Baseline = $b }).Fail | Test-Ok 'script error hidden by the baseline'
}
# FAILS WHEN: a bot click line without a served request or without its click frame, a request still queued at done, or
# an unreadable request DB leaves the run green, or a served request with its frame fails it
T 'input_reconcile' {
  $d = New-RunDir 'reconcile' "[t] XLOG click 1 ok at 5,6`n[t] XLOG click 2 gone at 1,1`n[t] XLOG PASS a`n[t] XLOG SUMMARY 1 checks, 0 FAIL"
  Set-Content (Join-Path $d 'click_1_ok.png') ''
  $r = Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' @{ Served = @{ '1' = 'ok' }; Pending = 2; DbError = 'locked' }
  foreach ($w in '^FAIL input_unserved: 1 of 2 .*: 2 gone$', '^FAIL missing_click_frame: click_2_gone.png$', '^FAIL input_pending: 2', '^FAIL input_db_unreadable: locked') {
    if (-not ($r.Lines -match $w)) { return "missing '$w': $($r.Lines -join ' / ')" }
  }
  Set-Content (Join-Path $d 'nwclientLog1.txt') "[t] XLOG click 1 ok at 5,6`n[t] XLOG PASS a`n[t] XLOG SUMMARY 1 checks, 0 FAIL"
  (-not (Get-RunResult $d '' $true 1 $false 0 0 '' '' 'nwclientLog1.txt' @{ Served = @{ '1' = 'ok' } }).Fail) | Test-Ok 'served request with frame failed'
}
# FAILS WHEN: a request DB that cannot be read is dropped silently (no count, no FAIL after 20 polls in a row), a '#'
# in the profile path breaks the DB, or a request name that is not a plain file name part is served or framed
T 'click_db_and_names' {
  $p = Join-Path $tmp 'cl#prof'; $o = Join-Path $tmp 'cl#out'; New-Item -ItemType Directory $p, $o | Out-Null
  $script:cdb = Initialize-ClickDb $p 'dry' $o
  & $NwntfPython -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('insert into c values(1,1,1,0,0,0,?,?)', ('', '..\\x')); c.execute('insert into c values(2,1,1,0,0,0,?,?)', ('', 'ok.1-b')); c.commit()" $script:cdb
  $script:Clicks = 'dry'; $script:clast = 0; $script:sdlFail = 0; $script:served = @{}; $script:frames = @()
  function Save-Frame([string]$Name) { $script:frames += $Name; $true }
  $log = @(Invoke-ClickRequests) -join ' / '
  if ($script:sdlFail -ne 1 -or ($script:served.Keys -join ',') -ne '2' -or ($script:frames -join ',') -ne 'click_2_ok.1-b.png') { return "names: fail=$script:sdlFail served=$($script:served.Keys) frames=$($script:frames) log: $log" }
  $script:cdb = Join-Path $o 'garbage.sqlite3'; Set-Content $script:cdb 'not a database'
  $script:cdbErr = 0; $script:cdbRun = 0; $script:cdbDead = ''
  for ($i = 0; $i -lt 20; $i++) { $null = @(Invoke-ClickRequests) }
  ($script:cdbErr -eq 20 -and $script:cdbDead -match '20 times in a row') | Test-Ok "errors=$script:cdbErr dead='$script:cdbDead'"
}
# FAILS WHEN: a -SdlPlan shot name with a path character is accepted
T 'sdl_plan_names' {
  $e = Get-ThrowText { Test-SdlPlan ('{"ok":[{"do":"click","x":1,"y":1,"shot":"..\\x"}]}' | ConvertFrom-Json) }
  ($e -match "shot '\.\.\\x' is not a name" -and -not (Get-ThrowText { Test-SdlPlan ('{"ok":[{"do":"click","x":1,"y":1,"shot":"a.b"},{"do":"move","x":1,"y":1}]}' | ConvertFrom-Json) })) | Test-Ok "got: $e"
}
# FAILS WHEN: an injector that never answers blocks the runner past -Timeout, or its batches are not counted as failed
T 'sdl_injector_timeout' {
  $child = Join-Path $tmp 'hang_child.py'; Set-Content $child -Encoding ASCII "import sys, time`nsys.stdin.buffer.read()`ntime.sleep(30)"
  $P = Join-Path $tmp 'hangprof'; $clientArgs = @('-userdirectory', $P); $exe = 'x.exe'; $sdlStart = 1; $sdlChild = $child; $Timeout = 2
  $proc = [pscustomobject]@{ Id = 7 }; $c = [pscustomobject]@{ R = 10; B = 10 }; $script:sdlN = 0; $script:sdlFail = 0
  $t = [Diagnostics.Stopwatch]::StartNew()
  $log = @(Send-SdlBatch @(@('click', 1, 2, @{}), @('key', 1, 2, @{ key = 'End' }))) -join ' / '
  ($t.Elapsed.TotalSeconds -lt 10 -and $script:sdlFail -eq 2 -and $log -match 'did not answer within -Timeout 2 s') | Test-Ok "$([int]$t.Elapsed.TotalSeconds) s, fail=$script:sdlFail: $log"
}
# FAILS WHEN: a text request clears a fixed 12 characters although the bot asked for more (hv), or more than 200
T 'text_backspaces' {
  $script:sent = @()
  function Send-SdlBatch($items) { $script:sent = $items }
  function Send-Sdl { } ; function Save-Frame { $true }; function Get-UserState { 'u' }; function Assert-UserUntouched { }; function Start-Sleep { }
  $Out = $tmp; $c = [pscustomobject]@{ R = 10; B = 10 }
  Invoke-SdlRequest 1 'f' 'hi' 5 5 0 0 30 | Out-Null; $n30 = @($script:sent | Where-Object { $_[3].key -eq 'Backspace' }).Count
  Invoke-SdlRequest 2 'f' 'hi' 5 5 0 0 0 | Out-Null; $n0 = @($script:sent | Where-Object { $_[3].key -eq 'Backspace' }).Count
  Invoke-SdlRequest 3 'f' 'hi' 5 5 0 0 999 | Out-Null; $nMax = @($script:sent | Where-Object { $_[3].key -eq 'Backspace' }).Count
  ($n30 -eq 30 -and $n0 -eq 12 -and $nMax -eq 200) | Test-Ok "backspaces: $n30 $n0 $nMax"
}
# FAILS WHEN: a join batch that failed before the client entered still counts as input_refused after a good join
T 'join_failed_batch_not_counted' {
  $log = Join-Path $tmp 'joinfail.log'; Set-Content $log 'x'; $mark = Get-LogMark $log
  function Send-Sdl($act, $x, $y, $more) { if ($act -eq 'click') { $script:sdlFail++; Add-Content $log 'NWNTF client entered aaaaaaaaaaaa' }; "sent $act" }
  function Save-Frame([string]$Name) { $true }; function Assert-UserUntouched([string]$Where) { }
  $proc = [pscustomobject]@{ HasExited = $false }; $h = [IntPtr]::Zero; $c = [pscustomobject]@{ R = 1280; B = 960 }; $script:sdlFail = 0
  $r = Invoke-ServerJoin $mark 20 '1.0' 0 0 'aaaaaaaaaaaa'
  ($r.Ok -and $script:sdlFail -eq 0 -and ($r.Lines -match 'failed batch\(es\) of earlier attempts not counted')) | Test-Ok "ok=$($r.Ok) fail=$script:sdlFail $($r.Lines -join ' / ')"
}
# FAILS WHEN: the module's HAKs / custom TLK missing from the profile do not stop the run before the client starts, or a
# failed hard link does not say to copy with -Hak
T 'module_content_and_links' {
  $p = Join-Path $tmp 'contprof'; New-Item -ItemType Directory "$p\hak", "$p\tlk" | Out-Null; $m = Join-Path $tmp 'cont.mod'
  & $NwntfPython -B (Join-Path $root 'tests\tools\eval_fixtures.py') module $m   # module.ifo with HAKs h1, h2
  $e = Get-ThrowText { Assert-ModuleContent $p $m }
  if ($e -notmatch 'the module loads hak h1, hak h2 but the profile has no such file') { return "missing: $e" }
  Set-Content "$p\hak\h1.hak" 'x'; Set-Content "$p\hak\h2.hak" 'x'
  if ((Assert-ModuleContent $p $m) -notmatch 'haks=h1,h2 tlk=-') { return 'present HAKs refused' }
  function New-Item { throw 'The system cannot move the file to a different disk drive' }
  $e = Get-ThrowText { Set-ProfileEntry $m (Join-Path $p 'hak\l.hak') -Link }
  ($e -match 'use -Hak <file> to copy a HAK instead') | Test-Ok "link: $e"
}
# FAILS WHEN: the foreground is handed to another game client (nwmain) or to no window, or a run waits for a client that
# never took the foreground (no hand-back call is made here: the stand-in client is not in front)
T 'foreground_hand_back' {
  $proc = [pscustomobject]@{ Id = 0 }   # never the foreground pid
  function Start-Sleep { }
  ((Restore-UserForeground ([IntPtr]::Zero)) -eq 'foreground: the client did not take it at start') | Test-Ok 'not taken'
}
# FAILS WHEN: a throw after the run folder was made leaves result.txt or runner.log without a FAIL verdict, or the last
# runner.log line is not exactly "RUNNER EXIT 1"; or run.ps1 stops checking the foreground on every poll
T 'runner_error_exit_line' {
  $d = New-RunDir 'thrown'; Set-Content (Join-Path $d 'result.txt') "RESULT PASS fails=0 prefix=XLOG module_sha256=- build=-"
  Set-Content (Join-Path $d 'runner.log') 'started'
  Write-RunnerError $d 'boom' 'prefix=- module_sha256=- build=x'
  $r = @(Get-Content (Join-Path $d 'result.txt')); $l = @(Get-Content (Join-Path $d 'runner.log'))
  if ($r[0] -ne 'RESULT FAIL fails=1 prefix=- module_sha256=- build=x' -or $r[1] -ne 'FAIL runner_error: boom' -or $l[-1] -ne 'RUNNER EXIT 1') { return "result: $($r -join ' / ') log: $($l -join ' / ')" }
  $run = Get-Content (Join-Path $root 'runner\run.ps1') -Raw
  ($run -match '(?s)while \(-not \$done.*Assert-UserUntouched "while the bot runs.*Read-SignalCode' -and $run -match '"RUNNER EXIT \$exitCode"') | Test-Ok 'run.ps1 loop or exit line'
}

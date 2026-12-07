# Offline tests of runner server mode (runner/lib/server.ps1 and its use in clicks / postcheck / profile). Dot-sourced by
# run_tests.ps1 (T, Test-Ok, $tmp, $root). The "server" is cmd.exe command lines that write files; the "client" is a
# stand-in Send-Sdl. No game, no WSL, no network.

function New-Srv([hashtable]$Values) { $o = [ordered]@{ address = 'h:5121'; logs = @() }; foreach ($k in $Values.Keys) { $o[$k] = $Values[$k] }; [pscustomobject]$o }

# FAILS WHEN: the log slice of a run misses appended text, repeats text from before the run, or keeps the old offset for
# a log the server made anew (shorter, or same size with other first bytes), or a missing log throws
T 'server_log_slice' {
  $f = Join-Path $tmp 'srv.log'; [IO.File]::WriteAllText($f, "old line`n")
  $m = Get-LogMark $f; [IO.File]::AppendAllText($f, "new line`n")
  if ((Read-LogSince $m) -ne "new line`n") { return "appended: '$(Read-LogSince $m)'" }
  [IO.File]::WriteAllText($f, "x`n"); if ((Read-LogSince $m) -ne "x`n") { return 'shorter new log not read from 0' }
  [IO.File]::WriteAllText($f, "OLD line`nmore text`n"); if ((Read-LogSince $m) -ne "OLD line`nmore text`n") { return 'new head not read from 0' }
  $g = Join-Path $tmp 'later.log'; $m2 = Get-LogMark $g
  if ((Read-LogSince $m2) -ne '' -or $m2.Size -ne 0) { return 'missing log' }
  [IO.File]::WriteAllText($g, "made`n"); ((Read-LogSince $m2) -eq "made`n") | Test-Ok 'log made after the mark not read'
}
# FAILS WHEN: server mode leaves the player name empty ("Could not translate address" on +connect), ignores player_name,
# or does not copy the test character into localvault and the key file to cdkey.ini
T 'server_player' {
  $p = Join-Path $tmp 'srvprof'; New-Item -ItemType Directory "$p\localvault" | Out-Null
  Set-Content "$p\settings.tml" "[client]`n`t[client.identity]`n`t`tname = `"`"`n[graphics]`n" -NoNewline
  Set-ServerPlayer (New-Srv @{}) $p
  if ((Get-Content "$p\settings.tml" -Raw) -notmatch 'name = "nwntf"') { return 'default name not set' }
  $pc = Join-Path $tmp 'pc.bic'; Set-Content $pc 'BIC'; Set-Content "$p\settings.tml" "[graphics]`n" -NoNewline
  Set-ServerPlayer (New-Srv @{ player_name = 'bot_1'; character = $pc; cdkey = $pc }) $p
  ((Get-Content "$p\settings.tml" -Raw) -match 'name = "bot_1"' -and (Test-Path "$p\localvault\pc.bic") -and (Test-Path "$p\cdkey.ini")) | Test-Ok 'player_name or character'
}
# FAILS WHEN: the slices are not saved as nwserverLog<i>.txt in the order of "logs" (1 = the bot log)
T 'server_logs_saved' {
  $d = Join-Path $tmp 'slices'; New-Item -ItemType Directory $d | Out-Null
  $a = Join-Path $tmp 'a.log'; $b = Join-Path $tmp 'b.log'; Set-Content $a 'A0'; Set-Content $b 'B0'
  $ms = @((Get-LogMark $a), (Get-LogMark $b)); Add-Content $a 'XLOG PASS one'; Add-Content $b 'E [t] [NWNX_SQL] x'
  Save-ServerLogs $ms $d
  ((Get-Content "$d\nwserverLog1.txt") -eq 'XLOG PASS one' -and (Get-Content "$d\nwserverLog2.txt") -eq 'E [t] [NWNX_SQL] x') | Test-Ok 'wrong slices'
}
# FAILS WHEN: a down server is not deployed, started and awaited (ready_regex in a log), a running one is started or
# deployed again, a start that fails or never gets ready passes, or a server this run did not start is stopped
T 'server_start_stop' {
  $o = Join-Path $tmp 'srvout'; $md = Join-Path $tmp 'srvmods'; New-Item -ItemType Directory $o, $md | Out-Null
  $log = Join-Path $tmp 'srvready.log'; Set-Content $log 'Server: Module loaded (an earlier start)'
  $mod = Join-Path $tmp 'test.mod'; Set-Content $mod 'MOD'
  $srv = New-Srv @{ logs = @($log); status = 'exit /b 1'; start = "echo Server: Module loaded>> `"$log`""; ready_regex = 'Module loaded'
    stop = "echo stopped> `"$o\stopped.txt`""; module_dir = $md; module_name = 'tmod'; ready_timeout = 20 }
  $st = Start-NwntfServer $srv $mod $o
  if ($st.Fail -or -not $st.Started -or ($st.Lines -join ' ') -notmatch 'ready after' -or (Get-Content "$md\tmod.mod") -ne 'MOD') { return "start: $($st.Fail) $($st.Lines)" }
  if ((Stop-NwntfServer $srv $st $o) -notmatch 'stop exit 0' -or -not (Test-Path "$o\stopped.txt")) { return 'stop not run' }
  Remove-Item "$md\tmod.mod", "$o\stopped.txt"
  $up = New-Srv @{ logs = @($log); status = 'exit /b 0'; start = 'exit /b 9'; ready_regex = 'x'; stop = "echo stopped> `"$o\stopped.txt`""; module_dir = $md; module_name = 'tmod' }
  $st = Start-NwntfServer $up $mod $o
  if ($st.Started -or $st.Fail -or (Test-Path "$md\tmod.mod")) { return "running server touched: $($st.Lines)" }
  if ((Stop-NwntfServer $up $st $o) -notmatch 'left running' -or (Test-Path "$o\stopped.txt")) { return 'stopped a server it did not start' }
  $st = Start-NwntfServer (New-Srv @{ logs = @($log); start = 'exit /b 3'; ready_regex = 'never' }) $mod $o
  if ($st.Fail -notmatch 'exited with 3') { return "failing start: $($st.Fail)" }
  $st = Start-NwntfServer (New-Srv @{ logs = @($log); start = 'ping -n 30 127.0.0.1 >nul'; ready_regex = 'never'; ready_timeout = 2 }) $mod $o
  $line = Stop-NwntfServer (New-Srv @{}) $st $o
  ($st.Fail -match 'within 2 s' -and $line -match 'killed' -and $st.Proc.WaitForExit(5000)) | Test-Ok "never ready: $($st.Fail) / $line"
}
# FAILS WHEN: host_command's first word does not replace the host of "address", or deploy does not get the module path
T 'server_address_and_deploy' {
  $o = Join-Path $tmp 'srvaddr'; New-Item -ItemType Directory $o | Out-Null
  if ((Get-ServerAddress (New-Srv @{ address = 'x:5122'; host_command = 'echo  myhost extra' }) $o) -ne 'myhost:5122') { return 'host_command' }
  if ((Get-ServerAddress (New-Srv @{ address = 'h2:1' }) $o) -ne 'h2:1') { return 'plain address' }
  $mod = Join-Path $tmp 'dep.mod'; Set-Content $mod 'DEP'
  $line = Publish-TestModule (New-Srv @{ deploy = "copy /y `"{mod}`" `"$o\deployed.mod`"" }) $mod $o
  ($line -eq 'deploy exit 0' -and (Get-Content "$o\deployed.mod") -eq 'DEP') | Test-Ok "deploy: $line"
}
# FAILS WHEN: a server's request DB is replaced by a new file (a running server keeps reading the old one) instead of
# being emptied in place, keeps old requests, or does not say dry = 1 without -Clicks sdl
T 'server_click_db_in_place' {
  $d = Join-Path $tmp 'srvdb'; New-Item -ItemType Directory $d | Out-Null; $o = Join-Path $tmp 'srvdbout'; New-Item -ItemType Directory $o | Out-Null
  $db = Initialize-ClickDb $d 'sdl' $o -Shared
  & $NwntfPython -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('insert into c values(1,1,1,0,0,0,?,?)', ('', 'old')); c.commit()" $db
  $link = Join-Path $d 'held.sqlite3'; New-Item -ItemType HardLink -Path $link -Target $db | Out-Null   # what a running server holds
  Initialize-ClickDb $d '' $o -Shared | Out-Null
  $got = & $NwntfPython -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('select count(*) from c').fetchone()[0], c.execute('select dry from m').fetchone()[0])" $link
  if ("$got".Trim() -ne '0 1') { return "held file: $got (want 0 requests, dry 1)" }
  & $NwntfPython -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('insert into c values(2,5,6,0,0,0,?,?)', ('', 'new')); c.commit()" $db
  (@(Read-ClickRequests $db 0 -NoLock).Count -eq 1) | Test-Ok 'no-lock read missed the request'
}
# FAILS WHEN: the join does not escalate plain -> window -> key attempts on Play (centre + (102, 232) x UI scale), does
# not stop at st_boot's entry marker, or reports a join without the marker as entered
T 'server_join' {
  $log = Join-Path $tmp 'join.log'; Set-Content $log 'Joined as Player 1'; $mark = Get-LogMark $log
  $script:sent = @()
  function Send-Sdl($act, $x, $y, $more) { $script:sent += "$act $x,$y"; if ($act -eq 'click' -and ($script:sent -match '^window')) { Add-Content $log 'NWNTF client entered' }; "sent $act" }
  function Save-Frame([string]$Name) { $true }
  function Assert-UserUntouched([string]$Where) { }
  $proc = [pscustomobject]@{ HasExited = $false }; $h = [IntPtr]::Zero; $c = [pscustomobject]@{ R = 1280; B = 960 }
  $r = Invoke-ServerJoin $mark 30 '1.0' 0 0
  if (-not $r.Ok -or ($r.Lines -join ' ') -notmatch 'entered after 3 attempt\(s\).*last: window') { return "join: $($r.Lines -join ' / ')" }
  if (($script:sent -join ';') -notmatch '^move 742,712;click 742,712;move 742,712;click 742,712;window 742,712;move 742,712;click 742,712') { return "sent: $($script:sent -join ';')" }
  Set-Content $log 'Joined as Player 1'; $mark = Get-LogMark $log
  function Send-Sdl($act, $x, $y, $more) { "sent $act" }
  $r = Invoke-ServerJoin $mark 2 '1.3' 0 0
  (-not $r.Ok -and ($r.Lines[-1] -match 'not in the module')) | Test-Ok "no marker: $($r.Lines -join ' / ')"
}
# FAILS WHEN: in server mode the shot lines and bot FAIL lines are not read from the server log slice, or a server
# failure (not ready, join failed) gives no FAIL line
T 'server_run_result' {
  $d = Join-Path $tmp 'srvres'; New-Item -ItemType Directory $d | Out-Null
  Set-Content (Join-Path $d 'nwclientLog1.txt') '[t] client only'
  Set-Content (Join-Path $d 'nwserverLog1.txt') "[t] XLOG shot a code 1`n[t] XLOG FAIL b | why"
  $r = Get-RunResult $d '' $true 1 $false 0 0 '' 'no log line matched ready_regex' 'nwserverLog1.txt'
  (($r.Lines -match '^POSTCHECK FAIL missing_shots: 1 of 1') -and ($r.Lines -match '^FAIL bot_checks: 1 FAIL line\(s\) of the bot in nwserverLog1.txt') -and
    ($r.Lines -match '^FAIL server: no log line matched')) | Test-Ok "got: $($r.Lines -join ' / ')"
}
# FAILS WHEN: a -LinkHak name longer than 16 characters is not also linked under the cut name a server sends
T 'profile_linkhak_cut_name' {
  $home0 = Join-Path $tmp 'home16'; $p = Join-Path $tmp 'prof16'; New-Item -ItemType Directory "$home0\hak", "$p\hak", "$p\modules" | Out-Null
  Set-Content "$home0\hak\abcdefghijklmnopqr.hak" 'H'; Set-Content "$tmp\m16.mod" 'M'
  Add-ProfileContent $p 'm' "$tmp\m16.mod" @() @('abcdefghijklmnopqr') @() $home0
  ((Test-Path "$p\hak\abcdefghijklmnopqr.hak") -and (Get-Content "$p\hak\abcdefghijklmnop.hak") -eq 'H') | Test-Ok 'cut name missing'
}

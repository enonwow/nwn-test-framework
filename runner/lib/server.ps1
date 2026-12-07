# Server mode of runner/run.ps1 (dot-sourced): the user's own game server, described by the "server" block of nwntf.json
# (skills/nwn-test-server). The framework installs and configures nothing: it runs the user's command lines (through
# cmd.exe, output in <Out>\server_<what>.log), copies the test module, reads the server logs and joins with the client.

$ServerMarker = 'NWNTF client entered'   # st_boot (tools/make_test_mod.py) logs it when a client enters the module

# the "server" block, checked by tools/config.py (the one validator of nwntf.json)
function Get-ServerConfig($Cfg, [string]$Repo) {
  $o = & $NwntfPython -B (Join-Path $Repo 'tools\config.py') 2>&1 | Out-String
  if ($LASTEXITCODE) { throw "server mode: $($o.Trim())" }
  if (-not $Cfg.server) { throw 'server mode needs a "server" block in nwntf.json (skills/nwn-test-server/SKILL.md)' }
  $Cfg.server
}

# what +connect needs in the profile: a player name, the user's CD key file (outside Steam) and the test character
function Set-ServerPlayer($Srv, [string]$P) {
  $name = if ($Srv.player_name) { $Srv.player_name } else { 'nwntf' }
  $re = '(\[client\.identity\][^\[]*?name = )"[^"]*"'
  $st = Get-Content "$P\settings.tml" -Raw
  if ($st -notmatch $re) { $st = $st.TrimEnd() + "`n[client]`n`t[client.identity]`n`t`tname = `"`"`n" }
  Set-Content "$P\settings.tml" ([regex]::Replace($st, $re, "`${1}`"$name`"")) -NoNewline
  if ($Srv.character) { Copy-Item -LiteralPath $Srv.character "$P\localvault\" }
  if ($Srv.cdkey) { Copy-Item -LiteralPath $Srv.cdkey "$P\cdkey.ini" }   # the user's own key file; never printed or logged
}

# one configured command line, run hidden as cmd.exe /c (line) with its output in <Out>\server_<What>.log (a redirect in
# the line itself still wins); returns the process
function Start-ServerCommand([string]$What, [string]$Line, [string]$Out) {
  $psi = New-Object Diagnostics.ProcessStartInfo 'cmd.exe', "/d /s /c `"($Line) > `"$Out\server_$What.log`" 2>&1`""
  $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
  [Diagnostics.Process]::Start($psi)
}

# a command that ends by itself (status, stop, deploy, host): its exit code, -1 when it did not end in $Seconds (killed)
function Invoke-ServerCommand([string]$What, [string]$Line, [string]$Out, [int]$Seconds = 120) {
  $p = Start-ServerCommand $What $Line $Out
  if (-not $p.WaitForExit($Seconds * 1000)) { try { $p.Kill() } catch { }; return -1 }
  $p.ExitCode
}

function Open-Log([string]$Path) {
  try { New-Object IO.FileStream($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]'ReadWrite, Delete') } catch { $null }
}

function Read-Bytes($S, [long]$From, [long]$Count) {
  $b = New-Object byte[] $Count; [void]$S.Seek($From, 'Begin'); $n = 0
  while ($n -lt $Count) { $r = $S.Read($b, $n, $Count - $n); if ($r -le 0) { break }; $n += $r }
  if ($n -lt $Count) { [Array]::Resize([ref]$b, $n) }
  , $b
}

# where a log stands before the run: size and first bytes (a log the server makes anew at start gets other first bytes)
function Get-LogMark([string]$Path) {
  $s = Open-Log $Path
  if (-not $s) { return @{ Path = $Path; Size = 0; Head = '' } }
  try { @{ Path = $Path; Size = $s.Length; Head = [Convert]::ToBase64String((Read-Bytes $s 0 ([Math]::Min(256, $s.Length)))) } } finally { $s.Dispose() }
}

# text written since the mark (latin-1); a log that shrank or changed its first bytes was made anew: all of it
function Read-LogSince($Mark) {
  $s = Open-Log $Mark.Path
  if (-not $s) { return '' }
  try {
    $n = [Math]::Min(256, $Mark.Size)
    $same = $s.Length -ge $Mark.Size -and $n -gt 0 -and [Convert]::ToBase64String((Read-Bytes $s 0 $n)) -eq $Mark.Head
    $from = if ($same) { $Mark.Size } else { 0 }
    if ($s.Length -le $from) { return '' }
    [Text.Encoding]::GetEncoding(28591).GetString((Read-Bytes $s $from ($s.Length - $from)))
  } finally { $s.Dispose() }
}

# the slice of every configured log written during this run: <Out>\nwserverLog<i>.txt, i = place in "logs" (1 = bot log)
function Save-ServerLogs($Marks, [string]$Out) {
  for ($i = 0; $i -lt $Marks.Count; $i++) { [IO.File]::WriteAllText((Join-Path $Out "nwserverLog$($i + 1).txt"), (Read-LogSince $Marks[$i]), [Text.Encoding]::GetEncoding(28591)) }
}

# "address" (host:port); with host_command the first word it prints replaces the host (a WSL address changes)
function Get-ServerAddress($Srv, [string]$Out) {
  if (-not $Srv.host_command) { return $Srv.address }
  if ((Invoke-ServerCommand host $Srv.host_command $Out 60) -ne 0) { throw "server host_command failed (see $Out\server_host.log)" }
  $w = @((Get-Content -LiteralPath "$Out\server_host.log" -Raw) -split '\s+' | Where-Object { $_ })[0]
  if ($w -notmatch '^[\w.:-]+$') { throw "server host_command printed no host (see $Out\server_host.log)" }
  $w + ':' + ($Srv.address -replace '^.*:', '')
}

# the test module where the server loads it: "deploy" command ({mod} = its path) or a copy to module_dir\<module_name>.mod
function Publish-TestModule($Srv, [string]$Mod, [string]$Out) {
  if ($Srv.deploy) { return "deploy exit $(Invoke-ServerCommand deploy $Srv.deploy.Replace('{mod}', $Mod) $Out)" }
  if (-not $Srv.module_dir) { return 'no module_dir or deploy: the server loads what its start command gives it' }
  $dst = Join-Path $Srv.module_dir "$($Srv.module_name).mod"
  Remove-Item -LiteralPath $dst -Force -ErrorAction SilentlyContinue   # a new file: never write through a link
  Copy-Item -LiteralPath $Mod $dst
  "test module copied to $dst"
}

# up = status command exits 0 (no status command: up when there is no start command either). Not up: deploy, start,
# wait for ready_regex in any log. Returns @{ Started; Proc; Marks; Lines; Fail }.
function Start-NwntfServer($Srv, [string]$Mod, [string]$Out) {
  $st = @{ Started = $false; Proc = $null; Marks = @($Srv.logs | ForEach-Object { Get-LogMark $_ }); Lines = @(); Fail = '' }
  $up = if ($Srv.status) { (Invoke-ServerCommand status $Srv.status $Out) -eq 0 } else { -not $Srv.start }
  if ($up) { $st.Lines += 'server: already running; used as is (the test module is not deployed, it runs what it loaded)'; return $st }
  if (-not $Srv.start) { $st.Fail = 'not running and no start command'; return $st }
  $rx = New-Object regex $Srv.ready_regex
  $st.Lines += "server: $(Publish-TestModule $Srv $Mod $Out)"
  $st.Proc = Start-ServerCommand start $Srv.start $Out; $st.Started = $true
  $limit = if ($Srv.ready_timeout) { [int]$Srv.ready_timeout } else { 300 }
  $t = [Diagnostics.Stopwatch]::StartNew()
  while ($t.Elapsed.TotalSeconds -lt $limit) {
    if (@($st.Marks | Where-Object { $rx.IsMatch((Read-LogSince $_)) }).Count) { $st.Lines += "server: ready after $([int]$t.Elapsed.TotalSeconds) s"; return $st }
    if ($st.Proc.HasExited -and $st.Proc.ExitCode -ne 0) { $st.Fail = "start command exited with $($st.Proc.ExitCode) (see server_start.log)"; return $st }
    Start-Sleep 1
  }
  $st.Fail = "no log line matched ready_regex within $limit s"; $st
}

# stop only a server this run started: the stop command, else the start command's own process if it still runs
function Stop-NwntfServer($Srv, $St, [string]$Out) {
  if (-not $St.Started) { return 'server: left running (not started by this run)' }
  if ($Srv.stop) { return "server: stop exit $(Invoke-ServerCommand stop $Srv.stop $Out)" }
  if (-not $St.Proc.HasExited) { $St.Proc.Kill(); return 'server: start command process killed (no stop command)' }
  'server: no stop command; the server may still run'
}

# Play on the server's character list without OS focus. Each attempt queues into the client's own SDL queue: plain = a
# move and a click on Play; window = window events (shown, exposed, enter, focus gained) first; key = window events + Enter.
# Entered = st_boot's marker in the bot log or any pixel code. Returns @{ Ok; Lines }.
function Invoke-ServerJoin($Mark, [int]$Seconds, [string]$Scale, [double]$FirstAt = 10, [double]$Every = 12) {
  $u = [double]$Scale
  $px = [int]($c.R / 2 + 102 * $u); $py = [int]($c.B / 2 + 232 * $u)   # Play: centre + (102, 232) x UI scale (EE 8193.37 list)
  $kinds = 'plain', 'plain', 'window', 'window', 'key', 'key'
  $r = @{ Ok = $false; Lines = @() }; $k = 0; $next = $FirstAt
  $t = [Diagnostics.Stopwatch]::StartNew()
  while ($t.Elapsed.TotalSeconds -lt $Seconds -and -not $proc.HasExited) {
    if ((Read-LogSince $Mark).Contains($ServerMarker) -or [HW]::Code($h, 1) -gt 0) {
      $r.Ok = $true; $r.Lines += Send-Sdl move ($c.R - 40) ([int]($c.B / 2)) @{}   # the virtual mouse off the world
      $r.Lines += "join: entered after $k attempt(s), $([int]$t.Elapsed.TotalSeconds) s (last: $(if ($k) { $kinds[($k - 1) % 6] } else { 'none' }))"; return $r
    }
    if ($t.Elapsed.TotalSeconds -ge $next) {
      $kind = $kinds[$k % 6]; $k++; $next = $t.Elapsed.TotalSeconds + $Every
      Assert-UserUntouched "before join attempt $k"
      Save-Frame (Get-FrameName join $k $kind) | Out-Null
      if ($kind -ne 'plain') { $r.Lines += Send-Sdl window $px $py @{} }
      if ($kind -eq 'key') { $r.Lines += Send-Sdl key $px $py @{ key = 'Enter' } } else {
        $r.Lines += Send-Sdl move $px $py @{}; Start-Sleep 1; $r.Lines += Send-Sdl click $px $py @{}
      }
      $r.Lines += "join attempt $k ($kind) at $px,$py"
    }
    Start-Sleep -Milliseconds 250
  }
  $r.Lines += "join: not in the module after $k attempt(s), $([int]$t.Elapsed.TotalSeconds) s"; $r
}

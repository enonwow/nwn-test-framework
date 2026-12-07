# Server mode of runner/run.ps1 (dot-sourced): the user's own game server, described by the "server" block of nwntf.json
# (skills/nwn-test-server). The framework installs and configures nothing: it runs the user's command lines (through
# cmd.exe, output in <Out>\server_<what>.log), copies the test module, reads the server logs and joins with the client.

$ServerMarker = 'NWNTF client entered'   # st_boot (tools/make_test_mod.py) logs it, with the build id, when a client enters

# the "server" block, checked by tools/config.py (the one validator of nwntf.json). Paths from the command line or MCP
# never become cmd.exe text: they reach the line as "%NWNTF_MOD%" / "%NWNTF_CMD_LOG%", environment variables of that one
# command, expanded inside quotes, where & | < > ^ ( ) are plain characters and % is not expanded again. Only a quote
# could end the quoting (Windows paths cannot hold one): refused.
function Get-ServerConfig($Cfg, [string]$Repo, [string]$Mod = '', [string]$OutPart = '') {
  if ($Mod.Contains('"')) { throw "FAIL server: -Mod path has a quote character: $Mod" }
  if ($OutPart.Contains('"')) { throw "FAIL server: -Out has a quote character: $OutPart" }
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
# the line itself still wins); $Env: more environment variables of this command only. Returns the process.
function Start-ServerCommand([string]$What, [string]$Line, [string]$Out, [hashtable]$Env = @{}) {
  $psi = New-Object Diagnostics.ProcessStartInfo 'cmd.exe', "/d /v:off /s /c `"($Line) > `"%NWNTF_CMD_LOG%`" 2>&1`""
  $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
  $psi.EnvironmentVariables['NWNTF_CMD_LOG'] = "$Out\server_$What.log"
  foreach ($k in $Env.Keys) { $psi.EnvironmentVariables[$k] = $Env[$k] }
  [Diagnostics.Process]::Start($psi)
}

# ends a process this run started with everything it started (cmd.exe /c: Kill() alone leaves its children on PS 5.1)
function Stop-ProcessTree($Proc) {
  if ($Proc.HasExited) { return }
  & taskkill.exe /T /F /PID $Proc.Id 2>&1 | Out-Null
  if (-not $Proc.WaitForExit(5000)) { try { $Proc.Kill() } catch { } }
}

# a command that ends by itself (status, stop, deploy, host): its exit code, -1 when it did not end in $Seconds (killed)
function Invoke-ServerCommand([string]$What, [string]$Line, [string]$Out, [int]$Seconds = 120, [hashtable]$Env = @{}) {
  $p = Start-ServerCommand $What $Line $Out $Env
  if (-not $p.WaitForExit($Seconds * 1000)) { Stop-ProcessTree $p; return -1 }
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

# where a log stands before the run: size, first bytes and creation time (a log the server makes anew at start gets
# another creation time, also on \\wsl.localhost (measured), and mostly other first bytes)
function Get-LogMark([string]$Path) {
  $s = Open-Log $Path
  if (-not $s) { return @{ Path = $Path; Size = 0; Head = ''; Born = 0 } }
  try { @{ Path = $Path; Size = $s.Length; Head = [Convert]::ToBase64String((Read-Bytes $s 0 ([Math]::Min(256, $s.Length)))); Born = [IO.File]::GetCreationTimeUtc($Path).Ticks } } finally { $s.Dispose() }
}

# text written since the mark (latin-1); a log that shrank, changed its first bytes or its creation time was made anew: all of it
function Read-LogSince($Mark) {
  $s = Open-Log $Mark.Path
  if (-not $s) { return '' }
  try {
    $n = [Math]::Min(256, $Mark.Size)
    $same = $s.Length -ge $Mark.Size -and $n -gt 0 -and [Convert]::ToBase64String((Read-Bytes $s 0 $n)) -eq $Mark.Head -and [IO.File]::GetCreationTimeUtc($Mark.Path).Ticks -eq $Mark.Born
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

# the test module where the server loads it: "deploy" command ({mod} = its path, quoted here) or a copy to
# module_dir\<module_name>.mod. Throws when it did not get there (the server must not start on an old module).
function Publish-TestModule($Srv, [string]$Mod, [string]$Out) {
  if ($Srv.deploy) {
    $e = Invoke-ServerCommand deploy $Srv.deploy.Replace('"{mod}"', '{mod}').Replace('{mod}', '"%NWNTF_MOD%"') $Out 120 @{ NWNTF_MOD = $Mod }
    if ($e -eq -1) { throw "deploy command did not end within 120 s, killed (see server_deploy.log)" }
    if ($e) { throw "deploy command exited with $e (see server_deploy.log)" }
    return 'deploy exit 0'
  }
  if (-not $Srv.module_dir) { return 'no module_dir or deploy: the server loads what its start command gives it' }
  $dst = Join-Path $Srv.module_dir "$($Srv.module_name).mod"
  try {
    Remove-Item -LiteralPath $dst -Force -ErrorAction SilentlyContinue   # a new file: never write through a link
    Copy-Item -LiteralPath $Mod $dst -ErrorAction Stop
  } catch { throw "test module not copied to ${dst}: $_" }
  "test module copied to $dst"
}

# up = status command exits 0 (no status command: up when there is no start command either). Not up: deploy, start,
# wait for ready_regex in any log. Fills and returns $St = @{ Started; Proc; Marks; Lines; Fail }: the caller makes it
# first, so a throw or Ctrl+C during the wait still finds what was started (run.ps1's finally stops it).
function Start-NwntfServer($Srv, [string]$Mod, [string]$Out, [hashtable]$St = @{}) {
  $st = $St; $st.Started = $false; $st.Proc = $null; $st.Marks = @($Srv.logs | ForEach-Object { Get-LogMark $_ }); $st.Lines = @(); $st.Fail = ''
  $up = if ($Srv.status) { (Invoke-ServerCommand status $Srv.status $Out) -eq 0 } else { -not $Srv.start }
  if ($up) { $st.Lines += 'server: already running; used as is (the test module is not deployed, it runs what it loaded)'; return $st }
  if (-not $Srv.start) { $st.Fail = 'not running and no start command'; return $st }
  $rx = New-Object regex $Srv.ready_regex
  try { $st.Lines += "server: $(Publish-TestModule $Srv $Mod $Out)" } catch { $st.Fail = "$_"; return $st }
  $st.Started = $true; $st.Proc = Start-ServerCommand start $Srv.start $Out
  $limit = if ($Srv.ready_timeout) { [int]$Srv.ready_timeout } else { 300 }
  $t = [Diagnostics.Stopwatch]::StartNew()
  while ($t.Elapsed.TotalSeconds -lt $limit) {
    if (@($st.Marks | Where-Object { $rx.IsMatch((Read-LogSince $_)) }).Count) { $st.Lines += "server: ready after $([int]$t.Elapsed.TotalSeconds) s"; return $st }
    if ($st.Proc.HasExited -and $st.Proc.ExitCode -ne 0) { $st.Fail = "start command exited with $($st.Proc.ExitCode) (see server_start.log)"; return $st }
    Start-Sleep 1
  }
  # a server that died while loading looks the same as a wrong regex: say which one it is
  $alive = if ($Srv.status) { $sc = Invoke-ServerCommand status $Srv.status $Out; if ($sc -eq 0) { '; status exit 0: the server runs' } else { "; status exit ${sc}: the server is not running (server_start.log, the logs)" } } else { '' }
  $st.Fail = "no log line matched ready_regex within $limit s$alive"; $st
}

# stop only a server this run started: the stop command (tools/config.py requires one with start), then the start
# command's own process tree if it still runs (a start line that keeps the server in the foreground)
function Stop-NwntfServer($Srv, $St, [string]$Out) {
  if (-not $St.Started) { return 'server: left running (not started by this run)' }
  $l = if ($Srv.stop) { "server: stop exit $(Invoke-ServerCommand stop $Srv.stop $Out)" } else { 'server: no stop command' }
  if ($St.Proc -and -not $St.Proc.HasExited) { Stop-ProcessTree $St.Proc; $l += '; start command process tree ended' }
  $l
}

# run.ps1's finally: the server slices and the stop; a throw here must not skip the verdict or the unlocks
function Close-NwntfServer($Srv, $St, [string]$Out) {
  try { Save-ServerLogs $St.Marks $Out; Stop-NwntfServer $Srv $St $Out } catch { "server: stop failed: $_ (the server may still run)" }
}

# one run per server address: the profile lock pattern on a folder under runs_dir (dead owners are cleaned up)
function Lock-Server($Srv, [string]$RunsDir) {
  Lock-Profile (Join-Path $RunsDir ('.server-lock-' + ($Srv.address -replace '[^\w.-]', '_'))) "FAIL server: $($Srv.address) in use by another run"
}

# Play on the server's character list without OS focus. Each attempt queues into the client's own SDL queue: plain = a
# move and a click on Play; window = window events (shown, exposed, enter, focus gained) first; key = window events + Enter.
# Entered = st_boot's marker in the bot log; with the build id of -Mod ($Id, from <mod>.id) only the marker with that id,
# another id = the server runs another build (Fail at once); without an id also any pixel code. Returns @{ Ok; Lines; Fail }.
function Invoke-ServerJoin($Mark, [int]$Seconds, [string]$Scale, [double]$FirstAt = 10, [double]$Every = 12, [string]$Id = '') {
  $u = [double]$Scale
  $px = [int]($c.R / 2 + 102 * $u); $py = [int]($c.B / 2 + 232 * $u)   # Play: centre + (102, 232) x UI scale (EE 8193.37 list)
  $kinds = 'plain', 'plain', 'window', 'window', 'key', 'key'
  $r = @{ Ok = $false; Lines = @(); Fail = '' }; $k = 0; $next = $FirstAt; $fail0 = $script:sdlFail
  $t = [Diagnostics.Stopwatch]::StartNew()
  while ($t.Elapsed.TotalSeconds -lt $Seconds -and -not $proc.HasExited) {
    $ids = @([regex]::Matches((Read-LogSince $Mark), "$ServerMarker ?(\w*)") | ForEach-Object { $_.Groups[1].Value })
    $other = @($ids | Where-Object { $_ -ne $Id })
    if ($Id -and $other.Count) { $r.Fail = "runs another build ($(if ($other[0]) { $other[0] } else { 'no id' })), not this test module"; $r.Lines += "join: $($r.Fail)"; return $r }
    if ($ids.Count -or (-not $Id -and [HW]::Code($h, 1) -gt 0)) {
      # a join attempt whose batch failed (client not ready yet) is no input_refused once the client is in
      if ($script:sdlFail -gt $fail0) { $r.Lines += "join: $($script:sdlFail - $fail0) failed batch(es) of earlier attempts not counted (entered)"; $script:sdlFail = $fail0 }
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

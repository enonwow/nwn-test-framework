# Bot input requests for runner/run.ps1 (dot-sourced). The bot writes requests into the campaign database st_click of the
# profile, or of the server with -Server (table c: id, x, y, x2, y2, hv, txt, nm). -Clicks dry: one shot per request, no input. -Clicks sdl: events pushed
# into THIS client's SDL queue by input/sdl_input.py (JSON batches on stdin, one process per request or plan step).
# The user's mouse, keyboard and focus are never used.
# Counters in the run's script scope: sdlN batches, sdlFail failed batches or unreadable requests, sdlSkip skipped requests.

# the pipes to python carry UTF-8 both ways (no BOM); NWNTF_PYTHON picks the interpreter
$NwntfPython = if ($env:NWNTF_PYTHON) { $env:NWNTF_PYTHON } else { 'python' }
$OutputEncoding = New-Object Text.UTF8Encoding($false)
try { [Console]::OutputEncoding = $OutputEncoding } catch { }   # no console attached: python output is ASCII JSON anyway
$env:PYTHONUTF8 = '1'
# python u(path): an sqlite URI of a file path; % ? # are escaped (a '#' in a folder name would end the path)
$SqlUri = "u=lambda p:'file:'+p.replace('%','%25').replace('?','%3f').replace('#','%23')"

# fresh request database in folder $Dir (table m: 1 = dry, so the bot acts by script). -Shared: a server's database
# folder, maybe on a network share (\\wsl$) without file locks: emptied in place (a running server may hold it open,
# a new file would leave it on the old one) and opened with nolock=1; the runner only writes before the client joins.
function Initialize-ClickDb([string]$Dir, [string]$Clicks, [string]$Out, [switch]$Shared) {
  $cdb = "$Dir\st_click.sqlite3"
  if (-not $Shared) {
    Remove-Item $cdb -Force -ErrorAction SilentlyContinue
    if (-not $Clicks) { return $cdb }   # a stale DB would read as "clicks on"
    New-Item -ItemType Directory -Force $Dir | Out-Null
  }
  & $NwntfPython -c "import sqlite3,sys; $SqlUri; c=sqlite3.connect(u(sys.argv[1])+('?nolock=1' if sys.argv[3]=='1' else ''),uri=True); c.execute('create table if not exists m(dry integer)'); c.execute('create table if not exists c(id integer primary key, x integer, y integer, x2 integer, y2 integer, hv integer, txt text, nm text)'); c.execute('delete from c'); c.execute('delete from m'); c.execute('insert into m values(?)', (int(sys.argv[2]),)); c.commit()" $cdb ([int]($Clicks -ne 'sdl')) ([int][bool]$Shared)
  if (-not (Test-Path $cdb)) { throw "click DB not created: $cdb" }
  # the bot waits a fixed time per request (the engine keeps campaign DBs locked); this file proves the order offline
  if ($Clicks -eq 'sdl') { Set-Content "$Out\sdl_requests.tsv" "id`tname`tseen_ms`tafter_ms`tend_ms" -Encoding ASCII }
  $cdb
}

# requests with id > $After, one line each: id, a tab, the ASCII JSON list [x, y, x2, y2, hv, nm, txt] ('' = unreadable);
# a failed read ends with the line "ERR<tab><error>" (counted by Invoke-ClickRequests, never dropped silently)
# -NoLock: a server's shared DB (see Initialize-ClickDb); a read torn by the server's write fails and the next poll repeats it
function Read-ClickRequests([string]$Db, [int]$After, [switch]$NoLock) {
  & $NwntfPython -c "import json,sqlite3,sys`n$SqlUri`ntry:`n c=sqlite3.connect(u(sys.argv[1])+'?mode=ro'+('&nolock=1' if sys.argv[3]=='1' else ''),uri=True,timeout=1)`n for r in c.execute('select id,x,y,x2,y2,hv,nm,txt from c where id>? order by id',(int(sys.argv[2]),)):`n  try: s=json.dumps(r[1:])`n  except Exception: s=''`n  print(str(r[0])+'\t'+s)`nexcept Exception as e: print('ERR\t'+repr(e)[:200])" $Db $After ([int][bool]$NoLock) 2>$null
}

# the injector accepts at most 16 characters per text event batch
function Split-InputText([string]$Text, [int]$Size = 16) {
  $out = @(); for ($i = 0; $i -lt $Text.Length; $i += $Size) { $out += $Text.Substring($i, [Math]::Min($Size, $Text.Length - $i)) }
  $out
}

# the user's cursor and foreground process, twice 200 ms apart (a change between the two = the user moved, not us); log only
function Get-UserState {
  $a = @()
  foreach ($i in 0, 1) {
    $c0 = New-Object System.Drawing.Point; [HW]::GetCursorPos([ref]$c0) | Out-Null
    $fp = [HW]::FgPid(); $fn = (Get-Process -Id $fp -ErrorAction SilentlyContinue).ProcessName
    $a += "$($c0.X),$($c0.Y) fg $([HW]::GetForegroundWindow()) $fn"
    if ($i -eq 0) { Start-Sleep -Milliseconds 200 }
  }
  $a -join ' | '
}

# the test client in the foreground while input is injected = the user's keys could reach it: stop the run.
# $script:inputTouched keeps where it tripped and the user's cursor / foreground window for the FAIL line.
function Assert-UserUntouched([string]$Where) {
  if ([HW]::FgPid() -eq [uint32]$proc.Id) { $script:inputTouched = "$Where; user: $(Get-UserState)"; throw "input_touched_user: test client in the foreground $Where" }
}

# event batches through ONE injector process (interpreter, psutil and the exe hash paid once per bot request). Each item
# is @(action, x, y, @{more}); more.pause_ms waits before that batch. Every batch keeps its own request id, guards and
# journal entry; returns one receipt line per batch (a missing answer counts as a failed batch).
function Send-SdlBatch($items) {
  $ps = @(foreach ($it in $items) {
    $script:sdlN++
    $q = @{ mode = 'virtual_sdl'; request_id = "st$($proc.Id)-$script:sdlN"; expected_user_dir = $P; expected_client_size = @($c.R, $c.B); action = $it[0]; x = [int]$it[1]; y = [int]$it[2]
      record = @{ pid = $proc.Id; parentPid = $PID; executable = $exe; args = $clientArgs; startedUnixMs = $sdlStart; userDir = $P } }
    foreach ($k in $it[3].Keys) { if ($it[3][$k] -is [string]) { $q[$k] = $it[3][$k] } else { $q[$k] = [int]$it[3][$k] } }
    $q
  })
  $r = @(Invoke-Injector (@{ batches = $ps } | ConvertTo-Json -Compress -Depth 6))
  for ($i = 0; $i -lt $items.Count; $i++) { Format-SdlAnswer $items[$i] $r[$i] }
}

# one injector process: the JSON on stdin as UTF-8 bytes, its answer lines; one that does not end within the run's
# -Timeout is killed and answers one non-JSON line (every batch of it counts as failed)
function Invoke-Injector([string]$Json) {
  $psi = New-Object Diagnostics.ProcessStartInfo $NwntfPython, "-B `"$sdlChild`""
  $psi.UseShellExecute = $false; $psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true; $psi.CreateNoWindow = $true
  $psi.StandardOutputEncoding = New-Object Text.UTF8Encoding($false)
  $pr = [Diagnostics.Process]::Start($psi)
  $answer = $pr.StandardOutput.ReadToEndAsync()
  $b = (New-Object Text.UTF8Encoding($false)).GetBytes($Json); $pr.StandardInput.BaseStream.Write($b, 0, $b.Length); $pr.StandardInput.Close()
  $s = if ($Timeout -gt 0) { $Timeout } else { 300 }   # the run's -Timeout (default 300)
  if (-not $pr.WaitForExit($s * 1000)) { try { $pr.Kill() } catch { }; return "the injector did not answer within -Timeout $s s (killed)" }
  @($answer.Result -split "`r?`n" | Where-Object { $_ })
}

# one batch alone (park moves, -SdlPlan steps: a frame is taken between them)
function Send-Sdl($act, $x, $y, $more) { Send-SdlBatch @(, @($act, $x, $y, $more)) }

# the receipt line of one batch from its JSON answer line
function Format-SdlAnswer($it, $r) {
  $act, $x, $y, $more = $it
  try { $j = $r | ConvertFrom-Json } catch { $j = $null }
  if (-not $j) { $script:sdlFail++; return "sdl $act $x,$y FAILED: no JSON answer from the injector: $r" }
  if (-not $j.ok) { $script:sdlFail++; return "sdl $act $x,$y FAILED: $($j.error) submitted $($j.submitted) receipt $($j.receipt | ConvertTo-Json -Compress)" }
  "sdl $act $x,$y$(if ($null -ne $more.to_x) { " -> $($more.to_x),$($more.to_y)" }) queued $($j.result.input.eventsQueued) window $($j.result.input.windowID)$(if ($null -ne $j.measured.hold_ms) { ", press held $($j.measured.hold_ms) ms" }); cursor $($j.result.cursorBefore -join ',') -> $($j.result.cursorAfter -join ','), focus $($j.result.focusBefore) -> $($j.result.focusAfter)"
}

# one request: frame before, the events, a wait (hover: hv ms for the tooltip, at least 400), frame after, the virtual mouse
# parked at the right edge, a row in sdl_requests.tsv. #drag: hv = ms the button is held. Text: click, End, hv x Backspace
# (hv 0 = 12, at most 200), then the text in chunks of <= 16 characters. #key:<name>: one key (names the injector accepts, e.g. Enter, Escape, Tab).
function Invoke-SdlRequest($id, $nm, $tx, $x, $y, $x2, $y2, $hv) {
  $seen = [DateTimeOffset]::Now.ToUnixTimeMilliseconds()
  "sdl request $id $nm user before: $(Get-UserState)"; Assert-UserUntouched "before request $id $nm"
  Save-Frame (Get-FrameName click_before $id $nm) | Out-Null
  $hold = @{}; if ($hv -gt 0) { $hold.hold_ms = $hv }
  if (-not $tx) { Send-Sdl click $x $y @{} } elseif ($tx -eq '#hover') { Send-Sdl move $x $y @{} }
  elseif ($tx -eq '#drag') { Send-Sdl drag $x $y (@{ to_x = $x2; to_y = $y2 } + $hold) } elseif ($tx -eq '#wheel') { Send-Sdl wheel $x $y @{ wheel_y = $hv } }
  elseif ($tx -match '^#key:(.+)$') { Send-Sdl key $x $y @{ key = $Matches[1] } }
  elseif ($tx.StartsWith('#')) { $script:sdlSkip++; "sdl request $nm '$tx' not supported: skipped" }
  else {   # one injector process for the whole text request
    $b = @(); $b += , @('click', $x, $y, @{}); $b += , @('key', $x, $y, @{ key = 'End'; pause_ms = 150 })
    for ($i = 0; $i -lt $(if ($hv -gt 0) { [Math]::Min($hv, 200) } else { 12 }); $i++) { $b += , @('key', $x, $y, @{ key = 'Backspace' }) }
    foreach ($part in (Split-InputText $tx 16)) { $b += , @('text', $x, $y, @{ text = $part }) }
    Send-SdlBatch $b
  }
  Start-Sleep -Milliseconds $(if ($tx -eq '#hover' -and $hv -gt 400) { $hv } else { 400 })
  Save-Frame (Get-FrameName click $id $nm) | Out-Null
  $after = [DateTimeOffset]::Now.ToUnixTimeMilliseconds()
  Send-Sdl move ($c.R - 40) ([int]($c.B / 2)) @{}
  Add-Content "$Out\sdl_requests.tsv" "$id`t$nm`t$seen`t$after`t$([DateTimeOffset]::Now.ToUnixTimeMilliseconds())" -Encoding ASCII
  "sdl request $id $nm user after: $(Get-UserState)"; Assert-UserUntouched "after request $id $nm"
}

# -SdlPlan steps: {"<request name>" | "sig_<code>": [{"do": move|click|drag|wheel, "x","y" | "rx","ry" (from the request
# point), "to_x","to_y", "wheel_y", "wait" ms, "shot"}]}; frame before and after each step
function Invoke-SdlSteps($key, $steps, $bx, $by) {
  "sdl batch $key user before: $(Get-UserState)"; Assert-UserUntouched "before batch $key"
  $k = 0
  foreach ($s in $steps) {
    $k++; $x = if ($null -ne $s.rx) { $bx + $s.rx } else { $s.x }; $y = if ($null -ne $s.ry) { $by + $s.ry } else { $s.y }
    $more = @{}; if ($s.do -eq 'wheel') { $more.wheel_y = $s.wheel_y }
    if ($s.do -eq 'drag') { $more.to_x = $(if ($null -ne $s.rx) { $bx + $s.to_x } else { $s.to_x }); $more.to_y = $(if ($null -ne $s.ry) { $by + $s.to_y } else { $s.to_y }) }
    Save-Frame (Get-FrameName step_before $key $k $s.shot) | Out-Null
    Send-Sdl $s.do $x $y $more
    Start-Sleep -Milliseconds $(if ($s.wait) { $s.wait } else { 400 })
    Save-Frame (Get-FrameName step_after $key $k $s.shot) | Out-Null
  }
  "sdl batch $key user after: $(Get-UserState)"; Assert-UserUntouched "after batch $key"
}

# -Clicks sdl / -Server, before the client starts: $script:plan (-SdlPlan, checked), this run's injector policy file
# $script:sdlPol (NWNTF_INPUT_POLICY_FILE) and $script:sdlChild. Uses the run's $P, $Out, $sha, $mon, $repo.
function Initialize-Sdl([string]$SdlPlan) {
  $script:plan = if ($SdlPlan) { Get-Content $SdlPlan -Raw -Encoding UTF8 | ConvertFrom-Json } else { $null }
  if ($script:plan) { Test-SdlPlan $script:plan }
  $script:sdlPol = Join-Path $Out 'sdl_policy.json'
  $pol = @{ version = 1; user_dir = $P; executable_sha256 = $sha; monitor = $mon.DeviceName; enabled = $true }
  if ($mon.Primary) { $pol.allow_primary = $true }   # the injector admits the primary monitor only with this key
  $pol | ConvertTo-Json -Compress | Set-Content $script:sdlPol -Encoding UTF8
  $env:NWNTF_INPUT_POLICY_FILE = $script:sdlPol
  $script:sdlChild = Join-Path $repo 'input\sdl_input.py'
}

# a request or shot name from the bot or -SdlPlan becomes part of a file name in the run folder (StClick / StShot check it too)
$NameRx = '^[A-Za-z0-9_.-]{1,40}$'

# -SdlPlan: every step's "shot" (empty or a name) is checked before the client starts
function Test-SdlPlan($Plan) {
  foreach ($k in @($Plan.PSObject.Properties | ForEach-Object { $_.Name })) {
    foreach ($s in @($Plan.$k)) { if ($null -ne $s.shot -and "$($s.shot)" -notmatch $NameRx) { throw "-SdlPlan $k : shot '$($s.shot)' is not a name of 1..40 characters A-Z a-z 0-9 _ . -" } }
  }
}

# all new requests of the bot; polled every 250 ms by the run loop. $script:served: id -> name of each served request
# (the verdict matches them to the bot's click lines); a failed DB read is counted, 20 in a row = $script:cdbDead
function Invoke-ClickRequests {
  if ($null -eq $script:served) { $script:served = @{} }
  $rows =@(Read-ClickRequests $cdb $script:clast -NoLock:([bool]$Server))
  $err = @($rows | Where-Object { "$_" -like "ERR`t*" })
  if ($err) {
    $script:cdbErr++; $script:cdbRun++
    if ($script:cdbRun -eq 1 -or $script:cdbRun -eq 20) { "click DB read failed ($script:cdbRun in a row, $script:cdbErr in all): $("$($err[0])".Substring(4))" }
    if ($script:cdbRun -ge 20) { $script:cdbDead = "the request database could not be read $script:cdbRun times in a row: $("$($err[0])".Substring(4))" }
  } else { $script:cdbRun = 0 }
  foreach ($ln in $rows) {
    $id, $js = "$ln" -split "`t", 2
    if ($id -notmatch '^\d+$') { continue }
    $script:clast = [int]$id
    try { $f = $js | ConvertFrom-Json } catch { $f = $null }
    if (@($f).Count -ne 7) { $script:sdlFail++; "click $id FAILED: unreadable request: $js"; continue }   # counted, later ones go on
    $x = [int]$f[0]; $y = [int]$f[1]; $nm = "$($f[5])"; $tx = "$($f[6])"
    if ($nm -notmatch $NameRx) { $script:sdlFail++; "click $id FAILED: name '$nm' is not 1..40 characters A-Z a-z 0-9 _ . -"; continue }
    if ($Clicks -eq 'sdl') {
      $st = if ($plan) { $plan.$nm } else { $null }
      if ($st) { Invoke-SdlSteps $nm $st $x $y; Save-Frame (Get-FrameName click $id $nm) | Out-Null }   # the request's own frame too
      else { Invoke-SdlRequest $id $nm $tx $x $y ([int]$f[2]) ([int]$f[3]) ([int]$f[4]) }
    } else { Save-Frame (Get-FrameName click $id $nm) | Out-Null }
    $script:served["$id"] = $nm
    "click $id $nm at $x,$y $tx ($Clicks)"
  }
}

# requests the bot queued that the runner never took (polled once more after the done code), or a read error
function Get-PendingRequests {
  $rows = @(Read-ClickRequests $cdb $script:clast -NoLock:([bool]$Server))
  $err = @($rows | Where-Object { "$_" -like "ERR`t*" })
  if ($err) { $script:cdbDead = "the request database could not be read after done: $("$($err[0])".Substring(4))" }
  @($rows | Where-Object { "$_" -match '^\d+\t' }).Count
}

# once after start, when the new client took the foreground: hand it back to the window the user had, never to another
# game client (nwmain). Not handed back = the client keeps the foreground, and the run loop's check fails the run.
function Restore-UserForeground([IntPtr]$Prev) {
  for ($i = 0; $i -lt 15; $i++) {
    if ([HW]::FgPid() -eq [uint32]$proc.Id) {
      $owner = if ($Prev -ne [IntPtr]::Zero) { Get-Process -Id ([HW]::WinPid($Prev)) -ErrorAction SilentlyContinue }
      if (-not $owner -or $owner.ProcessName -eq 'nwmain') { return "foreground: the client took it at start; not handed back (window before start: $(if ($owner) { "nwmain pid $($owner.Id)" } else { 'none' }))" }
      return "foreground: the client took it at start; handed back to $Prev ok=$([HW]::HandBack($Prev))"   # scan-ok: one hand-back after client start
    }
    Start-Sleep -Milliseconds 200
  }
  'foreground: the client did not take it at start'
}

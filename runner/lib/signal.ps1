# Pixel-code scan, shots, burst and video for runner/run.ps1 (dot-sourced). Works on the run's script variables:
# $h (window), $c (client rect), $Out, $Diag, $Frames, $Record, $Clicks, $plan; keeps $last, $nCodes, $done in script scope.

# every file name the runner writes into the run folder
function Get-FrameName([string]$Kind, $A, $B, $C) {
  switch ($Kind) {
    'sig' { "sig_$A.png" }
    'burst' { "burst_$A.png" }
    'periodic' { "periodic_$A.png" }
    'click' { "click_${A}_$B.png" }
    'click_before' { "click_${A}_${B}_before.png" }
    'step_before' { "${A}_${B}_${C}_before.png" }
    'step_after' { "${A}_${B}_${C}_after.png" }
    'join' { "join_${A}_$B.png" }
    default { throw "unknown frame kind: $Kind" }
  }
}

# one frame; a failed save is kept in $script:frameFails ("name: reason") and fails the run (FAIL frame_save)
function Save-Frame([string]$Name) {
  if ([HW]::Shot($h, (Join-Path $Out $Name))) { return $true }
  $script:frameFails = @($script:frameFails | Where-Object { $_ }) + "${Name}: $([HW]::LastShotError)"; $false
}

# one poll: the code to act on (0 = none). A code found away from the corner waits 1.2 s for the signal window to settle there.
function Read-SignalCode {
  $code = [HW]::Code($h, $(if ($script:last -gt 0) { 2 } else { 1 }))
  if ($code -gt 0 -and [HW]::Code($h, 0) -le 0) {
    Start-Sleep -Milliseconds 1200
    if ([HW]::Code($h, 0) -gt 0) { $code = [HW]::Code($h, 0) }
  }
  # a code must hold for two reads: the signal window fading in shows in-between colours that decode as other codes
  if ($code -gt 0 -and $code -ne $script:last) { Start-Sleep -Milliseconds 80; if ([HW]::Code($h, 2) -ne $code -and [HW]::Code($h, 0) -ne $code) { return 0 } }
  $code
}

# act on a new code: 24 done, 23 burst, 22 video (only -Diag), else one sig_<code>.png
function Invoke-SignalCode([int]$code, [int]$el) {
  $prevSeen = [int](Get-ChildItem "$Out\sig_*.png" -ErrorAction SilentlyContinue | ForEach-Object { [int]($_.BaseName -replace '\D', '') } | Where-Object { $_ -lt $code -and $_ -le 21 } | Measure-Object -Maximum).Maximum
  if ($code -le 21 -and $code -gt $prevSeen + 1) { $cr = New-Object HW+RECT; [HW]::GetClientRect($h, [ref]$cr) | Out-Null; "code(s) $($prevSeen + 1)..$($code - 1) never seen before code $code at ${el}s (client $($cr.R)x$($cr.B), minimised $([HW]::IsIconic($h)))" }
  $script:last = $code; $script:nCodes++
  if ($code -eq 24) { $script:done = $true }
  elseif ($code -eq 23) {
    $n = if ($Diag) { $Frames } else { 1 }   # without -Diag a burst is the one shot of that state
    for ($k = 1; $k -le $n; $k++) { $us = [HW]::Us(); Save-Frame (Get-FrameName burst $k) | Out-Null; Add-Content (Join-Path $Out 'burst.log') "burst $k us $us" }
    "burst of $n frames"
  }
  elseif ($code -eq 22 -and -not $Diag) { 'video skipped (no -Diag)' }
  elseif ($code -eq 22) {
    $psi = New-Object Diagnostics.ProcessStartInfo 'ffmpeg', "-hide_banner -loglevel error -y -f rawvideo -pixel_format bgra -video_size $($c.R)x$($c.B) -framerate 30 -i - -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p `"$Out\film.mp4`""
    $psi.UseShellExecute = $false; $psi.RedirectStandardInput = $true; $psi.CreateNoWindow = $true
    [Console]::InputEncoding = New-Object Text.UTF8Encoding($false)   # else .NET writes a UTF-8 BOM into ffmpeg's raw stdin
    $ff = [Diagnostics.Process]::Start($psi)
    [HW]::Record($h, $ff.StandardInput.BaseStream, 30, $Record)
    $ff.StandardInput.Close(); $ff.WaitForExit()
    "recorded film.mp4 ($Record s)"
  }
  elseif (Test-Path (Join-Path $Out (Get-FrameName sig $code))) { "code $code again at ${el}s ignored (misread pixel)" }
  else {
    # the client's SDL cursor starts where the user's cursor was: park the virtual mouse at the right edge before the first frame
    if ($Clicks -eq 'sdl' -and -not $script:sdlParked) { $script:sdlParked = $true; "park before the first frame: $(Send-Sdl move ($c.R - 40) ([int]($c.B / 2)) @{})"; Start-Sleep -Milliseconds 300 }
    if (Save-Frame (Get-FrameName sig $code)) { "shot code $code at ${el}s" } else { "shot code $code at ${el}s FAILED: $([HW]::LastShotError)" }
    if ($Clicks -eq 'sdl' -and $plan -and $plan."sig_$code") { Invoke-SdlSteps "sig_$code" $plan."sig_$code" 0 0 }
  }
}

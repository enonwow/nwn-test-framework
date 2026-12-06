# Window, shot, pixel-code and process helpers for runner/run.ps1 (dot-sourced). No input APIs live here.
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
if (-not ('HW' -as [type])) {
Add-Type -ReferencedAssemblies System.Drawing @'
using System; using System.Runtime.InteropServices; using System.Drawing; using System.Drawing.Imaging; using System.IO;
using System.Diagnostics; using System.Text;
public static class HW {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref Point p);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  static Bitmap Grab(IntPtr h, out int dx, out int dy, out int cw, out int ch) {
    RECT r; GetWindowRect(h, out r); RECT c; GetClientRect(h, out c); Point p = new Point(0, 0); ClientToScreen(h, ref p);
    dx = p.X - r.L; dy = p.Y - r.T; cw = c.R; ch = c.B;
    var b = new Bitmap(r.R - r.L, r.B - r.T, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(b)) { var dc = g.GetHdc(); PrintWindow(h, dc, 2); g.ReleaseHdc(dc); }   // 2 = PW_RENDERFULLCONTENT
    return b;
  }
  // client area only, full resolution (a covered or background window still renders). A client rect briefly outside the
  // window rect (resize, minimise) throws: retry 10 x 100 ms, then give up on this one shot without throwing.
  public static bool Shot(IntPtr h, string path) {
    for (int t = 0; t < 10; t++) {
      try { int dx, dy, cw, ch; using (var b = Grab(h, out dx, out dy, out cw, out ch))
            using (var cb = b.Clone(new Rectangle(dx, dy, cw, ch), b.PixelFormat)) cb.Save(path); return true; }
      catch { System.Threading.Thread.Sleep(100); }
    }
    return false;
  }
  // signal pixel: (255, code * 10, 255) -> code, else 0; white (loading screen) is not a code
  // mode 0 = corner only; 1 = also the whole-frame fallback (never code 24); 2 = fallback may give 24 too (only after earlier codes)
  public static int Code(IntPtr h, int mode) {
    try { int dx, dy, cw, ch; using (var b = Grab(h, out dx, out dy, out cw, out ch)) return Scan(b, dx, dy, cw, ch, mode); }
    catch { return 0; }   // window still being created (zero size)
  }
  static int Pal(Color c) {   // exact palette of a code: R,B >= 245 (or B ~128 = page 2) and G = 10 * n within 2
    if (c.R < 245 || c.G > 242) return 0;
    int n = (c.G + 5) / 10; if (Math.Abs(c.G - n * 10) > 2) return 0;
    if (c.B >= 245) return n;
    if (c.B >= 118 && c.B <= 138) return 100 + n;
    return 0;
  }
  public static int Scan(Bitmap b, int dx, int dy, int cw, int ch, int mode) {
    int cc = Pal(b.GetPixel(dx + 25, dy + 25));
    if (cc == 0) { Color c = b.GetPixel(dx + 25, dy + 25); if (c.R >= 245 && c.G <= 242) { if (c.B >= 245) return (c.G + 5) / 10; if (c.B >= 118 && c.B <= 138) return 100 + (c.G + 5) / 10; } }
    else return cc;
    if (mode == 0) return 0;
    // whole-frame square search (the engine may centre the signal window); a candidate needs the exact code palette and a
    // 3x3 grid (8 px) of the same colour (loading-screen white or one bright pixel is not a code)
    for (int y = dy; y < dy + ch - 20; y += 12) for (int x = dx; x < dx + cw - 20; x += 12) {
      Color s = b.GetPixel(x, y); int n = Pal(s); if (n == 0) continue;
      bool sq = true;
      for (int j = 0; j < 3 && sq; j++) for (int i = 0; i < 3; i++) { Color t = b.GetPixel(x + 8 * i, y + 8 * j); if (t.R != s.R || t.G != s.G || t.B != s.B) { sq = false; break; } }
      if (sq && (n != 24 || mode >= 2)) return n;
    }
    return 0;
  }
  // video: client area at fps for seconds as raw BGRA to a stream; late grabs repeat the last frame
  public static void Record(IntPtr h, Stream o, int fps, int seconds) {
    int dx, dy, cw, ch; Grab(h, out dx, out dy, out cw, out ch).Dispose();
    var buf = new byte[cw * ch * 4]; var sw = Stopwatch.StartNew(); int written = 0, total = fps * seconds;
    while (written < total) {
      using (var full = Grab(h, out dx, out dy, out cw, out ch)) {
        var bd = full.LockBits(new Rectangle(dx, dy, cw, ch), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
        for (int y = 0; y < ch; y++) Marshal.Copy(bd.Scan0 + y * bd.Stride, buf, y * cw * 4, cw * 4);
        full.UnlockBits(bd);
      }
      int due = Math.Min(total, (int)(sw.ElapsedMilliseconds * fps / 1000) + 1);
      do { o.Write(buf, 0, buf.Length); written++; } while (written < due);
      long next = (long)written * 1000 / fps; long now = sw.ElapsedMilliseconds;
      if (next > now) System.Threading.Thread.Sleep((int)(next - now));
    }
  }
  // read-only state for the log and the input_touched_user check
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out Point p);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  public static uint FgPid() { uint pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid); return pid; }
  // QPC microseconds: same base as the server's GetMicrosecondCounter()
  public static long Us() { return (long)(Stopwatch.GetTimestamp() * 1000000.0 / Stopwatch.Frequency); }
  // start a process whose first window is shown without activation (STARTF_USESHOWWINDOW + SW_SHOWNOACTIVATE)
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct SI {
    public int cb; public string res, desk, title; public int x, y, xs, ys, xc, yc, fill, flags;
    public short show, res2; public IntPtr res3, sin, sout, serr; }
  [StructLayout(LayoutKind.Sequential)] struct PI { public IntPtr hp, ht; public int pid, tid; }
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcess(string app,
    StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string cwd, ref SI si, out PI pi);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
  public static int StartNoActivate(string exe, string args, string cwd) {
    var si = new SI(); si.cb = Marshal.SizeOf(si); si.flags = 1; si.show = 4;
    PI pi; var cmd = new StringBuilder("\"" + exe + "\" " + args);
    if (!CreateProcess(exe, cmd, IntPtr.Zero, IntPtr.Zero, false, 0, IntPtr.Zero, cwd, ref si, out pi))
      throw new System.ComponentModel.Win32Exception();
    CloseHandle(pi.ht); CloseHandle(pi.hp); return pi.pid;
  }
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);   // scan-ok: one hand-back after client start
  public static bool HandBack(IntPtr prev) { return SetForegroundWindow(prev); }   // scan-ok: one hand-back after client start
}
'@
}

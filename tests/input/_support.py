"""Shared fixtures: puts input/ on sys.path and builds fake snapshots. No live process is used."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'input') not in sys.path:
    sys.path.insert(0, str(ROOT / 'input'))

from nwn_windows import ProcessSnapshot, WindowSnapshot  # noqa: E402


DISPLAY1 = '\\\\.\\DISPLAY1'


def snap(monitor=DISPLAY1, primary=False, size=(800, 600), exe='C:/game/bin/win32/nwmain.exe', **window):
    fields = dict(hwnd=100, title_sha256='0' * 64, visible=True, enabled=True, iconic=False, responding=True,
                  window_bounds=(0, 0, size[0] + 16, size[1] + 39), client_size=size,
                  monitor_device=monitor, monitor_primary=primary)
    fields.update(window)
    return ProcessSnapshot(4242, 1_700_000_000_000_000_000, 'nwmain.exe', Path(exe), WindowSnapshot(**fields))

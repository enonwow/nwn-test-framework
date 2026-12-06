"""One SDL input request into the runner's own test client: own_child.py mode virtual_sdl plus a hold time.

Usage: python sdl_input.py < request.json      (the own_child.py request plus optional "hold_ms")
       python sdl_input.py --selftest          (checks the hold schedule only; nothing is sent)
       python sdl_input.py --help
Every guard of own_child.py applies unchanged (pid, creation time, parent pid, command line with
-userdirectory <profile>, executable sha256 from the policy file, monitor, request journal).
hold_ms (click / drag only, 0..1500): time between the button press and release; a drag spreads
  it over its moves. Without it: click ~0.1 s, drag ~0.5 s.
Output: the own_child.py JSON line plus "measured": {"hold_ms": press -> release as pushed,
  "events": n}; exit code of own_child.py, or 1 with error sdl_input_hold_invalid.
"""
import json
import sys
import time

DOWN, UP = (0x401).to_bytes(4, 'little'), (0x402).to_bytes(4, 'little')   # SDL_MOUSEBUTTONDOWN / UP


def schedule(action, steps, hold_ms):
    """The sleeps of own_virtual_sdl.dispatch_virtual (index from 1) with the press held hold_ms: click sleep 2 =
    after the press; drag sleep 2 = after the press, 3 .. steps + 2 = after each move, steps + 3 = before the
    release (kept: the last move must be consumed before the release)."""
    def at(i, t):
        if hold_ms is None: return t
        if action == 'click' and i == 2: return hold_ms / 1000.0
        if action == 'drag' and i == 2: return 0.03
        if action == 'drag' and 3 <= i <= steps + 2: return max(0.0, (hold_ms / 1000.0 - 0.03 - 0.12) / steps)
        return t
    return at


def main(raw):
    p = json.loads(raw)
    hold = p.pop('hold_ms', None)
    if hold is not None and (type(hold) is not int or not 0 <= hold <= 1500 or p.get('action') not in ('click', 'drag')):
        print(json.dumps({'ok': False, 'error': 'sdl_input_hold_invalid', 'submitted': False})); return 1
    import own_child
    import own_virtual_sdl as v
    marks = []
    call0, dispatch0 = v.RemoteSdl.call, v.dispatch_virtual

    def call(self, name, arg, buffer=None):
        r = call0(self, name, arg, buffer)
        if buffer is not None and buffer[:4] in (DOWN, UP): marks.append((buffer[:4], time.perf_counter()))
        return r

    def dispatch(p2, snap, revalidate, remote_factory=v.RemoteSdl, sleep=time.sleep):
        at, n = schedule(p2['action'], p2.get('steps', 8), hold), [0]

        def timed(t):
            n[0] += 1
            sleep(at(n[0], t))
        return dispatch0(p2, snap, revalidate, remote_factory, timed)

    v.RemoteSdl.call, v.dispatch_virtual = call, dispatch
    try:
        j, code = own_child.run([], lambda: json.dumps(p).encode())
    finally:
        v.RemoteSdl.call, v.dispatch_virtual = call0, dispatch0
    d = [t for k, t in marks if k == DOWN]
    u = [t for k, t in marks if k == UP]
    j['measured'] = {'hold_ms': round((u[-1] - d[0]) * 1000) if d and u else None, 'events': len(marks)}
    print(json.dumps(j))
    return code


def selftest():
    c = schedule('click', 8, 400)
    assert c(2, .1) == 0.4 and c(1, .05) == .05 and c(3, .1) == .1
    d = schedule('drag', 4, 1000)
    assert d(2, .1) == 0.03 and abs(d(3, .03) - 0.2125) < 1e-9 and d(7, .12) == .12
    assert schedule('drag', 8, None)(5, .03) == .03 and schedule('drag', 8, 150)(5, .03) == 0.0
    print('selftest ok')


if __name__ == '__main__':
    if sys.argv[1:] in (['--help'], ['-h']):
        print(__doc__.strip()); sys.exit(0)
    if sys.argv[1:] == ['--selftest']:
        selftest(); sys.exit(0)
    sys.exit(main(sys.stdin.buffer.read(65537)))

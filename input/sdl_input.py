"""SDL input into the runner's own test client: own_child.py mode virtual_sdl plus a hold time, for one batch or for
all batches of one bot request in one process.

Usage: python sdl_input.py < request.json      ({"batches": [batch, ...]} or one batch)
       python sdl_input.py --selftest          (checks the hold schedule only; nothing is sent)
       python sdl_input.py --help
batch = the own_child.py request plus optional "hold_ms" and "pause_ms"; at most 256 batches, 256 KiB in all.
Every guard of own_child.py applies to every batch unchanged (pid, creation time, parent pid, command line with
-userdirectory <profile>, executable sha256 from the policy file, monitor, request journal); batches run in order
and a failed batch does not stop the next one (the journal refuses every later batch only when a failed one may
have left a button or key held). A press is always followed by a release, also after a failure: then the receipt has
"release": sent | refused | failed: <code> (no "release" when nothing was held). The action deadline covers the hold. The exe is hashed once per process.
On Python older than 3.10 or 32-bit: one line {"ok": false, "error": "python_unsupported: ..."}, exit 1.
hold_ms (click / drag only, 0..1500): time between the button press and release; a drag spreads
  it over its moves. Without it: click ~0.1 s, drag ~0.5 s.
pause_ms (0..2000): wait before the batch.
Output: one line per batch, in order: the own_child.py JSON plus "measured": {"hold_ms": press -> release as
  pushed, "events": n}, or {"ok": false, "error": sdl_input_hold_invalid | sdl_input_pause_invalid}. A request
  that is not JSON or not a batch list answers one line with error sdl_input_request_invalid.
Exit code: 0 when every batch passed, else 1.
"""
import json
import sys
import time

# before any import that needs 3.10 (dataclass slots) or 64-bit (the SDL ABI): one clear line instead of a traceback
if sys.version_info < (3, 10) or sys.maxsize <= 2 ** 32:
    print(json.dumps({'ok': False, 'submitted': False, 'error': 'python_unsupported: the injector needs 64-bit Python 3.10 '
                      'or newer, this is %d.%d %d-bit (%s); set NWNTF_PYTHON to such a python.exe'
                      % (sys.version_info[0], sys.version_info[1], 64 if sys.maxsize > 2 ** 32 else 32, sys.executable)}))
    sys.exit(1)

DOWN, UP = (0x401).to_bytes(4, 'little'), (0x402).to_bytes(4, 'little')   # SDL_MOUSEBUTTONDOWN / UP
MAX_BYTES, MAX_BATCHES = 262144, 256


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


def refused(error):
    return {'ok': False, 'error': error, 'submitted': False}, 1


def one(p):
    """(answer, exit code) of one batch through own_child.run."""
    hold = p.pop('hold_ms', None)
    if hold is not None and (type(hold) is not int or not 0 <= hold <= 1500 or p.get('action') not in ('click', 'drag')):
        return refused('sdl_input_hold_invalid')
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
    return j, code


def main(raw, sleep=time.sleep):
    """Prints one answer line per batch; returns the exit code."""
    try:
        if len(raw) > MAX_BYTES: raise ValueError
        req = json.loads(raw)
        batches = req['batches'] if isinstance(req, dict) and 'batches' in req else [req]
        if not isinstance(batches, list) or not 1 <= len(batches) <= MAX_BATCHES or not all(isinstance(b, dict) for b in batches):
            raise ValueError
    except ValueError:
        print(json.dumps(refused('sdl_input_request_invalid')[0])); return 1
    worst = 0
    for b in batches:
        pause = b.pop('pause_ms', 0)
        if type(pause) is not int or not 0 <= pause <= 2000:
            j, code = refused('sdl_input_pause_invalid')
        else:
            sleep(pause / 1000.0)
            j, code = one(b)
        print(json.dumps(j), flush=True)
        worst = max(worst, code)
    return worst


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
    sys.exit(main(sys.stdin.buffer.read(MAX_BYTES + 1)))

"""Bounded, opt-in SDL2 event input into one registered own x64 game client.

No executable patch, injected library, system input, activation or bind writes.
The only remote calls are the qualified client's SDL_GetWindowID / SDL_PushEvent.
An accepted queue event is delivery, not a verified UI action.
Parts: sdl_events (request validation, event encoding), sdl_pe (export lookup),
sdl_admission (policy, mutex, journal), sdl_remote (remote calls).
"""
import time

from sdl_admission import admit_journal, admit_policy, virtual_guard  # noqa: F401  (entry imports them from here)
from sdl_events import KEY_CODES, event, extra_events, plan, release_of, text_chunks  # noqa: F401
from sdl_pe import pe_exports  # noqa: F401
from sdl_remote import RemoteSdl


def identity(s):
    """What must not change between the events of one action: the process, its exe and window, the client size and the
    monitor. Title and the hung flag are volatile (admit_policy checks readiness once per action)."""
    w = s.window
    return s.pid, s.created_at_ns, str(s.executable_path).lower(), w.hwnd, w.client_size, w.monitor_device, w.monitor_primary


def dispatch_virtual(p, snap, revalidate, remote_factory=RemoteSdl, sleep=time.sleep):
    try:   # refused before any event: say so, the caller must not report "unknown"
        action, points = plan(p, snap.window.client_size)
        remote = remote_factory(snap, admit_policy(p, snap))
    except Exception as exc:
        exc.submitted, exc.receipt = False, {'eventsQueued': 0, 'outcome': 'not_started'}
        raise
    sent = 0
    attempted = False
    held = None   # the release event of a pushed press until its own release is accepted
    want = identity(snap)

    def pause(t):   # the action deadline bounds the remote calls; intended waits (a hold up to 1.5 s) extend it
        t0 = time.monotonic(); sleep(t); remote.deadline += time.monotonic() - t0
    try:
        window = remote.call('SDL_GetWindowID', remote.window_pointer)
        if not 0 < window < 65536:
            raise ValueError('virtual_sdl_window_id_invalid')

        def send_buffer(buffer):
            nonlocal sent, attempted, held
            now = revalidate()
            if now is None or identity(now) != want: raise ValueError('virtual_sdl_identity_or_geometry_changed')
            attempted = True
            up = release_of(buffer)
            if up: held = up   # set before the push: a push that times out may still land
            if remote.call('SDL_PushEvent', 0, buffer) != 1:
                raise ValueError('virtual_sdl_event_filtered_or_failed')
            if held and buffer[:4] == held[:4]: held = None
            sent += 1

        def send(kind, point, down=False):
            send_buffer(event(kind, window, *point, down))
        if action in ('text', 'key', 'window'):
            for buffer in extra_events(p, window): send_buffer(buffer); pause(.1)
        if action not in ('text', 'key'):   # 'window' ends with a move to x, y
            send('move', points[0]); pause(.05)
        if action == 'wheel':
            for buffer in extra_events(p, window): send_buffer(buffer); pause(.05)
        if action in ('click', 'drag'):
            send('button', points[0], True); pause(.1)
            for point in points[1:]:
                send('move', point, True); pause(.03)
            # The client polls between queued events; let the last drag motion be consumed before the release.
            if action == 'drag': pause(.12)
            send('button', points[-1], False); pause(.1)
        return {'method': 'owned_process_SDL_PushEvent', 'action': action, 'eventsQueued': sent,
                'usesGlobalCursor': False, 'usesGlobalMouse': False, 'usesGlobalKeyboard': False,
                'changesFocus': False, 'patchesCode': False, 'changesBindsDirectly': False,
                'deviceStateModel': 'SDL event queue only; polling-state compatibility requires native proof',
                'semanticResultVerified': False, 'windowID': window}
    except Exception as exc:
        exc.submitted = attempted
        exc.receipt = {'eventsQueued': sent, 'pendingDataAllocations': len(remote.pending),
                       'outcome': 'unknown' if attempted else 'not_started'}
        if held:   # best effort, no identity check: the open handle still names the same process
            remote.deadline = max(remote.deadline, time.monotonic() + 0.6)
            try:
                exc.receipt['release'] = 'sent' if remote.call('SDL_PushEvent', 0, held) == 1 else 'refused'
            except Exception as error:   # noqa: BLE001
                exc.receipt['release'] = 'failed: %s' % error
        exc.input_clean = not held or exc.receipt['release'] == 'sent'
        raise
    finally:
        remote.close()

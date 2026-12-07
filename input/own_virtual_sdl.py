"""Bounded, opt-in SDL2 event input into one registered own x64 game client.

No executable patch, injected library, system input, activation or bind writes.
The only remote calls are the qualified client's SDL_GetWindowID / SDL_PushEvent.
An accepted queue event is delivery, not a verified UI action.
Parts: sdl_events (request validation, event encoding), sdl_pe (export lookup),
sdl_admission (policy, mutex, journal), sdl_remote (remote calls).
"""
import time

from sdl_admission import admit_journal, admit_policy, virtual_guard  # noqa: F401  (entry imports them from here)
from sdl_events import KEY_CODES, event, extra_events, plan, text_chunks  # noqa: F401
from sdl_pe import pe_exports  # noqa: F401
from sdl_remote import RemoteSdl


def dispatch_virtual(p, snap, revalidate, remote_factory=RemoteSdl, sleep=time.sleep):
    action, points = plan(p, snap.window.client_size)
    data = admit_policy(p, snap)
    remote = remote_factory(snap, data)
    sent = 0
    attempted = False
    try:
        window = remote.call('SDL_GetWindowID', remote.window_pointer)
        if not 0 < window < 65536:
            raise ValueError('virtual_sdl_window_id_invalid')

        def send_buffer(buffer):
            nonlocal sent, attempted
            if revalidate() != snap: raise ValueError('virtual_sdl_identity_or_geometry_changed')
            attempted = True
            if remote.call('SDL_PushEvent', 0, buffer) != 1:
                raise ValueError('virtual_sdl_event_filtered_or_failed')
            sent += 1

        def send(kind, point, down=False):
            send_buffer(event(kind, window, *point, down))
        if action in ('text', 'key', 'window'):
            for buffer in extra_events(p, window): send_buffer(buffer); sleep(.1)
        if action not in ('text', 'key'):   # 'window' ends with a move to x, y
            send('move', points[0]); sleep(.05)
        if action == 'wheel':
            for buffer in extra_events(p, window): send_buffer(buffer); sleep(.05)
        if action in ('click', 'drag'):
            send('button', points[0], True); sleep(.1)
            for point in points[1:]:
                send('move', point, True); sleep(.03)
            # The client polls between queued events; let the last drag motion be consumed before the release.
            if action == 'drag': sleep(.12)
            send('button', points[-1], False); sleep(.1)
        return {'method': 'owned_process_SDL_PushEvent', 'action': action, 'eventsQueued': sent,
                'usesGlobalCursor': False, 'usesGlobalMouse': False, 'usesGlobalKeyboard': False,
                'changesFocus': False, 'patchesCode': False, 'changesBindsDirectly': False,
                'deviceStateModel': 'SDL event queue only; polling-state compatibility requires native proof',
                'semanticResultVerified': False, 'windowID': window}
    except Exception as exc:
        exc.submitted = attempted
        exc.receipt = {'eventsQueued': sent, 'pendingDataAllocations': len(remote.pending),
                       'outcome': 'unknown' if attempted else 'not_started'}
        raise
    finally:
        remote.close()

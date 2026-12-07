"""A failed action must not leave a button or key held, a long hold must fit its deadline, and the journal must not
block forever after a failure that left the input clean or after its process is gone. Fake remotes only."""
import json
import os
import shutil
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ._support import snap
import own_virtual_sdl  # noqa: E402
import sdl_admission  # noqa: E402
import sdl_input  # noqa: E402


class Remote:
    """Fake RemoteSdl with the real deadline rule on a fake clock; push answers come from `answers` (default 1)."""
    def __init__(self, clock, answers=None, budget=2.5):
        self.clock, self.answers, self.events, self.pending = clock, list(answers or []), [], []
        self.window_pointer, self.deadline = 1, clock[0] + budget

    def call(self, name, arg, buffer=None):
        if self.clock[0] > self.deadline:
            raise TimeoutError('virtual_sdl_action_deadline_no_retry')
        if name == 'SDL_GetWindowID':
            return 5
        self.events.append(buffer)
        return self.answers.pop(0) if self.answers else 1

    def close(self):
        pass


def types(remote):
    return [struct.unpack_from('<I', e)[0] for e in remote.events]


class StuckRelease(unittest.TestCase):
    def dispatch(self, p, revalidate=None, answers=None, budget=2.5, sleep=None):
        clock, s = [100.0], snap(size=(800, 600))
        remote = Remote(clock, answers, budget)
        n = [0]

        def check():
            n[0] += 1
            return revalidate(s, n[0]) if revalidate else s

        def advance(t):
            clock[0] += (sleep or (lambda _i, x: x))(n[0], t)
        with mock.patch.object(own_virtual_sdl, 'admit_policy', return_value=b''), \
                mock.patch.object(own_virtual_sdl.time, 'monotonic', lambda: clock[0]):
            try:
                return own_virtual_sdl.dispatch_virtual(p, s, check, lambda *_: remote, advance), remote, None
            except Exception as exc:   # noqa: BLE001  (the test reads the receipt)
                return None, remote, exc

    # FAILS WHEN: an identity check that fails after the button press leaves the button down (no release queued)
    def test_click_released_after_failure(self):
        _, remote, exc = self.dispatch({'action': 'click', 'x': 5, 'y': 6}, lambda s, i: s if i < 3 else None)
        self.assertEqual('virtual_sdl_identity_or_geometry_changed', str(exc))
        self.assertEqual([0x400, 0x401, 0x402], types(remote))
        self.assertEqual(('sent', True), (exc.receipt['release'], exc.input_clean))

    # FAILS WHEN: a key whose key-up was refused stays down without a second release attempt, or reports clean
    def test_key_release_refused_is_reported(self):
        _, remote, exc = self.dispatch({'action': 'key', 'x': 5, 'y': 6, 'key': 'Return'}, answers=[1, 0, 0])
        self.assertEqual([0x300, 0x301, 0x301], types(remote))
        self.assertEqual(('refused', False), (exc.receipt['release'], exc.input_clean))

    # FAILS WHEN: a failure before any press reports a release or a held input
    def test_no_press_no_release(self):
        _, remote, exc = self.dispatch({'action': 'move', 'x': 5, 'y': 6}, answers=[0])
        self.assertNotIn('release', exc.receipt)
        self.assertTrue(exc.input_clean)

    # FAILS WHEN: the per-event check compares volatile window fields (title, hung flag) instead of identity
    def test_volatile_fields_do_not_stop(self):
        def flaky(s, _i):
            return s.__class__(s.pid, s.created_at_ns, s.process_name, s.executable_path,
                               s.window.__class__(**dict(vars_of(s.window), responding=False, title_sha256='1' * 64)))
        out, remote, exc = self.dispatch({'action': 'click', 'x': 5, 'y': 6}, flaky)
        self.assertIsNone(exc)
        self.assertEqual(3, out['eventsQueued'])
        moved = lambda s, _i: s.__class__(s.pid, s.created_at_ns, s.process_name, s.executable_path,  # noqa: E731
                                           s.window.__class__(**dict(vars_of(s.window), hwnd=99)))
        self.assertEqual('virtual_sdl_identity_or_geometry_changed', str(self.dispatch({'action': 'move', 'x': 5, 'y': 6}, moved)[2]))

    # FAILS WHEN: a 1500 ms hold runs into the fixed action deadline (the release then never reaches the client)
    def test_deadline_covers_hold(self):
        for action in ({'action': 'click', 'x': 5, 'y': 6}, {'action': 'drag', 'x': 5, 'y': 6, 'to_x': 50, 'to_y': 60}):
            at = sdl_input.schedule(action['action'], 8, 1500)
            calls = [0]

            def hold(_i, t):
                calls[0] += 1
                return at(calls[0], t)
            out, remote, exc = self.dispatch(action, budget=0.5, sleep=hold)
            self.assertIsNone(exc, action)
            self.assertEqual(0x402, types(remote)[-1])


def vars_of(window):
    return {f: getattr(window, f) for f in window.__dataclass_fields__}


class JournalAfterFailure(unittest.TestCase):
    def setUp(self):
        self.profile = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.profile, True)
        self.p = {'record': {'userDir': str(self.profile)}}

    def guarded(self, request_id, exc=None):
        with mock.patch.object(sdl_admission, 'admit_policy', return_value=b''):
            try:
                with sdl_admission.virtual_guard(dict(self.p, request_id=request_id), snap()):
                    if exc:
                        raise exc
            except ValueError as e:
                return str(e)
        return 'ok'

    def failed(self, code, **attrs):
        e = ValueError(code)
        for k, v in attrs.items():
            setattr(e, k, v)
        return e

    def state(self):
        return json.loads((self.profile / sdl_admission.JOURNAL_NAME).read_text(encoding='utf-8'))['state']

    # FAILS WHEN: a refused request (bad point) or a failed action whose button was released blocks every later request
    @unittest.skipUnless(os.name == 'nt', 'Windows mutex')
    def test_clean_failure_does_not_block(self):
        self.assertEqual('virtual_sdl_outside_client', self.guarded('r1', ValueError('virtual_sdl_outside_client')))
        self.assertEqual('failed', self.state())
        self.assertEqual('x', self.guarded('r2', self.failed('x', submitted=True, input_clean=True)))
        self.assertEqual('ok', self.guarded('r3'))
        self.assertEqual('completed', self.state())

    # FAILS WHEN: a failure that may have left a button held does not block the next request of that client
    @unittest.skipUnless(os.name == 'nt', 'Windows mutex')
    def test_held_failure_blocks(self):
        self.guarded('r1', self.failed('x', submitted=True, input_clean=False))
        self.assertEqual('pending', self.state())
        message = self.guarded('r2')
        self.assertTrue(message.startswith('virtual_sdl_previous_outcome_unknown_restart_owned_client'), message)
        self.assertIn(sdl_admission.JOURNAL_NAME, message)


class StaleJournal(unittest.TestCase):
    ME = {'pid': 4242, 'created_at_ns': '1'}
    OLD = {'identity': {'pid': 7, 'created_at_ns': '1700000000000000000'}, 'state': 'pending'}

    def admit(self, create_time=None):
        proc = mock.Mock(**{'create_time.return_value': create_time})
        gone = mock.patch('psutil.Process', side_effect=__import__('psutil').NoSuchProcess(7))
        with (gone if create_time is None else mock.patch('psutil.Process', return_value=proc)), \
                mock.patch('psutil.pid_exists', return_value=True):
            return sdl_admission.admit_journal(self.OLD, self.ME, 'r1', 'J')

    # FAILS WHEN: a pending journal of a closed client blocks because its pid was reused by another process
    def test_pid_reused_is_cleared(self):
        self.assertEqual([], self.admit(create_time=1800000000.0))
        self.assertEqual([], self.admit())

    # FAILS WHEN: a pending journal of a client that still runs is cleared, or the refusal does not name pid and file
    def test_old_client_alive_refused(self):
        with self.assertRaises(ValueError) as cm:
            self.admit(create_time=1700000000.0)
        self.assertTrue(str(cm.exception).startswith('virtual_sdl_previous_process_must_be_closed'))
        self.assertIn('pid 7', str(cm.exception))
        self.assertIn('J', str(cm.exception))


if __name__ == '__main__':
    unittest.main()

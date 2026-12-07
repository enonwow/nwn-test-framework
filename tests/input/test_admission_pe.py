"""Policy and journal admission, PE export parsing and dispatch of input/ with fake remotes only."""
import hashlib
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
import sdl_pe  # noqa: E402

MONITOR = '\\\\.\\DISPLAY2'


class PolicyAdmission(unittest.TestCase):
    # FAILS WHEN: admit_policy admits a wrong key set, a disabled policy, another profile, an unknown
    # executable, another monitor, or a primary monitor without allow_primary (or refuses it with it)
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.profile = self.dir / 'profiles' / 'p1'
        self.profile.mkdir(parents=True)
        self.exe = self.dir / 'nwmain.exe'
        self.exe.write_bytes(b'MZ fake client')
        sha = hashlib.sha256(b'MZ fake client').hexdigest()
        self.policy = {'version': 1, 'user_dir': str(self.profile), 'enabled': True, 'monitor': MONITOR,
                       'executable_sha256': sha}
        # what the injector reads itself: the clone's nwntf.json and the real process command line
        self.cfg = {'profiles_dir': str(self.dir / 'profiles'), 'qualified_exe_sha256': [sha]}
        self.cmdline = ['nwmain.exe', '-userdirectory', str(self.profile), '+TestNewModule', 'm']

    def admit(self, policy=None, primary=False, size=(800, 600), env=None):
        file = self.dir / 'policy.json'
        policy = self.policy if policy is None else policy
        file.write_text(json.dumps(policy), encoding='utf-8-sig')
        p = {'record': {'userDir': policy.get('user_dir', str(self.profile))}, 'expected_client_size': [800, 600]}
        proc = mock.Mock(**{'cmdline.return_value': self.cmdline})
        with mock.patch.dict(os.environ, dict({sdl_admission.POLICY_ENV: str(file), sdl_admission.QUALIFY_ENV: ''}, **(env or {}))), \
                mock.patch.object(sdl_admission.config, 'load', return_value=self.cfg), mock.patch('psutil.Process', return_value=proc):
            return sdl_admission.admit_policy(p, snap(MONITOR, primary, size, str(self.exe)))

    def code(self, **kw):
        with self.assertRaises(ValueError) as cm:
            self.admit(**kw)
        return str(cm.exception)

    def test_accepts_secondary(self):
        self.assertEqual(b'MZ fake client', self.admit())

    def test_policy_env_missing(self):
        with mock.patch.dict(os.environ, {sdl_admission.POLICY_ENV: ''}):
            with self.assertRaises(ValueError) as cm:
                sdl_admission.admit_policy({}, snap())
        self.assertEqual('virtual_sdl_not_operator_enabled', str(cm.exception))

    def test_wrong_key_set(self):
        self.assertEqual('virtual_sdl_policy_shape', self.code(policy=dict(self.policy, extra=1)))
        self.assertEqual('virtual_sdl_policy_shape', self.code(policy={k: v for k, v in self.policy.items() if k != 'monitor'}))
        self.assertEqual('virtual_sdl_policy_shape', self.code(policy=dict(self.policy, enabled=1)))
        self.assertEqual('virtual_sdl_policy_shape', self.code(policy=dict(self.policy, allow_primary='yes')))

    def test_sha_mismatch(self):
        self.assertEqual('virtual_sdl_unqualified_executable', self.code(policy=dict(self.policy, executable_sha256='0' * 64)))

    def test_profile_monitor_size(self):
        other = self.dir / 'other'
        other.mkdir()
        self.assertEqual('virtual_sdl_profile_not_admitted', self.code(policy=dict(self.policy, user_dir=str(other))))
        self.assertEqual('virtual_sdl_monitor_not_admitted', self.code(policy=dict(self.policy, monitor='\\\\.\\DISPLAY9')))
        self.assertEqual('virtual_sdl_size_changed', self.code(size=(801, 600)))

    # FAILS WHEN: the 21 MB exe is read and hashed again for the second admission of a batch or for a later batch
    def test_exe_hashed_once(self):
        sdl_admission.exe_image.cache_clear()
        with mock.patch.object(sdl_admission.hashlib, 'sha256', wraps=hashlib.sha256) as sha:
            self.admit(); self.admit(); self.admit()
        self.assertEqual(1, sha.call_count)

    def test_primary_needs_allow_primary(self):
        self.assertEqual('virtual_sdl_monitor_not_admitted', self.code(primary=True))
        self.assertEqual('virtual_sdl_monitor_not_admitted', self.code(policy=dict(self.policy, allow_primary=False), primary=True))
        self.assertEqual(b'MZ fake client', self.admit(policy=dict(self.policy, allow_primary=True), primary=True))

    # Identity from nwntf.json. FAILS WHEN: the injector trusts the caller's policy instead of nwntf.json and the real command line:
    # a client without -userdirectory under profiles_dir, or an exe sha not in qualified_exe_sha256, is admitted
    def test_wrong_userdirectory(self):
        outside = self.dir / 'real-game-home'
        outside.mkdir()
        for args in ([], ['-userdirectory', str(outside)], ['-userdirectory', str(self.dir / 'profiles')],
                     ['-userdirectory', str(self.profile), '-userdirectory', str(self.profile)]):
            self.cmdline = ['nwmain.exe'] + args
            self.assertEqual('virtual_sdl_not_a_framework_profile', self.code())
        self.cmdline = ['nwmain.exe', '-userdirectory', str(outside)]
        self.assertEqual('virtual_sdl_not_a_framework_profile', self.code(policy=dict(self.policy, user_dir=str(outside))))

    def test_real_dir_differs_from_policy(self):
        other = self.dir / 'profiles' / 'p2'
        other.mkdir()
        self.cmdline = ['nwmain.exe', '-userdirectory', str(other)]
        self.assertEqual('virtual_sdl_profile_not_admitted', self.code())

    # FAILS WHEN: a framework-profile client is admitted with arguments other than the runner's two forms
    # (+TestNewModule <m>, or +connect <addr> [+password <pw>]), or one of those forms is refused
    def test_runner_argument_forms(self):
        base = ['nwmain.exe', '-userdirectory', str(self.profile)]
        for good in (['+TestNewModule', 'm'], ['+connect', '127.0.0.1:5121'], ['+CONNECT', 'h:1', '+password', 'pw']):
            self.cmdline = base + good
            self.assertEqual(b'MZ fake client', self.admit(), good)
        for bad in ([], ['+connect'], ['+TestNewModule', 'm', '+connect', 'h:1'], ['+connect', 'h:1', '-dmc'],
                    ['+connect', 'h:1', '+password'], ['+LoadNewModule', 'm'], ['+connect', 'h:1', '+password', 'p', 'x']):
            self.cmdline = base + bad
            self.assertEqual('virtual_sdl_unexpected_arguments', self.code(), bad)

    def test_sha_not_in_config(self):
        self.cfg['qualified_exe_sha256'] = ['1' * 64]
        self.assertEqual('virtual_sdl_unqualified_executable', self.code())
        self.assertEqual(b'MZ fake client', self.admit(env={sdl_admission.QUALIFY_ENV: '1'}))   # tools/qualify.py one-run path

    def test_config_missing(self):
        with mock.patch.object(sdl_admission.config, 'load', side_effect=sdl_admission.config.ConfigError('x')):
            with self.assertRaises(ValueError) as cm:
                sdl_admission.admit_identity(snap(), '0' * 64, str(self.profile))
        self.assertEqual('virtual_sdl_config_unreadable', str(cm.exception))


class JournalAdmission(unittest.TestCase):
    # FAILS WHEN: the journal admits a duplicate request id or any request after a pending (unknown) outcome
    ME = {'pid': 4242, 'created_at_ns': '1'}

    def test_duplicate_request(self):
        prev = {'identity': self.ME, 'state': 'completed', 'recent_requests': ['r1', 'r2']}
        with self.assertRaises(ValueError) as cm:
            sdl_admission.admit_journal(prev, self.ME, 'r2')
        self.assertEqual('virtual_sdl_duplicate_request_no_retry', str(cm.exception))
        self.assertEqual(['r1', 'r2'], sdl_admission.admit_journal(prev, self.ME, 'r3'))

    def test_pending_same_process(self):
        with self.assertRaises(ValueError) as cm:
            sdl_admission.admit_journal({'identity': self.ME, 'state': 'pending'}, self.ME, 'r9')
        self.assertTrue(str(cm.exception).startswith('virtual_sdl_previous_outcome_unknown_restart_owned_client: '))

    def test_pending_other_process(self):
        prev = {'identity': {'pid': 7, 'created_at_ns': '2000000000'}, 'state': 'pending'}
        with mock.patch.object(sdl_admission, 'alive', return_value=True), self.assertRaises(ValueError) as cm:
            sdl_admission.admit_journal(prev, self.ME, 'r1')
        self.assertTrue(str(cm.exception).startswith('virtual_sdl_previous_process_must_be_closed: '))
        with mock.patch.object(sdl_admission, 'alive', return_value=False):
            self.assertEqual([], sdl_admission.admit_journal(prev, self.ME, 'r1'))

    def test_request_id(self):
        for bad in ('', 'a' * 81, 'a b', 'r/1', 5):
            with self.assertRaises(ValueError):
                sdl_admission.check_request_id(bad)
        sdl_admission.check_request_id('st1234-5_a')


def synthetic_pe(names=('SDL_PushEvent', 'SDL_GetWindowID', sdl_pe.WINDOW_EXPORT, 'other'), machine=0x8664, forward=False):
    """A minimal PE32+ image: one section (RVA 0x1000, file 0x400) holding the export directory."""
    data = bytearray(0x800)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 0x40)
    struct.pack_into('<4sHH12xH', data, 0x40, b'PE\0\0', machine, 1, 240)
    opt = 0x40 + 24
    struct.pack_into('<H', data, opt, 0x20b)
    struct.pack_into('<II', data, opt + 112, 0x1000, 0x100)  # export directory rva, size
    struct.pack_into('<8sIIII', data, opt + 240, b'.data', 0x400, 0x1000, 0x400, 0x400)
    n = len(names)
    names_rva, ords_rva, funcs_rva, str_rva = 0x1040, 0x1060, 0x1070, 0x1090
    struct.pack_into('<IIHHIIIIIII', data, 0x400, 0, 0, 0, 0, 0, 1, n, n, funcs_rva, names_rva, ords_rva)
    for i, name in enumerate(names):
        struct.pack_into('<I', data, names_rva - 0xC00 + 4 * i, str_rva)
        struct.pack_into('<H', data, ords_rva - 0xC00 + 2 * i, i)
        struct.pack_into('<I', data, funcs_rva - 0xC00 + 4 * i, 0x1010 if forward else 0x1200 + 16 * i)
        data[str_rva - 0xC00:str_rva - 0xC00 + len(name) + 1] = name.encode() + b'\0'
        str_rva += len(name) + 1
    return bytes(data)


class PeExports(unittest.TestCase):
    # FAILS WHEN: the export parser accepts a non-PE, a 32-bit image, a truncated file, a forwarded
    # export or a table without all three SDL exports, or maps a valid export to the wrong offset
    def code(self, data):
        with self.assertRaises(ValueError) as cm:
            sdl_pe.pe_exports(data)
        return str(cm.exception)

    def test_valid(self):
        found = sdl_pe.pe_exports(synthetic_pe())
        self.assertEqual(sdl_pe.EXPORTS, set(found))
        self.assertEqual((0x1200, 0x600), found['SDL_PushEvent'])

    def test_rejects(self):
        self.assertEqual('virtual_sdl_pe_signature', self.code(b'XX' + synthetic_pe()[2:]))
        self.assertEqual('virtual_sdl_requires_x64', self.code(synthetic_pe(machine=0x14c)))
        self.assertEqual('virtual_sdl_pe_bounds', self.code(synthetic_pe()[:0x100]))
        self.assertEqual('virtual_sdl_forwarded_export', self.code(synthetic_pe(forward=True)))
        self.assertEqual('virtual_sdl_required_exports_missing', self.code(synthetic_pe(names=('SDL_PushEvent', 'x'))))


class Dispatch(unittest.TestCase):
    # FAILS WHEN: a click queues other than move/press/release, an identity change does not stop the
    # batch, or a failure does not report submitted / outcome correctly
    class Remote:
        def __init__(self, _snap, _data, push=1):
            self.window_pointer, self.pending, self.events, self.push, self.deadline = 1, [], [], push, 0.0

        def call(self, name, arg, buffer=None):
            if name == 'SDL_GetWindowID':
                return 5
            self.events.append(buffer)
            return self.push

        def close(self):
            pass

    def run_dispatch(self, p, revalidate, push=1):
        s = snap(size=(800, 600))
        remotes = []

        def factory(a, b):
            remotes.append(self.Remote(a, b, push))
            return remotes[-1]
        with mock.patch.object(own_virtual_sdl, 'admit_policy', return_value=b''):
            out = own_virtual_sdl.dispatch_virtual(p, s, lambda: revalidate(s), factory, lambda _t: None)
        return out, remotes[0]

    def test_click(self):
        out, remote = self.run_dispatch({'action': 'click', 'x': 5, 'y': 6}, lambda s: s)
        self.assertEqual((3, 5), (out['eventsQueued'], out['windowID']))
        self.assertEqual([0x400, 0x401, 0x402], [struct.unpack_from('<I', e)[0] for e in remote.events])

    def test_identity_changed(self):
        with self.assertRaises(ValueError) as cm:
            self.run_dispatch({'action': 'key', 'x': 5, 'y': 6, 'key': 'Return'}, lambda s: None)
        self.assertEqual(('virtual_sdl_identity_or_geometry_changed', False), (str(cm.exception), cm.exception.submitted))
        self.assertEqual('not_started', cm.exception.receipt['outcome'])

    # FAILS WHEN: a request refused before the first event (outside the client, seen in game) reports submitted
    # unknown instead of False
    def test_refused_before_events(self):
        with self.assertRaises(ValueError) as cm:
            self.run_dispatch({'action': 'click', 'x': 5000, 'y': 5000}, lambda s: s)
        self.assertEqual(('virtual_sdl_outside_client', False, 'not_started'),
                         (str(cm.exception), cm.exception.submitted, cm.exception.receipt['outcome']))

    # FAILS WHEN: a window action does not queue window events for the client's own window first and then one
    # move to x, y (server mode: the character list acts on them), or queues a button event
    def test_window(self):
        out, remote = self.run_dispatch({'action': 'window', 'x': 5, 'y': 6}, lambda s: s)
        types = [struct.unpack_from('<I', e)[0] for e in remote.events]
        self.assertEqual([0x200] * 4 + [0x400], types)
        self.assertEqual([(5, e) for e in (1, 3, 10, 12)], [struct.unpack_from('<IB', e, 8) for e in remote.events[:4]])
        self.assertEqual((5, 6), struct.unpack_from('<ii', remote.events[4], 20))

    def test_event_refused(self):
        with self.assertRaises(ValueError) as cm:
            self.run_dispatch({'action': 'move', 'x': 5, 'y': 6}, lambda s: s, push=0)
        self.assertEqual(('virtual_sdl_event_filtered_or_failed', True, 'unknown'),
                         (str(cm.exception), cm.exception.submitted, cm.exception.receipt['outcome']))


if __name__ == '__main__':
    unittest.main()

"""Request validation, event encoding, hold schedule, entry protocol and placement guards of input/."""
import contextlib
import io
import json
import struct
import unittest
import unittest.mock

from ._support import snap
import own_child  # noqa: E402
import own_placement  # noqa: E402
import sdl_events  # noqa: E402
import sdl_input  # noqa: E402
from nwn_windows import NwnWindowsInputFailure  # noqa: E402


def req(**kw):
    return dict({'x': 10, 'y': 10, 'action': 'click'}, **kw)


class RequestValidation(unittest.TestCase):
    # FAILS WHEN: plan() accepts an unknown action, a stray field, a point outside the client, an
    # out-of-range wheel, an invalid or too long text, a key outside KEY_CODES or a bad drag step count
    def reject(self, code, **kw):
        with self.assertRaises(ValueError) as cm:
            sdl_events.plan(req(**kw), (800, 600))
        self.assertEqual(code, str(cm.exception))

    def test_unknown_action(self):
        self.reject('virtual_sdl_unknown_action', action='doubleclick')

    def test_unexpected_fields(self):
        self.reject('virtual_sdl_unexpected_drag_fields', to_x=5)
        self.reject('virtual_sdl_unexpected_action_field', wheel_y=1)
        self.reject('virtual_sdl_unexpected_action_field', action='key', key='Tab', text='a')

    def test_outside_client(self):
        self.reject('virtual_sdl_outside_client', x=800)
        self.reject('virtual_sdl_outside_client', y=-1)
        self.reject('virtual_sdl_outside_client', x=1.5)

    def test_wheel_limits(self):
        self.reject('virtual_sdl_wheel_limit', action='wheel', wheel_y=11)
        self.reject('virtual_sdl_wheel_limit', action='wheel', wheel_y=0)
        self.reject('virtual_sdl_wheel_limit', action='wheel', wheel_x=True)
        self.assertEqual('wheel', sdl_events.plan(req(action='wheel', wheel_y=-10), (800, 600))[0])

    def test_text_limits(self):
        self.reject('virtual_sdl_text_limit_16_codepoints', action='text', text='a' * 17)
        self.reject('virtual_sdl_text_invalid_use_key_for_controls', action='text', text='a\n')
        self.reject('virtual_sdl_text_invalid_use_key_for_controls', action='text', text='')
        self.assertEqual(16, len(sdl_events.text_chunks('b' * 16)))

    def test_key_not_allowed(self):
        self.reject('virtual_sdl_key_not_allowed', action='key', key='LeftAlt')
        self.reject('virtual_sdl_key_not_allowed', action='key', key='w')

    def test_drag_steps(self):
        self.reject('virtual_sdl_step_limit', action='drag', to_x=50, to_y=50, steps=1)
        action, points = sdl_events.plan(req(action='drag', to_x=50, to_y=30, steps=4), (800, 600))
        self.assertEqual(('drag', 5, (50, 30)), (action, len(points), points[-1]))


class EventEncoding(unittest.TestCase):
    # FAILS WHEN: an encoded event is not the 56-byte SDL_Event, carries the wrong type, or a key
    # has a scancode / keycode pair that differs from SDL2
    def test_sizes_and_types(self):
        cases = [(sdl_events.event('move', 7, 1, 2), 0x400), (sdl_events.event('button', 7, 1, 2, True), 0x401),
                 (sdl_events.event('button', 7, 1, 2, False), 0x402), (sdl_events.key_event(7, 'Tab', True), 0x300),
                 (sdl_events.key_event(7, 'Tab', False), 0x301)]
        cases += [(e, 0x403) for e in sdl_events.extra_events(req(action='wheel', wheel_y=2), 7)]
        cases += [(e, 0x303) for e in sdl_events.extra_events(req(action='text', text='ab'), 7)]
        for data, kind in cases:
            self.assertEqual(56, len(data))
            self.assertEqual((kind, 7), struct.unpack_from('<I4xI', data))

    def test_key_codes(self):
        k = sdl_events.KEY_CODES
        expected = {'Return': (40, 13), 'Escape': (41, 27), 'Tab': (43, 9), 'Space': (44, 32), 'Backspace': (42, 8),
                    'Delete': (76, 0x4000004C), 'Home': (74, 0x4000004A), 'End': (77, 0x4000004D),
                    'Right': (79, 0x4000004F), 'Left': (80, 0x40000050), 'Down': (81, 0x40000051), 'Up': (82, 0x40000052),
                    'A': (4, 97), 'D': (7, 100), 'S': (22, 115), 'W': (26, 119), '1': (30, 49), '9': (38, 57), '0': (39, 48), 'I': (12, 105), 'Z': (29, 122),
                    'F1': (58, 0x4000003A), 'F12': (69, 0x40000045)}
        for name, pair in expected.items():
            self.assertEqual(pair, k[name], name)
        self.assertEqual(10 + 12, len([n for n in k if n.isdigit() or (n[0] == 'F' and n[1:].isdigit())]))

    def test_key_event_layout(self):
        data = sdl_events.key_event(3, 'F5', True)
        self.assertEqual((0x300, 3, 1, 62, 0x4000003E), struct.unpack_from('<I4xIB3xii', data))
        e_acute = chr(0xE9)
        text = sdl_events.extra_events(req(action='text', text=e_acute), 3)[0]
        self.assertEqual(b'\xc3\xa9\0', text[12:15])


class HoldSchedule(unittest.TestCase):
    # FAILS WHEN: hold_ms does not set the press duration of a click / drag or an invalid hold is accepted
    def test_selftest(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            sdl_input.selftest()
        self.assertIn('selftest ok', out.getvalue())

    def test_click_and_drag(self):
        self.assertEqual(1.5, sdl_input.schedule('click', 8, 1500)(2, .1))
        drag = sdl_input.schedule('drag', 2, 750)
        self.assertAlmostEqual(0.3, drag(3, .03))
        self.assertEqual(.12, drag(5, .12))

    def test_invalid_hold(self):
        for bad in ({'action': 'click', 'hold_ms': 1501}, {'action': 'move', 'hold_ms': 10}, {'action': 'click', 'hold_ms': '5'}):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(1, sdl_input.main(json.dumps(bad)))
            self.assertEqual('sdl_input_hold_invalid', json.loads(out.getvalue())['error'])


class EntryProtocol(unittest.TestCase):
    # FAILS WHEN: the entry accepts an unknown argument or a mutating request through the read-only env path
    def test_unknown_argument(self):
        out, code = own_child.run(['--other'], lambda: b'')
        self.assertEqual((1, 'unknown_helper_argument', None), (code, out['error'], out['submitted']))

    def test_guard_env_is_read_only(self):
        with unittest.mock.patch.dict('os.environ', {own_child.GUARD_ENV: json.dumps({'mode': 'virtual_sdl'})}):
            out, code = own_child.run(['--guard-env'], lambda: b'')
        self.assertEqual((1, 'force_guard_must_be_read_only', False), (code, out['error'], out['submitted']))


class Placement(unittest.TestCase):
    # FAILS WHEN: placement accepts a missing monitor, or the primary monitor without allow_primary_placement
    def place(self, primary, **p):
        info = lambda _pl, _t: {'primary': primary, 'work_area': (0, 0, 1920, 1040)}  # noqa: E731
        s = snap(primary=primary)

        class Atom:
            def place(self, *_a):
                return {'changes_window_size': False}
        return own_placement.place_owned_window(dict({'record': {}}, **p), s, None, lambda _p, _pr: s, Atom(), info)

    def code(self, primary, **p):
        with self.assertRaises(NwnWindowsInputFailure) as cm:
            self.place(primary, **p)
        return str(cm.exception), cm.exception.submitted

    def test_rejects(self):
        self.assertEqual(('only_configured_monitors_allowed', False), self.code(False))
        self.assertEqual(('own_child_primary_placement_not_authorized', False), self.code(True, target_monitor='\\\\.\\DISPLAY1'))
        self.assertEqual(('own_child_primary_placement_policy_invalid', False),
                         self.code(True, target_monitor='\\\\.\\DISPLAY1', allow_primary_placement=1))

    def test_primary_allowed(self):
        _, receipt = self.place(True, target_monitor='\\\\.\\DISPLAY1', allow_primary_placement=True)
        self.assertTrue(receipt['target_monitor_primary'])


if __name__ == '__main__':
    unittest.main()

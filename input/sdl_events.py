"""Request validation and SDL2 event encoding (64-bit public ABI, 56-byte SDL_Event)."""
import struct

EVENT_SIZE = 56
SDL_KEYDOWN, SDL_KEYUP, SDL_TEXTINPUT = 0x300, 0x301, 0x303
SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP, SDL_MOUSEWHEEL = 0x400, 0x401, 0x402, 0x403
SDL_WINDOWEVENT = 0x200
# action 'window': SDL_WINDOWEVENT_SHOWN, EXPOSED, ENTER, FOCUS_GAINED for the client's own window, queued only (the
# OS focus and SDL's own focus state stay as they are); some screens (a server's character list) act on them
WINDOW_EVENTS = (1, 3, 10, 12)

# name -> (SDL_Scancode, SDL_Keycode). Scancodes from SDL_scancode.h (USB HID usage ids):
# A..Z=4..29, 1..9=30..38, 0=39, Return=40, Escape=41, Backspace=42, Tab=43, Space=44,
# F1..F12=58..69, Home=74, Delete=76, End=77, Right=79, Left=80, Down=81, Up=82.
# Keycodes: printable keys use their character; the others are scancode | 0x40000000.
_SCANCODE_MASK = 1 << 30
KEY_CODES = {'Backspace': (42, 8), 'Delete': (76, 1073741900),
             'Enter': (40, 13), 'Return': (40, 13), 'Tab': (43, 9), 'Escape': (41, 27), 'Space': (44, 32),
             'Home': (74, 1073741898), 'End': (77, 1073741901),
             'Left': (80, 1073741904), 'Right': (79, 1073741903),
             'Up': (82, 1073741906), 'Down': (81, 1073741905),
             '0': (39, ord('0'))}
KEY_CODES.update({chr(65 + i): (4 + i, 97 + i) for i in range(26)})   # A..Z
KEY_CODES.update({str(d): (29 + d, ord(str(d))) for d in range(1, 10)})
KEY_CODES.update({'F%d' % n: (57 + n, (57 + n) | _SCANCODE_MASK) for n in range(1, 13)})


def plan(p, size):
    def point(x, y):
        if any(type(v) is not int for v in (x, y)) or not (0 <= x < size[0] and 0 <= y < size[1]):
            raise ValueError('virtual_sdl_outside_client')
        return x, y
    start = point(p['x'], p['y'])
    action = p['action']
    if action not in ('move', 'click', 'drag', 'wheel', 'text', 'key', 'window'):
        raise ValueError('virtual_sdl_unknown_action')
    if action != 'drag' and any(k in p for k in ('to_x', 'to_y', 'steps')):
        raise ValueError('virtual_sdl_unexpected_drag_fields')
    fields = {'wheel': {'wheel_x', 'wheel_y'}, 'text': {'text'}, 'key': {'key'}}
    for key in ('wheel_x', 'wheel_y', 'text', 'key'):
        if key in p and key not in fields.get(action, set()):
            raise ValueError('virtual_sdl_unexpected_action_field')
    if action == 'wheel':
        dx, dy = p.get('wheel_x', 0), p.get('wheel_y', 0)
        if any(type(v) is not int or not -10 <= v <= 10 for v in (dx, dy)) or (dx, dy) == (0, 0):
            raise ValueError('virtual_sdl_wheel_limit')
    if action == 'text': text_chunks(p.get('text'))
    if action == 'key' and p.get('key') not in KEY_CODES:
        raise ValueError('virtual_sdl_key_not_allowed')
    points = [start]
    if action == 'drag':
        end = point(p['to_x'], p['to_y'])
        steps = p.get('steps', 8)
        if type(steps) is not int or not 2 <= steps <= 16:
            raise ValueError('virtual_sdl_step_limit')
        points += [(round(start[0] + (end[0] - start[0]) * i / steps), round(start[1] + (end[1] - start[1]) * i / steps))
                   for i in range(1, steps + 1)]
    return action, points


def event(kind, window, x, y, down=False):
    data = bytearray(EVENT_SIZE)
    if kind == 'move':
        struct.pack_into('<IIIIIiiii', data, 0, SDL_MOUSEMOTION, 0, window, 0, int(down), x, y, 0, 0)
    else:
        struct.pack_into('<IIIIBBBBii', data, 0, SDL_MOUSEBUTTONDOWN if down else SDL_MOUSEBUTTONUP,
                         0, window, 0, 1, int(down), 1, 0, x, y)
    return bytes(data)


def text_chunks(text):
    if not isinstance(text, str) or not text or any(ord(c) < 32 or ord(c) == 127 for c in text):
        raise ValueError('virtual_sdl_text_invalid_use_key_for_controls')
    # The client consumes only the first code point of each text event: one code point per event, bounded batch.
    if len(text) > 16: raise ValueError('virtual_sdl_text_limit_16_codepoints')
    return [char.encode('utf-8') for char in text]


def key_event(window, key, down, mod=0):
    scan, sym = KEY_CODES[key]
    data = bytearray(EVENT_SIZE)
    struct.pack_into('<IIIBBBBiiH', data, 0, SDL_KEYDOWN if down else SDL_KEYUP, 0, window, int(down), 0, 0, 0, scan, sym, mod)
    return bytes(data)


def extra_events(p, window):
    if p['action'] == 'wheel':
        data = bytearray(EVENT_SIZE)
        dx, dy = p.get('wheel_x', 0), p.get('wheel_y', 0)
        struct.pack_into('<IIIIiiIffii', data, 0, SDL_MOUSEWHEEL, 0, window, 0, dx, dy, 0, float(dx), float(dy), p['x'], p['y'])
        return [bytes(data)]
    if p['action'] == 'text':
        result = []
        for chunk in text_chunks(p['text']):
            data = bytearray(EVENT_SIZE)
            struct.pack_into('<III', data, 0, SDL_TEXTINPUT, 0, window)
            data[12:12 + len(chunk)] = chunk
            result.append(bytes(data))
        return result
    if p['action'] == 'key':
        return [key_event(window, p['key'], True), key_event(window, p['key'], False)]
    if p['action'] == 'window':
        return [struct.pack('<IIIBBBBii', SDL_WINDOWEVENT, 0, window, e, 0, 0, 0, 0, 0).ljust(EVENT_SIZE, bytes(1)) for e in WINDOW_EVENTS]
    return []


def release_of(buffer):
    """The release of a press event (mouse button down at the press point, key down), else None. The press point, not
    the last drag point: a failed drag that drops where it started changes nothing."""
    kind = struct.unpack_from('<I', buffer)[0]
    if kind not in (SDL_MOUSEBUTTONDOWN, SDL_KEYDOWN):
        return None
    data = bytearray(buffer)
    struct.pack_into('<I', data, 0, kind + 1)   # SDL_MOUSEBUTTONUP / SDL_KEYUP
    data[17 if kind == SDL_MOUSEBUTTONDOWN else 12] = 0   # the pressed-state byte
    return bytes(data)

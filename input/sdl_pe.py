"""Find the SDL entry points of the client executable by name in its PE export table (x64 only)."""
import struct

WINDOW_EXPORT = '?g_pWindow@@3PEAUSDL_Window@@EA'
EXPORTS = {WINDOW_EXPORT, 'SDL_GetWindowID', 'SDL_PushEvent'}


def pe_exports(data):
    """{export name: (rva, file offset)} for exactly EXPORTS; any malformed or missing part raises ValueError."""
    def u(fmt, pos):
        if pos < 0 or pos + struct.calcsize(fmt) > len(data):
            raise ValueError('virtual_sdl_pe_bounds')
        return struct.unpack_from(fmt, data, pos)
    if data[:2] != b'MZ':
        raise ValueError('virtual_sdl_pe_signature')
    pe, = u('<I', 60)
    if data[pe:pe + 4] != b'PE\0\0' or u('<H', pe + 4)[0] != 0x8664:
        raise ValueError('virtual_sdl_requires_x64')
    count, = u('<H', pe + 6)
    size, = u('<H', pe + 20)
    opt = pe + 24
    if u('<H', opt)[0] != 0x20b or not 1 <= count <= 96:
        raise ValueError('virtual_sdl_pe_format')
    sections = [u('<8sIIII', opt + size + i * 40) for i in range(count)]

    def offset(rva):
        for _, _, va, raw_size, raw in sections:
            if va <= rva < va + raw_size:
                return raw + rva - va
        raise ValueError('virtual_sdl_unmapped_rva')

    def string(rva):
        start = offset(rva)
        end = data.find(b'\0', start, min(len(data), start + 16384))
        if end < 0:
            raise ValueError('virtual_sdl_export_name')
        return data[start:end].decode('ascii')
    er, es = u('<II', opt + 112)
    e = u('<IIHHIIIIIII', offset(er))
    if not 0 < e[7] <= 200000 or not 0 < e[6] <= 200000:
        raise ValueError('virtual_sdl_export_count')
    result = {}
    for i in range(e[7]):
        name = string(u('<I', offset(e[9]) + 4 * i)[0])
        if name not in EXPORTS:
            continue
        ordinal = u('<H', offset(e[10]) + 2 * i)[0]
        if ordinal >= e[6] or name in result:
            raise ValueError('virtual_sdl_export_ordinal')
        rva = u('<I', offset(e[8]) + 4 * ordinal)[0]
        if er <= rva < er + es:
            raise ValueError('virtual_sdl_forwarded_export')
        result[name] = (rva, offset(rva))
    if set(result) != EXPORTS:
        raise ValueError('virtual_sdl_required_exports_missing')
    return result

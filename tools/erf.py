"""ERF V1.0 archives (.mod, .erf, .hak): read the whole archive into memory and write it back.

Library only: read(path) -> Erf, write(path, erf). Run with --help for this text.
Erf.res is a list of [resref, type id, bytes]; find/put/drop work on (resref, type) case-insensitively.
"""
import struct
import sys
from pathlib import Path

HEADER = 160
TYPES = {'nss': 2009, 'ncs': 2010, 'ifo': 2014}


class ErfError(Exception):
    pass


class Erf:
    def __init__(self, ftype=b'MOD ', res=None, lang_count=0, locstr=b'', strref=0xFFFFFFFF, build=(0, 0)):
        self.ftype, self.res, self.lang_count = ftype, res if res is not None else [], lang_count
        self.locstr, self.strref, self.build = locstr, strref, build

    def find(self, resref, rtype):
        for row in self.res:
            if row[0] == resref.lower() and row[1] == rtype:
                return row[2]
        return None

    def put(self, resref, rtype, data):
        """Adds the resource or replaces the one with the same name and type."""
        resref = resref.lower()
        if not 0 < len(resref) <= 16 or not resref.isascii():
            raise ErfError(f'invalid resref: {resref!r}')
        for row in self.res:
            if row[0] == resref and row[1] == rtype:
                row[2] = data
                return
        self.res.append([resref, rtype, data])

    def drop(self, resref, rtype):
        self.res = [r for r in self.res if not (r[0] == resref.lower() and r[1] == rtype)]


def parse(data):
    if len(data) < HEADER:
        raise ErfError('archive header is truncated')
    ftype, version = data[:4], data[4:8]
    if version != b'V1.0':
        raise ErfError(f'unsupported ERF version {version!r}')
    lang_count, loc_size, count, loc_off, key_off, res_off, year, day, strref = struct.unpack_from('<9I', data, 8)
    if max(loc_off + loc_size, key_off + 24 * count, res_off + 8 * count) > len(data):
        raise ErfError('archive tables run past the end of the file')
    res = []
    for i in range(count):
        name, rid, rtype, _ = struct.unpack_from('<16sIHH', data, key_off + 24 * i)
        off, size = struct.unpack_from('<II', data, res_off + 8 * rid)
        if off + size > len(data):
            raise ErfError(f'resource {i} runs past the end of the file')
        res.append([name.split(b'\0', 1)[0].decode('ascii').lower(), rtype, data[off:off + size]])
    return Erf(ftype, res, lang_count, data[loc_off:loc_off + loc_size], strref, (year, day))


def read(path):
    return parse(Path(path).read_bytes())


def dump(erf):
    count = len(erf.res)
    loc_off = HEADER
    key_off = loc_off + len(erf.locstr)
    res_off = key_off + 24 * count
    data_off = res_off + 8 * count
    head = erf.ftype + b'V1.0' + struct.pack('<9I', erf.lang_count, len(erf.locstr), count, loc_off, key_off, res_off,
                                               erf.build[0], erf.build[1], erf.strref) + bytes(116)
    keys, table, blobs = [], [], []
    for i, (resref, rtype, blob) in enumerate(erf.res):
        keys.append(struct.pack('<16sIHH', resref.encode('ascii'), i, rtype, 0))
        table.append(struct.pack('<II', data_off, len(blob)))
        blobs.append(blob)
        data_off += len(blob)
    return head + erf.locstr + b''.join(keys) + b''.join(table) + b''.join(blobs)


def write(path, erf):
    Path(path).write_bytes(dump(erf))


if __name__ == '__main__':
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in ([], ['--help'], ['-h']) else 2)

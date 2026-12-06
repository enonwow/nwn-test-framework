"""GFF V3.2 files (module.ifo and friends): parse to a tree, change fields, write back.

Library only: parse(bytes) -> (file type, Struct), dump(file type, Struct) -> bytes. Run with --help for this text.
A Struct holds stype and fields = [[label, type id, value]]. Values: struct (14) -> Struct, list (15) -> [Struct],
any other type -> its raw bytes (4 inline bytes for types 0-5 and 8, the field-data bytes for the rest), so fields
the caller does not touch are written back unchanged. Helpers: get_resref / set_resref, get_string.
"""
import struct
import sys

INLINE = {0, 1, 2, 3, 4, 5, 8}
STRUCT, LIST = 14, 15
RESREF, EXOSTRING = 11, 10


class GffError(Exception):
    pass


class Struct:
    def __init__(self, stype=0xFFFFFFFF, fields=None):
        self.stype, self.fields = stype, fields if fields is not None else []

    def field(self, label):
        for row in self.fields:
            if row[0] == label:
                return row
        return None


def _complex_size(ftype, data, off):
    if ftype in (6, 7, 9):
        return 8
    if ftype == 16:
        return 16
    if ftype == 17:
        return 12
    if ftype == RESREF:
        return 1 + data[off]
    if ftype in (EXOSTRING, 12, 13, 18):
        return 4 + struct.unpack_from('<I', data, off)[0]
    raise GffError(f'unknown field type {ftype}')


def parse(data):
    if len(data) < 56 or data[4:8] != b'V3.2':
        raise GffError('not a GFF V3.2 file')
    (s_off, s_cnt, f_off, f_cnt, l_off, l_cnt, d_off, _d_cnt, fi_off, _fi_cnt, li_off, _li_cnt) = struct.unpack_from('<12I', data, 8)
    labels = [data[l_off + 16 * i:l_off + 16 * i + 16].split(b'\0', 1)[0].decode('ascii') for i in range(l_cnt)]

    def read_struct(index, depth=0):
        if index >= s_cnt or depth > 64:
            raise GffError(f'bad struct index {index}')
        stype, ref, count = struct.unpack_from('<3I', data, s_off + 12 * index)
        if count == 1:
            ids = [ref]
        else:
            ids = list(struct.unpack_from(f'<{count}I', data, fi_off + ref)) if count else []
        out = Struct(stype)
        for fid in ids:
            if fid >= f_cnt:
                raise GffError(f'bad field index {fid}')
            ftype, lab, val = struct.unpack_from('<3I', data, f_off + 12 * fid)
            raw = data[f_off + 12 * fid + 8:f_off + 12 * fid + 12]
            if ftype in INLINE:
                value = raw
            elif ftype == STRUCT:
                value = read_struct(val, depth + 1)
            elif ftype == LIST:
                n = struct.unpack_from('<I', data, li_off + val)[0]
                value = [read_struct(i, depth + 1) for i in struct.unpack_from(f'<{n}I', data, li_off + val + 4)]
            else:
                start = d_off + val
                value = data[start:start + _complex_size(ftype, data, start)]
            out.fields.append([labels[lab], ftype, value])
        return out

    return data[:4], read_struct(0)


def dump(ftype, top):
    structs, fields, labels, fdata, findex, lindex = [], [], [], bytearray(), bytearray(), bytearray()

    def label_id(label):
        if label not in labels:
            labels.append(label)
        return labels.index(label)

    def add_struct(st):
        si = len(structs)
        structs.append(None)
        ids = []
        for label, ft, value in st.fields:
            fi = len(fields)
            fields.append(None)
            ids.append(fi)
            if ft in INLINE:
                ref = struct.unpack('<I', value)[0]
            elif ft == STRUCT:
                ref = add_struct(value)
            elif ft == LIST:
                kids = [add_struct(k) for k in value]
                ref = len(lindex)
                lindex.extend(struct.pack(f'<{len(kids) + 1}I', len(kids), *kids))
            else:
                ref = len(fdata)
                fdata.extend(value)
            fields[fi] = struct.pack('<3I', ft, label_id(label), ref)
        if len(ids) == 1:
            ref = ids[0]
        else:
            ref = len(findex)
            findex.extend(struct.pack(f'<{len(ids)}I', *ids))
        structs[si] = struct.pack('<3I', st.stype, ref, len(ids))
        return si

    add_struct(top)
    lab = b''.join(lb.encode('ascii').ljust(16, b'\0') for lb in labels)
    parts = [b''.join(structs), b''.join(fields), lab, bytes(fdata), bytes(findex), bytes(lindex)]
    counts = [len(structs), len(fields), len(labels), len(fdata), len(findex), len(lindex)]
    head, off = [], 56
    for part, cnt in zip(parts, counts):
        head += [off, cnt]
        off += len(part)
    return ftype + b'V3.2' + struct.pack('<12I', *head) + b''.join(parts)


def get_resref(st, label):
    row = st.field(label)
    return row[2][1:].decode('ascii') if row and row[1] == RESREF else None


def set_resref(st, label, value):
    """Sets a CResRef field, adding it when missing."""
    raw = bytes([len(value)]) + value.encode('ascii')
    if len(value) > 16:
        raise GffError(f'resref longer than 16: {value!r}')
    row = st.field(label)
    if row:
        row[1], row[2] = RESREF, raw
    else:
        st.fields.append([label, RESREF, raw])


def get_string(st, label):
    row = st.field(label)
    return row[2][4:].decode('latin-1') if row and row[1] == EXOSTRING else None


def exostring(text):
    raw = text.encode('latin-1')
    return struct.pack('<I', len(raw)) + raw


if __name__ == '__main__':
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in ([], ['--help'], ['-h']) else 2)

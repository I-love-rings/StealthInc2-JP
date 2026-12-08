"""Stealth Inc 2 .str (string table) reader/writer.
Format: u32 count; repeat count: u32 keylen, key(ascii), u32 nchars, nchars*u32 (UTF-32LE)
then trailer: u32 nchars, nchars*u32 (glyph list used by the font cache)."""
import struct

def _rd_u32s(data, o):
    n, = struct.unpack_from('<I', data, o); o += 4
    cps = struct.unpack_from('<%dI' % n, data, o); o += 4*n
    return ''.join(chr(c) for c in cps), o

def read_str(path):
    data = open(path, 'rb').read()
    n, = struct.unpack_from('<I', data, 0); o = 4
    out = []
    for _ in range(n):
        kl, = struct.unpack_from('<I', data, o); o += 4
        k = data[o:o+kl].decode('ascii'); o += kl
        v, o = _rd_u32s(data, o)
        out.append((k, v))
    trailer, o = _rd_u32s(data, o)
    assert o == len(data), (o, len(data))
    return out, trailer

def _wr_u32s(s):
    cps = [ord(c) for c in s]
    return struct.pack('<I', len(cps)) + struct.pack('<%dI' % len(cps), *cps)

def write_str(path, entries, trailer):
    b = bytearray(struct.pack('<I', len(entries)))
    for k, v in entries:
        kb = k.encode('ascii')
        b += struct.pack('<I', len(kb)) + kb + _wr_u32s(v)
    b += _wr_u32s(trailer)
    open(path, 'wb').write(bytes(b))

"""DidMapper files (0x25): the client's named lookup tables, enum to data id.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e:

    DidMapper.cs:34-57      uint32 id; then four tables in turn - client ids,
                            client names, server ids, server names. Each is a
                            NumberingType byte, a compressed uint32 count, then
                            that many entries: for an id table a uint32 key and
                            a uint32 data id, for a name table a uint32 key and
                            a PString with a ONE-byte length (ReadPString(1)).
                            The keys of an id table and its name table are
                            common, so names[key] names ids[key].
    BinaryReaderExtensions.cs:29-41 the compressed uint32: 1, 2 or 4 bytes
    BinaryReaderExtensions.cs:63-79 a PString's bytes are decoded as
                            Encoding.Default (UTF-8 on the .NET ACE runs on)
    DatFile.cs:129-130      0x25 is the DidMapper's range

No AlignBoundary, Position or Seek in DidMapper.cs. File 0x25000000 is an index:
its client tables name every other mapper and give its file id.

On a real dat all 22 read to their last byte. Nine of them name 0x06 images
- UIAttributeIcons, UIAttribute2ndIcons, UIIconBackgrounds, UIEffectIcons,
UISpellBackgrounds, UISpellOverlays, VividIndicators, UICURSOR, UIASSET - and
those are what the icon sort uses; the other mappers point at other kinds.
"""
import struct

KIND = 0x25
INDEX = 0x25000000


class DidMapperError(Exception):
    pass


class DidMapper:
    __slots__ = ("mapper_id", "client_ids", "client_names",
                 "server_ids", "server_names")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    def named(self):
        """[(name, data id)] for every client and server id, named where a
        name shares the id's key, else the key in hex."""
        out = []
        for ids, names in ((self.client_ids, self.client_names),
                           (self.server_ids, self.server_names)):
            for key, did in ids.items():
                out.append((names.get(key, f"0x{key:X}"), did))
        return out


class _Reader:
    def __init__(self, blob):
        self.b, self.at = blob, 0

    def need(self, n, what):
        if self.at + n > len(self.b):
            raise DidMapperError(f"{what} runs off the end at {self.at}")

    def u8(self, what):
        self.need(1, what)
        self.at += 1
        return self.b[self.at - 1]

    def u16(self, what):
        self.need(2, what)
        self.at += 2
        return struct.unpack_from("<H", self.b, self.at - 2)[0]

    def u32(self, what):
        self.need(4, what)
        self.at += 4
        return struct.unpack_from("<I", self.b, self.at - 4)[0]

    def compressed(self, what):
        b0 = self.u8(what)
        if not b0 & 0x80:
            return b0
        b1 = self.u8(what)
        if not b0 & 0x40:
            return ((b0 & 0x7F) << 8) | b1
        s = self.u16(what)
        return ((((b0 & 0x3F) << 8) | b1) << 16) | s

    def pstring1(self, what):
        n = self.u8(what)
        self.need(n, what)
        self.at += n
        return self.b[self.at - n:self.at].decode("utf-8", errors="replace")


def _ids(r, what):
    r.u8(f"{what}'s numbering type")
    n = r.compressed(f"{what}'s count")
    r.need(8 * n, f"{what}'s {n:,} entries")
    out = {}
    for _ in range(n):
        key = r.u32(what)
        out[key] = r.u32(what)
    return out


def _names(r, what):
    r.u8(f"{what}'s numbering type")
    n = r.compressed(f"{what}'s count")
    r.need(5 * n, f"{what}'s {n:,} entries")
    out = {}
    for _ in range(n):
        key = r.u32(what)
        out[key] = r.pstring1(what)
    return out


def read(blob):
    """A 0x25 file, as (DidMapper, bytes read)."""
    r = _Reader(blob)
    own = r.u32("the file id")
    if own >> 24 != KIND:
        raise DidMapperError(f"this file says it is 0x{own:08X}, not a DidMapper")
    client_ids = _ids(r, "the client ids")
    client_names = _names(r, "the client names")
    server_ids = _ids(r, "the server ids")
    server_names = _names(r, "the server names")
    return DidMapper(mapper_id=own, client_ids=client_ids,
                     client_names=client_names, server_ids=server_ids,
                     server_names=server_names), r.at


def mapper_names(index):
    """{mapper file id: its name} from the index file, 0x25000000."""
    return {did: index.client_names[key] for key, did in index.client_ids.items()
            if did >> 24 == KIND and key in index.client_names}

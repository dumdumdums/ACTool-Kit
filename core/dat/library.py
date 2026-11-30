"""Every icon in the dat, listed without reading it, decoded only when looked at.

Three numbers shape all of this, measured on a real portal dat:

  listing the textures from the directory    free - the directory is already read
  reading all 20,684 texture headers         20,684 scattered reads
  decoding all 20,684 textures               190 seconds, around 9ms each

The first version read every header when the panel opened. That is 0.07s on a
warm cache and a storm of random I/O on a cold one, and it happened before a
single icon appeared. So nothing is read here on open: the list comes from the
directory, which the dat already walked, and a texture's size and format arrive
either from the preview cache or from a background pass that fills them in.

Pixels work the same way. `rgba` decodes one icon; nothing calls it in a loop
over the whole library, and the panel only calls it for what is on screen.

No Qt in here. The panel turns RGBA into a QImage; this half stays testable
without a display.
"""
import re
from collections import OrderedDict

from . import palette as palette_reader
from . import texture
from .container import Dat, DatError

TEXTURE_KIND = 0x06
PALETTE_KIND = 0x04

# The header is 24 bytes; reading one block of a chain covers it.
_HEADER_BYTES = 24

# What a remembered header says when the texture's header would not parse.
BAD_FORMAT = 0

# "32x32", and nothing that merely contains an x
_SIZE = re.compile(r"^(\d+)\s*x\s*(\d+)$")


class Icon:
    """One texture. Its size and format are unknown until its header is read."""

    __slots__ = ("object_id", "width", "height", "fmt", "palette_id", "stored",
                 "bad")

    def __init__(self, object_id, stored, width=None, height=None, fmt=None,
                 palette_id=None):
        self.object_id = object_id
        self.stored = stored            # bytes the file takes up in the dat
        self.width = width
        self.height = height
        self.fmt = fmt
        self.palette_id = palette_id
        # Its header was read and would not parse. Without this an unreadable
        # texture is indistinguishable from one not read yet, so every pass
        # reads it again and the library never finishes filling in.
        self.bad = False

    @property
    def known(self):
        """Whether this icon's header has been read yet."""
        return self.fmt is not None

    @property
    def tried(self):
        """Read, one way or the other - so there is nothing left to do for it."""
        return self.known or self.bad

    @property
    def label(self):
        return f"0x{self.object_id:08X}"

    @property
    def format_name(self):
        if self.bad:
            return "unreadable"
        if self.fmt is None:
            return "not read yet"
        return texture.NAMES.get(self.fmt, f"unknown ({self.fmt})")

    @property
    def is_jpeg(self):
        return self.fmt == texture.RAW_JPEG

    @property
    def size_text(self):
        if self.fmt is None:
            return "?"
        # A raw JPEG records 0x0; its real size is inside the JPEG, and only
        # decoding it tells you what it is.
        return "in the JPEG" if self.is_jpeg else f"{self.width}x{self.height}"

    def __repr__(self):
        return f"<Icon {self.label} {self.size_text} {self.format_name}>"


class Library:
    """An open dat, its textures listed, and a small cache of decoded ones.

    `previews` is an optional `previews.Previews`: headers already known from a
    previous run, and the thumbnails that go with them.
    """

    # The decode cache is measured in bytes, not icons. Counting icons looks
    # equivalent and is not: a 32x32 icon is 4KB of RGBA and a 512x512 texture
    # is 1MB, so a few hundred of the wrong ones is a few hundred megabytes.
    CACHE_BYTES = 24 * 1024 * 1024

    def __init__(self, path, kind=TEXTURE_KIND, cache=CACHE_BYTES, previews=None,
                 dat=None):
        self.path = path
        self.kind = kind
        # A dat can be handed in so that a second library - the one the decoding
        # thread uses - shares the open file rather than walking the directory
        # again. The dat itself is safe to read from several threads; the caches
        # below are not, which is why each thread gets its own library.
        self.owns_dat = dat is None
        self.dat = Dat(path) if dat is None else dat
        self.previews = previews
        self.icons = []
        self.unreadable = []           # (id, why) for headers that would not parse
        self._by_id = {}
        self._palettes = {}
        self._cache = OrderedDict()
        self._cache_max = max(1, cache)
        self._cache_bytes = 0
        self.list_icons()

    # ---- the list -----------------------------------------------------------
    def list_icons(self):
        """Every texture in the dat, from the directory alone - nothing is read."""
        self.icons, self._by_id, self.unreadable = [], {}, []
        remembered = self.previews.headers if self.previews else {}
        for entry in sorted(self.dat.of_kind(self.kind),
                            key=lambda e: e.object_id):
            icon = Icon(entry.object_id, entry.size)
            was = remembered.get(entry.object_id)
            if was:
                width, height, fmt, pal = was
                if fmt == BAD_FORMAT:
                    # Remembered as unreadable. No real format is 0, so this
                    # costs no space and saves re-reading a header that has
                    # already proved it will not parse - every time the dat is
                    # opened, for ever.
                    icon.bad = True
                    # Counted here as well, so the status line tells the same
                    # story on a dat that has been opened before as on a fresh
                    # one. A number that appears on the first run and vanishes
                    # on the second is worse than no number.
                    self.unreadable.append(
                        (entry.object_id, "its header would not parse"))
                else:
                    icon.width, icon.height, icon.fmt = width, height, fmt
                    icon.palette_id = pal or None
            self.icons.append(icon)
            self._by_id[entry.object_id] = icon
        return self.icons

    def get(self, object_id):
        return self._by_id.get(object_id)

    def __len__(self):
        return len(self.icons)

    def unknown(self):
        """The icons still to be read - which never includes the unreadable ones."""
        return [i for i in self.icons if not i.tried]

    def header(self, object_id):
        """Read one texture's header, filling in its icon. None if it will not parse.

        One block of one chain: this is what the background pass calls 20,684
        times, and what a detail pane calls once.
        """
        icon = self._by_id.get(object_id)
        if icon is None:
            return None
        if icon.tried:
            return icon if icon.known else None
        entry = self.dat.files.get(object_id)
        try:
            head = self.dat.chain(entry.offset, min(entry.size, _HEADER_BYTES))
            tex = texture.read_head(head)
        except (DatError, texture.TextureError) as exc:
            icon.bad = True
            self.unreadable.append((object_id, str(exc)))
            return None
        icon.width, icon.height, icon.fmt = tex.width, tex.height, tex.fmt
        return icon

    def scan_headers(self, limit=None, should_stop=None):
        """Read headers that are still unknown. Returns the rows it filled in.

        A texture whose header will not parse is reported as `BAD_FORMAT` rather
        than left out, so that whoever is remembering these rows remembers the
        failures too. Leaving them out means re-reading them on every pass and
        on every future open.

        Handing back rows rather than saving them keeps this free of any opinion
        about where they are kept, and lets the caller write them in batches.
        """
        rows = []
        for icon in self.icons:
            if icon.tried:
                continue
            if should_stop is not None and should_stop():
                break
            if self.header(icon.object_id) is not None:
                rows.append((icon.object_id, icon.width, icon.height, icon.fmt,
                             icon.palette_id or 0))
            else:
                rows.append((icon.object_id, 0, 0, BAD_FORMAT, 0))
            if limit is not None and len(rows) >= limit:
                break
        return rows

    # ---- pixels, on demand --------------------------------------------------
    def texture_of(self, object_id):
        """The full texture, payload and all. Raises TextureError."""
        blob = self.dat.read(object_id)
        if blob is None:
            raise texture.TextureError(f"0x{object_id:08X} is not in this dat")
        tex = texture.read(blob)
        known = self._by_id.get(object_id)
        if known is not None:
            # The payload is what carries the palette id, so this is the first
            # point at which it can be known at all.
            known.width, known.height, known.fmt = tex.width, tex.height, tex.fmt
            if tex.palette_id:
                known.palette_id = tex.palette_id
        return tex

    def palette(self, palette_id):
        """A palette's colours, read once and remembered."""
        if palette_id in self._palettes:
            return self._palettes[palette_id]
        colours = None
        blob = self.dat.read(palette_id)
        if blob is not None:
            try:
                colours = palette_reader.read(blob)
            except palette_reader.PaletteError:
                colours = None
            if not colours:
                colours = None
        self._palettes[palette_id] = colours
        return colours

    def rgba(self, object_id):
        """(width, height, rgba) for one icon, decoded now if it has to be.

        Raises TextureError, including for a raw JPEG - that one is already an
        image, and `jpeg_bytes` hands it over instead.
        """
        if object_id in self._cache:
            self._cache.move_to_end(object_id)
            return self._cache[object_id]
        tex = self.texture_of(object_id)
        colours = None
        if tex.fmt in texture.NEEDS_PALETTE and tex.palette_id:
            colours = self.palette(tex.palette_id)
        got = (tex.width, tex.height, texture.to_rgba(tex, colours))
        self._cache[object_id] = got
        self._cache_bytes += len(got[2])
        while self._cache_bytes > self._cache_max and len(self._cache) > 1:
            _old, dropped = self._cache.popitem(last=False)
            self._cache_bytes -= len(dropped[2])
        return got

    def jpeg_bytes(self, object_id):
        """The stored bytes of a raw-JPEG texture, or None if it is not one."""
        tex = self.texture_of(object_id)
        return tex.data if tex.is_jpeg else None

    def png(self, object_id):
        """One icon as a PNG, whatever it is stored as - JPEG excepted."""
        w, h, rgba = self.rgba(object_id)
        return texture.png(w, h, rgba)

    def forget(self):
        """Drop every decoded icon."""
        self._cache.clear()
        self._cache_bytes = 0

    def share(self, cache=CACHE_BYTES // 2):
        """A second view of the same dat, with caches of its own.

        For the decoding thread: the file is shared, the dictionaries are not.
        """
        return Library(self.path, self.kind, cache, self.previews, dat=self.dat)

    def close(self):
        self._cache.clear()
        self._cache_bytes = 0
        # A shared library did not open the file and must not close it, or the
        # thread that owns it is left reading a closed handle.
        if self.owns_dat:
            self.dat.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    # ---- filtering ----------------------------------------------------------
    def matching(self, query):
        """The icons a search box's text should show.

        Four things people type, and all four work without a mode switch:

          0x06001234 / 6001234 / 1234   part of an id, in hex
          4919                          an id in decimal, when it looks like one
          dxt5 / jpeg / index           part of a format's name
          32x32                         a size

        An id is matched against the directory, so it works the moment the dat
        opens. A format or a size needs headers, so those match among the icons
        whose headers have been read - which is every one of them once the
        background pass has finished, and all of them straight away on a dat
        that has been opened before.
        """
        q = (query or "").strip().lower()
        if not q:
            return list(self.icons)

        hits, seen = [], set()

        def take(icon):
            if icon.object_id not in seen:
                seen.add(icon.object_id)
                hits.append(icon)

        # An id written in hex is settled before anything else gets a look.
        # "0x0600" reads as a perfectly good size of 0 by 600 - zero digits, an
        # x, more digits - and a size test that runs first finds nothing at all.
        hexed = q.startswith("0x")
        bare = q[2:] if hexed else q
        if not hexed:
            size = _SIZE.match(q)
            if size:
                w, h = size.groups()
                return [i for i in self.icons
                        if i.known and str(i.width) == w and str(i.height) == h]

        if bare and all(c in "0123456789abcdef" for c in bare):
            for icon in self.icons:
                if bare in f"{icon.object_id:08x}":
                    take(icon)
            # Also treat it as decimal when it reads as one, since a weenie's
            # icon DID is written either way depending on where it came from.
            if bare.isdigit():
                as_dec = int(bare)
                if as_dec in self._by_id:
                    take(self._by_id[as_dec])
        for icon in self.icons:
            if icon.known and q in icon.format_name.lower():
                take(icon)
        return hits

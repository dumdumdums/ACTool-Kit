"""A preview library: what each texture is, and what it looks like small.

Decoding an icon costs a few milliseconds, and a portal dat holds 20,684 of
them - two minutes to decode the lot. Doing that once and keeping the result is
the difference between a browser that fills in as you go and one that is simply
there.

Three files, beside the folder index rather than in settings, because all of it
is rebuildable and none of it is a preference:

  headers.bin   every texture's size, format and palette: 16 bytes each, about
                330KB for a whole portal dat. With it, a dat that has been
                opened before can be listed and filtered without a single read.
  thumbs.bin    the small version of each icon, appended as they are decoded
  thumbs.idx    which icon is where in it: 16 bytes a row, appended too

**Both indexes are append-only.** The obvious thing - keep the index as JSON and
rewrite it - costs a 500KB rewrite every time a few more icons are decoded, which
during a full build is fifty megabytes of writing to save twenty. Appending a
16-byte row costs nothing, a later row for the same icon simply wins, and a run
that is killed loses only whatever was in the last buffer.

**More than one writer.** Each weenie tab's Icon Editor and the whole panel open the same dat's
cache (step 11 of the window's rebuild), so two may append at once. A thumbnail's offset is where
the file ends at the moment it is written (asked of the file, under one lock for the program, each
picture pushed out before the next), never a count kept by this writer alone, which another
writer's pictures would have made wrong; a writer's own index rows point at its own pictures.

The cache is keyed to the dat it came from - name, length, directory offset and
version - so patching the client quietly starts a new one instead of showing
yesterday's pictures.

Nothing here may throw. A cache that cannot be written is a cache that is not
used; it is never a reason to stop the person browsing.
"""
import os
import struct
import threading

_LOCK = threading.Lock()       # one for the program: every writer's offset is where the file ends

# id, width, height, format, palette id
_HEADER_ROW = struct.Struct("<IHHII")
HEADER_ROW_SIZE = _HEADER_ROW.size

# id, offset into thumbs.bin, length
_INDEX_ROW = struct.Struct("<IQI")
INDEX_ROW_SIZE = _INDEX_ROW.size

# Thumbnails are kept at the largest size the grid ever draws and scaled down
# from there; keeping them at the current cell size would mean throwing the
# whole cache away whenever someone changed the zoom.
THUMB = 96

# What they are stored as. WEBP holds the same thumbnail in a quarter of the
# room PNG needs, at the same speed - 24MB against 108MB for a full portal dat.
# It is lossy, which costs nothing here: a thumbnail is never what gets saved or
# exported, because those come from the dat itself.
PREFERRED_FORMAT = "webp"
FALLBACK_FORMAT = "png"


class Previews:
    """One dat's remembered headers and thumbnails."""

    def __init__(self, folder):
        self.folder = folder
        self.headers = {}          # id -> (width, height, fmt, palette_id)
        self.thumbs = {}           # id -> (offset, length) in thumbs.bin
        self.problem = ""
        self._thumb_handle = None
        self._index_handle = None
        self._thumb_end = 0
        self.load()

    # ---- paths ---------------------------------------------------------------
    @property
    def headers_path(self):
        return os.path.join(self.folder, "headers.bin")

    @property
    def thumbs_path(self):
        return os.path.join(self.folder, "thumbs.bin")

    @property
    def index_path(self):
        return os.path.join(self.folder, "thumbs.idx")

    # ---- loading -------------------------------------------------------------
    def load(self):
        self.headers, self.thumbs = {}, {}
        try:
            with open(self.headers_path, "rb") as fh:
                blob = fh.read()
            whole = len(blob) - (len(blob) % HEADER_ROW_SIZE)
            for at in range(0, whole, HEADER_ROW_SIZE):
                oid, w, h, fmt, pal = _HEADER_ROW.unpack_from(blob, at)
                self.headers[oid] = (w, h, fmt, pal)
        except OSError:
            pass
        except Exception as exc:                        # a file that is not ours
            self.problem = f"the remembered headers could not be read - {exc}"
            self.headers = {}

        try:
            self._thumb_end = os.path.getsize(self.thumbs_path)
        except OSError:
            self._thumb_end = 0
        try:
            with open(self.index_path, "rb") as fh:
                blob = fh.read()
        except OSError:
            return
        whole = len(blob) - (len(blob) % INDEX_ROW_SIZE)
        for at in range(0, whole, INDEX_ROW_SIZE):
            oid, offset, length = _INDEX_ROW.unpack_from(blob, at)
            # A row pointing past the end of the thumbnails is a run that was
            # killed between the two files. Trusting it hands out half a
            # picture; dropping it costs one decode.
            if offset + length <= self._thumb_end:
                self.thumbs[oid] = (offset, length)

    # ---- headers -------------------------------------------------------------
    def remember_headers(self, rows):
        """Append (id, w, h, fmt, palette_id) rows. Returns how many were kept."""
        fresh = [r for r in rows if r[0] not in self.headers]
        if not fresh:
            return 0
        blob = bytearray()
        for oid, w, h, fmt, pal in fresh:
            self.headers[oid] = (w, h, fmt, pal or 0)
            blob += _HEADER_ROW.pack(oid, min(w, 0xFFFF), min(h, 0xFFFF),
                                     fmt, pal or 0)
        try:
            os.makedirs(self.folder, exist_ok=True)
            with open(self.headers_path, "ab") as fh:
                fh.write(bytes(blob))
        except OSError as exc:
            self.problem = f"headers could not be saved - {exc}"
        return len(fresh)

    def header(self, object_id):
        return self.headers.get(object_id)

    # ---- thumbnails ----------------------------------------------------------
    def thumb(self, object_id):
        """The stored picture for an icon, or None."""
        at = self.thumbs.get(object_id)
        if not at:
            return None
        offset, length = at
        try:
            if self._thumb_handle is not None:
                self._thumb_handle.flush()
            with open(self.thumbs_path, "rb") as fh:
                fh.seek(offset)
                got = fh.read(length)
        except OSError:
            return None
        return got if len(got) == length else None

    def thumbs_of(self, ids):
        """Many stored pictures in one pass over the file: {id: bytes}.

        `thumb()` opens the file for each picture; a screen of them, or the
        whole store handed to the grid, is read here with one handle, in the
        file's order. Those not stored are left out; one cut short (the file
        cleared under it) will not load as a picture, and is decoded afresh.
        """
        at = sorted((self.thumbs[i][0], self.thumbs[i][1], i)
                    for i in set(ids) if i in self.thumbs)
        got = {}
        if not at:
            return got
        try:
            if self._thumb_handle is not None:
                self._thumb_handle.flush()
            with open(self.thumbs_path, "rb") as fh:
                for offset, length, object_id in at:
                    fh.seek(offset)
                    got[object_id] = fh.read(length)
        except OSError:
            pass
        return got

    def remember_thumb(self, object_id, blob):
        """Append one thumbnail. Quietly does nothing if it cannot be written."""
        if not blob or object_id in self.thumbs:
            return False
        _LOCK.acquire()
        try:
            os.makedirs(self.folder, exist_ok=True)
            if self._thumb_handle is None:
                self._thumb_handle = open(self.thumbs_path, "ab")
                self._index_handle = open(self.index_path, "ab")
            # where the file ends now: another writer on this dat may have appended since
            self._thumb_end = os.fstat(self._thumb_handle.fileno()).st_size
            self._thumb_handle.write(blob)
            self._thumb_handle.flush()           # so the next writer's end is past it
            # The picture is written before the row that points at it, so a run
            # that stops in between leaves an unreferenced thumbnail rather than
            # a row pointing at nothing.
            self._index_handle.write(_INDEX_ROW.pack(object_id, self._thumb_end,
                                                     len(blob)))
            self.thumbs[object_id] = (self._thumb_end, len(blob))
            self._thumb_end += len(blob)
        except OSError as exc:
            self.problem = f"thumbnails could not be saved - {exc}"
            return False
        finally:
            _LOCK.release()
        return True

    def flush(self):
        """Push both handles to disk. Cheap - there is no index to rewrite."""
        for handle in (self._thumb_handle, self._index_handle):
            if handle is not None:
                try:
                    handle.flush()
                except OSError:
                    pass
        return True

    def close(self):
        self.flush()
        for name in ("_thumb_handle", "_index_handle"):
            handle = getattr(self, name)
            if handle is not None:
                try:
                    handle.close()
                except OSError:
                    pass
                setattr(self, name, None)

    # ---- housekeeping --------------------------------------------------------
    def bytes_used(self):
        total = 0
        for path in (self.headers_path, self.thumbs_path, self.index_path):
            try:
                total += os.path.getsize(path)
            except OSError:
                pass
        return total

    def clear(self):
        """Throw the whole thing away. Returns True if the disk is now clean."""
        self.close()
        ok = True
        for path in (self.headers_path, self.thumbs_path, self.index_path):
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                ok = False
        self.headers, self.thumbs = {}, {}
        self._thumb_end = 0
        return ok


def key_for(dat):
    """A name for this dat's cache - different after a patch, same otherwise."""
    h = dat.header
    stem = os.path.splitext(os.path.basename(dat.path))[0]
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in stem)[:40]
    return f"{safe}-{dat.size:x}-{h.btree:x}-{h.version_minor:x}"

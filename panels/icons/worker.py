"""The thread that reads headers and decodes thumbnails, so the window never waits.

Two jobs, one worker:

  **headers**     read every texture's size and format once, in the background,
                  and hand them back in batches. A dat that has been opened
                  before skips this entirely - the preview cache has them.
  **thumbnails**  decode what the grid is actually showing, newest request
                  first, and remember each one.

The rule that makes it behave: **the model never decodes.** It draws what it has
and asks for what it has not; everything slow happens here. The first version
decoded inside `data()`, which meant the view decided how much work happened and
did so while painting - which is how a grid of 20,684 icons turned into minutes
of work and a window that would not scroll.

Requests replace each other rather than queueing up. Scrolling past ten screens
should not decode ten screens; only where the person stopped matters. One icon
is decoded per pass through the event loop, so a new request is picked up
between icons rather than after the old one finishes.

**What the store already holds is handed over a screen at a time**. Every picture a request names that the preview store holds is read in
one pass over the file and sent in one `thumbs_ready`, so the grid takes a whole
screen in one go and redraws once. It used to be one icon per pass here too, each
its own signal and its own repaint, and at every start he watched the grid draw
itself icon by icon from a store that had them all. Only a picture never decoded
still arrives singly, through `thumb_ready`, since each one costs milliseconds.
The read and the turning of bytes into pictures happen here, on this thread; the
window's thread only fits each picture to the cell and repaints once.

**The whole store, in the background, when a dat opens** (the same decision): the
panel asks `fill` for every icon the store holds, quietly, and `_build_step`
hands them over in batches of `STORE_BATCH`, still on this thread, so a scroll
anywhere finds its pictures already in the grid. A request from the grid is
served between batches, so what is on screen comes first and a scroll during the
read waits at most one batch. Nothing that was never decoded is decoded by it:
that stays "Load all icons".

Everything here reschedules itself by posting to one of its own slots with
`QMetaObject.invokeMethod`. A zero-length `QTimer.singleShot` works too - that
was measured, after a wrong guess that it did not - but it schedules on
whichever thread happens to call it, and these methods are only ever correct in
this one. Naming the slot says so, and makes a call from the wrong thread fail
loudly rather than quietly doing the work in the window's thread, which is
exactly the bug the panel had: it started the header pass by calling
`decoder.scan_headers()`, and a plain call runs in the caller's thread.
"""
import time

from PySide6.QtCore import QMetaObject, QObject, Qt, Signal, Slot

from core.dat import previews as previews_mod
from core.dat import texture as tx

from .images import qimage_for

# how many headers to read before handing a batch back
HEADER_BATCH = 400

# how long a full build may work before giving the thread's event loop a turn
BUILD_SLICE = 0.05

# how many stored pictures a background fill hands the grid at once: one signal and
# one repaint each, small enough that the window's thread fits them in a few ms
STORE_BATCH = 200


class Decoder(QObject):
    """Lives in its own thread. Everything here runs there, not on the GUI thread."""

    thumb_ready = Signal(int, object)        # object_id, QImage: one decoded now
    thumbs_ready = Signal(list)              # [(object_id, QImage)]: read from the store, at once
    thumb_failed = Signal(int, str)
    headers_ready = Signal(list)             # [(id, w, h, fmt, palette)]
    headers_done = Signal(int)               # how many are still unread
    progress = Signal(int, int)              # done, total
    built = Signal(int, int)                 # thumbnails made, of how many
    build_done = Signal(int, int)            # made, failed

    def __init__(self, library, previews=None):
        super().__init__()
        self.library = library
        self.previews = previews
        self.wanted = []
        self.busy = False
        self.stopping = False
        self._scanning = False
        self._building = None
        self._built = 0
        self._build_failed = 0
        self._loaded = 0                     # handed over from the disk cache
        self._build_total = 0
        # Paced: after a batch from the store the fill waits for `taken` before the next, so
        # it never runs ahead of the window's thread. Unpaced (a tool, a test driving a
        # Decoder alone) it goes straight on. The panel sets it.
        self.paced = False
        self._awaiting = False

    # ---- thumbnails ----------------------------------------------------------
    @Slot(list)
    def request(self, ids):
        """Decode these, in this order. Replaces whatever was outstanding."""
        if self.stopping:
            return
        self.wanted = list(ids)
        if not self.busy:
            self.busy = True
            self._later("_step")

    def _later(self, name):
        """Come back to `name` through this thread's event loop."""
        QMetaObject.invokeMethod(self, name, Qt.QueuedConnection)

    @Slot()
    def _step(self):
        if self.stopping or not self.wanted:
            self.busy = False
            return
        self._serve()                        # which throws nothing: see its docstring
        # Back through the event loop, so a fresh request from the grid is
        # seen before the next icon rather than after the whole list.
        self._later("_step")

    def _serve(self):
        """One pass for the grid: every wanted picture the store holds, at once; else one decode.

        Nothing escapes it: busy stays True until a step runs to its end, and
        request() schedules a step only when busy is False, so an exception out
        of a step stopped the queue for good (below).
        """
        held = self._held(self.wanted)
        if held:
            took = set(held)
            self.wanted = [i for i in self.wanted if i not in took]
            if self._building:
                # A fill holding them would read and hand them over a second time.
                left = [i for i in self._building if i not in took]
                self._loaded += len(self._building) - len(left)
                self._building = left
            try:
                self._hand_stored(held)
            except Exception as exc:
                for object_id in held:
                    self.thumb_failed.emit(object_id, f"{type(exc).__name__}: {exc}")
            return
        object_id = self.wanted.pop(0)
        try:
            self._one(object_id)
        except Exception as exc:
            # Everything in _one, not just the decode it guards itself: the
            # cache read before it, the scaling and the write-back after. busy
            # stays True until a step runs to its end, and request() schedules
            # a step only when busy is False - so one exception escaping here
            # stopped the queue for good. It decoded as far as the bad icon and
            # then nothing ever loaded again, at any scroll position.
            self.thumb_failed.emit(object_id, f"{type(exc).__name__}: {exc}")

    def _held(self, ids):
        """Those of `ids` the store holds a picture for, in the order given. Never throws:
        a store that cannot say holds nothing, and each is then read or decoded singly."""
        try:
            stored = self.previews.thumbs if self.previews is not None else {}
            return [i for i in ids if i in stored]
        except Exception:
            return []

    def _hand_stored(self, ids):
        """Read these from the store in one pass and hand them over in one signal.

        A stored picture that will not read is decoded afresh, singly. Returns
        how many were handed over from the store, and how many of the rest decoded.
        """
        blobs = self.previews.thumbs_of(ids)
        got, bad = [], []
        for object_id in ids:
            image = _image_from_stored(blobs[object_id]) if object_id in blobs else None
            if image is None:
                bad.append(object_id)
            else:
                got.append((object_id, image))
        if got:
            self.thumbs_ready.emit(got)
        made = 0
        for object_id in bad:
            try:
                made += bool(self._fresh(object_id))
            except Exception as exc:
                self.thumb_failed.emit(object_id, f"{type(exc).__name__}: {exc}")
        return len(got), made

    def _one(self, object_id):
        cached = self.previews.thumb(object_id) if self.previews else None
        if cached:
            image = _image_from_stored(cached)
            if image is not None:
                self.thumb_ready.emit(object_id, image)
                return
        self._fresh(object_id)

    def _fresh(self, object_id):
        """Decode one from the dat, store it and hand it over. True if it decoded."""
        try:
            image = self._decode(object_id)
        except Exception as exc:                 # a decoder bug must not kill the thread
            self.thumb_failed.emit(object_id, f"{type(exc).__name__}: {exc}")
            return False
        if image is None:
            self.thumb_failed.emit(object_id, "it would not decode")
            return False
        if image.width() > previews_mod.THUMB or image.height() > previews_mod.THUMB:
            image = image.scaled(previews_mod.THUMB, previews_mod.THUMB,
                                 Qt.KeepAspectRatio, Qt.SmoothTransformation)
        if self.previews is not None:
            self.previews.remember_thumb(object_id, _stored_from_image(image))
        self.thumb_ready.emit(object_id, image)
        return True

    def _decode(self, object_id):
        try:
            tex = self.library.texture_of(object_id)
        except tx.TextureError:
            return None
        palette = None
        if tex.fmt in tx.NEEDS_PALETTE and tex.palette_id:
            palette = self.library.palette(tex.palette_id)
        return qimage_for(tex, palette)

    # ---- headers -------------------------------------------------------------
    @Slot()
    def scan_headers(self):
        """Fill in sizes and formats for the whole library, a batch at a time."""
        if self._scanning or self.stopping:
            return
        self._scanning = True
        self._total = len(self.library)
        self._later("_scan_step")

    @Slot()
    def _scan_step(self):
        if self.stopping:
            self._scanning = False
            return
        rows = self.library.scan_headers(limit=HEADER_BATCH,
                                         should_stop=lambda: self.stopping)
        if rows:
            if self.previews is not None:
                self.previews.remember_headers(rows)
            self.headers_ready.emit(rows)
        left = len(self.library.unknown())
        self.progress.emit(self._total - left, self._total)
        if rows and left:
            self._later("_scan_step")
            return
        self._scanning = False
        if self.previews is not None:
            self.previews.flush()
        self.headers_done.emit(left)

    # ---- the whole library, when asked ---------------------------------------
    @Slot()
    def build_all(self):
        """Bring every icon in the library to the grid, in the background."""
        self.fill([i.object_id for i in self.library.icons])

    @Slot(list)
    def fill(self, ids):
        """Bring these icons to the grid, in the background.

        One already in the disk cache is read and handed over without being
        decoded; one that is not is decoded, stored, and handed over. So the
        first run is the two-minute decode it always was, and every run after
        it fills the grid from the cache in seconds.

        This used to decode only what the cache lacked and hand the grid
        nothing, so "Load all icons" filled the disk and left the grid to fetch
        each icon again as it scrolled past.

        Asked while a fill is already running, the new ids join it rather than
        being dropped - a cell-size change mid-build asks for everything again.
        """
        if self.stopping:
            return
        if self._building is not None:
            already = set(self._building)
            more = [i for i in ids if i not in already]
            # The list is taken from the end, so what joins goes at the front
            # and does not jump the queue.
            self._building[:0] = more[::-1]
            self._build_total += len(more)
            return
        self._building = list(ids)[::-1]     # popped from the end, in order
        self._built, self._build_failed, self._loaded = 0, 0, 0
        self._build_total = len(self._building)
        if not self._building:
            self._building = None
            self.build_done.emit(0, 0)
            return
        self._later("_build_step")

    @Slot()
    def _build_step(self):
        """Decode for a slice of time, then hand the thread back.

        One icon per pass through the event loop is the obvious shape and costs
        about 2.5ms of round trip on top of 6ms of work - a third of a
        three-minute build spent going round the loop. A slice amortises that
        while still checking between icons whether the grid wants something,
        so what the person is looking at never waits more than one icon.

        What the store holds is not decoded at all: it is gathered, up to
        STORE_BATCH a slice, and handed over in one `thumbs_ready` at the
        slice's end - the whole store in the grid in a few dozen signals.
        """
        if self.stopping or self._building is None:
            self._finish_build()
            return
        deadline = time.monotonic() + BUILD_SLICE
        held = []                    # stored: handed over together at the end of the slice
        while self._building and not self.stopping:
            # Whatever is on screen comes first. A build that ignored the grid
            # would leave someone watching outlines while it decoded icons
            # nobody had scrolled to.
            if self.wanted:
                self._serve()
                break
            object_id = self._building.pop()
            if self._held([object_id]):
                held.append(object_id)
                if len(held) >= STORE_BATCH:
                    break
                continue
            self._build_one(object_id)
            if time.monotonic() >= deadline:
                break
        handed = 0
        if held:
            try:
                handed, made = self._hand_stored(held)
            except Exception:                    # stops neither the thread nor the build
                handed, made = 0, 0
            self._loaded += handed
            self._built += made
            self._build_failed += len(held) - handed - made
        done = self._built + self._build_failed + self._loaded
        if self.previews is not None:
            self.previews.flush()
        self.built.emit(done, self._build_total)
        if not self._building or self.stopping:
            self._finish_build()
            return
        if handed and self.paced:
            # Read from disk, a batch is ready far faster than the window's thread
            # can fit it to the cell: left to run, the whole store sat queued in
            # the window's event loop - every picture twice in memory, and the
            # timer that asks for the screen not fired until it had all gone
            # through. So the next batch waits for this one to be taken.
            self._awaiting = True
            return
        self._later("_build_step")

    @Slot()
    def taken(self):
        """The window has taken the last batch from the store: the fill goes on."""
        if self._awaiting:
            self._awaiting = False
            self._later("_build_step")

    def _build_one(self, object_id):
        """One the store does not hold, decoded. What the store holds never comes
        here: `_build_step` gathers it and hands it over in a batch."""
        try:
            image = self._decode(object_id)
        except Exception:                        # a decoder bug stops neither
            image = None                         # the thread nor the build
        if image is None:
            self._build_failed += 1
            self.thumb_failed.emit(object_id, "it would not decode")
            return
        if (image.width() > previews_mod.THUMB
                or image.height() > previews_mod.THUMB):
            image = image.scaled(previews_mod.THUMB, previews_mod.THUMB,
                                 Qt.KeepAspectRatio, Qt.SmoothTransformation)
        if self.previews is not None:
            self.previews.remember_thumb(object_id, _stored_from_image(image))
        self._built += 1
        self.thumb_ready.emit(object_id, image)

    def _finish_build(self):
        if self._building is None:
            return
        self._building = None
        if self.previews is not None:
            self.previews.flush()
        self.build_done.emit(self._built, self._build_failed)

    @Slot()
    def cancel_build(self):
        """Stop a full build where it is. What was decoded is kept."""
        if self._building is not None:
            self._building = []
            self.taken()                     # a fill waiting on the window ends now

    @Slot()
    def stop(self):
        self.stopping = True
        self.wanted = []
        self._building = [] if self._building is not None else None


def _image_from_stored(blob):
    """A stored thumbnail, whatever it was written as.

    No format is named on purpose: Qt works it out from the bytes, so a cache
    written by a build with WEBP still reads on one without it.
    """
    from PySide6.QtGui import QImage
    image = QImage()
    return image if image.loadFromData(blob) else None


_FORMAT = None


def thumbnail_format():
    """WEBP if this Qt can write it, PNG otherwise. Worked out once."""
    global _FORMAT
    if _FORMAT is None:
        from PySide6.QtGui import QImageWriter
        have = {bytes(f).decode().lower()
                for f in QImageWriter.supportedImageFormats()}
        _FORMAT = (previews_mod.PREFERRED_FORMAT
                   if previews_mod.PREFERRED_FORMAT in have
                   else previews_mod.FALLBACK_FORMAT)
    return _FORMAT


def _stored_from_image(image):
    from PySide6.QtCore import QBuffer
    from PySide6.QtGui import QImageWriter
    buf = QBuffer()
    buf.open(QBuffer.WriteOnly)
    writer = QImageWriter(buf, thumbnail_format().encode())
    if thumbnail_format() == previews_mod.PREFERRED_FORMAT:
        writer.setQuality(85)
    if not writer.write(image):
        return b""
    return bytes(buf.data())

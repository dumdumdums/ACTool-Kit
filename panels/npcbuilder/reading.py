"""What the NPC Builder reads on its worker: the worker started and stopped, the dat
and the stock NPCs asked for and taken, and the Folders menu's places and the project
followed.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from PySide6.QtCore import QThread
from core import gcwindow
from core import places as P
from .worker import Worker

# a worker still busy when its tab closed (a dat or the stock NPCs being read): its thread kept here,
# out of the closed tab, until it ends - a QThread destroyed while it runs ends the program
_LEFT = []


def _keep_until_done(th, worker):
    th.setParent(None)
    held = (th, worker)
    _LEFT.append(held)
    done = lambda h=held: (h[1].close(), _LEFT.remove(h)) if h in _LEFT else None     # noqa: E731
    th.finished.connect(done)
    if th.isFinished():                   # it ended between the wait and the connection
        done()


class Reading:
    """The worker, and what it reads."""

    # ---- the worker ----------------------------------------------------------------
    _ended = False                # stopped for good (its tab closed, or the program quitting)

    def _ensure_worker(self):
        if self._thread is not None or self._ended:
            # once stopped, never started again: a picture asked by a timer after its tab closed
            # started new threads in a tab being deleted, and a QThread destroyed while it runs
            # ends the program
            return
        gcwindow.install()        # its workers never collect the window's Qt objects (core/gcwindow.py)
        self._worker = Worker()
        self._thread = QThread(self)
        self._worker.moveToThread(self._thread)
        self.want_open.connect(self._worker.open)
        # the stock NPCs on a thread of their own, so a picture or scene asked for never waits
        # behind them
        self._stock_worker = Worker()
        self._stock_thread = QThread(self)
        self._stock_worker.moveToThread(self._stock_thread)
        self.want_stock.connect(self._stock_worker.stock)
        self._stock_worker.stocked.connect(self._stocked)
        self.want_pictures.connect(self._worker.pictures)
        self.want_palettes.connect(self._worker.palettes)
        self.want_sets.connect(self._worker.sets)
        self.want_textures.connect(self._worker.textures)
        self.want_counts.connect(self._worker.split_counts)
        self._worker.counted.connect(self._counted)
        self._worker.textured.connect(self._textured)
        self._worker.setted.connect(self._setted)
        self._worker.paletted.connect(self._paletted)
        self._worker.pictured.connect(self._pictured)
        self._worker.read.connect(self._read)
        self._thread.start()
        self._stock_thread.start()

    def stop(self):
        """End the worker for good: none is started after it. Safe to call again."""
        self._ended = True
        for w in (self._worker, self._stock_worker):
            if w is not None:
                w.stop = True
        if self._thread is not None:
            for th, w in ((self._thread, self._worker), (self._stock_thread, self._stock_worker)):
                th.quit()
                if th.wait(5000):
                    w.close()             # its thread has ended: closed from here
                else:
                    _keep_until_done(th, w)
            self._thread = self._stock_thread = None
        if self.thumbnailer is not None:
            self.thumbnailer.close()
            self.thumbnailer = None

    def _ask(self, what, req):
        self._ensure_worker()
        self.number += 1
        self.asked[what] = self.number
        req = dict(req, cache=self.kept_root)         # what is kept for the dat, or the library, comes with it
        (self.want_open if what == "open" else self.want_stock).emit(dict(req, number=self.number))

    def _dat(self):
        return self.places.get(P.DAT) if self.places is not None else None

    def _ask_stock(self):
        self._stock_later = False
        if self.stock is None and not self.asked["stock"]:
            self._ask("stock", {})

    def _place_changed(self, key):
        if key == P.DAT:
            self.cat, self.dat_read = None, None
            self.asked["open"] = 0
            if self._dat() and self.isVisible():
                self._ask("open", {"dat": self._dat()})
            self._refresh_all()

    def _project_changed(self, _what):
        if self.saved_here is not None:          # the line and the file belong to the project it was saved in
            self.saved_here = None
            self.saved_path = None
            self.saved.setText("")
            self.saved.setToolTip("")
        self.action_shelf()
        self._refresh_who()
        self.many_refresh()

    def _folder_told(self, _scan):
        """A folder of a project was read again or told of a save: the WCID shown is
        the next free one as the files now stand."""
        self._refresh_who()
        self.many_refresh()

    def _read(self, got):
        if got["who"] is not self._worker or got["number"] != self.asked["open"]:
            return                    # an older question's, or a stopped worker's
        self.dat_read = got["dat"]
        self.kept, self.kept_key, self.kept_dat = dict(got.get("kept") or {}), got.get("kept_key"), got["dat"]
        self.cat = got.get("catalogue")
        self.names = got.get("names") or {}
        self.clothes.set_cloths(got.get("cloths") or {}, got.get("cloth_shades"))
        self.palette_ids = got.get("palettes") or []
        self.texture_ids = got.get("textures") or []
        self.tex_kind, self.kind_asked, self.tex_key = {}, set(), None     # another dat's textures
        self.tex_pics, self.tex_asked = {}, set()
        self.read_said = got.get("said") or ""
        if not self.cat:
            self._ask_stock()          # no races, so no pictures to wait for
        if self.cat:
            rid, sid = self._start_race()     # the tab's own (npctab.py, savedtab.py)
            self._set_race(rid if rid in self.cat else next(iter(self.cat)), sid)
        self._fill_races()
        self._refresh_all()

    def _stocked(self, got):
        if got["who"] is not self._stock_worker or got["number"] != self.asked["stock"]:
            return
        self.stock = got["stock"]
        self.types = got.get("types") or {}
        self.stock_said = got.get("said") or ""
        self.clothes.set_wearables(got.get("wearables") or {})
        self.action_items(got)
        self.clothes.set_stock(self.stock, self.race["id"] if self.race else None)
        self._fill_stats()
        self._refresh_all()

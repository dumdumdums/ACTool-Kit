"""The NPC Builder's pictures: the face's grids and the race buttons asked of the
worker and put in, and the finished pictures kept on disk (core/npcpics.py).
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QPixmap
from core import npc, npcanekshay, npcpics
from core.dat import dress
from .grid import pixmap_of
from .worker import RACES
from .common import HEAD_CELL, RACE_PIC


class Pictures:
    """The grids' and race buttons' pictures."""

    # ---- the pictures kept on disk (core/npcpics.py) ----------------------------------
    def _entry(self, kind, value, made_from, size):
        e = npcpics.entry(kind, value, made_from, size, self.devicePixelRatioF())
        self._entries[(kind, value)] = e
        return e

    def _kept_pixmap(self, e):
        """The kept picture for an entry key as a QPixmap, or None (not kept, or unreadable)."""
        png = self.kept.get(e) if self.kept_dat == self.dat_read else None
        if not png:
            return None
        pm = QPixmap()
        return pm if pm.loadFromData(png, "PNG") and not pm.isNull() else None

    def _keep(self, kind, value, pm):
        """A picture just made, kept for the next opening (written a moment later, all at once)."""
        e = self._entries.get((kind, value))
        if e is None or pm is None or pm.isNull() or self.kept_dat != self.dat_read:
            return
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        if pm.save(buf, "PNG"):
            self.kept[e] = bytes(data)
            self.keep_timer.start()

    def _write_kept(self):
        if self.kept_dat and self.kept_key is not None:
            npcpics.save(self.kept_root, self.kept_dat, self.kept_key, self.kept)

    # ---- the grids' pictures, read on the worker ---------------------------------------
    def _ask_pictures(self):
        """Ask the worker for the pictures the grids lack for the face as it is now: the
        strips in its colours, the heads in its skin and hair. Asked when it changes. The
        stock NPCs are asked after them the first time (showEvent)."""
        try:
            self._ask_face_pictures()
        finally:
            if self._stock_later and self.dat_read:
                self._ask_stock()

    def _ask_face_pictures(self):
        if self._worker is not None and self.dat_read:
            self._ask_race_pictures()
        if self.face is None or self._worker is None or not self.dat_read or self._creature():
            return
        lk = npc.look(self.frace, self.fsex, self.face)
        layers, base = tuple(lk["layers"]) + tuple(self.split_layers()), lk["base"]
        strips = npc.strip_textures(self.fsex, self.face)
        for part, kind in ((npc.EYES, npc.EYE_STRIPS), (npc.NOSE, npc.NOSE_STRIPS),
                           (npc.MOUTH, npc.MOUTH_STRIPS)):
            key = (self.frace["id"], self.fsex["id"], tuple(strips[kind]), layers, base)
            if self._pictures_for.get(part) == key:
                continue
            self._pictures_for[part] = key
            grid, want = self.grids[part], []
            for k, tid in enumerate(strips[kind]):      # a picture kept is put on now, not asked for
                pm = self._kept_pixmap(self._entry(kind, k, [tid, layers, base], grid.cell))
                if pm is not None:
                    grid.set_picture(k, pm)
                want.append(None if pm is not None else tid)
            if any(tid is not None for tid in want):
                self._ask_picture(kind, {"key": key, "textures": want, "layers": list(layers), "base": base})
            else:
                self.pic_asked[kind] = None             # nothing on its way: an older answer is dropped
                self._fill_face_pics()
                self.pictures_shown.emit(kind)
        styles = self.grids[npc.HEAD].values()
        hair = next((p for p, o, _n in lk["layers"] if o == dress.HAIR[0]), 0)
        skin = next((p for p, o, _n in lk["layers"] if o == dress.SKIN[0]), 0)
        key = (self.frace["id"], self.fsex["id"], self.face["body"], self.face["head_by"], tuple(styles), hair, skin)
        if self._pictures_for.get(npc.HEAD) != key:
            self._pictures_for[npc.HEAD] = key
            grid, want = self.grids[npc.HEAD], []
            for k in styles:
                req = npc.head_request(self.frace, self.fsex, self.face, k)
                pm = self._kept_pixmap(self._entry(npc.HEADS, k, req, grid.cell))
                if pm is not None:
                    grid.set_picture(k, pm)
                else:
                    want.append((k, req))
            if want:
                self._ask_picture(npc.HEADS, {"key": key, "requests": want})
            else:
                self.pic_asked[npc.HEADS] = None
                self.pictures_shown.emit(npc.HEADS)

    def _race_request(self, race):
        """What the worker builds for a race's button: its first sex's head - the first
        hair style, in the race's first skin and hair - or its whole body where it has no
        hair styles (an Anekshay, which the dat gives no head to choose). A build request,
        or {"look": ...} for the worker to resolve through its dat."""
        sex = next(iter(race["sexes"].values()))
        if race.get("creature"):
            face = npcanekshay.default_face(race, sex)
            return {"look": {"setup": face["body"], "built": npcanekshay.look(face)}}
        face = npc.default_face(race, sex, self.names)
        if sex["styles"]:
            return npc.head_request(race, sex, face, face["style"])
        return dict(npc.look(race, sex, face), number=0, highres=False)

    def _ask_race_pictures(self):
        """The pictures on the race buttons, asked for once for a catalogue (the dat's
        races do not change): each race's own, one worker pass."""
        if not self.cat or not self.dat_read:
            return
        key = (self.dat_read, id(self.cat))
        if self._pictures_for.get(RACES) == key:
            return
        self._pictures_for[RACES] = key
        want = []
        for hid in self.cat:
            if (self.dat_read, hid) in self.race_pics:
                continue
            req = self._race_request(self.cat[hid])
            pm = self._kept_pixmap(self._entry(RACES, hid, req, RACE_PIC))
            if pm is None:
                want.append((hid, req))
                continue
            self.race_pics[(self.dat_read, hid)] = pm            # kept from an opening before
            b = self.race_group.button(hid)
            if b is not None:
                b.set_picture(pm)
        if want:
            self._ask_picture(RACES, {"key": key, "requests": want})
        else:
            self.pictures_shown.emit(RACES)

    def _ask_picture(self, kind, req):
        self.number += 1
        self.pic_asked[kind] = self.number
        self._worker.newest[kind] = self.number
        self.want_pictures.emit(dict(req, kind=kind, number=self.number, dat=self.dat_read))

    def _pictured(self, got):
        kind = got["kind"]
        if got["who"] is not self._worker or got["number"] != self.pic_asked.get(kind):
            return                    # a stopped worker's, or overtaken by a newer question
        part = {npc.EYE_STRIPS: npc.EYES, npc.NOSE_STRIPS: npc.NOSE, npc.MOUTH_STRIPS: npc.MOUTH,
                npc.HEADS: npc.HEAD, RACES: RACES}[kind]
        if self._pictures_for.get(part) != got["key"]:
            return                    # asked for cells no longer shown
        if kind == RACES:
            self._race_pictured(got)
            return
        grid = self.grids[part]
        for value, pic in got["items"]:
            if pic is None:
                continue
            if kind == npc.HEADS:
                if self.thumbnailer is None:
                    from core.view3d import Thumbnailer
                    self.thumbnailer = Thumbnailer(HEAD_CELL)
                img = self.thumbnailer.render(pic)
                if img is None or img.isNull():
                    continue          # no GL here: the cell keeps its number
                pm = QPixmap.fromImage(img).scaled(grid.cell, grid.cell, Qt.KeepAspectRatio,
                                                   Qt.SmoothTransformation)
            else:
                pm = pixmap_of(pic[0], pic[1], pic[2], grid.cell)
            grid.set_picture(value, pm)
            self._keep(kind, value, pm)
        if kind != npc.HEADS:
            self._fill_face_pics()
        self.pictures_shown.emit(kind)

    def _race_pictured(self, got):
        """The races' pictures: drawn here (the only thread GL may be used on), kept for the
        run, and put on the buttons."""
        if self.thumbnailer is None:
            from core.view3d import Thumbnailer
            self.thumbnailer = Thumbnailer(HEAD_CELL)
        for hid, scene in got["items"]:
            if scene is None:
                continue
            img = self.thumbnailer.render(scene)
            if img is None or img.isNull():
                continue              # no GL here: the name alone
            self.race_pics[(self.dat_read, hid)] = QPixmap.fromImage(img).scaled(
                RACE_PIC, RACE_PIC, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._keep(RACES, hid, self.race_pics[(self.dat_read, hid)])
            b = self.race_group.button(hid)
            if b is not None:
                b.set_picture(self.race_pics[(self.dat_read, hid)])
        self.pictures_shown.emit(RACES)

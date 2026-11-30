"""The AoE Hot Spots Generators page's graphic alone, in 3D, and the picture's width measured on the
page's own look worker (`GraphicHalf`, a part of `PatternPage`).

Moved out of `patterns.py` as it was."""
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from core import places
from core.dat import graphicsizes as GS
from core.roomy import Flow, loose, scrolling

from .aoecommon import SPOT_FIT, SPOT_MINE, BACK, GRAPHIC_NO_DAT


class GraphicHalf:
    # ---- the graphic alone, in 3D -------------------------------------------------------
    def _graphic_half(self):
        """The right half of the shape window: a line saying what is shown, with the way back
        to the picked graphic, over the 3D view (core.graphic3d), which is made once the page
        is shown with a dat open. It scrolls, so it sets no least size of its own."""
        self.graphic_box = QWidget()
        self.graphic_lay = QVBoxLayout(self.graphic_box)
        self.graphic_lay.setContentsMargins(4, 0, 0, 0)
        row = QWidget()
        f = Flow(row)
        self.showing_line = loose(QLabel(""))
        f.addWidget(self.showing_line)
        self.back_link = QLabel(f'<a href="back">{BACK}</a>')
        self.back_link.setToolTip("Show the graphic picked on the form again")
        self.back_link.linkActivated.connect(lambda _h: self.back_to_graphic())
        f.addWidget(self.back_link)
        self.graphic_lay.addWidget(row)
        self.back_link.setVisible(False)    # after it has its parent: before, it is a window
        self.graphic_wait = loose(QLabel(""))
        self.graphic_wait.setWordWrap(True)
        self.graphic_lay.addWidget(self.graphic_wait)
        self.graphic_lay.addStretch(1)
        self.graphic_view = None
        self.halved = False                 # the two halves given the same width, once, when first laid out
        self.showing = None                 # a Setup chosen in the Graphics list, or None: the form's graphic
        area = scrolling(self.graphic_box)
        area.setMinimumSize(1, 1)           # the page's least size stays the drawing's
        return area

    def _ensure_graphic(self):
        """Make the 3D view once the page is shown and a dat is open (nothing imported before)."""
        if self.graphic_view is not None or self.places is None or not self.isVisible():
            return
        if not self.places.get(places.DAT):
            self.graphic_wait.setText(GRAPHIC_NO_DAT.format(hint=places.hint(places.DAT)))
            self.graphic_wait.setVisible(True)
            return
        from core.graphic3d import GraphicView
        self.graphic_wait.setVisible(False)
        self.graphic_view = GraphicView(self.places)
        self.graphic_lay.takeAt(self.graphic_lay.count() - 1)      # the stretch: the view has the room
        self.graphic_lay.addWidget(self.graphic_view, 1)
        self.graphic_view.set_look(self.graphic_look(), now=True)

    def preview_setup(self, setup):
        """Show one Setup alone, at scale 1, in the 3D view: the last thing chosen is what shows."""
        self.showing = setup
        self._show_graphic(now=True)

    def back_to_graphic(self):
        """Show the form's graphic again."""
        self.showing = None
        self._show_graphic(now=True)

    def _show_graphic(self, now=False):
        self.showing_line.setText(self.showing_words())
        self.back_link.setVisible(self.showing is not None)
        if self.graphic_view is not None:
            self.graphic_view.set_look(self.graphic_look(), now=now)

    def showing_words(self):
        # whose it is, only: the Setup's id and name are said once, under the view
        if self.showing is not None:
            return "Showing: a Setup from the list"
        if self.mode() == SPOT_FIT and self.graphic is not None:
            return "Showing: the picked graphic"
        hot = self.hot_picked
        if self.mode() == SPOT_MINE and hot is not None and not hot.unseen:
            return "Showing: your prebuilt hot spot"
        return "Showing: no graphic picked"

    def graphic_look(self):
        """What the 3D view shows: a Setup chosen in the Graphics list, alone at scale 1; else the
        form's (`form_look`)."""
        if self.showing is not None:
            return {"setup": self.showing, "name": f"Setup 0x{self.showing:08X}"}
        return self.form_look()

    def form_look(self):
        """What players see on each spot, as the form has it: the picked graphic's look; for
        Prebuilt Hotspot, his weenie's when players see it (no Visibility); else None (a fitted
        hot spot under a graphic is unseen)."""
        if self.mode() == SPOT_FIT:
            g = self.graphic
        else:
            hot = self.hot_picked
            g = hot if hot is not None and not hot.unseen else None
        if g is None:
            return None
        return dict(g.look) if g.look else {"setup": g.setup or 0, "name": f"{g.wcid} {g.name}".strip()}

    def seen_setup(self):
        """The Setup of what players see on each spot, as the form has it, or None."""
        look = self.form_look()
        return (look.get("setup") or None) if look else None

    # ---- the picture's width, measured -------------------------------------------------
    def _look_key(self, look):
        dat = self.places.get(places.DAT) if self.places is not None else ""
        return None if not look else (dat,) + tuple((k, look.get(k)) for k in
                                                    ("setup", "cloth", "base", "template", "shade", "worn", "scale"))

    def _measure_now(self):
        """Ask for the picture's width of what each spot shows, whenever that changes and a dat is
        set: on a look worker of the page's own (core.look3d's, its effects read and measured as the
        3D view's are), so it arrives whether or not the 3D half is ever shown."""
        look = self.form_look()
        key = self._look_key(look)
        if key == self._measure_key:
            return
        self._measure_key = key
        self.measure = None
        self.measure_from = ""
        self.moving = False
        self._measure_asked = 0
        row = self._library_row(look)
        if row is not None:
            # the library's figures at once, with or without a dat (core/dat/graphicsizes.py)
            from core import graphic3d
            body, widest, which = graphic3d.drawn_width({"model_reach": row.model_reach, "effect_reach": row.effect_reach,
                                                         "effect_body": row.effect_body, "look": look})
            self.measure = (round(body or 0.0, 2), round(widest or 0.0, 2), which)
            self.measure_from = "dat" if row.setup in GS.load().replaced else "library"
            self.moving = row.moving
        if key is None or not key[0]:
            return
        from core import look3d
        if self._measurer is None:
            self._measurer = look3d.LookService()
            self._measurer.answered.connect(self._measure_arrived)
        self._measure_asked = self._measurer.ask(
            {"dat": key[0], "high": self.places.get(places.HIGHDAT), "mod": "", "staging": "",
             "look": dict(look), "new": True, "effects": True})

    def _measure_arrived(self, got):
        """The picture's width has been measured: its bright body (what the fit aims at) and its
        farthest reach, as the 3D view gives them (core.graphic3d.drawn_width: a model's times
        DefaultScale, an effect's not, as measured in game). An older question's is dropped."""
        if got.get("number") != self._measure_asked or not self._measure_asked:
            return
        self._measure_asked = 0
        if got.get("scene") is None:
            if self.measure is None:        # the library's figures stand while the dat cannot say
                self.measure = (0.0, 0.0, got.get("said") or "it could not be read")
                self.measure_from = "dat"
        else:
            from core import graphic3d
            self.moving = bool(got.get("moving"))
            body, widest, which = graphic3d.drawn_width(got)
            live = (round(body or 0.0, 2), round(widest or 0.0, 2), which)     # as the 3D view says them
            if self.measure is None or self.measure[:2] != live[:2]:
                # the dat's figures win, and replace the library's for the session
                row = self._library_row(got.get("look"))
                if row is not None:
                    GS.load().replace(row.setup, got.get("model_reach"), got.get("effect_reach"), got.get("effect_body"))
                self.measure, self.measure_from = live, "dat"
        self.changed_view()

    def _library_row(self, look):
        """The library's row for a look, or None: a look the library can stand for is a Setup by
        itself - no ClothingBase or worn items, which change its parts; a palette does not."""
        if not look or not look.get("setup") or look.get("cloth") or look.get("worn"):
            return None
        return GS.load().get(look["setup"])

    def measured_now(self):
        """The measure of what each spot shows now, or None (not asked, or still being measured)."""
        m = self.measure
        return m if m is not None and self._measure_key == self._look_key(self.form_look()) else None

    def picture(self):
        """The picture's width (its bright body, metres) of what each spot shows, or 0 while not known."""
        m = self.measured_now()
        return m[0] if m is not None else 0.0

    def changed_view(self):
        """Something measured or read arrived: everything worked out again, the form not marked changed."""
        was = self.dirty
        self.refresh()
        self.dirty = was

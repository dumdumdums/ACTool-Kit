"""The Encounters panel's "AoE Hot Spots Generators" page (once "Patterns"): a timed pattern of hot spots - rings, squares,
a cross, or a windmill that turns.

All the rules are in `core/encounter/patterns.py` (what is written, and what ACE does
with it); this is the form, a drawing of the spots and the write. Nothing is written
until "Write the files…", into the current project (the Project menu's), as the
Complex Encounter page writes: new weenies take the project's next free WCIDs by kind
and go into its folders by kind, the files are listed with their full paths and his
yes asked (the same question, `build.WRITE_PROMPT`, that can be turned off in Help),
the project read from disk first so no number a file has taken since is used, and the
save told to every panel (`EncountersPanel.tell_saved`).

**Where the work happens.** On the window thread, as he types: the pattern is a few
dozen weenies made in memory (`patterns.build` into a throwaway draft) and a drawing
of at most a few hundred circles. Nothing is read from disk but a weenie he picks
(one file, or one entry of the Base ACE library).

**The form in three steps**: 1, the damage and how it starts; 2, what each spot is - "A graphic, with a
hot spot that fits it" or "Prebuilt Hotspot" - with one read-only line under it saying what each spot is made of, how wide
the picture and the part that hurts are and how close the fit is; 3, the pattern. Nothing
size is typed: the picture's width is measured (`_measure_now`, on a look worker of the
page's own, so it never waits on the 3D half being shown).

**A hot spot that fits the graphic**. The part
that hurts is fixed by a Setup's own touch shape (no scale makes it larger:
`core.dat.touchshapes.best_match`), so the page fits one: when the graphic's own touch shape
is within `touchshapes.FIT` of its picture the graphic is its own hot spot (one thing a spot),
else an unseen hot spot of the dat's nearest round touch shape on the ground goes under it
(two). He does not choose between them; nor is there a Touch shape box or an Unseen tick any
more. The fit is worked out afresh at every refresh from the graphic, its measured picture and
the dat's reading (`fitted`), so the measure or the dat arriving fit again by themselves; until
both have, nothing is fitted and nothing written, and the spot width follows the Setup that hurts each
time it changes. The core's `Spec` underneath is as before (`graphic_hot`, `NewHotSpot`, a
picked hot spot): it is the page that decides. A picked graphic that is already a working hot
spot is Prebuilt Hotspot. Under the drawing from above, which draws what is seen as one flat
pale area round all the spots, `SideView` draws one spot from the side, all at one scale.

**Where the code is** (the Landblock editor's split, #446, and #458-#461, the pattern). This
file holds `PatternPage` - `__init__` (every hook a test replaces: `ask_weenie`), the project
line, `draft`, `refresh` and what is shown, `showEvent` and the reading stopped. Its other
methods are in mixins beside it, each one job, moved whole and unchanged, and listed first
among its bases: `aoetouch.py` (`TouchList`: the Graphics list, the dat's touch shapes read on
`_TouchReader`'s thread, filled, opened and used), `aoegraphic.py` (`GraphicHalf`: the graphic
alone in 3D, and the picture's width measured), `aoeform.py` (`FormSteps`: the form's three
steps built and tied, the shape's rows, playing, the spot width followed; and `MessageBox`),
`aoefit.py` (`Fitting`: the hot spot fitted to the picture, the part that hurts, the player and
the safe places, and the spec written) and `aoeweenies.py` (`Weenies`: the weenies he picks read,
and the files written). The two drawings, `Drawing` and `SideView`, are `aoedrawing.py`; the
words, colours, `Fit` and the small helpers (`_note`, `_said`, `_spin`) are `aoecommon.py`.
Every name they define is imported here too, so `panels.encounters.patterns` still answers
for each.

Every question goes through the panel's `ask_yes` and this page's `ask_weenie`, so a
test can replace them. Pop-ups are the panel's own weenie list, centred on the panel.
"""
import os
from dataclasses import replace
import threading

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QFormLayout, QLabel, QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from core.counting import counted
from core.fileact import FileRow
from core import baseace, places, projectfolders, prompts, rightclick, settings
from core.dat import touchshapes as TS
from core.elidedlines import LinesLabel
from core.encounter import draft as D
from core.encounter import model as M
from core.encounter import patterns as PT
from core.encounter import stubs
from core.roomy import Flow, Pages, loose, narrow, scrolling
from core.weenie.comments import Lookups


from .aoecommon import (BACK, FROM_DAT, KEY_WORDS, MOVING_NOT_LISTED, NO_DAT, NO_GRAPHIC, NO_SHAPE_SIZE,
                        OVERLAP_UNUSED, PATTERNS_TAB, PLAY_TICK, READING, SPOT_FIT, SPOT_MINE, TIP_OVERLAP, TIP_PLAY,
                        TIP_STOP, TIP_USE_GRAPHIC, TOUCH_TAB, WIDER, Fit, _note, _said, _spin)
from .aoedrawing import Drawing, SideView
from .aoefit import Fitting
from .aoeform import FormSteps
from .aoegraphic import GraphicHalf
from .aoetouch import TouchList, _TouchReader
from .aoeweenies import Weenies
from .aoewcids import WCIDS_TAB, Wcids


HOLD_KEY = "encounters.aoe"


class PatternPage(TouchList, GraphicHalf, FormSteps, Fitting, Weenies, Wcids, QWidget):
    hold_key = HOLD_KEY                 # the key its plan's WCIDs are held under (the AoE hot spots tab has its own)

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.hot_picked = None          # PT.PickedWeenie: One of mine
        self.graphic = None             # PT.PickedWeenie or None
        self.dirty = False              # the form changed since the last write
        self.made = None                # the last preview's PT.Made
        self.changes = []               # the last preview's files
        self.wcid_hand = {}             # {a file's role: the WCID set by hand} (`aoewcids.py`)
        self.wcid_outside = ""          # the WCIDs heading's warning of numbers outside the project's ranges, or ""
        if getattr(panel.projects, "hold", None) is not None:
            panel.projects.hold(self.hold_key, self.held_wcids)    # the numbers of a plan not written, for every panel
        self.stop, self.warn = [], []
        self.said = ""
        self.ask_weenie = self._run_picker
        self.pick_window = None
        self._filling = False
        self._tying = False
        self._lookups = None
        self._fewest_kept = {}           # `effective`'s answers by the form's shape and the reach
        # {project: the signals of patterns written into it this run, before its folder is read again}: kept per
        # project, so a pattern written into one can be written into another under its name
        self.written_signals = {}
        self.touch = None               # the dat's touch shapes (core.dat.touchshapes.Reading), once read
        self.touch_from = ""            # the dat they were read from
        self.touch_said = ""            # what the list says of itself
        self._touch_token = 0
        self._touch_started = False
        # every group and folder closed to begin with; what
        # he opens stays open when the list is filled again
        self._open_bands = set()        # the groups opened by hand
        self._open_folders = set()      # (group, what it shows) of the folders opened by hand
        self._fit = None                # (what it was worked out from, the Fit): `fitted`, kept for one form
        self._width_for = None          # the Setup that hurts the spot width last followed (`refresh`)
        self.measure = None             # (bright body, farthest reach, what from) of what each spot shows, measured
        self.measure_from = ""          # "library": the shipped library's figures; "dat": measured from the dat
        self.moving = False             # what each spot shows is an effect laid down only while moving
        self._measure_key = None        # what the measure was asked for (`_measure_now`)
        self._measure_asked = 0         # the number of the question waiting, 0 for none
        self._measurer = None           # the page's own look worker, made when first asked
        self._touch_reader = _TouchReader()
        self._touch_reader.done.connect(self._touch_arrived)
        self.places = getattr(panel, "places", None)
        if self.places is not None:
            self.places.listen(self._place_changed)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 4, 0, 0)
        bar = QWidget()
        flow = Flow(bar)
        self.project_label = QLabel("")
        flow.addWidget(self.project_label)
        # a row of File while this page is shown
        self.write_button = FileRow("Write the files\u2026", self, lambda: self.write(),
                                    tip="Write every file listed under \"What will be written\" into the project, "
                                    "after asking")
        outer.addWidget(bar)
        self.status = LinesLabel("", 2)
        outer.addWidget(self.status)

        self.split = QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(scrolling(self._form()))
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        # the shape window: the drawing of the spots on the left, the graphic in 3D on the right, a divider between that closes either half; neither half has a least
        # size the page must keep (the 3D side scrolls), so the page is no wider than before
        self.shape_split = QSplitter(Qt.Horizontal)
        self.shape_split.setChildrenCollapsible(True)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.drawing = Drawing()
        ll.addWidget(self.drawing, 3)
        self.side = SideView()
        ll.addWidget(self.side, 1)
        prow = QWidget()
        pf = Flow(prow)
        self.play_button = QPushButton("Pause")
        self.play_button.setToolTip(TIP_PLAY)
        self.play_button.clicked.connect(lambda _=False: self.toggle_play())
        pf.addWidget(self.play_button)
        self.play_line = loose(QLabel(""))
        pf.addWidget(self.play_line)
        self.key = loose(QLabel(KEY_WORDS))
        self.key.setToolTip("What the two drawings' colours mean")
        pf.addWidget(self.key)
        self.drawing.moved.connect(self._play_moved)
        ll.addWidget(prow)
        self.shape_split.addWidget(left)
        self.shape_split.addWidget(self._graphic_half())
        self.shape_split.setStretchFactor(0, 1)
        self.shape_split.setStretchFactor(1, 1)
        rl.addWidget(self.shape_split, 1)
        self.counts = loose(QLabel(""))
        self.counts.setWordWrap(True)
        rl.addWidget(self.counts)
        self.tabs = Pages()
        self.timeline = QPlainTextEdit()
        self.timeline.setReadOnly(True)
        self.tabs.addTab(self.timeline, "Timeline")
        self.files = QPlainTextEdit()
        self.files.setReadOnly(True)
        self.tabs.addTab(self.files, "What will be written")
        self.tabs.addTab(self._touch_page(), TOUCH_TAB)
        self.tabs.addTab(self._wcid_page(), WCIDS_TAB)
        self.tabs.setCurrentWidget(self.touch_page)    # the Graphics list first
        rl.addWidget(self.tabs, 1)
        self.split.addWidget(right)
        self.split.setStretchFactor(1, 1)
        outer.addWidget(self.split, 1)
        self.refresh()
        self.dirty = False

    # ---- what is shown -----------------------------------------------------------------
    def project_name(self):
        P = self.panel.projects
        return (P.current() or "") if P is not None else ""

    def say(self, text):
        self.said = text
        self.status.setText(text)

    def draft(self):
        """A throwaway draft over the current project, or (None, what is missing)."""
        p = self.panel
        gate = stubs.current_gate(p.projects)
        if not gate.ok:
            return None, gate.message
        name = gate.ready[0]
        project = p.projects.registry.get(name)
        base = p.base if p.base is not None else M.Encounter(folders=[])
        if p.lookups is None and self._lookups is None:
            self._lookups = Lookups()       # read once: a writer given none reads the names' file each time
        d = D.Draft(base, projectfolders.root_of(project), p.lookups or self._lookups, p.projects, None, name,
                    by_kind=project)
        d.hold_key = self.hold_key
        return d, ""

    def held_wcids(self):
        """The new WCIDs of the pattern set up and not written: no other panel offers them
        (`Projects.hold`)."""
        return {c.wcid for c in self.changes if c.kind == D.NEW and c.wcid is not None} if self.dirty else ()

    def taken(self):
        enc = self.panel.enc
        return ([s.name for s in enc.signals.values()] if enc is not None else []) + sorted(
            self.written_signals.get(self.project_name(), ()))

    def refresh(self):
        """Work the pattern out again from the form and show it. The spot width first follows the
        shape that hurts when that has changed (a new graphic, its measure, the dat's reading).
        The picture of what each spot shows is measured whenever that changes (`_measure_now`)."""
        self._measure_now()
        hurting = self.hurting_setup()
        if hurting != self._width_for:
            self._width_for = hurting
            self.follow_width()
        spec = self.spec()
        mode = self.mode()
        self.show_rows(mode)
        h = self.hot_picked
        self.hot_line.setText(f"{h.wcid} {h.name}" if h is not None else "None chosen yet")
        g = self.graphic
        self.graphic_line.setText("None" if g is None else
                                  f"Setup 0x{g.setup:08X} {g.name if not g.name.startswith('Setup ') else ''}".rstrip()
                                  + ", from the list (written as a new weenie)" if g.new else f"{g.wcid} {g.name}")
        self.graphic_none.setEnabled(self.graphic is not None)
        low, most = PT.damage_range(self.damage.value(), self.spread.value() / 100.0)
        _said(self.spread_line, f"Each tick does a random amount from {low:g} to {most:g}.")
        on = spec.start == PT.SIGNAL
        self.signal.setVisible(on)
        self.signal_label.setVisible(on)
        self.stop_line.setText(PT.stop_signal(spec) if PT.signal_stem(spec.name) else "(give the pattern a name)")
        self.stop_line.setToolTip(self.stop_line.text() + "\n\n" + TIP_STOP)
        _said(self.runs_line, PT.run_words(spec) if PT.signal_stem(spec.name) else "")
        self.project_label.setText(f"Project: {self.project_name() or 'none'}")
        self.fit_words(spec.shape)
        wind = spec.shape == PT.WINDMILL
        _said(self.turn_line, PT.turning_words(spec) if wind else "")
        self.stop, self.warn = PT.problems(spec, self.taken(), self.touch_sizes())
        mine = self.choice_stops()
        if mine:                            # step 2's own words first, and not the core's for the same lack
            self.stop = mine + [x for x in self.stop if not x.startswith("Choose the hot spot:")]
        groups = PT.layout(spec) if spec.rings >= 1 and spec.width > 0 else []
        if self.start_missing():
            # it cannot be played: the whole pattern, coloured by step, as when paused; a name
            # written later leaves it paused until Play is pressed
            self.drawing.playing = False
        self.drawing.show_spots(groups, spec.width, wind, spec.direction == PT.CLOCKWISE,
                                PT.turning(spec).seconds if wind else 0.0, self.picture(),
                                PT.schedule(spec, len(groups)) if groups and not wind and self.timed(spec) else (),
                                PT.ends_at(spec))
        self._show_reach(spec, groups)
        first = self.choice_stops()
        # no graphic picked: said once on the page, in the 3D half where the graphic would show, and in
        # Problems - not on the drawing's
        # top line or the counts line as well
        bare = bool(first) and first[0] == NO_GRAPHIC
        self.drawing.say(first[0] if first else "", silent=bare)       # no spots drawn, no words
        self.side.say(first[0] if first else "")
        self.counts.setText("" if bare else first[0] if first else (self.coverage_words(spec, groups) if groups else ""))
        self.timeline.setPlainText(PT.timeline_text(spec) if not self.stop else "")
        self.made, self.changes = None, []
        d, missing = self.draft()
        lines = []
        if self.stop:
            lines = ["Not ready to write:"] + [f"  {s}" for s in self.stop]
        elif d is None:
            lines = [missing]
        else:
            try:
                self.made = self.build_made(d, spec)
                self.changes = d.changes()
            except ValueError as err:
                self.made = None
                lines = [str(err)]
            else:
                used = self.show_wcids(d)
                # numbers outside the project's ranges first: seen before Save writes
                self.warn = ([self.wcid_outside] if self.wcid_outside else []) + self.warn + used
                roles = {w: role for role, w in self.made.new}
                lines = [f"new {roles.get(c.wcid, 'weenie')}: {c.path}" for c in self.changes]
                if not on:
                    lines += [""] + PT.boss_words(spec, d.label(self.made.run))
        if self.made is None:
            self.show_wcids(None, self.stop[0] if self.stop else (lines[0] if lines else ""))
        if self.warn:
            lines += ["", "To know:"] + [f"  {w}" for w in self.warn]
        self.files.setPlainText("\n".join(lines))
        self.write_button.setEnabled(bool(self.changes))
        self._show_graphic()
        self.say(self.stop[0] if self.stop else (missing if d is None else (self.warn[0] if self.warn else
                 f"Ready: {counted(len(self.changes), 'new file')} in {self.project_name()}.")))

    def show_rows(self, mode):
        """Step 2 shows only the rows its way needs; step 1 the damage rows only for a hot spot
        the page makes (not Prebuilt Hotspot, whose weenie has its own)."""
        for rows, on in ((self.graphic_rows, mode == SPOT_FIT),
                         (self.mine_rows, mode == SPOT_MINE), (self.new_rows, mode != SPOT_MINE)):
            for lab, w in rows:
                if lab is not None:
                    lab.setVisible(on)
                w.setVisible(on)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._touch_started:
            self.load_touch()
        self.refresh()
        self._ensure_graphic()
        if not self.halved:
            QTimer.singleShot(0, self._halve)

    def _halve(self):
        """Give the drawing and the 3D view half each, the first time the page is laid out
        (the drawing would otherwise take nearly all of it); after that the divider is as left."""
        total = sum(self.shape_split.sizes())
        if total > 0 and not self.halved:
            self.shape_split.setSizes([total - total // 2, total // 2])
            self.halved = True

    def stop_reading(self):
        """Let go of the touch shapes' reader (a read under way is stopped and waited for) and
        stop the drawing's timer."""
        self._touch_token += 1
        self._touch_reader.finish()
        self.drawing.timer.stop()
        if self.graphic_view is not None:
            self.graphic_view.release()     # its effects' thread stopped and waited for
        if self._measurer is not None:
            self._measurer.shutdown()       # the picture's measuring thread stopped and waited for
            self._measurer = None
            self._measure_key, self._measure_asked = None, 0

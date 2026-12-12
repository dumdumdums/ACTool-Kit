"""The NPC Builder's Look tab built: its steps in order, each a titled block, the Face
step's frames of pictures and the bars that drag between them, and the colour swatches.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from types import SimpleNamespace
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)
from core import npc, npcanekshay, npcplating, settings
from core.roomy import Flow, loose, narrow, widgets_in
from .grid import PictureGrid, SideBySide
from .common import (K, STATS_EDITED, STRIP_CELL, HEAD_CELL, HEAD_ROWS, STRIP_ROWS, MOUTH_ROWS, FACE_BAR,
                     LOOK_TAB, STEP_MARGIN, _Grip)


class LookSteps:
    """The Look tab and its steps built."""

    # ---- the Look tab: the steps in order, each a titled block, scrolling as one column ----
    def _step(self, page, lay, key):
        """A step's block: a frame with its title ("1 · Body") over what it holds."""
        frame = QFrame(page)
        frame.setFrameShape(QFrame.StyledPanel)
        frame.setObjectName(f"step-{key}")
        v = QVBoxLayout(frame)
        v.setContentsMargins(STEP_MARGIN, 6, STEP_MARGIN, STEP_MARGIN)
        v.setSpacing(6)
        title = QLabel("", frame)
        v.addWidget(title)
        lay.addWidget(frame)
        self.steps[key] = SimpleNamespace(frame=frame, title=title, lay=v)
        return frame, v

    def _look_tab(self):
        """One tab for the look: the 3D view stays on the left, beside
        every tab, and here are the steps in order - for a Gear Knight 1 · Head (its own head or
        another race's, then the face), 2 · Plating, 3 · Colours; for every other race 1 · Body
        (size, the stats, the race's bodies), 2 · Face, 3 · Colours; an Anekshay 1 · Body and
        2 · Colours. Each step a block with its title; the page scrolls as one column."""
        page = QWidget()
        self.look_page = page
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 4)            # the steps' frames give the sides their margin
        lay.setSpacing(8)
        self.steps = {}
        frame, v = self._step(page, lay, "body")
        self._head_row(frame, v)                      # a Gear Knight's "Head:" (plating.py)
        self.body_box = QWidget(frame)
        bf = QHBoxLayout(self.body_box)
        bf.setContentsMargins(0, 0, 0, 0)
        self.body_label = QLabel("Body:", self.body_box)
        bf.addWidget(self.body_label)
        inner = QWidget(self.body_box)
        self.body_flow = Flow(inner, gap=4)
        bf.addWidget(inner, 1)
        self.body_group = QButtonGroup(self)
        self.body_group.idClicked.connect(self._body_clicked)
        v.addWidget(self.body_box)
        row = QWidget(frame)                          # the size, and the race's own
        f = Flow(row, gap=4)
        self.size_row = QWidget(row)
        sf = QHBoxLayout(self.size_row)
        sf.setContentsMargins(0, 0, 0, 0)
        sf.addWidget(QLabel("Size", self.size_row))
        self.scale = QDoubleSpinBox(self.size_row)
        self.scale.setRange(0.05, 10.0)
        self.scale.setSingleStep(0.05)
        self.scale.setDecimals(2)
        self.scale.setSuffix(" times")
        self.scale.setToolTip("DefaultScale (float 39): how many times its model's size the NPC is drawn. "
                              "Written only when it is not 1.")
        self.scale.valueChanged.connect(self._scale_changed)
        sf.addWidget(self.scale)
        f.addWidget(self.size_row)
        self.own_size = QPushButton("Race's own size", row)
        self.own_size.setToolTip("The size the race has in character creation.")
        self.own_size.clicked.connect(self._own_size)
        f.addWidget(self.own_size)
        v.addWidget(row)
        row = QWidget(frame)                          # the stock NPC its stats are copied from
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Stats copied from", row))
        self.stats = narrow(QComboBox(row), 12)
        self.stats.setToolTip("A stock NPC of the same race: its attributes, health, skills and body "
                              "parts are copied, and its icon. The same sex first, nearest in level.")
        self.stats.currentIndexChanged.connect(self._changed)
        f.addWidget(self.stats)
        self.stats_edited = QLabel(STATS_EDITED, row)      # the stats typed in the SQL tab
        self.stats_edited.setToolTip("The stats were typed in the SQL tab and are saved as typed. Picking "
                                     "another stock NPC here replaces them.")
        self.stats_edited.hide()
        f.addWidget(self.stats_edited)
        v.addWidget(row)
        self.race_said = QLabel("", frame)            # what a race or sex change carried over, and why stats were copied
        self.race_said.setWordWrap(True)
        self.race_said.hide()
        v.addWidget(self.race_said)
        frame, v = self._step(page, lay, "face")
        self._face_step(frame, v)
        frame, v = self._step(page, lay, "plating")
        self._plating_step(frame, v)                  # plating.py
        frame, v = self._step(page, lay, "colours")
        self._colours_step(frame, v)                  # colours.py
        lay.addStretch(1)
        self._steps_for = None
        self.tabs.addTab(page, LOOK_TAB)
        # the steps are a level deeper than a tab's page was: their least widths reach the page
        # only as its layout is asked again, so the tabs are fitted again then too
        self._fit_soon = QTimer(self)
        self._fit_soon.setSingleShot(True)
        self._fit_soon.setInterval(0)
        self._fit_soon.timeout.connect(self._fit_tabs)
        page.installEventFilter(self)

    def _fill_steps(self):
        """The steps as the race has them: their titles and numbers, which are shown, and
        where the face's grids sit - their own step, or a Gear Knight's head step (an
        Anekshay's one line, that it has no face, sits in its body step)."""
        gear = npcplating.gear(self.race) and not self._creature()
        creature = self._creature()
        key = (gear, creature)
        if key == self._steps_for:
            return
        self._steps_for = key
        if gear:
            order = (("body", "Head"), ("plating", "Plating"), ("colours", "Colours"))
        elif creature:
            order = (("body", "Body"), ("colours", "Colours"))
        else:
            order = (("body", "Body"), ("face", "Face"), ("colours", "Colours"))
        shown = dict(order)
        for k, (key_, word) in enumerate(order):
            self.steps[key_].title.setText(f"<b>{k + 1} · {word}</b>")
        home = self.steps["body"] if gear or creature else self.steps["face"]
        if self.face_page.parentWidget() is not home.frame:
            # its own step: under the title; a Gear Knight's head step: under "Head:"; an
            # Anekshay's body step (its one line): last
            at = (1 if home is self.steps["face"] else home.lay.indexOf(self.head_box) + 1 if gear
                  else home.lay.count())
            home.lay.insertWidget(at, self.face_page)
            self.face_page.show()
        for key_, st in self.steps.items():
            st.frame.setVisible(key_ in shown)

    def _face_step(self, frame, lay):
        """Each picture grid in a frame of its own with its title, the frames divided by
        bars that drag, so a
        grid can be made taller or shorter; the head's across the step, eyes and nose side
        by side under it, the mouth across the step again. Each grid scrolls in itself.
        Under them a grip drags the whole of them taller or shorter, the step being in a
        column that scrolls. The shares and the height are kept with the settings."""
        page = QWidget(frame)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.face_page = page
        self.no_face = loose(QLabel(npcanekshay.NO_FACE, page))
        self.no_face.setWordWrap(True)
        self.no_face.setToolTip("Tested in game: an Anekshay given a human face's properties looked the "
                                "same as one without.")
        outer.addWidget(self.no_face)
        self.no_face.hide()
        self.face_split = QSplitter(Qt.Vertical, page)
        self.face_split.setObjectName("faceSplit")
        self.face_split.setChildrenCollapsible(False)
        self.face_split.setHandleWidth(FACE_BAR)
        self.face_split.setStyleSheet("QSplitter#faceSplit::handle { background: palette(mid); margin: 3px 24px; "
                                      "border-radius: 1px; }")
        self.face_parts = QWidget(page)               # the frames and the grip under them
        fp = QVBoxLayout(self.face_parts)
        fp.setContentsMargins(0, 0, 0, 0)
        fp.setSpacing(0)
        fp.addWidget(self.face_split)
        outer.addWidget(self.face_parts)
        self.grids = {}
        self.face_frames = {}
        blocks = {}
        for part, title, cell, rows in ((npc.HEAD, "Head and hair style", HEAD_CELL, HEAD_ROWS),
                                        (npc.EYES, "Eyes", STRIP_CELL, STRIP_ROWS),
                                        (npc.NOSE, "Nose", STRIP_CELL, STRIP_ROWS),
                                        (npc.MOUTH, "Mouth", STRIP_CELL, MOUTH_ROWS)):
            block = QFrame(page)                   # the frame round a grid, with its title
            block.setFrameShape(QFrame.StyledPanel)
            block.setFrameShadow(QFrame.Raised)
            bl = QVBoxLayout(block)
            bl.setContentsMargins(6, 4, 6, 6)
            bl.setSpacing(2)
            head = QWidget(block)
            hf = Flow(head)
            hf.addWidget(QLabel(f"<b>{title}</b>", head))
            hf.addWidget(self._random_box(head, part, "Write nothing for this part: the server picks it again "
                                          "every time the NPC spawns. The picture shows an example."))
            bl.addWidget(head)
            grid = PictureGrid(cell, rows, block)
            grid.picked.connect(lambda value, p=part: self._grid_picked(p, value))
            self.grids[part] = grid
            bl.addWidget(grid, 1)
            blocks[part] = block
            self.face_frames[part] = block
        self.face_split.addWidget(blocks[npc.HEAD])
        self.eyes_nose = QWidget(page)          # side by side where they fit, else one over the other
        ph = SideBySide(self.eyes_nose)
        ph.addWidget(blocks[npc.EYES])
        ph.addWidget(blocks[npc.NOSE])
        self.face_split.addWidget(self.eyes_nose)
        self.face_split.addWidget(blocks[npc.MOUTH])
        for k, stretch in enumerate((HEAD_ROWS, STRIP_ROWS, MOUTH_ROWS)):
            self.face_split.setStretchFactor(k, stretch)
        self.face_grip = _Grip(self.face_parts)
        self.face_grip.setToolTip("Drag to make the face's pictures taller or shorter.")
        self.face_grip.dragged.connect(self._face_dragged)
        self.face_grip.let_go.connect(lambda: settings.save_value(K + "faceheight", self.face_split.height()))
        fp.addWidget(self.face_grip)
        self.face_height = int(settings.load_value(K + "faceheight", 0) or 0)   # 0: the rows the grids ask for
        self._fit_face()
        settings.restore_splitter(self.face_split, K + "facesplit")
        self.face_split.installEventFilter(self)
        self.face_split.splitterMoved.connect(lambda *_a: settings.keep_splitter(self.face_split, K + "facesplit"))
        lay.addWidget(page)

    def _fit_face(self):
        """The face's frames as tall as kept (or as their rows ask, at first), never less
        than they need: the bars share that height out, the grip changes it. A grid of a
        few cells asks only for the rows they fill, and the frames' height follows."""
        fs = self.face_split
        shown = [fs.widget(i) for i in range(fs.count())]
        width = fs.width()
        wish = [0 if w.isHidden() else self._frame_wish(w, width) for w in shown]
        seen = [h for h, w in zip(wish, shown) if not w.isHidden()]
        # a grid whose cells fill fewer rows than it would ask for (a Gear Knight's few body
        # styles): the frames' own wishes at this width, Qt's kept from before the grid changed
        short = any(g.rows_needed() < g.rows for g in self.grids.values() if g.isVisibleTo(fs))
        least = fs.minimumSizeHint().height()
        want = self.face_height or ((sum(seen) + fs.handleWidth() * max(0, len(seen) - 1)) if short
                                    else fs.sizeHint().height())
        h = max(least, want)
        if fs.height() != h or fs.minimumHeight() != h or fs.maximumHeight() != h:
            fs.setFixedHeight(h)

    @staticmethod
    def _frame_wish(w, width):
        """A frame's height as its parts ask now: its title at this width, its grid the rows
        its cells fill (Qt keeps a frame's own wish from before its grid changed); the eyes
        and nose, side by side or not, as their own layout asks."""
        lay = w.layout()
        if not isinstance(w, QFrame) or lay is None or width <= 0:
            return w.sizeHint().height()
        m = lay.contentsMargins()
        parts = widgets_in(lay)                 # no item wrapper left behind (core/roomy.py)
        parts = [p for p in parts if p is not None and not p.isHidden()]
        inner = width - m.left() - m.right()
        return (m.top() + m.bottom() + lay.spacing() * max(0, len(parts) - 1)
                + sum(p.heightForWidth(inner) if p.hasHeightForWidth() else p.sizeHint().height() for p in parts))

    def _face_dragged(self, dy):
        self.face_height = self.face_split.height() + dy      # never less than they need: _fit_face
        self._fit_face()

    def _swatch_row(self, lay, box, word=None):
        """A row of swatches that wraps, with a word before it when given."""
        row = QWidget(box)
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        if word:
            h.addWidget(QLabel(word, row))
        inner = QWidget(row)
        flow = Flow(inner, gap=3)
        h.addWidget(inner, 1)
        lay.addWidget(row)
        return inner, flow

    def _creature_colours(self, page, lay):
        """An Anekshay's colours (core.npcanekshay): its look - solid or see-through - its
        ClothingBase's colour sets by name, each a swatch, and the shade of the one
        picked, each a swatch of its set. Hidden for a race of character creation."""
        box = QWidget(page)
        self.creature_box = box
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        v.addWidget(QLabel("<b>Look</b>", box))
        self.look_box = QWidget(box)
        self.look_flow = Flow(self.look_box, gap=4)
        v.addWidget(self.look_box)
        head = QWidget(box)
        hf = Flow(head, gap=6)
        hf.addWidget(QLabel("<b>Colour</b>", head))
        self.template_said = QLabel("", head)
        hf.addWidget(self.template_said)
        v.addWidget(head)
        self.template_box, self.template_flow = self._swatch_row(v, box)
        self.cshade_box, self.cshade_flow = self._swatch_row(v, box, "Shade")
        self.look_group, self.template_group, self.cshade_group = QButtonGroup(self), QButtonGroup(self), \
            QButtonGroup(self)
        self.look_group.idClicked.connect(self._look_clicked)
        self.template_group.idClicked.connect(self._template_clicked)
        self.cshade_group.idClicked.connect(self._cshade_clicked)
        lay.addWidget(box)
        box.hide()

"""The AoE Hot Spots Generators page's form in three steps, built and tied together: the boxes, the
shape's rows, playing the drawing and the spot width followed (`FormSteps`, a part of
`PatternPage`), and the message box (`MessageBox`).

Moved out of `patterns.py` as it was; `patterns.py` imports every name again."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QRadioButton, QSizePolicy, QWidget)

from core.elidedlines import LinesLabel
from core.encounter import patterns as PT
from core.roomy import Flow, loose, narrow

from .aoecommon import (TIP_WIDTH, TIP_OVERLAP, TIP_STEP, TIP_LASTS, TIP_TURNED, TIP_TURN, COUNT_WORDS, COUNT_TIPS,
                        STEP_WORDS, LASTS_WORDS, BEHAVIOUR_WORDS, TIP_PLAY, BY_OVERLAP_WORDS, FEWEST_WORDS, TIP_SPACING,
                        STEP_HEADS, SPOT_FIT, SPOT_MINE, CHOICES, CHOICE_TIPS, FROM_LIST, MINE_DAMAGE, TIP_START,
                        TIP_STOP, TIP_RUNS, _note, _said, _spin)


class MessageBox(QPlainTextEdit):
    """The Message (ActivationTalk): one line of text shown whole - as wide as the form's column
    lets it be, wrapped onto as many lines as it needs, up to `MOST_LINES` and scrolling past
    them, with no least width of its own. A line break is never kept: Enter is ignored and a
    pasted one becomes a space. Answers `text()` and `setText()` as a QLineEdit does."""
    MOST_LINES = 6

    def __init__(self, text=""):
        super().__init__()
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.setTabChangesFocus(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setPlainText(text)
        self.textChanged.connect(self.fit)
        self.fit()

    def text(self):
        return self.toPlainText()

    def setText(self, text):
        self.setPlainText(str(text).replace("\n", " "))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            event.ignore()
            return
        super().keyPressEvent(event)

    def insertFromMimeData(self, source):
        self.insertPlainText(" ".join(source.text().splitlines()))

    def lines(self):
        """The lines the text is wrapped onto at the box's width now."""
        n, block = 0, self.document().begin()
        while block.isValid():
            n += max(block.layout().lineCount(), 1)
            block = block.next()
        return max(n, 1)

    def fit(self):
        shown = min(self.lines(), self.MOST_LINES)
        m = self.contentsMargins()
        h = (shown * self.fontMetrics().lineSpacing() + 2 * self.document().documentMargin()
             + m.top() + m.bottom() + 2)
        if self.height() != int(h) or self.minimumHeight() != int(h):
            self.setFixedHeight(int(h))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def sizeHint(self):
        return QSize(60, super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(40, self.height())


class FormSteps:
    # ---- the form ----------------------------------------------------------------
    def _form(self):
        """The form in three numbered steps:
        the damage and how it starts, what each spot is, the pattern; the name over them. Each
        step shows only the rows its way needs."""
        box = QWidget()
        form = self.form_layout = QFormLayout(box)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        d, h = PT.Spec(), PT.NewHotSpot()
        self.name = QLineEdit(d.name)
        self.name.setToolTip("The pattern's name: its weenies are named after it, and its signals begin with "
                             "it in CamelCase")
        form.addRow("Name", self.name)
        self.heads = []

        def head(i):
            lab = QLabel(f"<b>{STEP_HEADS[i]}</b>")
            form.addRow(lab)
            self.heads.append(lab)

        def row(label, w, rows=None):
            lab = QLabel(label)
            form.addRow(lab, w)
            if rows is not None:
                rows.append((lab, w))
            return lab

        def note_row(w, rows=None):
            """A note under its field, across the whole form: in the field column alone a wrapped
            line was laid out as if as narrow as it may be (`loose`), so it took several times its
            own height, blank above and below. Across the form it is exactly as tall as its text."""
            form.addRow(w)
            if rows is not None:
                rows.append((None, w))

        self.graphic_rows, self.mine_rows = [], []
        self._build_damage_step(head, row, note_row, h)

        self._build_spot_step(box, form, head, row, note_row)

        self._build_pattern_step(form, head, note_row, d, h)

        self._connect_form()
        return box

    def _build_damage_step(self, head, row, note_row, h):
        """Step 1, damage and how it starts: the damage, the message, how it starts and how it runs."""
        # ---- 1. damage and how it starts ---------------------------------------------------
        head(0)
        self.damage_type = narrow(QComboBox())
        for words, key in PT.DAMAGE_TYPES:
            self.damage_type.addItem(words, key)
        self.damage_type.setCurrentIndex(self.damage_type.findData(h.damage_type))
        self.damage_type.setToolTip("DamageType (int 45)")
        self.damage = _spin(-100000, 100000, h.damage, tip="Damage (int 44): the most one tick does")
        self.spread = _spin(0, 100, int(round(h.variance * 100)),
                            tip="How much less than the most a tick may do: at 50% each tick does a random amount "
                                "from half the most up to all of it. DamageVariance (float 22)")
        self.spread.setSuffix("%")
        self.spread_line = _note()
        self.seconds = _spin(1.0, 600.0, h.seconds, 0.5, 1,
                             "HotspotCycleTime (float 105): seconds between ticks; the server raises a cycle time under 1 to 1 (a variance, not written here, could still shorten one wait). The first tick "
                             "comes one tick after someone steps on it.")
        self.message = MessageBox(h.message)
        self.message.setToolTip("ActivationTalk (string 17): said to a player it hurts; %i is replaced "
                                "by the damage dealt")
        self.monsters = QCheckBox("Hurts monsters too")
        self.monsters.setToolTip("AffectsAis (bool 57)")
        self.new_rows = []
        for label, w in (("Damage type", self.damage_type), ("Most damage a tick", self.damage),
                         ("Damage varies by", self.spread), (None, self.spread_line),
                         ("Seconds a tick", self.seconds), ("Message", self.message),
                         ("", self.monsters)):
            if label is None:
                note_row(w, self.new_rows)
            else:
                row(label, w, self.new_rows)
        self.mine_damage = _note()
        _said(self.mine_damage, MINE_DAMAGE)
        note_row(self.mine_damage, self.mine_rows)
        # how it starts, in step 1; the greyed Play button's hover still says where
        self.start = narrow(QComboBox())
        for key in (PT.SIGNAL, PT.APPEARS):
            self.start.addItem(PT.STARTS[key], key)
        self.start.setToolTip(TIP_START)
        row("How it starts", self.start)
        self.signal = QLineEdit("")
        self.signal.setPlaceholderText("StartFireRings")
        self.signal.setToolTip("The signal that starts it: CamelCase, no spaces. The building block hears it within "
                               f"{PT.START_HEARING} m.")
        self.signal_label = row("Signal", self.signal)
        # the stop signal, beside the start
        self.stop_line = loose(QLabel(""))    # a long name is one word: it must not widen the form
        self.stop_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.stop_line.setToolTip(TIP_STOP)
        row("Stop signal", self.stop_line)
        # how it runs
        self.runs = narrow(QComboBox())
        for key in (PT.ONCE, PT.AGAIN):
            self.runs.addItem(PT.RUNS[key], key)
        self.runs.setToolTip(TIP_RUNS)
        row("How it runs", self.runs)
        self.runs_line = _note()
        note_row(self.runs_line)

    def _build_spot_step(self, box, form, head, row, note_row):
        """Step 2, what each spot is: the two ways, the graphic or the weenie, and the line under them."""
        # ---- 2. what each spot is -------------------------------------------------------
        head(1)
        # each way, and the line under them, a row of the form's own: a row's height is its own
        # widget's, at the font the system draws (they had shared one holder whose height was not
        # theirs: squashed on top of one another on Windows, words 1.8 times as wide)
        self.choice = {}
        self.choice_group = QButtonGroup(box)
        for key in (SPOT_FIT, SPOT_MINE):
            b = QRadioButton(CHOICES[key])
            b.setToolTip(CHOICE_TIPS[key])
            self.choice[key] = b
            self.choice_group.addButton(b)
            form.addRow(b)
        self.choice[SPOT_FIT].setChecked(True)
        self.graphic_line = _note("None")
        self.graphic_line.setToolTip("Setup: the number of the picture's parts in the client's dat "
                                     "(a model is a Setup, 0x02 in its top byte)")
        g = QWidget()
        gf = Flow(g)
        self.graphic_choose = QPushButton("Choose…")
        self.graphic_choose.setToolTip("Pick a weenie of the project or of Base ACE: what players see on each spot")
        self.graphic_choose.clicked.connect(lambda _=False: self.choose_graphic())
        gf.addWidget(self.graphic_choose)
        self.from_list = QPushButton(FROM_LIST)
        self.from_list.setToolTip("Show the Graphics tab: every Setup of the portal dat that can touch, by size, "
                                  "with the 3D view of the one selected")
        self.from_list.clicked.connect(lambda _=False: self.show_list())
        gf.addWidget(self.from_list)
        self.graphic_none = QPushButton("None")
        self.graphic_none.clicked.connect(lambda _=False: self.set_graphic(None))
        gf.addWidget(self.graphic_none)
        g.setToolTip("What players see on each spot")
        row("The graphic", g, self.graphic_rows)
        note_row(self.graphic_line, self.graphic_rows)      # a long Setup name wraps across the form
        self.hot_line = loose(QLabel(""))
        self.hot_line.setWordWrap(True)
        self.hot_choose = QPushButton("Choose…")
        self.hot_choose.setToolTip("Pick a weenie of the project or of Base ACE that already hurts (a hot spot): it "
                                   "is used as it is, with its own damage")
        self.hot_choose.clicked.connect(lambda _=False: self.choose_hot())
        self.hot_row = QWidget()
        hf = Flow(self.hot_row)
        hf.addWidget(self.hot_choose)
        hf.addWidget(self.hot_line)
        row("The weenie", self.hot_row, self.mine_rows)
        # one plain line, read only, in place of the step "Its two sizes": what each spot is, how wide the picture and the part that hurts are, how close
        # the fit is; a row of its own, three lines at most by the font's own measure, the whole on hover
        self.hurts_line = LinesLabel("", 3)
        form.addRow(self.hurts_line)

    def _build_pattern_step(self, form, head, note_row, d, h):
        """Step 3, the pattern: its shape, sizes, spacing and timing."""
        # ---- 3. the pattern -------------------------------------------------------------
        head(2)
        self.shape = narrow(QComboBox())
        for key in PT.SHAPES:
            self.shape.addItem(PT.SHAPE_WORDS[key], key)
        self.shape.setToolTip("Rings or squares growing outward; a cross (2 arms make a line) growing along its "
                              "arms; or a windmill whose blades turn in steps, leaving gaps between them")
        form.addRow("Shape", self.shape)
        self.rings = _spin(1, PT.MOST_RINGS, d.rings, tip=COUNT_TIPS[PT.RING])
        self.rings_label = QLabel(COUNT_WORDS[PT.RING])
        form.addRow(self.rings_label, self.rings)
        self.arms = _spin(2, PT.MOST_ARMS, d.arms, tip="How many arms, evenly round: 2 is a line through the "
                                                         "middle, 4 a cross")
        self.arms_label = QLabel("Arms")
        form.addRow(self.arms_label, self.arms)
        self.blades = _spin(1, PT.MOST_ARMS, d.blades, tip="How many blades, evenly round, with open gaps "
                                                             "between them")
        self.blades_label = QLabel("Blades")
        form.addRow(self.blades_label, self.blades)
        self.turn = _spin(0.5, 3600.0, d.turn, 1.0, 1, TIP_TURN)
        self.turn_label = QLabel("Seconds a turn")
        form.addRow(self.turn_label, self.turn)
        self.direction = narrow(QComboBox())
        for key in (PT.CLOCKWISE, PT.ANTICLOCKWISE):
            self.direction.addItem(PT.DIRECTIONS[key], key)
        self.direction.setToolTip("The way the blades turn, as seen from above with north up")
        self.direction_label = QLabel("Turns")
        form.addRow(self.direction_label, self.direction)
        self.turn_line = _note()
        note_row(self.turn_line)
        self.turned = _spin(0.0, 359.9, d.turned, 15.0, 1, TIP_TURNED)
        self.turned.setSuffix("°")
        form.addRow("Turned by", self.turned)
        self.windmill_rows = [(self.blades_label, self.blades), (self.turn_label, self.turn),
                              (self.direction_label, self.direction), (None, self.turn_line)]
        self.spot_width = _spin(0.1, 50.0, PT.default_width(h), 0.5, 2, TIP_WIDTH)
        self.width_auto = self.spot_width.value()     # what the hot spot's shape last set it to
        form.addRow("Spot width (m)", self.spot_width)
        self.width_from = _note()
        note_row(self.width_from)
        self.spacing_kind = narrow(QComboBox())
        self.spacing_kind.addItem(BY_OVERLAP_WORDS, PT.BY_OVERLAP)
        self.spacing_kind.addItem(FEWEST_WORDS, PT.FEWEST)
        self.spacing_kind.setToolTip(TIP_SPACING)
        form.addRow("Spacing", self.spacing_kind)
        self.overlap = _spin(0, 90, int(round(d.overlap * 100)), tip=TIP_OVERLAP)
        self.overlap.setSuffix("%")
        form.addRow("Overlap", self.overlap)
        self.spacing_line = _note()
        note_row(self.spacing_line)
        self.centre = QCheckBox("A spot in the middle too")
        self.centre.setToolTip("It appears with the first ring")
        form.addRow("", self.centre)
        self.step = _spin(0.0, 600.0, d.step, 0.5, 1, TIP_STEP.format(one="ring"))
        self.step_label = QLabel(STEP_WORDS[PT.RING])
        form.addRow(self.step_label, self.step)
        self.lasts = _spin(0.1, 3600.0, PT.tied_lasts(d.rings, d.step), 1.0, 1, TIP_LASTS.format(one="ring"))
        self.lasts_label = QLabel(LASTS_WORDS[PT.RING])
        form.addRow(self.lasts_label, self.lasts)
        self.behaviour = narrow(QComboBox())
        for key in (PT.STAY, PT.ONE):
            self.behaviour.addItem(PT.BEHAVIOURS[key], key)
        self.behaviour.setToolTip("Rings stay: each lasts to the end. One ring at a time: each goes as the "
                                  "next appears.")
        self.behaviour_label = QLabel(BEHAVIOUR_WORDS[PT.RING][0])
        form.addRow(self.behaviour_label, self.behaviour)

    def _connect_form(self):
        """Every box of the form tied to the drawing, and the ties between them."""
        for w in (self.name, self.message, self.signal):
            w.textChanged.connect(lambda *_: self.changed())
        for w in (self.rings, self.spot_width, self.overlap, self.step, self.lasts, self.damage, self.spread,
                  self.seconds, self.arms, self.blades, self.turn, self.turned):
            w.valueChanged.connect(lambda *_: self.changed())
        self.step.valueChanged.connect(lambda *_: self._tie("step"))
        self.rings.valueChanged.connect(lambda *_: self._tie("rings"))
        self.lasts.valueChanged.connect(lambda *_: self._tie("lasts"))
        for w in (self.shape, self.behaviour, self.damage_type, self.start, self.direction, self.spacing_kind,
                  self.runs):
            w.currentIndexChanged.connect(lambda *_: self.changed())
        for w in (self.centre, self.monsters):
            w.toggled.connect(lambda *_: self.changed())
        for key, b in self.choice.items():
            b.toggled.connect(lambda on, key=key: self._mode_changed(key) if on else None)

    def mode(self):
        """What each spot is: SPOT_FIT or SPOT_MINE (step 2's two ways)."""
        return SPOT_MINE if self.choice[SPOT_MINE].isChecked() else SPOT_FIT

    def set_mode(self, key):
        self.choice[key].setChecked(True)

    def _mode_changed(self, key):
        """The other way in step 2: everything is worked out again (the spot width follows the
        shape that hurts now, in `refresh`)."""
        if not self._filling:
            self.changed()

    def show_list(self):
        """"Choose from the list…": the Graphics tab shown, and read if it is not yet."""
        shown = self.tabs.currentWidget() is self.touch_page
        self.tabs.setCurrentWidget(self.touch_page)
        if not self._touch_started:
            self.load_touch()
        if shown:           # already there: say so and put the keyboard on it, so the press is seen to do something
            self.touch_status.setText("The Graphics list is already shown: pick a row, then Use this graphic. "
                                      + (self.touch_said or ""))
            self.touch_search.setFocus()

    def start_missing(self):
        """From a signal, with no signal's name written: nothing starts the pattern yet."""
        return self.start.currentData() == PT.SIGNAL and not self.signal.text().strip()

    def why_not_playing(self):
        """Why the drawing cannot be played, in words (the play button's hover), the first that
        applies; "" when it can: nothing starts it yet, then nothing to play."""
        if self.start_missing():
            return PT.NO_SIGNAL
        if self.drawing.can_play():
            return ""
        spec = self.spec()
        if spec.shape == PT.WINDMILL:
            return "Nothing to play: the windmill has only one position, so it does not turn."
        if float(spec.step) < 0:
            return "Nothing to play: the seconds between are below 0."
        if float(spec.lasts) <= 0:
            return "Nothing to play: give how long it lasts."
        return "Nothing to play: the pattern has no spots yet."

    def toggle_play(self):
        if self.why_not_playing():
            return
        self.drawing.set_playing(not self.drawing.playing)

    def timed(self, spec):
        """Whether the pattern's times can be played: the seconds between are not below 0 and it
        lasts. Its other problems (the signal, the hot spot, the name; or one that ends before
        its last ring, which the drawing shows as it would run) do not stop the drawing."""
        return float(spec.step) >= 0 and float(spec.lasts) > 0

    def _play_moved(self):
        can = not self.why_not_playing()
        self.play_button.setText("Pause" if self.drawing.playing and can else "Play")
        self.play_button.setEnabled(can)
        self.play_button.setToolTip(TIP_PLAY if can else self.why_not_playing())
        self.play_line.setText(self.drawing.readout())

    def _tie(self, which):
        """Seconds between and Lasts kept tied: the
        count or the seconds between changed set Lasts, Lasts changed sets the seconds
        between. The box typed in is never set, and setting the other runs no tie back."""
        if self._tying or self._filling or self.shape.currentData() == PT.WINDMILL:
            return
        self._tying = True
        try:
            if which == "lasts":
                self.step.setValue(PT.tied_step(self.rings.value(), self.lasts.value()))
            else:
                self.lasts.setValue(PT.tied_lasts(self.rings.value(), self.step.value()))
        finally:
            self._tying = False

    def follow_width(self):
        """The spot width set from the shape that hurts (`hurting_setup`), done in `refresh` each
        time that Setup changes, so a width typed in the box stands until it changes."""
        setup = self.hurting_setup()
        width = PT.default_width(PT.PickedWeenie(0, setup=setup), self.touch_sizes()) if setup else None
        if width is not None:
            self.width_auto = width
            was, self._filling = self._filling, True
            self.spot_width.setValue(width)
            self._filling = was

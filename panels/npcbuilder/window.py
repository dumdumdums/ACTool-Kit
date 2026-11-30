"""The NPC Builder's window built: its two columns, the Who box over the 3D view, the
body strip, the Clothes and SQL tabs, the tab changed, and File's and Edit's rows.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFormLayout, QFrame, QLabel, QLineEdit, QPushButton,
                               QSizePolicy, QSpinBox, QVBoxLayout, QWidget)
from core.fileact import FileRow, changed
from core import npc, settings
from core.look3d import LookView
from core.roomy import Beside, Flow, Pages, loose
from core.sqledit import SqlEditor
from .views import VIEW_LEAST
from .clothes import ClothesPage
from .common import (K, GIVE_NAME, SQL_HINT, SQL_ON, SQL_NOT_READ, FROM_PICKS, SQL_TAB, SAVE_NPC, SAVE_NEW,
                     PUT_NPC, CLOTHES_TAB, RANDOM, _DownOnly, _Panes)


class Window:
    """The window built, and File's rows."""

    # ---- the window --------------------------------------------------------------
    def _build_ui(self):
        """The 3D view on the left with Who over it; on the right the body strip - race and
        male or female, which everything else follows - over the tabs: Look, Clothes, Actions,
        Save, Many and Advanced. On a window too narrow for both, the view goes on top."""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.status = loose(QLabel(""))
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        lay.addWidget(self.status)
        # an NPC made for the Quest builder's quest (`new_npc_for`): said, with a way back without one
        self.for_quest_row = QWidget(self)
        self.for_quest_line = loose(QLabel("", self.for_quest_row))
        self.for_quest_line.setWordWrap(True)
        self.for_quest_line.setStyleSheet("font-weight: bold;")
        self.for_quest_cancel = QPushButton("Cancel: back to the Quest builder", self.for_quest_row)
        self.for_quest_cancel.setToolTip("Go back to the Quest builder without an NPC: its quest is as you left "
                                         "it. This NPC stays here, not saved.")
        self.for_quest_cancel.clicked.connect(lambda _c=False: self.cancel_for_quest())
        Beside(self.for_quest_row, self.for_quest_line, self.for_quest_cancel)   # across the panel, the button at its end
        self.for_quest_row.hide()
        lay.addWidget(self.for_quest_row)
        split = _Panes(self, K + "split")
        lay.addWidget(split, 1)
        left = QWidget(split)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self._who_box(left, ll)
        self._views_row(left, ll)           # Model / Texture, Head close up, Dressed (views.py)
        self.view = LookView(self.places, parent=left) if self.places is not None else QLabel("No 3D view", left)
        if isinstance(self.view, LookView):
            self.view.least = VIEW_LEAST    # the row over it takes the rest of the height it had (views.py)
        ll.addWidget(self.view, 1)
        self._texture_pane(left, ll)        # in the view's place while Texture is picked (views.py)
        self.spawn = loose(QLabel("", left))
        self.spawn.setWordWrap(True)
        ll.addWidget(self.spawn)
        self.warn = loose(QLabel("", left))
        self.warn.setWordWrap(True)
        ll.addWidget(self.warn)
        self._roll_block(left, ll)          # Roll: its ticks, Randomise and Undo roll (roll.py)
        right = QWidget(split)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self._edit_banner(right, rl)    # while an NPC is open for editing (npcaction.py)
        self._body_strip(right, rl)
        self.tabs = Pages(right)
        rl.addWidget(self.tabs, 1)
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        self.panes = split          # not `split`: that name is the colour bands' (colours.py)
        self.randoms = {}
        self._look_tab()
        self._clothes_tab()
        self._action_tab()
        self._save_tab()
        self._many_tab()
        self._advanced_tab()
        split.setSizes([450, 550])      # the steps a little wider than the view, until he moves the bar
        settings.restore_splitter(split, K + "split")
        split.side = split.sizes()

    def _who_box(self, parent, lay):
        """Who, over the 3D view: folded, one line - the name and the WCID - and "Details"; open, the
        class name, WCID, level, the stock NPC the stats are copied from, the creature
        type it gets, and the three ticks. Folded by default, so the view keeps its height."""
        box = QFrame(parent)
        box.setFrameShape(QFrame.StyledPanel)
        self.who_page = box
        v = QVBoxLayout(box)
        v.setContentsMargins(6, 4, 6, 4)
        v.setSpacing(4)
        top = QWidget(box)
        tf = Flow(top, gap=6)
        tf.addWidget(QLabel("<b>Name</b>", top))
        self.name = QLineEdit(settings.load_value(K + "name", "") or "", top)
        self.name.setPlaceholderText("What players see, e.g. Ilsa the Weaver")
        self.name.textChanged.connect(self._name_changed)
        tf.add_filling(self.name)             # the row's free width is the Name box's (mockup 3)
        self.wcid_short = QLabel("", top)
        tf.addWidget(self.wcid_short)
        self.details_btn = QPushButton("Details", top)
        self.details_btn.setCheckable(True)
        self.details_btn.setToolTip("Show or hide the class name, level, stats and the rest.")
        tf.addWidget(self.details_btn)
        v.addWidget(top)
        details = QWidget(box)
        self.who_details = details
        dl = QVBoxLayout(details)
        dl.setContentsMargins(0, 0, 0, 0)
        holder = QWidget(details)
        form = QFormLayout(holder)
        form.setContentsMargins(0, 0, 0, 0)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.class_name = QLineEdit(holder)
        self.class_name.setToolTip("class_Name: the WCID, a dash and the name in CamelCase, with no "
                                   "spaces or underscores. Made from the name unless typed here.")
        self.class_name.textEdited.connect(self._class_edited)
        form.addRow("Class name", self.class_name)
        self.wcid = loose(QLabel("", holder))
        self.wcid.setWordWrap(True)
        form.addRow("WCID", self.wcid)
        self.level = QSpinBox(holder)
        self.level.setRange(1, 999)
        self.level.setValue(int(settings.load_value(K + "level", 10) or 10))
        self.level.valueChanged.connect(self._level_changed)
        form.addRow("Level", self.level)
        self.ctype = loose(QLabel("", holder))
        self.ctype.setWordWrap(True)
        form.addRow("Creature type", self.ctype)
        dl.addWidget(holder)
        self.attackable = QCheckBox("Can be attacked", details)
        self.attackable.setToolTip("Off for an NPC: written Attackable False, since the server takes an "
                                   "NPC with nothing written as one that can be attacked.")
        self.talk = QCheckBox("Can be talked to", details)
        self.talk.setChecked(True)
        self.talk.setToolTip("Players can use it: ItemUseable Remote (int 16 = 32), as nearly every stock NPC "
                             "has.")
        self.give = QCheckBox("Accepts items", details)
        self.give.setToolTip("Players can hand it items: AllowGive (bool 8). What it does with them is a "
                             "later stage.")
        ticks = QWidget(details)
        tk = Flow(ticks)
        for b in (self.attackable, self.talk, self.give):
            b.setParent(ticks)
            b.toggled.connect(self._changed)
            tk.addWidget(b)
        dl.addWidget(ticks)
        self.who_scroll = _DownOnly(box)
        self.who_scroll.setWidget(details)
        v.addWidget(self.who_scroll)
        lay.addWidget(box)
        opened = bool(settings.load_value(K + "who_open", False))
        self.who_scroll.setVisible(opened)
        self.details_btn.setChecked(opened)
        self.details_btn.toggled.connect(self._details_toggled)

    def _details_toggled(self, on):
        settings.save_value(K + "who_open", bool(on))
        self.who_scroll.setVisible(on)

    def _body_strip(self, parent, lay):
        """Race and male or female: always shown over the tabs, since every tab follows
        them. The size, the stats and the race's bodies are the Look tab's first step."""
        box = QWidget(parent)
        self.body_page = box
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 4)
        v.setSpacing(4)
        self.race_box = QWidget(box)
        self.race_flow = Flow(self.race_box, gap=4)
        self.race_group = QButtonGroup(self)
        self.race_group.idClicked.connect(self._race_clicked)
        self.race_scroll = _DownOnly(box)      # square buttons: the strip scrolls down where the window is short
        self.race_scroll.setWidget(self.race_box)
        v.addWidget(self.race_scroll)
        row = QWidget(box)                    # male or female, on one row that wraps
        f = Flow(row, gap=4)
        self.sex_box, self.sex_flow = row, f
        self.sex_group = QButtonGroup(self)
        self.sex_group.idClicked.connect(self._sex_clicked)
        v.addWidget(row)
        line = QFrame(box)
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        v.addWidget(line)
        lay.addWidget(box)

    def _random_box(self, parent, part, tip):
        rnd = QCheckBox(RANDOM, parent)
        rnd.setToolTip(tip)
        rnd.toggled.connect(lambda on, p=part: self._random_toggled(p, on))
        self.randoms[part] = rnd
        return rnd

    def _clothes_tab(self):
        """What it wears: the Clothes tab (clothes.py)."""
        self.clothes = ClothesPage(self.stock_weenie)
        self.clothes.changed.connect(self._clothes_changed)
        self.clothes.guard = self.clothes_guard                  # GK1: asks when a split would be hidden
        self.clothes.previewed.connect(self._refresh_all)       # a preview is drawn, nothing else changes
        self.tabs.currentChanged.connect(self._tab_changed)
        self.clothes_page = self.clothes
        self.tabs.addTab(self.clothes, CLOTHES_TAB)

    def _clothes_changed(self):
        self._refresh_all()

    def _tab_changed(self, _i):
        """A preview is of the Clothes tab: leaving it puts the body back as it is worn."""
        if self.tabs.currentWidget() is not self.clothes_page:
            self.clothes.clear_preview()
        self.many_tab_changed()
        changed(self.services, "npcs")

    def file_rows(self):
        """File's rows for the tab shown (core/filemenu.py). New NPC (Ctrl+N) on every tab; on Actions, Open an NPC… (Ctrl+O), Copy what an
        NPC does… and Quest from a template…, and after the saves Save as template…; on Advanced, Open a weenie… (Ctrl+O). Look, Clothes, SQL and Actions: Save NPC (Ctrl+S), Save as a new NPC (Ctrl+Shift+S)
        and Put NPC on server, and on Look after them Save picture as PNG… (views.py) - on
        Actions, while an NPC is open for editing, Save what it does (Ctrl+S) alone. Many: Save all N NPCs (Ctrl+S) and Put NPC on server, the batch's
        look file. Advanced: Save its emotes (Ctrl+S)."""
        page = self.tabs.currentWidget()
        new = [(self.new_npc_btn, "new")]
        if page is self.adv_page:
            return new + [(self.adv_open_btn, "open"), (self.adv_save_btn, "save")]
        if page is self.action_page:
            new += [(self.open_npc_btn, "open"), self.copy_npc_btn, self.template_use_btn]
        if page is self.many_page:
            return new + [(self.many_save_btn, "save"), None, self.put_btn]
        if page is self.action_page and self.editing is not None:
            return new + [(self.save_action_btn, "save"), self.template_save_btn]
        for b in (self.again_btn, self.save_btn):
            if not b.isEnabled():
                b.setToolTip(self._why_not_saved())
        rows = new + [(self.again_btn, "save"), (self.save_btn, "save_as"), None, self.put_btn]
        if page is self.action_page:          # the quest on the tab kept as a template (npcactiontemplates.py)
            rows += [None, self.template_save_btn]
        if page is self.look_page:          # the view's picture: the Look tab's alone (views.py)
            rows += [None, self.png_row()]
        return rows

    def edit_rows(self):
        """Edit's rows for the tab shown: Advanced, its Undo (Ctrl+Z); every
        other tab, Undo roll (Ctrl+Z), the roll being beside every tab."""
        if self.tabs.currentWidget() is self.adv_page:
            return [(self.adv_undo_btn, "undo")]
        return [(self.undo_roll_btn, "undo")]

    def _why_not_saved(self):
        """Why Save NPC and Save as a new NPC are greyed, in words."""
        if self.editing is not None:
            return f"Greyed while editing what {self.editing.label} does: File \u25b8 Save what it does, on the Actions tab"
        if self.face is None or self.cat is None:
            return "Pick a race and a face first"
        if self.sql_edit.broken is not None:
            return "Greyed while the SQL tab's text does not read as a weenie: fix it there, or press " \
                   f"\"{FROM_PICKS}\""
        _p, _f, why = npc.where_to(self.projects)
        if why:
            return why
        return "Give the NPC a name first (the Name box)"

    def _save_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        row = QWidget(page)
        f = Flow(row)
        # Save NPC, Save as a new NPC and Put NPC on server are rows of File
        self.again_btn = FileRow(SAVE_NPC, page, self.save_again,
                                 tip="Write the NPC again into the file it was saved to, under the same WCID. "
                                 f"Before it has been saved, the same as \"{SAVE_NEW}\".")
        self.save_btn = FileRow(SAVE_NEW, page, self.save,
                                tip="Write it into the current project's NPCs folder under its next free WCID, "
                                "as another NPC. Never over a file.")
        self.open_btn = QPushButton("Open in the Weenie panel", row)
        self.open_btn.clicked.connect(self.open_saved)
        self.open_btn.setEnabled(False)
        f.addWidget(self.open_btn)
        self.put_btn = FileRow(PUT_NPC, page, self.put_on_server, enabled=False)
        v.addWidget(row)
        self.give_name = loose(QLabel(GIVE_NAME))      # shown only while the Name box is empty (_refresh_save)
        self.give_name.setWordWrap(True)
        v.addWidget(self.give_name)
        self.saved = loose(QLabel(""))
        self.saved.setWordWrap(True)
        v.addWidget(self.saved)
        self.look_line = loose(QLabel("", page))
        self.look_line.setWordWrap(True)
        v.addWidget(self.look_line)
        self.look_line.hide()
        v.addWidget(QLabel("What it writes:", page))
        # typed into: read back into the picks where they hold it, the rest kept (core/npcsql.py)
        self.sql_edit = SqlEditor(self._sql_weenie, self._sql_write, self.sql_typed, self._sql_unread,
                                  hint=SQL_HINT, on_weenie=SQL_ON, from_label=FROM_PICKS,
                                  rewrite=self.sql_from_picks, parent=page, not_read=SQL_NOT_READ,
                                  compact=True)    # its line one line, the whole in its tooltip: no width of its own
        self.sql_edit.rebuild.setToolTip("Throw away what was typed here, and what is kept as typed, and write "
                                         "the SQL again from the other tabs")
        self.sql = self.sql_edit.editor
        self.sql.setMinimumHeight(120)
        self.typed_line = loose(QLabel("", page))       # what is kept as typed, and what typing could not change
        self.typed_line.setWordWrap(True)
        v.addWidget(self.typed_line)
        self.typed_line.hide()
        v.addWidget(self.sql_edit, 1)
        self._action_save_parts(v, page)
        self.save_page = page
        self.tabs.addTab(page, SQL_TAB)

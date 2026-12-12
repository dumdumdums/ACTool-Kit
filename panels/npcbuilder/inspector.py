"""The right pane's part of a new NPC's tab and of a saved NPC's tab: the NPC Inspector. The 3D view, its lines and
Roll are laid out here alone (the whole panel's column of them went with it, step 14).

Top to bottom: the heading "Preview" with "Head close up" at its right; the 3D view; one line
with its size words ("Aluvian male, about 1.8 m tall") and, at its right, a worded link "About
this look" (he asked what an unlabelled "i" did); two folded rows, "Roll a
random look" and "Saved looks"; and the button "Edit in NPC Builder" (not on a new NPC's own tab, which is the builder already:).

* **About this look**: its tip, and a click that keeps them shown under the view until it is
  clicked again, hold the lines that sat under the view ("Same face every time it spawns...",
  "Held, not drawn here..."). A real warning (`npc.warnings`: something wrong, not information)
  is shown by itself, unasked, with the held line that goes in the same label.
* **A right click on the 3D view** (or on the texture shown in its place) gives "Model" and
  "Texture", "Dressed" and "Clothing mod", ticked rows. The panel's own boxes and buttons for them
  are made as always (`views.py`, `core.look3d`) and kept out of sight, so each keeps working and
  keeps its state: the rows only drive them.
* **Roll a random look** and **Saved looks** are folded rows (`FoldRow`), each opened and
  folded by a click, folded at first, their state kept for the tab (not between runs). Folded,
  Roll says what it does in a line, and Saved looks shows the look picked; opened, Roll has its
  ticks, Randomise and Undo roll, and Saved looks the drop-down and "Save look...". The lines
  of what a roll or a saved look did stay under their rows, folded or not. The view has the
  stretch, so when a row opens it gives up the room; nothing here is wider than the pane (the
  ticks and buttons wrap).
* **Edit in NPC Builder** and Edit's "Edit NPC" (under the small heading "NPC Builder") do the
  same: `edit_npc`, which shows this NPC's Look heading on its tab, the tab staying where it is.
  What that is lives in `_show_look`, one small method a tab may repoint. A saved NPC whose look cannot be read back has no Look heading: both are greyed,
  saying why. On a tab that is not an NPC's the row is not offered at all.

This is a mixin of the two tabs, before `NpcBuilder`, which builds the widgets it moves.
"""
from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QActionGroup, QColor, QFont, QPainter, QPalette
from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QMenu, QPushButton, QToolButton, QVBoxLayout,
                               QWidget)

from core import theme
from core import places as P
from core.fileact import FileRow
from core.look3d import LookView
from core.roomy import Flow, loose

from .views import MODEL, TEXTURE, VIEW_LEAST

PREVIEW = "Preview"
ABOUT = "About this look"
ABOUT_TIP = "Show or keep shown the lines about this look: what is left to chance when it spawns, and what is held"
ABOUT_NONE = "Nothing more to say about this look."
ROLL_TITLE = "Roll a random look"
ROLL_FOLDED = ("Picks a new face, hair and colours at random, for the parts you tick. Undo roll puts the last look "
               "back.")
ROLL_OPEN = "Tick the parts to change, then Randomise. Undo roll puts the last look back."
LOOKS_TITLE = "Saved looks"
EDIT_WORDS = "Edit in NPC Builder"
EDIT_TIP = "Show this NPC's Look heading, to change its race, face, colours and clothes there"
EDIT_ROW = "Edit NPC"
EDIT_HEADING = "NPC Builder"
EDIT_NO_LOOK = "This NPC's look does not read back into the NPC Builder, so it has no Look heading: {why}"
UNDO_ROLL = "Undo roll"
UNDO_ROLL_TIP = "Put back what was there before the last roll or saved look: Edit ▸ Undo, while that is the last step"
VIEW_MENU_TIP = "Right click the 3D view: Model or Texture, Dressed and Clothing mod"


class _Muted(QLabel):
    """A line in the palette's dimmed grey (`theme.secondary_colour`), which follows a theme change."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        self._grey()

    def _grey(self):
        pal = self.palette()
        grey = theme.secondary_colour(pal)
        if pal.color(QPalette.WindowText) != grey:
            pal.setColor(QPalette.WindowText, grey)
            self.setPalette(pal)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.PaletteChange:
            self._grey()


class FoldHead(QAbstractButton):
    """A row's heading: its title bold at the left, what it holds folded (a summary) and an arrow
    at the right, a line over it. A click opens or folds it."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.title, self.summary = title, ""
        self.setText(title)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.toggled.connect(lambda _on: self.update())

    def set_summary(self, words):
        self.summary = words
        self.update()

    def _bold(self):
        f = QFont(self.font())
        f.setBold(True)
        return f

    def sizeHint(self):
        from PySide6.QtGui import QFontMetrics
        h = QFontMetrics(self._bold()).height() + 14
        return QSize(QFontMetrics(self._bold()).horizontalAdvance(self.title) + 40, h)

    def minimumSizeHint(self):
        return QSize(self.sizeHint().height() * 2, self.sizeHint().height())

    def paintEvent(self, _e):
        p = QPainter(self)
        pal = self.palette()
        p.setPen(pal.color(QPalette.Mid))
        p.drawLine(0, 0, self.width(), 0)
        grey = theme.secondary_colour(pal)
        arrow = "▾" if self.isChecked() else "▸"
        p.setFont(self.font())
        aw = p.fontMetrics().horizontalAdvance(arrow)
        p.setPen(grey)
        p.drawText(self.width() - aw - 2, 0, aw + 2, self.height(), Qt.AlignVCenter | Qt.AlignRight, arrow)
        right = self.width() - aw - 10
        p.setFont(self._bold())
        tw = p.fontMetrics().horizontalAdvance(self.title)
        p.setPen(pal.color(QPalette.WindowText))
        p.drawText(2, 0, min(tw + 2, max(right, 0)), self.height(), Qt.AlignVCenter | Qt.AlignLeft, self.title)
        if self.summary and not self.isChecked():
            p.setFont(self.font())
            room = right - tw - 14
            if room > 12:
                words = p.fontMetrics().elidedText(self.summary, Qt.ElideRight, room)
                p.setPen(grey)
                p.drawText(tw + 12, 0, room, self.height(), Qt.AlignVCenter | Qt.AlignRight, words)
        if self.hasFocus():
            p.setPen(QColor(grey))
            p.drawRect(0, 1, self.width() - 1, self.height() - 2)
        p.end()


class FoldRow(QWidget):
    """A folded row: its heading, a line shown while folded, and while open another line and its
    body. Folded at first."""
    toggled = Signal(bool)

    def __init__(self, title, folded_line="", open_line="", parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        self.head = FoldHead(title, self)
        v.addWidget(self.head)
        self.folded_line = _Muted(folded_line, self)
        self.open_line = _Muted(open_line, self)
        for w in (self.folded_line, self.open_line):
            w.setVisible(False)
            v.addWidget(w)
        self.body = QWidget(self)
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 0, 0)
        self.body_lay.setSpacing(4)
        v.addWidget(self.body)
        self.head.toggled.connect(self._shown)
        self._shown(False)

    def _shown(self, on):
        self.folded_line.setVisible(not on and bool(self.folded_line.text()))
        self.open_line.setVisible(on and bool(self.open_line.text()))
        self.body.setVisible(on)
        self.toggled.emit(on)

    def is_open(self):
        return self.head.isChecked()

    def set_open(self, on):
        self.head.setChecked(bool(on))


class SideBlock:
    """Mixed into `NpcTab` and `SavedNpc`, before `NpcBuilder`."""
    about_open = False
    edit_button = True      # "Edit in NPC Builder" on the pane; a tab that is the builder's own has none

    # ---- built ---------------------------------------------------------------------------
    def _side_block(self, parent, sl):
        hold = self._side_hold = QWidget(parent)     # what the panel makes and the Inspector does not show
        hold.hide()
        hl = QVBoxLayout(hold)
        self._views_row(hold, hl)                   # Model / Texture, Head close up, Dressed: driven by the menu
        head = QWidget(parent)
        hh = QHBoxLayout(head)
        hh.setContentsMargins(0, 0, 0, 0)
        title = QLabel(PREVIEW, head)
        f = title.font()
        f.setBold(True)
        title.setFont(f)
        hh.addWidget(title)
        hh.addStretch(1)
        hh.addWidget(self.close_up)
        sl.addWidget(head)
        self.view = LookView(self.places, parent=parent) if self.places is not None else QLabel("No 3D view", parent)
        live = isinstance(self.view, LookView)
        if live:
            self.view.least = VIEW_LEAST
            self.view.lay.removeWidget(self.view.use_mod)      # the menu's "Clothing mod"
            self.view.use_mod.setParent(hold)
            self.view.lay.removeWidget(self.view.said)         # the size line goes under the view
        sl.addWidget(self.view, 1)
        self._texture_pane(parent, sl)
        size = QWidget(parent)
        sz = QHBoxLayout(size)
        sz.setContentsMargins(0, 0, 0, 0)
        sz.setSpacing(6)
        if live:
            self.view.said.setParent(size)
            self.view.said.setWordWrap(True)
            sz.addWidget(self.view.said, 1)
        else:
            sz.addStretch(1)
        self.about_btn = QToolButton(size)
        self.about_btn.setText(ABOUT)
        self.about_btn.setAutoRaise(True)
        self.about_btn.setCheckable(True)
        self.about_btn.setCursor(Qt.PointingHandCursor)
        uf = self.about_btn.font()
        uf.setUnderline(True)
        self.about_btn.setFont(uf)
        self.about_btn.setToolTip(ABOUT_TIP)
        self.about_btn.toggled.connect(self._about_toggled)
        sz.addWidget(self.about_btn)
        sl.addWidget(size)
        self.spawn = loose(QLabel("", parent))
        self.spawn.setWordWrap(True)
        self.warn = loose(QLabel("", parent))
        self.warn.setWordWrap(True)
        for w in (self.spawn, self.warn):
            w.hide()
            sl.addWidget(w)
        for w in ([self.view, self.tex_pane] if live else [self.tex_pane]):
            w.setContextMenuPolicy(Qt.CustomContextMenu)
            w.customContextMenuRequested.connect(lambda pos, w=w: self.view_menu().exec(w.mapToGlobal(pos)))
        self.view.setToolTip(VIEW_MENU_TIP) if not live else None
        self._roll_block(hold, hl)                  # makes the ticks, both buttons, the drop-down (roll.py, looks.py)
        self._rows_block(parent, sl)
        self.edit_btn = QPushButton(EDIT_WORDS, parent)
        self.edit_btn.setToolTip(EDIT_TIP)
        self.edit_btn.clicked.connect(lambda _c=False: self.edit_npc())
        if self.edit_button:
            sl.addWidget(self.edit_btn)
        else:                                       # already in the NPC Builder: nothing to show, nothing left a gap
            self.edit_btn.hide()
        self.edit_npc_row = FileRow(EDIT_ROW, self, self.edit_npc, tip=EDIT_TIP)
        self._edit_head = FileRow(EDIT_HEADING, self, tip="", enabled=False, heading=True)

    def _rows_block(self, parent, sl):
        """The two folded rows, made of the widgets `_roll_block` built, moved into them."""
        box = QWidget(parent)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(2)
        self.roll_row = FoldRow(ROLL_TITLE, ROLL_FOLDED, ROLL_OPEN, box)
        ticks = QWidget(self.roll_row.body)
        tf = Flow(ticks, gap=6)
        for b in self.roll_boxes.values():
            tf.addWidget(b)
        btns = QWidget(self.roll_row.body)
        bf = Flow(btns, gap=6)
        bf.addWidget(self.randomise_btn)
        self.undo_roll_tab = QPushButton(UNDO_ROLL, btns)
        self.undo_roll_tab.setToolTip(UNDO_ROLL_TIP)
        self.undo_roll_tab.clicked.connect(lambda _c=False: self._undo_roll_pressed())
        bf.addWidget(self.undo_roll_tab)
        self.roll_row.body_lay.addWidget(ticks)
        self.roll_row.body_lay.addWidget(btns)
        self.roll_said.setParent(box)
        self.looks_row = FoldRow(LOOKS_TITLE, "", "", box)
        pick = QWidget(self.looks_row.body)
        pf = Flow(pick, gap=6)
        pf.add_shrinking(self.looks_list)
        pf.addWidget(self.save_look_btn)
        self.looks_row.body_lay.addWidget(pick)
        self.looks_said.setParent(box)
        for w in (self.roll_row, self.roll_said, self.looks_row, self.looks_said):
            bl.addWidget(w)
        self.roll_box = box                        # what `_roll_refresh` greys while there is no look to roll
        sl.addWidget(box)
        self._looks_summary()

    # ---- what the folded Saved looks row shows --------------------------------------------
    def _looks_summary(self):
        row = getattr(self, "looks_row", None)
        if row is not None:
            row.head.set_summary(self.looks_list.currentText())

    def _looks_refresh(self):
        super()._looks_refresh()
        self._looks_summary()

    def _undo_roll_pressed(self):
        self.undo_roll()

    def _roll_refresh(self):
        super()._roll_refresh()
        b = getattr(self, "undo_roll_tab", None)
        if b is not None:                          # lit as Edit's Undo roll is; a new NPC's tab says it again (`_lights`)
            b.setEnabled(self.undo_roll_btn.isEnabled())

    # ---- the right click on the view -------------------------------------------------------
    def view_menu(self):
        """Model and Texture, Dressed and Clothing mod, ticked as the panel's own boxes are."""
        menu = QMenu(self.view)
        group = QActionGroup(menu)
        for k, words in ((MODEL, "Model"), (TEXTURE, "Texture")):
            a = menu.addAction(words)
            a.setCheckable(True)
            group.addAction(a)
            a.setChecked(self.view_mode == k)
            a.setEnabled(self.view_btns[k].isEnabled())
            a.setToolTip(self.view_btns[k].toolTip())
            a.triggered.connect(lambda _c=False, k=k: self.set_view_mode(k))
        menu.addSeparator()
        a = menu.addAction("Dressed")
        a.setCheckable(True)
        a.setChecked(self.dressed_box.isChecked())
        a.setToolTip(self.dressed_box.toolTip())
        a.triggered.connect(lambda on: self.dressed_box.setChecked(bool(on)))
        if isinstance(self.view, LookView):
            mod = self.view.use_mod
            a = menu.addAction(mod.text())
            a.setCheckable(True)
            a.setChecked(mod.isChecked())
            have = bool(self.places.get(P.MOD))
            a.setEnabled(have)
            a.setToolTip(mod.toolTip() if have else "Set Folders ▸ Clothing mod folder first: there is no mod to dress with")
            a.triggered.connect(lambda on: mod.setChecked(bool(on)))
        return menu

    # ---- About this look -------------------------------------------------------------------
    def _about_toggled(self, on):
        self.about_open = bool(on)
        self._about_sync()

    def _refresh_all(self):
        super()._refresh_all()
        self._about_sync()

    def _about_sync(self):
        """The lines under the view: shown when asked for, a real warning by itself; their text in
        the link's tip."""
        if getattr(self, "about_btn", None) is None:
            return
        real = bool(getattr(self, "warning_lines", None))
        lines = []
        for w, always in ((self.spawn, False), (self.warn, real)):
            text = w.text()
            if text:
                lines.append(text)
            w.setVisible(bool(text) and (self.about_open or always))
        self.about_btn.setToolTip("\n".join(lines) if lines else ABOUT_NONE)

    # ---- Edit in NPC Builder ---------------------------------------------------------------
    def edit_npc(self):
        """The button's and Edit ▸ Edit NPC's: show this NPC's Look heading on its tab. Whether it was."""
        if self.edit_npc_why():
            return False
        return self._show_look()

    def _show_look(self):
        """What "edit" does: the Look heading shown."""
        self.tabs.setCurrentWidget(self.look_page)
        return True

    def edit_npc_why(self):
        """Why the NPC cannot be edited in the builder now, or ""."""
        return ""

    def edit_npc_rows(self):
        """Edit's rows under "NPC Builder": Edit NPC, greyed with the reason where there is one."""
        why = self.edit_npc_why()
        self.edit_npc_row.setEnabled(not why)
        self.edit_npc_row.setToolTip(why or EDIT_TIP)
        self.edit_btn.setEnabled(not why)
        self.edit_btn.setToolTip(why or EDIT_TIP)
        return [None, self._edit_head, self.edit_npc_row]

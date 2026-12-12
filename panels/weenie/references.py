"""A weenie tab's References: the right pane's second heading, beside Inspector (step 7 of the window's
rebuild, piece 3, "mock ups look good", the drawing
"References"). What is listed, and where the work happens, is `core/references.py`; this draws it.

Two parts, as the drawing lays them out: **This weenie names** (Quests, Events, Weenies) and, under a
line, **Named by** (Weenies, EmoteScript files, Landblocks, Recipes, Treasure tables), a bold heading a
kind, a row a thing in the palette's link colour with its small word on the right, "none" in the
secondary colour where a kind has nothing, and past `MOST` rows a line "and N more". Under Named by,
"Reading the project…" until the project's index is in. A double click or Enter on a row asks the
tab to open it (`activated`, a `core.references.Ref`); a heading, "none" or "and N more" opens nothing.
The note at the foot says what is searched and what a double click does.

**The tab's side** (`RefHeadings`, mixed into `WeenieTab`): the right pane's two headings, "Inspector"
and "References", plain words with the one shown underlined as a landblock tab's (`core.theme.
words_sheet`), Inspector first and shown when the tab opens; "Edit appearance" and "Edit Icon" under
Inspector only, as the drawing has them. This weenie names is worked out again whenever the
Inspector's rows are (`_inspect`: every edit, Undo, a read), while References is the heading shown;
Named by when the index tells a read came in. A saved NPC's tab whose own Preview stands in place, and
a generator's while its Relative placement generator heading is shown, hide both headings with the
Inspector (`own_side`), so neither has References then.

**Opening a row**: a weenie of the project as its tab, one only Base ACE has by its WCID
(`weenie_opener`, the frame's); an `.es` as its EmoteScript file tab (`es_opener`); a landblock, a
landblock as its tab (`item_opener`, the frame's `open_item`, `core.references.TAB_OF`); a quest row or an
event or a treasure table as its tab through the hand-off the shell takes (`send_open_quest`,
`send_open_event`, `send_open_treasure`; step 8, piece 3), and a recipe as its Recipe tab through it
(`send_open_recipe`; step 9, piece 2), what each said on the tab's status line. A quest or event with no file in the
project opens nothing and says so.
"""
import os

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QBrush, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QStackedWidget, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import references as RF
from core import theme

HEADING = "References"
NAMES, NAMED_BY = "This weenie names", "Named by"
NONE = "none"
MORE = "and {n} more"
MOST = 50                     # rows a kind before "and N more"
READING = "Reading the project…"
NO_PROJECT = "No project: pick one with the Project picker on the top bar"
PARTLY = "Only part of the project was read: it has more files than are looked at"
NOTE = "This project only; Base ACE is not searched. A double click opens it as its own tab."
NOT_IN_PROJECT = "Not in this project: {what}"
TIP_QUEST = "Open quest row {name} as its tab"
TIP_EVENT = "Open event {name} as its tab"
TIP_NO_FILE = "{name} has no file in this project's folders, so there is nothing to open"
TIP_BASE = "Not in this project: opens Base ACE's {wcid} as a weenie tab, if Base ACE has it"
TIP_FILE = "Open {file} as its own tab"
TIP_TREASURE = "Open {file} as its Treasure table tab"
TIP_RECIPE = "Open {file} as its Recipe tab"
WORDS_SIZE = 0.92             # the headings' words against the pane's (a landblock tab's)
WORDS_MOST = 0.5              # the small words' column at most this share of the tree's width
HEAD_SIZE = 1.1               # the two parts' headings against the pane's words (the drawing's 14 to 13)


class ReferencesPage(QWidget):
    activated = Signal(object)            # a core.references.Ref

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(10)
        self.tree.setFrameShape(QTreeWidget.NoFrame)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setTextElideMode(Qt.ElideRight)
        hd = self.tree.header()
        hd.setStretchLastSection(False)
        hd.setSectionResizeMode(0, QHeaderView.Stretch)
        hd.setSectionResizeMode(1, QHeaderView.Fixed)     # its width set from its words (`_fit_words`): asking
                                                          # every row's size through the window's style cost 30ms
        self.tree.itemActivated.connect(lambda item, _c: self.activate(item))
        self._plain_ground()
        lay.addWidget(self.tree, 1)
        self.note = QLabel(NOTE)
        self.note.setWordWrap(True)
        theme.secondary(self.note)
        lay.addWidget(self.note)
        self._shown = None
        theme.listen(self.restyle)

    # ---- drawn -------------------------------------------------------------------------------
    def show_refs(self, names, named, said=""):
        """`names` {kind: [Ref]} of This weenie names; `named` {kind: [Ref]} of Named by, or None
        while the project is read; `said` a line under Named by in place of its rows (no project) or
        beside them (read only in part). Drawn again only when what is shown would differ."""
        key = (_sig(names), None if named is None else _sig(named), said, self.palette().color(QPalette.Link).name())
        if key == getattr(self, "_key", None):
            return False
        self._key = key
        self._shown = (names, named, said)
        pal = self.palette()
        link, dim = QBrush(pal.color(QPalette.Link)), QBrush(theme.secondary_colour(pal))
        self._items, self._spans = [], []
        self._part(NAMES)
        for kind in RF.NAMES_KINDS:
            self._kind(kind, names.get(kind, ()), link, dim)
        self._gap()
        self._part(NAMED_BY)
        if named is None or (said and not named):
            self._line(READING if named is None else said, dim)
        else:
            if said:
                self._line(said, dim)
            for kind in RF.NAMED_BY_KINDS:
                self._kind(kind, named.get(kind, ()), link, dim)
        self._fit_words()
        self.tree.setUpdatesEnabled(False)
        try:
            self.tree.clear()
            self.tree.addTopLevelItems(self._items)
            for item in self._spans:            # a heading or a line across both columns
                item.setFirstColumnSpanned(True)
        finally:
            self.tree.setUpdatesEnabled(True)
        self.builds = getattr(self, "builds", 0) + 1
        return True

    def _fit_words(self):
        """The small words' column as wide as its longest, at most `WORDS_MOST` of the tree."""
        fm = self.tree.fontMetrics()
        widest = max((fm.horizontalAdvance(it.text(1)) for it in self._items if it.text(1)), default=0)
        room = max(self.tree.viewport().width(), 200)
        self.tree.setColumnWidth(1, min(widest + 2 * fm.averageCharWidth(), int(room * WORDS_MOST)) if widest else 0)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange:      # a theme applied: its colours reach here after its listeners
            self.restyle()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, "_items", None):
            self._fit_words()

    def _plain_ground(self):
        """The list on the pane's own colour, as the drawing has it, not in a box of its own: its
        viewport filled with the palette's Window, whichever theme is applied."""
        self.tree.viewport().setBackgroundRole(QPalette.Window)

    def restyle(self):
        self._plain_ground()
        self._key = None
        if self._shown is not None:
            self.show_refs(*self._shown)
        theme.secondary(self.note)

    def _plain(self, text, font_scale=None, bold=False):
        item = QTreeWidgetItem([text, ""])
        item.setFlags(Qt.ItemIsEnabled)
        if bold or font_scale:
            f = item.font(0)
            f.setBold(True)
            if font_scale:
                f.setPointSizeF(f.pointSizeF() * font_scale)
            item.setFont(0, f)
        self._items.append(item)
        self._spans.append(item)
        return item

    def _part(self, text):
        self._plain(text, font_scale=HEAD_SIZE)

    def _gap(self):
        self._plain("")

    def _line(self, text, dim):
        item = self._plain(text)
        item.setForeground(0, dim)
        item.setToolTip(0, text)
        return item

    def _kind(self, kind, refs, link, dim):
        self._plain(kind, bold=True)
        if not refs:
            self._line(NONE, dim)
            return
        for ref in refs[:MOST]:
            item = QTreeWidgetItem([ref.text, ref.why])
            item.setData(0, Qt.UserRole, ref)
            item.setForeground(0, link if ref.how else dim)
            item.setForeground(1, dim)
            item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            item.setToolTip(0, tip(ref))
            item.setToolTip(1, ref.why)
            self._items.append(item)
        if len(refs) > MOST:
            self._line(MORE.format(n=len(refs) - MOST), dim)

    # ---- read by the tab and the suite ------------------------------------------------------------
    def activate(self, item):
        ref = item.data(0, Qt.UserRole) if item is not None else None
        if ref is not None:
            self.activated.emit(ref)
        return ref

    def lines(self):
        """[(text, words)] of every row as shown, headings and all, for a suite."""
        return [(self.tree.topLevelItem(i).text(0), self.tree.topLevelItem(i).text(1))
                for i in range(self.tree.topLevelItemCount())]

    def item_of(self, text):
        """The first row whose words are `text` (a suite double-clicks it)."""
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            if it.text(0) == text and it.data(0, Qt.UserRole) is not None:
                return it
        return None


def _sig(refs):
    """What decides a part's drawing: every row's kind, words, small word, file and how it opens."""
    return tuple((k, tuple((r.text, r.why, r.path, r.how) for r in refs.get(k, ()))) for k in sorted(refs))


def tip(ref):
    if ref.how is None:
        return TIP_NO_FILE.format(name=ref.text)
    if ref.how == RF.OPEN_BASE:
        return TIP_BASE.format(wcid=ref.target)
    if ref.how == RF.OPEN_QUEST:
        return TIP_QUEST.format(name=ref.text)
    if ref.how == RF.OPEN_EVENT:
        return TIP_EVENT.format(name=ref.text)
    if ref.how == RF.OPEN_TREASURE:
        return TIP_TREASURE.format(file=os.path.basename(ref.path))
    if ref.how == RF.OPEN_RECIPE:
        return TIP_RECIPE.format(file=os.path.basename(ref.path))
    return TIP_FILE.format(file=os.path.basename(ref.path))


class _Own(QWidget):
    """The weenie's own side, the two headings and their pages: hidden by a companion's part
    (`npcheads.py`, `genheads.py`), and the foot's buttons told."""

    def __init__(self, told):
        super().__init__()
        self._told = told

    def setVisible(self, on):
        super().setVisible(on)
        self._told()


class RefHeadings:
    """Mixed into `WeenieTab`: the Inspector and References headings of its right pane."""
    weenie_opener = None      # (path, base): a weenie tab; lent by the frame
    es_opener = None          # (path): an EmoteScript file tab; lent by the frame
    item_opener = None        # (owner, path, part=): a panel's tab; lent by the frame
    own_side = None
    references = None
    side_stack = None
    side_foot = None
    head_buttons = ()
    _refs_index = None

    def refs_build(self, inspector, foot):
        """The weenie's own side: the headings over the Inspector and References, `foot` (a
        widget holding Edit appearance and Edit Icon) under it, shown with Inspector only."""
        self.side_foot = foot
        self.own_side = _Own(self._foot_follow)
        lay = QVBoxLayout(self.own_side)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(12)
        self.head_buttons = []
        for i, words in enumerate(("Inspector", HEADING)):
            b = QToolButton()
            b.setText(words)
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            f = b.font()
            f.setPointSizeF(f.pointSizeF() * WORDS_SIZE)
            b.setFont(f)
            b.clicked.connect(lambda _c=False, n=i: self.refs_heading(n))
            rl.addWidget(b)
            self.head_buttons.append(b)
        rl.addStretch(1)
        self.head_row = row
        row.setStyleSheet(theme.words_sheet())
        theme.listen(self._heads_restyle)
        lay.addWidget(row)
        self.side_stack = QStackedWidget()
        self.side_stack.addWidget(inspector)
        self.references = ReferencesPage()
        self.references.activated.connect(self.refs_open)
        self.side_stack.addWidget(self.references)
        lay.addWidget(self.side_stack, 1)
        self.head_buttons[0].setChecked(True)
        return self.own_side

    def _heads_restyle(self):
        if self.own_side is not None:
            self.head_row.setStyleSheet(theme.words_sheet())

    def _foot_follow(self):
        if self.side_foot is not None and self.side_stack is not None:
            icon = getattr(self, "icon_shown", None)      # the Icon Editor shown: no Edit appearance, Edit Icon
            self.side_foot.setVisible((self.own_side.isHidden() or self.side_stack.currentIndex() == 0)
                                      and not (icon is not None and icon()))

    def refs_heading(self, index):
        """Show Inspector (0) or References (1)."""
        if self.side_stack is None:
            return
        for n, b in enumerate(self.head_buttons):
            b.setChecked(n == index)
        self.side_stack.setCurrentIndex(index)
        self._foot_follow()
        if index == 1:
            self._refs_start()
            self.refs_fill()

    def refs_showing(self):
        """Whether References is the heading picked (whether or not the pane is open)."""
        return self.side_stack is not None and self.side_stack.currentIndex() == 1

    # ---- the project's index -----------------------------------------------------------------
    def _refs_folders(self):
        p = self.projects.current_project() if getattr(self, "projects", None) is not None else None
        return [f for f in p.folders if f] if p is not None else None

    def _refs_start(self):
        if self._refs_index is None:
            self._refs_index = RF.shared()
            self._refs_index.hold(self)
            self._refs_index.changed.connect(self._refs_in)
            if getattr(self, "projects", None) is not None:
                self.projects.watch_scans(self._refs_scan)
                self.projects.listen(self._refs_project)
        self._refs_ask()

    def _refs_ask(self):
        folders = self._refs_folders()
        if folders:
            self._refs_index.ask(folders)

    def _refs_in(self):
        if not self.closed:
            self.refs_fill()

    def _refs_scan(self, _scan):
        """A save told (any panel's): the project looked at again while References is picked."""
        if not self.closed and self.refs_showing() and self._refs_index is not None:
            self._refs_ask()

    def _refs_project(self, _what):
        if not self.closed and self.refs_showing() and self._refs_index is not None:
            self._refs_ask()
            self.refs_fill()

    def refs_fill(self):
        """References drawn from the weenie as it is now and the index as it is: nothing while it is
        not the heading picked."""
        if self.references is None or not self.refs_showing() or self.closed:
            return
        folders = self._refs_folders()
        idx = self._refs_index
        kept = idx.kept if idx is not None else None
        names = RF.names_refs(RF.names_of(self.weenie), kept, folders or [],
                              getattr(self.lookups, "weenie_names", None))
        said, named = "", None
        if not folders:
            said, named = NO_PROJECT, {}
        elif kept is not None and kept.has_read(folders):
            named = kept.named_by(self.weenie.class_id, folders) if self.weenie is not None else {}
            said = PARTLY if kept.partly(folders) else ""
        self.references.show_refs(names, named, said)

    def _opened_by(self):
        """This weenie, as the hand-off names who opens a treasure table: its Treasure table tab's Roll
        preview shows it (`core.handoff.send_open_treasure`)."""
        w = self.weenie
        if w is None:
            return None
        return {"wcid": w.class_id, "name": w.name or "", "path": self.path or ""}

    def refs_open(self, ref):
        """A row double-clicked (or Enter): its thing opened, as `RefHeadings` says. What the opener
        returned (a tab id, or the hand-off's words), or None."""
        how = ref.how
        said, got = None, None
        if how is None:
            said = NOT_IN_PROJECT.format(what=ref.text)
        elif how in (RF.OPEN_WEENIE, RF.OPEN_BASE):
            if self.weenie_opener is not None:
                got = self.weenie_opener(ref.path or "", None if ref.path else ref.target)
            elif ref.path and self.opener is not None:
                got = self.opener(ref.path)
        elif how == RF.OPEN_ES:
            got = self.es_opener(ref.path) if self.es_opener is not None else None
        elif how in RF.TAB_OF:
            owner, part = RF.TAB_OF[how]
            got = self.item_opener(owner, ref.path, part=part) if self.item_opener is not None else None
        else:                         # a quest row, an event, a treasure table or a recipe (as its tab)
            handoff = self.services.get("handoff")
            if handoff is not None:
                send = {RF.OPEN_QUEST: handoff.send_open_quest, RF.OPEN_EVENT: handoff.send_open_event,
                        RF.OPEN_RECIPE: handoff.send_open_recipe}.get(how)
                got = said = (send(ref.path) if send is not None else
                              handoff.send_open_treasure(ref.path, by=self._opened_by()))
        if said:
            self.status.setText(said)
        return got

    def refs_let_go(self):
        """The tab closed: out of the index's holders (the last stops its read)."""
        idx, self._refs_index = self._refs_index, None
        if idx is not None:
            try:
                idx.changed.disconnect(self._refs_in)
            except (RuntimeError, TypeError):
                pass
            idx.let_go(self)

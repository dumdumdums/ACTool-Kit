"""The preview tab of the Library and the Explorer.
`Frame` takes it in as a mixin. One mechanism serves both panes: what the preview shows (`_preview_item`) is a
Library path (a string, `core.librarytree.split`) or an Explorer item (`(owner, part, path)`, a tuple), and
only the open (`_preview_open`), the double click's keeping (`library_sent`, `explorer_sent`) and the reuse
differ by which it is.

One plain click on a Library item (`core.handoff.send_preview_library`, from `core/librarypane.py`'s
`preview`) shows it in the window's one preview tab (`preview_pid`), opened exactly as a double click opens it
(`FrameLeft._library_open`, the one opening there is: no second viewer). The next click's item takes its place:
its tab opens, the old preview tab closes, and the new one stands where the old one stood in the bar, so
browsing never piles up tabs. Its title is in italics: a label of the bar's own beside the title, the tab's
own text left empty while it is the preview (`_tab_words`, run by `show_frame` for every tab), the label set
again whenever its words change (`_fit_label`: the bar sizes a tab by its button only when it is set).
The label's margins give its title the room an ordinary tab's text has (`_label_room`, measured on a twin of the bar).

The preview becomes an ordinary tab that stays (`keep_preview`) when: its item is double clicked in the Library
(`library_sent`, which the Search pane's Base ACE rows and every other sender reach too, so they keep opening
tabs that stay); its title is double clicked; it is popped out or dragged to another place in the bar; or it
becomes more than a look (`_settle_preview`, run by `show_frame`, which the window runs on every change and
every few seconds, and before any replacing): it holds unsaved work, or what it holds is no longer the look
it opened as - read-only or a Library item no more, or a file it did not hold (Make project copy, Edit this
template, a landblock saved). A preview tab is never closed by the next click while it holds unsaved work. An
item that has a tab of its own already, staying, is shown in it and the preview is left as it is.

**The next item given to the preview tab itself**. A Base ACE weenie or recipe clicked while the preview tab
shows one of the same kind (`REUSES`) is handed to the tab's `take_preview(key)` - the same duck-typed way the
shell asks a tab for `show_library`, never importing the panel - which reads it into the widgets it has and puts
them back as a freshly built tab of it has them (each tab's docstring says how). Nothing is built, so the click
costs the read and the fill (0.06 s against 0.49 s for a weenie, container). The tab keeps its id, its place
and its italics; what the window keeps of a tab by its id follows by itself (the title, the dock, File and
Source are asked of the tab), and what the preview is a look of is taken again. Where the tab answers False
(one that holds what it cannot give back, one still reading), the item is another kind, or it is open in a tab
already, the open goes on as below: a new tab, the old preview closed. A click on another kind closes and
builds as before: keeping a hidden preview tab a kind was not built (about 5 MB resident a weenie tab, 2.5 MB a
recipe tab, container; his to decide).

Where the work happens: on the window's thread, as a double click's. A click only notes the item wanted
(`_preview_wanted`) and starts a zero-length single-shot timer; when it fires, the newest item wanted is the
one opened, so clicks faster than an open leave one open and one preview tab, the last clicked. An open that
finds a newer item wanted once it is done (the open let events run) closes the tab it made rather than land.

**The Explorer's click** (`core.explorer.Explorer.preview_asked`, a plain click on an item of the current
project, in the tree or the filter's list; `explorer_preview`) shows the project's own file in the same preview
tab, opened as its double click opens it (`Frame.open_item`, with the folder's `opens` part): an ordinary,
editable tab of its kind, never read-only for being a preview. It is kept by the same rules: its item double
clicked (`explorer_sent`, which the Explorer's `open_asked` and `open_part_asked` reach, the filter's Enter
too, and a spawn line's double click under a generator shown there), its title double clicked, popped out,
dragged, or more than a look (`_settle_preview`: an edit not saved, or the tab holding another file; `_used`).
A Library item and an Explorer item share the one preview tab: a click in either pane replaces what the other
put there, and neither is given a tab the other opened (one is read-only, the other editable: each tab's
`take_preview` refuses).

**The Explorer's next file given to the preview tab itself**. A file
clicked while the preview tab shows one of the same panel and middle part (`_explorer_key`: an Event is not given
a Quest row's tab, a generator's Scripted fight not a weenie's) is handed to the tab's `take_preview(path)` - the
same duck-typed call the Library's reuse makes, a path in place of a Base ACE number - which re-points the open,
editable tab at that file. A preview tab never holds unsaved work when this is asked (`_settle_preview` kept it
first), so nothing is lost. What a tab holds of "which file" is swapped by the tab itself, through what it already
had for reading a file into itself: the weenie tab's `open_file` (as Rename's `moved_to`: the path, the stamp Save
checks the disk by, the .es copy, the drafts offered, Script and SQL), the recipe's, treasure table's, quest
row's and event's Reload, the EmoteScript tab's Reload with `moved_to`'s new path; each takes its project and
Source again and is put back as a freshly built tab (`core.freshview`; `tests/test_preview_reuse.py` compares the
whole widget tree with a tab built fresh). The unsaved-work, File and Edit registrations are by tab id and ask
the tab, and the shell keeps no watcher of a tab's file, so none needs moving. A tab refuses (and a tab is built
as before) where it holds a heading another panel lent (a generator's, an NPC's, Edit Icon's, the Batch
maker's: made once a tab), is still reading, is a template or a Library file, the file does not read, or a
treasure table's other kind (its tab is laid out for one kind as it is built). Not given, closed and built as
before: Outdoor spawns and Spells (read-only tabs whose widgets and Cells pane are built once from the file, the
pane held by the frame), Scripted fights and Quests (a tree read across the project's folders on a thread, with
several files to write: no one file to swap) and Landblocks. which kinds, and that a weenie
preview showing a plain weenie is given a generator (the generator heading added, as a fresh tab adds it) but
never the reverse. Not previewed from the Explorer: a folder whose part says `tool` (Clothing mods,
shown in the Appearance editor's tab of its own, for the reason Models are not below), a row of its own
(Dereth Surface) and a line under a row, which the Explorer never asks for on one click.

Not previewed from the Library, left on the double click: Icons and Models (the Icon Editor's and the Appearance editor's tool
tabs hold state of their own and cannot share the tab's place), and Templates' clothing mods, saved encounters
and quest templates (they open as new, editable things, not a look). all but his quoted
words - the italics, which kinds, what makes it stay, the tab's tip, and the filter's list previewing too; and of
the reuse, which kinds are given to the tab (the weenie and the recipe: quest rows, events and treasure tables
build in 0.07 to 0.10 s and are left as they were) and that a reused tab is shown even when another tab was.
"""
import os

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QStyle, QStyleOptionTab, QTabBar, QWidget

from .framewords import PREVIEW_NOT, PREVIEW_TIP, RECIPE_OWNER, WEENIE_OWNER

LOOKS = ("library", "read_only", "lib_whose", "whose", "path")     # what a tab is a look by (`_used`)
# the Library kinds whose preview tab takes the next item of its kind (`_preview_reuse`): kind -> the tab's panel
REUSES = {"weenies": WEENIE_OWNER, "recipes": RECIPE_OWNER}


def previews(path):
    """Whether one click previews this Library item (the module docstring says which kinds do not)."""
    from core import librarytree as LT
    kind, key = LT.split(path)
    if kind in (LT.ICON_KIND, LT.MODEL):
        return False
    if kind == LT.FILE:
        return LT.split_file(key)[0] not in (LT.FILE_CLOTHING, LT.FILE_ENCOUNTER_T, LT.FILE_QUEST_T)
    return True


class FramePreview:
    """The one preview tab of the Library and the Explorer: the frame's part."""

    def _build_preview(self):
        self.preview_pid = None           # the preview tab's id, or None
        self._preview_item = ""           # what it shows: a Library path, or an Explorer (owner, part, path)
        self._preview_look = {}           # what it was a look by when it opened (`LOOKS`)
        self._preview_wanted = None       # the item the newest click asked for, not opened yet
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(0)
        self._preview_timer.timeout.connect(self._preview_now)
        self.preview_opens = 0            # opens a preview started, for the suites
        self.preview_reuses = 0           # clicks the preview tab took into itself (`_preview_reuse`), likewise
        self.tab_bar.tabBarDoubleClicked.connect(lambda i: self.keep_preview(self.tab_bar.tabData(i)))
        self.tab_bar.tabMoved.connect(lambda _a, to: self.keep_preview(self.tab_bar.tabData(to)))   # dragged: it stays

    def library_preview(self, path):
        """One plain click on a Library item (`core.handoff.send_preview_library`): noted, opened once the
        clicks stop (`_preview_now`). "" when it will be, or why not."""
        if not previews(path):
            return PREVIEW_NOT.format(path=path)
        self._preview_wanted = path
        self._preview_timer.start()
        return ""

    def explorer_preview(self, owner, part, path):
        """One plain click on an Explorer item (`Explorer.preview_asked`; `part` the folder's `opens`, "" for its
        panel's first): noted and opened as `library_preview`'s, the project's own file in its editable tab.
        "" when it will be, or why not: a folder whose part opens a tab of its own (`tool`: Clothing mods)."""
        if not path or self._explorer_tool(owner):
            return PREVIEW_NOT.format(path=os.path.basename(path) or path)
        self._preview_wanted = (owner, part or "", path)
        self._preview_timer.start()           # opened once the clicks stop, as the Library's
        return ""

    def explorer_sent(self, owner, path, part=None):
        """An Explorer item double clicked (or Enter in the filter's list): opened as `open_item` opens it,
        in a tab that stays - the preview tab, when that is what shows it, kept. Its tab id, or None."""
        tid = self.open_item(owner, path, part=part)
        if tid is not None and tid == self.preview_pid:
            self.keep_preview()
        return tid

    def _line_sent(self, owner, part, path, trail):
        """A spawn line double clicked under a generator: its tab opened as `open_spawn` opens it, the preview
        tab kept when that is what shows it (a double click in the Explorer always opens a tab that stays)."""
        tid = self.open_spawn(owner, part, path, trail)
        if tid is not None and tid == self.preview_pid:
            self.keep_preview()
        return tid

    def _preview_open(self, item):
        """The item opened as its double click opens it: a Library path by `_library_open`, an Explorer item
        by `open_item` with its part."""
        if isinstance(item, str):
            self._library_open(item)
        else:
            owner, part, path = item
            self.open_item(owner, path, part=part or None)

    def _preview_now(self):
        path, self._preview_wanted = self._preview_wanted, None
        if path is None:
            return None
        self._settle_preview()
        reused = self._preview_reuse(path)
        if reused is not None:
            return reused
        before = set(self.tabs_open.ids)
        self.preview_opens += 1
        self._preview_open(path)
        tid = self.current_pid()
        if tid is None or tid in before or tid not in self.part_tabs:
            return tid                    # its own tab shown, the preview left as it is; or none (the line says why)
        if self._preview_wanted is not None and self._preview_wanted != path:
            self.close_tab(tid)           # overtaken while it opened: the newer item is opened next
            return None
        old = self.preview_pid
        at = self._tab_index(old) if old is not None else -1
        if old is not None and not self.close_tab(old):
            at = -1
        if at >= 0:                       # the new tab where the old one stood
            self.tab_bar.blockSignals(True)
            self.tab_bar.moveTab(self._tab_index(tid), at)
            self.tab_bar.blockSignals(False)
            self.tabs_open.reorder(self.tab_ids())
        self._mark_preview(tid, path)
        return tid

    def _preview_reuse(self, path):
        """The next item given to the preview tab itself, when it shows an item of the same kind and can take
        another: the tab's `take_preview(key)` reads it into the widgets it
        has, so none is built. The tab keeps its id, its place in the bar and its italics; what it is a look of
        is taken again (`_preview_item`, `_preview_look`); the tab is shown (`show_tab`: the right pane and File
        follow it; the dock hears the tab's own `dock_changed`). Its id, or None where it did not (no preview,
        another kind, the item open in a tab already, a tab that cannot): then a tab is opened as before. A
        preview popped out or holding unsaved work was kept by `_settle_preview` before this is asked. An
        Explorer item is given by `_explorer_reuse`."""
        pid = self.preview_pid
        if not isinstance(path, str):
            return self._explorer_reuse(path, pid)
        key = self._reuse_key(path, pid)
        if key is None or self.library_tab(path) is not None:
            return None
        if not self.part_tabs[pid][1].take_preview(key):
            return None
        return self._took(pid, path)

    def _explorer_reuse(self, item, pid):
        """An Explorer item given to the preview tab itself: the tab's `take_preview(path)`, a project's file by its path, re-points the open, editable tab
        at that file - the tab reads it as its first open read the file before, and drops what it held of the
        one before (each tab's `take_preview` says what). Only a tab of the same panel and middle part
        (`_explorer_key`), never one holding unsaved work (`_settle_preview` kept it first, so there is
        nothing to lose), never where the file is open in a tab of its own (shown there instead). Its id, or
        None: then a tab is opened as before."""
        owner, part, path = item
        key = self._explorer_key(item, pid)
        if key is None or self.find_item_tab(owner, path, part or None) is not None:
            return None
        if not self.part_tabs[pid][1].take_preview(key):
            return None
        return self._took(pid, item)

    def _explorer_key(self, item, pid):
        """The path the preview tab `pid` is given for an Explorer item, or None where it cannot be: the tab
        another panel's, another middle part's (a Quest tab is not given a Scripted fight), or one with no
        `take_preview` (the module docstring says which kinds)."""
        owner, part, path = item
        if pid is None or pid not in self.part_tabs or not path:
            return None
        o, w = self.part_tabs[pid]
        want = self._middle_title(owner, part or None)
        if o != owner or self._tab_part.get(pid, want) != want or not hasattr(w, "take_preview"):
            return None
        return os.path.normpath(path)

    def _took(self, pid, path):
        """The preview tab took the next item into itself: what it is a look of taken again, the tab shown."""
        self.preview_reuses += 1
        self._preview_item, self._preview_look = path, self._look(pid)
        self.show_tab(pid)
        self.show_frame()
        return pid

    def _reuse_key(self, path, pid):
        """What the preview tab `pid` is given for `path` (`take_preview`), or None where it cannot be: one of
        Base ACE's weenies for a weenie tab, one of its recipes for a recipe tab (`REUSES`), the tab answering
        `take_preview`. An Explorer item (a tuple) is `_explorer_key`'s."""
        from core import librarytree as LT
        if pid is None or pid not in self.part_tabs:
            return None
        kind, key = LT.split(path)
        owner, w = self.part_tabs[pid]
        if not isinstance(key, int) or REUSES.get(kind) != owner or not hasattr(w, "take_preview"):
            return None
        return key

    def _mark_preview(self, tid, path):
        i = self._tab_index(tid)
        if i < 0:
            return
        self.preview_pid, self._preview_item, self._preview_look = tid, path, self._look(tid)
        label = QLabel()
        label.setObjectName("preview")
        f = self.tab_bar.font()
        f.setItalic(True)
        label.setFont(f)
        label.setAttribute(Qt.WA_TransparentForMouseEvents)   # a click or double click is the tab's
        label.setStyleSheet("background:transparent;")
        self.tab_bar.setTabText(i, "")
        self._fit_label(i, label, self.tab_label(tid))
        self.tab_bar.setTabToolTip(i, PREVIEW_TIP)
        self.show_frame()

    def _fit_label(self, i, label, text):
        """The preview's label holding `text`, and the tab laid out again for it. The bar sizes a tab and its
        button by the button's size hint when the button is set, and never again on its own: a label set
        empty and filled later stayed 8 pixels wide, the title cut to nothing or its first figure ("5"). So it is set again, emptied first (setting the same button twice hides
        it), each time its words change."""
        label.setText(text)
        self.tab_bar.setTabButton(i, QTabBar.LeftSide, None)
        self.tab_bar.setTabButton(i, QTabBar.LeftSide, label)
        self._label_room(i, label)

    def _label_room(self, i, label):
        """The label's title set in from the tab's left edge, and left before the close x, as an ordinary
        tab's text is. The label sits where a
        tab's icon would, so the bar's style leaves it none of the room it leaves a tab's own text, and
        that room differs by style and theme (Night's sheet put it 8 pixels short on the left and 11 too
        far on the right in the container). So it is measured, not a number: an ordinary tab with the same
        words and a close button of the same size, on a hidden twin of the bar (`_room_twin`, the same style
        and sheet), gives where the words start and how far they end before the close x; the label's
        margins take the difference, never below nothing (a negative margin cuts the words: a style that
        leaves the label more room than a tab's text keeps it, the tab wider than an ordinary one). Run by `_fit_label` and again by `_tab_words` (every `show_frame`),
        only once the bar is shown and laid out; it changes nothing when they already agree."""
        bar = self.tab_bar
        for _ in range(3):                    # each pass is measured on the laid out bar; two settle it
            close = bar.tabButton(i, QTabBar.RightSide)
            if not bar.isVisible() or close is None or not label.isVisible():
                return
            QApplication.sendPostedEvents(bar, QEvent.LayoutRequest)
            twin = getattr(self, "_room_twin", None)
            if twin is None:
                twin = self._room_twin = QTabBar(bar.parentWidget())
                twin.setObjectName(bar.objectName())          # what the bar's sheet and the style read of it
                twin.setDocumentMode(bar.documentMode())
                twin.setExpanding(False)
                twin.setElideMode(bar.elideMode())
                twin.setDrawBase(bar.drawBase())
                twin.addTab("")
                self._room_twin_close = QWidget()
                twin.setTabButton(0, QTabBar.RightSide, self._room_twin_close)
            twin.setFont(bar.font())
            twin.setStyleSheet(bar.styleSheet())      # the bar's own sheet changes with the theme
            twin.setTabText(0, label.text())
            self._room_twin_close.setFixedSize(close.size())
            twin.setTabButton(0, QTabBar.RightSide, self._room_twin_close)
            QApplication.sendPostedEvents(twin, QEvent.LayoutRequest)
            opt = QStyleOptionTab()
            opt.initFrom(twin)
            tr = twin.tabRect(0)
            opt.rect, opt.shape, opt.text = tr, twin.shape(), label.text()
            opt.state |= QStyle.State_Enabled
            opt.rightButtonSize = close.size()
            start = twin.style().subElementRect(QStyle.SE_TabBarTabText, opt, twin).left() - tr.left()
            words = twin.fontMetrics().horizontalAdvance(label.text())
            want_gap = self._room_twin_close.x() - (tr.left() + start + words)
            r, m = bar.tabRect(i), label.contentsMargins()
            left = start - (label.x() + m.left() - r.left())
            gap = want_gap - (close.x() - (label.x() + label.width() - m.right()))
            ml, mr = max(0, m.left() + left), max(0, m.right() + gap)   # never negative: it would cut the words
            if (ml, mr) == (m.left(), m.right()):
                return
            label.setContentsMargins(ml, 0, mr, 0)
            bar.setTabButton(i, QTabBar.LeftSide, None)
            bar.setTabButton(i, QTabBar.LeftSide, label)
            QApplication.sendPostedEvents(bar, QEvent.LayoutRequest)

    def _tab_words(self, i, pid, text):
        """A tab's title in the bar: the preview's in its italic label, the tab's own text empty."""
        label = self.tab_bar.tabButton(i, QTabBar.LeftSide) if pid == self.preview_pid else None
        if isinstance(label, QLabel):
            if label.text() != text:
                self._fit_label(i, label, text)
            text = ""
            self._label_room(i, label)
        if self.tab_bar.tabText(i) != text:
            self.tab_bar.setTabText(i, text)

    def keep_preview(self, pid=None):
        """The preview tab made an ordinary tab that stays: its title upright, no longer replaced. Whether it
        was the preview."""
        pid = self.preview_pid if pid is None else pid
        if pid is None or pid != self.preview_pid:
            return False
        self.preview_pid, self._preview_item, self._preview_look = None, "", {}
        i = self._tab_index(pid)
        if i >= 0:
            label = self.tab_bar.tabButton(i, QTabBar.LeftSide)
            self.tab_bar.setTabButton(i, QTabBar.LeftSide, None)
            if label is not None:
                label.deleteLater()
            self.tab_bar.setTabToolTip(i, "")
            self.show_frame()                 # its title back as the tab's own text (`_tab_words`)
        return True

    def _look(self, tid):
        w = self.part_tabs[tid][1] if tid in self.part_tabs else None
        return {a: getattr(w, a, None) for a in LOOKS}

    def _used(self, tid):
        """Whether the preview tab is no longer the look it opened as (Make project copy, Edit this template, a
        landblock saved): read-only or a Library item no more; or, for a tab that is never read-only (a
        landblock's), holding a file it did not. A tab that becomes read-only once its file is read (another
        project's weenie) is a look from then on: what it was a look by is taken again."""
        was, now = self._preview_look, self._look(tid)
        flags = ("library", "read_only", "lib_whose", "whose")
        if any(was.get(a) and not now.get(a) for a in flags):
            return True
        if any(now.get(a) and not was.get(a) for a in flags):
            self._preview_look = now
            return False
        w = self.part_tabs[tid][1] if tid in self.part_tabs else None
        if hasattr(w, "library") or hasattr(w, "read_only"):
            return False
        return bool(now.get("path")) and now.get("path") != was.get("path")

    def _settle_preview(self):
        """The preview tab kept once it is more than a look, popped out, or gone. Whether one is still the preview."""
        pid = self.preview_pid
        if pid is None:
            return False
        if pid not in self.tabs_open.ids:
            self.preview_pid, self._preview_item, self._preview_look = None, "", {}
            return False
        if pid in self.popped or self.tab_pending(pid) or self._used(pid):
            self.keep_preview(pid)
            return False
        return True

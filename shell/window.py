"""The application shell: the frame (`shell/frame.py`: the top bar with one tab per open
panel, the icon bar, the Content pane holding the Explorer, the shared Inspector and
bottom dock), the menus and the status bar, and the panel shown in the middle.

The shell knows nothing about any panel beyond its spec. It imports a panel's code
the first time that panel is opened, and a panel that fails to import reports its
error in place of itself rather than taking the window down.

Its Folders menu is built from the `places` service alone (`core/places.py`): one
entry per file or folder set once, named and no more, ticked when it is set or found, the whole path in the entry's tip and
status tip, with "Found, not set" when it was found; choosing an entry asks for a
file or a folder (`ask_file` / `ask_folder`, attributes a test replaces) and sets
it, after the service's own question when there is one (`confirm`). The two lists
of folders (server landblock folders, extra weenie folders) are each a submenu: every
folder by its last name with the path in its tip (every other entry carries its path in the row, a default unticked: see `_place_entry`), "Add\u2026" and "Forget" (one folder, or all).
Base ACE, once
set, has two more: "add another after it…" and "look again" (what the panels' own
Base ACE buttons offered). The menu is made again when any place changes, wherever
it was changed, and after a choice backed out of, so a tick is never the click's.
The menu itself holds the three dats, the server content folder and the mod's folder
(`places.MAIN`); the Weenie folder, the two lists and base ACE
sit in "Other folders (optional)" (`places.OTHER`), working as before. A dat chosen
for the wrong place is refused with a sentence (`places.refusal`, told by what the
file holds, `tell`). "Set up folders…" opens the first-run window (`shell/setup.py`,
through `ask_setup`, which a test replaces); `first_run` offers it once a run while no
server content folder is set, whatever was found, called by `app.main` after showing.
What the window or a Folders entry did is said in one line under the panels (`say`: a
status bar that is hidden while empty, the line cut in the middle to its room with the whole
text in its tooltip, gone after `LINE_SECONDS` or at the next line); every entry that sets,
adds, forgets or removes a folder says its line through `places.said`.

Its Project menu, beside Folders, is built from the `projects` service alone
(`core/projects.py`, "the current project"): the author's "one drop down to select a
project ... that points every panel at that project range/folder for saving new
stuff to". Its rows, top to bottom: "Project tab…" (which
opens that panel by id, as the handoff does: no panel's code is imported), "New project…"
(`new_project`: the panel's own, run through `Handoff.send_new_project`; it is no longer
File ▸ New ▸ Project…), "Overall project ranges…" (`core/projectblocks.py`: the
ranges every new project gets a block from; also asked once at the first start with no
answer saved, `first_blocks`), the submenu "Project folders": the rows of
`core.handoff.FOLDER_ROWS` (Assign to current project…, New Folder for current project…,
Unassign folder for current project…, Move a folder or merge
projects…, Change project location…), each shown in the Project panel and done there
for the current project through `Handoff.send_folder_action`, from whatever panel is
open. Its title is plain "Project": the picker beside it names the project. It is
made again whenever the service says the current project or the registry changed,
wherever that was done (`Projects.listen`). After "Project folders" comes the tick
"Use GitHub for projects" (the `github` service, `core/githubuse.py`): off until ticked,
remembered; it is the same switch as the GitHub pane's "Use GitHub for projects" button
(`core/githubpane.py`), which hears it and shows its rows or its one line, and the
menu is made again when it changes anywhere. One line follows, then "No project" and
every project, one ticked (the one pick-one group).

Its File menu, first in the bar, holds the saves, writes and exports of the panel shown, built from the `filemenu` service alone (`core/filemenu.py`): each panel
offers its rows, the shell shows the shown panel's (`fill_file`) - again when another
panel is shown, when that panel says its rows changed, and each time File opens - then
a line and "Save everything not saved" (`save_everything`, every panel's Save all, as
closing's). Ctrl+S, Ctrl+Shift+S and Ctrl+Alt+S are the window's own actions
(`_file_keys`): each asks the shown panel for its row of that role afresh (`run_key`), and
a greyed one says why on the line under the panels instead of doing nothing. Beside that
line, while the shown panel holds unsaved work, a second one says what and which row
saves it (`show_unsaved`, asked every `UNSAVED_SECONDS`).

File is one menu in three sections, New, Open and Save, and
Ctrl+O and F5 ("Reload from disk") are window actions like Ctrl+S, each running the shown
panel's row of its role ("open", "reload"). Ctrl+N is a window action too, but the same on
every panel: it opens the New tab, or
shows it (`Frame.open_new_tab`, `shell/newtab.py`); in a popped-out window, the main
window's. A panel's own New rows ("new") run from File alone, with no key shown. Edit, after File, is made
the same way from the rows a panel offers as its Edit rows (`fill_edit`): Undo, Redo,
Discard changes…, Duplicate, Delete and the like. Its keys - Ctrl+Z, Ctrl+Y (and
Ctrl+Shift+Z), Ctrl+D and Delete - are window actions bound only while the panel shown
offers a row of that role (`_edit_keys_for`), so where it does not (the Project panel's
own Delete on its tables) nothing is bound twice; a text box with the focus answers
Ctrl+Z, Ctrl+Y and Delete itself first, as Qt lets it - but on a weenie tab, whose Ctrl+Z
and Ctrl+Y are always the tab's Undo and Redo, Delete alone staying the box's.

Closing the window asks once about every panel's unsaved work (`may_close`): the
`unsaved` service (`core/unsaved.py`) lists what each registered panel holds, a line
a panel, and `ask_unsaved` (an attribute a test replaces) offers Save all, Discard
all or Cancel. Save all keeps the window open when anything was not written - a
panel's own failure, or work it cannot save without a question - and says what
(`tell`). A panel never opened registered nothing and is not asked.
"""
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (QFileDialog, QLabel, QMainWindow, QMessageBox, QVBoxLayout, QWidget)

from core import filemenu, gcwindow, panes, prompts, reset, settings, theme, version, windowlog
from core import handoff as handoff_mod
from core import projectblocks
from core.services import ServiceError, Services, hand
from core.roomy import Elided, Stack

from . import appicon
from .frame import CANCEL, TAB_DISCARD, TAB_SAVE, Frame
from .registry import discover


START_PANEL = "home"         # the panel every start opens on
# the panels opened whole as a tab (`show_panel`, the start, saved views): the Projects tab since
# step 14 took out the old Panels list, and the Plan tab; every other panel offers only its parts (its tabs, its headings,
# its Explorer folders). The suites add their stand-ins here (`tests/standin_panel.py`).
WHOLE_PANELS = (START_PANEL, "projects", "plan")  # the Projects tab, and the Plan tab the icon bar opens ("Home and Plan", pieces 7 and 2)


QUESTIONS, ASK_ALL, ASK_NONE = "Confirmation prompts", "Turn every prompt on", "Turn every prompt off"
RESET = "Reset to a fresh install…"
ABOUT = "About AC Toolkit"
SKIPPED = "Folders not set up: Folders \u25b8 Set up folders\u2026 does it whenever you like."
LINE_SECONDS = 20            # how long the main window's one line stays
_REFUSED = ("Not ", "Could not ", "Save failed")     # how a line that says something was not done begins
# File: every save, write and export of the panel shown, each by name; the
# keys run the panel's main row, its "as…" row, and every panel's unsaved work
SAVE_KEYS, SAVE_AS_KEYS, SAVE_ALL_KEYS = "Ctrl+S", "Ctrl+Shift+S", "Ctrl+Alt+S"
SAVE_ALL = "Save everything not saved"
NEW_TAB = "New tab\u2026"       # File's first row: Ctrl+N's New tab, shown beside its key
NEW_TAB_TIP = "The New tab: what you can make, from any tab (Ctrl+N)"
# File's other keys and Edit's (part 2): each runs the shown panel's row of its role,
# but Ctrl+N, which opens the New tab on every panel
NEW_KEYS, OPEN_KEYS, RELOAD_KEYS = "Ctrl+N", "Ctrl+O", "F5"
EDIT_KEYS = (("undo", ("Ctrl+Z",)), ("redo", ("Ctrl+Y", "Ctrl+Shift+Z")),
             ("duplicate", ("Ctrl+D",)), ("delete", ("Del",)))
ROLE_KEYS = filemenu.ROLE_KEYS      # one table, read by the right-click menus too (core/rightclick.py)
NOTHING_TO_EDIT = "Nothing to edit in this tab"
NOTHING_UNSAVED = "Nothing is unsaved in any tab"
UNSAVED_SECONDS = 1          # how often the line along the bottom asks the panel shown
USE_GITHUB = "Use GitHub for projects"    # the Project menu's tick (core/githubuse.py)

class _Placeholder(QWidget):
    """Shown in place of a panel that could not be loaded."""

    def __init__(self, title, detail):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignTop)
        head = QLabel(f"<b>{title}</b> could not be opened")
        body = QLabel(detail)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(head)
        lay.addWidget(body)


class PanelMenus:
    """File, Edit, their keys and the two lines along the bottom, for the panel of one
    window: `current_pid()` names it. The main window (the tab shown there) and a panel
    popped out into a window of its own (`shell/popout.py`, its one panel) both take these,
    so each window's File, Edit, keys, Save and lines act on its own panel: the keys are
    each window's own actions (`Qt.WindowShortcut`), which Qt runs only in the window that
    is active, and each asks `current_pid()` afresh when pressed."""

    def _build_lines(self):
        # One line under the panels for what a Folders entry or the setup window did.
        # Always shown, empty or not (`_bar_shown`, item 14): its room is kept so no
        # panel jumps when a line comes; a line stays for LINE_SECONDS.
        self._line = Elided()
        bar = self.statusBar()
        bar.setSizeGripEnabled(False)
        bar.addWidget(self._line, 1)
        # and, beside it, what the panel shown holds unsaved and the File row that saves it; asked every UNSAVED_SECONDS
        self._unsaved_line = Elided()
        bar.addWidget(self._unsaved_line, 1)
        self._unsaved_line.hide()
        self._unsaved_timer = QTimer(self)
        self._unsaved_timer.setInterval(UNSAVED_SECONDS * 1000)
        self._unsaved_timer.timeout.connect(self.show_unsaved)
        self._line_of, self._line_new = None, False
        self._line_timer = QTimer(self)
        self._line_timer.setSingleShot(True)
        self._line_timer.setInterval(LINE_SECONDS * 1000)
        self._line_timer.timeout.connect(self.clear_line)

    # ---- the File menu ----------------------------------------------------------
    def _build_file(self):
        """File, first in the bar: the rows the panel shown offers through the
        `filemenu` service, made again whenever it is opened, a panel is shown or a
        panel says its rows changed; after a line, "Save everything not saved". The
        three keys are the window's own actions, never a row's: each asks the panel
        shown for its row afresh, so a key is never stale, and a greyed row's key
        says why on the line along the bottom instead of doing nothing."""
        self.filemenu = self.services.get("filemenu")
        self.file_menu = self.menuBar().addMenu("&File")
        self.file_menu.setToolTipsVisible(True)
        self.file_menu.aboutToShow.connect(self.fill_file)
        self._file_keys = []
        for keys, run in ((SAVE_KEYS, lambda: self.run_key("save")),
                          (SAVE_AS_KEYS, lambda: self.run_key("save_as")),
                          (SAVE_ALL_KEYS, self.save_everything),
                          (NEW_KEYS, lambda: self.run_key("new")),
                          (OPEN_KEYS, lambda: self.run_key("open")),
                          (RELOAD_KEYS, lambda: self.run_key("reload"))):
            act = QAction(self)
            act.setShortcut(QKeySequence(keys))
            act.setShortcutContext(Qt.WindowShortcut)
            act.triggered.connect(lambda _c=False, r=run: r())
            self.addAction(act)
            self._file_keys.append(act)
        self._listen_file()
        self.fill_file()

    def _file_changed(self, pid):
        if pid is None or pid == self.current_pid():
            self.fill_file()

    def file_rows(self):
        """[Row or None] File shows above its last line, for the panel shown."""
        if self.filemenu is None:
            return []
        pid = self.current_pid()
        rows = self.filemenu.rows(pid) if pid else []
        # the window's own Open a file…, on every tab (step 14, his item 4; a popped-out window's is the main's)
        host = getattr(self, "main", self)
        if hasattr(host, "open_file_row"):
            rows = filemenu.with_open(rows, host.open_file_row())
        # the tool panes shown, after the tab's, each under its own heading (shell/toolpanes.py)
        return rows + (self.tool_file_rows() if hasattr(self, "tool_file_rows") else [])

    @staticmethod
    def _keyed(row):
        keys = ROLE_KEYS.get(row.role)
        if not keys:
            return row.words
        return f"{row.words}\t{QKeySequence(keys).toString(QKeySequence.NativeText)}"

    def _add_save_all(self, m):
        waiting = self._pending()
        keys = QKeySequence(SAVE_ALL_KEYS).toString(QKeySequence.NativeText)
        act = m.addAction(f"{SAVE_ALL}\t{keys}")
        act.setEnabled(bool(waiting))
        act.setToolTip(self._unsaved_said(waiting) if waiting else NOTHING_UNSAVED)
        act.triggered.connect(lambda _c=False: self.save_everything())
        self._file_actions[SAVE_ALL] = act

    def _add_new_tab(self, m, first):
        """File's first row, New tab… with Ctrl+N beside it, when the window can open the New
        tab (a popped-out window asks the main window, as its Ctrl+N does). It is part of
        the New section: a line follows it unless the panel's own first row is a New row."""
        host = getattr(self, "main", self)
        if not hasattr(host, "open_new_tab"):
            return
        keys = QKeySequence(NEW_KEYS).toString(QKeySequence.NativeText)
        act = m.addAction(f"{NEW_TAB}\t{keys}")
        act.setToolTip(NEW_TAB_TIP)
        act.triggered.connect(lambda _c=False: self.run_key("new"))
        self._file_actions[NEW_TAB] = act
        mine = first is not None and not first.heading and (first.role == "new" or first.submenu == "new")
        if first is not None and not mine:
            m.addSeparator()

    def _add_row(self, m, row, actions):
        """One row of File or Edit: a small heading, or an action."""
        if row.heading:
            m.addSection(row.words)
            return
        rows = self.new_rows() if row.submenu == "new" and hasattr(self, "new_rows") else None
        if isinstance(row.submenu, tuple):        # a panel's own submenu (a new NPC's Export ▸)
            rows = list(row.submenu)
        if rows:
            sub = m.addMenu(row.words.replace(" \u25b8", ""))      # Qt draws the menu's own arrow
            sub.setToolTipsVisible(True)
            for a in rows:
                if a is None:                     # a line between rows
                    sub.addSeparator()
                elif getattr(a, "heading", False):        # a small heading over the rows after it (step 11)
                    sub.addSection(a.text())
                else:
                    sub.addAction(a)
            sub.menuAction().setToolTip(row.tip or row.words)
            actions[row.words] = sub.menuAction()
            return
        act = m.addAction(self._keyed(row))
        act.setEnabled(row.enabled)
        act.setToolTip(row.tip or row.words)
        act.triggered.connect(lambda _c=False, r=row: self._run_row(r))
        actions[row.words] = act

    def fill_file(self):
        """Make File again from what the panel shown offers now."""
        m = self.file_menu
        m.clear()
        self._file_actions = {}
        placed = False                       # a panel that lays File out says where Save everything goes
        rows = self.file_rows()
        self._add_new_tab(m, rows[0] if rows else None)
        for row in rows:
            if row is None:
                m.addSeparator()
                continue
            if row.role == "save_all":
                self._add_save_all(m)
                placed = True
                continue
            self._add_row(m, row, self._file_actions)
        if not placed:
            if m.actions():
                m.addSeparator()
            self._add_save_all(m)
        self.show_unsaved()
        self.fill_edit()

    def file_words(self):
        """The words of File's rows as shown, the line between them as "-", for a test."""
        return [a.text().split("\t")[0] if not a.isSeparator() else (a.text() or "-") for a in self.file_menu.actions()]

    def _run_row(self, row):
        """Run a row of File or Edit, then File again. A row of File's Save section that
        leaves the panel with nothing unsaved where it held some says so on the line along
        the bottom,
        whether it came from File, the top bar's Save or a key: a row clicked in File once
        said nothing, and the status bar stayed empty after "Saved as …" in the panel."""
        pid = self.current_pid()
        saving = row.section == "save"            # File's Save section; Edit's rows are "edit"
        before = [w for _t, ws, *_ in self.tab_pending(pid) for w in ws] if saving and pid else []
        host = getattr(self, "main", self)        # a popped-out window: the main window hears the panel
        said = getattr(host, "_panel_lines", 0)
        row.run()
        if before and not self.tab_pending(pid) and getattr(host, "_panel_lines", 0) == said:
            # the panel's work is written: said on the status bar whatever tab of it is shown
            self.say("Saved: " + "; ".join(before) + ".")
        self.fill_file()

    def run_key(self, role):
        """A key of File or Edit: the panel shown's row of that role, as it is now.
        Greyed, the line along the bottom says why; none, it says File has none."""
        if role == "new":                  # Ctrl+N, on every panel: the New tab
            host = getattr(self, "main", self)    # a popped-out window: the main window's New tab
            if hasattr(host, "open_new_tab"):
                got = host.open_new_tab()
                if host is not self:
                    host.raise_()
                    host.activateWindow()
                return got
        row = next((r for r in self.file_rows() + self.edit_rows() if r is not None and r.role == role), None)
        if row is None:
            keys = ROLE_KEYS.get(role, role)
            does = {"save": "saves", "save_as": "saves"}.get(role, "does")
            return self.say(f"{keys} {does} nothing here: this tab has nothing of its own in File.")
        if not row.enabled:
            return self.say(f"{row.words}: {row.tip}" if row.tip else f"{row.words} cannot be done now.")
        self._run_row(row)
        return row.words

    # ---- the Edit menu -----------------------------------------------------------
    def _build_edit(self):
        """Edit, after File: the Edit rows the panel shown offers, made again with File.
        Its keys are the window's own actions, bound only while the panel shown offers
        a row of their role (`_edit_keys_for`)."""
        self.edit_menu = self.menuBar().addMenu("&Edit")
        self.edit_menu.setToolTipsVisible(True)
        self.edit_menu.aboutToShow.connect(self.fill_edit)
        self._edit_keys = {}
        for role, keys in EDIT_KEYS:
            act = QAction(self)
            act.setShortcuts([QKeySequence(k) for k in keys])
            act.setShortcutContext(Qt.WindowShortcut)
            act.setEnabled(False)
            act.triggered.connect(lambda _c=False, r=role: self.run_key(r))
            self.addAction(act)
            self._edit_keys[role] = act
        self.fill_edit()

    def edit_rows(self):
        """[Row or None] Edit shows for the panel shown."""
        if self.filemenu is None:
            return []
        pid = self.current_pid()
        return self.filemenu.edit_rows(pid) if pid else []

    def fill_edit(self):
        """Make Edit again from what the panel shown offers now, and bind its keys."""
        if not hasattr(self, "edit_menu"):
            return                       # File is filled once before Edit is made
        m = self.edit_menu
        m.clear()
        self._edit_actions = {}
        rows = self.edit_rows()
        for row in rows:
            if row is None:
                m.addSeparator()
                continue
            self._add_row(m, row, self._edit_actions)
        if not m.actions():
            m.addAction(NOTHING_TO_EDIT).setEnabled(False)
        self._edit_keys_for(rows)

    def _edit_keys_for(self, rows):
        roles = {r.role for r in rows if r is not None}
        for role, act in self._edit_keys.items():
            act.setEnabled(role in roles)

    def edit_words(self):
        """The words of Edit's rows as shown, the line between them as "-", for a test."""
        return [a.text().split("\t")[0] if not a.isSeparator() else (a.text() or "-") for a in self.edit_menu.actions()]

    def _pending(self):
        unsaved = self.services.get("unsaved")
        return unsaved.pending() if unsaved is not None else []

    def _unsaved_said(self, waiting):
        return self.services["unsaved"].said(waiting)

    def save_everything(self):
        """File ▸ Save everything not saved: every panel's unsaved work, as the
        window's close question's Save all does. What was not written is told."""
        unsaved = self.services.get("unsaved")
        waiting = self._pending()
        if not waiting:
            self.say(NOTHING_UNSAVED + ".")
            return []
        failed = unsaved.save_all(waiting)
        if failed:
            self.tell("Not everything was saved", "\n".join(failed))
        else:
            self.say("Saved: " + "; ".join(t for t, *_ in waiting) + ".")
        self.fill_file()
        return failed

    def unsaved_text(self):
        """The line along the bottom for the panel shown: what it holds unsaved and
        the File row that saves it, or "" when it holds nothing."""
        if self.filemenu is None:
            return ""
        pid = self.current_pid()
        what = self.filemenu.unsaved(pid) if pid else []
        if not what:
            return ""
        main = self.filemenu.row(pid, "save")
        if main is not None:
            how = f"File \u25b8 {main.words} ({SAVE_KEYS})"
        else:
            how = f"File \u25b8 {SAVE_ALL} ({SAVE_ALL_KEYS})"
        return "Not saved: " + "; ".join(what) + " \u00b7 " + how

    def show_unsaved(self):
        """Put the line along the bottom right for the panel shown now."""
        text = self.unsaved_text()
        self._unsaved_line.setText(text)
        self._unsaved_line.setVisible(bool(text))
        self._bar_shown()
        self.show_frame()
        if (self.filemenu is not None or self.services.get("unsaved") is not None) \
                and not self._unsaved_timer.isActive():
            self._unsaved_timer.start()

    def _bar_shown(self):
        # always shown, its room kept even with nothing to say, so the panels above never jump
        # when a line comes and goes
        self.statusBar().setVisible(True)

    # ---- the one line under the panels ------------------------------------------
    def say(self, text):
        """Show one line under the panels (cut in the middle to the room there is, the
        whole of it in its tooltip) for `LINE_SECONDS`, or until the next. Returns it."""
        self._line.setText(text)
        self._line.show()
        self.statusBar().show()
        self._line_timer.start()
        self._line_of = None               # the tab it belongs to: `_panel_said` names one; none, the tab shown now
        self._line_new = True              # said by what is being done now, until the window next waits for him
        QTimer.singleShot(0, self._line_settled)
        return text

    def _line_settled(self):
        self._line_new = False

    def _line_left(self, pid):
        """Another tab, `pid`, is about to be shown: the line said for the one left goes with it. It stays when it is that tab's own,
        when what is being done now said it (a hand-off that says what it did, then shows the tab), and when it
        says something was not done (`_REFUSED`): that is read before it goes, `LINE_SECONDS` as ever."""
        if self._line_new or (self._line_of is not None and self._line_of == pid) \
                or self._line.text().startswith(_REFUSED):
            return
        self.clear_line()

    def clear_line(self):
        self._line_timer.stop()
        self._line.setText("")



class MainWindow(Frame, PanelMenus, QMainWindow):
    def __init__(self, services=None):
        super().__init__()
        gcwindow.install()               # cycles collected on this thread only (core/gcwindow.py)
        self.setWindowTitle("AC Toolkit")
        self.setWindowIcon(appicon.load())    # also set app-wide at startup (app.py)
        self.resize(1280, 820)
        # named and checked (core/services.py): a name the toolkit does not make is refused here
        self.services = services if isinstance(services, Services) else Services(services)
        self.specs, self.errors = discover()
        self._pages = {}                      # spec.id -> index in the stack
        # read once, so a suite's stand-ins added before the window is made count (`WHOLE_PANELS`)
        self.whole = tuple(WHOLE_PANELS)
        self.stack = Stack()              # a panel scrolls; none sets the window's least size

        self.build_frame()                # the top bar, icon bar, middle and shared panes
        self.setCentralWidget(self.middle)
        # A window's native surface is raster until an OpenGL widget is put in
        # it; putting the first one into a window already showing makes Qt
        # destroy that window and make it again - on Windows it closes and
        # reopens. So when a panel draws with OpenGL, a hidden OpenGL widget
        # goes in now, before the window is shown, and the window is made an
        # OpenGL one from the start. No panel's code is imported for it.
        self.gl_anchor = None
        if any(spec.uses_opengl for spec in self.specs):
            from PySide6.QtOpenGLWidgets import QOpenGLWidget
            self.gl_anchor = QOpenGLWidget(self.middle)
            self.gl_anchor.setFixedSize(1, 1)
            self.gl_anchor.hide()

        self._build_lines()
        self._build_drafts_line()         # last time's unsaved weenie edits, one line (step 14, item 12)


        self._build_menu()
        # Silent persistence: size and layout come back as they were left, without
        # the user ever being asked.
        self.restore_view()
        handoff = self.services.get("handoff")
        if handoff is not None:
            handoff.set_opener(self.show_panel)
            handoff.set_installed(spec.id for spec in self.specs)
            handoff.accept_outline(self.outline_sent)      # a weenie's tab on Outline (piece 3)
            handoff.accept_weenie_windows(self.new_weenie, self.rename_weenie)    # piece 4
            handoff.accept_new_npc(self.new_npc_sent)      # the Quest builder's NPC: a tab (step 4)
            handoff.accept_new_weenie_for(self.new_weenie_for)   # a Quest tab's role card's New…
            handoff.accept_open_quest(self.quest_row_sent)  # Files to write's quest row: a Quest row tab (step 7)
            handoff.accept_close_tab(self.close_tab)        # a tab asking to be closed: the x button's own path
            handoff.accept_open_event(self.event_sent)      # Events and signals' event: an Event tab (step 7)
            handoff.accept_open_treasure(self.treasure_sent)  # a weenie tab's References: a Treasure table tab (step 8)
            handoff.accept_open_recipe(self.recipe_sent)    # a weenie tab's References: a Recipe tab (step 9)
            handoff.accept_open_landblock_tab(self.landblock_sent)   # the Plan's Other things: a landblock tab
            handoff.accept_open_library(self.library_sent)  # the Library pane's items (step 13)
            handoff.accept_preview_library(self.library_preview)   # its one click: the preview tab
            handoff.accept_copy_library(self.library_copy)  # Make project copy on a Library landblock (right click)
            handoff.accept_use_on_weenies(self.use_on_weenies)  # a Treasure table tab's Use on the open weenie (step 8)
            handoff.accept_wear_tab(self.wear_sent)         # a weenie tab's Edit appearance: the Appearance editor's tab (step 10)
            handoff.provide_weenie_tabs(self.weenie_tabs)   # its Save: which weenie tabs are open
            handoff.accept_look_to(self.look_to)            # the look put on the one it came from
            handoff.accept_look_reopen(self.look_reopen)    # or on it opened again
            handoff.accept_weenie_sent(self.weenie_sent)    # a weenie by WCID or file: a weenie tab (step 14)
            handoff.accept_new_weenie_look(self.new_weenie_look)    # a template's New weenie…: the New weenie window
            handoff.provide_weenie_tab_call(self.weenie_tab_call)   # a look or layers with no tab claiming them
            handoff.accept_to_place_tab(self.to_place_sent)  # Place in the Landblock editor…: a landblock tab
            handoff.provide_open_encounter_tab(self.open_encounter)   # its Load: the Scripted fight tab's

        if self.specs:
            # Every start opens on Home: the tab that starts a project or
            # shows where it is. Without that panel, the first.
            whole = [s for s in self.specs if s.id in self.whole] or self.specs
            row = next((i for i, s in enumerate(whole) if s.id == START_PANEL), 0)
            self.open_panel(whole[row].id)
        else:
            self.stack.addWidget(_Placeholder("No panels", "Nothing is installed."))
        self.offer_drafts()               # "N weenies have unsaved edits from last time" (step 14, item 12)

    def _build_menu(self):
        """File first (the panel shown's New, Open and Save), Edit, View (the panes,
        Reset to the default view and the theme), Folders, Project, Tools and Help."""
        self._build_file()
        self._build_edit()
        # View (shell/frame.py): the ticked list of panes, Reset to the default view, the theme
        self.view_menu = self.menuBar().addMenu("&View")
        self.build_view(self.view_menu, theme)
        self.folders_menu = None
        self.tell = self._tell
        self.ask_unsaved = self._ask_unsaved
        self.places = self.services.get("places")
        if self.places is not None:
            self.ask_file = self._ask_file
            self.ask_folder = self._ask_folder
            self.confirm = self._confirm
            self.ask_empty_base = self._ask_empty_base
            self.ask_setup = self._ask_setup
            self.folders_menu = self.menuBar().addMenu("&Folders")
            self.folders_menu.setToolTipsVisible(True)
            self.places.listen(self._places_changed)
            self.fill_folders()
        # The Decal link file (`core/decallink.py`): a write that failed is said once in
        # the line under the panels, never a dialog; the start-up write has happened already.
        from core import decallink
        self._decal_said = ""
        decallink.listen(self._decal_changed)
        self._decal_changed()
        self.project_menu = None
        self.ask_blocks = self._ask_blocks
        self._blocks_offered = False
        self.projects = self.services.get("projects")
        if self.projects is not None:
            self.project_menu = self.menuBar().addMenu("&Project")
            self.project_menu.setToolTipsVisible(True)
            self.projects.listen(self._project_changed)
            self.github = self.services.get("github")
            if self.github is not None:
                self.github.listen(self._github_changed)
            self.fill_project()
            self.move_old_templates()
        # Tools: the tools that are panels today, each opening its whole panel as a tab
        self.build_tools()
        # Help: the confirmation prompts that can be turned off, each turned back on
        # here. The searchable help he
        # plans goes in this menu.
        self.help_menu = self.menuBar().addMenu("&Help")
        self.help_menu.setToolTipsVisible(True)
        prompts.listen(self._questions_changed)
        self.fill_settings()

    def current_pid(self):
        """The id of the panel shown, or None: never a panel popped out, which its own
        window's File, Edit, Save and lines follow (`shell/popout.py`)."""
        idx = self.stack.currentIndex()
        pid = next((pid for pid, i in self._pages.items() if i == idx), None)
        return None if pid in self.popped else pid

    def _listen_file(self):
        if self.filemenu is not None:
            self.filemenu.listen(self._file_heard)
            self.filemenu.listen_said(self._panel_said)

    def _file_heard(self, pid):
        """A panel's rows changed: this window's File again if it is the panel shown,
        and a popped-out panel's own window's if it is that one."""
        self._file_changed(pid)
        for pop in list(self.popped.values()):
            pop._file_changed(pid)

    def _panel_said(self, pid, text):
        """What a panel says after a save, on the status bar's line, whichever of the
        panel's own tabs is showing (`filemenu.say`); a panel popped out says it in its
        own window, where he saved."""
        if not text:
            return
        self._panel_lines = getattr(self, "_panel_lines", 0) + 1   # its own line wins over "Saved: …"
        if pid in self.popped:
            self.popped[pid].say(text)
        else:
            self.say(text)
            self._line_of = pid

    # ---- the Help menu --------------------------------------------------------
    def _questions_changed(self):
        # after the click that changed it has returned: the menu is not rebuilt
        # under its own action
        QTimer.singleShot(0, self.fill_settings)

    def fill_settings(self):
        """Confirmation prompts ▸ one row a prompt a panel can stop showing, ticked
        while it is on; clicking a row turns it on or off. "Turn every prompt on" is
        lit while one is off, "Turn every prompt off" while one is on."""
        m = self.help_menu
        m.clear()
        sub = m.addMenu(QUESTIONS)
        sub.setToolTipsVisible(True)
        self.question_actions = {}
        for key, label in prompts.NAMES.items():
            act = sub.addAction(label)
            act.setCheckable(True)
            act.setChecked(prompts.asked(key))
            act.setToolTip("Ticked: the explanation is shown. Unticked: it is off - it is not shown."
                           if key in prompts.NOTES else
                           "Ticked: the prompt is on. Unticked: it is off - it is not shown, and the answer is yes.")
            act.triggered.connect(lambda on, k=key: prompts.set_asked(k, on))
            self.question_actions[key] = act
        sub.addSeparator()
        self.ask_all_action = sub.addAction(ASK_ALL)
        self.ask_all_action.setEnabled(not all(prompts.asked(k) for k in prompts.NAMES))
        self.ask_all_action.triggered.connect(
            lambda _c=False: [prompts.set_asked(k, True) for k in prompts.NAMES if not prompts.asked(k)])
        self.ask_none_action = sub.addAction(ASK_NONE)
        self.ask_none_action.setEnabled(any(prompts.asked(k) for k in prompts.NAMES))
        self.ask_none_action.triggered.connect(
            lambda _c=False: [prompts.set_asked(k, False) for k in prompts.NAMES if prompts.asked(k)])
        m.addSeparator()
        self.reset_action = m.addAction(RESET)
        self.reset_action.setToolTip("Clear the toolkit's settings, project list and caches, keeping a backup, "
                                     "so the next start is a first run. Your own files are not touched.")
        self.reset_action.triggered.connect(lambda _c=False: self.reset_to_fresh())
        m.addSeparator()
        self.about_action = m.addAction(ABOUT)
        self.about_action.setToolTip(f"AC Toolkit {version.VERSION}")
        self.about_action.triggered.connect(lambda _c=False: self.show_about())

    def about_box(self):
        """Help ▸ "About AC Toolkit": the version (`core/version.py`), the licence and the public repo."""
        box = QMessageBox(QMessageBox.Information, ABOUT, version.about_text().replace(
            version.REPO_URL, f'<a href="{version.REPO_URL}">{version.REPO_URL}</a>'), QMessageBox.Ok, self)
        box.setTextFormat(Qt.RichText)
        box.setTextInteractionFlags(Qt.TextBrowserInteraction)
        return box

    def show_about(self):
        self.about_box().exec()

    def reset_to_fresh(self):
        """Help ▸ "Reset to a fresh install…" (`core/reset.py`): asked every time, after
        any unsaved work has been dealt with; then the program ends without writing a
        setting. Returns what was done, or why nothing was."""
        if not self.may_close():
            return "Not reset: there is unsaved work"
        plan = reset.plan()
        if not self.ask_reset(plan.said()):
            return "Not reset"
        try:
            done = reset.run(plan)
        except reset.ResetError as err:
            self.tell("Not reset", str(err))
            return str(err)
        self.tell("Reset", "The toolkit is reset:\n\n" + "\n".join(done)
                  + f"\n\nThe backup is in {plan.backup}.\n\nThe toolkit closes now; start it again.")
        self.end_now()
        return "Reset: " + "; ".join(done)

    def ask_reset(self, text):
        box = prompts.warning_box(self, RESET.rstrip("…"), text, QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        return box.exec() == QMessageBox.Yes

    def end_now(self):
        """End the program with nothing written on the way out (closing in the usual
        way would save the window's size into the settings just cleared)."""
        os._exit(0)

    # ---- the Project menu -------------------------------------------------------
    def _project_changed(self, _what):
        self.fill_project()

    def _github_changed(self, _what):
        # after the click that changed it has returned: the menu is not made again
        # under its own action (as the Help menu does)
        QTimer.singleShot(0, self.fill_project)

    def fill_project(self):
        """The Project menu: "Project tab…", "New project…", "Overall project
        ranges…", "Project folders", "Use GitHub for projects" (when there is a github service),
        one line, then a greyed "PROJECTS" heading, then "No project" and every project, the current one ticked."""
        m = self.project_menu
        m.clear()
        current = self.projects.current()
        self._project_actions = {}
        if getattr(self, "_project_group", None) is not None:
            self._project_group.deleteLater()
        group = self._project_group = QActionGroup(m)
        group.setExclusive(True)
        manage = m.addAction("Project tab\u2026")
        manage.setToolTip("Make, change and look through projects: their folders and WCID ranges")
        manage.triggered.connect(lambda _c=False: self.show_panel("projects"))
        self._project_actions["manage"] = manage
        newp = m.addAction("New project\u2026")     # here and no longer File \u25b8 New \u25b8 Project\u2026
        newp.setToolTip("A new project: the Project tab opens and asks for its name")
        newp.triggered.connect(lambda _c=False: self.new_project())
        self._project_actions["new"] = newp
        blocks = m.addAction(projectblocks.MENU_ROW)     # what new projects are given
        blocks.setToolTip("The ranges every new project gets a block of numbers from, and each block's size")
        blocks.triggered.connect(lambda _c=False: self.set_project_blocks())
        self._project_actions["blocks"] = blocks
        handoff = self.services.get("handoff")
        if handoff is not None:
            # the Project panel's whole Folders drop-down here, "available for
            # all panels": each row shows the Project panel and does it there, for the
            # current project (core/handoff.py, FOLDER_ROWS)
            folders = m.addMenu("Project folders")      # not "Folders": that is the menu bar's own
            folders.setToolTipsVisible(True)
            for key, words, tip in handoff_mod.FOLDER_ROWS:
                act = folders.addAction(words)
                act.setToolTip(tip)
                act.triggered.connect(lambda _c=False, k=key: self._folder_row(handoff, k))
                self._project_actions["folders " + key] = act
            self._project_actions["folders"] = folders
        github = getattr(self, "github", None)
        if github is not None:
            # his: "github should be turned on in the projects menu at the very top bar";
            # off, the GitHub pane holds only its line and this same switch, and no request can be made
            use = m.addAction(USE_GITHUB)
            use.setCheckable(True)
            use.setChecked(github.enabled())
            use.setToolTip("Show the GitHub pane's rows (the icon bar's GitHub), to sign in to GitHub. "
                           "Off, nothing is sent to GitHub")
            use.triggered.connect(lambda on=False: self.github.set_enabled(on))
            self._project_actions["github"] = use
        m.addSeparator()
        heading = m.addAction("PROJECTS")       # a greyed heading, not in the group
        heading.setEnabled(False)
        self._project_actions["heading"] = heading
        none = m.addAction("No project")
        none.setCheckable(True)
        none.setChecked(current is None)
        none.setToolTip("No tab saves into a project: each asks where")
        none.triggered.connect(lambda _c=False: self.projects.set_current(None))
        group.addAction(none)
        self._project_actions[None] = none
        for p in self.projects.registry.projects:
            act = m.addAction(p.name.replace("&", "&&"))
            act.setCheckable(True)
            act.setChecked(p.name == current)
            act.setToolTip(f"Every tab saves new things into {p.name}: its folders and its ranges")
            act.triggered.connect(lambda _c=False, n=p.name: self.projects.set_current(n))
            group.addAction(act)
            self._project_actions[p.name] = act
        m.setTitle("&Project")      # plain: the picker beside it names the project

    def _folder_row(self, handoff, key):
        """Project ▸ Folders ▸ a row: done by the Project panel; a sentence back (it could
        not be opened) is said under the panels."""
        said = handoff.send_folder_action(key)
        if said:
            self.say(said)

    def new_project(self):
        """Project ▸ New project…: the Project panel is shown (built first if it
        has not been) and its own "New project…" run through the handoff, so no panel's
        code is imported here; the project it makes becomes current as there. Without
        the handoff, the panel is only shown."""
        handoff = self.services.get("handoff")
        if handoff is None:
            return self.show_panel("projects")
        return handoff.send_new_project()

    def move_old_templates(self):
        """A template project the user already had: its template files are put in the
        templates folder in Documents, once, on the first start after the update
        (`core.templateproject.move_old`), and the line under the panels says where they
        went; never a dialog. Returns the line, or "" when nothing moved."""
        from core import templateproject
        said = templateproject.move_old(self.projects)
        if said:
            self.say(said)
        return said

    def _decal_changed(self):
        """Say the Decal link file's failure in the line, unless it is the sentence
        said last; a write that worked forgets it, so a later failure is said again."""
        from core import decallink
        sentence = decallink.take_problem()
        if not sentence:
            self._decal_said = ""
        elif sentence != self._decal_said:
            self._decal_said = sentence
            self.say(sentence)

    # ---- the Folders menu -------------------------------------------------------
    def _ask_file(self, title, start, filter_):
        return QFileDialog.getOpenFileName(self, title, start, filter_)[0]

    def _ask_folder(self, title, start):
        return QFileDialog.getExistingDirectory(self, title, start)

    def _confirm(self, title, text):
        return QMessageBox.question(self, title, text, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def _ask_empty_base(self, title, text):
        """A Base ACE folder that holds no SQL ACE-World's: whether to keep it
        (True) or choose again (False)."""
        box = prompts.warning_box(self, title, text)
        again = box.addButton("Choose again", QMessageBox.AcceptRole)
        box.addButton("Keep it", QMessageBox.RejectRole)
        box.setDefaultButton(again)
        box.exec()
        return box.clickedButton() is not again

    def _places_changed(self, _key):
        self.fill_folders()

    def fill_folders(self):
        """The main places (`places.MAIN`), then "Other folders (optional)" (`places.OTHER`),
        "Set up folders…" and "Forget" for those set."""
        from core import places as P
        m = self.folders_menu
        m.clear()
        self._place_actions = {}
        self._place_menus = []            # PySide would delete a submenu its local outlived
        for key in P.MAIN:
            self._place_entry(m, P.BY_KEY[key])
        other = m.addMenu(P.OTHER_TITLE)
        other.setToolTipsVisible(True)
        other.menuAction().setToolTip(P.OTHER_TIP)
        self._place_menus.append(other)
        self._place_actions["other"] = other.menuAction()
        for key in P.OTHER:
            place = P.BY_KEY[key]
            if key in P.SEVERAL and key != P.BASEACE:
                self._fill_list_place(other, place)
            else:
                self._place_entry(other, place)
        if self.places.baseace.folders:
            act = other.addAction("Base ACE folder: add another after it…")
            act.triggered.connect(lambda _c=False: self._pick_place(P.BASEACE, add=True))
            self._place_actions["baseace+"] = act
            act = other.addAction("Base ACE folder: look again")
            act.setToolTip("Look through the Base ACE folders again, after they changed on disk")
            act.triggered.connect(lambda _c=False: self.look_again())
            self._place_actions["baseace again"] = act
        m.addSeparator()
        act = m.addAction("Set up folders…")
        act.setToolTip("The client's dats, the server's content folder and the clothing mod's folder "
                       "in one window")
        act.triggered.connect(lambda _c=False: self.set_up_folders())
        self._place_actions["setup"] = act
        held = [p for p in P.PLACES
                if self.places.stored(p.key) and (p.key not in P.SEVERAL or p.key == P.BASEACE)]
        if held:
            m.addSeparator()
            forget = m.addMenu("Forget")
            for place in held:
                act = forget.addAction(place.label)
                act.setToolTip(self.places.stored(place.key))
                act.triggered.connect(lambda _c=False, k=place.key: self.forget_place(k))
                self._place_actions["forget " + place.key] = act

    ROW_ROOM = 46                        # a path in a menu row is cut in the middle past this

    def _place_entry(self, m, place):
        """One place's entry. The path is in the row, cut in the middle when long, whole in
        the tip, in the system's own slashes. Ticked only when the place was set: a default
        or a found one reads "(default: <path>)" / "(found: <path>)", unticked."""
        from core import places as P
        value = self.places.get(place.key)
        how = self.places.how(place.key)
        every = [os.path.normpath(f) for f in self.places.all(place.key)]
        shown = os.path.normpath(value) if value else ""
        if how == "set" and shown:
            text = f"{place.label}: {P.short(shown, self.ROW_ROOM)}"
            if len(every) > 1:
                text += f" (+{len(every) - 1} more)"
        elif shown:
            word = "default" if place.key == P.MOD else "found"
            text = f"{place.label} ({word}: {P.short(shown, self.ROW_ROOM)})"
        else:
            text = place.label
        act = m.addAction(text)
        act.setCheckable(True)
        act.setChecked(how == "set")
        tip = "\n".join(every) if every else "Not set"
        if how == "found":
            tip = ("Default, not chosen: " if place.key == P.MOD else "Found, not set: ") + tip
        if place.key == P.BASEACE and every:
            tip += "\n" + self.places.baseace.found().said()
        act.setToolTip(f"{tip}\n\n{place.about}")
        act.setStatusTip(shown or "Not set")
        act.triggered.connect(lambda _c=False, k=place.key: self._pick_place(k))
        self._place_actions[place.key] = act

    # ---- the first-run prompt ----------------------------------------------------
    def first_run(self):
        """Offer the setup window while no server content folder is set, whatever was
        found (`Places.needs_setup`), once a run whatever the answer. Returns whether it
        was offered. `app.main` calls it after the window shows."""
        if self.places is None or getattr(self.places, "setup_offered", False):
            return False
        if not self.places.needs_setup():
            return False
        self.places.setup_offered = True          # never twice in one run
        self.set_up_folders()
        return True

    def first_blocks(self):
        """Overall project ranges, asked once on the first start with no answer saved
        (`core/projectblocks.py`), once a run at most. Returns whether it
        was asked. `start_questions` calls it after `first_run`; building the window never
        does, so no suite meets it unasked."""
        if self.projects is None or self._blocks_offered or projectblocks.answer() is not None:
            return False
        self._blocks_offered = True
        self.set_project_blocks()
        return True

    def start_questions(self):
        """What `app.main` asks once the window shows: the folders, then the new project
        ranges, one after the other, never two windows at once."""
        self.first_run()
        self.first_blocks()

    def set_project_blocks(self):
        """Project \u25b8 Overall project ranges\u2026 (`ask_blocks`, which a test replaces): saved,
        the line says what new projects get; "Not now" changes nothing, but leaves an empty
        answer when there was none, so the start does not ask again."""
        was = projectblocks.answer()
        got = self.ask_blocks(was or {})
        if got is None:
            if was is None:
                projectblocks.save({})
            self.say(projectblocks.SKIPPED if not was else "Overall project ranges: nothing was changed.")
            return False
        projectblocks.save(got)
        self.say(projectblocks.said(got))
        return True

    def _ask_blocks(self, start):
        dlg = projectblocks.BlocksDialog(
            self, start, projectblocks.stock_tops(self.projects) if self.projects is not None else None)
        return dlg.values() if dlg.exec() else None

    def set_up_folders(self):
        """The setup window (`ask_setup`, which a test replaces): what he gave is set
        through the places service, and anything not set is said."""
        from core import places as P
        got = self.ask_setup(self.places.suggestions())
        if not got:
            self.say(SKIPPED)
            return False
        was = {k: os.path.normcase(self._in_use(k)) for k in P.MAIN}
        _done, refused = self.places.apply_setup(**got)
        if refused:
            self.tell("Set up folders", "\n".join(refused))
        changed = [P.said(k, "set", self._in_use(k)) for k in P.MAIN
                   if self._in_use(k) and os.path.normcase(self._in_use(k)) != was[k]]
        self.say(" ".join(changed) if changed else "No folder was changed.")
        self.fill_folders()
        return True

    def _in_use(self, key):
        v = self.places.get(key)
        return os.path.normpath(v) if v else ""

    def _ask_setup(self, suggested):
        from .setup import SetupDialog
        dlg = SetupDialog(self, suggested, self.ask_folder)
        return dlg.values() if dlg.exec() else None

    def _tell(self, title, text):
        QMessageBox.information(self, title, text)

    def _fill_list_place(self, m, place):
        """A place that holds a list of folders: a submenu, each folder by its last
        name (the path in its tip), "Add…" and "Forget"."""
        from core import places as P
        key = place.key
        every = self.places.all(key)
        sub = m.addMenu(place.label)
        sub.setToolTipsVisible(True)
        self._place_menus.append(sub)
        sub.menuAction().setToolTip(place.about)
        self._place_actions[key] = sub.menuAction()
        for folder in every:
            act = sub.addAction(self.places.folder_name(folder))
            act.setToolTip(folder)
            act.setEnabled(False)
        if not every:
            sub.addAction("None set").setEnabled(False)
        act = sub.addAction("Add\u2026")
        act.setToolTip(place.about)
        act.triggered.connect(lambda _c=False, k=key: self._pick_place(k, add=True))
        self._place_actions[key + "+"] = act
        if every:
            forget = sub.addMenu("Forget")
            self._place_menus.append(forget)
            for i, folder in enumerate(every):
                act = forget.addAction(self.places.folder_name(folder))
                act.setToolTip(folder)
                act.triggered.connect(lambda _c=False, k=key, f=folder: self.forget_place(k, f))
                self._place_actions[f"forget {key} {i}"] = act
            if len(every) > 1:
                act = forget.addAction("All of them")
                act.triggered.connect(lambda _c=False, k=key: self.forget_place(k))
                self._place_actions["forget " + key] = act

    def _pick_place(self, key, add=False):
        """An entry chosen: ask, and make the menu again whatever came of it, so
        an entry's tick is the place's and not the click's."""
        if not self.choose_place(key, add):
            self.fill_folders()

    def forget_place(self, key, folder=""):
        """Forget a place (or one folder of a list place) and say so in the line."""
        from core import places as P
        if folder:
            self.places.remove(key, folder)
            self.say(P.said(key, "removed", folder))
        else:
            self.places.forget(key)
            self.say(P.said(key, "forgotten"))

    def look_again(self):
        self.places.look_again()
        self.say("Base ACE folders looked through again.")

    def _folder_start(self, key):
        """Where a folder chooser opens: the folder now set (the first, for a list), else the
        server content folder's parent (nothing in the side list leads to it otherwise), else
        nothing. A default that was never chosen is not a folder set."""
        from core import places as P
        every = self.places.all(key) if key in P.SEVERAL else [self.places.stored(key)]
        if every and every[0]:
            return os.path.normpath(every[0])
        content = self.places.get(P.CONTENT)
        return os.path.dirname(os.path.normpath(content)) if content else ""

    def choose_place(self, key, add=False):
        """Ask for a place's file or folder and set it. Returns whether it was set."""
        from core import places as P
        place = P.BY_KEY[key]
        start = self.places.get(key)
        if place.kind == P.FILE:
            path = self.ask_file(place.title, os.path.dirname(start) if start else "", place.filter)
        else:
            path = self.ask_folder(place.title, self._folder_start(key))
        if not path:
            return False
        refused = P.refusal(key, path)
        if refused is not None:
            self.tell(place.title, refused)
            return False
        if key == P.BASEACE:
            from core import baseace
            found = baseace.find([path])
            if not found.any():
                meanwhile = ("The built-in library is used meanwhile." if baseace.library() is not None
                             else "Until you choose another, no Base ACE files are read.")
                if not self.ask_empty_base(place.title, f"{found.said()}\n\n{meanwhile}"):
                    return self.choose_place(key, add)
        if add:
            self.places.add(key, path)
        else:
            self.places.set(key, path)
        self.say(P.said(key, "added" if add else "set", path))
        return True

    def set_theme(self, name):
        """Switch theme now and remember it. Returns the theme actually applied."""
        from PySide6.QtWidgets import QApplication
        theme.remember(name)
        applied = theme.apply(QApplication.instance(), name)
        for n, act in getattr(self, "_theme_actions", {}).items():
            act.setChecked(n == name)
        return applied

    def _ask_unsaved(self, text):
        box = prompts.outline_warning(QMessageBox(self))
        box.setWindowTitle("Unsaved work")
        box.setText("Not saved yet:")
        box.setInformativeText(text)
        one = getattr(self, "asking_tab", False)      # a tab's question: one panel (shell/frame.py)
        save = box.addButton(TAB_SAVE if one else "Save all", QMessageBox.AcceptRole)
        drop = box.addButton(TAB_DISCARD if one else "Discard all", QMessageBox.DestructiveRole)
        back = box.addButton(CANCEL, QMessageBox.RejectRole)
        box.setDefaultButton(save)
        box.setEscapeButton(back)
        box.exec()
        return {save: "save", drop: "discard"}.get(box.clickedButton(), "cancel")

    def may_close(self):
        """Whether the window may close: with unsaved work in any panel, asked
        once (`ask_unsaved`: "save", "discard" or anything else to stay). Save
        all that leaves anything unwritten keeps the window open and says what."""
        unsaved = self.services.get("unsaved")
        if unsaved is None:
            return True
        waiting = unsaved.pending()
        if not waiting:
            return True
        choice = self.ask_unsaved(unsaved.said(waiting))
        if choice == "discard":
            unsaved.discard_all(waiting)
            return True
        if choice != "save":
            return False
        failed = unsaved.save_all(waiting)
        if failed:
            self.tell("Not closed", "Not everything was saved, so the window stays open:\n\n"
                      + "\n".join(failed))
            return False
        return True

    def closeEvent(self, event):
        if not self.may_close():
            event.ignore()
            return
        self.keep_popped()                # popped out again at the next start (shell/views.py)
        self.put_back_all()               # a panel popped out closes with the window, asked about above
        self.keep_view()
        super().closeEvent(event)

    def show_panel(self, pid):
        """Show a panel by its id, opening its tab or switching to it: for a panel
        that hands another something (core/handoff.py), and the Tools menu. A tab of
        one thing open now is shown by its id (the Quest tab an NPC goes back to, step 7);
        a panel not in `WHOLE_PANELS` (every one but the Projects tab since step 14) is not
        opened whole."""
        if pid in getattr(self, "part_tabs", {}):
            self.show_tab(pid)
            return True
        if pid not in self.whole or not any(s.id == pid for s in self.specs):
            return False
        return self.open_panel(pid)

    def open_panel(self, pid):
        """Show a panel as its tab, importing it the first time. Never raises."""
        windowlog.note(f"opened panel {pid}")    # nothing unless ACTK_WINDOW_LOG is set
        if pid in self._pages:
            self.show_tab(pid)
            return True
        spec = next((s for s in self.specs if s.id == pid), None)
        if spec is None:
            return False
        unsaved = self.services.get("unsaved")
        start = unsaved.mark() if unsaved is not None else 0
        try:
            # only what its meta.py declares, the required ones present (core/services.py)
            given = hand(spec, self.services)
        except ServiceError as exc:
            w = _Placeholder(spec.title, str(exc))
        else:
            try:
                # every panel opens whole as a tab today: none offers parts (core/panes.py)
                panes.parts_of(spec)
                factory = spec.load()
                w = factory(given)
            except Exception as exc:                  # a broken panel, not a broken app
                w = _Placeholder(spec.title, f"{type(exc).__name__}: {exc}")
                if hasattr(self, "panel_failed"):     # a warning in the dock's Problems (step 14, item 27)
                    self.panel_failed(spec.title, f"{type(exc).__name__}: {exc}")
        if unsaved is not None:
            self._unsaved_marks[pid] = range(start, unsaved.mark())
        idx = self.stack.addWidget(w)
        self._pages[pid] = idx
        self.show_tab(pid)
        return True

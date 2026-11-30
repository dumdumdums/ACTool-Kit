"""The application shell: a panel list on the left, the active panel on the right.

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
The menu itself holds the three dats, the server content folder, the mod's folder
and the staging folder (`places.MAIN`); the Weenie folder, the two lists and base ACE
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
stuff to". It lists every project, the current one ticked, then "No project",
"New project…" and "Project panel…" (which open that panel by id, as the handoff
does: no panel's code is imported; "New project…" then runs the panel's own,
through `Handoff.send_new_project`). Its title names the current project ("Project: Example"). It is
made again whenever the service says the current project or the registry changed,
wherever that was done (`Projects.listen`). Its last entry, after a line, is the tick
"Use GitHub for projects" (the `github` service, `core/githubuse.py`): off until ticked,
remembered; the Project panel hears it and shows or hides its GitHub button, and the
menu is made again when it changes anywhere.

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
Ctrl+N, Ctrl+O and F5 ("Reload from disk") are window actions like Ctrl+S, each running
the shown panel's row of its role ("new", "open", "reload"). Edit, after File, is made
the same way from the rows a panel offers as its Edit rows (`fill_edit`): Undo, Redo,
Discard changes…, Duplicate, Delete and the like. Its keys - Ctrl+Z, Ctrl+Y (and
Ctrl+Shift+Z), Ctrl+D and Delete - are window actions bound only while the panel shown
offers a row of that role (`_edit_keys_for`), so where it does not (the Project panel's
own Delete on its tables) nothing is bound twice; a text box with the focus answers
Ctrl+Z, Ctrl+Y and Delete itself first, as Qt lets it.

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
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QSplitter,
                               QVBoxLayout, QWidget)

from core import filemenu, prompts, reset, settings, theme, version, windowlog
from core.services import ServiceError, Services, hand
from core.roomy import Elided, Stack

from . import appicon
from .registry import discover


START_PANEL = "projects"     # the panel every start opens on


QUESTIONS, ASK_ALL, ASK_NONE = "Confirmation prompts", "Turn every prompt on", "Turn every prompt off"
RESET = "Reset to a fresh install…"
ABOUT = "About AC Toolkit"
SKIPPED = "Folders not set up: Folders \u25b8 Set up folders\u2026 does it whenever you like."
LINE_SECONDS = 20            # how long the main window's one line stays
# File: every save, write and export of the panel shown, each by name; the
# keys run the panel's main row, its "as…" row, and every panel's unsaved work
SAVE_KEYS, SAVE_AS_KEYS, SAVE_ALL_KEYS = "Ctrl+S", "Ctrl+Shift+S", "Ctrl+Alt+S"
SAVE_ALL = "Save everything not saved"
# File's other keys and Edit's (part 2): each runs the shown panel's row of its role
NEW_KEYS, OPEN_KEYS, RELOAD_KEYS = "Ctrl+N", "Ctrl+O", "F5"
EDIT_KEYS = (("undo", ("Ctrl+Z",)), ("redo", ("Ctrl+Y", "Ctrl+Shift+Z")),
             ("duplicate", ("Ctrl+D",)), ("delete", ("Del",)))
ROLE_KEYS = filemenu.ROLE_KEYS      # one table, read by the right-click menus too (core/rightclick.py)
NOTHING_TO_EDIT = "Nothing to edit in this panel"
NOTHING_UNSAVED = "Nothing is unsaved in any panel"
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


class MainWindow(QMainWindow):
    def __init__(self, services=None):
        super().__init__()
        self.setWindowTitle("AC Toolkit")
        self.setWindowIcon(appicon.load())    # also set app-wide at startup (app.py)
        self.resize(1280, 820)
        # Silent persistence: size and layout come back as they were left, without
        # the user ever being asked.
        settings.restore_geometry(self, "window.geometry")
        # named and checked (core/services.py): a name the toolkit does not make is refused here
        self.services = services if isinstance(services, Services) else Services(services)
        self.specs, self.errors = discover()
        self._pages = {}                      # spec.id -> index in the stack

        self.list = QListWidget()
        self.list.setMinimumWidth(120)
        self.stack = Stack()              # a panel scrolls; none sets the window's least size

        for spec in self.specs:
            item = QListWidgetItem(spec.title)
            item.setData(Qt.UserRole, spec.id)
            if spec.blurb:
                item.setToolTip(spec.blurb)
            self.list.addItem(item)
        for name, err in self.errors:
            item = QListWidgetItem(f"{name} (unavailable)")
            item.setData(Qt.UserRole, None)
            item.setToolTip(err)
            item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            self.list.addItem(item)

        split = QSplitter()
        split.addWidget(self.list)
        split.addWidget(self.stack)
        split.setStretchFactor(1, 1)
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)
        self.setCentralWidget(wrap)

        settings.restore_splitter(split, "window.split")
        split.splitterMoved.connect(
            lambda *_a: settings.keep_splitter(split, "window.split"))
        self.split = split
        # A window's native surface is raster until an OpenGL widget is put in
        # it; putting the first one into a window already showing makes Qt
        # destroy that window and make it again - on Windows it closes and
        # reopens. So when a panel draws with OpenGL, a hidden OpenGL widget
        # goes in now, before the window is shown, and the window is made an
        # OpenGL one from the start. No panel's code is imported for it.
        self.gl_anchor = None
        if any(spec.uses_opengl for spec in self.specs):
            from PySide6.QtOpenGLWidgets import QOpenGLWidget
            self.gl_anchor = QOpenGLWidget(wrap)
            self.gl_anchor.setFixedSize(1, 1)
            self.gl_anchor.hide()

        # One line under the panels for what a Folders entry or the setup window did.
        # Hidden while empty (`_bar_shown`, first from File's filling below), so no panel
        # loses height to it; shown for LINE_SECONDS.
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
        self._line_timer = QTimer(self)
        self._line_timer.setSingleShot(True)
        self._line_timer.setInterval(LINE_SECONDS * 1000)
        self._line_timer.timeout.connect(self.clear_line)

        self._build_menu()
        handoff = self.services.get("handoff")
        if handoff is not None:
            handoff.set_opener(self.show_panel)
            handoff.set_installed(spec.id for spec in self.specs)

        self.list.currentItemChanged.connect(self._changed)
        if self.specs:
            # Every start opens on the Project panel: a project is
            # what everything else is saved into. Without that panel, the first.
            row = next((i for i, s in enumerate(self.specs) if s.id == START_PANEL), 0)
            self.list.setCurrentRow(row)
        else:
            self.stack.addWidget(_Placeholder("No panels", "Nothing is installed."))

    def _build_menu(self):
        """File first (the panel shown's New, Open and Save), Edit, then a View menu
        with the theme choice, applied immediately and saved silently, Folders,
        Project and Help."""
        self._build_file()
        self._build_edit()
        view = self.menuBar().addMenu("&View")
        group = QActionGroup(self)
        group.setExclusive(True)
        current = theme.saved()
        self._theme_actions = {}
        for name in theme.THEMES:
            act = view.addAction(theme.LABELS[name])
            act.setCheckable(True)
            act.setChecked(name == current)
            act.triggered.connect(lambda _c=False, n=name: self.set_theme(n))
            group.addAction(act)
            self._theme_actions[name] = act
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
        # Help: the confirmation prompts that can be turned off, each turned back on
        # here. The searchable help he
        # plans goes in this menu.
        self.help_menu = self.menuBar().addMenu("&Help")
        self.help_menu.setToolTipsVisible(True)
        prompts.listen(self._questions_changed)
        self.fill_settings()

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
        if self.filemenu is not None:
            self.filemenu.listen(self._file_changed)
        self.fill_file()

    def current_pid(self):
        """The id of the panel shown, or None."""
        idx = self.stack.currentIndex()
        return next((pid for pid, i in self._pages.items() if i == idx), None)

    def _file_changed(self, pid):
        if pid is None or pid == self.current_pid():
            self.fill_file()

    def file_rows(self):
        """[Row or None] File shows above its last line, for the panel shown."""
        if self.filemenu is None:
            return []
        pid = self.current_pid()
        return self.filemenu.rows(pid) if pid else []

    @staticmethod
    def _keyed(row):
        keys = ROLE_KEYS.get(row.role)
        if not keys:
            return row.words
        return f"{row.words}\t{QKeySequence(keys).toString(QKeySequence.NativeText)}"

    def fill_file(self):
        """Make File again from what the panel shown offers now."""
        m = self.file_menu
        m.clear()
        self._file_actions = {}
        for row in self.file_rows():
            if row is None:
                m.addSeparator()
                continue
            act = m.addAction(self._keyed(row))
            act.setEnabled(row.enabled)
            act.setToolTip(row.tip or row.words)
            act.triggered.connect(lambda _c=False, r=row: self._run_row(r))
            self._file_actions[row.words] = act
        if m.actions():
            m.addSeparator()
        waiting = self._pending()
        keys = QKeySequence(SAVE_ALL_KEYS).toString(QKeySequence.NativeText)
        act = m.addAction(f"{SAVE_ALL}\t{keys}")
        act.setEnabled(bool(waiting))
        act.setToolTip(self._unsaved_said(waiting) if waiting else NOTHING_UNSAVED)
        act.triggered.connect(lambda _c=False: self.save_everything())
        self._file_actions[SAVE_ALL] = act
        self.show_unsaved()
        self.fill_edit()

    def file_words(self):
        """The words of File's rows as shown, the line between them as "-", for a test."""
        return [a.text().split("\t")[0] if not a.isSeparator() else "-" for a in self.file_menu.actions()]

    def _run_row(self, row):
        row.run()
        self.fill_file()

    def run_key(self, role):
        """A key of File or Edit: the panel shown's row of that role, as it is now.
        Greyed, the line along the bottom says why; none, it says File has none."""
        row = next((r for r in self.file_rows() + self.edit_rows() if r is not None and r.role == role), None)
        if row is None:
            keys = ROLE_KEYS.get(role, role)
            does = {"save": "saves", "save_as": "saves"}.get(role, "does")
            return self.say(f"{keys} {does} nothing here: this panel has nothing of its own in File.")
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
            act = m.addAction(self._keyed(row))
            act.setEnabled(row.enabled)
            act.setToolTip(row.tip or row.words)
            act.triggered.connect(lambda _c=False, r=row: self._run_row(r))
            self._edit_actions[row.words] = act
        if not m.actions():
            m.addAction(NOTHING_TO_EDIT).setEnabled(False)
        self._edit_keys_for(rows)

    def _edit_keys_for(self, rows):
        roles = {r.role for r in rows if r is not None}
        for role, act in self._edit_keys.items():
            act.setEnabled(role in roles)

    def edit_words(self):
        """The words of Edit's rows as shown, the line between them as "-", for a test."""
        return [a.text().split("\t")[0] if not a.isSeparator() else "-" for a in self.edit_menu.actions()]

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
        if self.filemenu is not None and not self._unsaved_timer.isActive():
            self._unsaved_timer.start()

    def _bar_shown(self):
        self.statusBar().setVisible(bool(self._line.text()) or bool(self._unsaved_line.text()))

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
        box = QMessageBox(QMessageBox.Warning, RESET.rstrip("…"), text, QMessageBox.Yes | QMessageBox.No, self)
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
        """Every project, the current one ticked; "No project"; "Project panel…"."""
        m = self.project_menu
        m.clear()
        current = self.projects.current()
        self._project_actions = {}
        if getattr(self, "_project_group", None) is not None:
            self._project_group.deleteLater()
        group = self._project_group = QActionGroup(m)
        group.setExclusive(True)
        for p in self.projects.registry.projects:
            act = m.addAction(p.name.replace("&", "&&"))
            act.setCheckable(True)
            act.setChecked(p.name == current)
            act.setToolTip(f"Every panel saves new things into {p.name}: its folders and its ranges")
            act.triggered.connect(lambda _c=False, n=p.name: self.projects.set_current(n))
            group.addAction(act)
            self._project_actions[p.name] = act
        if self._project_actions:
            m.addSeparator()
        none = m.addAction("No project")
        none.setCheckable(True)
        none.setChecked(current is None)
        none.setToolTip("No panel saves into a project: each asks where")
        none.triggered.connect(lambda _c=False: self.projects.set_current(None))
        group.addAction(none)
        self._project_actions[None] = none
        m.addSeparator()
        new = m.addAction("New project\u2026")
        new.setToolTip("Make a project: the Project panel opens and asks for its name, as its own "
                       "New project does")
        new.triggered.connect(lambda _c=False: self.new_project())
        self._project_actions["new"] = new
        manage = m.addAction("Project panel\u2026")
        manage.setToolTip("Make, change and look through projects: their folders and WCID ranges")
        manage.triggered.connect(lambda _c=False: self.show_panel("projects"))
        self._project_actions["manage"] = manage
        github = getattr(self, "github", None)
        if github is not None:
            # his: "github should be turned on in the projects menu at the very top bar";
            # off, no GitHub button shows anywhere and no request can be made
            m.addSeparator()
            use = m.addAction(USE_GITHUB)
            use.setCheckable(True)
            use.setChecked(github.enabled())
            use.setToolTip("Show the Project panel's GitHub button, to sign in to GitHub. Off, "
                           "nothing is sent to GitHub")
            use.triggered.connect(lambda on=False: self.github.set_enabled(on))
            self._project_actions["github"] = use
        m.setTitle("&Project: " + current.replace("&", "&&") if current else "&Project")

    def new_project(self):
        """Project menu ▸ "New project…": the Project panel is shown (built first if it
        has not been) and its own "New project…" run through the handoff, so no panel's
        code is imported here; the project it makes becomes current as there. Without
        the handoff, the panel is only shown."""
        handoff = self.services.get("handoff")
        if handoff is None:
            return self.show_panel("projects")
        return handoff.send_new_project()

    # ---- the one line under the panels ------------------------------------------
    def say(self, text):
        """Show one line under the panels (cut in the middle to the room there is, the
        whole of it in its tooltip) for `LINE_SECONDS`, or until the next. Returns it."""
        self._line.setText(text)
        self._line.show()
        self.statusBar().show()
        self._line_timer.start()
        return text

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

    def clear_line(self):
        self._line_timer.stop()
        self._line.setText("")
        self._bar_shown()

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
        box = QMessageBox(QMessageBox.Warning, title, text, QMessageBox.NoButton, self)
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
        act.setToolTip("The client's dats, the server's content folder, the clothing mod's folder "
                       "and the template staging folder, in one window")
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
            word = "default" if place.key in (P.MOD, P.STAGING) else "found"
            text = f"{place.label} ({word}: {P.short(shown, self.ROW_ROOM)})"
        else:
            text = place.label
        act = m.addAction(text)
        act.setCheckable(True)
        act.setChecked(how == "set")
        tip = "\n".join(every) if every else "Not set"
        if how == "found":
            tip = ("Default, not chosen: " if place.key in (P.MOD, P.STAGING) else "Found, not set: ") + tip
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
        text = self.places.question(key, path)
        if text is not None and not self.confirm(place.title, text):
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
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Unsaved work")
        box.setText("Not saved yet:")
        box.setInformativeText(text)
        save = box.addButton("Save all", QMessageBox.AcceptRole)
        drop = box.addButton("Discard all", QMessageBox.DestructiveRole)
        back = box.addButton("Cancel", QMessageBox.RejectRole)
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
        settings.keep_geometry(self, "window.geometry")
        settings.keep_splitter(self.split, "window.split")
        super().closeEvent(event)

    def _changed(self, cur, _prev):
        if cur is None:
            return
        pid = cur.data(Qt.UserRole)
        if pid is None:
            return
        self.open_panel(pid)

    def show_panel(self, pid):
        """Show a panel by its id, as if picked in the list: for a panel that
        hands another something (core/handoff.py)."""
        for row in range(self.list.count()):
            if self.list.item(row).data(Qt.UserRole) == pid:
                self.list.setCurrentRow(row)
                return self.open_panel(pid)     # the row may be current already
        return False

    def open_panel(self, pid):
        """Show a panel, importing it the first time. Never raises."""
        windowlog.note(f"opened panel {pid}")    # nothing unless ACTK_WINDOW_LOG is set
        if pid in self._pages:
            self.stack.setCurrentIndex(self._pages[pid])
            self.fill_file()
            return True
        spec = next((s for s in self.specs if s.id == pid), None)
        if spec is None:
            return False
        try:
            # only what its meta.py declares, the required ones present (core/services.py)
            given = hand(spec, self.services)
        except ServiceError as exc:
            w = _Placeholder(spec.title, str(exc))
        else:
            try:
                factory = spec.load()
                w = factory(given)
            except Exception as exc:                  # a broken panel, not a broken app
                w = _Placeholder(spec.title, f"{type(exc).__name__}: {exc}")
        idx = self.stack.addWidget(w)
        self._pages[pid] = idx
        self.stack.setCurrentIndex(idx)
        self.fill_file()
        return True

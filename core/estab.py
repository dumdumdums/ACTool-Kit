"""An "EmoteScript file" tab: one loose `.es` file of the project's ES folder in a tab of the
window's middle (step 2 of the window's rebuild, piece 6; his list, Dec 2). A double click on
a file in Explorer ▸ EmoteScript files (`core/esfiles.py`), + New ▸ EmoteScript file…, or File
▸ Open a file… on this tab opens one, named after the file; one already open is shown. The
shell holds it as a tab of one thing (`shell/framees.py`, `open_es`); it imports only `core`.

**The script box** is the weenie tab's Script view's own (`core.scriptedit.ScriptEditor`,
`ScriptBox`): the same keys (Tab puts in spaces, Shift+Tab takes a level off, Enter keeps the
indentation, a paste's tabs made spaces where they do not clash), the same problem list under
it with its colours, read again at every edit. There is no weenie here, so nothing is applied:
the text is the file. The lines that do not read are the bottom dock's Problems, an error each
at "Line N", a double click going to that line (`problems`, `go_to_problem`); the dock's SQL
Preview says plainly that this tab has none (`sql_none`). The right pane is offered nothing, so it shows its empty line, folded or not as he left it.

**Saving.** The top bar's Save, Ctrl+S and File ▸ Save EmoteScript file write the file through
`core.safewrite`, the text as typed: no stamp line is added, and a stamp line the file holds is
kept as it is (an `.es` here is the file itself, not a weenie's copy, `core/emotefiles.py`), in
UTF-8, with the line ending and the byte-order mark the file was read with. Modified,
the tab's × asks Save / Discard / Cancel, the window's closing question lists it ("EmoteScript
file <name>", under the tab's title), and File ▸ Reload from disk asks before dropping the
changes (`core.fileact.may_reload`), all through the `unsaved` and `filemenu` services as a
weenie tab does. After a save one line names the file and its folder.

**Undo and Redo** (`core.history.History`, `LIMIT` steps, as a weenie tab): a state is the
text; a burst of typing is one step ("Typing", until a pause of two seconds, another kind of
edit, Undo or Redo), a paste one step ("Paste"). Ctrl+Z and Ctrl+Y (Ctrl+Shift+Z) are always
the tab's (`claim_keys`), the box's own undo off. Modified is whether the text differs from what
the file holds, so undoing back to it clears Modified. Reload from disk, Discard changes… and a
rename start the history again; a save does not clear it; closing the tab ends it.

**From the Library**: another project's EmoteScript file opens as this tab
read-only (`library`: whose it is and its item): the banner "Read-only: from <whose>" with Make project
copy, the box not editable, Save, Save as…, Rename… and Delete greyed with a tip and refused, Source whose
it is; the Explorer's own tab of that file is another (`holds` false). Make project copy writes the file,
as its file holds it, under the same name into the current project's ES folder (asking before going over
one there), and the tab then holds that copy, editable; the file it came from is never written.

File and Edit are laid out as a weenie tab's (`core/filemenu.py`, a panel's own layout): New ▸
(+ New's rows), Open a file…, Reload from disk, Save EmoteScript file, Save EmoteScript file
as…, Save everything not saved, Export ▸ (greyed: nothing in it yet). Edit: Undo, Redo,
Duplicate, Rename…, Delete, Discard changes…. Duplicate, Rename… and Delete are
the Explorer's own (`core.esfiles.EsFolder`), handed in by the window; none is given a key, so Delete
in the box stays the box's (and Ctrl+D stays as it was, as on a weenie tab: mine). Duplicate copies
the file as saved, so it is lit with changes not saved, and greyed read-only (from the Library: Make
project copy is its copy) or with no file on disk.
"""
import codecs
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from .counting import counted
from core import fileact, history, safewrite, saveasks
from core.fileact import FileRow
from core.problems import ERROR, Problem
from core.projects import norm
from core.scriptedit import ScriptEditor

K = "shell.es."                         # the tab's settings: the box over its problems
NEW_WORDS, OPEN_WORDS, EXPORT_WORDS = "New ▸", "Open a file…", "Export ▸"
SAVE_WORDS, SAVE_AS_WORDS = "Save EmoteScript file", "Save EmoteScript file as…"
SAVE_ALL_WORDS = "Save everything not saved"
UNDO_WORDS, REDO_WORDS = "Undo", "Redo"
RENAME_WORDS, DELETE_WORDS, DUPLICATE_WORDS = "Rename…", "Delete", "Duplicate"
NEW_TIP = "New: a weenie, an EmoteScript file or a project (+ New's rows)"
OPEN_TIP = "Open an EmoteScript file as a tab of its own"
RELOAD_TIP = "Read this file again from disk"
RELOAD_GONE = "Reload from disk: {file} is no longer on disk"
SAVE_TIP = "Write the text to {file}, as typed"
SAVE_CLEAN = "Nothing to save: the text is as {file} holds it"
SAVE_AS_TIP = "Write the text to another file you choose; this tab then holds that file"
EXPORT_TIP = "Export ▸ has nothing in it yet: File ▸ Save EmoteScript file as… writes a copy"
RENAME_TIP = "A new name for this file (refused while it has changes not saved)"
RENAME_UNSAVED = "Rename… waits for this file's changes: save them, or Edit ▸ Discard changes…, first"
DUPLICATE_TIP = "A copy of this file as saved, under a new name: written beside it, opened as a tab"
DUPLICATE_GONE = "Duplicate copies the file on disk, and {file} is not there"
DELETE_TIP = "Move this file to the bin, after one question (refused while it has changes not saved)"
DELETE_UNSAVED = "Delete waits for this file's changes: save them, or Edit ▸ Discard changes…, first"
DISCARD_TIP = "Put the text back as the file holds it; the file is not touched"
DISCARD_CLEAN = "Nothing to discard: the text is as the file holds it"
DISCARD_ASK = "Throw away the changes not saved to {file}? The file is not touched."
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the text is as it was opened or last read from its file"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}", "Redone: {words}"
TYPING, PASTE, BURST = "Typing", "Paste", 2.0
UNSAVED = "EmoteScript file {file}"
SAVED = "Saved {file} in {folder}."
NOT_SAVED = "{file} was not saved: {why}"
NOT_READ = "{file} could not be opened: {why}"
RELOADED = "Read {file} again from disk."
LINE = "Line {line}"
READS = "{sets}; every line reads"
DOES_NOT_READ = "{n} line{s} that do{es} not read: the bottom dock's Problems lists them"
NO_SQL = ("{title} is an EmoteScript file: it has no SQL Preview. Save writes the file's text as it is, and a "
          "weenie takes a script from its own Emotes tab")


# a file from the Library's Other projects (step 13; his "your pick", Dec 5, (b))
BANNER = "Read-only: from {whose}"
MAKE_COPY = "Make project copy"
COPY_TIP = "Write this file under the same name into project {name}'s ES folder; the tab then holds the copy"
NO_PROJECT = "Pick a project in the Project menu first: a project copy is saved into its folder"
NO_FOLDER = "Project {name} has no folder to put an ES folder in: Project ▸ Project folders ▸ Assign to current project… gives it one"
READ_ONLY = "Read-only: from {whose}. Make project copy first"
COPY_OVER = "{file} is in {name}'s ES folder already. Write the copy over it?"
NOT_COPIED = "No project copy made."
COPIED = "Copied {file} into {folder}: this tab holds the copy."


def read_text(path):
    """(text with "\\n" line endings, its line ending, whether it began with a byte-order mark),
    or raises OSError or UnicodeDecodeError."""
    with open(path, "rb") as fh:
        raw = fh.read()
    bom = raw.startswith(codecs.BOM_UTF8)
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n").replace("\r", "\n"), newline, bom


def write_text(path, text, newline="\n", bom=False, exclusive=False):
    """The text written as typed, safely (`core.safewrite`): its line ending and byte-order
    mark as given. Raises OSError."""
    data = text.replace("\n", newline).encode("utf-8")
    safewrite.write_bytes(path, (codecs.BOM_UTF8 if bom else b"") + data, exclusive)


class EsTab(QWidget):
    dock_changed = Signal()               # its problems may have changed (the bottom dock)

    def __init__(self, services, path, tab_id, opener=None, actions=None, library=None):
        super().__init__()
        self.services = services or {}
        self.tab_id = tab_id
        self.path = os.path.normpath(path)
        self.opener = opener              # (path): the window opens that file's tab, or shows it
        self.actions = actions or {}      # "new", "duplicate", "rename", "delete": the window's, with this path
        self.closed = False
        self.refused = ""
        self.read_only = library is not None    # from the Library: nothing written until copied
        self.whose = (library or {}).get("whose") or ""
        self.library_item = (library or {}).get("item") or ""
        self.saved_text, self.newline, self.bom = "", "\n", False
        self.held = saveasks.Held()       # the file as this tab last read or wrote it
        self.held.take(self.path)
        self._modified = False
        self.confirm = self._ask          # a suite answers for him by replacing these
        self.ask_open = self._ask_open
        self.ask_save_as = self._ask_save_as
        self.confirm_reload = None        # `core.fileact.may_reload`'s stand-in, for a suite
        self.history = history.History(str, lambda a, b: a == b, burst=BURST)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        self.banner = None
        if self.read_only:
            self.banner = QWidget()
            row = QHBoxLayout(self.banner)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(QLabel(BANNER.format(whose=self.whose)), 1)
            self.banner_copy = QPushButton(MAKE_COPY)
            self.banner_copy.clicked.connect(lambda _=False: self.make_project_copy())
            row.addWidget(self.banner_copy)
            lay.addWidget(self.banner)
        self.status = QLabel("")
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.status)
        self.edit = ScriptEditor(K + "split")
        self.editor, self.problem_list = self.edit.editor, self.edit.problems
        self.editor.setUndoRedoEnabled(False)       # the tab's Undo, never the box's own
        lay.addWidget(self.edit, 1)
        self._rows()
        try:
            text, self.newline, self.bom = read_text(self.path)
        except (OSError, UnicodeDecodeError) as exc:
            self.refused = NOT_READ.format(file=os.path.basename(self.path),
                                           why=getattr(exc, "strerror", None) or exc)
            return
        self._show(text, saved=True)
        self.editor.setReadOnly(self.read_only)
        self.edit.edited.connect(self._typed)
        history.claim_keys(self)
        unsaved = self.services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved,
                             self.unsaved_files)
        fileact.offer(self.services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        self._say_source()
        if self.read_only:
            projects = self.services.get("projects")
            if projects is not None and hasattr(projects, "listen"):
                projects.listen(self._light_copy)       # held weakly: a bound method
            self._light_copy()

    # ---- what the frame asks of a tab of one thing -----------------------------------------
    def holds(self, path):
        return bool(path) and not self.read_only and norm(path) == norm(self.path)

    def holds_library(self, item):
        """Whether this is the read-only tab the Library opened for that item ("file:es|<path>")."""
        return bool(self.read_only and item and item == self.library_item)

    # ---- from the Library: read-only until copied into the project ------------------------
    def _current(self):
        projects = self.services.get("projects")
        return projects.current_project() if projects is not None else None

    def _light_copy(self, _what=None):
        """Make project copy lit while there is a current project to copy into, else greyed saying why."""
        if not self.read_only or self.closed:
            return
        p = self._current()
        self.banner_copy.setEnabled(p is not None)
        self.banner_copy.setToolTip(COPY_TIP.format(name=p.name) if p is not None else NO_PROJECT)

    def make_project_copy(self):
        """The file written as its file holds it, under the same name, into the current project's ES folder
        (asked first when one of that name is there); the tab then holds the copy, editable. Whether made."""
        if not self.read_only:
            return False
        p = self._current()
        if p is None:
            return self._said(NO_PROJECT) and False
        from core import projectfolders as PF
        try:
            folder = PF.folder_for(p, PF.ES, make=True)
        except OSError as exc:
            return self._said(NOT_SAVED.format(file=os.path.basename(self.path), why=exc)) and False
        if not folder:
            return self._said(NO_FOLDER.format(name=p.name)) and False
        name = os.path.basename(self.path)
        target = os.path.normpath(os.path.join(folder, name))
        if os.path.exists(target) and not self.confirm(COPY_OVER.format(file=name, name=p.name)):
            return self._said(NOT_COPIED) and False
        try:
            write_text(target, self.saved_text, self.newline, self.bom)
        except OSError as exc:
            return self._said(NOT_SAVED.format(file=name, why=safewrite.why(exc, target))) and False
        self.read_only, self.whose, self.library_item = False, "", ""
        self.path = target
        self.held.take(target)
        self.banner.hide()
        self.editor.setReadOnly(False)
        self._say_source()
        fileact.changed(self.services, self.tab_id)
        self._wrote()
        said = COPIED.format(file=name, folder=folder)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.tab_id, said)
        self._said(said)
        return True

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_title(self):
        return os.path.basename(self.path) + (f" ({self.whose})" if self.read_only and self.whose else "")

    def problems(self):
        """Every line of the script that does not read: an error each, going to its line."""
        last = self.edit.last
        return [Problem(ERROR, e.detail, LINE.format(line=e.line), ("script", e.line))
                for e in (last.errors if last is not None else ())]

    def sql_none(self, title):
        """What the dock's SQL Preview says for this tab: it has none."""
        return NO_SQL.format(title=title)

    def go_to_problem(self, where):
        if not where or where[0] != "script":
            return False
        for i in range(self.problem_list.count()):
            it = self.problem_list.item(i)
            if it.data(Qt.UserRole) == where[1]:
                self.problem_list.setCurrentItem(it)
                self.edit.goto(it)
                return True
        return False

    def let_go(self):
        """The tab closed: its Undo ended, its keys let go."""
        self.closed = True
        self.history.end()
        history.let_go(self)

    def moved_to(self, path):
        """The file was renamed (the Explorer's Rename…): this tab holds it under its new name."""
        self.path = os.path.normpath(path)
        self.held.take(self.path)
        self.history.start(self.text(), saved=not self.modified())
        self._lights()
        self._say_source()
        fileact.changed(self.services, self.tab_id)

    # ---- the text --------------------------------------------------------------------------
    def text(self):
        return self.editor.toPlainText()

    def modified(self):
        return self._modified

    def _show(self, text, saved=False, said=None):
        """Put `text` in the box (not an edit), read it, and begin the history again on it."""
        self.edit.show_text(text)
        if saved:
            self.saved_text = text
        self._check()
        self.history.start(text, saved=text == self.saved_text)
        self._set_modified(text != self.saved_text)
        self._lights()
        if said:
            self.status.setText(said)

    def _check(self):
        script = self.edit.recheck()
        n = len(script.errors)
        self.status.setText(READS.format(sets=counted(len(script.sets), "set")) if not n else
                            DOES_NOT_READ.format(n=n, s="" if n == 1 else "s", es="es" if n == 1 else ""))
        self.dock_changed.emit()
        return script

    def _typed(self):
        """An edit in the box: read again, and a step of Undo (a burst of typing one step)."""
        text = self.text()
        words, key = (PASTE, None) if self.editor.pasting else (TYPING, "typing")
        self._check()
        self.history.record(text, words, key)
        self._set_modified(text != self.saved_text)
        self._lights()

    def _set_modified(self, on):
        if on != self._modified:
            self._modified = on
            fileact.changed(self.services, self.tab_id)

    # ---- Undo and Redo ---------------------------------------------------------------------
    def undo(self):
        got = self.history.undo()
        if got is None:
            return self._said(NO_UNDO)
        return self._step_to(got[0], UNDONE.format(words=got[1]))

    def redo(self):
        got = self.history.redo()
        if got is None:
            return self._said(NO_REDO)
        return self._step_to(got[0], REDONE.format(words=got[1]))

    def _step_to(self, text, said):
        before = self.text()
        at = next((i for i, (a, b) in enumerate(zip(before, text)) if a != b), min(len(before), len(text)))
        self.edit.show_text(text)
        cur = self.editor.textCursor()
        cur.setPosition(min(at, len(text)))       # where the step changed the text
        self.editor.setTextCursor(cur)
        self._check()
        self._set_modified(text != self.saved_text)
        return self._said(said)

    def _said(self, said):
        self.status.setText(said)
        self._lights()
        return said

    def _lights(self):
        u, r = self.history.undo_words(), self.history.redo_words()
        self.undo_row.setEnabled(u is not None)
        self.undo_row.setToolTip(UNDO_TIP.format(words=u) if u is not None else NO_UNDO)
        self.redo_row.setEnabled(r is not None)
        self.redo_row.setToolTip(REDO_TIP.format(words=r) if r is not None else NO_REDO)

    # ---- File and Edit ---------------------------------------------------------------------
    def _rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, lambda: self._act("new"), NEW_TIP, submenu="new")
        self.open_row = row(OPEN_WORDS, self.open_file, OPEN_TIP)
        self.reload_row = row(fileact.RELOAD, self.reload, RELOAD_TIP)
        self.save_row = row(SAVE_WORDS, self.save, enabled=False)
        self.save_as_row = row(SAVE_AS_WORDS, self.save_as, SAVE_AS_TIP)
        self.save_all_row = row(SAVE_ALL_WORDS, enabled=False)     # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP, enabled=False)
        self.undo_row = row(UNDO_WORDS, self.undo, NO_UNDO, enabled=False)
        self.redo_row = row(REDO_WORDS, self.redo, NO_REDO, enabled=False)
        self.dup_row = row(DUPLICATE_WORDS, lambda: self._act("duplicate"), DUPLICATE_TIP)
        self.rename_row = row(RENAME_WORDS, lambda: self._act("rename"), RENAME_TIP)
        self.delete_row = row(DELETE_WORDS, lambda: self._act("delete"), DELETE_TIP)
        self.discard_row = row(fileact.DISCARD, self.discard_changes, DISCARD_TIP, enabled=False)

    def _act(self, what):
        if self.read_only and what in ("rename", "delete", "duplicate"):
            return self._said(READ_ONLY.format(whose=self.whose))
        fn = self.actions.get(what)
        return fn(self.path) if fn is not None else None

    def file_rows(self):
        name = os.path.basename(self.path)
        self.save_row.setEnabled(self._modified)
        self.save_row.setToolTip(SAVE_TIP.format(file=name) if self._modified else SAVE_CLEAN.format(file=name))
        self.save_as_row.setEnabled(not self.read_only)
        self.save_as_row.setToolTip(READ_ONLY.format(whose=self.whose) if self.read_only else SAVE_AS_TIP)
        if self.read_only:
            self.save_row.setToolTip(READ_ONLY.format(whose=self.whose))
        there = os.path.isfile(self.path)
        self.reload_row.setEnabled(there)
        self.reload_row.setToolTip(RELOAD_TIP if there else RELOAD_GONE.format(file=name))
        return [(self.new_row, "new"), (self.open_row, "open"), (self.reload_row, "reload"),
                (self.save_row, "save"), (self.save_as_row, "save_as"), (self.save_all_row, "save_all"),
                self.export_row]

    def edit_rows(self):
        """Undo, Redo, Duplicate, Rename…, Delete, Discard changes… (Rename… and Delete wait for a
        save; Duplicate copies the file as saved)."""
        self._lights()
        there = os.path.isfile(self.path)
        self.dup_row.setEnabled(there and bool(self.actions.get("duplicate")) and not self.read_only)
        self.dup_row.setToolTip(READ_ONLY.format(whose=self.whose) if self.read_only else DUPLICATE_TIP if there
                                else DUPLICATE_GONE.format(file=os.path.basename(self.path)))
        for r, tip, busy in ((self.rename_row, RENAME_TIP, RENAME_UNSAVED), (self.delete_row, DELETE_TIP, DELETE_UNSAVED)):
            r.setEnabled(not self._modified and r is not None and bool(self.actions) and not self.read_only)
            r.setToolTip(READ_ONLY.format(whose=self.whose) if self.read_only else busy if self._modified else tip)
        self.discard_row.setEnabled(self._modified)
        self.discard_row.setToolTip(DISCARD_TIP if self._modified else DISCARD_CLEAN)
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), self.dup_row, self.rename_row, self.delete_row,
                self.discard_row]

    def _say_source(self):
        fm = self.services.get("filemenu")
        if fm is not None and self.read_only:
            fm.set_source(self.tab_id, self.whose[:1].upper() + self.whose[1:])
        elif fm is not None:
            name = self.source_project()
            if name:
                fm.set_source_project(self.tab_id, name)
            else:
                fm.set_source(self.tab_id, "")           # a loose file says nothing: never its path

    def source_project(self):
        """The current project's name when the file is in its ES folder, else ""."""
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None else None
        if p is not None:
            from core import projectfolders as PF
            try:
                folder = PF.folder_for(p, PF.ES)
            except Exception:
                folder = None
            if folder and norm(os.path.dirname(self.path)).startswith(norm(folder)):
                return p.name
        return ""

    # ---- saving and reading ------------------------------------------------------------------
    def _write(self, path):
        """None when the text is written to `path`, else why not."""
        try:
            write_text(path, self.text(), self.newline, self.bom)
        except OSError as exc:
            return safewrite.why(exc, path)
        self.held.take(path)
        return None

    def ask_disk_changed(self, path):
        """The question before Save goes over the file changed on disk (a suite answers in its place)."""
        return saveasks.ask_changed(self, path, "this script", reload=True)

    def save(self):
        """Write the file, the text as typed. Whether it was written."""
        if self.read_only:
            self._said(READ_ONLY.format(whose=self.whose))
            return False
        if not saveasks.may_go_over(self.held, self.path, self.ask_disk_changed, lambda: self.reload(asked=True),
                                    self.status.setText):
            return False
        why = self._write(self.path)
        name = os.path.basename(self.path)
        if why:
            self.status.setText(NOT_SAVED.format(file=name, why=why))
            return False
        self.saved_text = self.text()
        self.history.mark_saved()
        self._set_modified(False)
        self._lights()
        fm = self.services.get("filemenu")
        said = SAVED.format(file=name, folder=os.path.dirname(self.path))
        self.status.setText(said)
        if fm is not None:
            fm.say(self.tab_id, said)
        self._wrote()
        return True

    def save_as(self, path=None):
        """Write the text to another file; this tab holds that file after."""
        if self.read_only:
            self._said(READ_ONLY.format(whose=self.whose))
            return False
        path = path or self.ask_save_as()
        if not path:
            return False
        if not path.lower().endswith(".es"):
            path += ".es"
        why = self._write(path)
        if why:
            self.status.setText(NOT_SAVED.format(file=os.path.basename(path), why=why))
            return False
        self.path = os.path.normpath(path)
        self.saved_text = self.text()
        self.history.mark_saved()
        self._set_modified(False)
        self._lights()
        self._say_source()
        said = SAVED.format(file=os.path.basename(self.path), folder=os.path.dirname(self.path))
        self.status.setText(said)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.tab_id, said)
        self._wrote()
        return True

    def _wrote(self):
        """The Explorer's list follows a file written (its folder's time changed; told now)."""
        tell = self.actions.get("wrote")
        if tell is not None:
            tell(self.path)

    def reload(self, asked=False):
        """File ▸ Reload from disk: the file read again, asked first when it has changes."""
        name = os.path.basename(self.path)
        if self._modified and not asked and not fileact.may_reload(self, name):
            return False
        self.held.take(self.path)
        try:
            text, self.newline, self.bom = read_text(self.path)
        except (OSError, UnicodeDecodeError) as exc:
            self.status.setText(NOT_READ.format(file=name, why=getattr(exc, "strerror", None) or exc))
            return False
        self._show(text, saved=True, said=RELOADED.format(file=name))
        return True

    def take_preview(self, path):
        """The Explorer's preview tab given the project's next EmoteScript file clicked: read as a tab opened on it reads it and shown as
        Reload shows it (its Undo begun again as saved), held under the new path as `moved_to` holds a
        renamed file (the box given new words starts at their top, its problems listed again). True when it took it; False, with
        nothing changed, when this is a file of the Library or holds changes, or the file does not read."""
        if not isinstance(path, str):
            return False
        path = os.path.normpath(path)
        if self.read_only or self._modified or self.closed or self.refused or norm(path) == norm(self.path):
            return False
        try:
            text, newline, bom = read_text(path)
        except (OSError, UnicodeDecodeError):
            return False
        self.path, self.newline, self.bom = path, newline, bom
        self.held.take(path)
        self._show(text, saved=True)
        self._say_source()
        fileact.changed(self.services, self.tab_id)
        return True

    def discard_changes(self):
        """Edit ▸ Discard changes…: the text back as the file holds it, after one question."""
        if not self._modified:
            return False
        if not self.confirm(DISCARD_ASK.format(file=os.path.basename(self.path))):
            return False
        self._show(self.saved_text)
        return True

    def open_file(self):
        path = self.ask_open()
        if path and self.opener is not None:
            return self.opener(path)
        return None

    def _ask(self, text):
        return QMessageBox.question(self, fileact.DISCARD.rstrip("…"), text) == QMessageBox.Yes

    def _ask_open(self):
        path, _ = QFileDialog.getOpenFileName(self, OPEN_WORDS.rstrip("…"), os.path.dirname(self.path),
                                              "EmoteScript (*.es);;All files (*)")
        return path

    def _ask_save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, SAVE_AS_WORDS.rstrip("…"), self.path,
                                              "EmoteScript (*.es);;All files (*)")
        return path

    # ---- the unsaved service -----------------------------------------------------------------
    def unsaved_work(self):
        return [UNSAVED.format(file=os.path.basename(self.path))] if self._modified else []

    def unsaved_files(self):
        return [self.path] if self._modified else []

    def save_unsaved(self):
        if not self._modified or self.save():
            return []
        return [self.status.text()]

    def discard_unsaved(self):
        if self._modified:
            self._show(self.saved_text)


def build(services, path, tab_id, opener=None, actions=None, library=None):
    return EsTab(services, path, tab_id, opener, actions, library)

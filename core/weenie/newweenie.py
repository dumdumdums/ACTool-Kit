"""The New weenie window and the Rename… window (step 2 of the window's rebuild, piece 4;
his "go", Dec 2), with the WCID box both share. In `core` because the frame opens them
(+ New ▸ Weenie…, File ▸ New ▸ Weenie…, the Explorer's Duplicate and Rename…), and the
shell imports no panel's code.

The New weenie choices are one widget, `NewWeenieForm`, used twice: whole in the window (`NewWeenieWindow`), and inside the window's New
tab once Weenie is picked there (Ctrl+N, `shell/newtab.py`). The form answers through its
signals, `made` and `cancelled`; the window closes on them, the New tab turns into the new
weenie's tab or closes.

**New weenie** (the canvas board "New-weenie-window"): "Start from" - one search box over
his templates and Base ACE, by WCID or name, the matches in a list under it, his templates
first (Base ACE is searched only once something is typed: it holds tens of thousands); the
WCID box, filled with the current project's next free WCID for the band of the starting
weenie's kind (`Projects.next_free_said`, which says where the number came from, as Save
as… says it); the Name, the class name made from the two (`identity.suggest_class_name`);
"Create and open as a tab" and Cancel. It never starts blank: Create stays greyed until a
weenie to start from is picked, and with no current project (or one with no folder) it
stays greyed, saying why. Create first checks the WCID against every project and ACE-World
(`core.projects.check_wcid`) with today's single question, "Save anyway" or "Go back"
(`ask_anyway`; Go back leaves the window open). The form writes nothing: it answers what
to make (`NewWeenieForm.answer`, also `made`), and the weenie tab makes it with today's Save as… code
(`panels/weenie/weenietab.py`, `new`), into the current project's folder for that kind.
Duplicate opens the same window with the weenie picked (`start`). A Quest tab's New… on a role card opens
it listing one kind only (`kinds`: "Items" for the item to bring or the reward, "Creatures" for a creature),
its line saying what it is for (`note`); nothing else of the window changes.

The search is module functions (`words_of`, `hits`, `template_rows`, `base_matches`, `base_kind`), shared
with the Plan tab's "Start from…" window (`panels/plan/startfrom.py`, which adds the project's own weenies),
and `read_start` reads what a weenie starts from for Make too (`core/planmake.py`), keeping its line ending.

**Rename…**: a new name and a new WCID in one small window, the same WCID box,
the file's new name shown. When the WCID changes it lists every reference to the old WCID
in the current project's weenies, landblocks, recipes, treasure tables and loose `.es` files
(`core/weenie/rename.py`, which says which fields and why; a number typed elsewhere, a saved
NPC's WCID box, comes in as `wcid` and stands in the box when the window opens),
a row each with its file, line and the line before and after, ticked; nothing is changed
until Rename is pressed, and an unticked row is skipped. The window answers what
to do (`RenameWindow.answer`); the frame does it.

Where the work happens: on screen, when he picks or types. Reading the weenie picked is one
file or one library entry (under a millisecond to parse a typical weenie); the references are
searched once, when the WCID first differs, in the project's files that hold the number as
text at all (most do not and are passed over unread past that test).
"""
import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QDialog, QFormLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from core import projectfolders as PF
from core import windowfit
from core.projects import alias_warning, check_wcid
from core.weenie.identity import filename_for, suggest_class_name, trim_name
from core.roomy import button_row
from core.theme import secondary

TITLE, RENAME_TITLE = "New weenie", "Rename weenie"
START_FROM = "Start from (a template or a Base ACE weenie; never blank)"
SEARCH_HINT = "Search your templates and Base ACE by WCID or name"
CREATE, CANCEL, RENAME = "Create and open as a tab", "Cancel", "Rename"
TEMPLATE_MARK, BASE_MARK, THIS_MARK = "your template", "Base ACE", "this weenie"
BASE_LIMIT = 200                       # Base ACE's matches listed at most
TYPE_MORE = "Type a WCID or a name to search Base ACE too."
NOTHING_FOUND = "Nothing matches: try fewer words, or a WCID."
WHY_PICK = "Pick a weenie to start from: a new weenie is never blank"
WHY_NO_PROJECT = "No current project: pick one in the Project menu, and the new weenie goes into its folder"
WHY_NO_FOLDER = "Project {name} has no folder yet: assign one on the Project tab"
WHY_WCID = "Type a WCID: a positive whole number"
WHY_NAME = "Type a name"
WHY_SAME = "Type a new name or a new WCID"
CHECK_TITLE = "Check the WCID"
NOW_WORDS = "Its WCID now: type another to renumber it."
REFS_HEAD = ("References to WCID {old} in project {name}'s weenies, landblocks, recipes, treasure tables and "
             "EmoteScript files, changed to {new} when you press Rename (untick a row to skip it):")
REFS_NONE = ("Nothing else in project {name} - no weenie, landblock, recipe, treasure table or EmoteScript file - "
             "names WCID {old} in a field ACE reads as a WCID.")
REFS_NO_PROJECT = "No current project, so nothing else is searched for WCID {old}."
REF_COLUMNS = ("File", "Line", "Now", "After")


def ask_anyway(parent, title, text):
    """Save anyway, or go back: True only for "Save anyway". The default is to go back.
    Today's single question before a WCID is written (the Weenie panel's `confirm`)."""
    box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, parent)
    yes = box.addButton("Save anyway", QMessageBox.AcceptRole)
    back = box.addButton("Go back", QMessageBox.RejectRole)
    box.setDefaultButton(back)
    box.exec()
    return box.clickedButton() is yes


def _number(text):
    t = str(text or "").strip().replace(",", "")
    try:
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except ValueError:
        return None


def check_text(found):
    """The question's words for a `check_wcid` answer with problems, as Save says them."""
    return "\n\n".join(found.problems) + (f"\n\n{found.caveat}" if found.caveat else "") + "\n\nSave it anyway?"


class WcidBox(QWidget):
    """The WCID box both windows share: the number, and a line under it saying where the
    number came from. A number offered (`offer`) fills the box until he types his own."""
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("A WCID nothing else has")
        self.line = secondary(QLabel(""))
        self.line.setWordWrap(True)
        self.typed = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        v.addWidget(self.edit)
        v.addWidget(self.line)
        self.edit.textEdited.connect(self._typed)
        self.edit.textChanged.connect(lambda _t: self.changed.emit())

    def _typed(self, _text):
        self.typed = True

    def offer(self, wcid, words):
        """Fill the box with `wcid` (None leaves it empty) and say where it came from,
        unless he has typed his own; the line is said either way."""
        self.line.setText(words or "")
        self.line.setVisible(bool(words))
        if not self.typed:
            blocked = self.edit.blockSignals(True)
            self.edit.setText("" if wcid is None else str(wcid))
            self.edit.blockSignals(blocked)
            self.changed.emit()

    def value(self):
        """The WCID typed or offered, or None when it is not a positive whole number."""
        n = _number(self.edit.text())
        return n if isinstance(n, int) and n > 0 else None


def read_start(projects, kind, key):
    """(text, weenie) of what to start from: a template's or a file's text, or one of Base
    ACE's; (None, why) when it cannot be read."""
    from core.weenie.sqlread import parse
    try:
        if kind == "base":
            from core import baseace
            lib = baseace.library()
            if lib is None:
                return None, "Base ACE cannot be read: " + baseace.library_said()
            text = lib.text("weenies", int(key))
            if text is None:
                return None, f"No weenie {key} in Base ACE"
        else:
            with open(key, encoding="utf-8-sig", newline="") as fh:     # line endings as on disk
                text = fh.read()
        from core.weenie.sqlread import detect_newline
        newline = detect_newline(text)
        text = text.replace("\r\n", "\n")
        w = parse(text, key if kind != "base" else None)
        w.newline = newline            # a copy keeps its source's line ending, as Save as… does
        return text, w
    except Exception as exc:          # noqa: BLE001  a file that does not read: said, never raised
        return None, f"{type(exc).__name__}: {exc}"


def words_of(text):
    """The words of a search, case folded: a match holds every one."""
    return [w.casefold() for w in str(text or "").split()]


def hits(words, wcid, name):
    """Whether a weenie's WCID and name hold every word of `words` (`words_of`)."""
    hay = f"{wcid} {name}".casefold()
    return all(x in hay for x in words)


def template_rows(projects):
    """[(wcid, name, path, kind)] of his templates, by WCID: read once by whoever searches them
    (the folder index's cache makes it quick); [] with none."""
    try:
        items = projects.template_items() if projects is not None else []
    except Exception:          # noqa: BLE001
        items = []
    return sorted((i.found.wcid, i.found.name or i.found.class_name or "", os.path.normpath(i.found.path),
                   i.found.kind) for i in items)


def base_matches(words, limit=BASE_LIMIT, listing=False):
    """[(wcid, name)] of Base ACE's weenies holding every word, by WCID, at most `limit`; none
    until something is typed (it holds tens of thousands) unless `listing`, which lists the
    first `limit` by WCID (the Plan's "Start from…" window), and none with no library."""
    if not words and not listing:
        return []
    from core import baseace
    lib = baseace.library()
    if lib is None:
        return []
    return [(int(wcid), name or "") for wcid, name in lib.search("weenies", " ".join(words), limit)]


def base_kind(wcid):
    """The kind (`core.projects.KINDS`) of Base ACE's weenie `wcid`, told from its file's bytes as
    the folder index tells a file (`index.type_and_facts`); None when it cannot be read. About half
    a millisecond each, measured over 200 matches."""
    from core import baseace
    from core.projectmodel import weenie_kind
    from core.weenie import index
    lib = baseace.library()
    raw = lib.data("weenies", int(wcid)) if lib is not None else None
    got = index.type_and_facts(raw) if raw else None
    return weenie_kind(*got) if got else None


def _kind_of(text, weenie):
    try:
        return PF.kind_of_sql(text, weenie.type)
    except Exception:                  # noqa: BLE001
        return None


def offer_for(projects, kind):
    """(WCID or None, words) the current project offers a new weenie of `kind`."""
    name = projects.current() if projects is not None else None
    if not name:
        return None, WHY_NO_PROJECT + "."
    try:
        return projects.next_free_said(name, (), kind)
    except Exception as exc:           # noqa: BLE001
        return None, str(exc)


class NewWeenieForm(QWidget):
    """The New weenie choices, one widget: in the New weenie window (`NewWeenieWindow`) and
    in the window's New tab (`shell/newtab.py`), so nothing is written twice. Create says
    what to make through `made` (the answer, a dict); Cancel through `cancelled`."""
    made = Signal(object)
    cancelled = Signal()

    def __init__(self, projects, start=None, parent=None, note="", kinds=()):
        """`start`: (kind, key) picked already - ("file", path) for Duplicate. `note`: a line shown under
        the heading (a scripted fight's Duplicate says it copies the top generator only). `kinds`: only weenies
        of these kinds (`core.projects.KINDS`) listed, his templates by their kind and Base ACE's by `base_kind`
        (a Quest tab's New…: "Items" for an item or a reward, "Creatures" for a creature); () lists all."""
        super().__init__(parent)
        self.projects = projects
        self.kinds = frozenset(kinds or ())
        self._base_kinds = {}          # a Base ACE WCID -> its kind, told once (`base_kind`)
        self.confirm = lambda title, text: ask_anyway(self, title, text)     # a suite answers for him
        self.picked = None             # {"kind", "key", "wcid", "name", "class_name", "text", "type", "folder_kind"}
        self.answer = None
        self.given = start
        self._templates = None
        head = QLabel(START_FROM)
        f = head.font()
        f.setBold(True)
        head.setFont(f)
        self.note = QLabel(note)
        self.note.setWordWrap(True)
        self.note.setVisible(bool(note))
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setClearButtonEnabled(True)
        self.results = QListWidget()
        self.results.setMinimumHeight(160)
        self.more = secondary(QLabel(TYPE_MORE))
        self.wcid = WcidBox()
        self.name = QLineEdit()
        self.class_line = secondary(QLabel(""))
        self.why = QLabel("")
        self.why.setWordWrap(True)
        self.cancel = QPushButton(CANCEL)
        self.create = QPushButton(CREATE)
        self.create.setDefault(True)
        self.create.setEnabled(False)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.addRow("WCID", self.wcid)
        form.addRow("Name", self.name)
        form.addRow("", self.class_line)
        buttons = button_row(self.create, self.cancel, beside=self.why)
        v = QVBoxLayout(self)
        v.addWidget(head)
        v.addWidget(self.note)
        v.addWidget(self.search)
        v.addWidget(self.results, 1)
        v.addWidget(self.more)
        v.addLayout(form)
        v.addLayout(buttons)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.fill)
        self.search.textChanged.connect(lambda _t: self._timer.start())
        self.results.currentItemChanged.connect(lambda cur, _old: self.pick(cur.data(Qt.UserRole) if cur else None))
        self.name.textEdited.connect(lambda _t: self._follow())
        self.wcid.changed.connect(self._follow)
        self.cancel.clicked.connect(lambda _c=False: self.cancelled.emit())
        self.create.clicked.connect(self.try_create)
        self.fill()
        if start is not None and self.results.count():
            self.results.setCurrentRow(0)
        self._follow()

    # ---- what to start from ----------------------------------------------------------
    def templates(self):
        if self._templates is None:
            self._templates = template_rows(self.projects)
        return self._templates

    def matches(self, words):
        """[(kind, key, wcid, name, mark)] for the search's words: the weenie given first
        (Duplicate), then his templates, then Base ACE's (only once something is typed)."""
        words = words_of(words)
        out = []
        if self.given is not None:
            kind, key = self.given
            text, w = read_start(self.projects, kind, key)
            if text is not None:
                out.append((kind, key, w.class_id, w.name or "", THIS_MARK))
        for wcid, name, path, kind in self.templates():
            if hits(words, wcid, name) and self._kept(kind):
                out.append(("template", path, wcid, name, TEMPLATE_MARK))
        for wcid, name in base_matches(words):
            if self.kinds and wcid not in self._base_kinds:
                self._base_kinds[wcid] = base_kind(wcid)
            if self._kept(self._base_kinds.get(wcid)):
                out.append(("base", wcid, wcid, name, BASE_MARK))
        return out

    def _kept(self, kind):
        """Whether a weenie of that kind is listed: every one, or one of `kinds`."""
        return not self.kinds or kind in self.kinds

    def fill(self):
        words = self.search.text()
        got = self.matches(words)
        keep = self.picked
        blocked = self.results.blockSignals(True)
        self.results.clear()
        for kind, key, wcid, name, mark in got:
            it = QListWidgetItem(f"{wcid}  {name}    · {mark}")
            it.setData(Qt.UserRole, (kind, key))
            it.setToolTip(key if isinstance(key, str) else f"Base ACE weenie {key}")
            self.results.addItem(it)
            if keep is not None and (keep["kind"], keep["key"]) == (kind, key):
                self.results.setCurrentItem(it)
        self.results.blockSignals(blocked)
        self.more.setText(TYPE_MORE if not words.strip() else (NOTHING_FOUND if not got else ""))
        self.more.setVisible(bool(self.more.text()))

    def pick(self, what):
        """A weenie picked to start from: read, its kind told, the WCID offered for that
        kind's band, its name put in the Name box unless he has typed one."""
        if not what:
            return
        kind, key = what
        text, w = read_start(self.projects, kind, key)
        if text is None:
            self.picked = None
            self.why.setText(f"It cannot be read: {w}")
            self._follow()
            return
        folder_kind = _kind_of(text, w)
        self.picked = {"kind": kind, "key": key, "wcid": w.class_id, "name": w.name or "",
                       "class_name": w.class_name or "", "type": w.type, "folder_kind": folder_kind}
        self.wcid.offer(*offer_for(self.projects, folder_kind))
        if not self.name.isModified():
            self.name.setText(w.name or "")
        self._follow()

    # ---- what Create makes ----------------------------------------------------------
    def target(self):
        """(path the new weenie is written to, "") or (None, why not)."""
        if self.picked is None:
            return None, WHY_PICK
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return None, WHY_NO_PROJECT
        folder = PF.folder_for(project, PF.WEENIES, self.picked["folder_kind"])
        if folder is None:
            return None, WHY_NO_FOLDER.format(name=project.name)
        n, name = self.wcid.value(), trim_name(self.name.text())
        if n is None:
            return None, WHY_WCID
        if not name:
            return None, WHY_NAME
        return os.path.join(folder, filename_for(n, name)), ""

    def class_name(self):
        n, name = self.wcid.value(), trim_name(self.name.text())
        return suggest_class_name("", n, name) if n is not None and name else ""

    def _follow(self):
        cls = self.class_name()
        self.class_line.setText(f"Class name: {cls}" if cls else "")
        path, why = self.target()
        self.create.setEnabled(path is not None)
        self.create.setToolTip(f"Write {os.path.basename(path)} into the current project and open it as a tab"
                               if path else why)
        n = self.wcid.value()
        self.why.setText(why if path is None else (alias_warning(n) if n else ""))   # a warning, not a stop

    def try_create(self):
        """Create: the WCID checked against every project and ACE-World, one question when
        anything is wrong (Go back keeps the window open); then the answer is kept and the
        window closes."""
        path, _why = self.target()
        if path is None:
            return False
        n, name, cls = self.wcid.value(), trim_name(self.name.text()), self.class_name()
        found = check_wcid(self.projects, n, name, path, class_name=cls)
        if found.problems and not self.confirm(CHECK_TITLE, check_text(found)):
            return False
        p = self.picked
        self.answer = {"start": (p["kind"], p["key"]), "wcid": n, "name": name, "kind": p["folder_kind"],
                       "path": path, "checked": tuple(found.problems)}
        self.made.emit(self.answer)
        return True


class NewWeenieWindow(QDialog):
    """The New weenie window: the form (`NewWeenieForm`) in a window of its own, for + New ▸
    Weenie…, File ▸ New ▸ Weenie… and Duplicate. Create closes it accepted, Cancel rejected.
    What the form has is read through the window (`win.search`, `win.try_create()`), and a
    suite answers the WCID question by setting `win.confirm`."""

    def __init__(self, projects, start=None, parent=None, note="", kinds=()):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.form = NewWeenieForm(projects, start, self, note, kinds)
        self.create = self.form.create        # QWidget.create would answer otherwise
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.form)
        self.form.made.connect(lambda _a: self.accept())
        self.form.cancelled.connect(self.reject)
        windowfit.keep_room(self)
        self.resize(560, 520)

    def __getattr__(self, name):
        if name == "form":
            raise AttributeError(name)
        return getattr(self.form, name)

    @property
    def confirm(self):
        return self.form.confirm

    @confirm.setter
    def confirm(self, fn):
        self.form.confirm = fn


class RenameWindow(QDialog):
    def __init__(self, projects, path, finder=None, parent=None, wcid=None):
        super().__init__(parent)
        from core.weenie import rename as R
        self.setWindowTitle(RENAME_TITLE)
        self.projects = projects
        self.path = os.path.normpath(path)
        self.finder = finder or R.find_refs
        self.confirm = lambda title, text: ask_anyway(self, title, text)
        self.answer = None
        self.refs = None               # searched once, when the WCID first differs
        text, w = read_start(projects, "file", self.path)
        self.weenie = w if text is not None else None
        self.old = w.class_id if self.weenie is not None else None
        self.old_name = (w.name or "") if self.weenie is not None else ""
        self.old_class = (w.class_name or "") if self.weenie is not None else ""
        self.said = QLabel(f"Rename {os.path.basename(self.path)}: a new name, a new WCID, or both."
                           if self.weenie is not None else f"{os.path.basename(self.path)} cannot be read: {w}")
        self.said.setWordWrap(True)
        self.name = QLineEdit(self.old_name)
        self.wcid = WcidBox()
        kind = _kind_of(text, w) if self.weenie is not None else None
        n, words = offer_for(projects, kind)
        tail = f" {words}" if n is not None else ""
        self.wcid.offer(self.old, NOW_WORDS + tail)
        self.class_line = secondary(QLabel(""))
        self.file_line = secondary(QLabel(""))
        self.refs_head = QLabel("")
        self.refs_head.setWordWrap(True)
        self.refs_list = QTreeWidget()
        self.refs_list.setHeaderLabels(list(REF_COLUMNS))
        self.refs_list.setRootIsDecorated(False)
        self.refs_list.setTextElideMode(Qt.ElideRight)       # a line's whole text is its tooltip
        head = self.refs_list.header()
        head.setStretchLastSection(False)
        for c, mode in enumerate((QHeaderView.ResizeToContents, QHeaderView.ResizeToContents,
                                  QHeaderView.Stretch, QHeaderView.Stretch)):
            head.setSectionResizeMode(c, mode)
        self.refs_list.setMinimumHeight(140)
        self.why = QLabel("")
        self.why.setWordWrap(True)
        self.cancel = QPushButton(CANCEL)
        self.go = QPushButton(RENAME)
        self.go.setDefault(True)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.addRow("Name", self.name)
        form.addRow("WCID", self.wcid)
        form.addRow("", self.class_line)
        form.addRow("", self.file_line)
        buttons = button_row(self.go, self.cancel, beside=self.why)
        v = QVBoxLayout(self)
        v.addWidget(self.said)
        v.addLayout(form)
        v.addWidget(self.refs_head)
        v.addWidget(self.refs_list, 1)
        v.addLayout(buttons)
        windowfit.keep_room(self)
        self.resize(860, 480)
        self.name.textChanged.connect(lambda _t: self._follow())
        self.wcid.changed.connect(self._follow)
        self.cancel.clicked.connect(self.reject)
        self.go.clicked.connect(self.try_rename)
        if wcid is not None and self.weenie is not None:
            self.wcid.edit.setText(str(int(wcid)))      # a number typed elsewhere (the NPC Builder's WCID box)
        self._follow()

    def _new(self):
        return self.wcid.value(), trim_name(self.name.text())

    def _follow(self):
        n, name = self._new()
        ok = self.weenie is not None and n is not None and bool(name)
        changed = ok and (n != self.old or name != self.old_name)
        cls = suggest_class_name(self.old_class, n, name) if ok else ""
        self.class_line.setText(f"Class name: {cls}" if cls else "")
        self.file_line.setText(f"File: {filename_for(n, name)}" if ok else "")
        why = ("" if changed else WHY_SAME) if ok else (WHY_WCID if n is None else WHY_NAME)
        if self.weenie is None:
            why = self.said.text()
        self.go.setEnabled(changed)
        self.go.setToolTip(why or f"Rename {os.path.basename(self.path)} to {filename_for(n, name)}")
        self.why.setText(why or (alias_warning(n) if n and n != self.old else ""))
        self._show_refs(n if ok and n != self.old else None)

    def _show_refs(self, new):
        """The references to the old WCID, listed while the WCID differs: each line now and
        after; the ticks kept as he leaves them."""
        if new is None:
            self.refs_head.hide()
            self.refs_list.hide()
            return
        project = self.projects.current() if self.projects is not None else None
        if self.refs is None:
            self.refs = self.finder(self.projects, self.old, skip=(self.path,)) if project else []
            for r in self.refs:
                r.old_name = self.old_name
            self.refs_list.clear()
            for r in self.refs:
                it = QTreeWidgetItem([os.path.basename(r.path), str(r.line), r.text.strip(), ""])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked)
                it.setToolTip(0, f"{r.path}\n{r.what()}")
                it.setToolTip(2, r.text.strip())
                self.refs_list.addTopLevelItem(it)
            self.refs_list.itemChanged.connect(self._ticked)
        for i, r in enumerate(self.refs):
            it = self.refs_list.topLevelItem(i)
            it.setText(3, r.after(new, self.name.text()).strip())
            it.setToolTip(3, r.after(new, self.name.text()).strip())
        if not project:
            self.refs_head.setText(REFS_NO_PROJECT.format(old=self.old))
        elif self.refs:
            self.refs_head.setText(REFS_HEAD.format(old=self.old, name=project, new=new))
        else:
            self.refs_head.setText(REFS_NONE.format(old=self.old, name=project))
        self.refs_head.show()
        self.refs_list.setVisible(bool(self.refs))

    def _ticked(self, item, _col):
        i = self.refs_list.indexOfTopLevelItem(item)
        if 0 <= i < len(self.refs or ()):
            self.refs[i].tick = item.checkState(0) == Qt.Checked

    def try_rename(self):
        """Rename: a changed WCID checked as Save checks it, one question when anything is
        wrong (Go back keeps the window open); then the answer is kept and the window closes."""
        n, name = self._new()
        if not self.go.isEnabled():
            return False
        problems = ()
        if n != self.old:
            from core.weenie.rename import target_of
            found = check_wcid(self.projects, n, name, target_of(self.path, n, name),
                               class_name=suggest_class_name(self.old_class, n, name))
            if found.problems and not self.confirm(CHECK_TITLE, check_text(found)):
                return False
            problems = tuple(found.problems)
        self.answer = {"path": self.path, "wcid": n, "name": name, "old": self.old, "checked": problems,
                       "refs": [r for r in (self.refs or ()) if r.tick] if n != self.old else []}
        self.accept()
        return True


def ask_new(parent, projects, start=None, note="", kinds=()):
    """Show the New weenie window (`note`: a line under its heading; `kinds`: only those listed); its answer,
    or None."""
    box = NewWeenieWindow(projects, start, parent, note, kinds)
    box.exec()
    return box.answer


def ask_rename(parent, projects, path, wcid=None):
    """Show the Rename… window, its WCID box holding `wcid` when given; its answer, or None."""
    box = RenameWindow(projects, path, parent=parent, wcid=wcid)
    box.exec()
    return box.answer

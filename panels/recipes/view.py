"""The recipe editor: open a recipe .sql, change any part of it, save it.

What a recipe is and what every field does is in `core/recipe/` (the model, the
reader and writer that reproduce ACE's own files byte for byte, the meaning of each
field read from ACE's source, and the checks). This panel is the form over that.

**Where the work happens.** A recipe file is a few kilobytes (the largest in ACE-World
is 9068, with 0.4 MB of cook book): it is read on the GUI thread and the preview is
written on it, a hundred milliseconds after the last edit rather than on each key. The
one bulk job is reading the folder the file is in, to see whether a pair or an id is
used twice there (the 2,766 retail recipes take 0.8s in the container): it runs on a
`QThread`, and its answer is a dictionary lookup per check (`SetIndex`). Nothing
computes while drawing.

**What changes a file.** Only File ▸ "Save recipe" (the open file, Ctrl+S) and "Save
recipe as…" (Ctrl+Shift+S; rows of the window's File menu, `file_rows`, not buttons: a name he
chooses, with a default named the way ACE-World names recipe files, and refused if
it holds an underscore). Opening, editing and checking write nothing. A problem found
is shown and never fixed.

**The library.** The first page, "Library", lists every stock recipe
(`panels/recipes/library.py`, over `core/recipe/library.py`); "Open a copy" there
starts a new recipe from one, under the next free id (`next_id`: one past the highest
of the library's and the folder's), with no file. A recipe that came from the library
is refused a save into the base ACE folder, as is any recipe, from a file of his own or
new: the base folder is ACE's own, so a save there is refused and the status says to save in
a project folder (`_write`).

**Templates**. The third page lists the templates folder's recipe
files (`core/templatelist.py`): "Use a copy" starts a new recipe from one under the
current project's next free id, with no file, as a library copy does; "Edit this
template" opens the template's own file. "Save as template…" writes a copy of the
recipe open, as it is now, into the templates folder's `recipes` folder
(`core/templateproject.py`) under its own id (a template has no ranges), and the recipe
open is not changed.

**The current project** (the Project menu, `services["projects"].current()`; the
panel has no project choice of its own) makes `next_id` its next free recipe id when
it has recipe id ranges, and `_write` ask before a save under an id in another
project's range (`_gate_id`); with no "projects" service it does neither. A line at
the top names it, and follows a change made in the menu at once. "Save as..." of a
recipe with no file yet starts in the project's `recipes` folder
(`core/projectfolders.py`), made just before the save dialog opens and taken away
again when nothing was saved into it.

**Editing keeps what it was not told to change.** An editor writes its own field when
the person types in it. A message he did not touch stays null or empty as the file had
it; a number is not clamped (`widgets.NumEdit`); a column ACE's server never reads is
shown, editable, and kept.
"""
import os

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox,
                               QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from core import baseace, pathsay, projectfolders, prompts, safewrite, settings, sqlcolour, templateproject
from core.fileact import RELOAD, FileRow, may_reload, offer
from core.filemenu import hint
from core.projects import NO_PROJECT
from core.recipe import cook, library, meaning, rules, usable
from core.recipe.files import default_file_name, description, read_folder
from core.recipe.model import ModGroup, Recipe, new_recipe
from core.recipe.sqlread import RecipeError, SqlParseError, parse_file
from core.recipe.sqlwrite import write
from core.roomy import Flow, Pages, loose
from core.templatelist import TemplateList

from .cookbook import CookTab
from .groups import GroupBox
from .library import LibraryPage
from .rows import RequirementTable
from .widgets import NameIndex, NumEdit, PickCombo, WcidEdit

K = "panel.recipes."
AS_TEMPLATE = "Save as template…"
SAVE, SAVE_AS = "Save recipe", "Save recipe as\u2026"      # File's rows
NEW_WORDS, OPEN_WORDS = "New recipe\u2026", "Open a recipe .sql\u2026"     # rows of File (Ctrl+N, Ctrl+O)
TEMPLATE_PROMPT = "recipes.template"          # core/prompts.py: the save confirmation that can be turned off
TEMPLATES_PAGE = "Templates"
COOK_TAB = "Cook Book (source \u2192 target pairs)"
MODS_TAB = "Modifications"
# The Recipes panel's labels follow ACEForge's recipe screen: its names for the fields, with the SQL column beside each. ACEForge is MIT
# licensed, (c) 2025 ACEForge Contributors; see README.md, "Credits".
CREDIT = "Field names after ACEForge's recipe editor (MIT licence, \u00a9 2025 ACEForge Contributors)"
REFRESH_MS = 100


def ask(parent, title, text):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


def ask_leave(parent, title, text):
    """Save, Discard or Cancel: "save", "discard" or "cancel" (closing the box is Cancel)."""
    box = QMessageBox(QMessageBox.Question, title, text,
                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, parent)
    box.setDefaultButton(QMessageBox.Save)
    got = box.exec()
    return {QMessageBox.Save: "save", QMessageBox.Discard: "discard"}.get(got, "cancel")


class _Scan(QThread):
    """Reads the recipes in a folder, off the GUI thread."""
    done = Signal(object, object, str)

    def __init__(self, folder, parent=None):
        super().__init__(parent)
        self.folder = folder

    def run(self):
        found, skipped = read_folder(self.folder, stop=self.isInterruptionRequested)
        if not self.isInterruptionRequested():
            self.done.emit(found, skipped, self.folder)


class _Facts(QThread):
    """Reads the facts of the cook book's weenies that decide whether a crafting item can
    be used on the item it is paired with (`core/recipe/usable.py`): from the current
    project's weenie folder where it has the file, else from the Base ACE library. Off
    the window's thread, since a cook book can name thousands."""
    done = Signal(object)

    def __init__(self, wcids, folder, parent=None):
        super().__init__(parent)
        self.wcids, self.folder = sorted(wcids), folder

    def run(self):
        try:
            files = usable.project_files(self.folder) if self.folder else {}
            got = {}
            usable.read_facts(self.wcids, files, baseace.library(), got)
        except Exception:                 # no facts: the checks that need them stay quiet
            got = {}
        if not self.isInterruptionRequested():
            self.done.emit(got)


class RecipePanel(QWidget):
    def __init__(self, services):
        super().__init__()
        self.services = services
        self.lk = services["lookups"]
        self.names = self.lk.weenie_names
        self.name_index = NameIndex(self.names)      # one search shared by every id box
        self.rf = None
        self.path = None
        self.dirty = False
        self._let_go = False          # Discard all was answered for a recipe that has no file
        self.problems = []
        self.folder = settings.load_value(K + "folder", "") or ""
        self._scan = None
        self._scanned = None          # [RecipeFile] of the folder last read
        self._scanned_folder = None
        self._skipped = []
        self._index = None
        self._facts = {}              # weenie id -> usable.Facts, or None when not found
        self._facts_thread = None
        self._loading = False
        self.fields = {}
        self.from_stock = False       # the recipe open came from the library
        self.id_note = ""             # whose recipe id range the id offered came from
        self._gated = None            # the id the user said "Save anyway" to
        # closing the window asks about an unsaved recipe with every panel's work
        # (core/unsaved.py)
        if services.get("unsaved") is not None:
            services["unsaved"].register("Recipes", self.unsaved_work, self.save_unsaved,
                                         self.discard_unsaved)

        # the user answers these; a test replaces them
        self.confirm = lambda title, text: ask(self, title, text)
        self.ask_leave = lambda title, text: ask_leave(self, title, text)
        self._confirm_own = self.confirm      # so a save confirmation knows a test from him
        self.alert = lambda title, text: QMessageBox.warning(self, title, text)
        self.ask_open = self._ask_open
        self.ask_save = self._ask_save
        self.ask_new = self._ask_new

        lay = QVBoxLayout(self)
        bar = QWidget()
        flow = Flow(bar)
        # New, Open and Reload from disk are rows of File too, as Save, Save as… and Save as template… are
        self.new_button = FileRow(NEW_WORDS, self, self.new_dialog)
        self.open_button = FileRow(OPEN_WORDS, self, self.open_dialog)
        self.reload_row = FileRow(RELOAD, self, self.reload)
        self.save_button = FileRow(SAVE, self, self.save)
        self.save_as_button = FileRow(SAVE_AS, self, self.save_as)
        self.as_template = FileRow(AS_TEMPLATE, self, lambda: self.save_as_template())
        offer(services, "recipes", self.file_rows, self.unsaved_work)
        self.project_line = QLabel("")
        self.project_line.setToolTip("The project a new recipe belongs to, chosen in the Project menu: its "
                                     "recipe id ranges (set in the Project panel) decide the id a new recipe "
                                     "is offered, and saving under another project's id is asked about.")
        flow.addWidget(self.project_line)
        self.projects = services.get("projects")
        self.project_line.setVisible(self.projects is not None)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
        self._project_changed("current")
        lay.addWidget(bar)
        self.file_label = QLabel("No recipe open: open a recipe .sql, or start a new one.")
        self.file_label.setWordWrap(True)
        lay.addWidget(self.file_label)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        loose(self.status)
        lay.addWidget(self.status)

        self.split = QSplitter(Qt.Vertical)
        self.tabs = Pages()
        self._build_recipe_tab()
        self.cook_tab = CookTab(self)
        self.tabs.addTab(self.cook_tab, COOK_TAB)
        self._build_requirements_tab()
        self._build_groups_tab()
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.preview.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        sqlcolour.attach(self.preview)
        self.tabs.addTab(self.preview, "SQL that will be saved")
        self.split.addWidget(self.tabs)

        low = QWidget()
        ll = QVBoxLayout(low)
        ll.setContentsMargins(0, 0, 0, 0)
        self.problem_header = QLabel("Problems")
        ll.addWidget(self.problem_header)
        self.problem_list = QListWidget()
        self.problem_list.setMinimumHeight(48)
        ll.addWidget(self.problem_list)
        self.split.addWidget(low)
        self.split.setStretchFactor(0, 4)
        self.split.setStretchFactor(1, 1)
        # the library beside the editor: the library is what is seen with nothing open
        self.library = LibraryPage(self)
        self.pages = Pages()
        self.pages.addTab(self.library, "Library")
        self.pages.addTab(self.split, "The recipe open")
        self.templates = TemplateList(self.projects, projectfolders.RECIPES, noun="recipe")
        self.templates.use.connect(lambda path: self.open_template(path))
        self.templates.edit.connect(lambda path: self.edit_template(path))
        self.pages.addTab(self.templates, TEMPLATES_PAGE)
        lay.addWidget(self.pages, 1)
        settings.restore_splitter(self.split, K + "split")
        self.split.splitterMoved.connect(lambda *_a: settings.keep_splitter(self.split, K + "split"))

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._refresh)
        self.tabs.setEnabled(False)
        self._update_buttons()

    # ---- dialogs (replaced by a test) ----------------------------------------------
    def _ask_open(self, start):
        p, _ = QFileDialog.getOpenFileName(self, "Open a recipe", start, "Recipe SQL (*.sql)")
        return p or None

    def _ask_save(self, start):
        p, _ = QFileDialog.getSaveFileName(self, "Save the recipe as", start, "Recipe SQL (*.sql)")
        return p or None

    def _ask_new(self, start):
        """The new recipe's id and its first three answers, or None when cancelled:
        {"id": text, "source": wcid or None, "target": ..., "made": ...}."""
        dlg = QDialog(self)
        dlg.setWindowTitle("New recipe")
        form = QFormLayout(dlg)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.addRow(self._about(
            "A recipe is: use the crafting item on another item, and get something. Fill in "
            "what you know; everything can be changed afterwards, and nothing is saved "
            f"until {hint(SAVE_AS)}."))
        rid = QLineEdit(start)
        if self.id_note:
            form.addRow(self._about(self.id_note))
        rid.setToolTip("The recipe's own number. A recipe file with this number replaces any "
                       "recipe the server already has under it.")
        source, target, made = (WcidEdit(self.name_index) for _ in range(3))
        form.addRow("Recipe id (a number)", rid)
        form.addRow("Crafting item is (the item the player uses)", source)
        form.addRow("Used on item is (more can be added after)", target)
        form.addRow("Success gets you (leave empty to make nothing)", made)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)
        if dlg.exec() != QDialog.Accepted:
            return None
        return {"id": rid.text().strip(), "source": source.value() or None,
                "target": target.value() or None, "made": made.value() or None}

    # ---- the recipe tab -----------------------------------------------------------
    def _page(self):
        page = QWidget()
        return page, QVBoxLayout(page)

    def _about(self, text):
        """A section's plain-words explanation, wrapped: plain text, as easy to read
        as the fields, with a little air under it before the first field."""
        label = QLabel(text)
        label.setWordWrap(True)
        label.setContentsMargins(0, 0, 0, 6)
        return label

    def _section(self, title, layout=None):
        """(a group box titled in bold, the layout to fill): the headings are what the
        eye finds first on a long page, and the fields under them stay plain."""
        box = QGroupBox(title)
        heading = box.font()
        heading.setBold(True)
        box.setFont(heading)
        inner = QWidget()
        plain = inner.font()
        plain.setBold(False)
        inner.setFont(plain)
        holder = QVBoxLayout(box)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.addWidget(inner)
        lay = layout(inner) if layout is not None else self._form()
        if layout is None:
            inner.setLayout(lay)
        return box, lay

    def _retired_toggled(self, on):
        settings.save_value(K + "retired skills", bool(on))
        box = self.fields["skill"]
        box.choices = meaning.skill_choices(bool(on))
        keep = box.value()
        box._fill()
        box.set_value(keep if keep is not None else 0)

    def _ignored_toggled(self, on):
        settings.save_value(K + "show ignored", bool(on))
        self.ignored_box.setVisible(bool(on))

    def _form(self):
        f = QFormLayout()
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        return f

    def _editor(self, attr, kind, tip):
        if kind == "skill":
            w = PickCombo(meaning.skill_choices(self.retired_skills.isChecked()), letters=14,
                          others={v: f"{n}  (retired or unused)" for v, n in meaning.skill_choices()})
            w.picked.connect(lambda v: self._set(attr, v))
        elif kind == "tinker":
            w = PickCombo([(v, f"{v}  {label}") for v, label in meaning.TINKER_CHOICES], letters=22)
            w.picked.connect(lambda v: self._set(attr, v))
        elif kind == "wcid":
            w = WcidEdit(self.name_index)
            w.changed.connect(lambda v: self._set(attr, v))
        elif kind == "int":
            w = NumEdit("uint", width=10)
            w.changed.connect(lambda v: self._set(attr, v))
        elif kind == "float":
            w = NumEdit("float", width=10)
            w.changed.connect(lambda v: self._set(attr, float(v)))
        else:
            w = QLineEdit()
            w.textEdited.connect(lambda t: self._set(attr, t or None))
        w.setToolTip(tip)
        self.fields[attr] = w
        return w

    def _build_recipe_tab(self):
        page, lay = self._page()
        self.recipe_note = QLabel("")
        self.recipe_note.setWordWrap(True)
        lay.addWidget(self.recipe_note)
        self.start_button = QPushButton("Start a recipe with this id")
        self.start_button.clicked.connect(self.start_recipe)
        lay.addWidget(self.start_button)

        self.recipe_box = QWidget()
        rl = QVBoxLayout(self.recipe_box)
        rl.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.recipe_box)

        self.how_label = self._about(meaning.HOW_IT_WORKS)
        rl.addWidget(self.how_label)
        self.pair_label = QLabel("")
        self.pair_label.setWordWrap(True)
        self.pair_button = QPushButton("Set the Cook Book pairs...")
        self.pair_button.setToolTip("Go to the \"Cook Book\" page: the crafting item and the items "
                                    "it is used on")
        self.pair_button.clicked.connect(lambda _c=False: self.tabs.setCurrentWidget(self.cook_tab))
        rl.addWidget(self.pair_label)
        bar = QWidget()
        Flow(bar).addWidget(self.pair_button)
        rl.addWidget(bar)
        self.retired_skills = QCheckBox("List the retired and unused skills too")
        self.retired_skills.setToolTip(
            "Off: the skill list holds the skills a player can have now (ACE's ValidSkills). "
            "On: also the ones ACE marks Retired or Unimplemented (Axe, Sword, Gearcraft...). "
            "A recipe that already uses one shows it either way.")
        self.retired_skills.setChecked(bool(settings.load_value(K + "retired skills", False, bool)))
        self.retired_skills.toggled.connect(self._retired_toggled)
        self.show_ignored = QCheckBox("Show the columns the server ignores")
        self.show_ignored.setToolTip(meaning.IGNORED_ABOUT)
        self.show_ignored.setChecked(bool(settings.load_value(K + "show ignored", False, bool)))
        self.show_ignored.toggled.connect(self._ignored_toggled)

        head = self._form()
        self.id_edit = NumEdit("uint", width=10)
        self.id_edit.setToolTip("The recipe's id: its row's key. The file starts with a "
                                "DELETE of this id, so importing it replaces that recipe.")
        self.id_edit.changed.connect(self._set_id)
        head.addRow("Recipe ID  (id)", self.id_edit)
        rl.addLayout(head)

        for title, about, fields in meaning.SECTIONS:
            box, form = self._section(title)
            form.addRow(self._about(about))
            for attr, label, kind, tip in fields:
                form.addRow(label, self._editor(attr, kind, tip))
            rl.addWidget(box)
            if fields[0][0] == "skill":
                form.addRow("", self.retired_skills)
                self.chance_skill = NumEdit("uint", width=6)
                self.chance_skill.show_value(200)
                self.chance_skill.changed.connect(lambda _v: self._chance())
                # The answer has a line of its own, two lines tall whatever it says:
                # beside the number it wrapped differently for each answer, and the
                # page jumped as he typed.
                self.chance_label = QLabel("")
                self.chance_label.setWordWrap(True)
                self.chance_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
                self.chance_label.setFixedHeight(2 * self.chance_label.fontMetrics().lineSpacing() + 4)
                bold = self.chance_label.font()
                bold.setBold(True)
                self.chance_label.setFont(bold)
                row = QWidget()
                fl = Flow(row)
                fl.addWidget(QLabel("for a player whose skill is"))
                fl.addWidget(self.chance_skill)
                form.addRow("Try the chance", row)
                form.addRow("", self.chance_label)

        box, bl = self._section(meaning.DESTROY_TITLE, QVBoxLayout)
        bl.addWidget(self._about(meaning.DESTROY_ABOUT))
        for title, stem, who, when in meaning.DESTROYS:
            sub = QGroupBox(title)
            form = self._form()
            sub.setLayout(form)
            # the two numbers share a line (they wrap apart in a narrow window): four
            # blocks of three rows each made the page a third longer than it need be
            numbers = QWidget()
            nl = Flow(numbers)
            for part, label, kind in meaning.DESTROY_LABELS:
                tip = meaning.DESTROY_HELP[part].format(who=who, when=when)
                editor = self._editor(f"{stem}_{part}", kind, tip)
                if kind == "text":
                    form.addRow(numbers)
                    form.addRow(label, editor)
                else:
                    pair = QWidget()
                    pl = QHBoxLayout(pair)
                    pl.setContentsMargins(0, 0, 12, 0)
                    pl.addWidget(QLabel(label))
                    pl.addWidget(editor)
                    nl.addWidget(pair)
            bl.addWidget(sub)
        rl.addWidget(box)

        bar = QWidget()
        Flow(bar).addWidget(self.show_ignored)
        rl.addWidget(bar)
        box, form = self._section(meaning.IGNORED_TITLE)
        self.ignored_box = box
        form.addRow(self._about(meaning.IGNORED_ABOUT))
        for attr, label, kind, tip in meaning.IGNORED:
            form.addRow(label, self._editor(attr, kind, tip))
        form.addRow("Last modified", self._editor(
            "last_modified", "text",
            "The database's own record of when the row changed, written as ACE writes it "
            "(yyyy-MM-dd HH:mm:ss). ACE's recipe code does not read it."))
        if not self.show_ignored.isChecked():   # hidden only: shown, it comes with its layout, not as a window
            box.hide()
        rl.addWidget(box)
        self.credit = QLabel(CREDIT)
        self.credit.setEnabled(False)          # dimmed: a credit, not a control
        self.credit.setWordWrap(True)
        lay.addWidget(self.credit)
        lay.addStretch(1)
        self.tabs.addTab(page, "Recipe")

    def _build_requirements_tab(self):
        page, lay = self._page()
        intro = QLabel("Requirements are checked before anything else, one object at a "
                       "time. " + meaning.REQUIREMENT_RULE)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.req_tables = {}
        for index, title in ((0, "The target item (the one it is used on)"),
                             (1, "The source item (the one that is used)"),
                             (2, "The player"), (None, "Other objects (never checked)")):
            t = RequirementTable(self, index, title)
            self.req_tables[index] = t
            lay.addWidget(t)
        lay.addStretch(1)
        self.tabs.addTab(page, "Requirements")

    def _build_groups_tab(self):
        page, lay = self._page()
        intro = QLabel("A modification group (ACE's recipe_mod) is a set of changes made after the craft, when it "
                       "succeeds or when it fails. Groups run in this order.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        bar = QWidget()
        flow = Flow(bar)
        self.add_group_button = QPushButton("+ Add Modification group")
        self.add_group_button.clicked.connect(self.add_group)
        flow.addWidget(self.add_group_button)
        lay.addWidget(bar)
        self.group_holder = QVBoxLayout()
        lay.addLayout(self.group_holder)
        lay.addStretch(1)
        self.group_boxes = []
        self.tabs.addTab(page, MODS_TAB)

    # ---- loading ---------------------------------------------------------------------
    def open_dialog(self):
        if not self._leave("open another recipe"):
            return False
        path = self.ask_open(self.path and os.path.dirname(self.path) or self.folder)
        return self.open_path(path) if path else False

    def new_dialog(self):
        if not self._leave("start a new recipe"):
            return False
        got = self.ask_new(self.next_id())
        if got is None:
            return False
        text = str(got.get("id") or "")
        if not text.isdecimal() or int(text) > 0xFFFFFFFF:
            self.status.setText(f"{text!r} is not a recipe id: it must be a whole number.")
            return False
        return self.new_path(int(text), got.get("source"), got.get("target"), got.get("made"))

    def project_name(self):
        """The current project's name (the Project menu's), or None."""
        return self.projects.current() if self.projects is not None else None

    def _project_changed(self, _what):
        if hasattr(self, "as_template") and hasattr(self, "save_button"):
            self._update_buttons()
        self._facts = {}              # a project's own weenie files may differ
        name = self.project_name()
        self.project_line.setText(f"Project: {name}" if name else NO_PROJECT)

    def _plain_next_id(self):
        top = [f.recipe_id for f in self._scanned or ()]
        if self.library.lib is not None and self.library.lib.entries:
            top.append(self.library.lib.highest())
        return str(max(top) + 1) if top else ""

    def next_id(self):
        """The id offered for a new recipe, as text: the current project's next free
        recipe id when it has recipe id ranges with room (skipping every id a project's
        file, base ACE, the folder read or the stock library uses), else one past the
        highest of the folder read and of the stock recipes; "" when neither is in
        hand. `id_note` says, in one line, whose range it came from or why not."""
        text, self.id_note = self._plain_next_id(), ""
        name, projects = self.project_name(), self.services.get("projects")
        project = projects.registry.find(name) if projects is not None and name else None
        if project is None:
            if not name:
                self.id_note = ("No project is chosen: the id is one past the highest recipe "
                                "id in use (ACE's own included).")
            return text
        if not project.recipe_ranges:
            lib = self.library.lib
            top = lib.highest() if lib is not None and lib.entries else 0
            if top and text == str(top + 1):
                above = f"one past ACE's highest ({top})"
            else:                         # the folder read has a higher one, or ACE's are not read yet
                above = "one past the highest in use" + (f" ({int(text) - 1})" if text else "")
            self.id_note = (f"No recipe id range in this project, so the id is {above}. Give "
                            "the project its own in Project \u25b8 Recipes \u25b8 Recipe id ranges.")
            return text
        taken = {f.recipe_id for f in self._scanned or ()}
        if self.library.lib is not None:
            taken |= {e.id for e in self.library.lib.entries}
        got = projects.next_recipe_id(project.name, taken)
        if got is None:
            self.id_note = f"{project.name}'s recipe id ranges are full."
            return text
        held = [r for n, r in projects.recipe_range_of(got) if n == project.name]
        self.id_note = (f"{got} is the next free id in {project.name}'s recipe id range"
                        + (f" {held[0].text()}." if held else "."))
        return str(got)

    def _gate_id(self, path):
        """True to go ahead. A recipe whose id lies in ANOTHER project's recipe id
        range is asked about once (`confirm`: save anyway, or go back); a recipe
        outside its own project's ranges is only said, in the status line after."""
        self._note = ""
        projects = self.services.get("projects")
        rid = self.rf.recipe_id
        if projects is None or rid is None:
            return True
        own = self.project_name() or getattr(projects.project_of(path)[0], "name", None)
        others = sorted({n for n, _r in projects.recipe_range_of(rid) if n != own})
        if others and self._gated != rid:
            if not self.confirm("Check the recipe id",
                                f"Recipe id {rid} is inside the recipe id range of "
                                + ", ".join(others) + ".\n\nSave it anyway?"):
                self.status.setText(f"Not saved: recipe id {rid} is in {others[0]}'s recipe id range.")
                return False
            self._gated = rid
        project = projects.registry.find(own) if own else None
        if project is not None and project.recipe_ranges \
                and not any(rid in r for r in project.recipe_ranges):
            self._note = f"  Recipe {rid} is outside {project.name}'s recipe id ranges."
        return True

    def open_stock(self, entry, copy=True):
        """Put a stock recipe into the editor with no file: a copy under the next
        free id, or as it is under its own. False, with why on the status line."""
        what = "open a copy of a stock recipe" if copy else "open a stock recipe"
        if not self._leave(what):
            return False
        try:
            rf = library.copy_as(entry, int(self.next_id())) if copy \
                else library.open_whole(entry)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError) as e:
            self.status.setText(f"Not opened: {e}")
            return False
        self._adopt(rf, None)
        self.from_stock = True
        if copy:
            self.status.setText(
                f"A copy of stock recipe {entry.id}, as new recipe {rf.recipe_id}: nothing "
                f"is saved until {hint(SAVE_AS)}." + (f" {self.id_note}" if self.id_note else ""))
        else:
            self.status.setText(
                f"Stock recipe {entry.id}, as ACE-World has it, with no file. Save as would "
                "write a file of your own under the same id, which replaces the stock "
                "recipe on a server that imports it.")
        return True

    # ---- the templates (core/templateproject.py) ------------------------------------
    def open_template(self, path):
        """Start a new recipe from a template: a copy under the next free id, with no
        file. The template's file is not touched. False, with why on the status line."""
        if not self._leave("start from a template"):
            return False
        try:
            rf = parse_file(path)
            if rf.recipe is None:
                raise RecipeError("it only deletes a recipe")
            rf.recipe.id = int(self.next_id())
            rf.path = None
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError) as e:
            self.status.setText(f"Not opened: {os.path.basename(path)}: {e or 'no id is free'}")
            return False
        self._adopt(rf, None)
        self.status.setText(f"A copy of the template {os.path.basename(path)}, as new recipe {rf.recipe_id}: "
                            f"nothing is saved until {hint(SAVE_AS)}." + (f" {self.id_note}" if self.id_note else ""))
        return True

    def edit_template(self, path):
        """Open a template's own file, to change the template itself."""
        if not self._leave("open the template"):
            return False
        if not self.open_path(path):
            return False
        self.status.setText(f"Editing the template {os.path.basename(path)} itself: Save writes the "
                            "template's own file.")
        return True

    def _confirm_template(self, text):
        """The question before a copy is saved as a template: one that can be turned
        off (`core/prompts.py`), since the copy is a new file and never replaces one."""
        swap = prompts.swapped(self, "confirm", self._confirm_own)
        return prompts.ask(TEMPLATE_PROMPT, self, AS_TEMPLATE, text,
                           instead=None if swap is None else (lambda: swap(AS_TEMPLATE, text)))

    def save_as_template(self):
        """Write a copy of the recipe open, as it is now, into the templates folder's
        recipes folder. The recipe open, its file and its unsaved state stay as they
        are. Says what it did."""
        if self.rf is None or self.rf.recipe is None:
            said = "Open or start a recipe first"
            self.status.setText(said)
            return said
        self.flush()
        new = self.rf.recipe.id
        if not self._confirm_template(f"Save a copy of this recipe into your templates folder, "
                                         f"as recipe {new}?\n\nThe recipe open is not changed."):
            said = "Not saved as a template"
            self.status.setText(said)
            return said
        name, text = default_file_name(self.rf, self.names), self.sql()
        try:
            path, tpl = templateproject.save_file(self.projects, projectfolders.RECIPES, name, text)
        except templateproject.TemplateError as e:
            self.status.setText(str(e))
            return str(e)
        self.templates.refresh()
        said = (f"Saved as template recipe {new} in {tpl}: {os.path.basename(path)}. "
                "The recipe open is unchanged.")
        self.status.setText(said)
        return said

    def _in_base(self, path):
        """The base ACE folder a path lies in, or None."""
        base = self.services.get("baseace")
        full = os.path.normcase(os.path.abspath(path))
        for folder in (base.folders if base is not None else ()):
            root = os.path.normcase(os.path.abspath(folder))
            if full == root or full.startswith(root.rstrip("/\\") + os.sep):
                return folder
        return None

    def has_unsaved(self):
        """The one test of unsaved work, for the closing window and for every way of
        replacing the recipe open: it has edits not written, or it has no file yet (a
        new recipe, a copy from the library, a stock recipe opened as it is) and was not
        let go."""
        if self.rf is None:
            return False
        return self.dirty or (self.path is None and not self._let_go)

    def _leave(self, what):
        """True when the recipe open may be replaced to `what`. With unsaved work it asks
        Save / Discard / Cancel first: Save writes it (Save as... for one with no file,
        which may itself be cancelled), Discard goes ahead, Cancel changes nothing."""
        if not self.has_unsaved():
            return True
        why = ("has changes that are not saved" if self.dirty
               else "has not been saved to a file yet")
        answer = self.ask_leave(
            "Unsaved recipe", f"Recipe {self.rf.recipe_id} {why}.\n\nSave it, or discard it "
                              f"and {what}?")
        if answer == "discard":
            return True
        if answer != "save":
            return False
        if self.path is None:
            self.save_as()
        else:
            self.save()
        return not self.has_unsaved()

    def open_path(self, path):
        """Read a recipe file into the editor. False, with the reason on the status
        line and in a message, when it is not one."""
        try:
            rf = parse_file(path)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError) as e:
            self.status.setText(f"Not opened: {e}")
            self.alert("Not a recipe file", f"{os.path.basename(path)}\n\n{e}")
            return False
        self._adopt(rf, path)
        self.status.setText(f"Opened {os.path.basename(path)}.")
        self._remember(os.path.dirname(path))
        return True

    def new_path(self, recipe_id, source=None, target=None, made=None):
        """Start a recipe: its id and, when given, the crafting item, an item it is
        used on (the two make its first cook book pair) and the item a success makes."""
        rf = new_recipe(recipe_id)
        if made:
            rf.recipe.success_wcid = made
            rf.recipe.success_amount = 1
        if source and target:
            cook.add_targets(rf, [source], [target])
        self._adopt(rf, None)
        if source and not target:
            self.cook_tab.extra.append(source)
            self.cook_tab.source = source
            self.cook_tab.refresh()
        left = []
        if not (source and target):
            left.append("say what it works on (the \"Cook Book\" page)")
        if not made:
            left.append("say what a success makes, or what it changes (Modifications)")
        left.append("decide what is destroyed (Destroy Source / Target)")
        self.status.setText(f"New recipe {recipe_id}: nothing is saved until {hint(SAVE_AS)}. Next: "
                            + "; ".join(left) + "." + (f" {self.id_note}" if self.id_note else ""))
        return True

    def _remember(self, folder):
        self.folder = folder
        settings.save_value(K + "folder", folder)
        if folder and folder != self._scanned_folder:
            self.scan(folder)

    def _adopt(self, rf, path):
        self.rf, self.path, self.dirty = rf, path, False
        self._let_go = False
        self.from_stock = False
        self._gated = None
        self.pages.setCurrentWidget(self.split)
        self.cook_tab.extra = []
        self.cook_tab.source = None
        self._load_all()
        self._refresh()

    def start_recipe(self):
        if self.rf is None or self.rf.recipe is not None:
            return
        self.rf.recipe = Recipe(id=self.rf.deleted_id)
        self.rf.deleted_id = None
        self._load_all()
        self.changed()

    def _load_all(self):
        rf = self.rf
        recipe = rf.recipe
        self.tabs.setEnabled(True)
        has = recipe is not None
        self.recipe_box.setVisible(has)
        self.start_button.setVisible(not has)
        self.recipe_note.setText(
            "" if has else f"This file only deletes recipe {rf.deleted_id}: ACE-World "
            "marks a removed recipe this way, and there is nothing else in it to edit.")
        for i in range(1, self.tabs.count() - 1):
            self.tabs.setTabEnabled(i, has)
        self.tabs.setTabEnabled(self.tabs.indexOf(self.preview), True)
        self._loading = True
        try:
            if has:
                self.id_edit.show_value(recipe.id)
                for attr, w in self.fields.items():
                    v = getattr(recipe, attr)
                    if isinstance(w, PickCombo):
                        w.set_value(v)
                    elif isinstance(w, (WcidEdit, NumEdit)):
                        w.show_value(v)
                    else:
                        w.setText("" if v is None else str(v))
                self._chance()
                for t in self.req_tables.values():
                    t.load(recipe)
                self._rebuild_groups()
            self.cook_tab.load(rf)
        finally:
            self._loading = False
        self._update_buttons()

    def _rebuild_groups(self):
        for box in self.group_boxes:
            self.group_holder.removeWidget(box)
            box.setParent(None)
            box.deleteLater()
        self.group_boxes = []
        for n, g in enumerate(self.rf.recipe.groups, 1):
            box = GroupBox(self, g, n)
            self.group_holder.addWidget(box)
            self.group_boxes.append(box)

    # ---- editing ------------------------------------------------------------------------
    def _set(self, attr, value):
        if self._loading or self.rf is None or self.rf.recipe is None:
            return
        setattr(self.rf.recipe, attr, value)
        if attr in ("skill", "difficulty", "salvage_type"):
            self._chance()
        self.changed()

    def _set_id(self, value):
        if self._loading or self.rf is None or self.rf.recipe is None:
            return
        self.rf.recipe.id = value
        self.changed()

    def _chance(self):
        r = self.rf.recipe if self.rf is not None else None
        if r is None:
            return
        skill = self.chance_skill.value() or 0
        if r.salvage_type > 0:
            text = ("A tinkering recipe: the chance comes from the material and "
                    "workmanship, not from the difficulty.")
        elif not meaning.has_roll(r):
            text = "There is no roll: this recipe always succeeds."
        else:
            text = (f"{meaning.success_chance(skill, r.difficulty) * 100:.1f}% "
                    "(and the player must be Trained in the skill)")
        self.chance_label.setText(text)

    def add_group(self):
        if self.rf is None or self.rf.recipe is None:
            return
        self.rf.recipe.groups.append(ModGroup())
        self._rebuild_groups()
        self.changed()

    def remove_group(self, group):
        groups = self.rf.recipe.groups
        if group in groups:
            groups.remove(group)
            self._rebuild_groups()
            self.changed()

    def changed(self):
        """Something was edited: mark it, and refresh the preview and the problems
        shortly, not on each key."""
        if self._loading or self.rf is None:
            return
        self.dirty = True
        self._update_buttons()
        self._timer.start(REFRESH_MS)

    def flush(self):
        """Do the pending refresh now."""
        if self._timer.isActive():
            self._timer.stop()
            self._refresh()

    # ---- preview and problems --------------------------------------------------------------
    def sql(self):
        """The exact text Save would write."""
        return write(self.rf, self.lk) if self.rf is not None else ""

    def _refresh(self):
        rf = self.rf
        if rf is None:
            return
        self.preview.setPlainText(self.sql())
        self.problems = rules.check(rf, self.lk, self._set_index(),
                                    self.library.lib, self._facts_known())
        self.problem_list.clear()
        order = {rules.ERROR: 0, rules.WARNING: 1, rules.NOTE: 2}
        for p in sorted(self.problems, key=lambda p: order[p.severity]):
            self.problem_list.addItem(f"{p.severity.capitalize()}: {p}")
        counts = {s: sum(1 for p in self.problems if p.severity == s) for s in order}
        self.problem_header.setText(
            "No problems found" if not self.problems else
            "Problems: " + ", ".join(f"{n} {s}{'s' if n != 1 else ''}"
                                     for s, n in counts.items() if n))
        self.pair_label.setText(self._pair_text())
        r = rf.recipe
        name = description(rf, self.names) if r is not None else None
        self.file_label.setText(
            f"Recipe {rf.recipe_id}" + (f" - {name}" if name else "")
            + (f"   |   {pathsay.said(self.path)}" if self.path else "   |   not saved yet")
            + ("   |   UNSAVED CHANGES" if self.dirty else ""))

    def _pair_text(self):
        """The cook book in a sentence, for the top of the Recipe page."""
        rf = self.rf
        srcs = cook.sources(rf) if rf is not None else []
        if not srcs:
            return ("Nothing starts this recipe yet: it has no crafting item and no item it "
                    "works on.")
        def named(w):
            return f"{self.names.get(w) or 'weenie'} ({w})"
        parts = []
        for s in srcs[:3]:
            ts = cook.targets_of(rf, s)
            on = named(ts[0]) if len(ts) == 1 else f"{len(ts)} items"
            parts.append(f"{named(s)} used on {on}")
        more = f"; and {len(srcs) - 3} more crafting items" if len(srcs) > 3 else ""
        return "Crafting item: " + "; ".join(parts) + more + "."

    def _facts_known(self):
        """The facts read so far of this cook book's weenies; the ones not yet read are
        asked for on a thread, and the checks run again when they arrive."""
        if self.rf is None or self.rf.recipe is None:
            return {}
        want = {w for c in self.rf.cook for w in (c.source, c.target) if w}
        missing = want - self._facts.keys()
        if missing and (self._facts_thread is None or not self._facts_thread.isRunning()):
            _name, folder = projectfolders.for_current(self.projects, projectfolders.WEENIES)
            self._facts_thread = _Facts(missing, folder, self)
            self._facts_thread.done.connect(self._facts_in)
            self._facts_thread.start()
        return {w: self._facts[w] for w in want if self._facts.get(w) is not None}

    def _facts_in(self, got):
        if self.sender() is not self._facts_thread:
            return
        for w in self._facts_thread.wcids:
            self._facts[w] = got.get(w)
        self._facts_thread.wait()
        self._facts_thread = None
        self._refresh()

    def waiting_for_facts(self):
        return self._facts_thread is not None and self._facts_thread.isRunning()

    def library_arrived(self):
        """The stock recipes have been read: the checks that compare with them run again."""
        if self.rf is not None:
            self._refresh()

    def _set_index(self):
        """The other recipes of the folder, as a lookup, leaving this file out."""
        if not self._scanned:
            return ()
        key = (id(self._scanned), self.path)
        if self._index is None or self._index[0] != key:
            self._index = (key, rules.SetIndex(self._scanned, skip_path=self.path))
        return self._index[1]

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): New recipe… (Ctrl+N); Open a
        recipe .sql… (Ctrl+O) and Reload from disk (F5); Save recipe (Ctrl+S), Save
        recipe as… (Ctrl+Shift+S) and Save as template…."""
        return [(self.new_button, "new"), (self.open_button, "open"), (self.reload_row, "reload"),
                (self.save_button, "save"), (self.save_as_button, "save_as"), self.as_template]

    def reload(self):
        """File ▸ Reload from disk: the open recipe read again from its file, asking
        first when it has changes not saved. False when nothing was read."""
        if self.rf is None or self.path is None:
            return False
        if self.dirty and not may_reload(self, f"Recipe {self.rf.recipe_id}"):
            return False
        return self.open_path(self.path)

    def _update_buttons(self):
        has = self.rf is not None
        self.reload_row.setEnabled(has and self.path is not None)
        self.reload_row.setToolTip("Read the open recipe again from its file" if has and self.path is not None
                                   else "Open a recipe first" if not has
                                   else "A new recipe has no file to read again")
        self.save_button.setEnabled(has)         # a recipe with no file yet: Save asks where (`save`)
        self.save_button.setToolTip("Write the open recipe into its file" if has and self.path is not None else
                                    "Open or start a recipe first" if not has else
                                    "A new recipe has no file yet: this asks where to put it, as "
                                    f"{hint(SAVE_AS)} does")
        self.save_as_button.setEnabled(has)
        self.save_as_button.setToolTip("Write the recipe into a file you choose" if has
                                       else "Open or start a recipe first")
        self.as_template.setEnabled(has)
        self.as_template.setToolTip(
            "Save a copy of the recipe open into your templates folder. The recipe open is not changed."
            if has else "Open or start a recipe first")

    # ---- the folder ------------------------------------------------------------------------
    def scan(self, folder):
        """Read the recipes beside the open file, on a thread, for the checks that need
        the whole set."""
        if self._scan is not None:
            self._scan.requestInterruption()
            self._scan.wait()
        self._scanned = None
        self._scanned_folder = folder
        self._scan = _Scan(folder, self)
        self._scan.done.connect(self._scanned_in)
        self._scan.start()

    def _scanned_in(self, found, skipped, folder):
        if folder != self._scanned_folder:
            return
        self._scanned, self._skipped = found, skipped
        self._index = None
        self.status.setText(self.status.text() + f"  Read {len(found)} recipe{'s' if len(found) != 1 else ''} in the "
                            "folder for the checks across files.")
        self._refresh()

    def waiting_for_scan(self):
        return self._scan is not None and self._scan.isRunning()

    # ---- saving ----------------------------------------------------------------------------
    def save(self):
        """Ctrl+S: into the file the recipe has; a new one has none, so it asks for one as Save
        as does."""
        if self.rf is None:
            return False
        if self.path is None:
            return self.save_as()
        return self._write(self.path)

    def save_as(self):
        if self.rf is None:
            return False
        base = default_file_name(self.rf, self.names)
        where, made = (os.path.dirname(self.path) if self.path else self.folder), []
        if not self.path:
            _name, into = projectfolders.for_current(self.projects, projectfolders.RECIPES)
            if into:
                where, made = into, projectfolders.make_for_dialog(into)
        path = self.ask_save(os.path.join(where, base))
        if not path:
            projectfolders.unmake(made)
            return False
        if not path.lower().endswith(".sql"):
            path += ".sql"
        name = os.path.basename(path)
        if "_" in name:
            self.status.setText(f"Not saved: {name!r} has an underscore. File names here "
                                "may have spaces but never an underscore.")
            self.alert("Not saved", f"The name {name!r} has an underscore; choose one "
                                    "without (spaces are fine).")
            projectfolders.unmake(made)
            return False
        written = self._write(path)
        projectfolders.unmake(made)          # only a folder left empty: one saved into stays
        return written

    def _stop_scan(self):
        """Stop the folder read before a file is swapped in: on Windows a file another
        handle has open cannot be replaced, and the read opens each file in turn.
        The folder being read, or None when no read was running."""
        if self._scan is None or not self._scan.isRunning():
            return None
        self._scan.requestInterruption()
        self._scan.wait()
        return self._scanned_folder

    def _write(self, path):
        """Write the recipe to `path`, unless that lies in a base ACE folder: that
        folder is ACE's own, whatever the recipe came from (library, his own file,
        or new), and a save there is refused."""
        inside = self._in_base(path)
        if inside:
            self.status.setText(f"Not saved: {inside} is the Base ACE folder, which is ACE's own "
                                "and only read. Save in a project folder.")
            self.alert("Not saved", f"{inside} is the Base ACE folder, which is ACE's own: "
                                    "save in a project folder.")
            return False
        self.flush()
        if not self._gate_id(path):
            return False
        text = self.sql()
        stopped = self._stop_scan()
        try:
            safewrite.write_text(path, text)
        except OSError as e:
            self.status.setText(f"Not saved: {e}")
            self.alert("Not saved", str(e))
            if stopped:
                self.scan(stopped)
            return False
        self.path = path
        self.rf.path = path
        self.dirty = False
        self.from_stock = False
        self.status.setText(f"Saved {os.path.basename(path)}." + self._note)
        self._remember(os.path.dirname(path))
        if stopped and self._scanned_folder == stopped:
            self.scan(stopped)           # the stopped read was cut short: read the folder again
        self._rescan_saved(path)
        if self.projects is not None and hasattr(self.projects, "wrote"):
            self.projects.wrote(path)    # the one door every save goes through: the Project panel's Recipes page
        self._update_buttons()
        self._refresh()
        return True

    # ---- the window closing: asked by the shell with every panel's work -------------------
    def unsaved_work(self):
        """The open recipe, when it has changes not saved; a new one says that Save
        all cannot name its file."""
        if not self.has_unsaved():
            return []
        what = f"recipe {self.rf.recipe_id}"
        if self.path is None:
            return [what + f" (new: {hint(SAVE_AS)} asks for its file name, so Save all skips it)"]
        return [f"{what} ({os.path.basename(self.path)})"]

    def save_unsaved(self):
        """Save all: the recipe written into its own file; [why not]."""
        if not self.has_unsaved():
            return []
        if self.path is None:
            return [f"recipe {self.rf.recipe_id} not saved: it is new, so {hint(SAVE_AS)}, on the Recipes "
                    "panel, asks for its file name"]
        if self.save():
            return []
        return [f"recipe {self.rf.recipe_id} not saved: {self.status.text()}"]

    def discard_unsaved(self):
        self.dirty = False
        self._let_go = True

    def _rescan_saved(self, path):
        """Put the file just written into the folder's set, so the checks see it."""
        if self._scanned is None or os.path.normcase(os.path.abspath(os.path.dirname(path))) \
                != os.path.normcase(os.path.abspath(self._scanned_folder)):
            return
        try:
            fresh = parse_file(path)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError):
            return
        here = os.path.normcase(os.path.abspath(path))
        self._scanned = [f for f in self._scanned if os.path.normcase(os.path.abspath(f.path)) != here] + [fresh]
        self._index = None

    def closeEvent(self, event):
        if self._scan is not None:
            self._scan.requestInterruption()
            self._scan.wait()
        if self._facts_thread is not None:
            self._facts_thread.requestInterruption()
            self._facts_thread.wait()
        self.library.stop()
        super().closeEvent(event)


def build(services):
    return RecipePanel(services)

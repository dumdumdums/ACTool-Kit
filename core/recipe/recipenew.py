"""The New recipe window and its chooser: + New ▸ Recipe…, File ▸ New ▸ and the New tab's row (step 9
of the window's rebuild, piece 1, drawn, "yes", and Dec 4: "let's just show them this
pane… I'm concerned the window size jump between the two will be a problem"); and the item tiles the
Recipe tab's flow shares with it.

**One window that never changes size**, "New recipe": "Start from", three radios in one row (Empty,
One of your templates, A Base ACE recipe); "Copy of", a line always there (so nothing moves) saying
nothing is copied, or the chosen recipe's "id name", with "Choose…" at its right, greyed on Empty; the
flow in a framed row, three tiles **Crafting item → Used on → Success makes**, each a muted label, a 56
px icon, the item's "WCID name" (or that none is chosen) and "Find…" under it, which opens the weenie
search the old New recipe window used (`core.recipe.recipewidgets.WcidEdit`, in a small window here, so the
window keeps its size); "Recipe id", a box filled with the next free id and under it the sentence
saying whose range it came from or why there is none (`core.recipe.offer.next_id`, the Recipes panel's
own, the same words); "OK opens the tab, not saved. An item not chosen here is chosen on the tab."; OK
and Cancel. Picking a template or a Base ACE recipe lights "Choose…" and opens at once a small separate
window (`ChooseWindow`): a search box (an item's name, a skill or an id), a list whose rows read "[id]
[crafting item] on [target] → [what it makes] · [skill]", OK and Cancel; OK there puts the recipe on the
"Copy of" line and fills the three tiles, still changeable with Find…. Going back to Empty clears the
line and leaves the tiles. OK is greyed while the id is empty, or while a copy is asked for and none is
chosen. The copy takes the new id, never the one of the recipe copied (the tab makes it).

**Its size**: every line whose words change is as wide as a set number of letters and one line tall,
whatever it holds (`Elided`: the words cut with "…" and the whole in a tip when longer), the sentence
under the id box is three lines tall at any width, and the window lays itself out at its own size
(`SetFixedSize`), so OK and Cancel are always inside it and the window is the same size in every state.

In `core`, as `core.treasurenew` is, so the shell imports no panel's code. **Where the work happens**:
the stock recipes on their thread (`core/recipe/recipestock.py`), the id offered again when they arrive if the
box still holds the first offer; a template is read when the chooser lists them (a folder of a few
files); the icons are decoded off the window's thread (`core/iconpics.py`).
"""
import os

from PySide6.QtCore import QRegularExpression, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLayout,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton, QRadioButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from core import projectfolders as PF
from core.recipe import reciperows as RR
from core import templateproject, theme
from core.recipe import recipestock
from core.recipe import library
from core.recipe.offer import next_id
from core.recipe.sqlread import RecipeError, SqlParseError, parse_file
from core.recipe.recipewidgets import NameIndex, WcidEdit

TITLE = "New recipe"
START, COPY_OF, RECIPE_ID = "Start from", "Copy of", "Recipe id"
EMPTY, TEMPLATE, BASE = "empty", "template", "base"
EMPTY_WORDS, TEMPLATE_WORDS, BASE_WORDS = "Empty", "One of your templates", "A Base ACE recipe"
CHOOSE = "Choose…"
NOTHING_COPIED = "Nothing is copied: the recipe starts empty."
NONE_CHOSEN = "Nothing chosen yet: Choose… picks one."
OK_LINE = "OK opens the tab, not saved. An item not chosen here is chosen on the tab."
OK, CANCEL = "OK", "Cancel"
WHY_ID = "Type a recipe id first: the box is empty."
WHY_COPY = "Choose the recipe to copy, or start from Empty."
# the tiles: the recipe's flow (the tab's too)
SOURCE, TARGET, MADE = "source", "target", "made"
TILE_WORDS = {SOURCE: "Crafting item", TARGET: "Used on", MADE: "Success makes"}
TILE_TIPS = {SOURCE: "The item the player uses (the cook book's source)",
             TARGET: "The item it is used on (the cook book's target)",
             MADE: "What a success gives the player (Success WCID)"}
NO_ITEM = {SOURCE: "None chosen", TARGET: "None chosen", MADE: "Nothing made"}
FIND = "Find…"
FIND_TIP = "Look the weenie up by its name or WCID"
ARROW = "→"
ICON = 56
NAME_LETTERS = 20                     # a tile's "WCID name" line
COPY_LETTERS = 40                     # the "Copy of" line
# the chooser
CHOOSE_TITLES = {BASE: "Choose a Base ACE recipe", TEMPLATE: "Choose one of your templates"}
SEARCH_HINT = "Search by an item's name, a skill or an id"
READING_STOCK = "Reading Base ACE's recipes…"
NO_TEMPLATES = "No recipe templates yet: File ▸ Save as template… on a recipe keeps one."
NO_MATCH = "Nothing matches the search."
LIST_MAX = 400


# ---- small pieces -----------------------------------------------------------------------------
class Elided(QLabel):
    """A line as wide as `letters` average letters and one line tall whatever it holds: longer words
    are cut with "…", the whole in its tip. So a window holding it never changes size."""

    def __init__(self, letters, text="", parent=None):
        super().__init__(parent)
        self.letters, self.whole = letters, ""
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setText(text)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(fm.averageCharWidth() * self.letters, fm.height())

    minimumSizeHint = sizeHint

    def setText(self, text):
        self.whole = text or ""
        self._shown()

    def text(self):
        return self.whole

    def shown(self):
        """The words as drawn (cut with "…" when they are longer than the line)."""
        w = max(self.width(), self.sizeHint().width())
        return self.fontMetrics().elidedText(self.whole, Qt.ElideRight, w)

    def _shown(self):
        got = self.shown()
        QLabel.setText(self, got)
        self.setToolTip(self.whole if got != self.whole else "")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._shown()


def placeholder(size=ICON):
    """The square drawn where an item has no picture (no dat, no item, or no Icon)."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    pen = QColor(128, 128, 128, 160)
    p.setPen(pen)
    p.setBrush(QColor(128, 128, 128, 40))
    p.drawRoundedRect(1, 1, size - 3, size - 3, 6, 6)
    p.end()
    return pix


def name_of(wcid, names, projects=None):
    """A weenie's name: the names loaded, else the current project's own weenie's; "" when none."""
    if not wcid:
        return ""
    got = (names or {}).get(wcid)
    if got:
        return got
    for item in _project_items(wcid, projects):
        return item.found.name or ""
    return ""


def item_words(wcid, names, projects=None, slot=SOURCE):
    """A tile's line: "WCID name", or that none is chosen."""
    if not wcid:
        return NO_ITEM[slot]
    n = name_of(wcid, names, projects)
    return f"{wcid} {n}" if n else f"{wcid} (not in the names loaded)"


def _project_items(wcid, projects):
    if projects is None or not wcid:
        return []
    try:
        items = projects.survey().who_has(wcid)
    except Exception:   # noqa: BLE001 - no scans yet: none
        return []
    cur = projects.current() if hasattr(projects, "current") else None
    return sorted(items, key=lambda i: i.project != cur)


def weenie_path(wcid, projects):
    """The file of a project's weenie of that WCID (the current project's first), or None."""
    got = _project_items(wcid, projects)
    return got[0].found.path if got else None


def in_base(wcid):
    """Whether Base ACE's library holds that weenie."""
    from core import baseace
    lib = baseace.library()
    try:
        return bool(wcid) and lib is not None and lib.data("weenies", wcid) is not None
    except Exception:   # noqa: BLE001 - not there
        return False


def icon_did(wcid, projects=None):
    """The Icon (DID 8) of a weenie: its project file's, else Base ACE's (`core.encounter.canvas.base_icon`);
    None when neither has one."""
    from core.encounter.canvas import _ICON_ROW, base_icon
    path = weenie_path(wcid, projects)
    if path:
        try:
            with open(path, "rb") as fh:
                m = _ICON_ROW.search(fh.read(2_000_000))
            if m:
                return int(m.group(1), 0)
        except OSError:
            pass
    return base_icon(wcid) if wcid else None


class ItemTile(QWidget):
    """One item of a recipe's flow: a muted label, its 56 px icon (a square while there is none), its
    "WCID name" and, in the New window, "Find…" under it."""

    def __init__(self, slot, pictures=None, find=False, parent=None):
        super().__init__(parent)
        self.slot, self.pictures, self.wcid, self.did = slot, pictures, 0, None
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 2)
        v.setSpacing(3)
        self.label = QLabel(TILE_WORDS[slot])
        pal = self.label.palette()
        pal.setColor(self.label.foregroundRole(), theme.secondary_colour(pal))
        self.label.setPalette(pal)
        self.label.setToolTip(TILE_TIPS[slot])
        self.icon = QLabel()
        self.icon.setFixedSize(ICON, ICON)
        self.icon.setAlignment(Qt.AlignCenter)
        self.icon.setPixmap(placeholder())
        self.name = Elided(NAME_LETTERS, NO_ITEM[slot])
        for w in (self.label, self.icon, self.name):
            v.addWidget(w, 0, Qt.AlignHCenter)
        self.find = None
        if find:
            self.find = QPushButton(FIND)
            self.find.setToolTip(FIND_TIP)
            v.addWidget(self.find, 0, Qt.AlignHCenter)
        if pictures is not None:
            pictures.changed.connect(self._arrived)

    def set_item(self, wcid, words, did=None):
        self.wcid, self.did = wcid or 0, did
        self.name.setText(words)
        self._picture()

    def _arrived(self, oid):
        if oid == self.did:
            self._picture()

    def _picture(self):
        got = self.pictures.icon(self.did) if self.pictures is not None and self.did else None
        if got is None:
            self.icon.setPixmap(placeholder())
            self.icon.setToolTip(self.pictures.tooltip(self.did) if self.pictures is not None and self.did else "")
        else:
            self.icon.setPixmap(got.pixmap(32, 32).scaled(ICON, ICON, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.icon.setToolTip(f"Icon 0x{self.did:08X}")

    def has_picture(self):
        return self.pictures is not None and self.did is not None and self.pictures.icon(self.did) is not None


class ItemFlow(QFrame):
    """Crafting item → Used on → Success makes, framed: three `ItemTile`s."""

    def __init__(self, pictures=None, find=False, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 4, 6, 4)
        self.tiles = {}
        for i, slot in enumerate((SOURCE, TARGET, MADE)):
            if i:
                arrow = QLabel(ARROW)
                big = arrow.font()
                big.setPointSizeF(big.pointSizeF() * 1.6)
                arrow.setFont(big)
                h.addWidget(arrow, 0, Qt.AlignVCenter)
            self.tiles[slot] = ItemTile(slot, pictures, find)
            h.addWidget(self.tiles[slot], 1)


def recipe_line(e, names):
    """A chooser's row: "[id] [crafting item] on [target] → [what it makes] · [skill]"."""
    s, t = e.first()
    src = library._named(names, s) if s else "(no crafting item)"
    on = library._named(names, t) if t else "(nothing)"
    if e.count > 1:
        on += f" (+{e.count - 1} more)"
    return f"{e.id} {src} on {on} {ARROW} {library.made_text(e, names)} · {library.skill_name(e.skill)}"


def template_entries(projects):
    """[(path, Entry)] of the recipe templates that read and hold a recipe, by name."""
    out = []
    try:
        got = templateproject.files(projects, PF.RECIPES)
    except Exception:   # noqa: BLE001 - a library it cannot place has none
        got = []
    for _title, path in got:
        try:
            rf = parse_file(path)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError):
            continue
        if rf.recipe is not None:
            out.append((path, library.entry_of(rf)))
    return out


# ---- the chooser ------------------------------------------------------------------------------
class ChooseWindow(QDialog):
    """A Base ACE recipe or one of his templates: a search, the list, OK and Cancel. `answer` once OK:
    (key, Entry) - the key a recipe id (Base ACE's) or a template's path."""

    def __init__(self, kind, entries, names=None, reading=False, parent=None):
        super().__init__(parent)
        self.kind, self.names = kind, names or {}
        self.answer = None
        self.setWindowTitle(CHOOSE_TITLES[kind])
        v = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setClearButtonEnabled(True)
        v.addWidget(self.search)
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        self.list.setMinimumSize(520, 260)
        v.addWidget(self.list, 1)
        self.said = QLabel("")
        self.said.setWordWrap(True)
        v.addWidget(self.said)
        row = QHBoxLayout()
        row.addStretch(1)
        self.ok = QPushButton(OK)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        row.addWidget(self.ok)
        row.addWidget(self.cancel)
        v.addLayout(row)
        self.reading = reading
        self.set_entries(entries)
        self.search.textChanged.connect(lambda _t: self._fill())
        self.list.currentItemChanged.connect(lambda *_a: self._check())
        self.list.itemDoubleClicked.connect(lambda _i: self._done())

    def set_entries(self, entries, reading=False):
        """[(key, Entry)]: the rows' words made once here, searched as typed."""
        self.reading = reading
        self.rows = [(k, e, recipe_line(e, self.names)) for k, e in entries]
        self._fill()

    def _fill(self):
        words = [w for w in self.search.text().lower().split() if w]
        shown = [r for r in self.rows if all(w in r[2].lower() for w in words)]
        self.list.clear()
        for k, e, text in shown[:LIST_MAX]:
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, k)
            it.setToolTip(text)
            self.list.addItem(it)
        self._shown = {k: e for k, e, _t in shown[:LIST_MAX]}
        if self.reading and not self.rows:
            self.said.setText(READING_STOCK)
        elif not self.rows:
            self.said.setText(NO_TEMPLATES if self.kind == TEMPLATE else NO_MATCH)
        elif not shown:
            self.said.setText(NO_MATCH)
        else:
            self.said.setText(f"{len(shown):,} shown" + (f"; the first {LIST_MAX}: search to narrow"
                                                         if len(shown) > LIST_MAX else ""))
        self._check()

    def picked(self):
        it = self.list.currentItem()
        if it is None:
            return None
        k = it.data(Qt.UserRole)
        return k, self._shown.get(k)

    def _check(self):
        self.ok.setEnabled(self.list.currentItem() is not None)

    def _done(self):
        if self.picked() is not None:
            self.answer = self.picked()
            self.accept()


class FindWindow(QDialog):
    """The weenie search for one tile: the old New recipe window's `WcidEdit`, its search open."""

    def __init__(self, slot, index, wcid=0, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{TILE_WORDS[slot]}: find a weenie")
        self.answer = None
        v = QVBoxLayout(self)
        self.box = WcidEdit(index)
        self.box.show_value(wcid or 0)
        self.box.find_button.setChecked(True)
        v.addWidget(self.box)
        row = QHBoxLayout()
        row.addStretch(1)
        self.ok = QPushButton(OK)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        row.addWidget(self.ok)
        row.addWidget(self.cancel)
        v.addLayout(row)
        self.box.changed.connect(lambda _v: self._check())
        self._check()

    def _check(self):
        self.ok.setEnabled(bool(self.box.value()))

    def _done(self):
        if self.box.value():
            self.answer = self.box.value()
            self.accept()


# ---- the New recipe window --------------------------------------------------------------------
class NewRecipeWindow(QDialog):
    """Start from, Copy of, the flow with Find…, Recipe id with its sentence; OK and Cancel. `answer`
    once OK. A suite answers the chooser and the search through `ask_choose` and `ask_find`."""

    def __init__(self, projects, names=None, baseace=None, parent=None):
        super().__init__(parent)
        self.projects, self.names = projects, names or {}
        self.answer = None
        self.copy = None                     # (key, Entry) of the recipe chosen to copy
        self.index = NameIndex(self.names)
        self.stock = recipestock.shared(baseace)
        self.ask_choose = self._ask_choose
        self.ask_find = self._ask_find
        from core.iconpics import IconPictures
        self.pictures = IconPictures(self)
        self.setWindowTitle(TITLE)
        v = QVBoxLayout(self)
        v.setSizeConstraint(QLayout.SetFixedSize)      # as big as what it holds, in every state the same
        form = QFormLayout()
        starts = QWidget()
        sl = QHBoxLayout(starts)
        sl.setContentsMargins(0, 0, 0, 0)
        self.start_group = QButtonGroup(self)
        self.starts = {}
        for key, words in ((EMPTY, EMPTY_WORDS), (TEMPLATE, TEMPLATE_WORDS), (BASE, BASE_WORDS)):
            b = QRadioButton(words)
            self.starts[key] = b
            self.start_group.addButton(b)
            sl.addWidget(b)
        sl.addStretch(1)
        self.starts[EMPTY].setChecked(True)
        form.addRow(START, starts)
        copy = QWidget()
        cl = QHBoxLayout(copy)
        cl.setContentsMargins(0, 0, 0, 0)
        self.copy_line = Elided(COPY_LETTERS, NOTHING_COPIED)
        self.choose = QPushButton(CHOOSE)
        self.choose.setToolTip("Pick the recipe to copy: its items fill the tiles, and it takes the id below")
        self.choose.clicked.connect(lambda _c=False: self.choose_copy())
        cl.addWidget(self.copy_line)
        cl.addStretch(1)
        cl.addWidget(self.choose)
        form.addRow(COPY_OF, copy)
        v.addLayout(form)
        self.flow = ItemFlow(self.pictures, find=True)
        for slot, tile in self.flow.tiles.items():
            tile.find.clicked.connect(lambda _c=False, s=slot: self.find(s))
            self._set_tile(slot, 0)
        v.addWidget(self.flow)
        ids = QFormLayout()
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        self.id_box = QLineEdit()
        self.id_box.setValidator(QRegularExpressionValidator(QRegularExpression(r"^[0-9]{0,10}$"), self))
        self.id_box.setMaximumWidth(self.id_box.fontMetrics().averageCharWidth() * 16)
        self.id_box.setToolTip("The recipe's own number. A copy takes this id, never the one it was copied from; "
                               "a recipe file with this number replaces any recipe the server already has under it.")
        bl.addWidget(self.id_box)
        self.id_note = QLabel("")
        self.id_note.setWordWrap(True)
        self.id_note.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.id_note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.id_note.setFixedHeight(2 * self.id_note.fontMetrics().lineSpacing() + 2)
        bl.addWidget(self.id_note)
        ids.addRow(RECIPE_ID, box)
        v.addLayout(ids)
        line = QLabel(OK_LINE)
        v.addWidget(line)
        row = QHBoxLayout()
        self.why = Elided(10, "")               # why OK is greyed, beside it (no line of its own: no empty space)
        self.why.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        row.addWidget(self.why, 1)
        self.ok = QPushButton(OK)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        row.addWidget(self.ok)
        row.addWidget(self.cancel)
        v.addLayout(row)
        self.offered, self.said = None, ""
        self._offer()
        self.stock.arrived.connect(self._stock_in)
        self.stock.ask()
        self.start_group.buttonToggled.connect(lambda b, on: on and self._start_changed())
        self.id_box.textChanged.connect(lambda _t: self._check())
        self._start_changed(asking=False)

    # ---- the id ---------------------------------------------------------------------------
    def project_name(self):
        return self.projects.current() if self.projects is not None else None

    def _offer(self):
        """The id offered and its sentence (the Recipes panel's), the box filled when it holds the last
        offer or nothing."""
        p = self.projects.current_project() if self.projects is not None else None
        text, said = next_id(self.projects, self.project_name(), RR.ids_in(RR.folder_of(p)), self.stock.lib)
        if self.id_box.text() in ("", self.offered or ""):
            self.id_box.setText(text)
        self.offered, self.said = text, said
        self.id_note.setText(said)

    def _stock_in(self):
        self._offer()
        if self._chooser is not None and self._chooser.kind == BASE:
            self._chooser.set_entries(self.base_entries())
        self._check()

    _chooser = None

    def base_entries(self):
        lib = self.stock.lib
        return [(e.id, e) for e in lib.entries] if lib is not None else []

    # ---- Start from and Copy of ---------------------------------------------------------------
    def start(self):
        return next(k for k, b in self.starts.items() if b.isChecked())

    def _start_changed(self, asking=True):
        start = self.start()
        self.choose.setEnabled(start != EMPTY)
        self.copy = None
        self.copy_line.setText(NOTHING_COPIED if start == EMPTY else NONE_CHOSEN)
        self._check()
        if start != EMPTY and asking:
            self.choose_copy()

    def _ask_choose(self, kind):
        entries = self.base_entries() if kind == BASE else template_entries(self.projects)
        self._chooser = ChooseWindow(kind, entries, self.names, reading=kind == BASE and self.stock.lib is None,
                                     parent=self)
        try:
            self._chooser.exec()
            return self._chooser.answer
        finally:
            self._chooser = None

    def choose_copy(self):
        """The chooser for the start picked; its answer on the Copy of line and in the tiles."""
        start = self.start()
        if start == EMPTY:
            return None
        got = self.ask_choose(start)
        if not got or got[1] is None:
            return None
        self.copy = got
        e = got[1]
        whose = "Base ACE's" if start == BASE else "your template"
        self.copy_line.setText(f"{e.id} {library.made_text(e, self.names)} ({whose})")
        s, t = e.first()
        self._set_tile(SOURCE, s)
        self._set_tile(TARGET, t)
        self._set_tile(MADE, e.made)
        self._check()
        return got

    # ---- the tiles ------------------------------------------------------------------------------
    def _set_tile(self, slot, wcid):
        self.flow.tiles[slot].set_item(wcid, item_words(wcid, self.names, self.projects, slot),
                                       icon_did(wcid, self.projects) if wcid else None)

    def _ask_find(self, slot, wcid):
        box = FindWindow(slot, self.index, wcid, self)
        box.exec()
        return box.answer

    def find(self, slot):
        got = self.ask_find(slot, self.flow.tiles[slot].wcid)
        if got:
            self._set_tile(slot, got)
        return got

    # ---- OK ---------------------------------------------------------------------------------------
    def _check(self):
        why = ""
        if not self.id_box.text().strip():
            why = WHY_ID
        elif self.start() != EMPTY and self.copy is None:
            why = WHY_COPY
        self.why.setText(why)
        self.ok.setEnabled(not why)
        self._hardcoded()
        return not why

    def hardcoded_words(self):
        """The warning that the id typed is one ACE's own code loads by number, or "": never a stop. A
        Base ACE recipe copied under its own id says nothing."""
        text = self.id_box.text().strip()
        if not text.isdigit():
            return ""
        own = (self.copy[1].id,) if self.copy and self.copy[1] is not None and self.start() == BASE else ()
        from core.projects import recipe_id_warning       # not at import: core.projects reads core.weenie.index
        return recipe_id_warning(int(text), own)

    def _hardcoded(self):
        """The line under the id box: the id's sentence, or the warning in its place (the sentence in the tip)."""
        warn = self.hardcoded_words()
        self.id_note.setText(warn or self.said)
        self.id_note.setToolTip(self.said if warn else "")

    def answer_now(self):
        """The answer as the Recipe tab takes it (`new`)."""
        text = self.id_box.text().strip()
        rid = int(text) if text.isdigit() else None
        start = self.start()
        tiles = self.flow.tiles
        return {"id": rid, "start": start, "from": self.copy[0] if self.copy and start != EMPTY else None,
                "source": tiles[SOURCE].wcid or None, "target": tiles[TARGET].wcid or None,
                "made": tiles[MADE].wcid or None, "said": self.said if text == self.offered else "",
                "project": self.project_name() or ""}

    def _done(self):
        if self._check():
            self.answer = self.answer_now()
            self.accept()

    def done(self, r):
        self.pictures.stop()
        super().done(r)


def ask_new(parent, projects, names=None, baseace=None):
    """Show the window; its answer (a dict for the Recipe tab's `new`), or None."""
    box = NewRecipeWindow(projects, names, baseace, parent)
    box.exec()
    return box.answer

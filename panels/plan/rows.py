"""The Plan tab's Weenies table, as a model: group headings over the rows, and the words each cell shows.

A two-level model (`PlanModel`): with groups, each group a heading row ("Harbour quest" and its counts) in
the plan's order, "No group" last when it has rows, the plan's rows under their heading; with no groups
at all, the rows alone, no heading. A row's cells are worked out in `fill` from what the panel has in hand
(the plan, which rows are made and from which file, the Starts from names): `data()` draws what it has and
computes nothing, and every row reports one fixed height (`Traps.md`).

An edit typed in a cell is handed to the panel (`edit(row, column, value)`), which applies the plan's own
rule and saves; the model draws the row again only when the panel took it. Which cells may be typed in: Name, Kind and WCID until the row is made; Note always. A made row follows
its weenie: its Name and Kind are read from its file - except that a made row whose file is in the project's
Placeholders folder keeps the plan's own Kind (the mock-up's 26000006 Festival Token stays
"Items"), and that Kind is typed in the cell still.

The Status column: a dot and a word (`core.planstatus.status_of`, the Home tab's too), under Completed a smaller second line
"tested in game" when Tested in game is ticked, drawn by `PlanDelegate`; so every row is two lines high. After
the word, in lighter words, the count of the ticked needs that are there out of those ticked ("In progress 2/3",
piece 5), with a tip listing each; a row with nothing ticked, or not made, shows no count. The Seen column
(piece 5, his Q10 a): an open eye when players can see the weenie, a struck-through eye when its file has
PropertyBool Visibility (18) true, a dash for a row not made. Both come from what the tab worked out
(`core.planfacts.work_out`, `set_worked`), never from the plan.

`HeadingDelegate` draws a heading's fold mark, its name and, in lighter words (`core.theme.secondary_colour`),
its counts; and gives the Kind cell its list of kinds.
"""
import os

from PySide6.QtCore import QAbstractItemModel, QModelIndex, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPalette
from PySide6.QtWidgets import QComboBox, QStyle, QStyledItemDelegate

from core import theme
from core.planfacts import READING
# the status of a row, its words, legend and dot: core's, the Home tab's too (`core/planstatus.py`)
from core.planstatus import (COMPLETED, DOT_COLOURS, LEGEND, PLACEHOLDER, PLANNED, PROGRESS,  # noqa: F401
                             STATUS_WORDS, dot_colour, status_of)
from core.sharedpanes import eye_pixmap
from core.projectfolders import ALIASES
from core.projectmodel import KINDS, PLACEHOLDERS, shown
from core.projectplan import BLANK
from core.roomy import narrow

from . import tablelook

# the mock-up's columns
COLUMNS = ("WCID", "Name", "Kind", "Starts from", "Note", "Status", "Seen")
WCID_C, NAME_C, KIND_C, STARTS_C, NOTE_C, STATUS_C, SEEN_C = range(len(COLUMNS))
NO_GROUP = "No group"
STARTS_BLANK, STARTS_NONE = "A blank placeholder", "Not picked yet"
COUNTS_ROLE = Qt.UserRole + 1       # a heading's counts, in lighter words after its name
STATUS_ROLE = Qt.UserRole + 2       # a row's status key: PLANNED, PROGRESS or COMPLETED
TESTED_ROLE = Qt.UserRole + 3       # whether the row is ticked Tested in game (the Status cell's second line)
COUNT_ROLE = Qt.UserRole + 4        # "2/3": the ticked needs there out of those ticked, or ""
SEEN_ROLE = Qt.UserRole + 5         # SEEN, HIDDEN, NOT_MADE, or None while the project is being read
# Seen: the eye and its tips; the dash for a row not made
SEEN, HIDDEN, NOT_MADE = "seen", "hidden", "not made"
SEEN_TIPS = {SEEN: "Players can see it", HIDDEN: "Hidden from players", NOT_MADE: "Not made yet"}
DASH = "–"
# the Status cell's tip (the lines "✓ Look: Setup 0x0200004E" his friend's)
TIP_COUNT = "{word}: {there} of {ticked} ticked needs are there"
TIP_NONE_TICKED = "{word}: nothing is ticked in the Inspector, so nothing to check"
TIP_PLANNED = "Planned: not made yet, so nothing to check"
TIP_COMPLETED_MISSING = "You ticked Completed with {missing} not there yet."
TIP_UNREAD = "{word}: its file does not read, so nothing could be checked"
TESTED_WORDS = "tested in game"
PLACEHOLDERS_ALIASES = tuple(ALIASES[PLACEHOLDERS])
NO_KIND = ""                        # the Kind list's first row: none picked yet
FOLDED, UNFOLDED = "▸", "▾"


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def heading_counts(rows):
    """'4 weenies · 1 completed · 1 tested in game' for a group's rows."""
    return " · ".join((plural(len(rows), "weenie"),
                            f"{sum(1 for r in rows if r.completed)} completed",
                            f"{sum(1 for r in rows if r.tested)} tested in game"))


def count_of(row, worked):
    """"2/3": the ticked needs there out of those ticked, for a made row read; "" otherwise."""
    if worked is None or worked.state != "read" or not worked.checks:
        return ""
    return f"{sum(1 for c in worked.checks if c.there)}/{len(worked.checks)}"


def status_tip(row, made, worked):
    """The Status cell's tip: the word and the count, then each ticked need as there or not with what was found."""
    word = STATUS_WORDS[status_of(row, made, worked)]
    if not made:
        return TIP_PLANNED if not row.completed else word
    if worked is None or worked.state == "reading":
        return f"{word}\n{READING}"
    if worked.state == "unread":
        return TIP_UNREAD.format(word=word)
    if not worked.checks:
        return TIP_NONE_TICKED.format(word=word)
    lines = [TIP_COUNT.format(word=word, there=sum(1 for c in worked.checks if c.there), ticked=len(worked.checks))]
    lines += [c.line() for c in worked.checks]
    missing = worked.missing
    if row.completed and missing:
        lines.append(TIP_COMPLETED_MISSING.format(missing=", ".join(c.need for c in missing)))
    return "\n".join(lines)


def seen_of(made, worked):
    """SEEN, HIDDEN, NOT_MADE, or None while it is being read."""
    if not made:
        return NOT_MADE
    if worked is None or worked.state != "read":
        return None
    return HIDDEN if worked.hidden else SEEN


def in_placeholders(path):
    """Whether a weenie file is in the project's Placeholders folder: where Make puts a
    blank placeholder, so a row made from one keeps the plan's own Kind and not the file's "Placeholders"."""
    return os.path.basename(os.path.dirname(path or "")).casefold() in PLACEHOLDERS_ALIASES


def starts_words(value, name_of):
    """What Starts from reads: '1629 Tusker Guard', 'A blank placeholder' or 'Not picked yet'."""
    if value is None:
        return STARTS_NONE
    if value == BLANK:
        return STARTS_BLANK
    name = name_of(value) if name_of is not None else ""
    return f"{value} {name}" if name else str(value)


class PlanModel(QAbstractItemModel):
    def __init__(self, row_height, parent=None):
        super().__init__(parent)
        self.row_height = row_height
        self.tops = []              # ("head", group or None, [rows]) or ("row", row)
        self.made = {}              # WCID -> the project's Item of its weenie file, for the made rows
        self.cells = {}             # id(row) -> the words of its cells
        self.worked = {}            # WCID -> what the tab worked out (`core.planfacts.Worked`)
        self.edit = None            # the panel's: edit(row, column, value) -> whether it took it

    # ---- filling ----------------------------------------------------------------------------
    def fill(self, plan, made, name_of, worked=None):
        """Hold the plan's rows under their headings; `made` {WCID: Item} for the made rows,
        `name_of(wcid)` a Starts from weenie's name, `worked` {WCID: Worked}."""
        self.beginResetModel()
        self.made = dict(made)
        self.worked = dict(worked or {})
        self.tops, self.cells = [], {}
        rows = list(plan.weenies) if plan is not None else []
        groups = list(plan.groups) if plan is not None else []
        if groups:
            for g in groups:
                self.tops.append(("head", g, [r for r in rows if r.group == g]))
            loose = [r for r in rows if r.group not in groups]
            if loose:
                self.tops.append(("head", None, loose))
        else:
            self.tops = [("row", r) for r in rows]
        for r in rows:
            self.cells[id(r)] = self._words(r, name_of)
        self.endResetModel()

    def _words(self, r, name_of):
        item = self.made.get(r.wcid)
        if item is not None:            # made: the row follows its weenie
            name, kind = item.found.name, shown(item.found.kind)
            if r.kind and in_placeholders(item.found.path):    # but a made placeholder keeps the row's own Kind
                kind = shown(r.kind)
        else:
            name, kind = r.name, shown(r.kind) if r.kind else ""
        return (str(r.wcid), name, kind, starts_words(r.starts_from, name_of), r.note,
                self._status_words(r), DASH if item is None else "")

    def _status_words(self, r):
        w = self.worked.get(r.wcid)
        word = STATUS_WORDS[status_of(r, r.wcid in self.made, w)]
        count = count_of(r, w)
        return f"{word} {count}" if count else word

    def set_worked(self, worked):
        """What the tab worked out came in: the Status and Seen cells drawn again, nothing else."""
        self.worked = dict(worked or {})
        for top in self.tops:
            for r in (top[2] if top[0] == "head" else [top[1]]):
                words = self.cells.get(id(r))
                if words is not None:
                    self.cells[id(r)] = words[:STATUS_C] + (self._status_words(r),) + words[STATUS_C + 1:]
        if self.tops:
            self.dataChanged.emit(self.index(0, STATUS_C), self.index(len(self.tops) - 1, SEEN_C))
            for i, top in enumerate(self.tops):
                if top[0] == "head" and top[2]:
                    parent = self.index(i, 0)
                    self.dataChanged.emit(self.index(0, STATUS_C, parent), self.index(len(top[2]) - 1, SEEN_C, parent))

    def redo(self, row, name_of):
        """A row's cells again, after an edit the panel took."""
        self.cells[id(row)] = self._words(row, name_of)
        at = self.index_of(row)
        if at.isValid():
            self.dataChanged.emit(at, at.siblingAtColumn(len(COLUMNS) - 1))

    def kind_is_own(self, row):
        """Whether a made row's Kind is the plan's own, to be typed (its file is a placeholder)."""
        item = self.made.get(row.wcid)
        return item is not None and in_placeholders(item.found.path)

    def words(self, row):
        """The words of a row's cells (the Completed tab's table reads them)."""
        return self.cells.get(id(row), ("",) * len(COLUMNS))

    # ---- finding ----------------------------------------------------------------------------
    def is_made(self, row):
        return row is not None and row.wcid in self.made

    def row_at(self, index):
        """The plan row at `index`, or None (a heading, or nothing)."""
        if not index.isValid():
            return None
        h = index.internalId()
        if h:
            top = self.tops[h - 1]
            return top[2][index.row()] if index.row() < len(top[2]) else None
        top = self.tops[index.row()] if index.row() < len(self.tops) else None
        return top[1] if top is not None and top[0] == "row" else None

    def heading_at(self, index):
        """(True, group or None for No group) for a heading's index, else None."""
        if not index.isValid() or index.internalId():
            return None
        top = self.tops[index.row()]
        return (True, top[1]) if top[0] == "head" else None

    def index_of(self, row, column=0):
        for i, top in enumerate(self.tops):
            if top[0] == "row" and top[1] is row:
                return self.index(i, column)
            if top[0] == "head" and row in top[2]:
                return self.index(top[2].index(row), column, self.index(i, 0))
        return QModelIndex()

    def heading_rows(self):
        """[top-level row number] of the headings."""
        return [i for i, t in enumerate(self.tops) if t[0] == "head"]

    # ---- Qt's -------------------------------------------------------------------------------
    def index(self, row, column, parent=QModelIndex()):
        if column < 0 or column >= len(COLUMNS) or row < 0:
            return QModelIndex()
        if not parent.isValid():
            return self.createIndex(row, column, 0) if row < len(self.tops) else QModelIndex()
        if parent.internalId() or parent.column() != 0:
            return QModelIndex()
        top = self.tops[parent.row()]
        if top[0] != "head" or row >= len(top[2]):
            return QModelIndex()
        return self.createIndex(row, column, parent.row() + 1)

    def parent(self, index):
        if not index.isValid() or not index.internalId():
            return QModelIndex()
        return self.createIndex(index.internalId() - 1, 0, 0)

    def rowCount(self, parent=QModelIndex()):
        if not parent.isValid():
            return len(self.tops)
        if parent.internalId() or parent.column() != 0:
            return 0
        top = self.tops[parent.row()]
        return len(top[2]) if top[0] == "head" else 0

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole and 0 <= section < len(COLUMNS):
            return COLUMNS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.SizeHintRole:
            return QSize(1, self.row_height)
        head = self.heading_at(index)
        if head is not None:
            top = self.tops[index.row()]
            if index.column() != 0:
                return None
            if role == Qt.DisplayRole:
                return top[1] if top[1] is not None else NO_GROUP
            if role == COUNTS_ROLE:
                return heading_counts(top[2])
            return None
        row = self.row_at(index)
        if row is None:
            return None
        if role in (Qt.DisplayRole, Qt.EditRole):
            words = self.cells.get(id(row))
            return words[index.column()] if words else None
        if role == STATUS_ROLE:
            return status_of(row, self.is_made(row), self.worked.get(row.wcid))
        if role == COUNT_ROLE:
            return count_of(row, self.worked.get(row.wcid))
        if role == SEEN_ROLE:
            return seen_of(self.is_made(row), self.worked.get(row.wcid))
        if role == Qt.ToolTipRole and index.column() == STATUS_C:
            return status_tip(row, self.is_made(row), self.worked.get(row.wcid))
        if role == Qt.ToolTipRole and index.column() == SEEN_C:
            seen = seen_of(self.is_made(row), self.worked.get(row.wcid))
            return SEEN_TIPS[seen] if seen is not None else READING
        if role == TESTED_ROLE:
            return bool(row.tested)
        if role == Qt.ToolTipRole and index.column() in (NAME_C, KIND_C) and self.is_made(row):
            return f"Made: read from its file, {self.made[row.wcid].found.path}"
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        if self.heading_at(index) is not None:
            return Qt.ItemIsEnabled
        row = self.row_at(index)
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if row is not None and (index.column() == NOTE_C or (not self.is_made(row) and index.column() in (WCID_C, NAME_C, KIND_C))
                                or (self.kind_is_own(row) and index.column() == KIND_C)):
            f |= Qt.ItemIsEditable
        return f

    def setData(self, index, value, role=Qt.EditRole):
        row = self.row_at(index)
        if row is None or role != Qt.EditRole or not (self.flags(index) & Qt.ItemIsEditable) or self.edit is None:
            return False
        return bool(self.edit(row, index.column(), value))


class PlanDelegate(QStyledItemDelegate):
    """A heading drawn with its fold mark and its counts in lighter words; the Kind cell a list."""

    def __init__(self, view):
        super().__init__(view)
        self.view = view

    def paint(self, painter, option, index):
        if index.model().heading_at(index) is None:
            self._paint_cell(painter, option, index)
            return tablelook.row_line(painter, option.rect)
        self._paint_heading(painter, option, index)

    def _paint_cell(self, painter, option, index):
        if index.column() == STATUS_C:
            return self._paint_status(painter, option, index)
        if index.column() == SEEN_C and index.data(SEEN_ROLE) in (SEEN, HIDDEN):
            return self._paint_seen(painter, option, index)
        return super().paint(painter, option, index)

    def _paint_heading(self, painter, option, index):
        painter.save()
        tablelook.heading_band(painter, self.view, option.rect)
        pal = option.palette
        rect = QRect(self.view.viewport().rect().left() + 6, option.rect.top(),
                     self.view.viewport().width() - 12, option.rect.height())
        mark = UNFOLDED if self.view.isExpanded(index) else FOLDED
        bold = QFont(option.font)
        bold.setBold(True)
        name = f"{mark} {index.data(Qt.DisplayRole)}"
        painter.setFont(bold)
        painter.setPen(pal.color(QPalette.Text))
        painter.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft, name)
        after = QFontMetrics(bold).horizontalAdvance(name) + 14
        painter.setFont(option.font)
        painter.setPen(theme.secondary_colour(pal))
        painter.drawText(rect.adjusted(after, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft,
                         index.data(COUNTS_ROLE) or "")
        painter.restore()

    def _paint_status(self, painter, option, index):
        """A small coloured dot and the word; under Completed, when tested, a smaller second line."""
        opt = option
        self.initStyleOption(opt, index)
        text, tested = index.data(Qt.DisplayRole) or "", bool(index.data(TESTED_ROLE))
        key = index.data(STATUS_ROLE)
        painter.save()
        if opt.state & QStyle.State_Selected:
            painter.fillRect(opt.rect, opt.palette.highlight())
        pal = opt.palette
        painter.setPen(pal.color(QPalette.HighlightedText if opt.state & QStyle.State_Selected else QPalette.Text))
        two = tested and key == COMPLETED
        rect = opt.rect.adjusted(6, 0, -4, 0)
        small = QFont(opt.font)
        small.setPointSizeF(max(1.0, small.pointSizeF() * 0.8))
        first_h = QFontMetrics(opt.font).height()
        second_h = QFontMetrics(small).height()
        total = first_h + (second_h if two else 0)
        top = rect.top() + (rect.height() - total) // 2
        d = max(6, first_h // 2)
        painter.setRenderHint(painter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(dot_colour(key, pal))
        painter.drawEllipse(QPointF(rect.left() + d / 2, top + first_h / 2), d / 2, d / 2)
        painter.setPen(pal.color(QPalette.HighlightedText if opt.state & QStyle.State_Selected else QPalette.Text))
        painter.setFont(opt.font)
        word = STATUS_WORDS.get(key, text)
        painter.drawText(QRect(rect.left() + d + 6, top, rect.width() - d - 6, first_h), Qt.AlignVCenter | Qt.AlignLeft, word)
        count = index.data(COUNT_ROLE) or ""
        if count:                       # the count after the word, in lighter words
            after = rect.left() + d + 6 + QFontMetrics(opt.font).horizontalAdvance(word + " ")
            painter.setPen(theme.secondary_colour(pal) if not opt.state & QStyle.State_Selected
                           else pal.color(QPalette.HighlightedText))
            painter.drawText(QRect(after, top, max(0, rect.right() - after), first_h), Qt.AlignVCenter | Qt.AlignLeft, count)
        if two:
            painter.setFont(small)
            painter.setPen(theme.secondary_colour(pal) if not opt.state & QStyle.State_Selected
                           else pal.color(QPalette.HighlightedText))
            painter.drawText(QRect(rect.left() + d + 6, top + first_h, rect.width() - d - 6, second_h),
                             Qt.AlignVCenter | Qt.AlignLeft, TESTED_WORDS)
        painter.restore()

    def _paint_seen(self, painter, option, index):
        """The open eye (players can see it) or the struck-through eye (hidden), drawn as the toolkit draws its
        small icons (`core.sharedpanes.eye_pixmap`), in the text colour."""
        opt = option
        self.initStyleOption(opt, index)
        painter.save()
        selected = bool(opt.state & QStyle.State_Selected)
        if selected:
            painter.fillRect(opt.rect, opt.palette.highlight())
        colour = opt.palette.color(QPalette.HighlightedText if selected else QPalette.Text)
        size = max(12, QFontMetrics(opt.font).height())
        pm = eye_pixmap(colour, size, seen=index.data(SEEN_ROLE) == SEEN)
        r = opt.rect
        painter.drawPixmap(r.left() + 6, r.top() + (r.height() - size) // 2, pm)
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(1, index.model().row_height)

    def createEditor(self, parent, option, index):
        if index.column() == KIND_C:
            combo = narrow(QComboBox(parent))
            combo.addItems([NO_KIND] + [shown(k) for k in KINDS])
            return combo
        return super().createEditor(parent, option, index)

    def setEditorData(self, editor, index):
        if isinstance(editor, QComboBox):
            at = editor.findText(index.data(Qt.EditRole) or NO_KIND)
            editor.setCurrentIndex(max(at, 0))
            return
        super().setEditorData(editor, index)

    def setModelData(self, editor, model, index):
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentText(), Qt.EditRole)
            return
        super().setModelData(editor, model, index)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.model().heading_at(index) is not None:
            option.state &= ~QStyle.State_Selected

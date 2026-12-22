"""The emote library: what you can write, and what you saved.

Two tabs, because they answer two different questions.

  Reference  what actions, blocks and named words (Delay, Extent...) exist, what
             each does, and how each line is written. This is what the dropdowns
             used to tell you, and it is built from the same tables the parser
             uses so it cannot drift from what compiles (`core.weenie.emotedocs`).
  Snippets   `.es` files you keep in a folder, to paste from.

Everything here inserts at the cursor rather than replacing the editor: a library
that overwrites your work is not a library.
"""
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QPushButton,
                               QSplitter, QTabWidget, QVBoxLayout, QWidget)

from core.counting import counted
from core import rightclick, settings, theme
from core.search import score
from core.weenie import emotedocs

K = "panel.weenie.library."




class _Browser(QWidget):
    """A searchable list on the left, a preview on the right, and Insert."""

    insert = Signal(str)

    def __init__(self, key, insert_label="Insert at cursor"):
        super().__init__()
        self.key = key
        # [(label, detail, insert)] where detail and insert may each be a callable
        # resolved the first time it is needed. The Weenies tab has thousands of
        # rows and each one costs a parse, so nothing is built until it is looked at.
        self._rows = []
        self._resolved = {}

        from PySide6.QtWidgets import QLineEdit
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Search")
        self.filter.textChanged.connect(self._apply)

        self.list = QListWidget()
        self.list.setAlternatingRowColors(True)
        self.list.currentItemChanged.connect(lambda *_a: self._show())

        self.preview = theme.mono(QPlainTextEdit())
        self.preview.setReadOnly(True)
        self.preview.setLineWrapMode(QPlainTextEdit.NoWrap)

        self.button = QPushButton(insert_label)
        self.button.clicked.connect(lambda _c=False: self.insert_current())
        # a right click on an entry: its Insert button (core/rightclick.py)
        rightclick.attach(self.list, lambda hit: [self.button] if hit is not None else [])
        self.note = QLabel("")
        self.note.setWordWrap(True)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(self.filter)
        ll.addWidget(self.list)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.preview)
        bar = QHBoxLayout()
        bar.addWidget(self.button)
        bar.addWidget(self.note, 1)
        rl.addLayout(bar)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        split.setSizes([240, 520])
        settings.restore_splitter(split, K + key)
        split.splitterMoved.connect(
            lambda *_a: settings.keep_splitter(split, K + key))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.addWidget(split)

    def set_rows(self, rows):
        self._rows = list(rows)
        self._resolved = {}
        self._apply(self.filter.text())

    def _value(self, index, which):
        """The detail (1) or insert text (2) of a row, worked out once."""
        key = (index, which)
        if key in self._resolved:
            return self._resolved[key]
        row = self._rows[index]
        value = row[which]
        if callable(value):
            try:
                value = value()
            except Exception as exc:
                value = f"Could not read this one - {type(exc).__name__}: {exc}"
        self._resolved[key] = value
        return value

    def _apply(self, text=""):
        t = (text or "").strip()
        self.list.blockSignals(True)
        try:
            self.list.clear()
            for i, (label, _detail, _ins) in enumerate(self._rows):
                if t and score(t, label) is None:
                    continue
                item = QListWidgetItem(label)
                item.setData(Qt.UserRole, i)
                self.list.addItem(item)
        finally:
            self.list.blockSignals(False)
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.preview.setPlainText("")

    def current_index(self):
        item = self.list.currentItem()
        if item is None:
            return None
        i = item.data(Qt.UserRole)
        return i if isinstance(i, int) and i < len(self._rows) else None

    def current(self):
        i = self.current_index()
        return self._rows[i] if i is not None else None

    def _show(self):
        i = self.current_index()
        self.preview.setPlainText("" if i is None else self._value(i, 1))

    def insert_current(self):
        i = self.current_index()
        if i is None:
            return False
        text = self._value(i, 2)
        if not text:
            return False
        self.insert.emit(text)
        self.note.setText(f"Inserted {self._rows[i][0]}")
        return True


class EmoteLibrary(QTabWidget):
    """Reference and snippets - two tabs, one signal out."""

    insert = Signal(str)

    def __init__(self, panel):
        super().__init__()
        self.panel = panel

        self.reference = _Browser("reference")
        self.snippets = _Browser("snippets")
        for b in (self.reference, self.snippets):
            b.insert.connect(self.insert)

        self.addTab(self.reference, "Reference")
        self.addTab(self._with_folder_button(self.snippets), "Snippets")

        self.load_reference()
        self.snippet_folder = settings.load_value(K + "snippets.folder")
        if isinstance(self.snippet_folder, str) and os.path.isdir(self.snippet_folder):
            self.load_snippets(self.snippet_folder)
        else:
            self.snippets.note.setText(
                "Pick a folder of .es files to keep your snippets in")

    def _with_folder_button(self, browser):
        wrap = QWidget()
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        pick = QPushButton("Snippet folder…")
        pick.clicked.connect(lambda _c=False: self.choose_snippet_folder())
        row = QHBoxLayout()
        row.addWidget(pick)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(browser)
        return wrap

    # ---- reference -----------------------------------------------------------
    def load_reference(self):
        rows = []
        for kind, name, line in emotedocs.entries():
            describe = {"category": emotedocs.describe_category,
                        "word": emotedocs.describe_word}.get(kind, emotedocs.describe_action)
            label = {"action": name, "word": f"{name}  (word)"}.get(kind, f"{name}  (block)")
            rows.append((label, (lambda n=name, d=describe: d(n)), line + "\n"))
        self.reference.set_rows(rows)
        return len(rows)

    # ---- snippets ------------------------------------------------------------
    def choose_snippet_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Folder of .es snippets", self.snippet_folder or "")
        if folder:
            settings.save_value(K + "snippets.folder", folder)
            self.snippet_folder = folder
            self.load_snippets(folder)
        return bool(folder)

    def load_snippets(self, folder):
        rows = []
        for dirpath, dirs, names in os.walk(folder):
            dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
            for name in sorted(names):
                if not name.lower().endswith(".es"):
                    continue
                path = os.path.join(dirpath, name)
                try:
                    with open(path, encoding="utf-8-sig") as fh:
                        text = fh.read()
                except (OSError, UnicodeDecodeError):
                    continue
                rows.append((name, text, text))
        self.snippets.set_rows(rows)
        self.snippet_folder = folder
        self.snippets.note.setText(
            f"{counted(len(rows), 'snippet')} in {os.path.basename(folder) or folder}"
            if rows else "No .es files in that folder")
        return len(rows)


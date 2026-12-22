"""Home's "Go to a weenie" (piece 7): a search box, and under it the weenies it matches; Enter opens one.

The search is the New weenie window's and the "Start from…" window's (`core.weenie.newweenie`: `words_of`, `hits`,
`base_matches`): every word in the WCID or the name. With a project open, this project's weenies first (its scanned
files, `Projects.items_of`), then Base ACE's; with none, Base ACE's only. Opening is the hand-off every panel uses:
a project's file by `send_open_file` (it opens as a double click in the Explorer does), one of Base ACE's by
`send_open_weenie` (read-only, as the Library opens it).

What shows when several match: a list under the box of at most `SHOWN` matches - a WCID typed
whole first, then this project's by WCID, then Base ACE's by WCID - each "26000002 Harbour Crier · this project" or
"1629 Tusker Guard · Base ACE", the first picked; Up and Down pick another, Enter or a click opens the one picked,
Escape empties the box. Nothing is listed until something is typed.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem, QSizePolicy

from core.weenie.newweenie import base_matches, hits, words_of

SHOWN = 10
THIS_PROJECT, BASE_ACE = "this project", "Base ACE"
NOTHING = "Nothing matches"
MORE = "Type more to narrow it: the first {n} are listed"


class Box(QLineEdit):
    """The box: Up and Down move the pick in the list under it, Enter opens it, Escape empties it."""

    def __init__(self, goto, hint):
        super().__init__()
        self.goto = goto
        self.setPlaceholderText(hint)
        self.setToolTip(hint)
        self.setClearButtonEnabled(True)
        self.setMinimumWidth(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def keyPressEvent(self, event):
        k = event.key()
        if k in (Qt.Key_Down, Qt.Key_Up):
            self.goto.move(1 if k == Qt.Key_Down else -1)
            return
        if k in (Qt.Key_Return, Qt.Key_Enter):
            self.goto.open_picked()
            return
        if k == Qt.Key_Escape and self.text():
            self.clear()
            return
        super().keyPressEvent(event)


class GoTo:
    """A search box and its list of matches, for the Home tab `home` (its projects, hand-off and `say`)."""

    def __init__(self, home, hint, with_project):
        self.home = home
        self.with_project = with_project
        self.box = Box(self, hint)
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.list.itemClicked.connect(lambda it: self.open_item(it))
        self.list.hide()
        self.box.textChanged.connect(lambda _t: self.fill())
        self.found = []

    def matches(self, text):
        """[(wcid, name, path or None, where)]: a WCID typed whole first, this project's (with one open) by WCID,
        then Base ACE's by WCID; at most SHOWN + 1 (to know there are more)."""
        words = words_of(text)
        if not words:
            return []
        mine = []
        name = self.home.projects.current() if self.with_project else None
        if name:
            try:
                items = self.home.projects.items_of(name)
            except Exception:          # noqa: BLE001  a project gone meanwhile: nothing of its own
                items = []
            mine = sorted(((i.found.wcid, i.found.name or i.found.class_name or "", i.found.path, THIS_PROJECT)
                           for i in items if hits(words, i.found.wcid, i.found.name or i.found.class_name or "")),
                          key=lambda m: (m[0], m[2]))
        have = {m[0] for m in mine}
        base = [(w, n, None, BASE_ACE) for w, n in base_matches(words, SHOWN + 1) if w not in have]
        got = mine + base
        typed = text.strip()
        if typed.isdigit():
            got.sort(key=lambda m: m[0] != int(typed))      # stable: the rest keep their order
        return got[:SHOWN + 1]

    def fill(self):
        got = self.matches(self.box.text())
        self.found = got[:SHOWN]
        self.list.clear()
        for wcid, name, path, where in self.found:
            it = QListWidgetItem(f"{wcid} {name} · {where}")
            it.setData(Qt.UserRole, (wcid, path))
            it.setToolTip(path or f"Base ACE's weenie {wcid}, opened read-only")
            self.list.addItem(it)
        if self.found:
            self.list.setCurrentRow(0)
        note = NOTHING if not got and self.box.text().strip() else (MORE.format(n=SHOWN) if len(got) > SHOWN else "")
        if note:
            it = QListWidgetItem(note)
            it.setFlags(Qt.NoItemFlags)
            self.list.addItem(it)
        rows = self.list.count()
        self.list.setVisible(bool(rows))
        if rows:
            self.list.setFixedHeight(rows * max(self.list.sizeHintForRow(0), 1) + 2 * self.list.frameWidth() + 2)
        return self.found

    def move(self, step):
        if not self.found:
            return
        row = max(0, min(len(self.found) - 1, self.list.currentRow() + step))
        self.list.setCurrentRow(row)

    def open_picked(self):
        """Enter: the match picked opened (the first unless Up or Down moved it); what it did, in words."""
        it = self.list.currentItem() if self.found else None
        if it is None or it.data(Qt.UserRole) is None:
            return ""
        return self.open_item(it)

    def open_item(self, it):
        got = it.data(Qt.UserRole)
        if got is None:
            return ""
        wcid, path = got
        if path:
            return self.home.say(self.home._handoff("send_open_file", path))
        return self.home.say(self.home._handoff("send_open_weenie", wcid))

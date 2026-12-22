"""The one small form for a quest template's blanks, the Quest builder's and the NPC Builder's Actions
tab's (`core/encounter/questtemplates.py`; in `core` because two panels show it): a name for
the new quest, then each blank - the NPC, each creature, the item to bring, each reward item -
with "Choose…" (the page's search window) and, where the page can hold a gap, "Decide later".
What was there when the template was saved is shown beside each as a hint, never as the value.

A page that cannot ask for a blank gives `fixed` ({blank key: WCID}): the Actions tab's NPC is
the one being built, and it has no creature boxes, so those blanks are not shown and keep
what `fixed` says (0 for later).

Under the blanks: the quest names the new quest will write (made from the name as it is
typed), the names it keeps because another quest stamps them, how many of the
template's lines name an old weenie by name, and, in red, what stops it - a blank still to pick, or a quest
name the project or Base ACE already has. "Make the quest" is off until nothing does.

`choose(blank)` -> (WCID, its label) or None, and `check(name, picks)` -> [why not] are
the page's; a test builds the form and drives it without showing it.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QGridLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from ..roomy import loose, scrolling
from core.theme import secondary
from ..windowfit import centre_on
from . import questtemplates as T

MAKE = "Make the quest"
LATER = "Decide later"
CHOOSE = "Choose…"
NAME_LABEL = "Quest name (one word, e.g. FindTheCrystal)"


class BlanksForm(QDialog):
    def __init__(self, template, choose=None, check=None, parent=None, fixed=None,
                 saved_by="File \u25b8 Save the quest"):
        super().__init__(parent)
        self.t = template
        self.choose = choose
        self.check = check
        self.fixed = dict(fixed or {})
        self.asked = [b for b in template.blanks if b.key not in self.fixed]      # the blanks the form shows
        self.picks = {b.key: int(self.fixed.get(b.key) or 0) for b in template.blanks}
        self.later = {}                 # key -> its "Decide later" box
        self.buttons_of = {}            # key -> its "Choose…" button
        self.setWindowTitle(f"New quest from the template \"{template.name}\"")
        col = QVBoxLayout(self)
        head = loose(QLabel(f"A new quest shaped like {template.quest or 'the template'}: its kind, replies, "
                            f"lines, timers and numbers as kept. Give it a name and pick a weenie for each "
                            f"blank. Nothing is written until {saved_by}."))
        head.setWordWrap(True)
        col.addWidget(head)
        col.addWidget(QLabel(NAME_LABEL))
        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g. FindTheCrystal")
        self.name.textChanged.connect(lambda _t: self.refresh())
        col.addWidget(self.name)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        for row, b in enumerate(self.asked):
            what = loose(QLabel(f"{b.label[:1].upper()}{b.label[1:]}: {b.role}" if b.role else b.label))
            what.setWordWrap(True)
            grid.addWidget(what, 2 * row, 0, 1, 3)
            btn = QPushButton(CHOOSE)
            btn.setToolTip(f"Find the weenie for {b.label}")
            btn.clicked.connect(lambda _c=False, key=b.key: self.pick(key))
            grid.addWidget(btn, 2 * row + 1, 0)
            self.buttons_of[b.key] = btn
            if b.later:
                box = QCheckBox(LATER)
                box.setToolTip("Leave it empty for now: the quest says what is missing until it is picked")
                box.toggled.connect(lambda on, key=b.key: self.set_later(key, on))
                grid.addWidget(box, 2 * row + 1, 1)
                self.later[b.key] = box
            was = loose(secondary(QLabel(f"Was: {b.was_name or 'WCID'} ({b.was})" if b.was_name
                                         else f"Was: WCID {b.was}")))
            was.setToolTip("What the quest saved as the template had here: a hint, not chosen")
            grid.addWidget(was, 2 * row + 1, 2)
        col.addWidget(scrolling(body), 1)
        self.names_line = loose(QLabel(""))
        self.names_line.setWordWrap(True)
        self.names_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(self.names_line)
        self.mention_line = loose(QLabel(T.mention_words(template)
                                         + (" Its lines are kept as written: look at them on the form."
                                            if T.mentions(template) else "")))
        self.mention_line.setWordWrap(True)
        self.mention_line.setVisible(bool(T.mentions(template)))
        col.addWidget(self.mention_line)
        self.problem = loose(QLabel(""))
        self.problem.setWordWrap(True)
        self.problem.setStyleSheet("color: #d9534f;")
        col.addWidget(self.problem)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText(MAKE)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        col.addWidget(self.buttons)
        self.resize(520, 480)
        self.refresh()

    def pick(self, key):
        """"Choose…" for the blank `key`: the page's search window; the weenie chosen, or
        None (nothing changed)."""
        b = self.t.blank(key)
        got = self.choose(b) if self.choose is not None else None
        if got is None:
            return None
        self.set_pick(key, int(got[0]), got[1])
        return got[0]

    def set_pick(self, key, wcid, label=""):
        self.picks[key] = int(wcid or 0)
        btn = self.buttons_of[key]
        btn.setText(label or (str(wcid) if wcid else CHOOSE))
        btn.setToolTip(f"{label or wcid}: press to choose another" if wcid else f"Find the weenie for {key}")
        if wcid and key in self.later:
            self.later[key].blockSignals(True)
            self.later[key].setChecked(False)
            self.later[key].blockSignals(False)
        self.refresh()

    def set_later(self, key, on):
        if on:
            self.picks[key] = 0
            self.buttons_of[key].setText(CHOOSE)
        self.refresh()

    def answer(self):
        """(the name typed, {blank key: WCID or 0})."""
        return self.name.text().strip(), dict(self.picks)

    def problems(self):
        """[why "Make the quest" is off], in words."""
        name, picks = self.answer()
        out = []
        if not name:
            out.append("Give the quest a name.")
        left = [b.label for b in self.asked if not picks.get(b.key)
                and not (b.key in self.later and self.later[b.key].isChecked())]
        if left:
            out.append("Pick " + ", ".join(left) + (", or tick \"Decide later\"" if any(
                b.key in self.later for b in self.asked if b.label in left) else "") + ".")
        if not out and self.check is not None:
            out += self.check(name, picks)
        return out

    def refresh(self):
        name = self.name.text().strip()
        words = ""
        if name:
            try:
                g = T.fill(self.t, name, {b.key: b.was for b in self.t.blanks})
                words = T.renamed_words(self.t, g)
            except ValueError as err:
                words = str(err)
        self.names_line.setText(words)
        self.names_line.setToolTip(words)
        why = self.problems()
        self.problem.setText(" ".join(why))
        self.problem.setToolTip(" ".join(why))
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(not why)
        return why


def run_blanks(parent, template, choose, check, over=None, fixed=None, saved_by=None):
    """The form shown and waited for: (name, picks) or None."""
    dlg = BlanksForm(template, choose, check, parent, fixed, **({"saved_by": saved_by} if saved_by else {}))
    centre_on(dlg, over)
    return dlg.answer() if dlg.exec() == QDialog.Accepted else None

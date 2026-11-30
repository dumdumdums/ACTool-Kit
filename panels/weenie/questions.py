"""The Weenie panel's questions: the dialogs its `ask_*` hooks show (`view.py` sets
each on the panel, so a test can replace them).

Split out of `view.py` with no change in behaviour.
"""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QVBoxLayout)

from core import projectfolders
from core.projects import KINDS as PROJECT_KINDS, shown as kind_shown
from core.weenie.identity import filename_for

from .common import _as_number


def ask_new_weenie(parent, about, name, wcid=None, hint=""):
    """The WCID and name for a new weenie, asked in one small dialog:
    (wcid, name), the WCID None when what was typed is not a number, or None
    when he backs out. `wcid` starts the WCID box with a number and `hint` says
    where it came from."""
    box = QDialog(parent)
    box.setWindowTitle("New weenie")
    said = QLabel(about)
    said.setWordWrap(True)
    given = wcid
    wcid, named = QLineEdit(), QLineEdit(name)
    wcid.setPlaceholderText("A WCID nothing else has")
    if given is not None:
        wcid.setText(str(given))
    where = QLabel(hint)
    where.setWordWrap(True)
    where.setVisible(bool(hint))
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(box.accept)
    buttons.rejected.connect(box.reject)
    form = QFormLayout()
    form.addRow("WCID", wcid)
    form.addRow("Name", named)
    v = QVBoxLayout(box)
    v.addWidget(said)
    v.addLayout(form)
    v.addWidget(where)
    v.addWidget(buttons)
    if box.exec() != QDialog.Accepted:
        return None
    n = _as_number(wcid.text())
    return (n if isinstance(n, int) else None, named.text())


def ask_kind(parent, guess, label_now, wcid_for=None, keep=None, stock=None, project=None, listed=None,
             why=""):
    """The Kind choice for a weenie saved into a project: (kind, write the Template
    label) or None when he backs out. Its kinds are `core.projects.KINDS`, `guess`
    preselected; the tick is offered for the kinds a label tells
    (`projectfolders.LABEL_OF`), ticked as `label_ticked` says.

    With `wcid_for` (Save as… a copy) the same question shows the WCID the copy
    will take - `wcid_for(kind)` gives (WCID or None, words), followed as the kind
    changes until he types his own; `keep` when there is none - and returns
    (kind, tick, WCID), the WCID None when what is typed is not a number.

    With `stock` (WCID, name) - a copy of one of ACE's own - an obvious tick box, off
    by default: "Keep ACE's own WCID <N> (this copy then replaces ACE's weenie on the
    server)"; ticked, the WCID shown is N and cannot be typed, and the file name
    follows at once.

    With `project` the question names the project the file goes into (always the
    current one); with `listed` too - the list is showing another project's files -
    it says that one is only what the list shows.

    With `why` (`projectfolders.kind_of_sql_why`) one short line under the drop-down
    says why `guess` was guessed, shown only while the guessed kind is the one picked."""
    box = QDialog(parent)
    box.setWindowTitle("Kind")
    into = (f"project {project}" if project else "the project") + "'s"
    said = QLabel(f"What kind of weenie this is: it goes into that folder of {into} "
                  "Weenies. Decoration and effects (Graphics) look like any other item, so they are never "
                  "guessed: pick Graphics yourself for those.")
    said.setWordWrap(True)
    kinds = QComboBox()
    for k in PROJECT_KINDS:
        kinds.addItem(kind_shown(k), k)
    kinds.setCurrentIndex(max(kinds.findData(guess), 0))
    why_line = QLabel(f"Guessed {kind_shown(guess)}: {why} in this weenie's file." if why else "")
    why_line.setWordWrap(True)
    why_line.setVisible(False)       # no parent yet, so not a window of its own
    tick = QCheckBox()
    LABEL_WORDS = ("The Template label is a word saved in the weenie (its Template property). The toolkit "
                   "reads a weenie's kind from it first, and a player who appraises the item may be shown it.")

    def follow():
        k = kinds.currentData()
        why_line.setHidden(not (why and k == guess))
        word = projectfolders.LABEL_OF.get(k)
        tick.setEnabled(word is not None)
        tick.setText(f"Write the Template label \"{word}\"" if word else "No label for this kind")
        tick.setToolTip(LABEL_WORDS if word else LABEL_WORDS + " This kind has no label of its own, so none is written.")
        if label_now and word and label_now.strip().casefold() != word.casefold():
            tick.setText(tick.text() + f" (replaces \"{label_now}\")")
        tick.setChecked(projectfolders.label_ticked(k, label_now))
    kinds.currentIndexChanged.connect(lambda *_a: follow())
    follow()
    wcid = QLineEdit()
    wcid.setPlaceholderText("A WCID nothing else has")
    hint = QLabel("")
    hint.setWordWrap(True)
    typed = []                                # he typed his own: the kind no longer sets it

    def offer():
        if wcid_for is None or typed:
            return
        n, words = wcid_for(kinds.currentData())
        wcid.blockSignals(True)
        wcid.setText(str(n if n is not None else keep))
        wcid.blockSignals(False)
        hint.setText(words)
    wcid.textEdited.connect(lambda _t: typed.append(1))
    keep_box = QCheckBox(f"Keep ACE's own WCID {stock[0]} (this copy then replaces ACE's weenie "
                         f"on the server)" if stock else "")
    keep_box.setStyleSheet("QCheckBox { font-weight: bold; }")
    file_line = QLabel("")

    def name_file():
        n = _as_number(wcid.text())
        file_line.setText(f"File: {filename_for(n, stock[1])}" if stock and isinstance(n, int) else "")

    def keeping():
        if keep_box.isChecked():
            wcid.blockSignals(True)
            wcid.setText(str(stock[0]))
            wcid.blockSignals(False)
            wcid.setEnabled(False)
            hint.setText("ACE's own number and name: the server takes this copy in place of ACE's weenie")
        else:
            wcid.setEnabled(True)
            typed.clear()
            offer()
        name_file()
    if stock:
        keep_box.toggled.connect(lambda _on: keeping())
        wcid.textChanged.connect(lambda _t: name_file())
    if wcid_for is not None:
        said.setText(f"A copy saved into the current project{f', {project}' if project else ''}: its kind "
                     "decides the folder of the project's Weenies, and the WCID the copy takes (the "
                     "project's next free one for that kind; type another if you like). The file it "
                     "came from is not changed.")
        kinds.currentIndexChanged.connect(lambda *_a: offer())
        offer()
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(box.accept)
    buttons.rejected.connect(box.reject)
    v = QVBoxLayout(box)
    v.addWidget(said)
    v.addWidget(kinds)
    v.addWidget(why_line)
    v.addWidget(tick)
    if wcid_for is not None:
        form = QFormLayout()
        form.addRow("WCID of the copy", wcid)
        if stock:
            v.addWidget(keep_box)
        v.addLayout(form)
        if stock:
            v.addWidget(file_line)
            name_file()
        v.addWidget(hint)
    v.addWidget(buttons)
    if listed and project:
        # the list shows another project: say which one the file goes into, and that looking
        # at a project does not make it the current one
        said.setText(said.text() + f" The list is showing project {listed}'s weenies; the copy goes into "
                     f"{project}, the current project, not into {listed}.")
    box.kinds, box.tick, box.wcid, box.hint, box.said = kinds, tick, wcid, hint, said      # for a picture of it
    box.keep, box.file_line, box.why_line = keep_box, file_line, why_line
    if getattr(parent, "look_at_question", None) is not None:
        parent.look_at_question(box)                     # a test ticks and reads it, then answers
    if box.exec() != QDialog.Accepted:
        return None
    if wcid_for is None:
        return kinds.currentData(), tick.isChecked()        # a kind with no word is never ticked
    n = _as_number(wcid.text())
    return kinds.currentData(), tick.isChecked(), (n if isinstance(n, int) else None)


def ask_keep(parent, wcid, name):
    """Save as… a copy of ACE's own with no current project: it keeps ACE's WCID, shown
    by the same tick box, ticked and fixed, with why. True to go on."""
    box = QDialog(parent)
    box.setWindowTitle("Save a copy")
    keep_box = QCheckBox(f"Keep ACE's own WCID {wcid} (this copy then replaces ACE's weenie on the server)")
    keep_box.setStyleSheet("QCheckBox { font-weight: bold; }")
    keep_box.setChecked(True)
    keep_box.setEnabled(False)
    why = QLabel(NO_RANGE)
    why.setWordWrap(True)
    file_line = QLabel(f"File: {filename_for(wcid, name)}")
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(box.accept)
    buttons.rejected.connect(box.reject)
    v = QVBoxLayout(box)
    for w in (keep_box, why, file_line, buttons):
        v.addWidget(w)
    box.keep, box.why = keep_box, why
    if getattr(parent, "look_at_question", None) is not None:
        parent.look_at_question(box)
    return box.exec() == QDialog.Accepted


NO_RANGE = ("No current project, so there is no WCID range to take another number from: pick a "
            "project in the Project menu to give the copy its next free WCID.")


def ask_renumber(parent, old, new, old_file, new_file):
    """Save with a changed WCID: "new" (a new weenie in `new_file`, `old_file` left
    as it is - the default), "renumber" (the file written as `new_file`, `old_file`
    removed) or None to go back. A button a line, each saying all it does, so no
    label is cut short however wide the words are drawn (Windows draws them wider)."""
    box = QDialog(parent)
    box.setWindowTitle("The WCID was changed")
    said = QLabel(f"This weenie was {old} when it was opened and is {new} now. "
                  "Nothing has been written yet.")
    said.setWordWrap(True)
    made = QPushButton(f"Save as a new weenie {new} ({old_file} stays as it is)")
    moved = QPushButton(f"Renumber this weenie (saved as {new_file}; {old} no longer exists)")
    back = QPushButton("Cancel")
    got = []
    made.clicked.connect(lambda _c=False: (got.append("new"), box.accept()))
    moved.clicked.connect(lambda _c=False: (got.append("renumber"), box.accept()))
    back.clicked.connect(lambda _c=False: box.reject())
    made.setDefault(True)
    v = QVBoxLayout(box)
    v.addWidget(said)
    for b in (made, moved, back):
        v.addWidget(b)
    box.made, box.moved, box.back = made, moved, back        # for a test, and a picture of it
    box.exec()
    return got[0] if got else None


def ask_copy(parent, text, yes_label):
    """An edit tried on ACE's own weenie: True to save a copy (`yes_label`), False
    to keep looking (the default)."""
    box = QMessageBox(QMessageBox.Question, "Read-only weenie", text, QMessageBox.NoButton, parent)
    yes = box.addButton(yes_label, QMessageBox.AcceptRole)
    back = box.addButton("Keep looking", QMessageBox.RejectRole)
    box.setDefaultButton(back)
    box.setEscapeButton(back)
    box.exec()
    return box.clickedButton() is yes


def _es_question(parent, title, text, yes_label, no_label, diff):
    box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, parent)
    yes = box.addButton(yes_label, QMessageBox.AcceptRole)
    no = box.addButton(no_label, QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    if diff:
        box.setDetailedText(diff)
    box.exec()
    return box.clickedButton() is yes


def ask_es_take(parent, name, diff):
    """A weenie's EmoteScript file was edited and says something its own file does not:
    True to take its emotes into the weenie, False (the default) to keep the weenie's."""
    return _es_question(
        parent, "Edited EmoteScript",
        f"{name} has been edited since the toolkit wrote it, and its emotes differ from "
        "the weenie's own.\n\nUse the emotes from the EmoteScript file? The weenie then "
        "shows as changed until it is saved. \"Show Details\" lists the differences.",
        "Use the EmoteScript's emotes", "Keep the weenie's emotes", diff)


def ask_es_over(parent, name, diff):
    """Saving a weenie whose EmoteScript file was edited by hand and differs: True to
    write over it (what it held going to the bin first), False (the default) to keep it."""
    return _es_question(
        parent, "Edited EmoteScript",
        f"{name} was edited by hand and says something different from the emotes being "
        "saved.\n\nWrite over it? What it holds now goes to the bin first. Kept, it stays "
        "as it is and still differs. \"Show Details\" lists the differences.",
        "Write over it", "Keep it as it is", diff)


def ask(parent, title, text):
    """Save anyway, or go back: True only for "Save anyway". The default is to go back."""
    box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, parent)
    yes = box.addButton("Save anyway", QMessageBox.AcceptRole)
    back = box.addButton("Go back", QMessageBox.RejectRole)
    box.setDefaultButton(back)
    box.exec()
    return box.clickedButton() is yes

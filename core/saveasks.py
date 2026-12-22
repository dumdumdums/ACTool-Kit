"""The two questions an NPC's Save asks before it goes over something that is not the NPC open
(UI rebuild step 4, piece 3 and "9. good"; his save rule 1, Dec 1: Save never
asks unless it would go over something that is not the thing open, and then one question naming
the file).

**The NPC's file changed on disk** (`changed`, `ask_changed`). A tab or the whole NPC Builder keeps
the file's stamp ([size, mtime in ns], `core.weenie.drafts.stamp`, the same stamp a weenie's crash
draft keeps) when it opens, saves or reads the file again. At Save, a file whose stamp is not that
one was written since by something else - another tab, another program, Git - and Save asks first,
naming the file: go over it, cancel, and Reload from disk where the asker can read it again. A file
gone is not asked about: Save writes it again and goes over nothing. A stamp not kept (no file yet)
asks nothing.

**A look file that is another look** (`other_look`, `ask_other_look`). A look file is live on the
server the moment it is written, and every weenie pointing at its id changes with it. A new look
file asks nothing; this NPC's own look file - the text the toolkit last read back from it or
wrote into it as this NPC's (`own`) - asks nothing; a file whose text is what Save would write asks
nothing (nothing is lost). Anything else there is a different look, and Save asks first, naming
the file and, where the file's note has one, whose look it is.

**Any other tab of one file**: the weenie,
quest row, event, recipe, treasure table and EmoteScript file tabs ask the same question.
`Held` is the file a tab holds as it was when the tab last read or wrote it, its bytes' digest
kept beside the stamp, so a file only touched (Git writing the same bytes) asks nothing;
`may_go_over` is the question and what each answer does.

No module here writes a file or decides what is saved; the asker does. The windows are made in
one place each (`show`), which a test replaces, so no suite ever sees a dialog.
"""
import hashlib
import os

from core.pathsay import said as path_said
from core.weenie.drafts import stamp

OVER, RELOAD, CANCEL = "over", "reload", None

CHANGED_TITLE = "The file changed on disk"
CHANGED = ("{file} has changed on disk since {what} was opened, saved or read again here - by another "
           "tab, another program or Git.\n\nGo over it with {what} as it is here? What the file holds now "
           "is lost.")
CHANGED_RELOAD = "\n\nReload from disk reads the file again here and drops the changes not saved."
OTHER_TITLE = "Go over a different look?"
OTHER = ("{file}, in the clothing mod's folder, holds a different look{whose}, not this NPC's.\n\nGo over "
         "it with this NPC's look? It is live on the server: every weenie pointing at it changes.")
GO_OVER, RELOAD_WORDS, CANCEL_WORDS = "Go over it", "Reload from disk", "Cancel"
NOT_SAVED_CHANGED = "Not saved: {file} has changed on disk and was left as it is"
NOT_SAVED_RELOAD = "Not saved: {file} changed on disk, and is read again from it"
NOT_SAVED_OTHER = "Not saved: {file} holds a different look and was left as it is"


def changed(path, kept):
    """True when `path` is there and is not as it was when `kept` (its stamp) was taken. A stamp
    not kept, or a file gone, is False: Save goes over nothing that is not the thing open."""
    if kept is None or not path:
        return False
    now = stamp(path)
    return now is not None and now != kept


class Held:
    """The file a tab holds, as the tab last read or wrote it."""

    def __init__(self):
        self.key, self.stamp, self.digest = None, None, None

    def take(self, path):
        """`path` is the tab's file, as it is on disk now (call it before reading the file)."""
        self.key = _key(path) if path else None
        self.stamp = stamp(path) if path else None
        self.digest = _digest(path) if path else None

    def changed(self, path):
        """Whether `path`, when it is the file held, now holds something else. A file gone is False."""
        if not path or self.key != _key(path) or not changed(path, self.stamp):
            return False
        return _digest(path) != self.digest


def _digest(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    return hashlib.sha256(data).digest()


def may_go_over(held, path, ask, reload, tell):
    """Whether a Save may write `path`: True unless it changed on disk since `held` was taken and he
    did not answer "Go over it". `ask(path)` is the question (`ask_changed` with `reload`), `reload()`
    reads the file again dropping the changes and answers whether it did, `tell(words)` the tab's line."""
    if not held.changed(path):
        return True
    got = ask(path)
    if got == OVER:
        return True
    name = os.path.basename(path)
    if got == RELOAD:
        if reload():
            tell(NOT_SAVED_RELOAD.format(file=name))
    else:
        tell(NOT_SAVED_CHANGED.format(file=name))
    return False


def look_text(path):
    """The text of a look file, its line endings "\n" as the toolkit writes them, or None when it
    is not there or cannot be read."""
    try:
        with open(path, "rb") as fh:
            return _lines(fh.read().decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError):
        return None


def _lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def other_look(path, new_text, own=()):
    """True when writing `new_text` into look file `path` would go over a different look: the
    file is there, holds something other than `new_text`, and is none of `own` - (path, text)
    each, the look files the toolkit last read back or wrote as this NPC's - as it was then. An
    unreadable file there is a different look: it is not known to be this NPC's."""
    if not path or not os.path.exists(path):
        return False
    there = look_text(path)
    if there is None:
        return True
    if there == _lines(new_text):
        return False
    return not any(o and o[0] and _key(o[0]) == _key(path) and there == _lines(o[1]) for o in own)


def whose(path):
    """" (<name>'s look)" from the look file's note, or "" with no name to give."""
    from core.dat import tailor
    text = look_text(path)
    if text is None:
        return ""
    try:
        note = tailor.note_of(text)
    except tailor.TailorError:
        return ""
    name = (note.name or "").strip() if note is not None else ""
    return f" ({name}'s look)" if name else ""


def _show(parent, title, text, choices):
    """The window: `choices` is [(words, answer)], the last the default and Escape's. The answer
    of the button pressed (the last one's when the window is closed)."""
    from PySide6.QtWidgets import QMessageBox
    from core.prompts import warning_box
    box = warning_box(parent, title, text)
    buttons = []
    for i, (words, answer) in enumerate(choices):
        role = QMessageBox.RejectRole if i == len(choices) - 1 else QMessageBox.AcceptRole
        buttons.append((box.addButton(words, role), answer))
    box.setDefaultButton(buttons[-1][0])
    box.setEscapeButton(buttons[-1][0])
    box.exec()
    pressed = box.clickedButton()
    return next((a for b, a in buttons if b is pressed), choices[-1][1])


show = _show


def ask_changed(parent, path, what="this NPC", reload=False):
    """OVER, RELOAD (only when `reload`) or CANCEL: the question before Save goes over an NPC's
    file changed on disk."""
    text = CHANGED.format(file=path_said(path), what=what) + (CHANGED_RELOAD if reload else "")
    choices = [(GO_OVER, OVER)] + ([(RELOAD_WORDS, RELOAD)] if reload else []) + [(CANCEL_WORDS, CANCEL)]
    return show(parent, CHANGED_TITLE, text, choices)


def ask_other_look(parent, path):
    """OVER or CANCEL: the question before Save goes over a look file that is a different look."""
    text = OTHER.format(file=path_said(path), whose=whose(path))
    return show(parent, OTHER_TITLE, text, [(GO_OVER, OVER), (CANCEL_WORDS, CANCEL)])

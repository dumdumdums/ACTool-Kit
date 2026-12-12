"""One tab's Undo and Redo: a list of whole states, and Ctrl+Z and Ctrl+Y kept for it.

A weenie tab's Edit ▸ Undo and Redo (step 2 of the window's rebuild, piece 5; his "go",
Dec 2, and his "A", Dec 1: back to when the tab was opened or last reloaded, a save does
not clear it, a paste or a loaded `.es` is one step, closing the tab ends it). What a
step is, and its words, are the tab's (`panels/weenie/undo.py`); what is here is what
any host would need, so it is in core.

**`History`** keeps whole states, not changes: the state the tab opened on, then one
after every step, and where it stands among them. A state is whatever the host gives,
copied with its `copy` (a weenie tab gives the weenie and the script's text, deep-copied:
every edit there changes rows in place, so a state shared with the open weenie would
change with it). Undo and Redo hand back a fresh copy of the state stepped to, never the
one kept, for the same reason. A state the same as the one it stands on (`same`) is no
step. A burst is one step: a record with the same `key` as the last, with no Undo or
Redo between and less than `burst` seconds after it, replaces the last state in place
of adding one (a burst of typing in one box; a key of None never joins). A new step
after an Undo drops what Redo had. `saved` is the state the file holds (`mark_saved`);
`modified()` is whether the tab stands anywhere else, so undoing back to what was saved
is unmodified again, and a state the file held that Redo has dropped, or a burst has
written over, is never reached again. **At most `LIMIT` steps**: past
it the oldest state goes, and Undo stops at the oldest kept; a saved state dropped so is
one Undo can no longer reach. The host's measurements are in its notes.

**`claim_keys(root)`**: Ctrl+Z, Ctrl+Y and Ctrl+Shift+Z inside `root` (and the
widgets under it, made now or later: a table's cell editor) go to the window's Undo and
Redo, even in a text box with the focus. A box with the focus answers
those keys itself first (Qt's shortcut override, which `tests/test_places.py` checks
for every other panel); one filter on the application refuses the override inside a
claimed root, so the window's key runs, and swallows the key press itself there, so a
box never undoes on its own if the window's key is not bound. Delete and every other
key are left to the box. A root gone is forgotten.
"""
import time
import weakref

UNDO, REDO = "undo", "redo"
LIMIT = 200                     # steps kept per tab: at most ~440 MB on the largest weenie


class History:
    def __init__(self, copy, same, burst=2.0, clock=time.monotonic, limit=LIMIT):
        self._copy, self._same = copy, same
        self.limit = limit
        self.burst = burst
        self._clock = clock
        self.states = []            # [(state, the words of the step that made it)]; the first has none
        self.at = -1                # where the tab stands
        self.saved = -1             # the state its file holds; below 0: none it can reach
        self._key = None            # the last record's key, while a burst may go on
        self._when = 0.0

    def start(self, state, saved=True):
        """Begin again on `state` (a weenie opened, read again, renamed): nothing to undo.
        `saved`: whether it is what the file holds."""
        self.states = [(self._copy(state), "")]
        self.at = 0
        self.saved = 0 if saved else -1
        self._key = None

    def started(self):
        return bool(self.states)

    def record(self, state, words, key=None):
        """A step made: `state` is what the tab holds now. Joined to the last step when it
        is the same burst. True when a step was made or joined, False when nothing changed."""
        if not self.states:
            self.start(state)
            return False
        if self._same(state, self.states[self.at][0]):
            return False
        now = self._clock()
        joined = (key is not None and key == self._key and self.at > 0 and self.at == len(self.states) - 1
                  and now - self._when <= self.burst)
        if joined:
            if self.saved == self.at:
                self.saved = -1                 # the state the file held is written over
            self.states[self.at] = (self._copy(state), self.states[self.at][1])
        else:
            del self.states[self.at + 1:]
            if self.saved > self.at:
                self.saved = -1                 # Redo's states are gone, the saved one with them
            self.states.append((self._copy(state), words))
            self.at += 1
            while len(self.states) > self.limit + 1:    # the state it opened on plus `limit` steps
                del self.states[0]
                self.at -= 1
                self.saved -= 1             # below 0: a state the file held, dropped
        self._key, self._when = key, now
        return True

    def rebase(self, state):
        """What the tab holds changed by no edit of his (a read that came in: a new NPC's tab
        filling its stats list once the stock NPCs are read): the state it stands on replaced,
        no step made, the burst ended. Nothing before the start."""
        if not self.states:
            return
        self.states[self.at] = (self._copy(state), self.states[self.at][1])
        self._key = None

    def undo(self):
        """(a copy of the state before the last step, that step's words), or None."""
        if self.at <= 0:
            return None
        words = self.states[self.at][1]
        self.at -= 1
        self._key = None
        return self._copy(self.states[self.at][0]), words

    def redo(self):
        """(a copy of the state after the next step, its words), or None."""
        if self.at >= len(self.states) - 1:
            return None
        self.at += 1
        self._key = None
        return self._copy(self.states[self.at][0]), self.states[self.at][1]

    def undo_words(self):
        """The words of the step Undo would take back, or None."""
        return self.states[self.at][1] if self.at > 0 else None

    def redo_words(self):
        return self.states[self.at + 1][1] if 0 <= self.at < len(self.states) - 1 else None

    def mark_saved(self):
        """What the tab holds now is what its file holds: a burst after a save is a new step."""
        self.saved = self.at
        self._key = None

    def modified(self):
        return self.at != self.saved

    def end(self):
        """The tab closed: every state let go."""
        self.states, self.at, self.saved, self._key = [], -1, -1, None


# ---- the keys --------------------------------------------------------------------------
_roots = []
_freed = []         # parts of a claimed root whose boxes keep their own typing undo (`free`)
_filter = None


def which(event):
    """UNDO, REDO or None for a key event: Ctrl+Z; Ctrl+Y or Ctrl+Shift+Z."""
    from PySide6.QtCore import Qt
    mods = event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier | Qt.AltModifier | Qt.MetaModifier)
    key = event.key()
    if key == Qt.Key_Z and mods == Qt.ControlModifier:
        return UNDO
    if (key == Qt.Key_Y and mods == Qt.ControlModifier) or (
            key == Qt.Key_Z and mods == (Qt.ControlModifier | Qt.ShiftModifier)):
        return REDO
    return None


def free(part):
    """Ctrl+Z and Ctrl+Y in `part` stay its boxes' own, though it sits in a claimed root: a form on a
    tab that is no part of the tab's Undo (the Batch maker on a weenie's tab, step 12)."""
    if not any(r() is part for r in _freed):
        _freed.append(weakref.ref(part))


def _is_free(widget):
    for ref in list(_freed):
        part = ref()
        if part is None:
            _freed.remove(ref)
            continue
        try:
            if part is widget or part.isAncestorOf(widget):
                return True
        except RuntimeError:                  # its widget is gone
            _freed.remove(ref)
    return False


def claimed(widget):
    """Whether `widget` is in a claimed root (the root itself, or under it in its window), and not in a
    part of it set `free`."""
    if _freed and _is_free(widget):
        return False
    for ref in list(_roots):
        root = ref()
        if root is None:
            _roots.remove(ref)
            continue
        try:
            if root is widget or root.isAncestorOf(widget):
                return True
        except RuntimeError:                  # its widget is gone
            _roots.remove(ref)
    return False


def claim_keys(root):
    """Ctrl+Z and Ctrl+Y anywhere in `root` are the window's Undo and Redo from now on."""
    global _filter
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication

    if _filter is None:
        class _Keys(QObject):
            def eventFilter(self, obj, event):
                t = event.type()
                if t not in (QEvent.ShortcutOverride, QEvent.KeyPress):
                    return False
                if not obj.isWidgetType() or which(event) is None or not claimed(obj):
                    return False
                event.ignore()               # not the box's: the window's shortcut takes it
                return True
        _filter = _Keys()
        QApplication.instance().installEventFilter(_filter)
    if not any(r() is root for r in _roots):
        _roots.append(weakref.ref(root))


def let_go(root):
    """`root`'s keys are no longer claimed (its tab closed)."""
    for ref in list(_roots):
        if ref() is None or ref() is root:
            _roots.remove(ref)

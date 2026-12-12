"""Which weenie files are open where: the whole Weenies panel and each weenie tab.

Step 2 of the window's rebuild opens a weenie as a tab of its own while today's Weenies
panel stays whole beside it, so one file can be open in both. They
must not silently overwrite each other. Each holder (a `WeeniePanel`, whole or a tab)
keeps its own weenie, its own unsaved edits and its own question at closing; what they
share is the file on disk and its crash draft (`core/weenie/drafts.py`, one draft a
file, keyed by its path). They are kept apart by three rules:

- **A file with changes not saved in one holder is not opened in another**: the open
  is refused and the line says where it is open (`busy_elsewhere`, `refusal`), so two
  sets of changes to one file - and two writers of one draft - never start that way.
- **After one holder writes a file, every other holding it hears** (`wrote`): one with
  no changes reads it again from disk at once, quietly, so what it shows is what was
  saved; one with changes made meanwhile is marked (`overtaken`).
- **A marked holder's next Save asks one question naming the file** before going over
  it: `saving.py`, `_write`.
- **When a Save renames the file** (a changed WCID or Name), every other
  holder of the old file follows it to the new name (`moved`), on the rules above.

The holders are kept weakly; a tab let go (`weenietab.py`) is taken out at once.
"""
import weakref

from core.projects import norm

_HOLDERS = weakref.WeakSet()

PANEL_WHERE, TAB_WHERE = "the Weenies panel", "its weenie tab"
REFUSED = "{file} has changes not saved in {where}: save them, or Edit ▸ Discard changes…, there first."
OVERTAKEN_TITLE = "Save over it?"
OVERTAKEN = ("{file} was saved from {where} after this weenie was opened here.\n\n"
             "Save over it with the weenie as it is here?")


def add(holder):
    _HOLDERS.add(holder)


def remove(holder):
    _HOLDERS.discard(holder)


def holders():
    return list(_HOLDERS)


def where(holder):
    return PANEL_WHERE if getattr(holder, "tab_id", None) is None else TAB_WHERE


def _whole(holder):
    return getattr(holder, "tab_id", None) is None


def others(holder, path):
    """The other holders with this file open now. Two whole panels are never kept apart:
    the window has one, and a suite that makes a second (a "next start") means it to
    stand for the same panel later, as today."""
    if not path:
        return []
    key = norm(path)
    return [h for h in list(_HOLDERS)
            if h is not holder and getattr(h, "path", None) and norm(h.path) == key
            and not (_whole(h) and _whole(holder))]


def busy_elsewhere(holder, path):
    """Another holder with this file open and changes not saved in it, or None."""
    return next((h for h in others(holder, path) if getattr(h, "dirty", False)), None)


def refusal(holder, path):
    """The line refusing to open `path` here, or "" when nothing stands in the way."""
    other = busy_elsewhere(holder, path)
    if other is None:
        return ""
    import os
    return REFUSED.format(file=os.path.basename(path), where=where(other))


def wrote(holder, path):
    """`holder` has written `path`: every other holding it reads it again (none changed
    there) or is marked to ask before its next Save goes over it."""
    for h in others(holder, path):
        if getattr(h, "dirty", False):
            h._overtaken = (norm(path), where(holder))
        else:
            h._overtaken = None
            # once the writer's own save is done: until then it still holds changes, and
            # its file is refused to any other reader
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, h._read_again)


def moved(holder, was, target):
    """`holder` saved its weenie under another file name (`saving.py`, `_save_renamed`) and
    the file `was` is gone: every other holder of `was` follows the file to `target`, as it
    does after a write: one with no changes reads it again, one with changes keeps them and
    is marked, so its next Save asks before going over the file (`wrote`)."""
    for h in others(holder, was):
        h.path = target
        if getattr(h, "dirty", False):
            h._overtaken = (norm(target), where(holder))
        else:
            h._overtaken = None
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, h._read_again)

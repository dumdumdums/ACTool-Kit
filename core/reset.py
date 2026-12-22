"""Back to how the toolkit is when first installed: what is kept outside the program's
own folder, put aside in a backup, so the next start is a first run.

Three things live outside the program's folder (`core/settings.py`):

* **settings** - on Windows a registry key, elsewhere a file, or the file a test moved
  them to: every remembered folder, window size, splitter, choice and prompt;
* **data** - what cannot be rebuilt: the project list, saved encounters, unsaved-edit
  drafts, what the encounter builder recorded;
* **caches** - folder indexes, thumbnails, the base ACE readers' caches: rebuilt as
  they are needed.

`plan()` says what is there and where the backup would go; `run(plan)` does it:

1. every setting is written to `settings backup.ini` in the backup folder;
2. the data folder's contents are **moved** into the backup folder (`data`);
3. the caches are deleted - they are not backed up, being rebuildable;
4. the settings are cleared.

Nothing of his content is touched: project folders, weenie files, the old staging folder
of templates in his documents (the toolkit no longer uses it), the clothing mod's folder and the client's dats are not
the toolkit's own, and stay where they are. The backup is a folder in his documents,
`ACToolkit\\backups\\<date and time>` (`ACTK_DOCUMENTS` moves it for a test), so it is
never inside what is being cleared, wherever a platform nests the cache and the data.

The program must end straight after `run` without writing a setting: the shell's
"Reset to a fresh install…" (`shell/window.py`) asks first, always - this is never a
prompt that can be turned off - and then ends the program without its usual goodbye,
which would write the window's size back.

No Qt widgets here; `QSettings` only through `core.settings`.
"""
import os
import shutil
import time
from dataclasses import dataclass, field

from PySide6.QtCore import QSettings

from .counting import counted
from . import places, settings

BACKUPS = os.path.join("ACToolkit", "backups")
SETTINGS_FILE = "settings backup.ini"
DATA = "data"


class ResetError(Exception):
    """Why the reset stopped, in words; what had been done by then is kept."""


def _norm(path):
    return os.path.normcase(os.path.realpath(path))


def _inside(path, folder):
    return _norm(path).startswith(_norm(folder).rstrip(os.sep) + os.sep)


def _entries(folder, leave=()):
    """The things straight inside `folder`, but for any that is, or holds, one of `leave`."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    out = []
    for name in names:
        path = os.path.join(folder, name)
        if any(_norm(path) == _norm(k) or _inside(k, path) for k in leave):
            continue
        out.append(path)
    return out


def _size(paths):
    total = 0
    for path in paths:
        if os.path.isfile(path):
            total += os.path.getsize(path)
            continue
        for base, _dirs, names in os.walk(path):
            for name in names:
                try:
                    total += os.path.getsize(os.path.join(base, name))
                except OSError:
                    pass
    return total


@dataclass
class Plan:
    settings_where: str          # the registry key or the file, in words
    settings_keys: int
    data_folder: str
    data: list                   # what would be moved into the backup
    cache_folder: str
    cache: list                  # what would be deleted
    cache_bytes: int
    backup: str
    done: list = field(default_factory=list)

    def said(self):
        """The question's text: what goes, what is kept, where the backup is."""
        def n(count, word):
            return f"{count:,} {word}" + ("" if count == 1 else "s")
        return (
            "Reset the toolkit to how it is when first installed?\n\n"
            f"• Settings - {n(self.settings_keys, 'setting')} ({self.settings_where}): every remembered "
            "folder, project choice, window size and confirmation prompt. Cleared, after a copy is kept.\n"
            f"• Data - {n(len(self.data), 'item')} in {self.data_folder}: the project list, saved "
            "encounters and unsaved-edit drafts. Moved into the backup.\n"
            f"• Caches - {self.cache_bytes / 1e6:,.1f} MB in {self.cache_folder}: rebuilt when needed. "
            "Deleted, not backed up.\n\n"
            f"The backup goes to:\n{self.backup}\n\n"
            "Not touched: your project folders and their files, the old templates folder in your documents, "
            "the clothing mod's folder and the client's dats.\n\n"
            "The toolkit closes when this is done; start it again for a first run.")


def _settings_where():
    forced = settings.settings_path()
    if forced:
        return forced
    store = QSettings(settings.ORG, settings.APP)
    if store.format() == QSettings.NativeFormat and os.name == "nt":
        return f"the registry key HKEY_CURRENT_USER\\Software\\{settings.ORG}\\{settings.APP}"
    return store.fileName()


def plan(now=None):
    """What a reset would do, with nothing done."""
    data_folder, cache_folder = settings.data_dir(), settings.cache_dir()
    documents = os.environ.get("ACTK_DOCUMENTS") or places.documents_folder() or os.path.expanduser("~")
    stamp = time.strftime("%Y-%m-%d %H%M%S", time.localtime(now))
    backup = os.path.join(documents, BACKUPS, stamp)
    data = _entries(data_folder, leave=(cache_folder, backup))
    kept = [data_folder, backup] + ([settings.settings_path()] if settings.settings_path() else [])
    cache = _entries(cache_folder, leave=kept)       # the settings' own file, where a test keeps it there, is cleared, not deleted
    return Plan(_settings_where(), len(settings._store().allKeys()), data_folder, data,
                cache_folder, cache, _size(cache), backup)


def run(p):
    """Do what the plan says. Returns what was done, a line each; ResetError says what
    stopped it (the backup is made before anything is cleared, so a stop loses nothing)."""
    done = p.done
    try:
        os.makedirs(p.backup, exist_ok=False)
    except OSError as err:
        raise ResetError(f"The backup folder {p.backup} could not be made ({err.strerror or err}): "
                         "nothing was changed.") from err
    store = settings._store()
    keep = QSettings(os.path.join(p.backup, SETTINGS_FILE), QSettings.IniFormat)
    keys = store.allKeys()
    for key in keys:
        keep.setValue(key, store.value(key))
    keep.sync()
    if keep.status() != QSettings.NoError:
        raise ResetError(f"The settings could not be copied into {p.backup}: nothing was changed.")
    done.append(f"{len(keys):,} settings copied to {os.path.join(p.backup, SETTINGS_FILE)}")
    into = os.path.join(p.backup, DATA)
    os.makedirs(into, exist_ok=True)
    for path in p.data:
        try:
            shutil.move(path, os.path.join(into, os.path.basename(path)))
        except OSError as err:
            raise ResetError(f"{path} could not be moved into the backup ({err.strerror or err}). The "
                             f"settings are untouched; what was moved is in {into}.") from err
    done.append(f"{counted(len(p.data), 'data item')} moved to {into}")
    left = 0
    for path in p.cache:
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError:
            left += 1                 # a cache that would not go is rebuilt or ignored anyway
    done.append(f"{counted(len(p.cache) - left, 'cache item')} deleted" + (f", {left:,} left" if left else ""))
    store.clear()
    store.sync()
    done.append("settings cleared")
    return done

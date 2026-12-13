"""Silent, persistent UI state.

Window size, splitter positions and column widths are remembered without the user
ever being asked. Lives in `core` rather than `shell` because panels persist their
own state too, and a panel may not import the shell.

Nothing here is allowed to throw: a settings store that cannot be written must not
stop the application starting, so every accessor swallows its own failures.
"""
import os

from PySide6.QtCore import QByteArray, QSettings, QStandardPaths

ORG = "ACToolkit"
APP = "ACToolkit"


def settings_path():
    """The file the settings are kept in when they have been moved, else None.

    ACTK_SETTINGS moves them, and so does ACTK_CACHE, for the reason data_dir()
    follows it: a test that has moved the cache must not write the user's real
    settings by forgetting this. They did - run plainly, the suites left the
    application's own store (on Windows, the registry key it reads) pointing the
    icon panel at a deleted temp dat and the weenie panel at a deleted folder.
    """
    forced = os.environ.get("ACTK_SETTINGS")
    if not forced and os.environ.get("ACTK_CACHE"):
        forced = os.path.join(os.environ["ACTK_CACHE"], "settings.ini")
    return forced or None


def _store():
    path = settings_path()
    if path:
        return QSettings(path, QSettings.IniFormat)
    return QSettings(ORG, APP)


def cache_dir(name="", make=True):
    """A writable place for data we can always rebuild, such as a folder index.

    Settings are for preferences; a 20,000-entry index is not a preference. Falls
    back to a dot-directory in the home folder if Qt has no cache location, and
    returns the path whether or not it could be created - callers here never fail
    over a cache. `make=False` only says where it is, creating nothing (the timing
    run, `tools/time the toolkit.py`, reads the user's folders and must write none).
    """
    # A test must not read or write the cache the application is using: a
    # preview cache left by one run made the next run's panel look as though it
    # had decoded things it never touched, and the mutation suite scored passes
    # on evidence from an earlier run.
    forced = os.environ.get("ACTK_CACHE")
    if forced:
        path = os.path.join(forced, name) if name else forced
        if make:
            try:
                os.makedirs(path, exist_ok=True)
            except OSError:
                pass
        return path
    base = QStandardPaths.writableLocation(QStandardPaths.CacheLocation)
    generic = QStandardPaths.writableLocation(QStandardPaths.GenericCacheLocation)
    if not base:
        base = generic or os.path.join(os.path.expanduser("~"), ".cache")
    # Qt appends the organisation and application names only once they have been
    # set; before that it hands back the shared cache root, which is nobody's to
    # write in. Comparing against the generic root is how to tell, and is what
    # stops a second APP being bolted onto a path Qt had already qualified.
    if generic and os.path.normpath(base) == os.path.normpath(generic):
        base = os.path.join(base, APP)
    path = os.path.join(base, name) if name else base
    if make:
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            pass
    return path


def data_dir(name="", make=True):
    """A writable place for what cannot be rebuilt, such as unsaved edits.

    Not the cache: a cache is something a disk cleaner may empty, and nothing
    here may vanish that way. ACTK_DATA moves it, and so does ACTK_CACHE, so a
    test that has moved the cache cannot write into the real one by forgetting
    this one.
    """
    forced = os.environ.get("ACTK_DATA")
    if not forced and os.environ.get("ACTK_CACHE"):
        forced = os.path.join(os.environ["ACTK_CACHE"], "data")
    if forced:
        base = forced
    else:
        base = (QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
                or os.path.join(os.path.expanduser("~"), ".actoolkit"))
        generic = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
        if generic and os.path.normpath(base) == os.path.normpath(generic):
            base = os.path.join(base, APP)
    path = os.path.join(base, name) if name else base
    if make:
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            pass
    return path


def save_bytes(key, data):
    """Keep `data` under `key`, unless it is what is kept there already: on Windows every setValue is a
    write to the registry, and a weenie tab's tables saved their unchanged columns as each tab opened."""
    try:
        was = load_bytes(key)
        if was is not None and bytes(was) == bytes(data):
            return
        _store().setValue(key, QByteArray(data))
    except Exception:
        pass


def load_bytes(key):
    try:
        v = _store().value(key)
    except Exception:
        return None
    if isinstance(v, QByteArray):
        return v
    if isinstance(v, (bytes, bytearray)):
        return QByteArray(bytes(v))
    return None


def save_value(key, value):
    try:
        _store().setValue(key, value)
    except Exception:
        pass


def load_value(key, default=None, cast=None):
    try:
        v = _store().value(key, default)
    except Exception:
        return default
    if v is None:
        return default
    if cast is None:
        return v
    try:
        if cast is bool:
            return str(v).lower() in ("1", "true", "yes")
        return cast(v)
    except (TypeError, ValueError):
        return default


# ---- small helpers for the widgets that actually need persisting ----------

def restore_geometry(widget, key):
    data = load_bytes(key)
    if data is not None:
        try:
            widget.restoreGeometry(data)
            return True
        except Exception:
            pass
    return False


def keep_geometry(widget, key):
    try:
        save_bytes(key, widget.saveGeometry().data())
    except Exception:
        pass


def restore_splitter(splitter, key):
    data = load_bytes(key)
    if data is not None:
        try:
            splitter.restoreState(data)
            return True
        except Exception:
            pass
    return False


def keep_splitter(splitter, key):
    try:
        save_bytes(key, splitter.saveState().data())
    except Exception:
        pass


def restore_header(header, key):
    data = load_bytes(key)
    if data is not None:
        try:
            header.restoreState(data)
            return True
        except Exception:
            pass
    return False


_headers_due = {}          # key -> the header whose columns are to be kept at the end of this turn


def keep_header(header, key):
    """Keep a table header's columns, once at the end of this turn of the window's events however often
    it is asked in it: a header's sectionResized comes for every column each time the table is laid out
    (as a weenie tab opens, eight in a row), and only the last state is kept anyway."""
    if key in _headers_due:
        _headers_due[key] = header
        return
    _headers_due[key] = header
    try:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda k=key: _keep_header_now(k))
    except Exception:
        _keep_header_now(key)


def _keep_header_now(key):
    header = _headers_due.pop(key, None)
    try:
        save_bytes(key, header.saveState().data())
    except Exception:                         # the header is gone: its tab closed in the same turn
        pass

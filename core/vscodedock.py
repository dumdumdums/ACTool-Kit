"""VS Code docked in a pane: a window of his OWN VS Code, started plainly, found on the
desktop and held where a box of the toolkit's would be (route A1 of the project doc "VS
Code integration - research, Dec 5"). Nothing of his is copied and no setting of his is changed. What that
costs: the window belongs to the one process that owns all his VS Code windows, and a
crash of the toolkit takes the docked window with it. Windows only. What edits a text in
it is `core/vscodeview.py`; the notes are `docs/VS Code docking.md`.

Four parts:

- **Finding and starting VS Code** (`find_code`, `launch_args`, `goto_args`): `Code.exe`
  itself, never `code.cmd` through a shell, so no console flashes and nothing is parsed
  by `cmd`. A file is opened with `-g file:line:col` and no `-r`: VS Code then picks the
  window that has the file's folder open, the docked one, and not whichever of his was
  used last.
- **Picking the window** (`pick_window`, pure, no Windows call): every window of his VS
  Code has the same process id, so the new one is told from the old by comparing the
  windows before the launch and after (never "any window whose title says Visual Studio
  Code"). A folder already open in a window of his makes no new window; VS Code shows
  the old one, and that one is taken, said as such.
- **Holding it** (`DockPane`): `SetParent` through ctypes onto the pane's TOP-LEVEL
  window, the held window laid over the pane's rectangle and kept there. Qt does not
  know the window is there, so place, size, hiding and the keyboard are ours to pass on.
  The pane is never a native window itself: a widget made native makes its ancestors and
  siblings native too, and the toolkit's window did not survive that.
  Qt's own way (`QWindow.fromWinId` + `createWindowContainer`) was tried in the
  prototype and dropped: it hides a widget of the toolkit's drawn over the pane.
- **One window for the program** (`Session`): shared by every pane, parked out of sight
  between them, and at quit made a top-level window again AS IT WAS FOUND (`restore`) -
  its styles, its place - and asked to close, because a child destroyed with its parent
  is the breakage Raymond Chen warns of, and it is his VS Code that would take it.

Everything Windows is behind `Win32` (user32 and kernel32 through ctypes: no new
dependency), handed to `DockPane` and `Session` as `api`, so a stand-in drives them off
Windows (`tests/test_vscodedock.py`). Off Windows `api()` is None and nothing is offered.

Every step is said through `DockPane.said` with the seconds since the pane was made.
Nothing keeps it unless `ACTK_VSCODE_LOG` names a file: then `Session` appends each step
there, for finding out what went wrong on a Windows no session can run.
"""
import os
import subprocess
import sys
import time
from collections import namedtuple

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

CODE_CLASS = "Chrome_WidgetWin_1"      # an Electron window's class: other programs' too, so the exe is asked as well
CODE_EXE = "code.exe"

Win = namedtuple("Win", "hwnd pid title cls exe")


# ---------------------------------------------------------------- finding and starting

def code_places(env=None):
    """Where the normal installer puts Code.exe: the user install, then the system one."""
    env = os.environ if env is None else env
    out = []
    local = env.get("LOCALAPPDATA")
    if local:
        out.append(os.path.join(local, "Programs", "Microsoft VS Code", "Code.exe"))
    for key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        base = env.get(key)
        if base:
            path = os.path.join(base, "Microsoft VS Code", "Code.exe")
            if path not in out:
                out.append(path)
    return out


def find_code(env=None, exists=os.path.isfile, which=None):
    """Code.exe's path, or None. The installer's places first, then beside the `code`
    command on PATH (`...\\Microsoft VS Code\\bin\\code.cmd`: Code.exe is one folder up)."""
    for path in code_places(env):
        if exists(path):
            return path
    if which is None:
        import shutil
        which = shutil.which
    cmd = which("code")
    if cmd:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(cmd))), "Code.exe")
        if exists(path):
            return path
    return None


def launch_args(exe, folder):
    """A new window of his VS Code on `folder`."""
    return [exe, "--new-window", folder]


def goto_args(exe, path, line=1, col=1):
    """Open `path` at a line and column, in the window VS Code picks: the one with the
    file's folder open (no `-r`, which would take the window of his used last)."""
    return [exe, "-g", f"{path}:{int(line)}:{int(col)}"]


# ---------------------------------------------------------------- picking the window

def _last(path):
    """A path's last name, whichever slash it is written with."""
    return (path or "").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def code_windows(windows):
    """Of the desktop's top-level windows, those that are VS Code's: Electron's class,
    a title, and Code.exe as the program (asked, not read off the title)."""
    return [w for w in windows if w.cls == CODE_CLASS and w.title and _last(w.exe).lower() == CODE_EXE]


def pick_window(before, now, folder, settled=False):
    """Which window is the one just asked for: `(Win or None, why)`.

    `before` is the hwnds of his VS Code windows before the launch, `now` the VS Code
    windows since. One new window is it. Several new: the one whose title names the
    folder, or none (never a guess). None new and `settled` (the wait for a new one is
    over): a window of his that already shows the folder is the one VS Code brought
    forward, if exactly one does."""
    name = _last(folder)
    fresh = [w for w in now if w.hwnd not in before]
    if len(fresh) == 1:
        return fresh[0], "the one new VS Code window"
    if fresh:
        named = [w for w in fresh if name and name.lower() in w.title.lower()]
        if len(named) == 1:
            return named[0], f"{len(fresh)} new VS Code windows; this one's title names the folder"
        return None, f"{len(fresh)} new VS Code windows and no one of them names the folder"
    if settled:
        old = [w for w in now if name and name.lower() in w.title.lower()]
        if len(old) == 1:
            return old[0], "no new window: the folder was already open in this one of yours"
        if old:
            return None, f"no new window, and {len(old)} of your windows name the folder"
    return None, "no new VS Code window yet"


# ---------------------------------------------------------------- Windows, through ctypes

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CHILD, WS_POPUP = 0x40000000, 0x80000000
WS_CAPTION, WS_THICKFRAME = 0x00C00000, 0x00040000
WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_SYSMENU = 0x00020000, 0x00010000, 0x00080000
WS_EX_APPWINDOW = 0x00040000
FRAME = WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER = 0x0001, 0x0002, 0x0004
SWP_NOACTIVATE, SWP_FRAMECHANGED, SWP_SHOWWINDOW = 0x0010, 0x0020, 0x0040
WM_CLOSE = 0x0010
SW_RESTORE = 9
AWARENESS = {-1: "not known", 0: "unaware", 1: "system", 2: "per monitor"}


def child_style(style):
    """The style a docked window gets: a child, not a popup, with no caption, sizing
    border or title buttons."""
    return ((style & ~WS_POPUP) | WS_CHILD) & ~FRAME


class Win32:
    """The Windows calls the pane needs, by name, each with its types set (a handle is
    64 bits; ctypes' default int would cut it)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes as w
        self.c, self.w = ctypes, w
        u = self.u = ctypes.WinDLL("user32", use_last_error=True)
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        ptr = ctypes.c_ssize_t
        self._enum_type = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        u.EnumWindows.argtypes, u.EnumWindows.restype = [self._enum_type, w.LPARAM], w.BOOL
        u.IsWindow.argtypes = u.IsWindowVisible.argtypes = u.IsZoomed.argtypes = [w.HWND]
        u.GetWindowTextLengthW.argtypes = [w.HWND]
        u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        u.GetWindowThreadProcessId.restype = w.DWORD
        self._get = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
        self._set = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        self._get.argtypes, self._get.restype = [w.HWND, ctypes.c_int], ptr
        self._set.argtypes, self._set.restype = [w.HWND, ctypes.c_int, ptr], ptr
        u.SetParent.argtypes, u.SetParent.restype = [w.HWND, w.HWND], w.HWND
        u.GetParent.argtypes, u.GetParent.restype = [w.HWND], w.HWND
        u.SetWindowPos.argtypes = [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]
        u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
        u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
        u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.SetFocus.argtypes, u.SetFocus.restype = [w.HWND], w.HWND
        u.GetFocus.restype = w.HWND
        u.IsWindowEnabled.argtypes = [w.HWND]
        u.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
        u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], w.HWND
        u.IsChild.argtypes = [w.HWND, w.HWND]
        u.GetAsyncKeyState.argtypes, u.GetAsyncKeyState.restype = [ctypes.c_int], ctypes.c_short
        u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT,
                                          ctypes.POINTER(ctypes.c_size_t)]
        u.SendMessageTimeoutW.restype = ctypes.c_ssize_t
        k.OpenProcess.argtypes, k.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
        k.CloseHandle.argtypes = [w.HANDLE]
        k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]

    # -- looking

    def windows(self):
        """Every visible top-level window with a title, as `Win`."""
        c, u, out = self.c, self.u, []
        names = {}

        def each(hwnd, _):
            if u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
                hwnd = int(hwnd or 0)
                pid = self.pid(hwnd)
                if pid not in names:
                    names[pid] = self.exe(pid)
                out.append(Win(hwnd, pid, self.title(hwnd), self.cls(hwnd), names[pid]))
            return True

        u.EnumWindows(self._enum_type(each), 0)
        return out

    def title(self, hwnd):
        buf = self.c.create_unicode_buffer(1024)
        self.u.GetWindowTextW(hwnd, buf, 1024)
        return buf.value

    def cls(self, hwnd):
        buf = self.c.create_unicode_buffer(256)
        self.u.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def pid(self, hwnd):
        pid = self.w.DWORD(0)
        self.u.GetWindowThreadProcessId(hwnd, self.c.byref(pid))
        return pid.value

    def exe(self, pid):
        """The program's full path, or "" when Windows will not say (a process run as
        administrator will not, to one that is not)."""
        handle = self.k.OpenProcess(0x1000, False, pid)     # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ""
        try:
            size = self.w.DWORD(1024)
            buf = self.c.create_unicode_buffer(1024)
            ok = self.k.QueryFullProcessImageNameW(handle, 0, buf, self.c.byref(size))
            return buf.value if ok else ""
        finally:
            self.k.CloseHandle(handle)

    def alive(self, hwnd):
        return bool(self.u.IsWindow(hwnd))

    def responds(self, hwnd, ms=500):
        """Whether the window's thread answers a message within `ms` (WM_NULL, given up
        on if it hangs). SetParent and the style calls WAIT on that thread: asked of a
        window that does not answer, they hold this program until it does."""
        out = self.c.c_size_t(0)
        return bool(self.u.SendMessageTimeoutW(hwnd, 0, 0, 0, 0x0002, int(ms), self.c.byref(out)))

    def enabled(self, hwnd):
        return bool(self.u.IsWindowEnabled(hwnd))

    def over(self, hwnd):
        """Whether the mouse is over `hwnd` or a window inside it, with nothing on top."""
        pt = self.w.POINT()
        if not self.u.GetCursorPos(self.c.byref(pt)):
            return False
        under = int(self.u.WindowFromPoint(pt) or 0)
        return under == hwnd or bool(under and self.u.IsChild(hwnd, under))

    def left_down(self):
        return bool(self.u.GetAsyncKeyState(0x01) & 0x8000)

    def rect(self, hwnd):
        r = self.w.RECT()
        self.u.GetWindowRect(hwnd, self.c.byref(r))
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    def zoomed(self, hwnd):
        return bool(self.u.IsZoomed(hwnd))

    def parent(self, hwnd):
        return int(self.u.GetParent(hwnd) or 0)

    def focus(self):
        return int(self.u.GetFocus() or 0)

    def dpi(self, hwnd):
        """`(dots per inch, awareness in words)` of a window, or `(0, why)` where this
        Windows has not the calls (before Windows 10 1607)."""
        u, w, c = self.u, self.w, self.c
        try:
            u.GetDpiForWindow.argtypes = [w.HWND]
            u.GetWindowDpiAwarenessContext.argtypes = [w.HWND]
            u.GetWindowDpiAwarenessContext.restype = c.c_void_p
            u.GetAwarenessFromDpiAwarenessContext.argtypes = [c.c_void_p]
            u.GetAwarenessFromDpiAwarenessContext.restype = c.c_int
            u.AreDpiAwarenessContextsEqual.argtypes = [c.c_void_p, c.c_void_p]
            ctx = u.GetWindowDpiAwarenessContext(hwnd)
            word = AWARENESS.get(u.GetAwarenessFromDpiAwarenessContext(ctx), "not known")
            if u.AreDpiAwarenessContextsEqual(ctx, c.c_void_p(-4)):
                word = "per monitor v2"
            return int(u.GetDpiForWindow(hwnd)), word
        except (AttributeError, OSError) as e:
            return 0, f"not asked ({e})"

    # -- changing

    def style(self, hwnd, which=GWL_STYLE):
        return int(self._get(hwnd, which)) & 0xFFFFFFFF

    def set_style(self, hwnd, value, which=GWL_STYLE):
        # a style is 32 bits without a sign; the call takes a signed pointer-sized number
        self._set(hwnd, which, self.c.c_int32(value & 0xFFFFFFFF).value)

    def set_parent(self, hwnd, parent):
        """SetParent; the error number when it fails, else 0."""
        self.c.set_last_error(0)
        got = self.u.SetParent(hwnd, parent or None)
        return 0 if got else self.c.get_last_error()

    def frame_changed(self, hwnd):
        """Windows applies a changed frame style only on this (Microsoft Learn, SetWindowLong)."""
        self.u.SetWindowPos(hwnd, None, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED)

    def place(self, hwnd, x, y, w, h, show=False):
        flags = SWP_NOZORDER | SWP_NOACTIVATE | (SWP_SHOWWINDOW if show else 0)
        self.u.SetWindowPos(hwnd, None, int(x), int(y), int(w), int(h), flags)

    def restore(self, hwnd):
        self.u.ShowWindow(hwnd, SW_RESTORE)

    def show(self, hwnd, on):
        self.u.ShowWindow(hwnd, 8 if on else 0)         # SW_SHOWNA, SW_HIDE

    def set_focus(self, hwnd):
        return int(self.u.SetFocus(hwnd) or 0)

    def ask_close(self, hwnd):
        """Ask the window to close, as a click on its X does: VS Code then asks about
        unsaved edits itself. Never a kill."""
        return bool(self.u.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def restore(api, hwnd, was):
    """Make a docked window a top-level one again, as it was found: `was` is
    `(style, exstyle, rect, zoomed)`. SetParent's error number, 0 for none. The caller
    has made sure VS Code answers (`Win32.responds`): these calls wait on its thread."""
    style, exstyle, (x, y, w, h), _ = was
    err = api.set_parent(hwnd, 0)
    api.set_style(hwnd, style)                          # popup again after SetParent (Microsoft Learn, SetParent)
    api.set_style(hwnd, exstyle, GWL_EXSTYLE)
    api.frame_changed(hwnd)
    api.place(hwnd, x, y, w, h, show=True)
    return err


def api():
    """The Windows calls, or None off Windows."""
    return Win32() if sys.platform == "win32" else None


# ---------------------------------------------------------------- the pane

class DockPane(QWidget):
    """A pane that holds one VS Code window.

    `dock(hwnd)` takes a window in; `find(before, folder)` waits for the window a launch
    makes and docks it once it has settled; `hand_over()` and `adopt()` pass a held
    window from holder to holder. `said(text)` carries every step for a log;
    `docked(hwnd)` and `gone(why)` say when a window is held and when it is no longer.
    Giving a window back to the desktop is the session's (`restore`), at quit.
    """

    said = Signal(str)
    docked = Signal(int)
    gone = Signal(str)
    waiting = Signal(str)       # why the window found is not docked yet, in words for him

    FIND_LIMIT = 20.0       # seconds a launch may take before "no window came"
    ASK_LIMIT = 300.0       # seconds a found window may take to settle (a question of VS Code's to answer)
    CALM = 1.0              # seconds a found window must stay settled before it is docked
    SETTLE = 3.0            # seconds with no new window before one of his own is taken
    POLL = 100              # ms between looks for the window
    WATCH = 500             # ms between looks at a held window (closed? title? hung?)
    MOUSE = 30              # ms between looks for a press of the mouse over the held window

    def __init__(self, api=None, parent=None):
        super().__init__(parent)
        self.api = api
        self.hwnd = 0
        self.title = ""
        self._was = None            # (style, exstyle, rect, zoomed) as the window was found
        self._t0 = time.perf_counter()
        self._find = None
        self._calm, self._asked = None, False
        # NOT a native window of its own. A widget made native makes its ancestors and its
        # siblings native too, and in the toolkit's window that cascade broke the SQL tabs. The held window is a child
        # of the pane's TOP-LEVEL window, which is native already, placed over the pane's
        # rectangle and kept there (`_fit`, `_pressed`).
        self._placed = None
        self.setFocusPolicy(Qt.StrongFocus)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self.note = QLabel(self._idle_text(), self)
        self.note.setAlignment(Qt.AlignCenter)
        self.note.setWordWrap(True)
        self._lay.addWidget(self.note)
        self._poll = QTimer(self)
        self._poll.setInterval(self.POLL)
        self._poll.timeout.connect(self._look)
        self._watch = QTimer(self)
        self._watch.setInterval(self.WATCH)
        self._watch.timeout.connect(self._check)
        self._mouse = QTimer(self)
        self._mouse.setInterval(self.MOUSE)
        self._mouse.timeout.connect(self._pressed)
        self._down = False
        self._state = None          # (our window enabled, VS Code answers) as last said
        self.handed = 0

    def _idle_text(self):
        if self.api is None:
            return "Docking another program's window is Windows only."
        return "No VS Code window is docked."

    def say(self, text):
        self.said.emit(f"{time.perf_counter() - self._t0:8.3f}s  {text}")

    # -- waiting for the window a launch makes

    @property
    def looking(self):
        return self._poll.isActive()

    def find(self, before, folder):
        """Start looking for the window made since `before` (hwnds of his VS Code
        windows before the launch); docks it when found.

        It is docked only once the window has finished opening - its title names the
        folder, and it can be used (a question of VS Code's own, such as "Do you trust
        the authors of the files in this folder?", is answered) - and has stayed so for
        `CALM` seconds. A question VS Code asks while its window is docked belongs to the
        toolkit's window as far as Windows goes: the toolkit cannot be used until it is
        answered, and the question may open where he does not see it. Seen on the user's pc,
        Dec 9: docked 0.3 s after the launch, "neither of the windows respond"."""
        if self.api is None:
            self.say("not Windows: nothing to look for")
            return
        self._find = (set(before), folder, time.perf_counter())
        self._calm, self._asked = None, False
        self._poll.start()

    def _look(self):
        before, folder, t0 = self._find
        waited = time.perf_counter() - t0
        now = code_windows(self.api.windows())
        win, why = pick_window(before, now, folder, settled=waited >= self.SETTLE)
        if win is not None:
            name = _last(folder).lower()
            usable = self.api.enabled(win.hwnd)
            if not usable and not self._asked:
                self._asked = True
                self.say("VS Code is asking something of its own: waiting for it to be answered before docking")
                self.waiting.emit("VS Code is asking you something in its own window: answer it, and it docks here.")
            if not (usable and name in win.title.lower()):
                self._calm = None
                if waited < self.ASK_LIMIT:
                    return
                self._poll.stop()
                self.say(f"not docked after {self.ASK_LIMIT:.0f}s: usable {usable}, title \"{win.title}\"")
                self.gone.emit("VS Code's window was not docked: it never finished opening the folder.")
                return
            now_t = time.perf_counter()
            if self._calm is None:
                self._calm = now_t
            if now_t - self._calm < self.CALM:
                return
        if win is not None:
            self._poll.stop()
            self.say(f"window found after {waited:.2f}s: {why} - \"{win.title}\"")
            self.dock(win.hwnd)
        elif waited >= self.FIND_LIMIT:
            self._poll.stop()
            self.say(f"no window after {self.FIND_LIMIT:.0f}s: {why}")
            self.gone.emit(f"VS Code's window did not appear in {self.FIND_LIMIT:.0f} seconds ({why}).")

    # -- taking a window in

    def dock(self, hwnd):
        """Hold `hwnd` in the pane; True when held."""
        api = self.api
        if api is None or self.hwnd:
            return False
        if not api.alive(hwnd):
            self.say("that window is gone")
            return False
        t0 = time.perf_counter()
        if api.zoomed(hwnd):
            api.restore(hwnd)                   # a maximised window keeps its screen-sized frame as a child
            self.say("it was maximised: restored first")
        self._was = (api.style(hwnd), api.style(hwnd, GWL_EXSTYLE), api.rect(hwnd), api.zoomed(hwnd))
        self.title = api.title(hwnd)
        dpi, aware = api.dpi(hwnd)
        mine = self._host()
        my_dpi, my_aware = api.dpi(mine)
        self.say(f"VS Code's window: {dpi} dpi, {aware}; this pane: {my_dpi} dpi, {my_aware}")
        self.say(f"styles as found: style {self._was[0]:#010x}, exstyle {self._was[1]:#010x}, at {self._was[2]}")
        self.hwnd = int(hwnd)
        api.set_style(hwnd, child_style(self._was[0]))      # child before SetParent (Microsoft Learn, SetParent)
        err = api.set_parent(hwnd, mine)
        if err:
            api.set_style(hwnd, self._was[0])
            api.frame_changed(hwnd)
            self.hwnd, self._was = 0, None
            self.say(f"SetParent refused, Windows error {err}"
                     + (" (access denied: is one of the two run as administrator?)" if err == 5 else ""))
            self.gone.emit("Windows would not let VS Code's window be docked"
                           + (": is one of the two programs run as administrator?" if err == 5 else "."))
            return False
        api.frame_changed(hwnd)
        self.note.hide()
        self._fit(show=True)
        self.say(f"docked in {(time.perf_counter() - t0) * 1000:.0f}ms; "
                 f"parent is now {api.parent(hwnd):#x}, pane is {mine:#x}; "
                 f"style {api.style(hwnd):#010x}")
        self._watch.start()
        self._mouse.start()
        self._state = None
        self.docked.emit(self.hwnd)
        return True

    # -- a window already a child, passed from pane to pane

    def hand_over(self):
        """Let go of the held window WITHOUT giving it back: `(hwnd, was)` for another
        holder (`adopt`), the window left exactly as it is - a child of this pane until
        the taker's SetParent. `(0, None)` with nothing held, or a window that has gone."""
        hwnd, was = self.hwnd, self._was
        if not hwnd:
            return 0, None
        self._watch.stop()
        self._mouse.stop()
        self.hwnd, self._was, self.title = 0, None, ""
        self.note.setText(self._idle_text())
        self.note.show()
        if not self.api.alive(hwnd):
            return 0, None
        return hwnd, was

    def adopt(self, hwnd, was):
        """Hold a window that is already a child of another holder: `was` is how it was
        found on the desktop, kept for the day it is given back. True when held."""
        api = self.api
        if api is None or self.hwnd or not hwnd or not api.alive(hwnd):
            return False
        err = api.set_parent(hwnd, self._host())
        if err:
            self.say(f"SetParent refused on a window passed over, Windows error {err}")
            return False
        self.hwnd, self._was, self.title = int(hwnd), was, api.title(hwnd)
        self.note.hide()
        self._fit(show=True)
        self._watch.start()
        self._mouse.start()
        self._state = None
        self.docked.emit(self.hwnd)
        return True

    def _host(self):
        """The window the held one is made a child of: the pane's top-level window."""
        return int(self.window().winId())

    def _rect(self):
        """The pane's rectangle inside its top-level window, in that window's own pixels."""
        ratio = self.devicePixelRatioF()
        at = self.mapTo(self.window(), QPoint(0, 0))
        return (round(at.x() * ratio), round(at.y() * ratio),
                round(self.width() * ratio), round(self.height() * ratio))

    def _fit(self, show=False):
        """The child lies over the pane, wherever the pane is in its window."""
        if self.hwnd:
            self._placed = self._rect()
            self.api.place(self.hwnd, *self._placed, show)

    def showEvent(self, event):
        super().showEvent(event)
        if self.hwnd:
            self._fit(show=True)

    def hideEvent(self, event):
        if self.hwnd:
            self.api.show(self.hwnd, False)             # a child of the top-level window: hidden by hand
        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if event.reason() != Qt.MouseFocusReason:           # a click's hand-over is _pressed's
            self.give_focus("the pane took Qt's focus")

    def give_focus(self, why="asked"):
        """Hand the keyboard to VS Code: Qt knows nothing of the window, so it is ours to do."""
        if not self.hwnd:
            return
        got = self.api.set_focus(self.hwnd)
        self.handed += 1
        self.say(f"focus handed over ({why}): SetFocus returned {got:#x}, focus is now {self.api.focus():#x}")

    def _pressed(self):
        """A press of the mouse over the held window hands it the keyboard. Seen on the user's pc, Dec 8: a click in the docked VS Code left the keys with the toolkit's own
        focused control (a typed space pressed its "Start" button), because Qt is never
        told of a click in another program's window. So the press is looked for here."""
        if self.hwnd and self.isVisible() and self._rect() != self._placed:
            self._fit()                                 # the pane moved in its window (a divider, a pane opened)
        down = self.api.left_down()
        if down and not self._down and self.hwnd and self.isVisible():
            if self.api.over(self.hwnd):
                self.setFocus(Qt.MouseFocusReason)          # takes Qt's focus off the control that had it
                self.give_focus("a click in the pane")
        self._down = down

    # -- watching it

    def _check(self):
        api, hwnd = self.api, self.hwnd
        if not hwnd:
            return
        if not api.alive(hwnd):
            self.say("the docked window no longer exists (closed in VS Code, or VS Code ended)")
            self._forget("VS Code closed the window.")
            return
        title = api.title(hwnd)
        if title != self.title:
            self.title = title
            self.say(f"title: \"{title}\"")
        state = (api.enabled(self._host()), api.responds(hwnd, 200))
        if state != self._state:
            if self._state is not None or state != (True, True):
                self.say(f"this window can be used: {state[0]}; VS Code answers: {state[1]}"
                         + ("" if state[0] else "  (a question of VS Code's own is open over this window)"))
            self._state = state

    def _forget(self, why):
        self._watch.stop()
        self._mouse.stop()
        self.hwnd, self._was, self.title = 0, None, ""
        self.note.setText(self._idle_text())
        self.note.show()
        self.gone.emit(why)


# ---------------------------------------------------------------- one window for the program

FOLDER = "AC Toolkit editing"       # the folder the docked window has open; its name picks the window out
OFF = "ACTK_VSCODE"                 # set to "off": no docking offered (the suites' sandbox sets it)
LOG = "ACTK_VSCODE_LOG"             # names a file: every step of the docking is appended to it


class Session(QObject):
    """The ONE VS Code window the toolkit docks, shared by every pane that shows it (his
    scope: "one docked window switching file").

    A pane asks for the window when it is shown (`show_in`) and gives it up when it is
    hidden (`leaving`). Between panes the window is PARKED: a child of a window of the
    session's own that is never shown, so it is out of sight but still held. Parking at
    every hide is what keeps it safe: Qt hides a widget before it gives it another parent
    or closes its tab, so VS Code's window has always left a pane before Qt does anything
    to that pane's own window (a native window made again destroys its children).

    The window is started on first use, never before: nothing of VS Code runs until he
    presses a "VS Code" switch. As the program quits the window is given back as it was
    found and asked to close; VS Code asks about its own unsaved edits.
    """

    said = Signal(str)

    def __init__(self, api=None, exe=None, folder=None, run=None, parent=None):
        super().__init__(parent)
        self.api, self.exe = api, exe
        self._folder = folder
        self._run = run or self._popen
        self.holder = None          # the pane holding the window, or looking for it
        self.parked = None          # (hwnd, was) while no pane shows it
        self._park = None           # the never-shown window parked windows are children of
        self._after = {}            # pane -> what to do once it holds the window (open its file)
        self._wanted = None         # a pane shown while the launch was for another
        self._hooked = False

    @property
    def available(self):
        return self.api is not None and bool(self.exe) and os.environ.get(OFF) != "off"

    def folder(self):
        """The folder the docked window has open: the working copies live in it."""
        if self._folder is None:
            from core import settings
            self._folder = os.path.join(settings.data_dir("vscode"), FOLDER)
        self._settings(self._folder)                # makes the folder too
        return self._folder

    def _settings(self, folder):
        """VS Code's settings for the working folder ALONE (`.vscode/settings.json` inside
        it; none of his own settings is touched), written when they differ:

        - it saves by itself half a second after the typing stops, so what is typed in VS
          Code reaches the toolkit as typing in its own box does, and VS Code never holds
          text the toolkit has not seen. Seen on the user's pc, Dec 11, without it: closing the
          toolkit with text typed and not saved in VS Code either said nothing (VS Code's
          last window: it keeps the text silently and brings it back, stale, next time) or
          left VS Code's own question open in a window given back to the desktop;
        - a `.es` file is plain text, not JavaScript (VS Code's guess from the ending)."""
        import json
        want = {"files.autoSave": "afterDelay", "files.autoSaveDelay": 500,
                "files.associations": {"*.es": "plaintext"}}
        path = os.path.join(folder, ".vscode", "settings.json")
        try:
            with open(path, encoding="utf-8") as f:
                if json.load(f) == want:
                    return
        except (OSError, ValueError):
            pass
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(want, f, indent=4)
        except OSError as e:
            self.said.emit(f"VS Code's settings for the working folder could not be written: {e}")

    def _log(self, text):
        """Every step: said, and appended to the file `ACTK_VSCODE_LOG` names, if it names one."""
        self.said.emit(text)
        out = os.environ.get(LOG)
        if out:
            try:
                with open(out, "a", encoding="utf-8") as f:
                    f.write(f"{time.strftime('%H:%M:%S')}  {text}\n")
            except OSError:
                pass

    def _popen(self, args):
        try:
            subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=True)
            return True
        except OSError as e:
            self.said.emit(f"VS Code could not be started: {e}")
            return False

    def _hook(self, pane):
        if not self._hooked:
            self._hooked = True
            app = QApplication.instance()
            if app is not None:
                app.aboutToQuit.connect(self.shutdown)
        if not getattr(pane, "_session", None):
            pane._session = self
            pane.said.connect(self._log)
            pane.docked.connect(lambda _h, p=pane: self._held(p))
            pane.gone.connect(lambda _why, p=pane: self._lost(p))

    # -- a pane shown, a pane hidden

    def show_in(self, pane, then=None):
        """Put the window in `pane` (shown, and in its place). `then()` runs once the
        pane holds it - at once when it is already there, after the launch otherwise."""
        if not self.available:
            return False
        self._hook(pane)
        if then is not None:
            self._after[pane] = then
        if self.holder is pane:
            if pane.hwnd:
                self._held(pane)
            return True                                 # holding, or still looking: `then` waits
        if self.holder is not None:
            hwnd, was = self.holder.hand_over()
            if not hwnd and self.holder.looking:
                self._wanted = pane                     # a launch for another pane is not over yet
                return False
            self.holder = None
            if hwnd:
                self.parked = (hwnd, was)
        if self.parked is not None:
            hwnd, was = self.parked
            self.parked = None
            if self.api.alive(hwnd):
                self.holder = pane                      # before adopt: its `docked` runs what waits
                if pane.adopt(hwnd, was):
                    return True
                self.holder = None
        return self._start(pane)

    def _start(self, pane):
        """No window yet: one of his that already shows the folder, else a new one."""
        folder = self.folder()
        now = code_windows(self.api.windows())
        there = [w for w in now if FOLDER.lower() in w.title.lower()]
        self.holder = pane
        if len(there) == 1 and self.api.enabled(there[0].hwnd):
            pane.say(f"the folder is already open in a VS Code window: \"{there[0].title}\"")
            return pane.dock(there[0].hwnd)
        if not self._run(launch_args(self.exe, folder)):
            self.holder = None
            return False
        pane.say(f"started: {launch_args(self.exe, folder)}")
        pane.find({w.hwnd for w in now if w not in there}, folder)
        return True

    def _held(self, pane):
        if self.holder is pane and not pane.isVisible():
            # found while its pane was hidden: parked, and on to the pane shown since
            self.leaving(pane)
            wanted, self._wanted = self._wanted, None
            if wanted is not None and wanted.isVisible():
                self.show_in(wanted)
            return
        then = self._after.pop(pane, None)
        if then is not None:
            then()

    def _lost(self, pane):
        if self.holder is pane and not pane.hwnd:
            self.holder = None
        self._after.pop(pane, None)

    def leaving(self, pane):
        """`pane` is being hidden: park the window, if it holds it."""
        self._after.pop(pane, None)
        if self.holder is not pane:
            return
        hwnd, was = pane.hand_over()
        if not hwnd:
            if not pane.looking:
                self.holder = None
            return
        self.holder = None
        if self._park is None:
            self._park = QWidget()
            self._park.setAttribute(Qt.WA_NativeWindow, True)
            self._park.setWindowTitle("AC Toolkit: VS Code, parked")
        err = self.api.set_parent(hwnd, int(self._park.winId()))
        self._log(f"parked: SetParent error {err}")
        if err:
            self.said.emit(f"VS Code's window could not be parked, Windows error {err}")
        self.parked = (hwnd, was)

    # -- files

    def open(self, path, line=1, col=1):
        """Show `path` in the docked window: no `-r`, so VS Code picks the window that has
        the file's folder open - the docked one - and not whichever of his was used last."""
        if not self.available:
            return False
        self._log(f"open: {os.path.basename(path)}:{line}:{col}")
        return self._run(goto_args(self.exe, path, line, col))

    # -- the end

    def shutdown(self):
        """The program is quitting: the window back on the desktop as found, and asked to
        close. Never destroyed with a window of ours."""
        hwnd, was = (self.holder.hand_over() if self.holder is not None else (0, None))
        if not hwnd and self.parked is not None:
            hwnd, was = self.parked
        self.holder = self.parked = None
        if not hwnd or self.api is None or not self.api.alive(hwnd):
            return False
        if not self.api.responds(hwnd, 2000):
            # it would hold the quit for as long as VS Code's own question stands: leave the
            # window; it goes with ours, and VS Code keeps its unsaved text (hot exit)
            self.said.emit("VS Code does not answer: its window was not given back")
            return False
        restore(self.api, hwnd, was)
        self.api.ask_close(hwnd)
        return True


_session = None


def session():
    """The program's one docked VS Code window."""
    global _session
    if _session is None:
        on = api()
        _session = Session(on, find_code() if on else None)
    return _session

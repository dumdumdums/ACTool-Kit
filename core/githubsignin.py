"""The "Sign in to GitHub" window: through the browser first, or an access token pasted.

The toolkit is registered with GitHub as the GitHub
App "AC Toolkit" with its device flow turned on (`core/github.py` cites every call), so
the browser way needs nothing installed and no secret: GitHub gives a short code, he
types it on GitHub's own page in his browser, and the window, asking GitHub every few
seconds, finishes by itself.

The window:

* "Sign in with your browser" (bold), what to do in plain words, the code drawn large
  (it can be selected), "Copy code" and "Open GitHub in my browser" (which opens the
  address GitHub gave with the code, and nothing else), and a line for what is
  happening. Asking for the code starts as the window opens: he pressed "Sign in to
  GitHub…" for it. When a code runs out, he presses Cancel on GitHub's page, or GitHub
  cannot be reached, the line says so and "Get a new code" appears.
* Signed in: GitHub is asked where the app is installed (GET /user/installations): a
  browser sign-in reaches only the repos he has let AC Toolkit use. With none, the
  window stays open, says so, and offers "Choose which repos AC Toolkit may use…"
  (the app's install page, in his browser) and "Done"; otherwise it closes and `said`
  names who and what the app may use.
* "Use an access token instead" shows the old way, unchanged beneath it: "Paste an
  access token", what the token needs, the box (its letters hidden as a password's
  are), "Sign in". A grey line says where the sign-in is kept, and "Cancel" closes the
  window, stopping the browser way at once.

Rows of buttons wrap (`core.roomy.Flow`: Windows draws words about twice as wide).

Every request is off the window thread: `_Device` asks for the code and then polls,
waiting `interval` seconds between polls (more after `slow_down`) through `PAUSE`,
which Cancel wakes at once; `_Check` checks a pasted token. One check at a time; a
result is taken only while the window is open and only from the window's current
thread (each signal carries the thread that sent it). No thread is let go until it
has been waited for: each is kept in `_LIVE` until it finishes, and the application's
`aboutToQuit` waits for any still running (a QThread destroyed while running ends the
process). A test replaces `PAUSE` and `CLOCK` to count the waits without waiting, and
`OPEN`, so no browser is opened.

A token is in the box or the request, then where the store keeps it, and nowhere
else: never in a label, a tooltip, the status line, the settings or a log; the box is
emptied once the window closes, and a thread drops what it held as soon as it is done.
"""
import threading
import time

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QDialog, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from core import github, theme
from core import gcwindow
from core.roomy import Flow, loose, one_line, wrapping_row

TITLE = "Sign in to GitHub"
BROWSER_HEADING = "Sign in with your browser"
HOW = ("GitHub gives you a short code. Press Open GitHub in my browser, sign in to GitHub there "
       "if it asks, type the code where GitHub asks for it, and allow AC Toolkit when GitHub asks. "
       "Then come back here: this window finishes by itself.")
COPY, OPEN_GITHUB, NEW_CODE = "Copy code", "Open GitHub in my browser", "Get a new code"
ASKING = "Asking GitHub for a code…"
WAITING = "Waiting for you to type the code on GitHub… The code works for {minutes} minutes."
COPIED = "The code is copied: paste it on GitHub's page."
CHOOSE = "Choose which repos AC Toolkit may use…"
DONE = "Done"
INSTALL_NEEDED = ("You are signed in as {login}. One more step: GitHub lets AC Toolkit use only the repos "
                  "you choose, and none are chosen yet. Press Choose which repos AC Toolkit may use…, "
                  "pick All repositories or only the ones your projects will use, and press Install on "
                  "GitHub's page. You can do this later from the GitHub menu too.")
TOKEN_INSTEAD = "Use an access token instead"
HEADING = "Paste an access token"
NEEDS = ("Make one on GitHub: your picture ▸ Settings ▸ Developer settings ▸ "
         "Personal access tokens ▸ Fine-grained tokens ▸ Generate new token "
         '(<a href="https://github.com/settings/personal-access-tokens/new">open that page</a>). '
         "Repository access: only the repositories your projects will use. Permissions: "
         "Contents, Read and write (Metadata, read-only, comes with it). Signing in itself "
         "needs no permission.")
# one line under NEEDS: what a token may not do, and the way on
NOT_MAKE = "A token may not be able to make a repo; then use “Upload to a repo you made…”."
SIGN_IN, CANCEL = "Sign in", "Cancel"
OPEN_LETTERS = 60          # how wide the window opens, in letters of its font
CHECKING = "Checking the token with GitHub…"
KEPT = "The sign-in is kept {where}; never in a project, the settings or the repo."

# what a browser sign-in may reach, said after it
REACH_ALL = "all of {account}'s repos"
REACH_SOME = "the repos of {account} you chose"
REACH_SAID = " AC Toolkit may use {what}; to change that: GitHub ▸ " + CHOOSE
REACH_UNKNOWN = " Which repos AC Toolkit may use could not be checked: {why}"
# a repo step that failed on a repo outside what a browser sign-in reaches (core/githubsync.py)
REACH_ONLY = ("You signed in through your browser, so AC Toolkit can reach only the repos you have let it "
              "use on GitHub")
ADD_THERE = "add it there (or choose All repositories)"
OUTSIDE = (REACH_ONLY + ", and {repo} is probably not one of them. Press " + CHOOSE + ", " + ADD_THERE
           + ", and try again.")
# under the list of Attach to a repo… and Upload to a repo you made…: OUTSIDE's own words
LISTED_ONLY = REACH_ONLY + ", and only those are listed. For another, press " + CHOOSE + " and " + ADD_THERE + "."

# GitHub refused to make a repo (core/githubsync.py NO_MAKE): what was missing, in words for
# someone who is not a programmer, each permission as GitHub documents it (core/github.py).
MAKE_WHY_TOKEN = (
    "GitHub does not say why it refused. You signed in with an access token, and making a repo needs "
    "the token to have one of these permissions, set to Read and write: Administration or Repository "
    "creation (under Repository permissions). On GitHub, tokens are at your picture ▸ Settings ▸ "
    "Developer settings ▸ Personal access tokens ▸ Fine-grained tokens. (A classic token needs the "
    "repo scope instead, or public_repo for a public repo.)")
MAKE_WHY_BROWSER = (
    "GitHub does not say why it refused. You signed in through your browser, so it is AC Toolkit's app "
    "that was refused. Making a repo needs the app to have one of these permissions, set to Read and "
    "write: Administration or Repository creation (under Repository permissions). If you registered "
    "the app: your picture ▸ Settings ▸ Developer settings ▸ GitHub Apps ▸ Edit ▸ Permissions & "
    "events. After you change them, GitHub asks the account that installed the app to approve the "
    "change, and until it does, nothing changes.")
MAKE_BROWSER_INSTEAD = (
    "Or sign in through your browser instead, which uses AC Toolkit's own app, set up to make repos: "
    "GitHub ▸ Sign out, then GitHub ▸ Sign in to GitHub….")
MAKE_BY_HAND = (
    "Or make the repo yourself and carry straight on: press {make}, make it there (a README is not "
    "needed), come back, and press {into}; its name is filled in for you.")
MAKE_ON_GITHUB = "Make the repo on GitHub…"
UPLOAD_INTO = "Upload to the repo I made…"


def make_refused_text(error, way):
    """The window's words: what happened, what was missing for this way of signing in, and
    the ways on."""
    parts = [error, MAKE_WHY_BROWSER if way == "browser" else MAKE_WHY_TOKEN]
    parts.append(MAKE_BY_HAND.format(make=MAKE_ON_GITHUB, into=UPLOAD_INTO))
    if way != "browser":
        parts.append(MAKE_BROWSER_INSTEAD)
    return "\n\n".join(parts)


def _pause(seconds, stop):
    """Wait `seconds`, or less if `stop` is set: True when stopped."""
    return stop.wait(seconds)


PAUSE = _pause           # a test replaces these two to count the waits without waiting
CLOCK = time.monotonic
OPEN = QDesktopServices.openUrl   # and this, so no browser opens


def open_install():
    """The "AC Toolkit" app's install page, in his browser: where he chooses its repos."""
    OPEN(QUrl(github.INSTALL))


def reach_what(installs, login):
    """What a browser sign-in may reach, in REACH_ALL / REACH_SOME's words ("" for nothing)."""
    mine = sorted(installs or (), key=lambda i: (i["account"] != login, i["account"]))
    return "; ".join((REACH_ALL if i["selection"] == "all" else REACH_SOME).format(account=i["account"] or login)
                     for i in mine)


def reach_words(installs, login):
    """What a browser sign-in may reach, as said after it: "" for nothing installed."""
    if not installs:
        return ""
    return REACH_SAID.format(what=reach_what(installs, login))


_LIVE = set()            # every thread still running: let go of once finished
_quit_hooked = False


def _wait_all():
    for thread in list(_LIVE):
        if hasattr(thread, "stop"):
            thread.stop()
        thread.wait()
        _LIVE.discard(thread)


def _hook_quit():
    global _quit_hooked
    app = QApplication.instance()
    if app is not None and not _quit_hooked:
        app.aboutToQuit.connect(_wait_all)
        _quit_hooked = True


class _Check(QThread):
    """One check of one token: `done(who and token, or None; sentence)`."""
    done = Signal(object, str)

    def __init__(self, service, token):
        super().__init__()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._service, self._token = service, token

    def run(self):
        token, self._token = self._token, None
        try:
            who = self._service.check(token)
        except github.GitHubError as err:
            self.done.emit(None, str(err))
            return
        except Exception as err:                       # never the token: only the kind
            self.done.emit(None, f"The check failed ({type(err).__name__}): try again.")
            return
        self.done.emit((who, token), "")


class _Device(QThread):
    """One browser sign-in: a code asked for (`coded(self, DeviceCode)`), then GitHub asked
    about it no faster than it allows until it says yes, no, or the code ran out
    (`ended(self, (Who, Tokens, installations or None, a sentence) or None, sentence,
    whether a new code may help)`). `stop()` ends it at once, emitting nothing more that
    the window takes."""
    coded = Signal(object, object)
    ended = Signal(object, object, str, bool)

    def __init__(self, service):
        super().__init__()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._service = service
        self._stop = threading.Event()
        self.waits = []                    # every wait between polls, in seconds

    def stop(self):
        self._stop.set()

    def run(self):
        client = self._service.client
        try:
            code = client.device_code()
        except github.GitHubError as err:
            return self.ended.emit(self, None, str(err), not isinstance(err, github.FlowOff))
        except Exception as err:
            return self.ended.emit(self, None, f"The sign-in failed ({type(err).__name__}): try again.", True)
        self.coded.emit(self, code)
        interval = code.interval
        deadline = CLOCK() + code.expires_in
        while True:
            self.waits.append(interval)
            if PAUSE(interval, self._stop):
                return
            if CLOCK() >= deadline:
                return self.ended.emit(self, None, github.EXPIRED, True)
            try:
                kind, got = client.poll(code.device_code)
            except github.GitHubError as err:
                return self.ended.emit(self, None, str(err), not isinstance(err, github.FlowOff))
            except Exception as err:
                return self.ended.emit(self, None, f"The sign-in failed ({type(err).__name__}): try again.", True)
            if kind == "granted":
                break
            if kind == "slow_down":
                interval = got if got and got > interval else interval + 5
        tokens = got
        try:
            who = self._service.check(tokens.access)
        except github.GitHubError as err:
            return self.ended.emit(self, None, str(err), True)
        try:
            installs, note = client.installations(tokens.access), ""
        except github.GitHubError as err:
            installs, note = None, str(err)
        self.ended.emit(self, (who, tokens, installs, note), "", False)


class _Keeper(QObject):
    """Lives on the window thread: a thread's `finished` is heard here, queued, so the
    thread is waited for (it returns at once) from outside itself, then let go."""

    @Slot()
    def reap(self):
        thread = self.sender()
        if thread is not None:
            thread.wait()
            _LIVE.discard(thread)


_keeper = None


def _the_keeper():
    global _keeper
    if _keeper is None:
        _keeper = _Keeper()
    return _keeper


def _start(thread):
    _hook_quit()
    thread.finished.connect(_the_keeper().reap)
    _LIVE.add(thread)
    thread.start()


def _wrapped(text, bold=False):
    label = loose(QLabel(text))
    label.setWordWrap(True)
    if bold:
        f = label.font()
        f.setBold(True)
        label.setFont(f)
    return label


class SignIn(QDialog):
    """`service` is the `github` service (`core/githubuse.py`). After a sign-in the window
    closes accepted, and `said` holds what to tell (who is signed in, and how)."""

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.service = service
        self.said = ""
        self.device_thread = None
        self.device_code = None
        lay = QVBoxLayout(self)
        # ---- the browser, first
        lay.addWidget(_wrapped(BROWSER_HEADING, bold=True))
        lay.addWidget(_wrapped(HOW))
        self.code = QLabel("…")
        f = self.code.font()
        f.setPointSizeF(f.pointSizeF() * 2)
        f.setBold(True)
        self.code.setFont(f)
        self.code.setAlignment(Qt.AlignCenter)
        self.code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.code)
        row = QWidget()
        flow = Flow(row)
        self.copy_btn = QPushButton(COPY)
        self.copy_btn.clicked.connect(lambda _c=False: self.copy_code())
        self.open_btn = QPushButton(OPEN_GITHUB)
        self.open_btn.clicked.connect(lambda _c=False: self.open_github())
        self.again_btn = QPushButton(NEW_CODE)
        self.again_btn.clicked.connect(lambda _c=False: self.new_code())
        for b in (self.copy_btn, self.open_btn, self.again_btn):
            b.setAutoDefault(False)
            flow.addWidget(b)
        lay.addWidget(row)
        self.browser_status = _wrapped("")
        lay.addWidget(self.browser_status)
        self.install_btn = QPushButton(CHOOSE)
        self.install_btn.setAutoDefault(False)
        self.install_btn.clicked.connect(lambda _c=False: open_install())
        lay.addWidget(self.install_btn)
        # ---- the token, second, behind its own button
        self.token_btn = QPushButton(TOKEN_INSTEAD)
        self.token_btn.setAutoDefault(False)
        self.token_btn.clicked.connect(lambda _c=False: self.use_token())
        lay.addWidget(self.token_btn)
        self.token_part = QWidget()
        tlay = QVBoxLayout(self.token_part)
        tlay.setContentsMargins(0, 0, 0, 0)
        tlay.addWidget(_wrapped(HEADING, bold=True))
        self.needs = _wrapped(NEEDS)
        self.needs.setOpenExternalLinks(True)
        tlay.addWidget(self.needs)
        self.not_make = _wrapped(NOT_MAKE)
        tlay.addWidget(self.not_make)
        self.box = QLineEdit()
        self.box.setEchoMode(QLineEdit.Password)
        self.box.setPlaceholderText("github_pat_…")
        self.box.setMinimumWidth(120)
        self.box.returnPressed.connect(self.sign_in)
        tlay.addWidget(self.box)
        self.status = _wrapped(service.note())
        tlay.addWidget(self.status)
        self.sign_in_btn = QPushButton(SIGN_IN)
        self.sign_in_btn.setAutoDefault(False)
        self.sign_in_btn.clicked.connect(lambda _c=False: self.sign_in())
        tlay.addWidget(self.sign_in_btn, 0, Qt.AlignLeft)
        lay.addWidget(self.token_part)
        # ---- where it is kept, and the way out
        self.kept = _wrapped(KEPT.format(where=service.where()))
        theme.secondary(self.kept)
        lay.addWidget(self.kept)
        self.done_btn = QPushButton(DONE)
        self.done_btn.clicked.connect(lambda _c=False: self.accept())
        self.cancel_btn = QPushButton(CANCEL)
        self.cancel_btn.clicked.connect(lambda _c=False: self.reject())
        lay.addWidget(wrapping_row(self.done_btn, self.cancel_btn))
        # parts hidden once they have their parent
        for w in (self.again_btn, self.install_btn, self.token_part, self.done_btn):
            w.setVisible(False)
        self.copy_btn.setEnabled(False)
        self.open_btn.setEnabled(False)
        # opens about 60 letters wide, the lines under it as tall as they wrap to (its
        # labels are loose, so left alone it opened a tall column 200 wide); never wider
        # than the screen it opens on
        width = self.fontMetrics().averageCharWidth() * OPEN_LETTERS
        screen = (parent.screen() if parent is not None else None) or QApplication.primaryScreen()
        if screen is not None:
            width = min(width, screen.availableGeometry().width() - 40)
        self.opened_width = max(width, self.minimumSizeHint().width())
        self._fit()
        self.new_code()

    def _fit(self):
        width = max(self.width() if self.isVisible() else self.opened_width, self.minimumSizeHint().width())
        lay = self.layout()
        self.resize(width, max(lay.totalHeightForWidth(width), self.minimumSizeHint().height()))

    # ---- the browser ------------------------------------------------------------------
    def new_code(self):
        """Ask GitHub for a code, on a thread; any earlier one is stopped and dropped."""
        if self.device_thread is not None:
            self.device_thread.stop()
        self.device_code = None
        self.code.setText("…")
        self.copy_btn.setEnabled(False)
        self.open_btn.setEnabled(False)
        self.again_btn.setVisible(False)
        self.browser_status.setText(ASKING)
        thread = _Device(self.service)
        thread.coded.connect(self._coded)
        thread.ended.connect(self._ended)
        self.device_thread = thread
        _start(thread)

    def _current(self, thread):
        return thread is self.device_thread and self.isVisible()

    def _coded(self, thread, code):
        if not self._current(thread):
            return
        self.device_code = code
        self.code.setText(code.user_code)
        self.copy_btn.setEnabled(True)
        self.open_btn.setEnabled(True)
        self.browser_status.setText(WAITING.format(minutes=max(1, code.expires_in // 60)))

    def copy_code(self):
        if self.device_code is not None:
            QApplication.clipboard().setText(self.device_code.user_code)
            self.browser_status.setText(COPIED + " " + WAITING.format(
                minutes=max(1, self.device_code.expires_in // 60)))

    def open_github(self):
        """The address GitHub gave with the code, in his browser; nothing else."""
        if self.device_code is not None:
            OPEN(QUrl(self.device_code.uri))

    def _ended(self, thread, got, said, again):
        if not self._current(thread):
            return                                     # an older code's, or the window closed
        self.device_thread = None
        if got is None:
            self.device_code = None
            self.code.setText("…")
            self.copy_btn.setEnabled(False)
            self.open_btn.setEnabled(False)
            self.browser_status.setText(said)
            self.again_btn.setVisible(again)
            self._fit()
            return
        who, tokens, installs, note = got
        kept = self.service.keep_browser(who, tokens)
        if installs is not None:
            self.service.set_reach(installs)           # kept, so the pane's step 2 needs no call
        self.said = (f"Signed in to GitHub as {who.text()}, through your browser."
                     + (" " + kept if kept else ""))
        if installs is None:
            self.said += REACH_UNKNOWN.format(why=note)
            return self.accept()
        if installs:
            self.said += reach_words(installs, who.login)
            return self.accept()
        # signed in, but the app may use nothing yet: say so here, and offer the way
        for w in (self.copy_btn, self.open_btn, self.again_btn, self.token_btn, self.token_part,
                  self.cancel_btn):
            w.setVisible(False)
        self.code.setText("✓")
        self.browser_status.setText(INSTALL_NEEDED.format(login=who.login))
        self.install_btn.setVisible(True)
        self.done_btn.setVisible(True)
        self.done_btn.setDefault(True)
        self._fit()

    # ---- the token ----------------------------------------------------------------------
    def use_token(self):
        self.token_btn.setVisible(False)
        self.token_part.setVisible(True)
        self.sign_in_btn.setDefault(True)
        self.box.setFocus()
        self._fit()

    def sign_in(self):
        if not self.sign_in_btn.isEnabled():
            return
        try:
            token = github.clean_token(self.box.text())
        except github.GitHubError as err:
            self.status.setText(str(err))
            return
        self.box.setEnabled(False)
        self.sign_in_btn.setEnabled(False)
        self.status.setText(CHECKING)
        _hook_quit()
        thread = _Check(self.service, token)
        thread.done.connect(self._checked)
        thread.finished.connect(_the_keeper().reap)
        _LIVE.add(thread)
        self.check_thread = thread
        thread.start()

    def _checked(self, got, said):
        if not self.isVisible():
            return                                     # the window was closed meanwhile
        self.box.setEnabled(True)
        self.sign_in_btn.setEnabled(True)
        if got is None:
            self.status.setText(said)
            self.box.setFocus()
            return
        who, token = got
        note = self.service.keep(who, token)
        self.said = f"Signed in to GitHub as {who.text()}." + (" " + note if note else "")
        self.accept()

    def done(self, result):
        self.box.clear()
        if self.device_thread is not None:
            self.device_thread.stop()                  # Cancel stops the browser way at once
            self.device_thread = None
        self.device_code = None
        super().done(result)


def _open_at(window, letters, row):
    """Open `window` `letters` wide, wider where its buttons need more to stand on one line, and never wider
    than its screen (there the buttons go on to a second line)."""
    lay = window.layout()
    edges = lay.contentsMargins()
    width = max(window.fontMetrics().averageCharWidth() * letters, one_line(row) + edges.left() + edges.right())
    screen = window.screen() or QApplication.primaryScreen()
    if screen is not None:
        width = min(width, screen.availableGeometry().width() - 40)
    width = max(width, window.minimumSizeHint().width())
    window.resize(width, max(lay.totalHeightForWidth(width), window.minimumSizeHint().height()))


class Reach(QDialog):
    """A repo step that failed, with a browser sign-in, on a repo it probably cannot reach:
    what went wrong, why it is likely, and the way to let AC Toolkit use that repo."""

    def __init__(self, title, text, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        lay = QVBoxLayout(self)
        self.text = _wrapped(text)
        lay.addWidget(self.text)
        self.choose_btn = QPushButton(CHOOSE)
        self.choose_btn.clicked.connect(lambda _c=False: (open_install(), self.accept()))
        self.close_btn = QPushButton("Close")
        self.close_btn.setDefault(True)
        self.close_btn.clicked.connect(lambda _c=False: self.reject())
        row = wrapping_row(self.choose_btn, self.close_btn)
        lay.addWidget(row)
        _open_at(self, 50, row)


class MakeRefused(QDialog):
    """GitHub refused to make a repo: what was missing, a button that opens GitHub's own
    new-repo page with the name and visibility already chosen (the window stays, for him
    to come back to), and a button that goes straight on into "Upload to a repo you made…"
    (the window closes accepted: `go_on`)."""

    def __init__(self, error, way, name, private, parent=None):
        super().__init__(parent)
        self.setWindowTitle("No repo was made")
        self.go_on = False
        self.url = github.new_repo_url(name, private)
        lay = QVBoxLayout(self)
        self.text = _wrapped(make_refused_text(error, way))
        lay.addWidget(self.text)
        self.make_btn = QPushButton(MAKE_ON_GITHUB)
        self.make_btn.clicked.connect(lambda _c=False: OPEN(QUrl(self.url)))
        self.into_btn = QPushButton(UPLOAD_INTO)
        self.into_btn.clicked.connect(lambda _c=False: self.carry_on())
        self.close_btn = QPushButton("Close")
        self.close_btn.setDefault(True)
        self.close_btn.clicked.connect(lambda _c=False: self.reject())
        row = wrapping_row(self.make_btn, self.into_btn, self.close_btn)
        lay.addWidget(row)
        _open_at(self, OPEN_LETTERS, row)

    def carry_on(self):
        self.go_on = True
        self.accept()

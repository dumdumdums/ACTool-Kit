"""The windows of a project's GitHub repo, and the thread every step runs on.

`core/githubsync.py` does the work and knows no Qt; this module shows it. Every step
that asks GitHub anything, reads a whole folder or writes one runs on a thread of its
own (`Runner`), never the window thread: a project of 2,000 files is thousands of
requests, and GitHub may be slow or not there. A `Progress` window shows what the step
is doing, how far it is and a Cancel that stops it at the next request (an Upload
stopped before its last request has changed nothing on GitHub). One step at a time:
the window is modal.

A thread is never let go until it has been waited for: each `Runner` is kept in
`_LIVE` until it finishes, and the application's `aboutToQuit` cancels and waits for
any still running (a QThread destroyed while running ends the process), as the
sign-in window's check is kept (`core/githubsignin.py`).

The words, all: the Upload window lists the files that differ from
GitHub with a tick each, all ticked ("ticks to leave a file out", his), a box for the
note ("a note he types", his) and "Upload" / "Cancel"; the new repo window has the
repo's name and "Make it public" unticked ("Default to private", his).

History (`core/githubhistory.py`): `HistoryWindow` lists the uploads and the files the
one picked changed, with "History of this file…" and "Restore the whole project to this
upload…"; `FileHistoryWindow` lists one file's versions and shows the lines that differ
from the folder's copy, each with its sign and colour, with "Restore this version". Both
ask the Project panel (their `host`) to run every request on a thread and to restore;
neither writes anything itself.

The repo of Attach to a repo… and Upload to a repo you made… (`RepoPicker`): the repos his
sign-in reaches, newest pushed first, with a filter above them, and under them the line to
write one in, as the question used to ask it. The list is asked of GitHub on a `Runner` of
its own once the window shows, so the line can be used while GitHub answers, is slow or
fails; closing the window cancels the asking. A repo already one of his projects' is shown
greyed with that project's name and cannot be picked; picking a row writes it into the
line, and the line is what the window gives back, parsed as before by the step.

Attach to a repo… into a project whose folder already holds files (`CompareWindow`): the
files in three groups with their counts - only in the user's folder, only in the repo, different in
both - and "Keep my folder", "Take the repo's" and Cancel. It only shows what the step's
thread compared (`githubsync.compare`) and gives back the choice; it writes nothing.

Base ACE updates (`core/baseupdate.py`): `BaseAceWindow` says what the check found and
offers "Update Base ACE"; the check and the update run under `Progress` like any step.
"""
from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from core import github, githubhistory, githubsignin, githubsync
from core import gcwindow
from core.roomy import Flow, loose

OPEN_LETTERS = 64                  # how wide the windows open, in letters

_LIVE = set()
_quit_hooked = False


def _wait_all():
    for runner in list(_LIVE):
        runner.job.cancel()
        runner.wait()
        _LIVE.discard(runner)


def _hook_quit():
    global _quit_hooked
    app = QApplication.instance()
    if app is not None and not _quit_hooked:
        app.aboutToQuit.connect(_wait_all)
        _quit_hooked = True


class Runner(QThread):
    """Runs `work(job)` on its own thread: `told(text, done, total)` as it goes, then
    `ended(result, error sentence)` - the sentence empty on success."""
    told = Signal(str, int, int)
    ended = Signal(object, str)

    def __init__(self, work):
        super().__init__()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._work = work
        self.job = githubsync.Job(lambda text, done, total: self.told.emit(text, done, total))

    def run(self):
        work, self._work = self._work, None
        try:
            got = work(self.job)
        except github.GitHubError as err:
            self.ended.emit(None, str(err))
            return
        except Exception as err:                      # never a token: only the kind
            self.ended.emit(None, f"The step failed ({type(err).__name__}): nothing more was done.")
            return
        self.ended.emit(got, "")


class _Keeper(QObject):
    @Slot()
    def reap(self):
        runner = self.sender()
        if runner is not None:
            runner.wait()
            _LIVE.discard(runner)


_keeper = None


def _the_keeper():
    global _keeper
    if _keeper is None:
        _keeper = _Keeper()
    return _keeper


def _width(window, parent):
    width = window.fontMetrics().averageCharWidth() * OPEN_LETTERS
    screen = (parent.screen() if parent is not None else None) or QApplication.primaryScreen()
    if screen is not None:
        width = min(width, screen.availableGeometry().width() - 40)
    return max(width, window.minimumSizeHint().width())


class Progress(QDialog):
    """A step on its thread: what it is doing, a bar, and Cancel. `go()` starts it (exec
    does); once `over`, `got` and `error` say how it ended, and the window closes
    accepted (success) or rejected."""

    def __init__(self, title, work, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.got, self.error, self.over = None, "", False
        self.runner = None
        self._work = work
        lay = QVBoxLayout(self)
        self.line = loose(QLabel("Starting…"))
        self.line.setWordWrap(True)
        lay.addWidget(self.line)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        lay.addWidget(self.bar)
        row = QWidget()
        flow = Flow(row)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(lambda _c=False: self.stop())
        flow.addWidget(self.cancel_btn)
        lay.addWidget(row)
        self.resize(_width(self, parent), self.sizeHint().height())

    def go(self):
        if self.runner is not None:
            return
        _hook_quit()
        self.runner = Runner(self._work)
        self.runner.told.connect(self._told)
        self.runner.ended.connect(self._ended)
        self.runner.finished.connect(_the_keeper().reap)
        _LIVE.add(self.runner)
        self.runner.start()

    def exec(self):
        self.go()
        return super().exec()

    def stop(self):
        """Cancel: the step stops at its next request; the window closes when it has."""
        if self.runner is not None and not self.over:
            self.runner.job.cancel()
            self.line.setText("Stopping…")
            self.cancel_btn.setEnabled(False)

    def reject(self):                  # Escape or the window's close: the same as Cancel
        if self.over:
            return super().reject()
        self.stop()

    def _told(self, text, done, total):
        self.line.setText(text)
        if total > 0:
            self.bar.setRange(0, total)
            self.bar.setValue(done)

    def _ended(self, got, error):
        self.got, self.error, self.over = got, error, True
        self.done(QDialog.Rejected if error else QDialog.Accepted)


class UploadWindow(QDialog):
    """The files that differ from GitHub, each with a tick (untick to leave it out), and
    the note. Accepted: `chosen()` and `note()`."""

    def __init__(self, repo, changes, left=(), parent=None, first=""):
        super().__init__(parent)
        self.setWindowTitle(f"Upload to {repo}")
        self.changes = list(changes)
        lay = QVBoxLayout(self)
        head = loose(QLabel(f"{len(self.changes)} file(s) differ from what {repo} holds. Untick a file to "
                            "leave it out of this version."))
        head.setWordWrap(True)
        lay.addWidget(head)
        self.first = None
        if first:                    # a repo with no commit: what is made in it first
            self.first = loose(QLabel(first))
            self.first.setWordWrap(True)
            lay.addWidget(self.first)
        self.files = QListWidget()
        for ch in self.changes:
            item = QListWidgetItem(ch.text())
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.files.addItem(item)
        lay.addWidget(self.files, 1)
        self.left_note = None
        if left:
            self.left_note = loose(QLabel("Not sent: " + "; ".join(left)))
            self.left_note.setWordWrap(True)
            lay.addWidget(self.left_note)
        lay.addWidget(QLabel("What changed (kept with this version):"))
        self.note_box = QLineEdit()
        self.note_box.setPlaceholderText("for example: added the harbour guards")
        lay.addWidget(self.note_box)
        self.status = loose(QLabel(""))
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QWidget()
        flow = Flow(row)
        self.upload_btn = QPushButton("Upload")
        self.upload_btn.setDefault(True)
        self.upload_btn.clicked.connect(lambda _c=False: self.take())
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(lambda _c=False: self.reject())
        flow.addWidget(self.upload_btn)
        flow.addWidget(cancel)
        lay.addWidget(row)
        self.resize(_width(self, parent), self.sizeHint().height())

    def chosen(self):
        return [ch for i, ch in enumerate(self.changes) if self.files.item(i).checkState() == Qt.Checked]

    def note(self):
        return self.note_box.text().strip()

    def take(self):
        if not self.note():
            self.status.setText(githubsync.NO_NOTE)
            self.note_box.setFocus()
            return
        if not self.chosen():
            self.status.setText("Every file is unticked: tick at least one to upload.")
            return
        self.accept()


class NewRepoWindow(QDialog):
    """A new repo's name and whether it is public (private unless ticked)."""

    def __init__(self, project_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Upload to a new repo")
        lay = QVBoxLayout(self)
        head = loose(QLabel(f"A new repo on GitHub for {project_name}, under your account. Every file of the "
                            "project goes up as its first version."))
        head.setWordWrap(True)
        lay.addWidget(head)
        lay.addWidget(QLabel("Name of the repo:"))
        self.name_box = QLineEdit(githubsync.repo_name_for(project_name))
        lay.addWidget(self.name_box)
        self.public = QCheckBox("Make it public (anyone can see it); unticked, only you and those you add can")
        self.public.setChecked(False)
        lay.addWidget(self.public)
        self.status = loose(QLabel(""))
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QWidget()
        flow = Flow(row)
        ok = QPushButton("Make the repo")
        ok.setDefault(True)
        ok.clicked.connect(lambda _c=False: self.take())
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(lambda _c=False: self.reject())
        flow.addWidget(ok)
        flow.addWidget(cancel)
        lay.addWidget(row)
        self.resize(_width(self, parent), self.sizeHint().height())

    def name(self):
        return self.name_box.text().strip()

    def private(self):
        return not self.public.isChecked()

    def take(self):
        if githubsync.repo_name_for(self.name()) != self.name():
            self.status.setText("A repo's name has letters, digits, dots and dashes only (no spaces or "
                                f"underscores): for example {githubsync.repo_name_for(self.name())}.")
            return
        self.accept()


# ---- Attach into a project with files -------
KEEP_MINE, TAKE_THEIRS = "Keep my folder", "Take the repo's"
ONLY_HERE, ONLY_REPO, DIFFERENT = "Only in your folder ({n})", "Only in the repo ({n})", "Different in both ({n})"
SHOWN_MOST = 200                   # files listed in a group, then "… and N more"


class CompareWindow(QDialog):
    """A repo and a project's folder that both hold files: what differs, in three groups,
    and the choice - `choice` KEEP_MINE or TAKE_THEIRS once accepted. Nothing is written
    here, nor by the step until he chooses."""

    def __init__(self, project_name, compared, parent=None):
        super().__init__(parent)
        repo = compared.remote.repo
        self.setWindowTitle(f"Attach {project_name} to {repo}")
        self.choice = None
        lay = QVBoxLayout(self)
        lay.addWidget(_words(f"{project_name}'s folder and {repo} both hold files, and they are not the same. "
                             "Nothing is written until you choose."))
        self.groups = {}
        for key, head, paths in (("here", ONLY_HERE, compared.only_here), ("repo", ONLY_REPO, compared.only_repo),
                                 ("both", DIFFERENT, compared.different)):
            label = QLabel(head.format(n=len(paths)))
            lay.addWidget(label)
            box = QListWidget()
            box.addItems(paths[:SHOWN_MOST] + ([f"… and {len(paths) - SHOWN_MOST} more"]
                                               if len(paths) > SHOWN_MOST else []))
            box.setVisible(bool(paths))
            lay.addWidget(box, 1)
            self.groups[key] = (label, box)
        lay.addWidget(_words(f"{KEEP_MINE}: attach and write nothing; what differs goes to {repo} at your next "
                             f"Upload…, and {project_name}'s ranges stay as they are.\n"
                             f"{TAKE_THEIRS}: attach, then Get the latest: every file that differs or is only in "
                             "the repo is taken (each of yours it replaces goes to the bin), and the repo's ranges "
                             "are asked about as Get the latest asks. Files only in your folder are left."))
        self.keep_btn = QPushButton(KEEP_MINE)
        self.keep_btn.clicked.connect(lambda _c=False: self.pick(KEEP_MINE))
        self.take_btn = QPushButton(TAKE_THEIRS)
        self.take_btn.clicked.connect(lambda _c=False: self.pick(TAKE_THEIRS))
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(lambda _c=False: self.reject())
        lay.addWidget(_row(self.keep_btn, self.take_btn, cancel))
        self.resize(_width(self, parent), self.sizeHint().height())

    def pick(self, choice):
        self.choice = choice
        self.accept()


# ---- Base ACE updates (core/baseupdate.py) ---------------------------------------------
# The words: "Update Base ACE" and "Cancel" when ACEmulator has
# something newer, "Close" when
# it has not.
UPDATE_BASE_ACE = "Update Base ACE"


class BaseAceWindow(QDialog):
    """What the check found, in words; accepted by "Update Base ACE" (shown only when
    something is newer)."""

    def __init__(self, check, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Base ACE updates")
        lay = QVBoxLayout(self)
        self.text = loose(QLabel(check.said()))
        self.text.setWordWrap(True)
        lay.addWidget(self.text)
        row = QWidget()
        flow = Flow(row)
        self.update_btn = None
        if check.newer():
            self.update_btn = QPushButton(UPDATE_BASE_ACE)
            self.update_btn.setDefault(True)
            self.update_btn.clicked.connect(lambda _c=False: self.accept())
            flow.addWidget(self.update_btn)
        close = QPushButton("Cancel" if check.newer() else "Close")
        close.clicked.connect(lambda _c=False: self.reject())
        flow.addWidget(close)
        self.close_btn = close
        lay.addWidget(row)
        self.resize(_width(self, parent), self.sizeHint().height())


# ---- History and restoring (core/githubhistory.py) -----------------------------------
# The words but where marked: the window titles "History of <repo>"
# and "History of <file>"; a row of an upload "when · who · N file(s) · note"; "History of
# this file…", "Restore the whole project to this upload…", "Restore this version" (his), "Show older uploads" /
# "Show older versions", "Close".

HISTORY_FILE = "History of this file…"
STEP_BACK = "Restore the whole project to this upload…"
RESTORE = "Restore this version"
OLDER_UPLOADS, OLDER_VERSIONS = "Show older uploads", "Show older versions"
RENAMED = ("GitHub lists a file's versions by its name: if it was renamed, the oldest listed is where it "
           "took this name.")

# the colours of a line only in the version picked (red) and only in the user's folder (green),
# for light and for night; the sign at the start of each line says the same
DIFF_COLOURS = {False: {"-": ("#fbe1e1", "#86181d"), "+": ("#dcf5e0", "#165c26")},
                True: {"-": ("#4b2226", "#f6c2c2"), "+": ("#1f4029", "#bfe9c6")}}


def upload_row(u):
    n = len(u.changed)
    return f"{u.when} · {u.who or 'unknown'} · {n} file{'' if n == 1 else 's'} · {u.first_line() or '(no note)'}"


def version_row(v):
    return f"{v.when} · {v.who or 'unknown'} · {v.first_line() or '(no note)'}"


def _words(text):
    label = loose(QLabel(text))
    label.setWordWrap(True)
    return label


def _row(*buttons):
    row = QWidget()
    flow = Flow(row)
    for b in buttons:
        flow.addWidget(b)
    return row


class HistoryWindow(QDialog):
    """The uploads, newest first, and the files the one picked changed. `host` is the
    Project panel: `run_job`, `github_file_history(path)` and `github_step_back(upload)`.
    `more(page)` fetches a page of older uploads on a thread (`host.run_job`)."""

    def __init__(self, repo, uploads, more_left, more, host, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QSplitter
        self.setWindowTitle(f"History of {repo}")
        self.host, self._more, self.page = host, more, 1
        self.uploads = []
        lay = QVBoxLayout(self)
        lay.addWidget(_words(f"The versions of {repo}, newest first: each one an Upload, with its note. "
                             "Pick one to see the files it changed."))
        split = QSplitter(Qt.Vertical)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(lambda _r: self.picked())
        split.addWidget(self.list)
        self.files = QListWidget()
        self.files.currentRowChanged.connect(lambda _r: self._buttons())
        self.files.itemDoubleClicked.connect(lambda _i: self.file_history())
        split.addWidget(self.files)
        lay.addWidget(split, 1)
        self.status = _words("")
        lay.addWidget(self.status)
        self.file_btn = QPushButton(HISTORY_FILE)
        self.file_btn.clicked.connect(lambda _c=False: self.file_history())
        self.back_btn = QPushButton(STEP_BACK)
        self.back_btn.clicked.connect(lambda _c=False: self.step_back())
        self.older_btn = QPushButton(OLDER_UPLOADS)
        self.older_btn.clicked.connect(lambda _c=False: self.older())
        close = QPushButton("Close")
        close.clicked.connect(lambda _c=False: self.reject())
        lay.addWidget(_row(self.file_btn, self.back_btn, self.older_btn, close))
        self.add(uploads, more_left)
        if self.list.count():
            self.list.setCurrentRow(0)
        self._buttons()
        self.resize(_width(self, parent), max(self.sizeHint().height(), 420))

    def add(self, uploads, more_left):
        for u in uploads:
            self.uploads.append(u)
            self.list.addItem(QListWidgetItem(upload_row(u)))
        self.older_btn.setEnabled(bool(more_left))

    def upload(self):
        r = self.list.currentRow()
        return self.uploads[r] if 0 <= r < len(self.uploads) else None

    def path(self):
        u, r = self.upload(), self.files.currentRow()
        return u.changed[r][0] if u is not None and 0 <= r < len(u.changed) else None

    def picked(self):
        self.files.clear()
        u = self.upload()
        if u is not None:
            for path, what in u.changed:
                self.files.addItem(QListWidgetItem(f"{path} ({what})"))
            if not u.changed:
                self.status.setText("This upload changed none of the project's files.")
            else:
                self.status.setText(f"{u.when}, {u.who or 'unknown'}: {u.note.strip() or '(no note)'}")
        self._buttons()

    def _buttons(self):
        self.file_btn.setEnabled(self.path() is not None)
        self.back_btn.setEnabled(self.upload() is not None and self.list.currentRow() > 0)
        self.back_btn.setToolTip("" if self.list.currentRow() != 0 else
                                 "This is the newest version: Get the latest brings the folder to it")

    def file_history(self):
        path = self.path()
        if path is not None:
            self.host.github_file_history(path)

    def step_back(self):
        u = self.upload()
        if u is not None and self.list.currentRow() > 0:
            if self.host.github_step_back(u):
                self.accept()

    def older(self):
        got, error = self._more(self.page + 1)
        if error:
            self.status.setText(error)
            return
        self.page += 1
        self.add(*got)


class FileHistoryWindow(QDialog):
    """One file's versions, newest first; a version picked is fetched (`fetch(version)` on
    a thread, kept) and its differences from the user's folder's copy shown as lines, then
    "Restore this version". `here()` gives (sha, bytes) of the user's folder's copy, (None,
    None) for none; `restore(version, data, here_sha)` is the panel's, True when done."""

    def __init__(self, path, versions, more_left, more, fetch, here, restore, can_restore=True, parent=None):
        super().__init__(parent)
        from PySide6.QtGui import QFontDatabase
        from PySide6.QtWidgets import QPlainTextEdit, QSplitter
        self.setWindowTitle(f"History of {path.rsplit('/', 1)[-1]}")
        self.path = path
        self._more, self._fetch, self._here, self._restore = more, fetch, here, restore
        self.can_restore = can_restore
        self.page, self.versions, self.got = 1, [], {}
        self.diff, self.here_sha = None, None
        lay = QVBoxLayout(self)
        lay.addWidget(_words(f"Every version of {path} uploaded, newest first. Pick one to see how it differs "
                             "from your folder's copy: - a line only in that version (red), + a line only in "
                             "your folder (green)."))
        split = QSplitter(Qt.Vertical)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(lambda _r: self.picked())
        split.addWidget(self.list)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        split.addWidget(self.text)
        split.setStretchFactor(1, 3)
        lay.addWidget(split, 1)
        self.status = _words("")
        lay.addWidget(self.status)
        self.note = _words("")
        lay.addWidget(self.note)
        self.restore_btn = QPushButton(RESTORE)
        self.restore_btn.clicked.connect(lambda _c=False: self.restore())
        self.older_btn = QPushButton(OLDER_VERSIONS)
        self.older_btn.clicked.connect(lambda _c=False: self.older())
        close = QPushButton("Close")
        close.clicked.connect(lambda _c=False: self.reject())
        lay.addWidget(_row(self.restore_btn, self.older_btn, close))
        self.add(versions, more_left)
        self.restore_btn.setEnabled(False)
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.status.setText(f"GitHub lists no version of {path}.")
        self.resize(_width(self, parent), max(self.sizeHint().height(), 480))

    def add(self, versions, more_left):
        for v in versions:
            self.versions.append(v)
            self.list.addItem(QListWidgetItem(version_row(v)))
        self.older_btn.setEnabled(bool(more_left))
        self.note.setText("" if more_left or not self.versions else RENAMED)

    def version(self):
        r = self.list.currentRow()
        return self.versions[r] if 0 <= r < len(self.versions) else None

    def picked(self):
        from core import githubhistory as H
        v = self.version()
        self.restore_btn.setEnabled(False)
        self.text.clear()
        self.diff = None
        if v is None:
            return
        if v.sha not in self.got:
            data, error = self._fetch(v)
            if error:
                self.status.setText(error)
                return
            self.got[v.sha] = data
        data = self.got[v.sha]
        self.here_sha, here = self._here()
        self.diff = H.differences(data, here, f"the version of {v.when}")
        self.show_rows(self.diff.rows)
        self.status.setText(self.diff.said)
        removed = data is None
        self.restore_btn.setEnabled(self.can_restore and not removed and not self.diff.same)
        self.restore_btn.setToolTip(
            "This version removed the file: there is nothing to put back" if removed else
            "Your folder's copy is already this version" if self.diff.same else
            "The project file is put back with the whole project (History ▸ Restore the whole project)"
            if not self.can_restore else
            "Put this version in your folder; your copy goes to the bin. It goes to GitHub at your next Upload")

    def show_rows(self, rows):
        from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
        from core import theme
        colours = DIFF_COLOURS[theme.is_dark(QApplication.instance())]
        self.text.clear()
        cursor = QTextCursor(self.text.document())
        plain = QTextCharFormat()
        for n, (mark, line) in enumerate(rows):
            fmt = QTextCharFormat(plain)
            if mark in colours:
                back, fore = colours[mark]
                fmt.setBackground(QColor(back))
                fmt.setForeground(QColor(fore))
            if n:
                cursor.insertText("\n", plain)
            cursor.insertText(f"{mark} {line}" if mark != "…" else "…", fmt)
        self.text.moveCursor(QTextCursor.Start)

    def restore(self):
        v = self.version()
        if v is None or self.got.get(v.sha) is None or self.diff is None or self.diff.same:
            return
        if self._restore(v, self.got[v.sha], self.here_sha):
            self.picked()

    def older(self):
        got, error = self._more(self.page + 1)
        if error:
            self.status.setText(error)
            return
        self.page += 1
        self.add(*got)            # the older versions, under those shown


# ---- the repo of Attach to a repo… and Upload to a repo you made… (core/githubpane.py) ---
# The words.
TYPE_INSTEAD = "or write owner/name, or paste its address"
LIST_ASKING = "Asking GitHub for your repos…"
LIST_FAILED = "Your repos could not be listed: {why} Write the repo below instead."
LIST_NONE = "GitHub lists no repos for this sign-in. Write the repo below instead."
LIST_CUT = "Only the first {most} repos GitHub listed are shown: write any other below."
FILTER_HINT = "Filter the list"
ATTACHED_TO = "attached to {project}"
NEVER_PUSHED = "nothing pushed yet"


def repo_row(r, project=None):
    """One repo's row: "owner/name · private · pushed 2026-12-04 18:20", and for one already
    a project's, that project's name."""
    pushed = f"pushed {githubhistory.when_of(r['pushed'])}" if r.get("pushed") else NEVER_PUSHED
    text = f"{r['full']} · {'private' if r.get('private') else 'public'} · {pushed}"
    return text + (" · " + ATTACHED_TO.format(project=project) if project else "")


class RepoPicker(QDialog):
    """The repos `load(job)` lists ((rows, cut), on its own thread), a filter, and the line
    to write one in. Accepted: `text()`, the line's words, for the step to parse."""

    def __init__(self, title, label, start, load, attached, browser=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._load, self.attached = load, dict(attached)
        self.runner, self.loaded, self.rows = None, False, []
        lay = QVBoxLayout(self)
        lay.addWidget(_words(label))
        self.filter_box = QLineEdit()
        self.filter_box.setPlaceholderText(FILTER_HINT)
        self.filter_box.textChanged.connect(self._filter)
        lay.addWidget(self.filter_box)
        self.status = _words(LIST_ASKING)
        lay.addWidget(self.status)
        self.repos = QListWidget()
        self.repos.itemClicked.connect(self._picked)      # a click, never a row made current by itself
        self.repos.itemDoubleClicked.connect(lambda item: self._picked(item) and self.accept())
        lay.addWidget(self.repos, 1)
        self.reach = None
        if browser:                  # a browser sign-in lists only what the app was let use
            self.reach = _words(githubsignin.LISTED_ONLY)
            lay.addWidget(self.reach)
        lay.addWidget(QLabel(TYPE_INSTEAD))
        self.line = QLineEdit(start)
        lay.addWidget(self.line)
        ok = QPushButton("OK")
        ok.setDefault(True)
        ok.clicked.connect(lambda _c=False: self.accept())
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(lambda _c=False: self.reject())
        lay.addWidget(_row(ok, cancel))
        self.resize(_width(self, parent), max(self.sizeHint().height(), 420))

    def showEvent(self, event):
        super().showEvent(event)
        self.go()

    def go(self):
        """Ask GitHub for the list, once, on a thread of its own."""
        if self.runner is not None:
            return
        _hook_quit()
        runner = self.runner = Runner(self._load)
        runner.ended.connect(self._listed)
        runner.finished.connect(_the_keeper().reap)
        _LIVE.add(runner)
        runner.start()

    def _listed(self, got, error):
        self.loaded = True
        if error:
            self.status.setText(LIST_FAILED.format(why=error))
            return
        rows, cut = got
        self.rows = list(rows)
        for r in self.rows:
            project = self.attached.get(r["full"].casefold())
            item = QListWidgetItem(repo_row(r, project))
            item.setData(Qt.UserRole, r["full"])
            if project:              # already a project's: shown, greyed, not to be picked
                item.setFlags(item.flags() & ~(Qt.ItemIsEnabled | Qt.ItemIsSelectable))
            self.repos.addItem(item)
        self.status.setText(LIST_CUT.format(most=len(self.rows)) if cut else "" if self.rows else LIST_NONE)
        self.status.setVisible(bool(self.status.text()))
        self._filter(self.filter_box.text())

    def _filter(self, text):
        want = text.strip().casefold()
        for i in range(self.repos.count()):
            item = self.repos.item(i)
            item.setHidden(bool(want) and want not in str(item.data(Qt.UserRole)).casefold())

    def _picked(self, item):
        if item is None or not item.flags() & Qt.ItemIsEnabled:
            return False
        self.line.setText(item.data(Qt.UserRole))
        return True

    def shown(self):
        """The rows in view, top to bottom (for the suites)."""
        return [self.repos.item(i).text() for i in range(self.repos.count()) if not self.repos.item(i).isHidden()]

    def text(self):
        return self.line.text()

    def done(self, result):
        """Closing stops the asking at its next page; the thread is kept until it ends."""
        if self.runner is not None and not self.loaded:
            self.runner.job.cancel()
        super().done(result)

"""The GitHub pane: what the icon bar's GitHub button shows in the left pane (step 13 of
the window's rebuildand his "go" of Dec 4).

Off (Project ▸ "Use GitHub for projects" unticked), it holds one line and one button,
"Use GitHub for projects" - the same switch as the Project menu's tick, one setting
(`core/githubuse.py`), each following the other. On, it is what the Project panel's
GitHub drop-down held, laid out in three groups, every row in that drop-down's words:

- **Account**: who is signed in and how, "Choose which repos AC Toolkit may use…" (a
  browser sign-in) and Sign out; or "Sign in to GitHub…".
- **This project**: the current project (the top bar's picker) and its repo, with how
  many of its files changed here since the last upload - counted from the folder alone,
  asking GitHub nothing, and only while the pane is in view - then Upload…, Get the
  latest and History…, or with no repo Upload to a new repo…, Upload to a repo you
  made… and Attach to a repo… (the repo picked from those his sign-in reaches, or
  written in: `githubwindows.RepoPicker`). Then, whatever project is current (No project
  too), "Get a project from GitHub…". Signed out they stay, greyed, with the tip "Sign in to
  GitHub first". Under them a line says what the last step said (Activity keeps it too).
- **Base ACE**, at the foot: Check for Base ACE updates… and, while an updated library is
  in use, Use the library that shipped. Neither needs a sign-in.

Every step opens its own window, as it did from the drop-down: the sign-in, Upload, the new
repo window, History and a file's history (`core/githubwindows.py`, `core/githubsignin.py`),
each step's work on its own thread under the progress window. Nothing is asked of GitHub
until a button here is pressed. The steps are the drop-down's methods, moved here whole
from `panels/projects/githubmenu.py`; what changed is only how they reach the rest: the
current project is `Projects.current`, and a step that wrote files has the project's
folders read again (`Projects.reread`) so every panel's lists show them.

Attach into a project whose folder already holds files compares first: on the
step's own thread the repo is looked at and every file of the folder read and hashed
(`githubsync.gather`, as Upload reads them, never a remembered hash), so a large project
does not hold the window; only the comparison's window and the choice are on the window's
thread. "Keep my folder" keeps the record level with the repo and writes nothing; "Take
the repo's" asks once more how many files it replaces and adds, then runs Get the latest as it is, handed the record `githubsync.taking_link`
makes, and the project is attached only if it finishes. Nothing new writes a file.

"Get a project from GitHub…" is the repo picked, then a new project's name
and folder asked and checked as the Project panel's New project… asks them (the same
registry checks, `Registry.content_project`; the panel's code is not imported), then
today's Attach into it. Cancel before or during Attach leaves no project and removes the
folders it made (empty ones only); an Attach that stopped after writing files keeps the
project, said.

The pane lives in `core` because the shell builds it (the shell imports no panel's code);
it is made at the window's start, cheap, and registers the right click's "History on
GitHub…" with the hand-off, so the Explorer and the Project tab offer it as before.
"""
import os
from PySide6.QtCore import QTimer, Qt, QUrl
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)
from .counting import counted
from core import baselib, baseupdate, emotefiles
from core import safewrite
from core import github, githubhistory, githubsignin, githubsync, githubuse, githubwindows
from core import projectfolders, rangeasks, theme
from core.pathsay import said as pathsaid
from core import projects as pj
from core.rangeasks import KEEP

HEADING = "GITHUB"                       # the pane's heading, as the Explorer's is "EXPLORER"
OFF_LINE = ("Keep a project on GitHub: upload it, get the latest, see each file's history. Nothing is sent "
            "until you press a button.")
USE = "Use GitHub for projects"          # the same words as the Project menu's tick
ACCOUNT, PROJECT, BASE_ACE = "Account", "This project", "Base ACE"
SIGN_IN_FIRST = "Sign in to GitHub first"
GITHUB_SIGN_IN, GITHUB_SIGN_OUT = "Sign in to GitHub…", "Sign out"
GITHUB_BY_BROWSER, GITHUB_BY_TOKEN = "(through your browser)", "(with an access token)"
# the repo rows; "Upload to a new repo…" for a project with none
GITHUB_UPLOAD, GITHUB_NEW, GITHUB_ATTACH, GITHUB_LATEST = (
    "Upload…", "Upload to a new repo…", "Attach to a repo…", "Get the latest")
# a first upload into a repo he made on GitHub himself
GITHUB_INTO = "Upload to a repo you made…"
# a repo he can reach made a new project of his, in one step
GITHUB_GET = "Get a project from GitHub…"
# History; the right click on a weenie
GITHUB_HISTORY, GITHUB_FILE_HISTORY = "History…", "History on GitHub…"
# Base ACE updates; the way back is mine
GITHUB_BASE_ACE, GITHUB_SHIPPED = "Check for Base ACE updates…", "Use the library that shipped"

# the Getting started list
START = "Getting started"
STEP_SIGN_IN, STEP_CHOOSE, STEP_PICK = "Sign in to GitHub", "Choose which repos AC Toolkit may use", "Pick one:"
STEP_LATER = "Get a project, or put this one on GitHub"
SIGN_IN_NOTE = "Opens GitHub in your browser. No token to make."
SIGNUP = "https://github.com/signup"
NO_ACCOUNT = 'No account? <a href="' + SIGNUP + '">Make one on GitHub</a>'
CHOOSE_NOTE = "Opens GitHub's page for it. Pick all your repos or only some; you can change it later."
GITHUB_CHECK = "I've chosen: check"                           #; the second button of step 2
CHECK_NOTE = "Asks GitHub once which repos you let AC Toolkit use."                 # mine
CHECKING = "Checking which repos AC Toolkit may use…"                                # mine
REACH_NONE = ("GitHub says AC Toolkit may use no repos yet: press " + githubsignin.CHOOSE + ", pick some there, "
              "then press " + GITHUB_CHECK + ".")                                    # mine
SIGNED_AS, MAY_USE, TOKEN_REACH = "Signed in as {login}", "AC Toolkit may use {what}", "the token's own repos"  # last mine
GET_NOTE = "A repo you don't have on this PC: it is made into a new project here."
ATTACH_NOTE = "{project} is already in a repo on GitHub."
NEW_NOTE = "{project} is not on GitHub yet: a repo is made for it."
# the Attached repos list
ATTACHED, NONE_ATTACHED = "Attached repos", "No project is attached to a repo yet"
MAKE_CURRENT, OPEN_REPO = "Make this the current project", "Open the repo on GitHub"


class Row(QPushButton):
    """A button of the pane; `trigger()` as `click()`, as the drop-down's rows were (a
    greyed one does nothing either way)."""

    def trigger(self):
        self.click()


def _group(words):
    label = QLabel(words)
    f = label.font()
    f.setBold(True)
    label.setFont(f)
    return label


def _line(words=""):
    label = QLabel(words)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


class GitHubPane(QWidget):
    def __init__(self, services, say=None, parent=None):
        super().__init__(parent)
        self.github = services.get("github")
        self.projects = services["projects"]
        self.places = services.get("places")
        self.baseace = services.get("baseace")
        self._say_out = say                 # the window's status line and Activity
        self.said = ""                      # the last step's line, also shown under This project
        self.buttons = {}
        self._history = None               # (project, root, token, link, trees) while History is open
        # what reaches outside the pane, replaced by a test
        self.bin = safewrite.trash
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        inner = QWidget()
        scroll.setWidget(inner)
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(8, 8, 8, 8)
        self.lay.setSpacing(6)
        # off: one line and one button
        self.off_line = _line(OFF_LINE)
        self.use_button = Row(USE)
        self.use_button.setToolTip("Turn on GitHub for projects, as Project ▸ Use GitHub for projects does. "
                                   "Nothing is sent to GitHub until you press a button here")
        self.use_button.clicked.connect(lambda _c=False: self.github is not None and self.github.set_enabled(True))
        self.buttons["github_use"] = self.use_button
        # on: three groups
        self.account_heading = _group(ACCOUNT)
        self.github_who = _line()
        self.project_heading = _group(PROJECT)
        self.github_repo_row = _line()
        self.last_line = _line()
        self.attached_heading = _group(ATTACHED)
        self.attached_none = _line(NONE_ATTACHED)
        self.attached_list = QListWidget()
        self.attached_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.attached_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.attached_list.setTextElideMode(Qt.ElideRight)
        self.attached_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.attached_list.itemDoubleClicked.connect(lambda item: self.make_current(item.data(Qt.UserRole)))
        self.attached_list.customContextMenuRequested.connect(self._attached_menu_at)
        self.pop = lambda menu, at: menu.exec(at)       # a test replaces it
        self.base_heading = _group(BASE_ACE)
        self._start = None                  # the Getting started box, made by each fill
        self._rows = []                     # the buttons made by the last fill, in order
        self._on_widgets = (self.account_heading, self.github_who, self.project_heading, self.github_repo_row,
                            self.last_line, self.attached_heading, self.attached_none, self.attached_list,
                            self.base_heading)
        for w in (self.off_line, self.use_button) + self._on_widgets:
            self.lay.addWidget(w)
        self.lay.addStretch(1)
        self.inner = inner
        if self.github is not None:
            self.github.listen(self._github_changed)
        if hasattr(self.projects, "listen"):
            self.projects.listen(self._project_changed)
        self.fill_github()

    # ---- what the pane shows -------------------------------------------------------------
    def _github_changed(self, _what):
        # after the click that changed it has returned (a button is not deleted under itself)
        QTimer.singleShot(0, self.fill_github)

    def _project_changed(self, _what):
        QTimer.singleShot(0, self.fill_github)

    def showEvent(self, event):
        super().showEvent(event)
        self.fill_github()                  # the count is made only while the pane is in view

    def say(self, text):
        """A step's line: under This project, and the window's status line and Activity."""
        self.said = text
        self.fill_attached()                # a step that attached a project says so last
        self.last_line.setText(text)
        self.last_line.setVisible(bool(text) and self.github is not None and self.github.enabled())
        if self._say_out is not None:
            self._say_out(text)

    def _row(self, key, text, tip, slot, enabled=True, before=None):
        b = Row(text)
        b.setToolTip(tip)
        b.setEnabled(enabled)
        b.clicked.connect(lambda _c=False, f=slot: f())
        # before a widget of the layout, or with none at the foot, above the stretch
        self.lay.insertWidget(self.lay.indexOf(before) if before is not None else self.lay.count() - 1, b)
        b.show()                            # at once, not when the layout gets round to it
        self.buttons[key] = b
        self._rows.append(b)
        return b

    def texts(self):
        """Every line and button shown while GitHub is on, top to bottom (the groups' own
        headings left out): what the drop-down listed, for a test."""
        out = []
        for i in range(self.lay.count()):
            w = self.lay.itemAt(i).widget()
            if w is None or w.isHidden() or w is self._start or w in (
                    self.account_heading, self.project_heading, self.base_heading, self.last_line, self.off_line,
                    self.use_button, self.attached_heading, self.attached_none, self.attached_list):
                continue
            out.append(w.text())
        return out

    def fill_github(self):
        """Lay the pane out for now: off, the line and the button; on, the three groups -
        who is signed in and its buttons; the current project and its repo, its rows (greyed
        with "Sign in to GitHub first" while nobody is); Base ACE's rows."""
        if self.github is None:
            return
        on = self.github.enabled()
        for b in self._rows:
            self.lay.removeWidget(b)
            b.hide()
            b.deleteLater()
        self._rows = []
        for key in [k for k in self.buttons if k != "github_use"]:
            del self.buttons[key]
        if self._start is not None:
            self.lay.removeWidget(self._start)
            self._start.hide()
            self._start.deleteLater()
            self._start = None
        self.off_line.setVisible(not on)
        self.use_button.setVisible(not on)
        for w in self._on_widgets:
            w.setVisible(on)
        self.last_line.setVisible(on and bool(self.said))
        if not on:
            return
        login = self.github.login()
        way = self.github.way()
        # which way he signed in, said after who
        self.github_who.setText((f"Signed in as {login} " + (GITHUB_BY_BROWSER if way == githubuse.BROWSER
                                                             else GITHUB_BY_TOKEN)) if login else "Not signed in")
        below = self.project_heading
        if login and way == githubuse.BROWSER:
            # a browser sign-in reaches only the repos the app may use: the way to change them
            self._row("github_choose", githubsignin.CHOOSE, "Opens GitHub in your browser, where you pick the "
                      "repos AC Toolkit may use", githubsignin.open_install, before=below)
        if login:
            self._row("github_out", GITHUB_SIGN_OUT, "Forget the sign-in where it is kept; you sign in again "
                      "through your browser or with a token", self.github_sign_out, before=below)
        else:
            self._row("github_in", GITHUB_SIGN_IN, "Sign in through your browser, or with an access token made "
                      "on GitHub", self.github_sign_in, before=below)
        name = self.projects.current()
        link = githubsync.link_of(name) if name else None
        rows = ((("github_upload", GITHUB_UPLOAD, "Send the files changed here to the repo, as one "
                  "version with a note", self.github_upload),
                 ("github_latest", GITHUB_LATEST, "Bring this project's folder to the repo's newest "
                  "version", self.github_latest),
                 ("github_history", GITHUB_HISTORY, "Every version uploaded, what each changed, and "
                  "restoring a file or the whole project from one", self.github_history))
                if link is not None else
                (("github_new", GITHUB_NEW, "Make a repo of your own on GitHub and send this "
                  "project's files to it", self.github_new_repo),
                 ("github_into", GITHUB_INTO, "Send this project's files into a repo you made on GitHub "
                  "yourself, holding nothing but its README, LICENSE or .gitignore", self.github_upload_into),
                 ("github_attach", GITHUB_ATTACH, "Attach this project to a repo on GitHub: an empty "
                  "project is filled from it, one with files compared with it first", self.github_attach)))
        for key, text, tip, slot in rows:
            self._row(key, text, tip if login else SIGN_IN_FIRST, slot,
                      enabled=bool(login) and name is not None, before=self.last_line)
        self._row("github_get", GITHUB_GET, "Make a new project from a repo on GitHub, every file of the repo "
                  "written into its folder" if login else SIGN_IN_FIRST, self.github_get, enabled=bool(login),
                  before=self.last_line)
        self.fill_start(login, way, name, link)
        self.fill_attached()
        if self.isVisible():
            self.say_repo_row()
        # Base ACE updates: ACEmulator's repos are public, so no sign-in is needed
        # (core/baseupdate.py); shown whenever GitHub is turned on
        self._row("github_base_ace", GITHUB_BASE_ACE, "Whether ACEmulator has newer Base ACE content than the "
                  "library in use, and an update built from it. " + baseupdate.in_use(), self.github_base_ace)
        if baselib.chosen():
            self._row("github_shipped", GITHUB_SHIPPED, "Put back the Base ACE library that came with the toolkit",
                      self.github_use_shipped)

    # ---- Getting started (the drawing "GitHubStart") ---------------------------------------
    def _note(self, words, rich=False):
        label = _line()
        if rich:
            label.setTextFormat(Qt.RichText)
            label.setOpenExternalLinks(False)
            label.linkActivated.connect(lambda url: githubsignin.OPEN(QUrl(url)))
        label.setText(words)
        pal = label.palette()
        pal.setColor(label.foregroundRole(), theme.secondary_colour(self.palette()))
        label.setPalette(pal)
        return label

    def _step_row(self, box, number, state, title, parts):
        """One numbered step: `state` is "lit", "done" or "dim"; `parts` are its widgets under
        the title (the buttons and small lines of the drawing). The number sits in the title's
        row and the buttons run the box's whole width, so the list asks no more room than the
        pane's widest button already does."""
        row = QWidget()
        col = QVBoxLayout(row)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        top = QWidget()
        h = QHBoxLayout(top)
        h.setContentsMargins(6, 0, 6, 0)
        h.setSpacing(6)
        num = QLabel("✓" if state == "done" else str(number))
        num.setFixedSize(20, 20)
        num.setAlignment(Qt.AlignCenter)
        num.setStyleSheet("border-radius: 10px; font-weight: bold; " + (
            "border: 1px solid palette(highlight); background: palette(highlight); color: palette(highlighted-text);"
            if state == "lit" else "border: 1px solid palette(highlight);" if state == "done"
            else "border: 1px solid palette(mid);"))
        h.addWidget(num, 0, Qt.AlignTop)
        head = _line(title)
        if state != "lit":
            pal = head.palette()
            pal.setColor(head.foregroundRole(), theme.secondary_colour(self.palette()))
            head.setPalette(pal)
        h.addWidget(head, 1)
        col.addWidget(top)
        for w in parts:
            if isinstance(w, QLabel):
                w.setContentsMargins(6, 0, 6, 0)
            col.addWidget(w)
        box.addWidget(row)

    def _start_button(self, key, text, tip, slot, enabled=True):
        b = Row(text)
        b.setToolTip(tip)
        b.setEnabled(enabled)
        b.clicked.connect(lambda _c=False, f=slot: f())
        f = b.font()
        f.setBold(True)                     # the lit button
        b.setFont(f)
        self.buttons[key] = b
        return b

    def fill_start(self, login, way, name, link):
        """The list at the top of the pane: shown for a project with no repo, and with No project;
        one step lit with its buttons, a step done ticked, a step not reached dimmed. The buttons
        are the rows below, with their own actions; asks GitHub nothing."""
        if link is not None:
            return
        reach = self.github.reach() if login and way == githubuse.BROWSER else None
        token = bool(login) and way == githubuse.TOKEN
        frame = QFrame()
        frame.setObjectName("gettingStarted")
        frame.setStyleSheet("QFrame#gettingStarted { background: palette(alternate-base); border-radius: 4px; }")
        box = QVBoxLayout(frame)
        box.setContentsMargins(0, 6, 0, 6)
        box.setSpacing(8)
        heading = _group(START)
        heading.setContentsMargins(6, 0, 6, 0)
        box.addWidget(heading)
        if not login:
            self._step_row(box, 1, "lit", STEP_SIGN_IN, [
                self._start_button("start_sign_in", GITHUB_SIGN_IN, "Sign in through your browser, or with an "
                                   "access token made on GitHub", self.github_sign_in),
                self._note(SIGN_IN_NOTE), self._note(NO_ACCOUNT, rich=True)])
            self._step_row(box, 2, "dim", STEP_CHOOSE, [])
            self._step_row(box, 3, "dim", STEP_LATER, [])
        else:
            self._step_row(box, 1, "done", SIGNED_AS.format(login=login), [])
            if token or reach:
                what = TOKEN_REACH if token else githubsignin.reach_what(reach, login)
                self._step_row(box, 2, "done", MAY_USE.format(what=what), [])
            else:
                self._step_row(box, 2, "lit", STEP_CHOOSE, [
                    self._start_button("start_choose", githubsignin.CHOOSE, "Opens GitHub in your browser, where "
                                       "you pick the repos AC Toolkit may use", githubsignin.open_install),
                    self._note(CHOOSE_NOTE),
                    self._start_button("start_check", GITHUB_CHECK, "Asks GitHub which repos AC Toolkit may use",
                                       self.github_check_reach),
                    self._note(CHECK_NOTE)])
            if token or reach:
                parts = [self._start_button("start_get", GITHUB_GET, "Make a new project from a repo on GitHub, "
                                            "every file of the repo written into its folder", self.github_get),
                         self._note(GET_NOTE)]
                if name is not None:
                    parts += [self._start_button("start_attach", GITHUB_ATTACH, "Attach this project to a repo on "
                                                 "GitHub: an empty project is filled from it, one with files "
                                                 "compared with it first", self.github_attach),
                              self._note(ATTACH_NOTE.format(project=name)),
                              self._start_button("start_new", GITHUB_NEW, "Make a repo of your own on GitHub and "
                                                 "send this project's files to it", self.github_new_repo),
                              self._note(NEW_NOTE.format(project=name))]
                self._step_row(box, 3, "lit", STEP_PICK, parts)
            else:
                self._step_row(box, 3, "dim", STEP_LATER, [])
        self._start = frame
        self.lay.insertWidget(0, frame)
        frame.show()

    def github_check_reach(self):
        """I've chosen: check - asks GitHub once where the app is installed (on its own thread,
        as a repo step's calls are) and keeps the answer, so showing the pane never asks."""
        token = self._token_ready()
        if not token:
            return
        got, error = self.run_job(CHECKING, lambda job: self.github.installations())
        if error:
            self.say(error)
        elif not got:
            self.say(REACH_NONE)
        else:
            self.github.set_reach(got)
            self.say(MAY_USE.format(what=githubsignin.reach_what(got, self.github.login())) + ".")
        self.fill_github()

    # ---- Attached repos --------------------------------------------------------------------
    def attached(self):
        """[(project, repo)] for the projects that exist and have a repo: from what is kept."""
        out = []
        for name, repo in githubsync.repos_by_project():
            project = self.projects.registry.find(name)
            if project is not None:
                out.append((project.name, repo))
        return out

    def fill_attached(self):
        on = self.github is not None and self.github.enabled()
        rows = self.attached() if on else []
        current = self.projects.current()
        self.attached_list.clear()
        for name, repo in rows:
            item = QListWidgetItem(f"{name} · {repo}")
            item.setData(Qt.UserRole, name)
            item.setToolTip(f"{name} · {repo}")
            f = item.font()
            f.setBold(name == current)
            item.setFont(f)
            self.attached_list.addItem(item)
        if rows:
            self.attached_list.setFixedHeight(self.attached_list.sizeHintForRow(0) * len(rows)
                                              + 2 * self.attached_list.frameWidth())
        self.attached_list.setVisible(on and bool(rows))
        self.attached_none.setVisible(on and not rows)

    def make_current(self, name):
        """Make a project the current one, as the Project menu's list does."""
        if name:
            try:
                self.projects.set_current(name)
            except pj.ProjectError:
                pass

    def attached_menu(self, name):
        """The right click's menu for a row of Attached repos."""
        menu = QMenu(self)
        menu.addAction(MAKE_CURRENT).triggered.connect(lambda _c=False: self.make_current(name))
        repo = dict(self.attached()).get(name)
        act = menu.addAction(OPEN_REPO)
        act.setEnabled(repo is not None)
        act.triggered.connect(lambda _c=False: githubsignin.OPEN(QUrl(github.repo_url(repo))))
        return menu

    def _attached_menu_at(self, pos):
        item = self.attached_list.itemAt(pos)
        if item is not None:
            self.pop(self.attached_menu(item.data(Qt.UserRole)), self.attached_list.viewport().mapToGlobal(pos))

    def say_repo_row(self):
        """The line under This project: the current project, its repo and how many of its
        files differ from the version last uploaded or taken - counted here, from the files
        alone, asking GitHub nothing (said again whenever the pane is filled in view)."""
        row = self.github_repo_row
        name = self.projects.current()
        if name is None:
            row.setText("No project picked")
            return
        link = githubsync.link_of(name)
        if link is None:
            row.setText(f"{name}: no repo yet")
            return
        project = self.projects.registry.find(name)
        root = projectfolders.root_of(project) if project is not None else None
        n = 0
        if root and os.path.isdir(root):
            files, _left = githubsync.folder_files(root)
            local = {}
            for rel, path in files:
                try:
                    local[rel] = githubsync.Local(rel, *githubsync.file_sha(path), path)
                except OSError:
                    continue
            data = githubsync.project_file(project, root)
            local[githubsync.PROJECT_FILE] = githubsync.Local(githubsync.PROJECT_FILE, githubsync.blob_sha(data),
                                                              len(data), "", data, "project")
            # what lives outside the folder (the mod's files, the templates) is counted by Upload itself
            kept = {p: s for p, s in link.files.items() if p in local or not p.startswith(
                (githubsync.MOD_FOLDER + "/", githubsync.ENCOUNTERS + "/", githubsync.QUESTS + "/"))}
            n = githubsync.changed_here(githubsync.Link(link.repo, link.branch, link.commit, kept), local)
        row.setText(f"{name}: {link.repo} · " + (f"{counted(n, 'file')} changed here since the last upload" if n
                                                  else "nothing changed here since the last upload"))

    # ---- the questions put to the user (each replaced by a test) -------------------------
    def run_window(self, window):
        """Show a window and wait for it to close (a test replaces this to drive it)."""
        return window.exec()

    def ask_repo(self, title, label, start=""):
        """The repo for Attach to a repo… or Upload to a repo you made…: the window listing
        the repos his sign-in reaches (asked of GitHub on its own thread as it opens), with
        the line to write one in; the line's words, or None for Cancel."""
        client, token = self.github.client, self.github.token()
        browser = self.github.way() == githubuse.BROWSER
        window = githubwindows.RepoPicker(title, label, start,
                                          lambda job: githubsync.list_repos(client, token, browser, job),
                                          githubsync.attached_repos(), browser, self)
        try:
            return window.text() if self.run_window(window) == QDialog.Accepted else None
        finally:
            window.deleteLater()

    def confirm(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.Yes

    def ask_text(self, title, label, text=""):
        """A line of words, or None for Cancel."""
        got, ok = QInputDialog.getText(self, title, label, text=text)
        return got if ok else None

    def ask_folder(self, title):
        """A folder chosen, or "" for Cancel."""
        return QFileDialog.getExistingDirectory(self, title, "")

    def tell(self, title, text):
        QMessageBox.information(self, title, text)

    def ask_conflicts(self, text):
        return rangeasks.ask_conflicts(self, text)

    # ---- a project's repo (core/githubsync.py; the windows core/githubwindows.py) ----
    def _github_ready(self):
        """(project, root, token) for a repo step, or None with a line saying why."""
        if self.github is None or not self.github.enabled():
            return None
        name = self.projects.current()
        if name is None:
            self.say("Pick a project first.")
            return None
        project = self.projects.registry.find(name)
        root = projectfolders.root_of(project) if project is not None else None
        if not root or not os.path.isdir(root):
            self.say(f"{name} has no folder on this computer: assign one first.")
            return None
        token = self._token_ready()
        return (project, root, token) if token else None

    def _token_ready(self):
        """The token for a step, renewed first if it must be; or None with a line saying why."""
        if self.github is None or not self.github.enabled():
            return None
        if self.github.needs_renewal():
            # a browser sign-in's access token lasts 8 hours: renewed off the window thread
            _got, error = self.run_job("Renewing the GitHub sign-in", lambda job: self.github.renew())
            if error:
                self.fill_github()
                self.tell("Not signed in" if self.github.login() is None else "GitHub", error)
                return None
        token = self.github.token()
        if not token:
            self.say("Sign in to GitHub first (GitHub ▸ Sign in to GitHub…).")
            return None
        return token

    @staticmethod
    def _outside(error):
        """A repo step's failure that a browser sign-in gives for a repo it cannot reach."""
        for form in (githubsync.GONE, githubsync.TOKEN_WRITE):
            head, _, tail = form.partition("{repo}")
            if error.startswith(head) and error.endswith(tail):
                return True
        return False

    def _keep_link(self, name, link):
        """The version the folder is level with, kept; when it cannot be, said in a box - the files
        are where they should be by now, and the next step would compare them all as changed."""
        try:
            githubsync.keep_link(name, link)
        except OSError as err:
            self.tell("Not remembered", f"Everything was done, but which version {name} is level with could not be "
                                        f"remembered: {err.strerror or err}.")

    def _take_project_file(self, name, root, pf, parts):
        """The repo's project file taken (`githubsync.apply_project_file`), what could not be kept said."""
        try:
            githubsync.apply_project_file(self.projects.registry, name, root, pf, parts)
        except OSError as err:
            self.tell("Not all taken", f"The project file's ranges and lists for {name} could not all be kept: "
                                       f"{err.strerror or err}.")

    def _github_failed(self, title, error, repo):
        """Say a repo step's failure. With a browser sign-in, a repo not found or not
        written to is most likely one AC Toolkit has not been let use: the window says so
        and offers the way to choose it (the text kept in `github_reach_text`)."""
        if self.github is not None and self.github.way() == githubuse.BROWSER and self._outside(error):
            window = githubsignin.Reach(title, error + "\n\n" + githubsignin.OUTSIDE.format(repo=repo), self)
            self.github_reach_text = window.text.text()
            try:
                self.run_window(window)
            finally:
                window.deleteLater()
            return None
        return self.tell(title, error)

    def run_job(self, title, work):
        """Run `work(job)` on its own thread under a progress window; (result, error)."""
        window = githubwindows.Progress(title, work, self)
        try:
            self.run_window(window)
            return window.got, window.error
        finally:
            window.deleteLater()

    def _gather(self, project, root):
        """A step's own function that reads the project's files: what the window thread
        must make (the project file, where the other files are) is made here first."""
        from core import places as P
        data = githubsync.project_file(project, root)
        mod = self.places.get(P.MOD) if self.places is not None else ""
        sources = githubsync.sources_for(self.projects, mod or "")
        return lambda job: githubsync.gather(project, root, sources, data, job.check)

    def github_upload(self, repo=None, made=False):
        """Upload…: what differs from the repo, ticked, and a note; then one version."""
        ready = self._github_ready()
        if ready is None:
            return
        project, root, token = ready
        link = githubsync.link_of(project.name)
        repo = repo or (link.repo if link is not None else None)
        if repo is None:
            return self.github_new_repo()
        client, gather = self.github.client, self._gather(project, root)

        def look(job):
            remote = githubsync.look(client, token, repo, job, first=made)
            local, left = gather(job)
            return remote, local, left, githubsync.plan_upload(None if made else link, remote, local)

        got, error = self.run_job(f"Upload to {repo}", look)
        if error:
            return self._github_failed("Not uploaded", error, repo)
        remote, local, left, changes = got
        if not changes:
            return self.say(f"Nothing to upload: {project.name}'s files are as {remote.repo} has them.")
        window = githubwindows.UploadWindow(remote.repo, changes, left, self,
                                            githubsync.FIRST_README.format(repo=remote.repo) if remote.empty else "")
        try:
            if self.run_window(window) != QDialog.Accepted:
                return self.say("Nothing was uploaded.")
            chosen, note = window.chosen(), window.note()
        finally:
            window.deleteLater()
        new, error = self.run_job(f"Upload to {remote.repo}",
                                  lambda job: githubsync.upload(client, token, remote, chosen, note, job))
        if error:
            return self._github_failed("Not uploaded", error, remote.repo)
        self._keep_link(project.name, new)
        self.say(f"Uploaded {counted(len(chosen), 'file')} to {remote.repo} as a new version: \"{note}\"."
                 + (f" {len(changes) - len(chosen)} left out." if len(chosen) < len(changes) else ""))
        self.fill_github()

    def github_new_repo(self):
        """Upload to a new repo…: a repo made under his account, private unless ticked,
        then every file of the project uploaded to it."""
        ready = self._github_ready()
        if ready is None:
            return
        project, _root, token = ready
        window = githubwindows.NewRepoWindow(project.name, self)
        try:
            if self.run_window(window) != QDialog.Accepted:
                return self.say("No repo was made.")
            name, private = window.name(), window.private()
        finally:
            window.deleteLater()
        client = self.github.client
        full, error = self.run_job("Making the repo",
                                   lambda job: githubsync.make_repo(client, token, name, private, job))
        if error:
            if error == githubsync.NO_MAKE and self.github.way() is not None:
                return self._github_make_refused(error, name, private)
            return self.tell("No repo was made", error)
        self.say(f"Made the repo {full} ({'private' if private else 'public'}).")
        self.github_upload(repo=full, made=True)

    def _github_make_refused(self, error, name, private):
        """GitHub refused to make the repo: say what was missing for this way of signing in,
        and offer GitHub's own new-repo page and the way straight on into Upload to a repo
        you made…, with the repo's name (under his login) already in its question."""
        window = githubsignin.MakeRefused(error, self.github.way(), name, private, self)
        self.github_refused_text = window.text.text()
        try:
            self.run_window(window)
            go_on = window.go_on
        finally:
            window.deleteLater()
        if go_on:
            self.github_upload_into(f"{self.github.login()}/{name}")
        else:
            self.say("No repo was made.")

    def github_upload_into(self, suggested=""):
        """Upload to a repo you made…: a project with no repo sends its files, as its first
        upload, into a repo he made on GitHub himself (a token limited to chosen repos may
        not make one). The repo must hold nothing but its page files; one with no commit at
        all gets a README.md first (core/githubsync.py)."""
        ready = self._github_ready()
        if ready is None:
            return
        project, _root, _token = ready
        if githubsync.link_of(project.name) is not None:
            return self.say(f"{project.name} already has a repo: use Upload….")
        text = self.ask_repo(GITHUB_INTO.rstrip("…"), "Pick your repo on GitHub:", suggested)
        if text is None:
            return self.say("Nothing was uploaded.")
        try:
            repo = githubsync.parse_repo(text)
        except githubsync.SyncError as err:
            return self.say(str(err))
        self.github_upload(repo=repo, made=True)

    def github_attach(self):
        """Attach to a repo…: into a project whose folder holds no file yet, every file of
        the repo written into it and its project file's ranges taken; into one that holds
        files, the two compared first (`_attach_filled`)."""
        ready = self._github_ready()
        if ready is None:
            return
        project, root, token = ready
        if githubsync.link_of(project.name) is not None:
            return self.say(f"{project.name} is already attached to a repo.")
        text = self.ask_repo(GITHUB_ATTACH.rstrip("…"), "Pick the repo on GitHub:")
        if text is None:
            return
        try:
            repo = githubsync.parse_repo(text)
        except githubsync.SyncError as err:
            return self.say(str(err))
        self._attach_into(project, root, token, repo)

    def _attach_into(self, project, root, token, repo):
        """Attach `project` to `repo` (the step after the pick): the project is attached
        once this returns if `githubsync.link_of` has it."""
        if githubsync.has_files(root):
            return self._attach_filled(project, root, token, repo)
        client = self.github.client

        def fetch(job):
            remote = githubsync.look(client, token, repo, job)
            files, data = githubsync.fetch_all(client, token, remote, job)
            return remote, files, (githubsync.read_project_file(data) if data is not None else None)

        got, error = self.run_job(f"Attach to {repo}", fetch)
        if error:
            return self._github_failed("Not attached", error, repo)
        remote, files, pf = got
        parts = self._ranges_asked(project.name, pf.parts) if pf is not None else None
        if pf is not None and parts is None:
            return self.say("Not attached: nothing was written.")
        if githubsync.has_files(root):           # something arrived meanwhile
            return self.tell("Not attached", f"{project.name}'s folder holds files now: nothing was written.")
        count, error = self.run_job(f"Attach to {remote.repo}", lambda job: githubsync.write_all(root, files, job))
        if error:
            return self.tell("Not attached", error)
        if pf is not None:
            self._take_project_file(project.name, root, pf, parts)
        self._keep_link(project.name, githubsync.level(remote))
        said = (f"Attached {project.name} to {remote.repo}: {counted(count, 'file')} written"
                + (f"; the project file set {githubsync.summary(pf)}." if pf is not None else
                   "; the repo has no project file, so no ranges were set."))
        self._said_first(said, project.name, root)

    def _attach_filled(self, project, root, token, repo):
        """Attach into a project whose folder already holds files: the repo and
        the folder compared on the step's thread, each file hashed as Upload hashes it; the
        same everywhere attaches with no question; otherwise the window of what differs,
        and "Keep my folder" (nothing written) or "Take the repo's" (Get the latest)."""
        client, gather = self.github.client, self._gather(project, root)

        def look(job):
            remote = githubsync.look(client, token, repo, job)
            local, _left = gather(job)
            return githubsync.compare(remote, local)

        compared, error = self.run_job(f"Comparing {project.name} with {repo}", look)
        if error:
            return self._github_failed("Not attached", error, repo)
        remote = compared.remote
        if compared.same():
            self._keep_link(project.name, githubsync.level(remote))
            return self._said_first(f"Attached {project.name} to {remote.repo}: every file is the same in your "
                                    "folder and in the repo, so nothing was written.", project.name, root)
        window = githubwindows.CompareWindow(project.name, compared, self)
        try:
            choice = window.choice if self.run_window(window) == QDialog.Accepted else None
        finally:
            window.deleteLater()
        if choice is None:
            return self.say(f"Not attached: nothing was written, and {project.name} has no repo.")
        n = len(compared.only_here) + len(compared.only_repo) + len(compared.different)
        if choice == githubwindows.KEEP_MINE:
            self._keep_link(project.name, githubsync.level(remote))
            return self._said_first(f"Attached {project.name} to {remote.repo}, keeping your folder: nothing was "
                                    f"written, and the {counted(n, 'file that differs goes', 'files that differ go')} "
                                    f"to {remote.repo} at your next Upload….", project.name, root)
        # his: asked once more, before anything is written or attached
        if not self.confirm(githubwindows.TAKE_THEIRS, self.taking_said(project.name, compared)):
            return self.say(f"Not attached: nothing was written, and {project.name} has no repo.")
        self.github_latest((project, root, token), githubsync.taking_link(compared))
        if githubsync.link_of(project.name) is None:
            return self.say(f"{project.name} was not attached to {remote.repo}: Get the latest did not finish "
                            "(any file it wrote stays in the folder). Attach to a repo… compares them again.")
        self.say(f"Attached {project.name} to {remote.repo}, taking the repo's. " + self.said)

    def _content_folder(self):
        """The server content folder, as New project… finds it: the Folders menu's, or asked
        for here and set there; "" (said why) when cancelled or refused."""
        from core import places as P
        none = "No project was made: a project needs a folder"
        where = "Set one in Folders ▸ Server content folder, then choose Get a project from GitHub… again."
        if self.places is None:
            self.say(f"{none}. {where}")
            return ""
        got = self.places.get(P.CONTENT) or ""
        if got:
            return got
        path = self.ask_folder("Choose or make the server content folder")
        if not path:
            self.say(f"{none}, and no server content folder was chosen. {where}")
            return ""
        try:
            self.places.set(P.CONTENT, path)
        except (ValueError, OSError) as err:
            self.tell("No project was made", str(err))
            return ""
        got = self.places.get(P.CONTENT) or ""
        if not got:
            self.say(f"{none}: the server content folder was not set. {where}")
        return got

    def github_get(self):
        """Get a project from GitHub…: a repo he can reach made a new project here, in one
        step - the repo picked, the project's name (the repo's, to change) and folder asked
        and checked as New project… asks them, the project made, then Attach into it.
        Cancel at any point, or an Attach that wrote nothing, leaves no project and no
        folder it made; an Attach that stopped after writing keeps the project, said."""
        token = self._token_ready()
        if not token:
            return
        text = self.ask_repo(GITHUB_GET.rstrip("…"), "Pick the repo on GitHub:")
        if text is None:
            return self.say("No project was made.")
        try:
            repo = githubsync.parse_repo(text)
        except githubsync.SyncError as err:
            return self.say(str(err))
        name = self.ask_text("New project", "Name of the project", repo.split("/", 1)[1])
        if name is None:
            return self.say("No project was made.")
        content = self._content_folder()
        if not content:
            return
        registry = self.projects.registry
        try:
            registry._check_name(name)
            root = os.path.normpath(os.path.join(content, pj.check_folder_name(name.strip())))
        except pj.ProjectError as err:
            return self.tell("No project was made", str(err))
        there = (" (it is there already: what it holds is kept, and only what is missing is made)"
                 if os.path.isdir(root) else "")
        had_files = githubsync.has_files(root) if os.path.isdir(root) else False
        if not self.confirm("Get a project from GitHub",
                            f"Make the project \"{name.strip()}\" in {pathsaid(content)} from {repo}?\n\n"
                            f"Its folder {pathsaid(root)}{there} gets its sub folders from AC Toolkit, "
                            f"then {repo} is attached to it as Attach to a repo… does."):
            return self.say("No project was made.")
        try:
            project, root, made = registry.content_project(name, content)
        except pj.ProjectError as err:
            return self.tell("No project was made", str(err))
        self._attach_into(project, root, token, repo)
        if githubsync.link_of(project.name) is not None:
            said = self.said
            self.projects.set_current(project.name)
            return self.say(f"Made the project {project.name} in {pathsaid(root)} from {repo}. " + said)
        if not had_files and githubsync.has_files(root):
            self.projects.set_current(project.name)
            return self.say(f"The project {project.name} was made and kept, but is not attached to {repo}: Attach "
                            f"stopped after writing some files into {pathsaid(root)}. Use Attach to a repo… from "
                            f"{project.name} to compare them with the repo and finish.")
        registry.remove_project(project.name)
        for folder in sorted(made, key=len, reverse=True):     # only what was made here, and only if empty
            try:
                os.rmdir(folder)
            except OSError:
                pass
        self.say(f"No project was made: nothing was taken from {repo}.")

    def _said_first(self, said, name, root):
        """Say what a repo step did, once the project's folders are read again (so every
        panel's lists, the Project tab's among them, show what was written)."""
        self.projects.reread(name)
        self.say(said)
        self.fill_github()

    def _ranges_asked(self, name, parts, replacing=False):
        """The project file's WCID ranges, each that runs into what his other projects
        have asked about as "Add range" asks (leave those numbers out, add it anyway, or
        cancel); the parts to take, or None when he cancelled. `replacing` (Get the
        latest, a whole-project restore): the project's own ranges are about to be
        replaced by these, so running into them is no conflict."""
        own = {(r.first, r.last) for r in self.projects.registry.get(name).ranges} if replacing else set()
        out = []
        for r in parts.ranges:
            found = [f for f in self.projects.survey.conflicts(name, r.first, r.last)
                     if not (own and f[2].startswith("inside this project's own range"))]
            if not found:
                out.append(r)
                continue
            choice = self.ask_conflicts(rangeasks.conflicts_said(name, (r.first, r.last), found))
            if choice is None:
                return None
            if choice == KEEP:
                out.append(r)
                continue
            for a, b in pj.without(r.first, r.last, found):
                piece = r.copy()
                piece.first, piece.last = a, b
                piece.bands = [pj.Band(max(x.first, a), min(x.last, b), x.kind, x.note)
                               for x in r.bands if x.first <= b and a <= x.last]
                out.append(piece)
        taken = pj.Project(parts.name, [], out, list(parts.references), [x.copy() for x in parts.recipe_ranges],
                           [list(m) for m in parts.meant], [x.copy() for x in parts.treasure_ranges],
                           [x.copy() for x in parts.clothing_ranges])
        return taken

    @staticmethod
    def taking_said(name, compared):
        """The question before "Take the repo's" writes anything: how many of his files are replaced and how many are added from the repo
        (the project file is not a file of the user's folder: its ranges are said apart)."""
        pf = githubsync.PROJECT_FILE
        n = sum(1 for p in compared.different if p != pf)
        m = sum(1 for p in compared.only_repo if p != pf)
        repo = compared.remote.repo
        ranges = pf in compared.different or pf in compared.only_repo
        if n:
            text = f"Replace {counted(n, 'file')} in {name} with {repo}'s" + (
                f", and add the {counted(m, 'file')} only in the repo" if m else "") + "? Your copies go to the bin."
        elif m:
            text = f"Add the {counted(m, 'file')} only in {repo} to {name}? None of your files is replaced."
        else:
            text = f"Take {repo}'s ranges for {name}? No file is written."
        return text + (f" {repo}'s ranges are then asked about where they run into another project's."
                       if ranges and (n or m) else "")

    def github_latest(self, ready=None, link=None):
        """Get the latest: the folder brought to the repo's newest version. A file changed
        here and on GitHub stops it before anything is fetched; a file replaced or
        removed goes to the bin. `ready` and `link` are Attach's "Take the repo's": its
        project, and the record `githubsync.taking_link` made, kept only once it is done."""
        ready = ready or self._github_ready()
        if ready is None:
            return
        project, root, token = ready
        link = link or githubsync.link_of(project.name)
        if link is None:
            return self.say(f"{project.name} has no repo: use Upload to a new repo… or Attach to a repo….")
        client, gather = self.github.client, self._gather(project, root)

        def plan(job):
            remote = githubsync.look(client, token, link.repo, job)
            local, _left = gather(job)
            latest = githubsync.plan_latest(link, remote, local)
            if not latest.both:
                githubsync.fetch(client, token, latest, job)
            return latest

        latest, error = self.run_job(f"Get the latest from {link.repo}", plan)
        if error:
            return self._github_failed("Nothing was taken", error, link.repo)
        if latest.both:
            return self.tell("Nothing was taken", f"These files changed both here and on {latest.remote.repo} since "
                             "your folder was last level with it, so nothing was written over and nothing was "
                             "taken:\n\n" + "\n".join(latest.both[:30])
                             + (f"\n… and {len(latest.both) - 30} more" if len(latest.both) > 30 else "")
                             + "\n\nCopy your versions somewhere safe, put them back as they were (or move "
                             "them out of the folder), Get the latest, then make your changes again.")
        pf = parts = None
        if latest.project_data is not None:
            try:
                pf = githubsync.read_project_file(latest.project_data)
            except githubsync.SyncError as err:
                return self.tell("Nothing was taken", str(err))
            parts = self._ranges_asked(project.name, pf.parts, replacing=True)
            if parts is None:
                return self.say(f"Nothing was taken from {latest.remote.repo}: the folder and the ranges are as "
                                "they were.")
        done, error = self.run_job(f"Get the latest from {latest.remote.repo}",
                                   lambda job: githubsync.apply_latest(latest, root, self.bin, job))
        if error:
            self.projects.reread(project.name)
            return self.tell("Get the latest stopped", error)
        if pf is not None:
            self._take_project_file(project.name, root, pf, parts)
        self._keep_link(project.name, githubsync.level(latest.remote))
        said = (f"Took the latest from {latest.remote.repo}: {counted(len(done), 'file')} changed." if done else
                f"{project.name} is level with {latest.remote.repo}: nothing to take.")
        if pf is not None:
            said += f" The project file changed and was taken: {githubsync.summary(pf)}."
        self._said_first(said, project.name, root)

    # ---- History and restoring (core/githubhistory.py; the windows core/githubwindows.py) ----
    def _history_ready(self):
        """(project, root, token, link) for History, or None with a line saying why."""
        ready = self._github_ready()
        if ready is None:
            return None
        project, root, token = ready
        link = githubsync.link_of(project.name)
        if link is None:
            self.say(f"{project.name} has no repo, so no history: use Upload to a new repo… or Attach to a repo….")
            return None
        return project, root, token, link

    @staticmethod
    def _needs_github(error):
        """A history step's failure: one that is the connection says that history is
        GitHub's to give."""
        if error in (github.UNREACHABLE, github.SLOW, github.INSECURE):
            return "The history is kept on GitHub, so it needs a connection. " + error
        return error

    def github_history(self):
        """History…: the repo's uploads, newest first, and what each changed; from there a
        file's own history, or the whole project stepped back."""
        ready = self._history_ready()
        if ready is None:
            return
        project, root, token, link = ready
        client = self.github.client
        trees = githubhistory.Trees(client, token, link.repo)

        def page(n):
            got, error = self.run_job(f"History of {link.repo}", lambda job: githubhistory.uploads(
                client, token, link.repo, link.branch, trees, job, n))
            return got, self._needs_github(error)

        got, error = page(1)
        if error:
            return self._github_failed("No history", error, link.repo)
        self._history = (project, root, token, link, trees)
        window = githubwindows.HistoryWindow(link.repo, got[0], got[1], page, self, self)
        try:
            self.run_window(window)
        finally:
            self._history = None
            window.deleteLater()

    def github_history_offered(self):
        """Whether a right click on a weenie offers its history: GitHub on, signed in, and
        the project picked has a repo."""
        name = self.projects.current()
        return (self.github is not None and self.github.enabled() and bool(self.github.login())
                and name is not None and githubsync.link_of(name) is not None)

    def github_history_of(self, path):
        """The history of one weenie's file on GitHub: the right click's, the Project tab's and
        the Explorer's, through the hand-off (`core/handoff.py`, `accept_file_history`)."""
        paths = [path]
        ready = self._history_ready()
        if ready is None:
            return
        _project, root, _token, _link = ready
        rel = githubsync._rel(root, paths[0])
        if rel is None:
            return self.say(f"{os.path.basename(paths[0])} is not in the project's folder, so it has no history "
                            "on GitHub.")
        self.github_file_history(rel)

    def github_file_history(self, path):
        """Every version of one file, newest first, its differences from the folder's copy,
        and Restore this version."""
        ready = self._history_ready()
        if ready is None:
            return
        project, root, token, link = ready
        client = self.github.client
        from core import places as PL
        mod = self.places.get(PL.MOD) if self.places is not None else ""
        sources = githubsync.sources_for(self.projects, mod or "")

        def page(n):
            got, error = self.run_job(f"History of {path}", lambda job: githubhistory.versions(
                client, token, link.repo, link.branch, path, job, n))
            return got, self._needs_github(error)

        def fetch(version):
            got, error = self.run_job(f"Fetching {path}", lambda job: githubhistory.version_bytes(
                client, token, link.repo, path, version.sha, job))
            return got, self._needs_github(error)

        def here():
            """(the sha of the folder's own copy, or None; the bytes Upload would send)."""
            if path == githubsync.PROJECT_FILE:
                return None, githubsync.project_file(project, root)
            dest = os.path.join(root, *path.split("/"))
            mine = githubsync.file_sha(dest, remembered=False)[0] if os.path.isfile(dest) else None
            found = githubhistory.here_file(root, path, sources, project.name)
            try:
                with open(found, "rb") as fh:
                    return mine, fh.read()
            except (OSError, TypeError):
                return mine, None

        got, error = page(1)
        if error:
            return self.tell("No history", error)
        window = githubwindows.FileHistoryWindow(
            path, got[0], got[1], page, fetch, here,
            lambda v, data, here_sha: self.github_restore_version(project, root, path, v, data, here_sha),
            path != githubsync.PROJECT_FILE, self)
        try:
            self.run_window(window)
        finally:
            window.deleteLater()

    def github_restore_version(self, project, root, path, version, data, here_sha):
        """Restore this version: asks first; his copy to the bin, the version written in
        its place; only the user's folder changes. True when it was restored."""
        if not self.confirm(githubwindows.RESTORE, f"Put back {path} as it was uploaded on {version.when} "
                            f"(\"{version.first_line() or 'no note'}\")?\n\n"
                            + ("Your copy goes to the bin, and this version takes its place. " if here_sha else
                               "Your folder has no copy of it now: this version is written there. ")
                            + "Only your folder changes: it goes to GitHub as a new version at your next Upload."):
            self.say("Nothing was restored.")
            return False
        dest, error = self.run_job(f"Restoring {path}", lambda job: githubhistory.restore_file(
            root, path, data, here_sha, self.bin))
        if error:
            self.tell("Not restored", error)
            return False
        said = f"Restored {path} to the version of {version.when}"
        said += (" (your copy is in the bin)" if here_sha else "") + ": it goes to GitHub at your next Upload."
        self._after_restore([dest], said, project.name)
        return True

    def github_step_back(self, upload):
        """Restore the whole project to this upload…: asks first, saying how many files
        change; every file replaced or removed to the bin. True when it was done."""
        if self._history is None:
            return False
        project, root, token, link, trees = self._history
        client, gather = self.github.client, self._gather(project, root)

        def plan(job):
            head = githubsync.look(client, token, link.repo, job)
            local, _left = gather(job)
            return githubhistory.plan_step_back(head, upload, trees.files(upload.tree, job), local)

        step, error = self.run_job(f"Restore {project.name}", plan)
        if error:
            self.tell("Not restored", self._needs_github(error))
            return False
        takes = step.latest.takes
        if not step.count():
            self.say(f"{project.name}'s folder is already as the upload of {upload.when} had it: nothing to restore.")
            return False
        removed = sum(1 for t in takes if t.sha is None)
        added = sum(1 for t in takes if t.sha is not None and t.here is None)
        replaced = len(takes) - removed - added
        bits = [f"{n} {word}" for n, word in ((replaced, "replaced"), (added, "added"), (removed, "removed")) if n]
        if not self.confirm(githubwindows.STEP_BACK.rstrip("…"),
                            f"Restore {project.name} to the upload of {upload.when} "
                            f"(\"{upload.first_line() or 'no note'}\")?\n\n"
                            f"{counted(len(takes), 'file')} in its folder "
                            f"{'changes' if len(takes) == 1 else 'change'}" + (f": {', '.join(bits)}" if bits else "")
                            + ". Every file replaced or removed goes to the bin first."
                            + (" The project's ranges and lists are set as that upload had them." if
                               step.latest.project_changed else "")
                            + "\n\nOnly your folder changes: it goes to GitHub as a new version at your next Upload."):
            self.say("Nothing was restored.")
            return False

        def fetch(job):
            githubsync.fetch(client, token, step.latest, job)
            return (githubsync.read_project_file(step.latest.project_data)
                    if step.latest.project_data is not None else None)

        pf, error = self.run_job(f"Restore {project.name}", fetch)
        if error:
            self.tell("Restore stopped", self._needs_github(error))
            return False
        # the upload's ranges asked about as Get the latest asks, before any
        # file is written; Cancel restores nothing
        parts = self._ranges_asked(project.name, pf.parts, replacing=True) if pf is not None else None
        if pf is not None and parts is None:
            self.say("Nothing was restored: the folder and the ranges are as they were.")
            return False
        done, error = self.run_job(f"Restore {project.name}",
                                   lambda job: githubsync.apply_latest(step.latest, root, self.bin, job))
        if error:
            self.projects.reread(project.name)
            self.tell("Restore stopped", self._needs_github(error))
            return False
        if pf is not None:
            self._take_project_file(project.name, root, pf, parts)
        self._keep_link(project.name, githubsync.level(step.head))
        said = (f"Restored {project.name} to the upload of {upload.when}: {counted(len(done), 'file')} changed, the "
                f"old ones in the bin" + ("; the project file's ranges taken" if pf is not None else "")
                + ". It goes to GitHub as a new version at your next Upload.")
        self._after_restore(githubhistory.written(step, root), said, project.name)
        return True

    def _after_restore(self, paths, said, name):
        """As any save: each weenie's EmoteScript copy follows it, every panel's lists learn
        of the files, and what was done is said (kept in front of the reading after it)."""
        weenies = [p for p in paths if p.lower().endswith(".sql") and os.path.isfile(p)]
        done = emotefiles.sync_files(weenies, bin=self.bin)
        es = emotefiles.said(done)
        if hasattr(self.projects, "wrote"):
            self.projects.wrote(*paths, *(emotefiles.script_path(p) for p, _plan in done))
        self.say(said + (" " + es if es else ""))
        self.fill_github()

    # ---- Base ACE updates (core/baseupdate.py) ----
    def github_base_ace(self):
        """Check for Base ACE updates…: ask GitHub, say what is newer, and on "Update Base
        ACE" download, build, check and switch to a new library. Each step on its thread."""
        if self.github is None or not self.github.enabled():
            return
        client = self.github.client
        chk, error = self.run_job("Check for Base ACE updates", lambda job: baseupdate.check(client, job))
        if error:
            return self.tell("Base ACE not checked", error)
        window = githubwindows.BaseAceWindow(chk, self)
        try:
            if self.run_window(window) != QDialog.Accepted:
                return self.say("Base ACE is up to date." if not chk.newer() else "Base ACE was not updated.")
        finally:
            window.deleteLater()
        made, error = self.run_job("Update Base ACE", lambda job: baseupdate.update(client, chk, job))
        if error:
            if error == githubsync.CANCELLED:
                error = "Cancelled."
            return self.tell("Base ACE not updated", error + " The library in use is as it was.")
        try:
            baseupdate.switch(made, self.baseace)
        except github.GitHubError as err:
            return self.tell("Base ACE not updated", str(err))
        self.say("Base ACE updated: " + baseupdate.in_use().split(": ", 1)[-1] + ". Panels open now read "
                 "it again; restart the toolkit to be sure every list shows it.")
        self.fill_github()

    def github_use_shipped(self):
        """Use the library that shipped: put it back, after a question."""
        if not baselib.chosen():
            return
        if not self.confirm(GITHUB_SHIPPED, "Put back the Base ACE library that came with the toolkit? The "
                            "updated one is removed; Check for Base ACE updates… can build it again."):
            return
        baseupdate.use_shipped(self.baseace)
        self.say("Base ACE: the library that shipped is in use again. Panels open now read it again; "
                 "restart the toolkit to be sure every list shows it.")
        self.fill_github()

    def github_sign_in(self):
        if self.github is None or not self.github.enabled():
            return
        window = githubsignin.SignIn(self.github, self)
        try:
            if self.run_window(window) == QDialog.Accepted and window.said:
                self.say(window.said)
        finally:
            window.deleteLater()

    def github_sign_out(self):
        if self.github is None or not self.github.login():
            return
        login = self.github.login()
        if not self.confirm(GITHUB_SIGN_OUT, f"Sign out of GitHub as {login}? The sign-in is removed from "
                            f"where it is kept; to sign in again, use your browser or a token."):
            return
        failed = self.github.sign_out()
        self.say(failed or f"Signed out of GitHub: {login} is no longer signed in.")

"""The GitHub drop-down, last in the panel's row while GitHub is turned on:
signing in and out, a project's repo (upload, a new repo, attach, get the latest:
`core/githubsync.py`), History and restoring a version (`core/githubhistory.py`),
and Base ACE updates (`core/baseupdate.py`); the windows are `core/githubwindows.py`.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog
from core import baselib, baseupdate, emotefiles
from core import github, githubhistory, githubsignin, githubsync, githubuse, githubwindows
from core import projectfolders
from core import projects as pj

from .common import (GITHUB_ATTACH, GITHUB_BASE_ACE, GITHUB_BY_BROWSER, GITHUB_BY_TOKEN, GITHUB_HISTORY,
                     GITHUB_INTO, GITHUB_LATEST, GITHUB_NEW, GITHUB_SHIPPED, GITHUB_SIGN_IN, GITHUB_SIGN_OUT,
                     GITHUB_UPLOAD, Item, KEEP)


class GitHubMenu:
    # ---- GitHub --------------------------------------------------------------
    def _github_changed(self, _what):
        # after the click that changed it has returned (a menu item is not deleted under itself)
        QTimer.singleShot(0, self.fill_github)

    def fill_github(self):
        """Show the GitHub drop-down while GitHub is turned on, and fill its menu: who is
        signed in (greyed, the first row); signed in, the project picked and its repo
        (greyed, said when the menu opens) and the repo's rows - "Upload…" and "Get the
        latest" for a project with a repo, "Upload to a new repo…", "Upload to a repo you
        made…" and "Attach to a repo…" for one without; then "Sign in to GitHub…" or "Sign
        out"."""
        if self.github is None:
            return
        on = self.github.enabled()
        self.menu_buttons["github"].setVisible(on)
        m = self.github_menu
        m.clear()
        for key in ("github_upload", "github_new", "github_into", "github_attach", "github_latest",
                    "github_history"):
            self.buttons.pop(key, None)
        login = self.github.login()
        way = self.github.way()
        # which way he signed in, said after who
        who = m.addAction((f"Signed in as {login} " + (GITHUB_BY_BROWSER if way == githubuse.BROWSER
                                                         else GITHUB_BY_TOKEN)) if login else "Not signed in")
        who.setEnabled(False)
        self.github_repo_row = None
        if login:
            self.github_repo_row = m.addAction("")
            self.github_repo_row.setEnabled(False)
            name = self.current()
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
                     ("github_attach", GITHUB_ATTACH, "Fill this new, empty project from a repo on "
                      "GitHub", self.github_attach)))
            m.addSeparator()
            for key, text, tip, slot in rows:
                act = Item(text, m)
                act.setToolTip(tip)
                act.setEnabled(name is not None)
                act.triggered.connect(lambda _=False, f=slot: f())
                self.buttons[key] = act
                m.addAction(act)
            self.say_repo_row()
        # Base ACE updates: ACEmulator's repos are public, so no sign-in is needed
        # (core/baseupdate.py); shown whenever GitHub is turned on
        m.addSeparator()
        act = Item(GITHUB_BASE_ACE, m)
        act.setToolTip("Whether ACEmulator has newer Base ACE content than the library in use, and an "
                       "update built from it. " + baseupdate.in_use())
        act.triggered.connect(lambda _=False: self.github_base_ace())
        self.buttons["github_base_ace"] = act
        m.addAction(act)
        if baselib.chosen():
            act = Item(GITHUB_SHIPPED, m)
            act.setToolTip("Put back the Base ACE library that came with the toolkit")
            act.triggered.connect(lambda _=False: self.github_use_shipped())
            self.buttons["github_shipped"] = act
            m.addAction(act)
        else:
            self.buttons.pop("github_shipped", None)
        m.addSeparator()
        if login and way == githubuse.BROWSER:
            # a browser sign-in reaches only the repos the app may use: the way to change them
            act = Item(githubsignin.CHOOSE, m)
            act.setToolTip("Opens GitHub in your browser, where you pick the repos AC Toolkit may use")
            act.triggered.connect(lambda _=False: githubsignin.open_install())
            self.buttons["github_choose"] = act
            m.addAction(act)
        else:
            self.buttons.pop("github_choose", None)
        if login:
            act = Item(GITHUB_SIGN_OUT, m)
            act.setToolTip("Forget the sign-in where it is kept; you sign in again through your browser or "
                           "with a token")
            act.triggered.connect(lambda _=False: self.github_sign_out())
            self.buttons["github_out"] = act
            self.buttons.pop("github_in", None)
        else:
            act = Item(GITHUB_SIGN_IN, m)
            act.setToolTip("Sign in through your browser, or with an access token made on GitHub")
            act.triggered.connect(lambda _=False: self.github_sign_in())
            self.buttons["github_in"] = act
            self.buttons.pop("github_out", None)
        m.addAction(act)
        self.github_who = who

    def say_repo_row(self):
        """The greyed row under who is signed in: the project picked, its repo and how
        many of its files differ from the version last uploaded or taken - counted
        here, from the files alone, asking GitHub nothing (said again as the menu opens)."""
        row = getattr(self, "github_repo_row", None)
        if row is None:
            return
        name = self.current()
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
        row.setText(f"{name}: {link.repo} · " + (f"{n} file(s) changed here since the last upload" if n
                                                  else "nothing changed here since the last upload"))

    # ---- a project's repo (core/githubsync.py; the windows core/githubwindows.py) ----
    def _github_ready(self):
        """(project, root, token) for a repo step, or None with a line saying why."""
        if self.github is None or not self.github.enabled():
            return None
        name = self.current()
        if name is None:
            self.say("Pick a project first.")
            return None
        project = self.projects.registry.find(name)
        root = projectfolders.root_of(project) if project is not None else None
        if not root or not os.path.isdir(root):
            self.say(f"{name} has no folder on this computer: assign one first.")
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
        return project, root, token

    @staticmethod
    def _outside(error):
        """A repo step's failure that a browser sign-in gives for a repo it cannot reach."""
        for form in (githubsync.GONE, githubsync.TOKEN_WRITE):
            head, _, tail = form.partition("{repo}")
            if error.startswith(head) and error.endswith(tail):
                return True
        return False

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
        githubsync.keep_link(project.name, new)
        self.say(f"Uploaded {len(chosen)} file(s) to {remote.repo} as a new version: \"{note}\"."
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
        text = self.ask_text(GITHUB_INTO.rstrip("…"), "Your repo on GitHub (owner/name, or its address)", suggested)
        if text is None:
            return self.say("Nothing was uploaded.")
        try:
            repo = githubsync.parse_repo(text)
        except githubsync.SyncError as err:
            return self.say(str(err))
        self.github_upload(repo=repo, made=True)

    def github_attach(self):
        """Attach to a repo…: only into a project whose folder holds no file yet - every
        file of the repo written into it, and its project file's ranges taken."""
        ready = self._github_ready()
        if ready is None:
            return
        project, root, token = ready
        if githubsync.link_of(project.name) is not None:
            return self.say(f"{project.name} is already attached to a repo.")
        if githubsync.has_files(root):
            return self.tell("Not attached", f"Attach goes only into a new, empty project, and {project.name}'s "
                             "folder already holds files. Make a project with New project…, then Attach to a "
                             "repo… from it.")
        text = self.ask_text(GITHUB_ATTACH.rstrip("…"), "The repo on GitHub (owner/name, or its address)")
        if text is None:
            return
        try:
            repo = githubsync.parse_repo(text)
        except githubsync.SyncError as err:
            return self.say(str(err))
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
            githubsync.apply_project_file(self.projects.registry, project.name, root, pf, parts)
        githubsync.keep_link(project.name, githubsync.level(remote))
        said = (f"Attached {project.name} to {remote.repo}: {count} file(s) written"
                + (f"; the project file set {githubsync.summary(pf)}." if pf is not None else
                   "; the repo has no project file, so no ranges were set."))
        self._said_first(said, project.name, root)

    def _said_first(self, said, name, root):
        """Say what a repo step did, kept in front of the reading of the folder it starts
        (as a Delete's line is, `_lead`)."""
        self._result = said
        self.refresh(pick=name)
        self._queue([root])
        self.say(said)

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
            choice = self.ask_conflicts(self._conflicts_said(name, (r.first, r.last), found))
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

    def github_latest(self):
        """Get the latest: the folder brought to the repo's newest version. A file changed
        here and on GitHub stops it before anything is fetched; a file replaced or
        removed goes to the bin."""
        ready = self._github_ready()
        if ready is None:
            return
        project, root, token = ready
        link = githubsync.link_of(project.name)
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
            self.refresh()
            return self.tell("Get the latest stopped", error)
        if pf is not None:
            githubsync.apply_project_file(self.projects.registry, project.name, root, pf, parts)
        githubsync.keep_link(project.name, githubsync.level(latest.remote))
        said = (f"Took the latest from {latest.remote.repo}: {len(done)} file(s) changed." if done else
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
        name = self.current()
        return (self.github is not None and self.github.enabled() and bool(self.github.login())
                and name is not None and githubsync.link_of(name) is not None)

    def github_history_of_selected(self):
        """The right click's "History on GitHub…": the history of the weenie's file."""
        paths = self.weenie_paths()
        if len(paths) != 1:
            return self.say("Pick one weenie to see its history.")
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
                            f"{len(takes)} file(s) in its folder change" + (f": {', '.join(bits)}" if bits else "")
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
            self.refresh()
            self._queue([root])
            self.tell("Restore stopped", self._needs_github(error))
            return False
        if pf is not None:
            githubsync.apply_project_file(self.projects.registry, project.name, root, pf, parts)
        githubsync.keep_link(project.name, githubsync.level(step.head))
        said = (f"Restored {project.name} to the upload of {upload.when}: {len(done)} file(s) changed, the old "
                "ones in the bin" + ("; the project file's ranges taken" if pf is not None else "")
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
        self._result = said + (" " + es if es else "")
        self.refresh(pick=name)
        self.say(self._result)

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

    def run_window(self, window):
        """Show a window and wait for it to close (a test replaces this to drive it)."""
        return window.exec()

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

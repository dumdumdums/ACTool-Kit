"""A project and its GitHub repo: Upload, Attach and Get the latest, with no git program.

No git program and no new dependency ("done so someone doesn't
have to install a 2nd piece of software"): everything here is GitHub's REST API
through `core/github.py`, and the files are compared by their git blob sha, worked
out here with `hashlib` exactly as git does (`blob_sha`), so the toolkit knows which
files differ from the repo without fetching them. No Qt in this module: the windows
and the threads are `core/githubwindows.py`'s, the menu the Project panel's.

**What goes up.** Every file under the project's root (`core.projectfolders.root_of`),
at its path below the root, `/` between parts (a scripted fight's `Fights` folder, beside `sql`, is not under the
root of a project whose folders are all inside `sql`: `outside_folders` names it in "Not sent"); and three kinds of file that live
elsewhere on the user's machine:

* `AC Toolkit project.json` at the top of the repo (`PROJECT_FILE`, the name mine): what
  the toolkit keeps about the project outside its folder - all three kinds of range
  (WCID ranges with their bands, recipe id ranges, treasure type ranges with theirs:
  "yes all three ranges"), the bands' names and the ranges' notes and colours, the
  reference marks, the stock treasure tables marked meant (`core.projects.parts_blob`),
  the Landblock editor's "To place" list (`core.toplace`), and which Complex Encounter
  boxes are placeholders (`core.encounter.stubs`, their paths below the root). Made
  afresh at each Upload, never written into the user's folder.
* the saved encounters and the quest templates saved from this project ("send these,
  also any quest builder ones as well"): each such file names the project it was saved
  from (its `project`), and those that name this one go up as
  `encounter templates/<file>` and `quest templates/<file>` - the folders the templates folder
  keeps them in (`core.templateproject.BESIDE`).
* a file of the clothing mod's `json` folder that a weenie of the project names as its
  ClothingBase (PropertyDataId 7): an NPC's look file, and any custom ClothingBase of
  another weenie ("send an npc's look file, as well as any custom clothingmod bases for
  other weenies"), as `ClothingMod/<file>`. Read only: nothing in the mod's folder is
  ever written, moved or removed. A file of the same name already in the project's
  folder is the one sent.

On another machine every file is written into the project's folder alone, at its repo
path: the mod's files into `<root>/ClothingMod`, the templates into
`<root>/encounter templates` and `<root>/quest templates`.

**Never sent**: favourites, window sizes, the theme, prompts turned off, which project is
the template library (all the settings'); and files whose names start with a dot, the
toolkit's own temporary files, `Thumbs.db` and `desktop.ini`, and a file over 100 MB
(GitHub refuses one; said), and a link (said: `NOT_SENT_LINK`). Files a repo keeps for GitHub's own page - a top-level
README, LICENSE, `.gitignore`, `.gitattributes`, `.github/` (`kept_on_github`) - are left
where they are: never listed, removed or brought down.

**Links are never followed** (`folder_files`, `open_inside`): nothing outside the folder a
file is sent from may go up. The walk never goes into a link and never lists one: a
symlink, to a file or a folder, and on Windows a junction or any reparse point naming
another place (`is_link`). Each file is read through `open_inside`, which opens it without
following a link in any part of its path below its folder - on Linux each part opened in
the one before with `O_NOFOLLOW`; on Windows, which has no `O_NOFOLLOW`, every part looked
at with `lstat` first, the file opened, and the open file then checked to be the one looked
at (its volume and file number) and inside the folder once resolved - and only a plain file
is read. So a file swapped for a link between the walk and the read sends nothing from
outside: the check is of the file opened, not its name again. A link, a file gone or
changed, one that may not be read, is left out of the list; one changed or gone by the
time it is sent stops the upload before the branch moves (`MOVED_HERE`).

**Nothing from a repo is written outside the project's folder, or through a link**
(`Place`, `write_inside`, `look_inside`): Get the latest, Attach and History's restores all
write through `Place`. A repo path is refused when it is empty, starts at the top of a disk,
holds "..", ".", an empty part, a backslash, a colon or a control character, or on Windows
names a device or ends in a dot or a space (`path_refusal`). Before anything is written every
path is looked at (`refusals`): a folder in its path that is a link (a symlink, a junction,
any reparse point naming another place: `is_link`) or a file, or a link or a folder where the
file goes, refuses it; one refused file stops the whole step with nothing written, each such
file named with why (`REFUSED_FILES`; taking the rest would record the
folder as level with the repo, and the next Upload would remove the file refused from
GitHub). Then each file is written as it was looked at, checking what it opens: on Linux
each folder opened in the one before with `O_NOFOLLOW` and held open, the temporary file made
new in it (`O_EXCL`, which follows no link) and renamed in it, so a folder swapped for a link
after the look does not move the write; on Windows, which has neither `O_NOFOLLOW` nor
`dir_fd`, each folder looked at with `lstat`, the temporary file made new (`O_EXCL`), checked
to be the file at that name and inside the folder once resolved (removed if not), and the
file in place checked again after the swap. What Windows' standard library cannot rule out:
a folder swapped for a junction in the instant between that last check and the rename; it is
then said (`WHY_SWAPPED`), not undone; and a folder moved away there after its file was
written beside its place keeps that temporary file, inside the project (never sent). A file is written whole beside its place first, so a
refusal or a failure leaves nothing half written.

**What is kept** (`Link`, in the toolkit's data folder, "github projects.json", per
project, never in a project folder): the repo, its branch, the commit the folder was
last brought level with, and every file's blob sha at that commit - so a file changed
here, one changed on GitHub and one changed on both can be told apart, and History and
restoring (later pull requests) have what they need. The token is never in it.

**Upload** (`plan_upload`, `upload`): only from the commit the folder matches - if the
repo has moved on, "Get the latest" first. Each version is one commit, made only by
Upload, with the note he types. The files go up in batches (`BATCH_FILES`,
`BATCH_BYTES`, mine): each batch one "Create a tree" on the last, the text of each file
in the request; a file that is not UTF-8 text first as a blob of its own. Then one
commit, the tree read back and compared file by file with what was meant, and only then
the branch moved - never forced: if anyone moved it meanwhile GitHub refuses and nothing
changed. Cancelled or failed before that, the repo is as it was.

**A first upload** goes into a repo made here ("Upload to a new repo…", with GitHub's
README) or one he made on GitHub himself ("Upload to a repo you made…":
"yes", a token limited to chosen repos may not be allowed to make one), and only into one
holding nothing but its page files (`NOT_EMPTY` says what to do otherwise). A repo with no
commit at all (made without "Add a README file") is looked at with `look(first=True)` and
gets a README.md as its first commit through "Create or update file contents" - the way
GitHub's documentation gives to start an empty repo, the Git database calls needing a
branch (`core/github.py`, `first_file`) - made only once he has pressed Upload, and then
the files go up on top of it as above (the README and its words). If
the upload then stops, the repo holds that README alone, which a first upload still goes
into, and the sentence says so (`README_STAYS`).

**Get the latest** (`plan_latest`, `fetch_latest`, `apply_latest`): a file changed only on
GitHub is taken; one changed only here is left; one changed on both stops everything,
naming the files, before anything is fetched or written. Every file is fetched before
any is written, its sha checked; then a file replaced or removed goes to the bin first
(the caller's `bin`), and one the bin refuses stops it there, saying what was done. A
change to the project file is taken (`apply_project_file`) and said in one line - its WCID
ranges asked about by the panel first where one runs into another project's, Cancel taking nothing at all.

**Attach** (`fetch_all`, `write_all`): into a project whose folder holds no file, every file written as new, never over one. Into a project whose
folder already holds files, nothing is written by Attach itself: the repo and
the folder are compared (`compare`, each file of the folder hashed afresh by `gather`, on
the step's thread), and he keeps the user's folder (the record made level with the repo, so the
differences are his next Upload's) or takes the repo's - the record made as if the folder
had been level with itself (`taking_link`), so today's Get the latest takes every file
that differs or is only in the repo, and nothing else.

What GitHub says it does with each call is cited in `core/github.py`.
"""
import base64
import datetime
import errno
import hashlib
import json
import os
import re
import stat
import threading
import time
from dataclasses import dataclass, field

from .counting import counted
from . import projects as P
from . import keptfile, projectfolders, safewrite, settings
from . import github
from .github import GitHubError, HttpError

PROJECT_FILE = "AC Toolkit project.json"
FORMAT = 1                     # the project file's format
MOD_FOLDER = "ClothingMod"
ENCOUNTERS = "encounter templates"     # core.templateproject.ENCOUNTER_FOLDER
QUESTS = "quest templates"             # core.templateproject.QUEST_FOLDER
STATE_FILE = "github projects.json"
STATE_VERSION = 1
FILE_MAX = 100 * 1024 * 1024   # GitHub refuses a file larger
BATCH_FILES = 200              # files in one "Create a tree"
BATCH_BYTES = 4 * 1024 * 1024  # text in one "Create a tree"
WAITS = 3                      # a rate limit waited out this many times in one job
WAIT_MOST = 300                # and never longer than this at once, in seconds

NEW, CHANGED, REMOVED = "new", "changed", "removed"

# the sentences said: chosen here, never GitHub's own text
NOT_A_REPO = ("That is not a repo's name: write it as owner/name (for example yourname/MyProject), "
              "or paste its address from GitHub.")
GONE = ("{repo} could not be found on GitHub: it may have been deleted or renamed, or the token "
        "was not given access to it.")
EMPTY = ("{repo} has nothing in it yet, so there is nothing to take from it. To send a project into it, "
         "use Upload to a repo you made… from that project.")
TOO_BIG = "{repo} holds more files than GitHub will list at once: the toolkit cannot work with it."
NOT_EMPTY = ("{repo} already holds files, so nothing was sent: a project uploads only into a repo holding "
             "nothing but its README, LICENSE or .gitignore. If it already holds a project, use Get a project "
             "from GitHub… to make a project of it, or Attach to a repo… from this project to compare the two.")
BEHIND = ("{repo} has changed since your folder was last brought level with it. Use Get the latest "
          "first, then Upload.")
NO_WRITE = ("You can Get the latest from {repo}, but your GitHub account cannot write to it, so "
            "Upload cannot send anything. Ask its owner to add you, with write access.")
NO_WRITE_FIRST = ("Your GitHub account cannot write to {repo}, so nothing can be uploaded into it. Choose a "
                  "repo of your own, or ask its owner to add you with write access.")
TOKEN_WRITE = ("GitHub refused to write to {repo}: the token needs Contents: Read and write for "
               "this repo. Nothing changed on GitHub.")
NO_MAKE = "GitHub refused to make the repo."      # the reason is added by the window (core/githubsignin.py)
NAME_TAKEN = "GitHub would not make a repo called {name}: you may already have one of that name."
FIRST_README = ("{repo} has no commit yet: a README.md is made in it first, as GitHub's \"Add a README "
                "file\" makes one, then your files go up as this version.")
README_STAYS = ("Only the README.md made first went up, as GitHub's own \"Add a README file\" would make it: "
                "use Upload to a repo you made… again to send the files.")
README_NOTE = "Initial commit"         # the README's own commit, as GitHub names one it makes
RACED = ("Not uploaded: {repo} changed while the files were going up. Nothing changed on GitHub. "
         "Use Get the latest, then Upload again.")
NOT_SAME = ("Not uploaded: what GitHub holds did not match what was sent. Nothing changed on "
            "GitHub: try again.")
MOVED_HERE = "Not uploaded: {path} changed while the files were going up. Nothing changed on GitHub."
NOT_FETCHED = ("A file GitHub sent was not the file asked for: nothing was written. Try again "
               "later.")
NOTHING = "Nothing to upload: every file ticked is already as GitHub has it."
NO_NOTE = "Type a note saying what changed: it is kept with this version."
CANCELLED = "Cancelled: nothing changed on GitHub."
NEWER = ("{name} was written by a newer version of the toolkit (format {got}; this one reads {want}): "
         "update the toolkit first.")
NOT_SENT_LINK = "{path} is a link to somewhere else: left out"
UNREADABLE = "{name} in the repo could not be read: {why}."
CHANGED_SINCE = "{path} changed while the files were being fetched: nothing more was written."
# a file from a repo that is not written (`path_refusal`, `look_inside`, `Place`); the words mine
REFUSED_FILES = ("Nothing was written: {files} from the repo cannot be written inside the project's "
                 "folder, and nothing from a repo is ever written anywhere else.")
REFUSED_ONE = "{path} was not written: {why}."
WHY_PATH = "its path in the repo leads out of the project's folder"
WHY_ABSOLUTE = "its path in the repo starts at the top of a disk, not inside the project's folder"
WHY_NAME = "its name cannot be a file's name on this computer"
WHY_LINK_FOLDER = "{folder} in the project's folder is a link to somewhere else, and nothing is written through a link"
WHY_LINK_FILE = "the project's folder holds a link of that name, and a link is never written through or replaced"
WHY_NOT_FOLDER = "{folder} in the project's folder is a file, not a folder"
WHY_NOT_FILE = "the project's folder holds a folder or something other than a file of that name"
WHY_OUTSIDE = "its folder in the project's folder leads somewhere else once followed"
WHY_SWAPPED = ("a folder in its path was changed into a link while it was written: look at what is there "
               "before going on")


class SyncError(GitHubError):
    """A step refused or failed, said in plain words."""


class Cancelled(SyncError):
    def __init__(self, text=CANCELLED):
        super().__init__(text)


# ---- names ----------------------------------------------------------------------------
_REPO = re.compile(r"([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100})")


def parse_repo(text):
    """"owner/name" from what he typed or pasted: owner/name, or the repo's address on
    GitHub (with or without .git). SyncError for anything else."""
    t = str(text or "").strip()
    t = re.sub(r"^(https?://)?(www\.)?github\.com/", "", t, flags=re.I)
    t = t.rstrip("/")
    if t.lower().endswith(".git"):
        t = t[:-4]
    m = _REPO.fullmatch(t)
    if not m or m.group(2) in (".", ".."):
        raise SyncError(NOT_A_REPO)
    return f"{m.group(1)}/{m.group(2)}"


def repo_name_for(project_name):
    """A name GitHub takes for a new repo, from the project's: letters, digits, `.` and
    `-`, spaces becoming `-` (no underscores, as his file names have none)."""
    t = re.sub(r"[^A-Za-z0-9.-]+", "-", str(project_name).strip()).strip("-.")
    return t[:100] or "ACToolkitProject"


def kept_on_github(path):
    """A file the repo keeps for GitHub's own page, never brought down, listed or removed."""
    low = path.lower()
    if low.startswith(".github/"):
        return True
    if "/" in low:
        return False
    return low in (".gitignore", ".gitattributes") or low.startswith(("readme", "license", "licence"))


def _skipped(name):
    low = name.lower()
    return (name.startswith(".") or low.endswith((safewrite.SUFFIX, ".tmp", "~"))
            or low in ("thumbs.db", "desktop.ini"))


def blob_sha(data):
    """The sha git gives a file of these bytes (a "blob"): what GitHub lists for it."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# ---- what is kept per project ---------------------------------------------------------
@dataclass
class Link:
    """A project's repo, and the commit and files the folder was last level with."""
    repo: str
    branch: str
    commit: str = ""
    files: dict = field(default_factory=dict)      # repo path -> blob sha at `commit`
    when: str = ""

    def blob(self):
        return {"repo": self.repo, "branch": self.branch, "commit": self.commit,
                "files": dict(sorted(self.files.items())), "when": self.when}


def _state_path():
    return os.path.join(settings.data_dir(), STATE_FILE)


def _read_state():
    return keptfile.read(_state_path(), STATE_VERSION)


def _state_to_save():
    """The same to change and write back: OSError when the file there does not read (`core/keptfile.py`)."""
    return keptfile.read_to_save(_state_path(), STATE_VERSION)


def _write_state(projects):
    keptfile.write(_state_path(), STATE_VERSION, projects)


def _key_in(projects, name):
    want = str(name).strip().casefold()
    return next((k for k in projects if k.casefold() == want), None)


def link_of(name):
    """The project's Link, or None when it has no repo."""
    projects = _read_state()
    key = _key_in(projects, name)
    b = projects.get(key) if key is not None else None
    try:
        return Link(str(b["repo"]), str(b["branch"]), str(b.get("commit", "")),
                    {str(k): str(v) for k, v in (b.get("files") or {}).items()}, str(b.get("when", "")))
    except (KeyError, TypeError, AttributeError):
        return None


def keep_link(name, link):
    projects = _state_to_save()
    key = _key_in(projects, name)
    if key is not None:
        projects.pop(key)
    projects[str(name)] = link.blob()
    _write_state(projects)


def rename_link(old, new):
    """The project was renamed: its repo goes with it. OSError when that cannot be kept."""
    projects = _state_to_save()
    key = _key_in(projects, old)
    if key is None:
        return
    projects[str(new)] = projects.pop(key)
    _write_state(projects)


def drop_link(name):
    projects = _state_to_save()
    key = _key_in(projects, name)
    if key is not None:
        projects.pop(key)
        _write_state(projects)


def repos_by_project():
    """[(project name, repo)] for every project with a repo kept, by name; read from what is
    kept alone, asking GitHub nothing."""
    out = []
    for name, b in _read_state().items():
        repo = b.get("repo") if isinstance(b, dict) else None
        if isinstance(repo, str) and repo:
            out.append((str(name), repo))
    return sorted(out, key=lambda t: t[0].casefold())


def attached_repos():
    """Every repo one of his projects is attached to: {repo, case ignored: project name}."""
    out = {}
    for name, b in _read_state().items():
        repo = b.get("repo") if isinstance(b, dict) else None
        if isinstance(repo, str) and repo:
            out.setdefault(repo.casefold(), str(name))
    return out


# ---- the repos his sign-in reaches (the window of Attach and Upload to a repo you made) --
LIST_MOST = 1000               # repos listed at most; any other is written in


def list_repos(client, token, browser, job):
    """The repos this sign-in reaches, newest pushed first: (rows, cut), each row as
    `github.Client.my_repos` gives it, `cut` True when more than `LIST_MOST` were there.
    A pasted token: GET /user/repos, which GitHub sorts. A browser sign-in: each of the
    app's installations' repos (only those he let the app use), sorted here."""
    rows = []
    if not browser:
        n = 1
        while len(rows) <= LIST_MOST:
            job.tell(f"Asking GitHub for your repos (page {n})…")
            page = job.call(client.my_repos, token, n)
            rows.extend(page)
            if len(page) < github.PAGE:
                break
            n += 1
    else:
        installs, n = [], 1
        while True:
            job.tell("Asking GitHub where AC Toolkit may go…")
            page = job.call(client.installations, token, n)
            installs.extend(i["id"] for i in page if isinstance(i.get("id"), int))
            if len(page) < github.PAGE:
                break
            n += 1
        for install in installs:
            n = 1
            while len(rows) <= LIST_MOST:
                job.tell(f"Asking GitHub for the repos AC Toolkit may use (page {n})…")
                page = job.call(client.installation_repos, token, install, n)
                rows.extend(page)
                if len(page) < github.PAGE:
                    break
                n += 1
        rows.sort(key=lambda r: r["pushed"], reverse=True)
    return rows[:LIST_MOST], len(rows) > LIST_MOST


# ---- a job: progress, cancelling, waiting out a rate limit -----------------------------
class Job:
    """What a long step reports to and is stopped by. `tell(text, done, total)` is
    called from the step's own thread; `cancel()` may be called from any."""

    def __init__(self, tell=None, sleep=time.sleep):
        self._tell = tell or (lambda *_a: None)
        self._sleep = sleep
        self.stopped = False
        self.waited = 0

    def cancel(self):
        self.stopped = True

    def check(self):
        if self.stopped:
            raise Cancelled()

    def tell(self, text, done=0, total=0):
        self._tell(text, done, total)

    def call(self, fn, *args):
        """`fn(*args)`, waiting and asking again when GitHub says to wait (a rate limit),
        at most `WAITS` times, each wait cut into short steps that a Cancel ends."""
        while True:
            self.check()
            try:
                return fn(*args)
            except HttpError as err:
                if err.wait is None or self.waited >= WAITS or err.wait > WAIT_MOST:
                    raise
                self.waited += 1
                end = time.monotonic() + err.wait
                while time.monotonic() < end:
                    self.check()
                    self.tell(f"GitHub asked to wait: trying again in {int(end - time.monotonic()) + 1} s")
                    self._sleep(min(0.5, max(0.0, end - time.monotonic())))


# ---- the project file -----------------------------------------------------------------
def _rel(root, path):
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(root))
    if rel == "." or rel.startswith(".." + os.sep) or rel == ".." or os.path.isabs(rel):
        return None
    return rel.replace(os.sep, "/")


def project_file(project, root):
    """The bytes of `PROJECT_FILE` for this project, as it stands now: the same project
    gives the same bytes, so an unchanged project is not a change."""
    from . import toplace
    from .encounter import stubs
    blob = {"format": FORMAT,
            "about": "AC Toolkit's own record of this project: its ranges and lists. Taken by "
                     "Attach to a repo and Get the latest; not a file the server reads.",
            "project": project.name, **P.parts_blob(project),
            "to place": [g.blob() for g in toplace.load(project.name)],
            "placeholders": []}
    for e in sorted(stubs.kept(project.name), key=lambda e: str(e.get("path"))):
        rel = _rel(root, e["path"]) if root else None
        if rel is None:
            continue
        blob["placeholders"].append({"path": rel, "wcid": e.get("wcid"), "name": e.get("name", ""),
                                     "kind": e.get("kind", ""), "size": e.get("size"),
                                     "sha256": e.get("sha256"), **({"filled": True} if e.get("filled") else {})})
    return (json.dumps(blob, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


@dataclass
class ProjectFile:
    parts: object                  # a core.projects.Project: ranges, marks, meant
    to_place: list
    placeholders: list


def read_project_file(data):
    """The project file's bytes read; SyncError when it is newer or does not read."""
    try:
        blob = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as err:
        raise SyncError(UNREADABLE.format(name=PROJECT_FILE, why=err)) from None
    if not isinstance(blob, dict) or not isinstance(blob.get("format"), int):
        raise SyncError(UNREADABLE.format(name=PROJECT_FILE, why="it is not a project file"))
    if blob["format"] > FORMAT:
        raise SyncError(NEWER.format(name=PROJECT_FILE, got=blob["format"], want=FORMAT))
    try:
        parts = P.parts_from(blob)
    except P.ProjectError as err:
        raise SyncError(UNREADABLE.format(name=PROJECT_FILE, why=err)) from None
    to_place = [b for b in blob.get("to place") or () if isinstance(b, dict)]
    holders = [b for b in blob.get("placeholders") or () if isinstance(b, dict) and isinstance(b.get("path"), str)]
    return ProjectFile(parts, to_place, holders)


def apply_project_file(registry, name, root, pf, parts=None):
    """Take a project file for the project: its ranges and marks (or `parts`, the same
    after his answers about conflicting ranges), its To place list, its placeholders
    (their paths made this machine's). OSError, all it could take taken, when its To place
    list could not be kept or the project list could not be saved."""
    from . import toplace
    from .encounter import stubs
    registry.set_parts(name, parts if parts is not None else pf.parts)
    groups = []
    for b in pf.to_place:
        try:
            groups.append(toplace.from_blob(b))
        except ValueError:
            continue
    refused = None
    try:
        toplace.save(name, groups)
    except OSError as err:
        refused = err                      # the rest is still taken; said by the caller
    entries = []
    for e in pf.placeholders:
        rel = e["path"]
        if path_refusal(rel):
            continue
        entries.append(dict(e, path=os.path.join(root, *rel.split("/"))))
    stubs.keep_all(name, entries)
    if refused is not None:
        raise refused


def summary(pf):
    """The project file in a few words: what it sets."""
    p = pf.parts
    bits = [f"{counted(len(p.ranges), 'WCID range')}"]
    if p.recipe_ranges:
        bits.append(f"{counted(len(p.recipe_ranges), 'recipe id range')}")
    if p.treasure_ranges:
        bits.append(f"{counted(len(p.treasure_ranges), 'treasure type range')}")
    if pf.to_place:
        bits.append(f"{counted(len(pf.to_place), 'To place list')}")
    if pf.placeholders:
        bits.append(f"{counted(len(pf.placeholders), 'placeholder')}")
    return ", ".join(bits)


# ---- what the folder holds ------------------------------------------------------------
@dataclass
class Local:
    path: str                      # its repo path
    sha: str
    size: int
    source: str = ""               # the file read; "" for the project file
    data: bytes = None             # the project file's bytes
    what: str = "folder"           # folder, mod, encounter, quest, project
    base: str = ""                 # the folder it must be inside; "" for the one it is in

    def read(self):
        """The file's bytes, read without following a link (`open_inside`): OSError
        when it is a link now, is gone, or changed while it was read."""
        if self.data is not None:
            return self.data
        base = self.base or os.path.dirname(self.source)
        rel = _rel(base, self.source)
        if rel is None:
            raise OSError(errno.EINVAL, "not inside its folder", self.source)
        return read_inside(base, rel)[0]


# ---- reading a file to send: never through a link -------------------------------------
_REPARSE_POINT = 0x400             # FILE_ATTRIBUTE_REPARSE_POINT (Windows)
_NAME_SURROGATE = 0x20000000       # a reparse tag naming another place: a symlink (0xA000000C), a junction (0xA0000003)
OPEN_AT = (hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")      # Linux; never on Windows
           and {os.open, os.mkdir, os.stat, os.unlink, os.rename, os.link} <= os.supports_dir_fd)


def is_link(st):
    """Whether a stat taken without following links (`os.lstat`, `DirEntry.stat(follow_symlinks=
    False)`) is of a link: a symlink, or on Windows a junction or another reparse point
    naming another place."""
    if stat.S_ISLNK(st.st_mode):
        return True
    if getattr(st, "st_file_attributes", 0) & _REPARSE_POINT:
        tag = getattr(st, "st_reparse_tag", 0)
        return bool(tag & _NAME_SURROGATE)
    return False


def _refused(base, rel, why):
    return OSError(errno.ELOOP, why, os.path.join(base, *rel.split("/")))


def _within(base, path):
    b = os.path.normcase(os.path.realpath(base))
    r = os.path.normcase(os.path.realpath(path))
    try:
        return os.path.commonpath([b, r]) == b
    except ValueError:             # another drive
        return False


def _open_at(base, parts):
    """Linux: each part opened in the folder before it, never through a link."""
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    folder = os.open(base, flags | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            inner = os.open(part, flags | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=folder)
            os.close(folder)
            folder = inner
        return os.open(parts[-1], flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    finally:
        os.close(folder)


def _open_checked(base, parts):
    """Windows (no `O_NOFOLLOW`): every folder in the path looked at first, then the file
    opened and checked to be the one looked at - not a link, whose own volume and file
    number are not its target's - and inside the folder once resolved, which catches a
    folder swapped for a link after it was looked at."""
    rel = "/".join(parts)
    here = base
    for part in parts[:-1]:
        here = os.path.join(here, part)
        st = os.lstat(here)
        if is_link(st) or not stat.S_ISDIR(st.st_mode):
            raise _refused(base, rel, "a folder in its path is a link")
    path = os.path.join(here, parts[-1])
    before = os.lstat(path)            # a link's own: the file opened through one is another
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0))
    try:
        now = os.fstat(fd)
        if (now.st_dev, now.st_ino) != (before.st_dev, before.st_ino):
            raise _refused(base, rel, "swapped while it was opened")
        if not _within(base, path):
            raise _refused(base, rel, "outside its folder once resolved")
    except BaseException:
        os.close(fd)
        raise
    return fd


def open_inside(base, rel):
    """(open binary file, its fstat) for `rel` ("/" between parts) below the folder
    `base`, opened without following a link in any part below `base`. OSError when a
    part is a link, when it is not a plain file, or when it is not inside `base`."""
    parts = str(rel).split("/")
    if not rel or any(p in ("", ".", "..") for p in parts):
        raise OSError(errno.EINVAL, "not a path below its folder", rel)
    fd = _open_at(base, parts) if OPEN_AT else _open_checked(base, parts)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise _refused(base, rel, "not a plain file")
        return os.fdopen(fd, "rb"), st
    except BaseException:
        os.close(fd)
        raise


def _read_open(fh, st, base, rel):
    if st.st_size > FILE_MAX:
        raise OSError(errno.EFBIG, "over 100 MB", rel)
    data = fh.read(st.st_size + 1)
    if len(data) != st.st_size:
        raise _refused(base, rel, "changed while it was read")
    return data


def read_inside(base, rel):
    """(bytes, fstat) of `rel` below `base`, through `open_inside`."""
    fh, st = open_inside(base, rel)
    with fh:
        return _read_open(fh, st, base, rel), st


def sent_sha(base, rel, on_data=None):
    """(blob sha, size) of a file to send, read through `open_inside` and hashed every
    time: what Upload, Get the latest, Attach and stepping back decide from is never a
    remembered hash (`file_sha` says why). The hash is kept for `file_sha`. `on_data`,
    given, is called with the bytes read, before they are hashed - so a caller that
    needs them too (`gather`, for a weenie's ClothingBase ids) shares this read instead
    of reading the file a second time."""
    fh, st = open_inside(base, rel)
    with fh:
        data = _read_open(fh, st, base, rel)
        if on_data is not None:
            on_data(data)
        sha = blob_sha(data)
    _remember(os.path.join(base, *rel.split("/")), st, sha)
    return sha, st.st_size


# ---- writing a file from a repo: only inside the project's folder, never through a link ----
WINDOWS = os.name == "nt"          # names Windows will not take as a file's are refused there
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class Refused(OSError):
    """A file from a repo that is not written: `rel` its repo path, `why` in words."""

    def __init__(self, rel, why):
        super().__init__(errno.EPERM, why, rel)
        self.rel, self.why = rel, why


def path_refusal(rel):
    """Why the repo path `rel` cannot be a file inside a project's folder, or None: one
    that is empty, starts at the top of a drive or a disk, has an empty part, ".", ".." or
    a part holding a backslash, a colon (a drive, or a stream on Windows) or a control
    character; on Windows, a part Windows takes as a device or cuts short."""
    if not isinstance(rel, str) or not rel:
        return WHY_PATH
    if rel.startswith(("/", "\\")) or (len(rel) > 1 and rel[1] == ":"):
        return WHY_ABSOLUTE
    for p in rel.split("/"):
        if p in ("", ".", ".."):
            return WHY_PATH
        if "\\" in p or ":" in p or any(ord(c) < 32 for c in p):
            return WHY_NAME
        if WINDOWS and (p.split(".")[0].strip().lower() in _RESERVED or p[-1] in ". "):
            return WHY_NAME
    return None


def look_inside(base, rel):
    """(why it cannot be written, or None; the lstat of the file there, or None when
    there is none) for the repo path `rel` below `base`, nothing followed: every folder
    in its path that is there must be a plain folder, not a link, and the file, when
    there, a plain file. Writing checks again what it opens (`Place`): this is the look
    taken before anything is written, so a refusal stops a step with nothing done."""
    why = path_refusal(rel)
    if why:
        return why, None
    parts, here = rel.split("/"), base
    for n, part in enumerate(parts):
        here = os.path.join(here, part)
        try:
            st = os.lstat(here)
        except FileNotFoundError:
            return None, None
        last = n == len(parts) - 1
        if is_link(st):
            return (WHY_LINK_FILE if last else WHY_LINK_FOLDER.format(folder="/".join(parts[:n + 1]))), None
        if not last and not stat.S_ISDIR(st.st_mode):
            return WHY_NOT_FOLDER.format(folder="/".join(parts[:n + 1])), None
        if last and not stat.S_ISREG(st.st_mode):
            return WHY_NOT_FILE, None
    return None, st


def refusals(base, paths):
    """[(repo path, why)] of the paths that cannot be written below `base` (`look_inside`)."""
    out = []
    for p in paths:
        why = look_inside(base, p)[0]
        if why:
            out.append((p, why))
    return out


def refused_text(refused, most=10):
    """What he is told when files of a repo cannot be written: each named, with why."""
    lines = [f"{p}: {why}" for p, why in refused[:most]]
    if len(refused) > most:
        lines.append(f"and {len(refused) - most} more")
    return REFUSED_FILES.format(files=counted(len(refused), "file")) + "\n" + "\n".join(lines)


class Place:
    """One file from a repo written below the folder `base`, whole or not at all, never
    through a link:

    * the folders in its path are made or opened one by one, each refused when it is a
      link or not a folder - on Linux each opened in the one before with `O_NOFOLLOW` and
      held open, so a folder swapped for a link afterwards does not move the write; on
      Windows, which has no `O_NOFOLLOW` or `dir_fd`, each looked at with `lstat` and the
      last checked to be inside `base` once resolved;
    * `write` makes the temporary file beside it (`safewrite.SUFFIX`) as a new file
      (`O_EXCL`, which never follows a link of that name), fsynced; on Windows the file
      made is checked to be the one at that name, inside `base`, and refused if not;
    * `still_here` looks at the path again just before his file there goes to the bin
      (which takes it by its name), refusing a folder swapped meanwhile;
    * `put` refuses a link or a folder where the file goes, then swaps the temporary in
      (`exclusive`: linked, never over a file that is there, as `safewrite` does); on
      Windows the file in place is checked afterwards to be the one written, inside `base`;
    * `close` removes the temporary file when it was not put in place - the one this made,
      by its file number, wherever a swapped folder put it (it was made new: `O_EXCL`).

    Refused (an OSError) says why in his words; any other OSError is the disk's."""

    def __init__(self, base, rel):
        why = path_refusal(rel)
        if why:
            raise Refused(rel, why)
        self.base, self.rel = base, rel
        self.parts = rel.split("/")
        self.name, self.tmp = self.parts[-1], self.parts[-1] + safewrite.SUFFIX
        self.at = OPEN_AT
        self.fd = self.folder = self.made = None
        try:
            self._folders()
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    @property
    def path(self):
        return os.path.join(self.base, *self.parts)

    def _link_or_not(self, n, st):
        folder = "/".join(self.parts[:n + 1])
        return Refused(self.rel, WHY_LINK_FOLDER.format(folder=folder) if is_link(st) else
                       WHY_NOT_FOLDER.format(folder=folder))

    def _folders(self):
        if self.at:
            flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | os.O_DIRECTORY
            self.fd = os.open(self.base, flags)
            for n, part in enumerate(self.parts[:-1]):
                try:
                    os.mkdir(part, dir_fd=self.fd)
                except FileExistsError:
                    pass
                try:
                    inner = os.open(part, flags | os.O_NOFOLLOW, dir_fd=self.fd)
                except OSError as err:
                    if err.errno not in (errno.ELOOP, errno.ENOTDIR):
                        raise
                    raise self._link_or_not(n, os.stat(part, dir_fd=self.fd, follow_symlinks=False)) from None
                os.close(self.fd)
                self.fd = inner
            return
        here = self.base
        for n, part in enumerate(self.parts[:-1]):
            here = os.path.join(here, part)
            try:
                os.mkdir(here)
            except FileExistsError:
                pass
            st = os.lstat(here)
            if is_link(st) or not stat.S_ISDIR(st.st_mode):
                raise self._link_or_not(n, st)
        self.folder = here

    def _lstat(self, name):
        if self.at:
            return os.stat(name, dir_fd=self.fd, follow_symlinks=False)
        return os.lstat(os.path.join(self.folder, name))

    def _unlink(self, name):
        if self.at:
            os.unlink(name, dir_fd=self.fd)
        else:
            os.remove(os.path.join(self.folder, name))

    def write(self, data):
        """The bytes written whole to the temporary file beside it."""
        try:
            self._unlink(self.tmp)         # one left by a run that stopped: removed, never followed
        except FileNotFoundError:
            pass
        flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
                 | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOINHERIT", 0))
        if self.at:
            fd = os.open(self.tmp, flags, 0o666, dir_fd=self.fd)
        else:
            fd = os.open(os.path.join(self.folder, self.tmp), flags, 0o666)
        try:
            self.made = os.fstat(fd)
            if not self.at:
                here = os.path.join(self.folder, self.tmp)
                st = os.lstat(here)
                if (st.st_dev, st.st_ino) != (self.made.st_dev, self.made.st_ino) or not _within(self.base, here):
                    raise Refused(self.rel, WHY_OUTSIDE)     # what it made there is removed by `close`
            with os.fdopen(fd, "wb") as fh:
                fd = None
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
        finally:
            if fd is not None:
                os.close(fd)

    def still_here(self):
        """Just before his file at this name goes to the bin, which takes it by its name:
        the path looked at again, no link in it. Refused when a folder was swapped for one."""
        here = self.base
        for part in self.parts[:-1]:
            here = os.path.join(here, part)
            if is_link(os.lstat(here)):
                raise Refused(self.rel, WHY_OUTSIDE)

    def put(self, exclusive=False):
        """The temporary file put in place: never over a link or a folder, and with
        `exclusive` never over any file (FileExistsError, as `safewrite`)."""
        try:
            st = self._lstat(self.name)
        except FileNotFoundError:
            st = None
        if st is not None and is_link(st):
            raise Refused(self.rel, WHY_LINK_FILE)
        if st is not None and not stat.S_ISREG(st.st_mode):
            raise Refused(self.rel, WHY_NOT_FILE)
        if self.at:
            if exclusive:
                os.link(self.tmp, self.name, src_dir_fd=self.fd, dst_dir_fd=self.fd, follow_symlinks=False)
                self._unlink(self.tmp)
            else:
                os.rename(self.tmp, self.name, src_dir_fd=self.fd, dst_dir_fd=self.fd)
            self.made = None
            return
        tmp, dest = os.path.join(self.folder, self.tmp), os.path.join(self.folder, self.name)
        if not _within(self.base, self.folder):
            raise Refused(self.rel, WHY_OUTSIDE)
        if exclusive:
            os.link(tmp, dest)
            os.remove(tmp)
        else:
            os.replace(tmp, dest)
        made, self.made = self.made, None
        now = os.lstat(dest)
        if (now.st_dev, now.st_ino) != (made.st_dev, made.st_ino) or not _within(self.base, dest):
            raise Refused(self.rel, WHY_SWAPPED)

    def close(self):
        if self.made is not None:
            try:
                st = self._lstat(self.tmp)
                if (st.st_dev, st.st_ino) == (self.made.st_dev, self.made.st_ino):
                    self._unlink(self.tmp)
            except OSError:
                pass
            self.made = None
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def write_inside(base, rel, data, exclusive=False):
    """Write a file from a repo at `rel` below `base`, whole or not at all, never through
    a link (`Place`). Refused or OSError when it is not written; nothing is left beside it."""
    with Place(base, rel) as place:
        place.write(data)
        place.put(exclusive)


# ---- remembered hashes: only for the count under the GitHub menu ----------------------
COARSE_NS = 3_000_000_000          # a file written less than this before it was read is not remembered
_SHAS = {}                         # normcase(abspath) -> (stamp, sha), for this session only
_SHAS_LOCK = threading.Lock()      # the menu's count is on the window thread, the steps on theirs
_clock = time.time_ns              # the clock a file's times are held against (a check moves it)


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def _stamp(st):
    """What of a file's metadata a remembered hash is tied to (`file_sha`)."""
    if WINDOWS:
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, getattr(st, "st_birthtime_ns", None))
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _remember(path, st, sha):
    """Keep `sha` for `path`, read with metadata `st`; not when the file was written (or,
    off Windows, its metadata changed) less than `COARSE_NS` before now, or its time is
    ahead of the clock: a change made within the same tick of a coarse clock could then
    leave every stamp as it was. An entry not kept is dropped."""
    now_ns = _clock()
    fresh = now_ns - st.st_mtime_ns < COARSE_NS or (not WINDOWS and now_ns - st.st_ctime_ns < COARSE_NS)
    with _SHAS_LOCK:
        if fresh:
            _SHAS.pop(_key(path), None)
        else:
            _SHAS[_key(path)] = (_stamp(st), sha)


def forget_shas():
    """Forget every remembered hash: at the start of each Upload, Get the latest and
    step back (`gather`), which then remembers what it read afresh."""
    with _SHAS_LOCK:
        _SHAS.clear()


def file_sha(path, remembered=True):
    """(blob sha, size) of the file at `path`. With `remembered`, a hash kept from an
    earlier read is given back when the file's stamp is the same; only the count of
    files changed under the GitHub menu asks that way, on the window thread each time the
    menu opens (the figures: `docs/GitHub projects.md`). Every step that
    sends, writes or decides - Upload, Get the latest, Attach, stepping back
    (`sent_sha`), History's mark on the folder's own version - reads the file afresh,
    so a remembered hash that is wrong can at worst miscount that line, never leave an
    edit off GitHub or write over one (keeping a cache at all).

    **The stamp** (`_stamp`), and what each part catches and misses:

    * `st_dev`, `st_ino`: the disk and the file itself - the inode on Linux, the file
      index on NTFS (Python 3.12+ gives the whole 128-bit id on Windows). A file replaced
      at the same path (an editor that saves to a temporary file and renames it over,
      a restore, Get the latest) or deleted and made again is a new file, so its entry
      is not used. Misses: an inode number reused on Linux for a file made again - the
      change time below then still differs; a file system that gives no stable number
      (some network shares, FAT on Linux may give 0 or a made-up one).
    * `st_size`: any change of length. Misses an edit that keeps the length.
    * `st_mtime_ns`: the modified time to the nanosecond where the file system keeps
      it (ext4, NTFS's 100 ns). Misses: a program that puts the time back
      (`os.utime`, a copy keeping times, some sync tools), and two writes within one
      tick of a coarse clock - FAT and exFAT keep 2 seconds, some network shares 1.
    * Off Windows, `st_ctime_ns`, the inode's change time: moved on by every write and
      every `utime`, and no program can set it back, so an edit whose modified time
      is put back is still seen. Same coarse-clock limit as above.
    * On Windows, `st_birthtime_ns`, the creation time, in place of `st_ctime_ns`:
      Windows' `st_ctime` is the creation time, not the change time, up to Python 3.14
      at least (deprecated there since 3.12, its meaning to change later). The creation
      time catches a file made again (with the file index), but NTFS "tunnelling" gives a
      file made again under the same name within 15 seconds the old creation time.
      **What nothing in the stamp catches on Windows**: an edit in place that keeps the
      length and whose modified time a program puts back. Then the count under the
      menu can be one short until the next Upload or Get the latest, which read it.
      OneDrive files are NTFS files here; a cloud-only file's times are those OneDrive
      sets, and a change it brings down rewrites the file (a new time).

    **The coarse clock** (`COARSE_NS`, 3 s, more than FAT's 2): a file is remembered only
    when its modified time (and its change time, off Windows) is at least 3 seconds
    behind the clock at the read, so a later write, landing in a later tick, gives a
    different time. A time ahead of the clock is never remembered. Misses: a network
    share whose clock runs behind this machine's by more than the margin.

    **Lifetime**: this session, in memory, never on disk; forgotten at each Upload, Get
    the latest and step back (`forget_shas`), which fill it again from what they read."""
    key = _key(path)
    if remembered:
        st = os.stat(path)
        with _SHAS_LOCK:
            got = _SHAS.get(key)
        if got is not None and got[0] == _stamp(st):
            return got[1], st.st_size
    with open(path, "rb") as fh:
        st = os.fstat(fh.fileno())      # taken before the read: a write after it moves the stamp
        data = fh.read()
    sha = blob_sha(data)
    _remember(path, st, sha)
    return sha, len(data)


def folder_files(root, should_stop=None):
    """[(repo path, absolute path)] of every file under the root that may go up, by
    path; and [sentence] for those left out. A link is never gone into or listed
    (`is_link`): to a file or a folder, a junction or another reparse point on Windows;
    with no link followed there is no loop to walk round; a folder that cannot be read
    is said and left out; anything that is not a plain file or a folder is left out."""
    out, left = [], []
    todo = [(root, "")]
    while todo:
        if should_stop is not None:
            should_stop()
        folder, prefix = todo.pop()
        try:
            with os.scandir(folder) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            if prefix:
                left.append(f"{prefix[:-1]} could not be read: left out")
            continue
        inner = []
        for e in entries:
            rel = prefix + e.name
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:            # gone meanwhile
                continue
            if is_link(st):                # a junction too: its reparse tag (`is_link`)
                if not _skipped(e.name) and not kept_on_github(rel) and rel != PROJECT_FILE:
                    left.append(NOT_SENT_LINK.format(path=rel))
                continue
            if stat.S_ISDIR(st.st_mode):
                if not e.name.startswith("."):
                    inner.append((e.path, rel + "/"))
                continue
            if not stat.S_ISREG(st.st_mode) or _skipped(e.name):
                continue
            if kept_on_github(rel) or rel == PROJECT_FILE:
                continue
            if st.st_size > FILE_MAX:
                left.append(f"{rel} is over 100 MB, which GitHub refuses: left out")
                continue
            out.append((rel, e.path))
        todo.extend(reversed(inner))
    return out, left


def has_files(root):
    """Whether any file at all is under the root (Attach writes every file only into a folder
    with none; into one with files it compares first)."""
    for _base, _dirs, names in os.walk(root):
        if names:
            return True
    return False


_DID = re.compile(r"INSERT\s+INTO\s+`?weenie_properties_d_i_d`?(.*?);", re.S | re.I)
_ROW = re.compile(r"\(\s*\d+\s*,\s*7\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)")


def _add_clothing_bases(text, out):
    """Adds to `out` every ClothingBase id (PropertyDataId 7) this weenie's SQL text
    names. Shared by `gather`, which already has the file's bytes from `sent_sha`."""
    for block in _DID.findall(text):
        for v in _ROW.findall(block):
            try:
                out.add(int(v, 0))
            except ValueError:
                continue


def _named_for(folder, project_name):
    """[(file name, path)] of the JSON files in `folder` saved from this project."""
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for n in names:
        if not n.lower().endswith(".json") or _skipped(n):
            continue
        path = os.path.join(folder, n)
        try:
            blob = json.loads(read_inside(folder, n)[0].decode("utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):     # a link among them is left out
            continue
        if isinstance(blob, dict) and str(blob.get("project", "")).strip().casefold() == project_name.strip().casefold():
            out.append((n, path))
    return out


@dataclass
class Sources:
    """Where the files that live outside the project's folder are looked for: the mod's
    `json` folder, the folders saved encounters are kept in, the templates folder's
    quest templates folder. Made on the window thread; read on the step's."""
    mod_json: str = ""
    encounter_dirs: list = field(default_factory=list)
    quest_dirs: list = field(default_factory=list)


def sources_for(projects=None, mod_folder=""):
    from . import templateproject
    from .dat import modjson
    enc = [os.path.join(settings.data_dir(), "saved encounters")]
    quest = []
    if projects is not None:
        e = templateproject.folder(projects, templateproject.ENCOUNTER_FOLDER)
        q = templateproject.folder(projects, templateproject.QUEST_FOLDER)
        enc += [e] if e else []
        quest += [q] if q else []
    return Sources(modjson.json_dir(mod_folder) if mod_folder and os.path.isdir(mod_folder) else "", enc, quest)


def outside_folders(project, root):
    """The folders assigned to the project that are not the root nor inside it, and so
    are not sent (the `doublecheck` folder, which the root ignores, is not named), and the project's `Fights`
    folder, when it holds files and lies outside the root (beside `sql`, in a project whose folders are all inside it)."""
    top = os.path.normcase(os.path.abspath(root))
    out = []
    for f in getattr(project, "folders", ()):
        path = os.path.normcase(os.path.abspath(f))
        if os.path.basename(path) == projectfolders.IGNORED:
            continue
        if path != top and not path.startswith(top.rstrip(os.sep) + os.sep):
            out.append(f)
    fights = projectfolders.folder_for(project, projectfolders.FIGHTS) if getattr(project, "folders", None) else None
    if fights and os.path.isdir(fights) and not any(os.path.normcase(os.path.abspath(f)) == os.path.normcase(
            os.path.abspath(fights)) for f in out):                    # the fight files' folder, beside `sql` (K214)
        path = os.path.normcase(os.path.abspath(fights))
        if path != top and not path.startswith(top.rstrip(os.sep) + os.sep) and os.listdir(fights):
            out.append(fights)
    return out


def gather(project, root, sources, project_bytes, should_stop=None):
    """{repo path: Local} of everything that goes up, and [sentence] for what was left
    out. `project_bytes` is `project_file(...)`, made on the window thread."""
    files, left = folder_files(root, should_stop)
    left.extend(f"{f} is outside the project's folder: not sent" for f in outside_folders(project, root))
    forget_shas()
    local = {}
    clothing_ids = set()

    def _scan(data):
        _add_clothing_bases(data.decode("utf-8", errors="replace"), clothing_ids)

    for rel, path in files:
        try:
            sha, size = sent_sha(root, rel, _scan if rel.lower().endswith(".sql") else None)
        except OSError:
            left.append(f"{rel} could not be read: left out")
            continue
        local[rel] = Local(rel, sha, size, path, None, "folder", root)
    local[PROJECT_FILE] = Local(PROJECT_FILE, blob_sha(project_bytes), len(project_bytes), "", project_bytes,
                                "project")
    have = {os.path.basename(r).casefold() for r in local}

    def extra(rel, path, what):
        if rel in local or os.path.basename(rel).casefold() in have and what == "mod":
            return
        base = os.path.dirname(path)
        try:
            if os.lstat(path).st_size > FILE_MAX:
                left.append(f"{rel} is over 100 MB, which GitHub refuses: left out")
                return
            sha, size = sent_sha(base, os.path.basename(path))
        except OSError:            # a link, gone, or not to be read
            return
        local[rel] = Local(rel, sha, size, path, None, what, base)

    if sources.mod_json:
        try:
            in_mod = {n.casefold(): n for n in os.listdir(sources.mod_json)}
        except OSError:
            in_mod = {}
        for cid in sorted(clothing_ids):
            n = in_mod.get(f"{cid:X}.json".casefold())
            if n:
                extra(f"{MOD_FOLDER}/{n}", os.path.join(sources.mod_json, n), "mod")
    for folder in sources.encounter_dirs:
        for n, path in _named_for(folder, project.name):
            extra(f"{ENCOUNTERS}/{n}", path, "encounter")
    for folder in sources.quest_dirs:
        for n, path in _named_for(folder, project.name):
            extra(f"{QUESTS}/{n}", path, "quest")
    return local, left


def changed_here(link, local):
    """How many files differ from what the folder was last level with."""
    if link is None:
        return 0
    paths = set(local) | {p for p in link.files if not kept_on_github(p)}
    return sum(1 for p in paths if (local[p].sha if p in local else None) != link.files.get(p))


# ---- what GitHub holds ----------------------------------------------------------------
@dataclass
class Remote:
    repo: str
    branch: str
    push: bool
    private: bool
    head: str
    tree: str
    files: dict                    # repo path -> blob sha
    empty: bool = False            # no commit at all yet (looked at with `first`)


def look(client, token, repo, job, first=False):
    """What the repo holds now: four requests (the repo, its branch, the commit, the tree).
    A repo with no commit at all is refused (EMPTY), or with `first` (a first upload)
    returned with `empty` set, nothing in it."""
    try:
        info = job.call(client.repo, token, repo)
    except HttpError as err:
        if err.status in (404, 451):
            raise SyncError(GONE.format(repo=repo)) from None
        raise
    branch = info.get("default_branch")
    perms = info.get("permissions") if isinstance(info.get("permissions"), dict) else {}
    full = info.get("full_name") if isinstance(info.get("full_name"), str) else repo
    if not isinstance(branch, str) or not branch:
        raise SyncError(EMPTY.format(repo=repo))
    try:
        head = job.call(client.head, token, repo, branch)
    except HttpError as err:
        if err.status in (404, 409):
            if first:
                return Remote(full, branch, bool(perms.get("push")), bool(info.get("private")), "", "", {}, True)
            raise SyncError(EMPTY.format(repo=full)) from None
        raise
    tree = job.call(client.commit, token, repo, head)
    files, cut = job.call(client.tree, token, repo, tree)
    if cut:
        raise SyncError(TOO_BIG.format(repo=full))
    return Remote(full, branch, bool(perms.get("push")), bool(info.get("private")), head, tree, files)


def make_repo(client, token, name, private, job):
    """A new repo of his, with its first commit: its "owner/name"."""
    try:
        got = job.call(client.make_repo, token, name, private)
    except HttpError as err:
        if err.status == 422:
            raise SyncError(NAME_TAKEN.format(name=name)) from None
        if err.status in (403, 404) and err.wait is None:
            raise SyncError(NO_MAKE) from None
        raise
    full = got.get("full_name")
    if not isinstance(full, str):
        raise SyncError("GitHub's answer could not be read: try again later.")
    return parse_repo(full)


# ---- Upload ---------------------------------------------------------------------------
@dataclass
class Change:
    path: str
    what: str                      # NEW, CHANGED, REMOVED
    local: Local = None

    def text(self):
        return f"{self.path} ({self.what})"


def plan_upload(link, remote, local):
    """[Change] from GitHub's files to the folder's. SyncError when his account cannot
    write to the repo, when the repo has moved on since the folder was level with it, or
    (a first upload) when it already holds files."""
    if not remote.push:
        first = link is None or not link.commit
        raise SyncError((NO_WRITE_FIRST if first else NO_WRITE).format(repo=remote.repo))
    if link is not None and link.commit and remote.head != link.commit:
        raise SyncError(BEHIND.format(repo=remote.repo))
    if (link is None or not link.commit) and any(not kept_on_github(p) for p in remote.files):
        raise SyncError(NOT_EMPTY.format(repo=remote.repo))
    out = []
    for path in sorted(set(local) | set(remote.files)):
        if kept_on_github(path):
            continue
        mine, theirs = local.get(path), remote.files.get(path)
        if mine is None:
            out.append(Change(path, REMOVED))
        elif theirs is None:
            out.append(Change(path, NEW, mine))
        elif mine.sha != theirs:
            out.append(Change(path, CHANGED, mine))
    return out


def upload(client, token, remote, changes, note, job):
    """Send `changes` as one commit with `note`, then move the branch to it. Returns
    the new Link. Nothing is visible on GitHub until the last request."""
    note = str(note or "").strip()
    if not note:
        raise SyncError(NO_NOTE)
    if not changes:
        raise SyncError(NOTHING)
    if remote.empty:
        remote, filled = _first_commit(client, token, remote, job)
        try:
            if filled:                     # the README made, but someone filled the repo meanwhile
                raise SyncError(RACED.format(repo=remote.repo))
            return _send(client, token, remote, changes, note, job)
        except SyncError as err:
            raise type(err)(_readme_stays(str(err))) from None
    return _send(client, token, remote, changes, note, job)


def _readme_stays(text):
    """A first upload's failure after the README.md was made: "nothing changed on GitHub"
    is no longer true, so it is said what is there."""
    for said, now in (("Nothing changed on GitHub: try again.", "Try again."),
                      ("Cancelled: nothing changed on GitHub.", "Cancelled."), ("Nothing changed on GitHub. ", ""),
                      ("Nothing changed on GitHub.", "")):
        text = text.replace(said, now)
    return text.strip() + " " + README_STAYS


def _send(client, token, remote, changes, note, job):
    want = dict(remote.files)
    base, batch, size = remote.tree, [], 0

    def send():
        nonlocal base, batch, size
        if batch:
            base = _write(job, client.make_tree, token, remote, base, batch)
            batch, size = [], 0

    for n, ch in enumerate(changes, 1):
        job.check()
        job.tell(f"Sending {ch.path}", n, len(changes) + 3)
        if ch.what == REMOVED:
            batch.append({"path": ch.path, "mode": "100644", "type": "blob", "sha": None})
            want.pop(ch.path, None)
        else:
            try:
                data = ch.local.read()
            except OSError:
                raise SyncError(MOVED_HERE.format(path=ch.path)) from None
            if blob_sha(data) != ch.local.sha:
                raise SyncError(MOVED_HERE.format(path=ch.path))
            try:
                batch.append({"path": ch.path, "mode": "100644", "type": "blob", "content": data.decode("utf-8")})
                size += len(data)
            except UnicodeDecodeError:          # not text: a blob of its own, sent in base64
                sha = _write(job, client.make_blob, token, remote, data)
                batch.append({"path": ch.path, "mode": "100644", "type": "blob", "sha": sha})
            want[ch.path] = ch.local.sha
        if len(batch) >= BATCH_FILES or size >= BATCH_BYTES:
            send()
    send()
    job.tell("Making the version", len(changes) + 1, len(changes) + 3)
    commit = _write(job, client.make_commit, token, remote, note, base, remote.head)
    job.tell("Checking what GitHub holds", len(changes) + 2, len(changes) + 3)
    got, cut = job.call(client.tree, token, remote.repo, base)
    if cut or got != want:
        raise SyncError(NOT_SAME)
    job.tell("Moving the repo to the new version", len(changes) + 3, len(changes) + 3)
    try:
        job.call(client.move_head, token, remote.repo, remote.branch, commit)
    except HttpError as err:
        if err.status in (409, 422):
            raise SyncError(RACED.format(repo=remote.repo)) from None
        if err.status in (403, 404) and err.wait is None:
            raise SyncError(TOKEN_WRITE.format(repo=remote.repo)) from None
        raise
    return Link(remote.repo, remote.branch, commit, want, _now())


def _first_commit(client, token, remote, job):
    """A repo with no commit (made on GitHub without "Add a README file"): its first commit,
    a README.md alone, made through "Create or update file contents" - the one way GitHub's
    documentation gives to start an empty repo (`core/github.py`, `first_file`); the Git
    database calls the upload uses need a branch. (The Remote as it is then, whether
    someone else's files are in it too.)"""
    job.check()
    job.tell("Making the repo's first commit (a README.md)")
    name = remote.repo.rsplit("/", 1)[-1]
    try:
        head = _write(job, client.first_file, token, remote, "README.md", f"# {name}\n".encode("utf-8"), README_NOTE)
    except HttpError as err:
        if err.status in (409, 422):
            raise SyncError(RACED.format(repo=remote.repo)) from None
        raise
    tree = job.call(client.commit, token, remote.repo, head)
    files, _cut = job.call(client.tree, token, remote.repo, tree)
    filled = any(not kept_on_github(p) for p in files)
    return Remote(remote.repo, remote.branch, remote.push, remote.private, head, tree, files), filled


def _write(job, fn, token, remote, *args):
    """A request that writes: a refusal that is not a rate limit is the token's."""
    try:
        return job.call(fn, token, remote.repo, *args)
    except HttpError as err:
        if err.status in (403, 404) and err.wait is None:
            raise SyncError(TOKEN_WRITE.format(repo=remote.repo)) from None
        raise


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


# ---- Get the latest -------------------------------------------------------------------
@dataclass
class Take:
    path: str
    sha: str                       # GitHub's, or None: removed there
    here: str                      # the folder's sha when planned, or None: not here
    data: bytes = None


@dataclass
class Latest:
    remote: Remote
    takes: list
    both: list                     # [repo path] changed here and on GitHub
    project_changed: bool = False  # GitHub's project file is not what the folder was level with
    project_data: bytes = None     # its bytes, once fetched


def plan_latest(link, remote, local):
    """What Get the latest would do: each file changed only on GitHub, and the files
    changed on both sides (then nothing is done)."""
    takes, both, project_changed = [], [], False
    for path in sorted(set(remote.files) | set(link.files)):
        if kept_on_github(path):
            continue
        theirs, was = remote.files.get(path), link.files.get(path)
        if theirs == was:
            continue
        if path == PROJECT_FILE:
            project_changed = theirs is not None
            continue
        mine = local[path].sha if path in local else None
        if mine == theirs:
            continue
        if mine == was:
            takes.append(Take(path, theirs, mine))
        else:
            both.append(path)
    return Latest(remote, takes, both, project_changed)


def fetch(client, token, latest, job):
    """Fetch every file to be taken (and the project file), each checked against its sha."""
    want = [t for t in latest.takes if t.sha is not None]
    total = len(want) + (1 if latest.project_changed else 0)
    for n, t in enumerate(want, 1):
        job.tell(f"Fetching {t.path}", n, total)
        t.data = _fetch(client, token, latest.remote.repo, t.sha, job)
    if latest.project_changed:
        job.tell(f"Fetching {PROJECT_FILE}", total, total)
        latest.project_data = _fetch(client, token, latest.remote.repo, latest.remote.files[PROJECT_FILE], job)


def _fetch(client, token, repo, sha, job):
    data = job.call(client.blob, token, repo, sha)
    if blob_sha(data) != sha:
        raise SyncError(NOT_FETCHED)
    return data


def apply_latest(latest, root, bin, job):
    """Write what was fetched into the folder: a file replaced or removed goes to the
    bin first. Returns [sentence] of what was done. SyncError, saying what was done so
    far, when a file changed meanwhile or the bin or the disk refused. Every path is
    looked at first (`refusals`): one that would be written outside the folder or
    through a link stops it with nothing written, each named with why; each file is then
    written through `Place`, which checks what it opens again."""
    refused = refusals(root, [t.path for t in latest.takes])
    if refused:
        raise SyncError(refused_text(refused))
    done = []
    for n, t in enumerate(latest.takes, 1):
        job.tell(f"Writing {t.path}", n, len(latest.takes))
        dest = os.path.join(root, *t.path.split("/"))
        try:
            there = look_inside(root, t.path)[1] is not None    # a plain file there, looked at (`refusals`)
            if there and blob_sha(read_inside(root, t.path)[0]) != t.here:
                raise SyncError(CHANGED_SINCE.format(path=t.path) + _so_far(done))
            if t.sha is None:
                if there and not bin(dest):
                    raise SyncError(f"The bin would not take {t.path}: nothing more was written." + _so_far(done))
                if there:
                    done.append(f"{t.path} removed (to the bin)")
                continue
            with Place(root, t.path) as place:
                place.write(t.data)            # whole beside it before his copy goes to the bin
                if there:
                    place.still_here()
                if there and not bin(dest):
                    raise SyncError(f"The bin would not take {t.path}: nothing more was written." + _so_far(done))
                place.put()
        except Refused as err:
            raise SyncError(REFUSED_ONE.format(path=t.path, why=err.why) + _so_far(done)) from None
        except OSError as err:
            raise SyncError(f"{t.path} could not be written ({err.strerror or err})." + _so_far(done)) from None
        done.append(f"{t.path} {'replaced (the old one to the bin)' if there else 'added'}")
    return done


def _so_far(done):
    return (" Done before that: " + "; ".join(done) + ".") if done else " Nothing had been written."


def level(remote):
    """The Link once the folder is level with the repo."""
    return Link(remote.repo, remote.branch, remote.head, dict(remote.files), _now())


# ---- Attach ---------------------------------------------------------------------------
def fetch_all(client, token, remote, job):
    """{repo path: bytes} of every file the repo holds (but those kept for GitHub's page),
    and the project file's bytes or None."""
    paths = [p for p in sorted(remote.files) if not kept_on_github(p)]
    out = {}
    for n, p in enumerate(paths, 1):
        job.tell(f"Fetching {p}", n, len(paths))
        out[p] = _fetch(client, token, remote.repo, remote.files[p], job)
    return out, out.pop(PROJECT_FILE, None)


def write_all(root, files, job):
    """Write every file as new under the root (never over one). Returns how many. Every
    path is looked at first (`refusals`): one that would be written outside the folder
    or through a link stops it with nothing written, each named with why; each file is
    then written through `Place`, which checks what it opens again."""
    refused = refusals(root, sorted(files))
    if refused:
        raise SyncError(refused_text(refused) + " The project is not attached.")
    done = []
    for n, (p, data) in enumerate(sorted(files.items()), 1):
        job.tell(f"Writing {p}", n, len(files))
        try:
            write_inside(root, p, data, exclusive=True)
        except OSError as err:
            why = f": {err.why}." if isinstance(err, Refused) else f" ({err.strerror or err}):"
            raise SyncError(f"{p} could not be written{why} {len(done)} of {len(files)} files "
                            "were written and the project is not attached. Send what was written to the bin and "
                            "Attach again.") from None
        done.append(p)
    return len(done)


@dataclass
class Compared:
    """A repo and a folder that both hold files, side by side (Attach into a project with
    files): the repo paths only in the folder, only in the repo, and in both but different."""
    remote: Remote
    only_here: list
    only_repo: list
    different: list
    local: dict                    # repo path -> the folder's sha, as hashed now

    def same(self):
        return not (self.only_here or self.only_repo or self.different)


def compare(remote, local):
    """`Compared` of GitHub's files and the folder's (`gather`'s, each hashed as it was
    read): GitHub's own page files left out, as Upload leaves them."""
    mine = {p: x.sha for p, x in local.items() if not kept_on_github(p)}
    theirs = {p: s for p, s in remote.files.items() if not kept_on_github(p)}
    return Compared(remote, sorted(set(mine) - set(theirs)), sorted(set(theirs) - set(mine)),
                    sorted(p for p in set(mine) & set(theirs) if mine[p] != theirs[p]), mine)


def taking_link(compared):
    """The record for "Take the repo's": as if the folder had last been level with itself,
    so Get the latest (`plan_latest`) takes every file that differs and every file only in
    the repo; a file only in the folder is not in it, so it is left where it is (and goes up
    at the next Upload). Never kept: it is handed to Get the latest alone, which keeps the
    record level with the repo only once it has finished."""
    files = {p: s for p, s in compared.local.items() if p not in set(compared.only_here)}
    r = compared.remote
    return Link(r.repo, r.branch, "", files, _now())


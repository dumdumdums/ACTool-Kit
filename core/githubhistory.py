"""A project's history on GitHub, and restoring from it: no git program, no Qt.

The history of one file ("what you mocked up is good and we should
include it"; "more interested to see if it's possible to see the last 4 versions of a
file?") is every version of that file, newest first, from GitHub's list of commits for one
path. Differences are shown "as sql lines": the lines that differ, the picked version's
and the user's folder's. "Restore this version" puts one file back; "let's give the
option to step the whole project back" ("rules for 2 looks good") puts every file back as
an upload had it. Both change only the user's folder: what he restores becomes a version on
GitHub at his next Upload, like any other change.

**Where it comes from.** Everything is read from GitHub when he asks - history is kept
there, not here, so it needs a connection (the windows say so). The uploads are GitHub's
list of commits on the repo's branch (`Client.commits`), `PAGE` at a time; how many files
each changed is worked out by comparing its tree with its first parent's (`Client.tree`,
one request a tree, each kept for the window's life in `Trees`), so it is exact however
many files an upload changed (GitHub's "Get a commit" lists at most 3,000). Files GitHub
keeps for its own page (`githubsync.kept_on_github`) are left out, as everywhere. A
file's versions are the list of commits for its path (`Client.commits` with `path`); a
version's bytes are fetched only when that version is picked (`Client.content`), and a
404 there is a version that removed the file. GitHub's list does not follow a rename, so
a renamed file's list ends at the upload that gave it its name; the window says that the
oldest listed may be where it was renamed.

**Differences** (`differences`): the two copies as lines, compared with `difflib`; the
lines that differ, each with a sign as well as its colour (never colour alone): `-` a
line only in the version picked (red), `+` only in the user's folder (green), with `CONTEXT`
lines unmarked around each run of changes and `…` where lines are skipped. A file
that is not UTF-8 text is said to differ, with both sizes; copies that differ only in
their line ends are said so.

**Restoring one file** (`restore_file`): the version's bytes are written first to a
temporary file beside his (`githubsync.Place`: inside the project's folder alone, never
through a link, a path that would leave the folder or go through a link refused and said
with why, `REFUSED`); only then does his current file go to the
bin (the caller's `bin`), and the temporary one takes its place. A file changed since its
differences were shown stops it, nothing done; so does a bin that refuses. The sync record
(`githubsync.Link`) is not touched: the restored file is a change here like any other, and
Upload sends it as a new version (when the folder is level with the repo - otherwise
Upload says "Get the latest first", as it always has).

**Stepping the whole project back** (`plan_step_back`, then `githubsync.fetch` and
`githubsync.apply_latest`, the very steps Get the latest writes with): every file of the
project's folder that the upload does not have as it is goes to the bin and is replaced or
removed; every file the upload has that the folder lacks is written; the project file's
ranges are taken as Get the latest takes them. Every file is fetched, its sha checked,
before any is written; a path that cannot be written inside the folder (one leading out
of it, or through a link) stops it before anything is written, named with why; a file
changed in the folder after it was looked at stops the writing, and what was done is said. The files the toolkit reads from outside the folder
(the clothing mod's, the saved templates) are never written where they live: an upload's
copy of one is written into the project's folder (`ClothingMod/…`, as Get the latest
does), where Upload then takes it from. Afterwards the sync record says the folder was
last level with the repo's newest version (`githubsync.level` of it, looked at just
before), so Upload sends exactly the upload stepped back to as a new version - one commit
on top of the newest, never a forced push (the folder is then that
upload, and every difference from the newest is his change). A restore that stops part
way leaves the record as it was, so nothing restored is taken for GitHub's.

The REST calls are cited in `core/github.py`.
"""
import datetime
import difflib
import os
from dataclasses import dataclass

from .counting import counted
from .github import HttpError
from .githubsync import (NEW, CHANGED, REMOVED, PROJECT_FILE, ENCOUNTERS, MOD_FOLDER, QUESTS, EMPTY, GONE,
                         TOO_BIG, Latest, Place, Refused, Remote, SyncError, Take, _named_for, blob_sha,
                         kept_on_github, look_inside, path_refusal, read_inside)

PAGE = 20                          # uploads listed at a time
VERSIONS = 30                      # a file's versions listed at a time
CONTEXT = 2                        # unmarked lines around each run of differing lines
OLD, HERE, SAME, SKIP = "-", "+", " ", "…"

CHANGED_SINCE = ("{path} changed in your folder after its differences were shown: nothing was restored. "
                 "Look again, then restore.")
NO_BIN = "The bin would not take your copy of {path}: nothing was restored."
NOT_WRITTEN = "{path} could not be written ({why}): nothing was restored."
NOT_PUT = ("{path} could not be put in place ({why}). Your copy is in the bin; the version from GitHub was "
           "not written.")
BAD_PATH = "{path} is not a path inside the project's folder: nothing was restored."
REFUSED = "{path} was not restored: {why}."


# ---- dates ---------------------------------------------------------------------------
def when_of(date):
    """GitHub's ISO 8601 time as this computer's local time, "2026-11-25 14:03"."""
    try:
        t = datetime.datetime.fromisoformat(str(date).replace("Z", "+00:00"))
    except ValueError:
        return str(date or "")
    if t.tzinfo is not None:
        t = t.astimezone()
    return t.strftime("%Y-%m-%d %H:%M")


# ---- the uploads --------------------------------------------------------------------
@dataclass
class Upload:
    sha: str
    tree: str
    parent: str                    # the first parent's sha, "" for the repo's first commit
    when: str
    who: str
    note: str
    changed: list                  # [(repo path, NEW / CHANGED / REMOVED)], by path

    def first_line(self):
        return (self.note.strip().splitlines() or [""])[0]


class Trees:
    """Trees fetched for one window, by tree sha: {repo path: blob sha}. Each is asked for
    once (the newest uploads share most of their files' trees with their parents)."""

    def __init__(self, client, token, repo):
        self.client, self.token, self.repo = client, token, repo
        self.got = {}

    def files(self, tree, job):
        if tree not in self.got:
            files, cut = job.call(self.client.tree, self.token, self.repo, tree)
            if cut:
                raise SyncError(TOO_BIG.format(repo=self.repo))
            self.got[tree] = files
        return self.got[tree]

    def of_commit(self, sha, job):
        """The files of a commit not in the list (the oldest listed one's parent)."""
        return self.files(job.call(self.client.commit, self.token, self.repo, sha), job)


def changes(before, after):
    """[(path, what)] from one upload's files to the next's, GitHub's page files aside."""
    out = []
    for path in sorted(set(before) | set(after)):
        if kept_on_github(path):
            continue
        a, b = before.get(path), after.get(path)
        if a == b:
            continue
        out.append((path, NEW if a is None else REMOVED if b is None else CHANGED))
    return out


def _listed(client, token, repo, branch, job, path, per_page, page):
    try:
        return job.call(client.commits, token, repo, branch, path, per_page, page)
    except HttpError as err:
        if err.status == 404:
            raise SyncError(GONE.format(repo=repo)) from None
        if err.status == 409:
            raise SyncError(EMPTY.format(repo=repo)) from None
        raise


def uploads(client, token, repo, branch, trees, job, page=1):
    """([Upload], whether there are older ones) for a page of the branch's history,
    newest first; each upload's changed files worked out from the trees."""
    job.tell("Reading the list of uploads")
    got = _listed(client, token, repo, branch, job, None, PAGE, page)
    by_sha = {c["sha"]: c for c in got}
    out = []
    for n, c in enumerate(got, 1):
        job.tell(f"Reading upload {n} of {len(got)}", n, len(got))
        files = trees.files(c["tree"], job)
        parent = c["parents"][0] if c["parents"] else ""
        if not parent:
            before = {}
        elif parent in by_sha:
            before = trees.files(by_sha[parent]["tree"], job)
        else:
            before = trees.of_commit(parent, job)
        out.append(Upload(c["sha"], c["tree"], parent, when_of(c["date"]), c["who"], c["note"],
                          changes(before, files)))
    return out, len(got) == PAGE


# ---- one file's versions --------------------------------------------------------------
@dataclass
class Version:
    sha: str                       # the upload's commit
    when: str
    who: str
    note: str

    def first_line(self):
        return (self.note.strip().splitlines() or [""])[0]


def versions(client, token, repo, branch, path, job, page=1):
    """([Version], whether there are older ones): the uploads that changed `path`,
    newest first."""
    job.tell(f"Reading the versions of {path}")
    got = _listed(client, token, repo, branch, job, path, VERSIONS, page)
    return [Version(c["sha"], when_of(c["date"]), c["who"], c["note"]) for c in got], len(got) == VERSIONS


def version_bytes(client, token, repo, path, sha, job):
    """The file's bytes as that upload left it, or None when that upload removed it."""
    job.tell(f"Fetching {path}")
    try:
        _blob, data = job.call(client.content, token, repo, path, sha)
    except HttpError as err:
        if err.status == 404:
            return None
        raise
    return data


# ---- differences ----------------------------------------------------------------------
@dataclass
class Diff:
    rows: list                     # [(mark, text)]: OLD, HERE, SAME or SKIP
    said: str                      # one sentence: what differs
    same: bool = False


def _text(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def differences(old, here, old_name="the version picked", here_name="your folder"):
    """The lines that differ between `old` (a version's bytes, None when it removed the
    file) and `here` (the folder's, None when it has none)."""
    if old is None and here is None:
        return Diff([], "This version removed the file, and your folder has none either.", True)
    if old == here:
        return Diff([], "Your folder's copy is the same as this version.", True)
    a = b"" if old is None else old
    b = b"" if here is None else here
    ta, tb = _text(a), _text(b)
    if ta is None or tb is None:
        return Diff([], f"Not text, so no lines to show: {old_name} is {len(a):,} bytes and {here_name} "
                        f"{len(b):,}.")
    la, lb = ta.splitlines(), tb.splitlines()
    if la == lb:
        return Diff([], f"The same lines: only the line ends differ ({_ends(ta)} in {old_name}, "
                        f"{_ends(tb)} in {here_name}).")
    rows, gone, added = [], 0, 0
    for group in difflib.SequenceMatcher(None, la, lb, autojunk=False).get_grouped_opcodes(CONTEXT):
        if rows:
            rows.append((SKIP, ""))
        elif group[0][1] > 0:
            rows.append((SKIP, ""))
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                rows += [(SAME, x) for x in la[i1:i2]]
                continue
            rows += [(OLD, x) for x in la[i1:i2]]
            rows += [(HERE, x) for x in lb[j1:j2]]
            gone += i2 - i1
            added += j2 - j1
    if rows and rows[-1][0] == SAME and group[-1][2] < len(la):
        rows.append((SKIP, ""))
    if old is None:
        said = f"This version removed the file; {here_name} has {counted(len(lb), 'line')}."
    elif here is None:
        said = f"{here_name[0].upper() + here_name[1:]} has no such file; this version has {counted(len(la), 'line')}."
    else:
        said = f"{counted(gone, 'line')} only in {old_name} (-), {added:,} only in {here_name} (+)."
    return Diff(rows, said)


def _ends(text):
    return "Windows line ends" if "\r\n" in text else "Linux line ends" if "\n" in text else "one line"


# ---- where the user's folder's copy is -------------------------------------------------------
def here_file(root, path, sources=None, project_name=""):
    """The file on this machine that stands for `path` in the repo: the one in the
    project's folder, else (for a clothing mod file or a saved template the folder does
    not hold) the one Upload reads from where it lives; None when there is none."""
    dest = _inside(root, path)
    if dest is not None and look_inside(root, path)[0] is None and os.path.isfile(dest):
        return dest                # never read through a link: a link is no copy of his
    if sources is None or "/" not in path:
        return None
    top, name = path.split("/", 1)
    if top == MOD_FOLDER and sources.mod_json and "/" not in name:
        try:
            found = {n.casefold(): n for n in os.listdir(sources.mod_json)}
        except OSError:
            return None
        n = found.get(name.casefold())
        return os.path.join(sources.mod_json, n) if n else None
    dirs = sources.encounter_dirs if top == ENCOUNTERS else sources.quest_dirs if top == QUESTS else ()
    for folder in dirs:
        for n, p in _named_for(folder, project_name):
            if n == name:
                return p
    return None


def _inside(root, path):
    if path_refusal(path):
        return None
    return os.path.join(root, *str(path).split("/"))


# ---- restoring one file ---------------------------------------------------------------
def restore_file(root, path, data, here_sha, bin):
    """Put `data` (a version's bytes) at `path` in the project's folder. `here_sha` is the
    folder's file as it was when the differences were shown (None: it had none); if it
    has changed since, nothing is done. His current file goes to the bin. Returns the
    absolute path written; SyncError, nothing changed, when it cannot be done."""
    dest = _inside(root, path)
    if dest is None:
        raise SyncError(BAD_PATH.format(path=path))
    why, st = look_inside(root, path)
    if why:
        raise SyncError(REFUSED.format(path=path, why=why))
    there = st is not None
    try:
        now = blob_sha(read_inside(root, path)[0]) if there else None
    except OSError as err:
        raise SyncError(NOT_WRITTEN.format(path=path, why=err.strerror or err)) from None
    if now != here_sha:
        raise SyncError(CHANGED_SINCE.format(path=path))
    try:
        place = Place(root, path)
    except Refused as err:
        raise SyncError(REFUSED.format(path=path, why=err.why)) from None
    except OSError as err:
        raise SyncError(NOT_WRITTEN.format(path=path, why=err.strerror or err)) from None
    with place:
        try:
            place.write(data)
        except Refused as err:
            raise SyncError(REFUSED.format(path=path, why=err.why)) from None
        except OSError as err:
            raise SyncError(NOT_WRITTEN.format(path=path, why=err.strerror or err)) from None
        if there:
            try:
                place.still_here()
            except Refused as err:
                raise SyncError(REFUSED.format(path=path, why=err.why)) from None
            except OSError as err:
                raise SyncError(NOT_WRITTEN.format(path=path, why=err.strerror or err)) from None
            try:
                binned = bool(bin(dest))
            except OSError:
                binned = False
            if not binned or os.path.lexists(dest):
                raise SyncError(NO_BIN.format(path=path))
        try:
            place.put()
        except Refused as err:
            raise SyncError(NOT_PUT.format(path=path, why=err.why)) from None
        except OSError as err:
            raise SyncError(NOT_PUT.format(path=path, why=err.strerror or err)) from None
    return dest


# ---- stepping the whole project back --------------------------------------------------
@dataclass
class StepBack:
    upload: Upload
    head: Remote                   # the repo's newest version, looked at just before
    latest: Latest                 # what to write: the very steps Get the latest writes with

    def count(self):
        return len(self.latest.takes) + (1 if self.latest.project_changed else 0)


def plan_step_back(head, upload, files, local):
    """What stepping the project's folder back to `upload` (whose files are `files`) does,
    from the folder as gathered (`githubsync.gather`): each file to replace, add or
    remove. A file read from outside the folder (the mod's, a template) is never removed,
    and one the upload has otherwise is written into the folder."""
    takes = []
    for path in sorted(set(files) | {p for p, loc in local.items() if loc.what == "folder"}):
        if kept_on_github(path) or path == PROJECT_FILE:
            continue
        theirs, loc = files.get(path), local.get(path)
        mine = loc.sha if loc is not None else None
        if theirs == mine:
            continue
        here = mine if loc is not None and loc.what == "folder" else None
        if theirs is None and here is None:
            continue
        takes.append(Take(path, theirs, here))
    there = Remote(head.repo, head.branch, head.push, head.private, upload.sha, upload.tree, dict(files))
    mine = local.get(PROJECT_FILE)
    changed = files.get(PROJECT_FILE) is not None and files.get(PROJECT_FILE) != (mine.sha if mine else None)
    return StepBack(upload, head, Latest(there, takes, [], changed))


def written(step, root):
    """The absolute paths a step back wrote or removed, for every panel's lists."""
    return [os.path.join(root, *t.path.split("/")) for t in step.latest.takes]

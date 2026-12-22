"""Base ACE updates: a newer base ACE library, built from ACEmulator's newest repos on
this computer, and the way back to the one that shipped. No Qt here but the settings.


**What is checked.** The library records the commit of every repo it was built from
(`core/baselib.py` `sources()`): ACE-World-16PY-Patches, ACE-World-16PY, and the PCAP
supplement, ace-world. `check` asks GitHub about the two repos alone (`REPOS`) - each one's newest
commit and, where it is not the library's, how many commits newer it is: one or two
requests a repo, never a token, the repos being public (`core/github.py`, "Base ACE
updates").

**What an update does.** `update` downloads each of the two repos' archives at the commit
the check saw, a megabyte at a time straight to a file in the toolkit's data folder
(`base ace`), never into memory; builds the whole library from the archives with the same
builder as the shipped one (`core/baselibbuild.py`, reading each zip in place), into a new
file beside them; reads it back (every kind's count, every PCAP weenie and entries picked
at random against the bytes they were built from); and only then is it `switch`ed to. The
archives are removed whatever happens. The shipped library in the repo is never written: a
failed or cancelled update leaves the library in use as it was, and `use_shipped` puts the
shipped one back.

**The PCAP weenies are carried, not downloaded**. ace-world is neither checked nor downloaded (about 43 MB of the
172 it took with it). Its 815 entries are carried into the new library exactly as they are
- bytes, names, paths, still the kind "pcap weenies", its source recorded as it was -
from the library that shipped (`baselib.shipped()`, the file in `core/data`), never from
the library in use (so a damaged update cannot pass anything on to the
next). One whose WCID the two repos now have is left out, as the tool leaves it. So an
updated library is no longer byte for byte what `tools/build base library.py` builds from
three repos: its `meta` table counts the files differently (ace-world's 28,860 were not
walked: each carried entry counts as one, with a fate of its own), and ace-world's date is
the one the shipped library recorded; every entry is the same.

**Where the work happens.** All of it on the step's own thread (`githubwindows.Progress`):
the requests, the download, the build (about a minute and 600 MB at its peak on the real
repos, measured in the container: the builder keeps every entry it will write) and the
check. The window thread only switches, which is a setting and a file name.

**Which library is in use** is kept in the settings (`base ace/updated library`, the
file's name in the data folder) and chosen again as the program starts (`restore`, from
`app.py`); one that has gone or no longer reads is forgotten, and the shipped one used.
A panel that listens for Base ACE changing (`core/baseace.py` `listen`) is told at the
switch; what a panel has already shown from the old library may stay until the toolkit
is restarted, and the panel says so.
"""
import glob
import os
import random
import shutil
import zipfile
import zlib

from .counting import counted
from core import baselib, baselibbuild, github, settings

KEY = "base ace/updated library"
FOLDER = "base ace"
NAME = "base ace library"
# most authoritative first, as the library's sources are; the PCAP supplement (ace-world)
# is carried from the shipped library, never checked or downloaded
REPOS = ("ACEmulator/ACE-World-16PY-Patches", "ACEmulator/ACE-World-16PY")
ROOM = 1 << 30                  # free space asked for before downloading
CHECKED = 500                   # entries read back from a new library
TELL_EVERY = 500                # files built between two lines of progress

DAMAGED = "The download of {name} was damaged, so nothing was changed: try again."
NO_ROOM = ("There is not enough free space for an update ({free} free; it needs about 1 GB while "
           "it works): nothing was downloaded.")
NOT_WRITTEN = "The update could not write in the toolkit's data folder ({why}): nothing was changed."
BAD_BUILD = "The new library could not be built ({why}), so nothing was changed."
BAD_READ = "The new library did not read back as it was built ({why}), so nothing was changed."
LIMITED = ("GitHub is limiting requests from this computer just now (without a sign-in it allows "
           "60 an hour): try again in about {minutes}.")


class Repo:
    """One repo the library is built from: what the library has and what GitHub has."""

    def __init__(self, full, have="", have_date=""):
        self.full, self.name = full, full.rsplit("/", 1)[-1]
        self.have, self.have_date = have, have_date
        self.newest, self.newest_date = "", ""
        self.behind = None                       # commits newer, when GitHub could say

    @property
    def newer(self):
        return bool(self.newest) and self.newest != self.have

    def said(self):
        """One line of the check, in words."""
        if not self.newer:
            return f"{self.name}: up to date ({_day(self.have_date) or self.have[:7]})"
        if not self.have:
            return f"{self.name}: not in the library in use; newest {_day(self.newest_date)}"
        count = (f"{counted(self.behind, 'change')} newer" if self.behind is not None else "newer")
        return (f"{self.name}: {count} - newest {_day(self.newest_date)}, "
                f"the library in use has {_day(self.have_date) or self.have[:7]}")


class Check:
    def __init__(self, repos, updated):
        self.repos = repos
        self.updated = updated               # an updated library is in use (not the shipped)

    def newer(self):
        return any(r.newer for r in self.repos)

    def said(self):
        lines = [r.said() for r in self.repos]
        if self.newer():
            head = "ACEmulator has newer Base ACE content than the library in use."
            tail = ("Updating downloads both repos whole (about 130 MB, which can take some minutes), "
                    "builds a new library from them on this computer with the PCAP weenies carried over "
                    "from the library that shipped, and uses it once it reads. The library that shipped "
                    "is kept: GitHub ▸ Use the library that shipped puts it back.")
        else:
            head = "Base ACE is up to date: the library in use was built from ACEmulator's newest."
            tail = ""
        return "\n\n".join(p for p in (head, "\n".join(lines), tail) if p)


def _day(iso):
    """"8 Oct 2026" from GitHub's or git's ISO date; the text as it is if it does not read."""
    import datetime
    if not iso:
        return ""
    try:
        when = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return iso
    return f"{when.day} {when:%b %Y}"


def _limited(err):
    if isinstance(err, github.HttpError) and err.wait is not None:
        return github.GitHubError(LIMITED.format(minutes=counted(max(1, (err.wait + 59) // 60), "minute")))
    return err


# ---- the check -----------------------------------------------------------------------
def check(client, job):
    """Ask GitHub for each repo's newest commit; how far the library in use is behind."""
    try:
        have = {s["repo"].lower(): s for s in baselib.open().sources()}
    except baselib.Missing:
        have = {}
    repos = []
    for full in REPOS:
        s = have.get(full.rsplit("/", 1)[-1].lower(), {})
        repo = Repo(full, s.get("commit", ""), s.get("date", ""))
        job.tell(f"Asking GitHub about {repo.name}…")
        try:
            repo.newest, repo.newest_date = job.call(client.newest, full)
            if repo.newer and repo.have:
                try:
                    repo.behind = job.call(client.behind, full, repo.have, repo.newest)
                except github.HttpError as err:
                    if err.wait is not None:
                        raise
                    repo.behind = None        # the library's commit is not GitHub's any more
        except github.HttpError as err:
            raise _limited(err) from None
        repos.append(repo)
    return Check(repos, baselib.chosen() is not None)


# ---- the update ----------------------------------------------------------------------
def folder():
    return settings.data_dir(FOLDER)


def update(client, chk, job, where=None):
    """Download, build and read back a library of the commits `chk` saw; the new file's
    path. Raises GitHubError (with a sentence) or Cancelled; nothing is switched here."""
    where = where or folder()
    tidy(where)
    try:
        free = shutil.disk_usage(where).free
    except OSError:
        free = None
    if free is not None and free < ROOM:
        raise github.GitHubError(NO_ROOM.format(free=f"{free / 1e9:.1f} GB"))
    archives, made = [], None
    try:
        for n, repo in enumerate(chk.repos, 1):
            part = os.path.join(where, f"{repo.name} {repo.newest[:7]}.zip.part")
            job.tell(f"Downloading {repo.name} ({n} of {len(chk.repos)})…")
            try:
                job.call(client.zipball, repo.full, repo.newest, part, job)
                done = part[:-len(".part")]
                os.replace(part, done)
            except github.HttpError as err:
                raise _limited(err) from None
            except OSError as err:
                raise github.GitHubError(NOT_WRITTEN.format(why=err.strerror or type(err).__name__)) from None
            finally:
                _remove(part)
            archives.append(done)
        made = _build(chk, archives, where, job)
        return made
    except BaseException:
        if made:
            _remove(made)
        raise
    finally:
        for a in archives:
            _remove(a)


def _source(repo, archive):
    src = {"archive": archive, "name": repo.name, "url": "https://github.com/" + repo.full,
           "commit": repo.newest, "date": repo.newest_date, "licence": ""}
    r = baselibbuild.reader(src)
    try:
        src["licence"] = baselibbuild.licence_of(r.read("LICENSE").decode("utf-8", "replace"))
    except KeyError:
        pass
    finally:
        r.close()
    return src, len(r.names)


def carried():
    """(the PCAP supplement's source, [baselibbuild.Carried]) from the library that shipped,
    or None when it has no PCAP weenies (an older library): every entry as it is stored."""
    try:
        lib = baselib.open(baselib.shipped())
    except baselib.Missing:
        return None
    try:
        if not lib.has_kind(baselibbuild.PCAP):
            return None
        info = {key: (name, detail, rows) for key, name, detail, rows in lib.rows(baselibbuild.PCAP)}
        paths = lib.paths(baselibbuild.PCAP)
        first = lib.source(baselibbuild.PCAP, next(iter(info)))
        source = {"name": first["repo"], "url": first["url"], "commit": first["commit"],
                  "date": first["date"], "licence": first["licence"]}
        entries = [baselibbuild.Carried(key, *info[key], paths[key], data)
                   for key, data in lib.each(baselibbuild.PCAP)]
    finally:
        lib.close()
    return source, entries


def _build(chk, archives, where, job):
    by = {r.full: (r, a) for r, a in zip(chk.repos, archives)}
    try:
        main, total = [], 0
        for full in REPOS:
            src, n = _source(*by[full])
            main.append(src)
            total += n
        pcap = carried()
        total += len(pcap[1]) if pcap else 0

        def tell(walked):
            job.check()
            if walked % TELL_EVERY == 0 or walked == total:
                job.tell(f"Building the library: {walked:,} of {total:,} files", walked, total)

        build = baselibbuild.Build(main, None, tell, pcap)
        job.check()
        job.tell("Writing the new library…")
        out = _free_name(where, chk)
        build.write(out)
    except (zipfile.BadZipFile, zlib.error, EOFError, baselibbuild.BuildError, KeyError) as err:
        bad = _which_damaged(chk, archives)
        if bad is not None:
            raise github.GitHubError(DAMAGED.format(name=bad)) from None
        raise github.GitHubError(BAD_BUILD.format(why=_short(err))) from None
    except OSError as err:
        raise github.GitHubError(NOT_WRITTEN.format(why=err.strerror or type(err).__name__)) from None
    try:
        job.tell("Checking the new library reads…")
        verify(out, build)
    except BaseException:
        _remove(out)
        raise
    return out


def _which_damaged(chk, archives):
    """The repo whose archive does not read whole, or None."""
    for repo, a in zip(chk.repos, archives):
        try:
            with zipfile.ZipFile(a) as z:
                if z.testzip() is not None:
                    return repo.name
        except (zipfile.BadZipFile, zlib.error, EOFError, OSError):
            return repo.name
    return None


def _short(err):
    text = str(err) or type(err).__name__
    return text if len(text) <= 160 else text[:157] + "…"


def _free_name(where, chk):
    stem = os.path.join(where, NAME + " " + " ".join(r.newest[:7] for r in chk.repos))
    out, n = stem + ".db", 1
    while os.path.exists(out):
        n += 1
        out = f"{stem} ({n}).db"
    return out


def verify(path, build, sample=CHECKED):
    """Open the library written and compare it with the build: every kind's count, every
    PCAP weenie carried and entries picked at random (seeded) byte for byte. Raises
    GitHubError."""
    try:
        lib = baselib.open(path)
        try:
            counts = {k: n for k, _label, n in lib.kinds()}
            want = build.counts()
            if any(counts.get(k, 0) != n for k, n in want.items()) or not counts.get(baselibbuild.WEENIES):
                raise github.GitHubError(BAD_READ.format(why="its counts differ"))
            entries = build.ordered()
            pcap = [e for e in entries if e.kind == baselibbuild.PCAP]
            for e in pcap + random.Random(1).sample(entries, min(sample, len(entries))):
                if lib.data(e.kind, e.key) != e.data:
                    raise github.GitHubError(BAD_READ.format(why=f"{e.kind} {e.key} differs"))
        finally:
            lib.close()
    except baselib.Missing as err:
        raise github.GitHubError(BAD_READ.format(why=_short(err))) from None


# ---- which library is in use ----------------------------------------------------------
def switch(path, baseace=None):
    """Use the library at `path` from now on, remembered; tell whoever listens. Raises
    GitHubError when it does not open (nothing is changed then)."""
    try:
        baselib.open(path).close()
    except baselib.Missing as err:
        raise github.GitHubError(BAD_READ.format(why=_short(err))) from None
    settings.save_value(KEY, os.path.basename(path))
    baselib.choose(path)
    _told(baseace)
    tidy(os.path.dirname(path))


def use_shipped(baseace=None):
    """Put the library that shipped back in use; the updated one is removed when it can be."""
    old = baselib.chosen()
    settings.save_value(KEY, "")
    baselib.choose(None)
    _told(baseace)
    if old:
        tidy(os.path.dirname(old))


def restore():
    """As the program starts: use the updated library remembered, if it is there and
    reads; else forget it and use the shipped one."""
    name = settings.load_value(KEY, "", str) or ""
    where = settings.data_dir(FOLDER, make=False)
    path = os.path.join(where, os.path.basename(name)) if name else None
    if path is not None:
        try:
            baselib.open(path).close()
        except baselib.Missing:
            settings.save_value(KEY, "")
            path = None
    baselib.choose(path)
    # a library an earlier run could not remove (Windows: still open then) goes now
    tidy(where, libraries_only=True)
    return path


def _told(baseace):
    if baseace is not None:
        baseace.library_changed()


def tidy(where, libraries_only=False):
    """Remove what an update leaves in its folder: archives, a part downloaded, a library
    half written, and every library but the one in use (`libraries_only`, as the program
    starts: the libraries alone). The shared library is let go of when another is chosen
    (`baselib.choose`), so the one replaced goes at once; one still open elsewhere
    (Windows will not delete it: a panel's worker still reading it) is left, and removed
    at the next update or the next start (`restore`)."""
    keep = baselib.chosen()
    keep = os.path.normcase(os.path.abspath(keep)) if keep else None
    patterns = (NAME + " *.db",) if libraries_only else ("*.zip", "*.zip.part", "*.actk-tmp", NAME + " *.db")
    for pattern in patterns:
        for path in glob.glob(os.path.join(glob.escape(where), pattern)):
            if keep is None or os.path.normcase(os.path.abspath(path)) != keep:
                _remove(path)


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def in_use():
    """The library in use, in words, for the GitHub menu's greyed row."""
    try:
        lib = baselib.open()
    except baselib.Missing:
        return "Base ACE library: missing"
    which = "updated" if baselib.chosen() else "as shipped"
    return f"Base ACE library {which}: " + ", ".join(
        f"{s['repo']} {_day(s['date']) or s['commit'][:7]}" for s in lib.sources())

"""Where the client's dat files are, without anyone being asked to type a path.

Nobody wants to browse for `client_portal.dat` the first time they open the icon
browser, and most people have it in one of about six places. So: look in the
usual install folders, ask the registry if there is one, and check each candidate
by reading its header rather than by trusting its name - a file called
client_portal.dat that is a half-finished download should not be offered as one.

The four dats a retail install has, and what each is for:

  client_portal.dat         icons, textures, models, the ClothingBase - everything
                            this program has any use for
  client_cell_1.dat         landblocks: the world's terrain and buildings
  client_local_English.dat  strings
  client_highres.dat        optional higher-resolution textures, often absent

Finding a folder is cheap; opening a 900MB file is not, so nothing here opens
one. It reports what is there and leaves the choosing to the caller.
"""
import os
import struct

from .container import CELL, HEADER_OFFSET, MAGIC, PORTAL

# `data_set` in the header, which is what actually says which dat this is. The
# field named `file_type` is the same 0x5442 in all of them, so filtering on it
# rejects everything - which is exactly what this did until a real client_portal
# .dat was put in front of it.
KINDS = {1: "portal", 2: "cell", 3: "language", 4: "highres"}

# What the client calls them. The language one varies by install, so it is matched
# by prefix.
NAMES = ("client_portal.dat", "client_cell_1.dat", "client_highres.dat")
LANGUAGE_PREFIX = "client_local_"

# The folders an install ends up in. %-names are expanded; missing ones are
# skipped without comment.
FOLDERS = (
    r"C:\Turbine\Asheron's Call",
    r"C:\Games\Turbine\Asheron's Call",
    r"C:\Games\Asheron's Call",
    r"C:\ac",
    r"%PROGRAMFILES%\Turbine\Asheron's Call",
    r"%PROGRAMFILES(X86)%\Turbine\Asheron's Call",
    r"%PROGRAMFILES%\Asheron's Call",
    r"%PROGRAMFILES(X86)%\Asheron's Call",
    r"%LOCALAPPDATA%\Asheron's Call",
    r"%USERPROFILE%\Asheron's Call",
    r"%USERPROFILE%\Documents\Asheron's Call",
    r"%USERPROFILE%\Desktop\Asheron's Call",
    # Linux and Mac, for anyone running the client under wine or keeping a copy
    "~/Asheron's Call",
    "~/ac",
    "~/Documents/Asheron's Call",
    "~/.wine/drive_c/Turbine/Asheron's Call",
    "~/.wine/drive_c/Games/Asheron's Call",
)


class Found:
    """One dat file that is really a dat file."""

    def __init__(self, path, data_set, block_size, size):
        self.path = path
        self.data_set = data_set
        self.block_size = block_size
        self.size = size

    @property
    def kind(self):
        return KINDS.get(self.data_set, f"data set {self.data_set}")

    @property
    def name(self):
        return os.path.basename(self.path)

    @property
    def is_portal(self):
        return self.data_set == 1

    @property
    def rank(self):
        """Where this dat sorts among the ones found: lowest first.

        client_highres.dat says data_set 1 as well - the header calls it a
        portal dat - so the header alone cannot tell the two apart, and sorting
        by path put "client_highres" ahead of "client_portal" on every install
        that has both. The icon browser then opened the 133MB highres dat
        instead of the 926MB portal one. So a portal dat with the portal dat's
        own name comes first, any other portal next, and the rest after.
        """
        if not self.is_portal:
            return 2
        return 0 if self.name.lower() == "client_portal.dat" else 1

    def __repr__(self):
        return f"<Found {self.name} {self.kind} {self.size:,} bytes>"


def inspect(path):
    """A `Found` for a real dat, or None. Reads 20 bytes, never the file."""
    try:
        size = os.path.getsize(path)
        if size < HEADER_OFFSET + 80:
            return None
        with open(path, "rb") as fh:
            fh.seek(HEADER_OFFSET)
            raw = fh.read(20)
        if len(raw) < 20:
            return None
        file_type, block_size, claimed, data_set, _subset = struct.unpack("<5I", raw)
    except OSError:
        return None
    # Three things a dat is, and a half-downloaded one is not: the B-tree marker,
    # a block size that is a small power of two, and a recorded length that fits
    # inside the file. The last is what catches a copy that stopped part way,
    # which is better refused here than failed on half an hour later.
    if file_type != MAGIC:
        return None
    if block_size == 0 or block_size > 0x10000 or block_size & (block_size - 1):
        return None
    if claimed > size:
        return None
    return Found(path, data_set, block_size, size)


# A portal dat holds the RegionDesc ACE reads from it at start
# (`ACE.DatLoader/PortalDatDatabase.cs:17`, `FileTypes/RegionDesc.cs:13`); the
# highres dat, whose header says portal too (`DatDatabaseType.cs:5`), is opened by
# ACE as a plain DatDatabase and read for nothing of the kind (`DatManager.cs:64-72`,
# where ACE tells it by its file name alone).
REGION_ID = 0x13000000


def kind_of(path):
    """What a dat file really is, from its contents and never its name: "portal",
    "highres", "cell", "language", another data set's word, or None when it is
    not a dat. A portal-set dat is "portal" only when its directory holds the
    RegionDesc (REGION_ID); one without it is "highres". Reads the header, and for a
    portal-set dat its directory (0.10s for the 79,694 files of his portal dat)."""
    got = inspect(path)
    if got is None:
        return None
    if got.data_set != 1:
        return got.kind
    from .container import Dat, DatError
    try:
        with Dat(path) as dat:
            return "portal" if REGION_ID in dat.files else "highres"
    except (DatError, OSError):
        return None


def looks_like_dat_name(name):
    low = name.lower()
    return low in [n.lower() for n in NAMES] or low.startswith(LANGUAGE_PREFIX)


def in_folder(folder):
    """Every dat in one folder, portal first."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    out = []
    for name in names:
        if not looks_like_dat_name(name):
            continue
        got = inspect(os.path.join(folder, name))
        if got:
            out.append(got)
    out.sort(key=lambda f: (f.rank, f.name))
    return out


def _registry_folders():
    """Install paths the client left in the registry. Windows only."""
    try:
        import winreg
    except ImportError:
        return []
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Turbine\Asheron's Call"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Turbine\Asheron's Call"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Turbine\Asheron's Call"),
    ]
    out = []
    for root, path in keys:
        try:
            with winreg.OpenKey(root, path) as k:
                for value in ("DocumentsFolder", "InstallPath", "Path"):
                    try:
                        got = winreg.QueryValueEx(k, value)[0]
                    except OSError:
                        continue
                    if isinstance(got, str) and got:
                        out.append(got)
        except OSError:
            continue
    return out


def candidate_folders(extra=()):
    """The folders worth looking in, de-duplicated, in the order to try them.

    `ACTK_INSTALLS` (folders joined by the path separator; may be empty) replaces
    the registry and the usual list, so a test never finds the real client that
    is installed on the machine it runs on. `extra` is still looked in first."""
    forced = os.environ.get("ACTK_INSTALLS")
    usual = (forced.split(os.pathsep) if forced is not None
             else list(_registry_folders()) + list(FOLDERS))
    out = []
    for raw in list(extra) + usual:
        if not raw:
            continue
        path = os.path.expandvars(os.path.expanduser(str(raw)))
        if "%" in path:                       # an unexpanded variable: not here
            continue
        path = os.path.abspath(path)
        if path not in out:
            out.append(path)
    return out


def find(extra=()):
    """Every dat found anywhere worth looking, portal dats first.

    `extra` goes to the front - a folder the user has already chosen, or an
    install the usual list does not know about.
    """
    seen, out = set(), []
    for folder in candidate_folders(extra):
        for got in in_folder(folder):
            key = os.path.normcase(got.path)
            if key in seen:
                continue
            seen.add(key)
            out.append(got)
    # By kind only: the sort is stable, so within a kind the folders keep the
    # order they were looked in, `extra` first. Sorting by path as well put
    # any install whose path came first in the alphabet ahead of the one
    # handed in (an install folder before a temporary one).
    out.sort(key=lambda f: f.rank)
    return out


def find_portal(extra=()):
    """The first portal dat worth opening, or None."""
    for got in find(extra):
        if got.is_portal:
            return got
    return None


def cell_and_portal(folder):
    """(cell dat path, portal dat path) of a folder the user named, or of the first
    install found when `folder` is empty; None for one that is not there."""
    found = in_folder(folder) if folder else find()
    cell = next((f.path for f in found if f.data_set == CELL), None)
    portal = next((f.path for f in found if f.data_set == PORTAL), None)
    return cell, portal

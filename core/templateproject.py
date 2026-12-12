"""Saving templates, and copying out of them.

The templates live in one folder in the user's documents, `Documents\\ACToolkit\\Templates`
(`ACTK_DOCUMENTS` moves it, so a test never touches the user's). Its layout is the kinds layout of
any project (`core.projectfolders`): `Weenies` with a folder a kind (`Creatures`,
`Generators`, ...), `recipes`, `treasurewield`, `treasuredeath`, `clothing mods`, and beside them
`encounter templates` and `quest templates`.

Every panel that offers templates does the same two things, so they are here once:

* **save a weenie as a template** (`save_weenie`): a copy of it goes into `Weenies` in
  the folder for its kind, keeping its own WCID and class name (a template has no number
  space of its own; the copy is renumbered when it is used). A second template with a
  WCID a template already has is refused, so a template is found by its number.
* **copy a template into the current project** (`copy_weenie`): the template's file is
  read, and a copy written into the current project's folder for its kind under that
  project's next free WCID. The template stays as it is.

Only `object_Id` moves when a copy is renumbered (`Weenie.retarget`): what a
template spawns, wields or drops keeps naming the weenies it named. A copy of a
generator therefore still spawns the creatures it named until those are copied too;
the callers say so.

Every other kind of template is a file in the library's folder for its kind - a recipe
in `recipes`, a wielded treasure table in `treasurewield`, a death row in `treasuredeath`, a look in `clothing mods`, a
saved encounter in `encounter templates` and a quest's structure in `quest templates`
(`core/encounter/questtemplates.py`) - and the same two things are `files` (what is
there, to list) and `save_file` (put a text there under a name, never over one). What a
copy is renumbered to is each panel's own business: it knows its ids.

A template project a user already had is moved here once (`move_old`, below).

Nothing is asked here and nothing is written over: a file already at the place a
copy would go is a refusal (`TemplateError`), said in words the panel shows.
No Qt; safe on a thread.
"""
import copy
import os

from . import emotefiles, projectfolders, safewrite, settings
from .weenie.identity import filename_for, suggest_class_name, wcid_in_filename
from .weenie.sqlread import SqlParseError, parse_file
from .weenie.sqlwrite import WeenieWriter

LIBRARY_NAME = "Templates"                    # the library's name in a panel's words; it is no project of his
LIBRARY_PARTS = ("ACToolkit", "Templates")    # under the user's documents (`ACTK_DOCUMENTS` moves it)
MOVED_KEY = "templates/moved"                 # settings: the old template project has been moved (or there was none)
NO_CURRENT = "Pick a project in the Project menu first: a template is copied into the current project"


class TemplateError(Exception):
    """Why a template was not saved or copied, in words for the panel's status line."""


def root():
    """The templates folder: `Documents\\ACToolkit\\Templates`, where the user's documents
    are (`core.places.documents_folder`; `ACTK_DOCUMENTS` moves it). Not made here."""
    from . import places
    docs = os.environ.get("ACTK_DOCUMENTS") or places.documents_folder() or os.path.expanduser("~")
    return os.path.join(docs, *LIBRARY_PARTS)


def library():
    """The library as a `Project` (never in the registry, no ranges): one folder, the
    root, so `projectfolders.folder_for` finds the folder of each kind in it."""
    from .projects import Project
    return Project(LIBRARY_NAME, [root()])


def inside(path):
    """Whether `path` is in the templates folder."""
    if not path:
        return False
    here = os.path.normcase(os.path.abspath(root())).rstrip(os.sep) + os.sep
    return (os.path.normcase(os.path.abspath(path)) + os.sep).startswith(here)


def _has_wcid(wcid):
    """The path of a template weenie already saved under this WCID (by its file's name,
    which `filename_for` begins with the number), or None."""
    where = folder(None, projectfolders.WEENIES)
    for base, _dirs, names in os.walk(where):
        for name in sorted(names):
            if name.lower().endswith(".sql") and wcid_in_filename(name) == wcid:
                return os.path.join(base, name)
    return None


def _into(projects, project, weenie, writer, taken, what, renumber=True):
    """Write a copy of `weenie` into `project`'s folder for its kind, renumbered to the
    project's next free WCID (`renumber`), or as it is. Returns (path, WCID, kind)."""
    if renumber and not project.ranges:
        raise TemplateError(f"{what}: project {project.name} has no WCID ranges yet - give it one in the "
                            "Project panel, so the copy has a number to take")
    kind = projectfolders.kind_of_sql(writer.write(weenie), weenie.type)
    folder = projectfolders.folder_for(project, projectfolders.WEENIES, kind)
    if folder is None:
        raise TemplateError(f"{what}: project {project.name} has no folder yet - assign one in the Project panel")
    w = copy.deepcopy(weenie)
    w.newline = getattr(weenie, "newline", "\n")
    if renumber:
        wcid = projects.next_free(project.name, set(taken), kind)
        if wcid is None:
            raise TemplateError(f"{what}: project {project.name}'s ranges are full for "
                                f"{projectfolders.P.shown(kind)}")
        w.retarget(wcid)
        w.class_name = suggest_class_name("", wcid, w.name)
    else:
        wcid = weenie.class_id
        there = _has_wcid(wcid)
        if there:
            raise TemplateError(f"{what}: template {wcid} is already saved ({os.path.basename(there)}); "
                                "a template is found by its number")
    path = os.path.join(folder, filename_for(wcid, w.name))
    if os.path.exists(path):
        raise TemplateError(f"{what}: {os.path.basename(path)} is already in {folder}")
    made = not os.path.isdir(folder)
    projectfolders.make_folder(folder)
    try:
        emotefiles.write_pair(path, writer.write(w), "", w.emotes, exclusive=True)   # with its .es, or neither
    except OSError as err:
        if made:
            projectfolders.unmake([folder])
        raise TemplateError(f"{what}: {err.strerror or err}") from err
    # the project's folder is read again now: the number just taken is known to
    # be taken, and whoever watches the scans (the Weenie panel's list) sees the file
    if projects is not None:
        projects.wrote(path)
    return path, wcid, kind


def save_weenie(projects, weenie, lookups=None, taken=()):
    """Save a copy of `weenie` (a parsed Weenie) as a template, under its own WCID.
    Returns (path, WCID, kind, the library's name)."""
    path, wcid, kind = _into(projects, library(), weenie, WeenieWriter(lookups, strict=False), taken,
                             "Not saved as a template", renumber=False)
    return path, wcid, kind, LIBRARY_NAME


def copy_weenie(projects, template_path, lookups=None, taken=()):
    """Copy the template at `template_path` into the current project. Returns
    (path, WCID, kind, the current project's name)."""
    project = projects.current_project() if projects is not None else None
    if project is None:
        raise TemplateError(NO_CURRENT)
    try:
        weenie = parse_file(template_path)
    except (SqlParseError, OSError, UnicodeDecodeError) as err:
        raise TemplateError(f"The template {os.path.basename(template_path)} could not be read: {err}") from err
    path, wcid, kind = _into(projects, project, weenie, WeenieWriter(lookups, strict=False), taken,
                             "Not copied from the template")
    return path, wcid, kind, project.name


# ---- every other kind of template: files in the library's folder for the kind ----
ENCOUNTER_FOLDER = "encounter templates"      # saved encounters (JSON): no ACE folder, so beside the kinds'
QUEST_FOLDER = "quest templates"              # the Quest builder's quest structures (JSON): beside them too
BESIDE = (ENCOUNTER_FOLDER, QUEST_FOLDER)     # kept in the library's root, not in a kind's folder


def folder(projects, kind):
    """The library's folder for `kind` (one of `projectfolders.FILE_KINDS`, or one of
    BESIDE). Not made here. `projects` is kept so a caller's signature stays what it
    was; the library is the same whatever it is."""
    if kind in BESIDE:
        return os.path.join(root(), kind)
    return projectfolders.folder_for(library(), kind)


def files(projects, kind, ext=".sql"):
    """[(title, path)] of the library's files of a kind, by name: every
    file ending `ext` in its folder for the kind and the folders inside it. The
    title is the file's name without the ending. [] with none."""
    where = folder(projects, kind)
    if not where or not os.path.isdir(where):
        return []
    out = []
    for base, dirs, names in os.walk(where):
        dirs.sort(key=str.lower)
        for name in names:
            if name.lower().endswith(ext):
                out.append((name[:-len(ext)], os.path.join(base, name)))
    return sorted(out, key=lambda t: (t[0].lower(), t[1]))


def save_file(projects, kind, name, text, what="Not saved as a template"):
    """Write `text` as the file `name` in the library's folder for `kind`, never over a
    file. Returns (path, the library's name)."""
    where = folder(projects, kind)
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise TemplateError(f"{what}: the name {name!r} is not a file name (no folders, no \"..\")")
    if "_" in name:
        raise TemplateError(f"{what}: the name {name!r} has an underscore (spaces are fine, underscores never)")
    path = os.path.join(where, name)
    if os.path.exists(path):
        raise TemplateError(f"{what}: {name} is already in {where}")
    made = not os.path.isdir(where)
    projectfolders.make_folder(where)
    try:
        safewrite.write_text(path, text, newline="", exclusive=True)
    except OSError as err:
        if made:
            projectfolders.unmake([where])
        raise TemplateError(f"{what}: {err.strerror or err}") from err
    if projects is not None:
        projects.wrote(path)              # every list that follows the scans shows it
    emotefiles.sync_files([path])         # a weenie's EmoteScript copy (core/emotefiles.py)
    return path, LIBRARY_NAME


# ---- a template project a user already had: moved here, once ----------------------------
OLD_TEMPLATE_KEY = "project.template"        # settings: the name of the old template project

# the folders the old template lists read, and where each goes in the library
_OLD_KINDS = (projectfolders.WEENIES, projectfolders.RECIPES, projectfolders.TREASUREWIELD,
              projectfolders.TREASUREDEATH, projectfolders.CLOTHING)
# Only these were made for templates alone. A weenie, recipe, treasure table or look in the
# old template project cannot be told from the project's own (a template was a copy written
# into the same folders, with nothing to mark it), so for those the copy stays beside them.


def _old_sources(project):
    """[(source folder, library folder, only_templates)] for every folder of the old
    template project the template lists read."""
    out = []
    for kind in _OLD_KINDS:
        src = projectfolders.folder_for(project, kind)
        if src and os.path.isdir(src):
            out.append((src, folder(None, kind), False))
    root_ = projectfolders.root_of(project)
    for name in BESIDE:
        src = os.path.join(root_, name) if root_ else None
        if src and os.path.isdir(src):
            out.append((src, folder(None, name), True))
    return out


def _also_ordinary(project, projects):
    """Whether the old template project is also one he works in: it is the current
    project, or it holds files of a kind no template list reads (events, landblocks,
    quests, spells, the encounters folder)."""
    if projects is not None and projects.current() == project.name:
        return True
    for kind in (projectfolders.EVENTS, projectfolders.LANDBLOCKS, projectfolders.QUESTS,
                 projectfolders.ENCOUNTERS, projectfolders.SPELLS):
        where = projectfolders.folder_for(project, kind)
        if where and os.path.isdir(where) and any(files_ for _b, _d, files_ in os.walk(where)):
            return True
    return False


def _carry(src, dest, remove, moved, skipped, failed):
    """Copy `src` to `dest`, check its size, then remove `src` when `remove`. Never over a
    file already at `dest` (skipped); a file that could not be copied is left where it was
    (failed) and no partial copy is left behind."""
    if os.path.exists(dest):
        skipped.append(dest)
        return
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        safewrite.copy_file(src, dest, exclusive=True)
        if os.path.getsize(dest) != os.path.getsize(src):
            raise OSError("the copy is not the size of the original")
    except OSError:
        failed.append(src)
        try:
            if os.path.exists(dest):
                os.remove(dest)
        except OSError:
            pass
        return
    if remove:
        try:
            os.remove(src)
        except OSError:
            failed.append(src)            # copied, but the original stays: said
            return
    moved.append(dest)


def move_old(projects):
    """On the first start after the update, put the files of a template project the user
    already had into the library (`Documents\\ACToolkit\\Templates`). Once: a setting
    (`MOVED_KEY`) is kept when it ran, and left unset when a file could not be copied, so
    the next start tries those again. Returns the one line to say, or "" when nothing was
    done (no old template project, or it was done before).

    What moves is what the old template lists read: its Weenies folder (the `.es` copies
    beside them too), `recipes`, `treasurewield`, `treasuredeath`, `clothing mods`, `encounter templates`
    and `quest templates`, each file to the same place under the library. The last two are
    for templates alone and are moved. The rest cannot be told from a project's own files,
    so a project that is also one he works in (it is the current project, or it holds
    events, landblocks, quests, spells or encounters) has them COPIED and the originals
    left; a project that is only a template library has them moved. A file already in the
    library is not touched (said). A file is copied and its size checked before its
    original is removed; one that could not be copied stays where it was (said)."""
    if settings.load_value(MOVED_KEY, False, cast=bool):
        return ""
    name = settings.load_value(OLD_TEMPLATE_KEY, "") or ""
    project = projects.registry.find(name) if name and projects is not None else None
    if project is None:
        settings.save_value(MOVED_KEY, True)
        return ""
    ordinary = _also_ordinary(project, projects)
    moved, skipped, failed, kept = [], [], [], []
    for src, dest, only in _old_sources(project):
        remove = only or not ordinary
        for base, dirs, names in os.walk(src):
            dirs.sort(key=str.lower)
            for fname in sorted(names):
                if fname.lower().endswith(".sql") or fname.lower().endswith((".es", ".json")):
                    at = os.path.join(base, fname)
                    to = os.path.join(dest, os.path.relpath(at, src))
                    _carry(at, to, remove, moved, skipped, failed)
                    if not remove and to in moved:
                        kept.append(to)
    if not failed:
        settings.save_value(MOVED_KEY, True)
        settings.save_value(OLD_TEMPLATE_KEY, "")      # the old choice is forgotten with it
    if not (moved or skipped or failed):
        return ""
    where = root()
    said = f"Templates are now kept in {where}"
    if moved:
        said += f": {len(moved)} file{'s' if len(moved) != 1 else ''} from project {project.name}"
        if kept:
            said += f" (copied, {project.name} is also a project you work in: the originals stay there)"
    if skipped:
        said += f"; {len(skipped)} already there, not touched"
    if failed:
        said += f"; {len(failed)} could not be moved and stay in {project.name}"
    projects.wrote(*moved)
    return said + "."

"""Explorer ▸ Quests: the current project's quests, one row a quest (step 6 of the window's rebuild,
piece 3, and his answers of Dec 2). Encounters offers it as a Content part
(`panels/encounters/meta.py`); it lives in `core` because the window builds the Explorer's parts as
it starts, and the shell imports no panel's code then. A double click on a quest opens it as a
"Quest: <name>" tab (Encounters' `MIDDLE` part "Quest", `panels/encounters/questtab.py`): the folder
says which tab it opens (`opens`), so a panel with two middle parts has each folder open its own. One
already open is shown.

**What it lists** is the Quest builder's own list (`core.encounter.quests.read_project`, the
project's weenie folders and its quests folder, Base ACE's library for names): a row a quest, its
name, its kind in the builder's words (`quests.KIND_WORDS`) and its NPC, as
`(folders, "", "<quest> · <kind> · <NPC>", path)` for `core/explorer.py`. It is the first group of
the shelf Explorer ▸ Quests (`shelf`); the second, "Quest rows" (the quest files as forms), is the
Quests/Events SQL Editor's (`core/questrows.py`, step 7).

**A quest's path** (`quest_path`) is what the row and its tab are found by: the NPC's file for a
quest an NPC of the project gives (one graph an NPC, `quests._join`; a quest a second NPC finishes is its giver's,
the finisher's file finding it too, `finds`), else the quest's own row file,
else `QUEST_KEY` and its name (a kill quest string no NPC uses, with no file of its own). Every
quest of a reading has a path of its own.

**Where the work happens:** on a thread of its own, as Explorer ▸ Scripted fights reads (the same
class, `core/scriptedfights.py`, with this read in place of the spawn trees'); read again when the
current project changes, when a save into one of its folders is told (`Projects.wrote`, through
`watch_scans`), and at More ▸ Reload from disk. The read keeps what each file gave in the Encounters
panel's cache folder (`read_project`'s `cache_root`, `core/encounter/quests.py`): a start with
nothing changed opens no file of the project, a first start each file once, and a quest row
changed reads again only the weenies whose facts asked of it. The folder's scan
(`Projects.read_folder`) and the encounter cache are not used: neither holds the emotes and quest
rows a quest's facts are made of.

the row's words, " · " between them; the folder starts open; a right click
offers Open alone, bold.
"""
import os

from PySide6.QtGui import QAction

from core import projectfolders, rightclick, settings
from core import scriptedfights as SF

OWNER = SF.OWNER                        # Encounters' id: a Quest tab is "encounters:<n>" too
TITLE = "Quests"
SHELF = "Quests"                        # Explorer ▸ Quests: this folder and "Quest rows" (`core/questrows.py`)
TAB = "Quest"                           # the middle part a quest opens in (`meta.py`)
QUEST_KEY = "quest:"                    # a quest's path when it has no file of its own
NO_NPC = "no NPC"
ROW = "{name} · {kind} · {npc}"
FINISHED_BY = " \u2192 "                # "<quest> · <kind> · <giver> → <finisher>" ("A second NPC")
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its quests are listed here."
NONE_FOUND = "No quests in {name}'s folders yet. + New ▸ Quest… starts one."
OPEN = "Open"
OPEN_TIP = "Open this quest in a Quest tab"


def quest_path(reading, g):
    """The path a quest is found by (module docstring)."""
    f = reading.facts.get(g.npc) if g.npc else None
    if f is not None and f.path:
        return os.path.normpath(f.path)
    row = reading.rows.get(g.name.casefold())
    if row is not None and row[1]:
        return os.path.normpath(row[1])
    return QUEST_KEY + g.name


def finds(reading, g, path):
    """Whether `path` is a file of quest `g`: its own path, or its second NPC's file ("A second NPC")."""
    f = reading.facts.get(g.finisher) if g.finisher else None
    return bool(path) and os.path.normpath(path) in {quest_path(reading, g)} | (
        {os.path.normpath(f.path)} if f is not None and f.path else set())


def quests_of(reading):
    """The rows for the Explorer: one per quest of the reading, in its order."""
    from core.encounter import quests as Q
    return [((), "", ROW.format(name=g.name, kind=Q.KIND_WORDS[Q.shape_of(g)],
                                npc=(reading.label(g.npc) if g.npc else NO_NPC)
                                + (FINISHED_BY + reading.label(g.finisher) if g.finisher else "")),
             quest_path(reading, g))
            for g in reading.quests]


class QuestFolder(SF.ScriptedFightFolder):
    """The Explorer part (`core/explorer.py`'s `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`), the middle part its rows open in (`opens`), and a quest's right click (`menu_rows`)."""
    title = TITLE
    opens = TAB
    shelf, shelf_at = SHELF, 0              # Explorer ▸ Quests' first group; "Quest rows" the second (step 7)
    thread_name = "explorer-quests"

    def read_rows(self, folders):
        from core import baseace
        from core.encounter import quests as Q
        p = self.project()
        qf = projectfolders.folder_for(p, projectfolders.QUESTS) if p is not None else None
        reading = Q.read_project(folders, [qf] if qf else [], lib=baseace.library(),
                                 should_stop=lambda: self._stop, cache_root=settings.cache_dir("encounters"))
        return quests_of(reading)

    def note(self):
        said = super().note()
        if said == SF.NO_PROJECT:
            return NO_PROJECT
        p = self.project()
        if p is not None and said == SF.NONE_FOUND.format(name=p.name):
            return NONE_FOUND.format(name=p.name)
        return said

    def menu_rows(self, path, host):
        """Open, bold."""
        act = QAction(OPEN, self)
        act.setToolTip(OPEN_TIP)
        act.triggered.connect(lambda _c=False: host.open_item(OWNER, path, part=TAB))
        self._actions = [act]
        return [rightclick.Row(act, bold=True)]

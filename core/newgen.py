"""A new generator's project, folder and WCID, shared by the two pages of the
Placement panel that can make one: the Relative placement generator page and the
Landblock page's "New generator...". No Qt here.

A new generator is saved into the current project (the Project menu's, one for
every panel): its Weenies/Generators folder (`core/projectfolders.py`, made when
the file is written), under the project's next free WCID, taken from its
Generators band first (`core.projects.Projects.next_free(..., kind=GENERATORS)`); the file is
`<WCID> <Name>.sql` and the class `<WCID>-<NameInCamelCase>`
(`core.placealone.new_generator_weenie`).

On the Landblock page the generator is made in memory and written only on Save as.
A WCID shown when it was asked for may have been taken since (another page, a file
made meanwhile), so `retake` works the next free number out again at the moment of
saving and says so when it differs. When the generator is also to be a landblock
instance, `instance_sql` adds its row to the landblock's instances as
`core.placeedit.Building` writes them (a new GUID as other new instances get).
"""
import os
from dataclasses import dataclass

from core import placeedit, projectfolders
from core.encounter import stubs
from core.projects import GENERATORS, check_wcid

DEFAULT_NAME = "New Generator"

# A generator's basics, asked wherever one is made: (key, label, the most it may be, its unit, what it is). Read in ACE,
# ACEmulator/ACE @ 212e05e, Source/ACE.Server/WorldObjects: RegenerationInterval is how
# often it makes again what has gone, and with 0 a Generic generator makes nothing
# (WorldObject_Generators.cs:490-491, WorldObject_Tick.cs:70-78); a GeneratorInitialDelay
# puts off its making only when it is started again (an event restarting it): started for
# the first time, as its landblock loads, it has no RegenerationTimestamp yet and the delay
# schedules "now" (fork aadedb3, WorldObject_Generators.cs:483-504, 644-645;
# WorldObject_Properties.cs:2367-2371), and with RegenerationInterval 0 the delay makes
# nothing at all, the generator never being on the landblock's regeneration list
# (Landblock.cs:647, 756-757, 787-794); it holds at most MaxGeneratedObjects at once and makes InitGeneratedObjects
# as it starts, the first raised to the second where it is less (:56-68).
BASICS = (
    ("regen", "Makes again every", 86400.0, " s",
     "RegenerationInterval (float 41): how often it makes again whatever has gone. With 0 "
     "it makes nothing by itself, only when a signal or an event tells it to."),
    ("delay", "First spawn delayed by", 86400.0, " s",
     "GeneratorInitialDelay (float 121): how long it waits to make anything when it is "
     "started again - an event restarting it. Not its first spawn as its landblock loads, "
     "which comes at once whatever this says. With \"Makes again every\" 0 a delay stops it "
     "making anything at all. 0 for no wait."),
    ("alive", "Most alive at once", 1000.0, "",
     "MaxGeneratedObjects (int 81): how many of its things may be in the world together. "
     "0: as many as its always-made rows want."),
    ("first", "Made when it starts", 1000.0, "",
     "InitGeneratedObjects (int 82): how many it makes as it starts. 0: as many as its "
     "always-made rows want."),
)
BASIC_DEFAULTS = {"regen": 60.0, "delay": 0.0, "alive": 0, "first": 0}


@dataclass
class Request:
    """What the form on the Landblock page asked for."""
    name: str
    project: str
    folder: str
    wcid: int
    with_instance: bool = True
    regen: float = 60.0               # the basics (BASICS), asked on the same form
    delay: float = 0.0
    alive: int = 0
    first: int = 0


def current(projects):
    """(the current project's name, the folder a new generator of it goes into, '')
    - its Weenies/Generators folder (`core/projectfolders.py`), not made here - or
    (None, None, why not): no project in the Project menu, or one with no folder or
    no WCID range (`stubs.current_gate`)."""
    g = stubs.current_gate(projects)
    if not g.ok:
        return None, None, g.message
    name = g.ready[0]
    return name, projectfolders.folder_for(projects.registry.get(name), projectfolders.WEENIES, GENERATORS), ""


def next_wcid(projects, name, folder, taken=(), by=None):
    """(the WCID a new generator would take, the project's name), or (None, why not)
    - (None, None) when no project or folder is picked."""
    if projects is None or not name or not folder:
        return None, None
    try:
        free = projects.next_free(name, taken=taken, kind=GENERATORS, by=by)
    except Exception as err:          # noqa: BLE001 - said, not raised
        return None, f"project {name} gives no number: {err}"
    if free is None:
        return None, f"project {name} has no free number in its ranges"
    return free, name


def problems(projects, wcid, name, path):
    return check_wcid(projects, wcid, name, path).problems


def retake(projects, req, taken=()):
    """(the WCID to save under, a sentence about it or ''): the project's next free
    now; when that is not the number the form showed, the form's was taken meanwhile."""
    free, why = next_wcid(projects, req.project, req.folder, taken)
    if free is None:
        return None, why or "no project is picked"
    if free != req.wcid:
        return free, (f"WCID {req.wcid} was taken since the form was filled in, so "
                      f"{free} is used")
    return free, ""


def instance_sql(reading, landblock, plan, server, wcid, cell, origin, rotation, names=None):
    """The landblock's instance SQL with the generator's own row added: (the SQL, the
    GUID it was given). The rows are `reading`'s instances for the landblock."""
    b = placeedit.Building.for_instances(reading, landblock, plan)
    b.server = server
    k = b.add(wcid, cell, origin, rotation)
    return b.instances_sql(names), b.items[k].value("guid")

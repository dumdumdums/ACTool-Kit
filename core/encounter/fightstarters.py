"""The starters: fight files shipped with the toolkit. No Qt here.

**They are fight files, nothing else** (`fightfile.py`): each is the file the Scripted fight tab writes on Save for a
fight made by the builder's own steps, read with `fightfile.listing` and `fightfile.load` from `FOLDER` (read only, in
the repo beside the other shipped data) and made with "From a fight file…" (`build.new_from_fight_file`) under the name
he types, new WCIDs from his project, "In order", nothing written until Save. **They are made, never typed**:
`tools/build fight starters.py` drives the toolkit's own window - "From its parts" with the answers below, then the
"What it does, and when" rows of "In order" - in a sandbox, and writes what Save would write as the fight file;
`tests/test_fight_starters.py` fails when a shipped file is not what that script makes today, so a change to the
builder is followed by `python3 "tools/build fight starters.py"` and the files it changed in the same pull request.

**What each holds** (`STARTERS`; the names, the line, which ship and every pick):

* "Boss Death" - a boss whose death does things: credit to the killer (`<Stem>Done`, `fightcredit` KILLER), a room
  message (the boss's "When it dies", today's "When it dies, say something"), "this event starts" (`<Stem>Cleared`)
  and the boss drops a key (a placeholder "Boss Key"). One wave of guards first: "From its parts" needs a wave
  (`fightparts.NEED_WAVE`) and "Take out wave N" keeps one.
* "Event Spawn" - "An event is on" starts it (`<Stem>On`, its file written Off with the fight), one wave, no boss, and
  it ends itself when time runs out after 30 minutes (piece 6's stopgap).
* "Linked Door" - a kill opens a door: the boss's death opens a door already placed in the landblock, by its link
  (`fightcredit` LINK), Base ACE's 2179 "Door" (doorprisonactivated: Use "This door cannot be activated from here.",
  ItemUseable No, as a door under a lever's link is), used as it is and kept by number. A lever opening a door is
  Base ACE's own linked lever, not a fight: not shipped.
* "Waves Portal Out" - "From its parts" as it is filled in, two waves, with a boss added and a portal out: Base ACE's
  42852 "Portal to Town Network", used as it is, appearing for 60 s when the boss dies.
* "Health Marks" - a boss that spawns at health marks: three "once" whens on the boss, its health falling below 75, 50
  and 25%, each sending `<Stem>Mark75` (50, 25); three of today's "A signal generator" under "<Fight> Running" (so
  they go when the fight's event stops, and come again with the next fight), each hearing its mark and making
  placeholder "Mark Add" creatures (2, 3, 4) through today's "A creature". One wave of guards first, as above.

Creatures are placeholders (the builder's "New…"), so nothing says a Base ACE creature is right for a server. No ACE
mechanic is used here: every byte is a step the builder already writes.
"""
import os

from . import fightfile as FF

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "fight starters")
HEADING = "Starters, shipped with the toolkit"

# (the fight's name, which is its file's; the one line said beside it)
STARTERS = (
    ("Boss Death", "A boss whose death does things: a quest stamp to the killer, a room message, an event and a key "
                   "on its corpse (one wave of guards first)."),
    ("Event Spawn", "An event spawn with a stopgap: creatures while an event is on; it ends itself after 30 minutes."),
    ("Linked Door", "A kill opens a door: the boss's death opens a door placed in the landblock, linked as Base ACE's "
                    "lever doors are."),
    ("Waves Portal Out", "Waves with a coordinator and a boss, and a portal out when the boss dies."),
    ("Health Marks", "A boss that spawns at health marks: more creatures as its health falls below 75, 50 and 25% (one "
                     "wave of guards first)."),
)
LINE = dict(STARTERS)


def path_of(name, where=None):
    return FF.path_for(name, where or FOLDER)


def listing(where=None):
    """[(path, Saved or why it cannot be read, its line)] of the starters, in `STARTERS`' order; a file in the folder
    that is not one of them comes after, with no line. A starter missing from the folder is left out."""
    got = {os.path.normcase(p): (p, s) for p, s in FF.listing(where or FOLDER)}
    out = []
    for name, line in STARTERS:
        key = os.path.normcase(path_of(name, where))
        if key in got:
            out.append(got.pop(key) + (line,))
    return out + [v + ("",) for _k, v in sorted(got.items())]

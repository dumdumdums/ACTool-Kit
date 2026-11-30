"""Many NPCs at once from the one built in the NPC Builder: the old NPC Factory rebuilt.
No Qt. The builder's "Many" tab (panels/npcbuilder/many.py) edits a plain description,
`plan` turns it into the list of copies and their problems without writing anything,
and `write_all` writes the files the panel made from them, all or none.


**Every copy is the NPC the panel writes** (`core.npc.new_weenie` and
`core.npcaction.apply`, through the panel's own `make`), made again with another name,
WCID, class name, quest name and (ticked) face: no text of a written weenie is
rewritten. So no new ACE property or mechanic is used, and a quest's derived names -
a kill task's counter `<Quest>Kills`, its `@` branches, a hand-in's `<Quest>Brought` -
follow the copy's quest name as `core.npcaction.build` derives them from it.

* **Names**: one a line, blank lines dropped (`names_from`), or the NPC's own name
  numbered, "Guard 1" ... "Guard N" (`numbered`).
* **Class name**: `<WCID>-<NameInCamelCase>`, `core.weenie.identity.suggest_class_name`,
  as the Batch maker (`core.weenie.batch`) and the single save build it; a class name
  typed on the Who box is the single NPC's and is not used for copies (ACE's `weenie`
  table has a unique key on it).
* **Quest name**: the pattern with `{n}` the copy's number in the batch and `{name}`
  its name without spaces, cleaned as the Actions tab cleans a quest name
  (`core.npcaction.quest_name`). It starts from the NPC's own quest name with a number
  at its end replaced by `{n}`, or `{n}` added (`pattern_from`). A quest in lists (the
  wide format: read from an NPC, or given rows of its own) is renamed by
  `npcaction.renamed`: every name it writes or asks that begins with its first quest's
  name follows, with its row, so each copy's names are its own; one that writes a name
  not made from it (a stock counter of its own, a second quest of another name) is a
  problem, said in words - the copies would share it.
* **A new face each** (`faces`): copy k's face is the shuffle of the NPC's own by a
  `random.Random` seeded with the batch's seed and k, so the preview and the save
  agree and a copy's face does not change when another copy is added.
* **WCIDs** (`free_numbers`): the project's next free NPC numbers, as the single save
  takes them (`Projects.next_free`), passing by a number some file in the NPCs folder
  already starts with. Where the project has a free run long enough (found within the
  first `LOOK_AHEAD` free numbers past what is needed) the copies take it, one after
  another; else the lowest free numbers.
* **Problems** (`plan`), each one plain line, any of them keeping the batch from being
  saved: no project or folder, no name, a name twice, more than `LIMIT` (the old
  tool's), too few free numbers, a quest name empty or twice (a kill task's counter
  counts), a quest file already in the project's quests folder, a quest name Base ACE
  has. A quest file already there is a problem here where the single save leaves it
  alone: a copy would share another NPC's quest.
"""
import os
import random
from dataclasses import dataclass, field

from . import npcaction, projectfolders, safewrite
from .weenie.identity import filename_for, suggest_class_name, wcid_in_filename

LIMIT = 200                 # the old NPC Factory's: "settlement count must be 1-200"
LOOK_AHEAD = 200            # free numbers looked past the first N for a run of N
N_TOKEN, NAME_TOKEN = "{n}", "{name}"


class ManyError(Exception):
    """Why a batch was not saved, in words for the panel."""


def names_from(text):
    """One name a line, each stripped, blank lines dropped."""
    return [t.strip() for t in str(text or "").splitlines() if t.strip()]


def numbered(name, n):
    """The NPC's own name with each number after it: "Guard 1" ... "Guard n"."""
    name = str(name or "").strip()
    return [f"{name} {k}" for k in range(1, int(n) + 1)] if name else []


def pattern_from(quest):
    """The pattern a quest name starts as: a number at its end replaced by {n}, else
    {n} added ("RatHunt3" -> "RatHunt{n}", "RatHunt" -> "RatHunt{n}")."""
    quest = str(quest or "")
    stem = quest.rstrip("0123456789")
    return stem + N_TOKEN


def quest_for(pattern, n, name):
    """Copy n's quest name: {n} its number, {name} its name without spaces, then cleaned
    to one CamelCase word as the Actions tab cleans a quest name."""
    text = str(pattern or "").replace(N_TOKEN, str(n)).replace(NAME_TOKEN, str(name or "").replace(" ", ""))
    return npcaction.quest_name(text)


def faces(face, n, seed, shuffle=None):
    """n faces: the NPC's own for each (no shuffle), or `shuffle(face, rng)` with a
    random.Random seeded by the batch's seed and the copy's number."""
    if shuffle is None:
        return [face for _k in range(n)]
    return [shuffle(face, random.Random(f"{seed}:{k}")) for k in range(1, n + 1)]


def files_there(folder):
    """The WCIDs some file in `folder` starts with (a missing folder has none)."""
    try:
        names = os.listdir(folder) if folder else []
    except OSError:
        names = []
    return {w for w in (wcid_in_filename(f) for f in names) if w is not None}


def free_numbers(next_free, n, there=()):
    """(n numbers, one after another) - `next_free(taken)` the project's lowest free
    NPC number past `taken`, or None. Fewer than n when the project has fewer free.
    A run of n is taken where one ends within LOOK_AHEAD numbers past the first n;
    else the lowest n."""
    if n < 1:
        return [], True
    got, taken = [], set()
    while len(got) < n + LOOK_AHEAD:
        c = next_free(taken)
        if c is None or c in taken:
            break
        taken.add(c)
        if c in there:
            continue                  # a file is there under that number already
        got.append(c)
        if len(got) >= n and got[-n:] == list(range(got[-n], got[-n] + n)):
            return got[-n:], True
    return got[:n], False


@dataclass
class Copy:
    """One NPC of the batch: its number (from 1), WCID or None, name, class name,
    quest name ("" with no quest) and every quest row its Does writes."""
    n: int
    wcid: int
    name: str
    class_name: str
    quest: str = ""
    face: dict = None
    does: object = None           # core.npcaction.Action
    quests: list = field(default_factory=list)


@dataclass
class Plan:
    copies: list
    problems: list                # plain lines; any keeps the batch from being saved
    run: bool = True              # the WCIDs one after another

    @property
    def ok(self):
        return bool(self.copies) and not self.problems


def plan(names, wcids, run=True, does=None, pattern="", face=None, faces_=None, quests_dir=None,
         base_quests=(), where_why="", lookup_names=None):
    """The copies and their problems, nothing written. `names` the names in order;
    `wcids` the free numbers found (`free_numbers`); `does` the NPC's own description
    (core.npcaction.blank's shape) or None; `pattern` the quest name pattern; `faces_`
    each copy's face (`faces`), else `face` for all; `quests_dir` the project's quests
    folder; `base_quests` Base ACE's quest names, folded; `where_why` why there is no
    project or folder ("" when there is)."""
    import copy as _copy
    problems = []
    if where_why:
        problems.append(where_why)
    if not names:
        problems.append("No names yet: type one name per line, or tick \"Number them instead\" "
                        "(the NPC needs a name for that).")
    if len(names) > LIMIT:
        problems.append(f"{len(names)} NPCs is more than {LIMIT} at once: make them in smaller batches.")
    seen, twice = set(), []
    for nm in names:
        if nm.casefold() in seen and nm not in twice:
            twice.append(nm)
        seen.add(nm.casefold())
    for nm in twice:
        problems.append(f"The name \"{nm}\" is there twice: each NPC needs its own.")
    if not where_why and len(wcids) < len(names) <= LIMIT:
        problems.append(f"Too few free NPC numbers in the project: {len(wcids)} for {len(names)} NPCs. "
                        "Give it a larger range in the Project panel.")
    has_quest = bool(does is not None and npcaction.build(does, lookup_names).quests)
    copies, quest_seen, quest_twice = [], {}, []
    for k, nm in enumerate(names[:LIMIT], 1):
        wcid = wcids[k - 1] if k - 1 < len(wcids) else None
        c = Copy(n=k, wcid=wcid, name=nm, class_name=suggest_class_name("", wcid or 0, nm),
                 face=(faces_[k - 1] if faces_ else face))
        if does is not None:
            d = _copy.deepcopy(does)
            if has_quest:
                c.quest = quest_for(pattern, k, nm)
                if not d.get("wide"):
                    d["quest"]["name"] = c.quest
                else:                       # every name made from it follows (npcaction.renamed)
                    d, why = npcaction.renamed(d, c.quest, lookup_names)
                    if why and why not in problems:     # it writes a name of its own: copies would share it
                        problems.append(why)
                    d = d if d is not None else _copy.deepcopy(does)
            c.does = npcaction.build(d, lookup_names)
            c.quests = list(c.does.quests) if has_quest else []
        for q in c.quests:
            key = q.name.casefold()
            if key in quest_seen and q.name not in quest_twice:
                quest_twice.append(q.name)
            quest_seen.setdefault(key, k)
        copies.append(c)
    if has_quest:
        empty = [c.name for c in copies if not c.quest]
        if empty:
            problems.append(f"The quest name pattern gives {empty[0]} no quest name: put letters or {N_TOKEN} in it.")
        for q in quest_twice:
            problems.append(f"The quest name {q} comes out twice: put {N_TOKEN} or {NAME_TOKEN} in the pattern.")
        from .questevent import file_name
        for c in copies:
            for q in c.quests:
                if quests_dir and os.path.exists(os.path.join(quests_dir, file_name(q))):
                    problems.append(f"The quest file {file_name(q)} is already in the project's quests folder: "
                                    "change the pattern.")
                elif q.name.casefold() in base_quests:
                    problems.append(f"Base ACE already has a quest named {q.name}: change the pattern.")
    return Plan(copies=copies, problems=problems, run=run)


def wcid_words(p):
    """The WCIDs in words: the first and last, and whether they come one after another."""
    ws = [c.wcid for c in p.copies if c.wcid is not None]
    if not ws:
        return ""
    if len(ws) == 1:
        return f"WCID {ws[0]}."
    if p.run:
        return f"WCIDs {ws[0]} to {ws[-1]}, one after another."
    return (f"WCIDs {min(ws)} to {max(ws)}: the project has no free run of {len(ws)}, so they are its lowest "
            "free numbers.")


def jobs(p, make, npc_dir, quests_dir, write_weenie):
    """[(path, text)] for every NPC and quest file of a plan, made before anything is
    written: `make(copy)` the copy's Weenie, `write_weenie(w)` its text (which must
    read back the same, or ManyError). A file already there is a ManyError."""
    from .questevent import file_name, now, quest_sql
    import dataclasses
    out = []
    when = now()
    for c in p.copies:
        w = make(c)
        path = os.path.join(npc_dir, filename_for(c.wcid, c.name))
        out.append((path, write_weenie(w)))
        for q in c.quests:
            out.append((os.path.join(quests_dir, file_name(q)),
                        quest_sql(dataclasses.replace(q, last_modified=when))))
    for path, _t in out:
        if os.path.exists(path):
            raise ManyError(f"Not saved: {os.path.basename(path)} is already there, and nothing is written over.")
    seen = set()
    for path, _t in out:
        k = os.path.normcase(os.path.abspath(path))
        if k in seen:
            raise ManyError(f"Not saved: {os.path.basename(path)} would be written twice.")
        seen.add(k)
    return out


def _missing_above(folder):
    """The folders from `folder` up that are not there yet, outermost first."""
    out = []
    at = os.path.abspath(folder)
    while at and not os.path.isdir(at):
        out.append(at)
        up = os.path.dirname(at)
        if up == at:
            break
        at = up
    return list(reversed(out))


def write_all(files):
    """Write every (path, text), none over a file; if any write fails, take away every
    file this call wrote and every folder it made, and raise ManyError. Returns the
    paths written."""
    made, done = [], []
    try:
        for path, text in files:
            folder = os.path.dirname(path)
            for f in _missing_above(folder):
                if f not in made:
                    made.append(f)
            projectfolders.make_folder(folder)
            safewrite.write_text(path, text, newline="", exclusive=True)
            done.append(path)
    except OSError as err:
        undo(done, made)
        raise ManyError(f"Not saved: {os.path.basename(path)} could not be written ({err.strerror or err}); "
                        "nothing of this batch is left.") from err
    return done


def undo(paths, made=()):
    """Take written files away again, then the folders made for them (empty ones only)."""
    for path in paths:
        try:
            os.remove(path)
        except OSError:
            pass
    projectfolders.unmake(list(made))

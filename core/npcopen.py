"""An NPC that already exists, opened on the NPC Builder's Actions tab. No Qt.


**Reading** (`read_file`, `read_base`): the weenie is parsed with the toolkit's own
parser and read through `core.encounter.quests.described` - the very call the Quest
builder reads an NPC with, so the two places agree on what is in the format: the
whole NPC as `core.npcaction.describe` reads it, or a quest the Quest builder added
beside the NPC's own emotes (`Described.kept`, "its other emotes are kept"). The quest's
hours come from the project's quest files (`read_quest_rows`), or Base ACE's rows for
one of Base ACE's NPCs. Nothing is guessed: one not in the format is `Opened.ok`
False, its reasons in words.

**A quest a second NPC finishes** (`for_actions`): either NPC reads as not in the format here, its
line pointing at the Quest tab, so the Actions tab never saves one NPC of the pair alone.

**Saving** (`plan`): the NPC's new text is worked out here, never by the panel: the
old Does part taken off and the form's put on by `quests.put_action`, the call the
Quest builder's own save makes, so an NPC with other emotes kept is edited exactly as
the Quest builder edits it (the clashes refused and said, its own property values
kept). Every other set, row and line stays where it was; the toolkit's writer is
canonical, so a file that does not come back byte for byte when read and written
unchanged is said to be written whole in the toolkit's format, in the words the Quest
builder uses (`CANONICAL`). Two things are the Actions tab's own, not the Quest builder's:
a shop turned back into an NPC that talks or gives a quest is a Creature again (the
type `core.npc.new_weenie` writes: `npcaction.unapply` leaves the type, and a Vendor with
no shop properties is not what the tab means), and the shop's rows for sale are put
back where the old ones stood in the create list. A quest file is written only where
none of its name is in the project's quests folder ("already there, left as it is"),
as the Actions tab's Save writes them. The panel writes the files (`Plan.changes`), all
or none.
"""
import copy
import dataclasses
import os
from dataclasses import dataclass, field

from . import npcaction as D
from . import questevent as qe
from .weenie import sqlread
from .weenie.sqlwrite import WeenieWriter

NEW, CHANGE, SKIP = "new", "change", "skip"
CREATURE = 10                                   # WeenieType.Creature, as core.npc.new_weenie writes
CANONICAL = ("{label}'s file does not come back unchanged when read and written by the toolkit ({note}): it is "
             "rewritten in the toolkit's format.")


class OpenError(Exception):
    """A file that cannot be read as a weenie, in plain words."""


@dataclass
class Opened:
    """An NPC read for the Actions tab. `path` its file ("" for Base ACE's); `before` the
    file's text as read (its BOM off); `bom` whether it had one; `weenie` parsed;
    `read` the npcaction.Described the Quest builder's `described` gives; `note` why the
    file does not come back byte for byte ("" when it does); `base` True for one of
    Base ACE's (read-only); `rows` {folded name: Quest} its quest's hours were read
    from."""
    wcid: int
    name: str
    path: str = ""
    before: str = ""
    bom: bool = False
    weenie: object = None
    read: object = None
    note: str = ""
    base: bool = False
    rows: dict = field(default_factory=dict)

    @property
    def ok(self):
        return self.read is not None and self.read.does is not None

    @property
    def kept(self):
        return bool(self.ok and self.read.kept)

    @property
    def label(self):
        return f"{self.name} ({self.wcid})" if self.name else f"WCID {self.wcid}"

    def does(self):
        """A copy of the description read, every key `npcaction.blank` has."""
        out = D.blank()
        for part, vals in (copy.deepcopy(self.read.does) if self.ok else {}).items():
            if isinstance(vals, dict) and isinstance(out.get(part), dict):
                out[part].update(vals)
            else:
                out[part] = vals
        return out

    def why_not(self):
        """Why it is not in the builder's format, in one plain line."""
        reasons = " ".join(self.read.reasons) if self.read is not None and self.read.reasons else \
            "Its emotes are not ones the NPC tab writes."
        return f"{self.label} is not in the NPC tab's format: {reasons}"


def _asked_names(w):
    """Every name the NPC's actions or branches use, as written (for its quest rows)."""
    out = set()
    for es in w.emotes:
        if es.fields.get("quest"):
            out.add(str(es.fields["quest"]).split("@")[0])
        for a in es.actions:
            if a.get("message"):
                out.add(str(a["message"]).split("@")[0])
    return out


def _read(text, path, rows, names):
    from .encounter import quests as Q
    try:
        w = sqlread.parse(text.replace("\r\n", "\n"), path or None)
    except sqlread.SqlParseError as err:
        raise OpenError(f"It cannot be read as a weenie: {getattr(err, 'said', None) or err}") from err
    w.newline = sqlread.detect_newline(text)
    return w, Q.described(w, rows, names)


PAIRED = ("It {does} the quest {name} with a second NPC: Explorer \u25b8 Quests opens it in a Quest tab, which "
          "changes both NPCs together. Nothing of it is changed here.")


def for_actions(dsc):
    """What the Actions tab may edit of what `described` read: an NPC of a quest a second NPC finishes (the giver
    or the finisher, `core/npcaction.py`, "A second NPC") is shown as not in its format, its line pointing at the
    Quest tab, since a change to one NPC alone would part it from the other. Any other read as it is."""
    d = dsc.does if dsc is not None else None
    if d is None or d.get("mode") != D.QUEST or not (d.get("finishes") or int(d["quest"].get("finisher") or 0)):
        return dsc
    return D.Described(does=None, quest=dsc.quest, reasons=[PAIRED.format(
        does="finishes" if d.get("finishes") else "gives", name=d["quest"].get("name") or dsc.quest)])


def read_file(path, rows=None, names=None, lookups=None):
    """One of the project's NPCs, from its file: an Opened. `rows` {folded name: Quest}
    of the project's quest files. Raises OpenError, in words, for a file that does not
    read."""
    from .encounter import draft as DR
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        text = raw.decode("utf-8-sig")
    except OSError as err:
        raise OpenError(f"{path} cannot be read ({err.strerror or err}).") from err
    except UnicodeDecodeError as err:
        raise OpenError(f"{path} is not UTF-8 text ({err}).") from err
    w, dsc = _read(text, path, rows or {}, names)
    dsc = for_actions(dsc)                         # "A second NPC": either NPC of one is not edited here
    return Opened(wcid=w.class_id, name=w.name or "", path=path, before=text, bom=raw.startswith(b"\xef\xbb\xbf"),
                  weenie=w, read=dsc, note=DR.roundtrip_problem(path, raw, lookups), rows=dict(rows or {}))


def read_base(lib, wcid, names=None):
    """One of Base ACE's NPCs, from the library (read-only: copied, never opened to
    edit): an Opened, its quest's hours from Base ACE's own rows. Raises OpenError."""
    raw = lib.data("weenies", int(wcid)) if lib is not None else None
    if raw is None:
        raise OpenError(f"WCID {wcid} is not in Base ACE.")
    text = raw.decode("utf-8-sig")
    try:
        w = sqlread.parse(text.replace("\r\n", "\n"))
    except sqlread.SqlParseError as err:
        raise OpenError(f"It cannot be read as a weenie: {getattr(err, 'said', None) or err}") from err
    rows = {}
    for n in _asked_names(w):
        try:
            data = lib.data("quests", n)
            if data is not None:
                q = qe.read_quest(data.decode("utf-8-sig"))
                rows[q.name.casefold()] = q
        except (KeyError, UnicodeDecodeError, qe.RowError, Exception):      # noqa: BLE001 - a name it has no row for
            continue
    w2, dsc = _read(text, "", rows, names)
    dsc = for_actions(dsc)
    return Opened(wcid=w2.class_id, name=w2.name or "", before=text, weenie=w2, read=dsc, base=True, rows=rows)


@dataclass
class Change:
    """One file `plan` writes: `path`; `what` NEW, CHANGE or SKIP (a quest file already
    there, left as it is); `text` the whole new file ("" for SKIP); `said` in words."""
    path: str
    what: str = CHANGE
    text: str = ""
    said: str = ""


@dataclass
class Plan:
    """What "Save what it does" writes. `changes` the NPC's file first, then the quest
    files; `text` the NPC's new file; `warnings` in words (the file written whole in the
    toolkit's format, properties kept as the NPC has them); `refused` in words -
    non-empty, nothing is to be written; `same` True when the NPC's file would not
    change and no quest file is new; `said` what is written, in words."""
    changes: list = field(default_factory=list)
    text: str = ""
    warnings: list = field(default_factory=list)
    refused: list = field(default_factory=list)
    said: list = field(default_factory=list)
    weenie: object = None       # the NPC as `text` writes it (a saved NPC's tab puts it on its weenie)

    @property
    def same(self):
        return not self.refused and not any(c.what != SKIP for c in self.changes)


def plan(opened, does, quests_folder=None, lookups=None, names=None, when=None):
    """What saving description `does` (`npcaction.blank`'s shape) into the opened NPC
    writes (module docstring), pure: nothing is written and `opened` is not changed.
    `quests_folder` the project's, where new quest files go; `when` a datetime string
    for new quest rows' last_Modified (`questevent.now()` when not given)."""
    from .encounter import quests as Q
    out = Plan()
    if opened is None or not opened.ok:
        out.refused.append(opened.why_not() if opened is not None else "No NPC is open.")
        return out
    if opened.base:
        out.refused.append(f"{opened.label} is one of Base ACE's NPCs: it is read-only, and is copied, never "
                           f"written.")
        return out
    built = D.build(does, names)
    if built.blocked:
        out.refused += built.blocked
        return out
    if does.get("mode") == D.QUEST and not built.quests and not does.get("wide"):
        out.refused += built.missing or ["The quest is not complete yet."]
        return out
    if opened.kept and does.get("mode") != D.QUEST:
        out.refused.append(f"{opened.label} keeps other emotes beside its quest, so what it does stays a quest here: "
                           f"to take the quest off, use the Quest tab.")
        return out
    w = copy.deepcopy(opened.weenie)
    was = D.build(opened.read.does, names)
    creates = w.tables.get("weenie_properties_create_list", [])
    old_shop = next((i for i, r in enumerate(creates) if r.get("destination_Type") == D.SHOP_DEST), None)
    put = Q.put_action(w, was, opened.kept, does, built, False, None, opened.label)
    if put.refused:
        out.refused += put.refused
        return out
    out.warnings += put.warnings
    if was.wtype is not None and put.built.wtype is None and w.type == was.wtype:
        w.type = CREATURE
        out.said.append(f"No longer a shop: written as a Creature ({CREATURE}) again.")
    if old_shop is not None and put.built.create:
        rows_ = w.tables.get("weenie_properties_create_list", [])
        n = len(put.built.create)
        new_rows = rows_[-n:]
        del rows_[-n:]
        rows_[old_shop:old_shop] = new_rows                          # where the old rows for sale stood
    out.weenie = w
    text = WeenieWriter(lookups).write(w).replace("\n", w.newline or "\n")
    if opened.note:
        out.warnings.append(CANONICAL.format(label=opened.label, note=opened.note))
    out.text = text
    out.said += [t if t.endswith(".") else t + "." for t in put.built.said]
    if opened.kept:
        n = put.n0
        out.said.append(f"{Q.KEPT_LINE} ({n} set{'s' if n != 1 else ''}, the quest's written where its sets stood.)")
    if text != opened.before:
        out.changes.append(Change(opened.path, CHANGE, text, f"{opened.label}: what it does, in its own file"))
    stamp = when or qe.now()
    for row in built.quests:
        path = os.path.join(quests_folder, qe.file_name(row)) if quests_folder else None
        if path is None:
            out.warnings.append(f"The project has no quests folder: quest {row.name} is not written.")
            continue
        if os.path.exists(path):
            out.changes.append(Change(path, SKIP, "", f"Quest file {os.path.basename(path)} is already there: left "
                                                      f"as it is."))
            continue
        out.changes.append(Change(path, NEW, qe.quest_sql(dataclasses.replace(row, last_modified=stamp)),
                                  qe.said(row)))
    return out

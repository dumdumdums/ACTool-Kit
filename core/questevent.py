"""A quest row and an event row: read, checked and written as ACE writes them. No Qt.

Each is one row of one table, so each is a small form; this module
is what the form edits. The field names on screen are ACEForge's (MIT, (c) 2025
ACEForge Contributors; credited in the README), what each field does is read from ACE
(ACEmulator/ACE @ 212e05e):

**A quest** (`quest`: name, min_Delta, max_Solves, message). A quest row is what a
`Stamp`/`Inq`/`Update` quest emote looks up by name. `min_Delta` is the seconds that
must pass after a solve before the next: the next solve is allowed at the last solve's
time plus it (`QuestManager.cs:346-355`), scaled by the server's `quest_mindelta_rate`
where that is set (`:320-353`). `max_Solves` is how many solves there may ever be, -1
for no limit (`:281-290, 346`). `message` is a note for whoever reads the table; the
kill-task messages take the quest's numbers, not this text (`:563-624`). A quest emote
that names no row is never solvable again once stamped: `GetNextSolveTime` answers
`TimeSpan.MaxValue` for a quest with no row (`QuestManager.cs:334-340`), so `CanSolve` is
false, InqQuest takes QuestSuccess after the first stamp, and the quest cannot be done
again; the pick-up's `OnQuest` is the same (`EmoteManager.cs:2021-2040`).

**An event** (`event`: name, start_Time, end_Time, state). `state` is ACE's
GameEventState - Enabled 1, Disabled 2, Off 3, On 4 (`GameEventState.cs:3-10`). **Off**
is an event that is not running and can be started; **On** is running; **Disabled** can
never be started or stopped (`EventManager.cs:52-53, 81-82`); Enabled is started and
stopped like Off (`:55-57, 84-86`). ACEForge's own label reads "State (2=On, 3=Off)":
2 is Disabled in ACE, so the form offers the states by name. A start or end time is
seconds since 1970 (UTC), -1 for none; with either set and the event not Disabled, the
server turns it On once the start has passed and Off once the end has (`:112-125`).

**Written as ACE's writers write them** (`QuestSQLWriter.cs`, `EventSQLWriter.cs`): the
DELETE of the name, an empty line, the INSERT; an event's times carry ACE's date
comment when set, its state the `/* GameEventState.Off */` comment. A file is named
for the row, `<name>.sql` (`file_name`).

**Names.** One word: no spaces, the toolkit's rule for every server string
(`projectsql.camel_note`). A quest's name may hold an underscore, and an event's. Which release a server runs is not confirmed.
The file's name turns an underscore into a space, so no two names share a file (a
space is refused, so "A_B" and "A B" cannot both exist).
"""
import datetime
import re
from dataclasses import dataclass

from . import projectsql
from .enums._generated import ENUMS

OFF = ENUMS["GameEventState"]["Off"]
ON = ENUMS["GameEventState"]["On"]
ENABLED = ENUMS["GameEventState"]["Enabled"]
DISABLED = ENUMS["GameEventState"]["Disabled"]
# the states the form offers, in the order they are reached for, each in words
STATES = (
    (OFF, "Off - not running; a StartEvent emote or /event start turns it on"),
    (ON, "On - running from the moment it is imported"),
    (ENABLED, "Enabled - started and stopped as Off is"),
    (DISABLED, "Disabled - can never be started or stopped"),
)
# ACEForge's "Cooldown Quick-Fill": (label, seconds)
QUICK_FILL = (("No cooldown", 0), ("1 hour", 3600), ("20 hours", 72000), ("24 hours", 86400),
              ("48 hours", 172800), ("7 days", 604800), ("30 days", 2592000))
QUEST, EVENT = "quest", "event"


class RowError(ValueError):
    """Why a text is not a quest (or event) file, in words."""


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sql_string(text):
    """A text as ACE's GetSQLString writes it: quoted, a quote doubled."""
    return "'" + str(text).replace("'", "''") + "'"


def _unquote(text):
    t = text.strip()
    if t.upper() == "NULL":
        return ""
    if len(t) >= 2 and t[0] == "'" and t[-1] == "'":
        return re.sub(r"''|\\(.)", lambda m: m.group(1) or "'", t[1:-1])
    return t


@dataclass
class Quest:
    name: str = "NewQuest"
    min_delta: int = 0
    max_solves: int = 1
    message: str = ""
    last_modified: str = ""

    kind = QUEST


@dataclass
class Event:
    name: str = "NewEvent"
    start: int = -1
    end: int = -1
    state: int = OFF
    last_modified: str = ""

    kind = EVENT


def quest_sql(q):
    """A quest file as ACE's QuestSQLWriter writes it."""
    name = sql_string(q.name)
    return (f"DELETE FROM `quest` WHERE `name` = {name};\n\n"
            "INSERT INTO `quest` (`name`, `min_Delta`, `max_Solves`, `message`, `last_Modified`)\n"
            f"VALUES ({name}, {int(q.min_delta)}, {int(q.max_solves)}, {sql_string(q.message)}, "
            f"'{q.last_modified or now()}');\n")


def _when(seconds):
    """A start or end time as EventSQLWriter writes it: -1 bare, else with ACE's date
    comment (invariant culture: MM/dd/yyyy HH:mm:ss, UTC)."""
    seconds = int(seconds)
    if seconds == -1:
        return "-1"
    try:
        d = datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc)
    except (OverflowError, OSError, ValueError):
        return str(seconds)
    return f"{seconds} /* {d:%m/%d/%Y %H:%M:%S} */"


def event_sql(e):
    """An event file as ACE's EventSQLWriter writes it."""
    name = sql_string(e.name)
    return (f"DELETE FROM `event` WHERE `name` = {name};\n\n"
            "INSERT INTO `event` (`name`, `start_Time`, `end_Time`, `state`, `last_Modified`)\n"
            f"VALUES ({name}, {_when(e.start)}, {_when(e.end)}, "
            f"{int(e.state)} /* GameEventState.{projectsql.state_name(int(e.state))} */, "
            f"'{e.last_modified or now()}');\n")


def sql_of(row):
    return quest_sql(row) if row.kind == QUEST else event_sql(row)


_NOTE = r"(?:\s*/\*.*?\*/)*\s*"                       # ACE's comments, between values only
_VALUE = re.compile(_NOTE + r"('(?:[^']|'')*'|[^,()'/]+)" + _NOTE, re.S)


def _row(text, table, columns):
    """{column: its text} of the first row inserted into `table`."""
    m = re.search(r"INSERT\s+INTO\s+`?" + table + r"`?\s*\(([^)]*)\)\s*VALUES\s*\(", text, re.I)
    if m is None:
        raise RowError(f"it inserts no row into `{table}`")
    names = [c.strip().strip("`") for c in m.group(1).split(",")]
    body = text[m.end():]
    values = []
    at = 0
    for _ in names:
        v = _VALUE.match(body, at)
        if v is None:
            raise RowError(f"its `{table}` row could not be read")
        values.append(v.group(1).strip())
        at = v.end()
        if at < len(body) and body[at] == ",":
            at += 1
    got = dict(zip(names, values))
    missing = [c for c in columns if c not in got]
    if missing:
        raise RowError(f"its `{table}` row has no {', '.join(missing)}")
    return got


def _int(text, column):
    try:
        return int(text.strip(), 0)
    except ValueError:
        raise RowError(f"{column} is not a whole number: {text.strip()}") from None


def read_quest(text):
    """The Quest a file's text holds. RowError says why it is not one."""
    got = _row(text, "quest", ("name", "min_Delta", "max_Solves"))
    return Quest(_unquote(got["name"]), _int(got["min_Delta"], "min_Delta"),
                 _int(got["max_Solves"], "max_Solves"), _unquote(got.get("message", "")),
                 _unquote(got.get("last_Modified", "")))


def read_event(text):
    """The Event a file's text holds. RowError says why it is not one."""
    got = _row(text, "event", ("name", "start_Time", "end_Time", "state"))
    return Event(_unquote(got["name"]), _int(got["start_Time"], "start_Time"),
                 _int(got["end_Time"], "end_Time"), _int(got["state"], "state"),
                 _unquote(got.get("last_Modified", "")))


def read(text, kind):
    return read_quest(text) if kind == QUEST else read_event(text)


NAME_LONGEST = 255            # `quest.name` and `event.name` are varchar(255)
DEVICES = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def is_device_name(file):
    """Whether a file name is one Windows keeps for a device: CON, PRN, AUX, NUL, COM1-9,
    LPT1-9, in any case, with or without an extension (`CON.sql` is the device too)."""
    return file.split(".")[0].rstrip(" ").upper() in DEVICES


def file_name(row):
    """`<name>.sql`, as ACE's writers name a quest or event file; an underscore
    (a quest's or an event's) is a space in the file's name, which never has one. A
    space in a name is refused, so two names never make one file name."""
    return f"{row.name.replace('_', ' ')}.sql"


def problems(row):
    """What is wrong with the row, each a sentence; [] when nothing is. The first
    kind (a name that cannot be) stops a save; the panel shows them all."""
    out = []
    name = row.name
    if not name.strip():
        out.append("It has no name.")
    else:
        bad = projectsql.camel_note(name)
        if bad:
            out.append(f"The name has {bad}: a {row.kind} name is one word (CamelCase).")
        if re.search(r"[\\/:*?\"<>|']", name):
            out.append("The name has a character a file name or the SQL cannot take.")
        if len(name) > NAME_LONGEST:
            out.append(f"The name is longer than {NAME_LONGEST} characters: the table's name column "
                       f"is varchar({NAME_LONGEST}).")
        if is_device_name(file_name(row)):
            out.append("The name has a file name Windows keeps for a device (CON, PRN, AUX, NUL, COM1-9, "
                       "LPT1-9): the file could not be saved.")
    if row.kind == QUEST:
        note = projectsql.account_note(name)
        if note:
            out.append(f"The name {note}.")
        if "\\" in (row.message or ""):
            out.append("The message has a backslash (\\), which is lost when the file is read again: take it out.")
        if row.min_delta < 0:
            out.append("The cooldown is below 0: min_Delta is an unsigned column, so a negative number "
                       "cannot be saved.")
        if row.max_solves == 0:
            out.append("Max Solves is 0: the quest can never be solved (-1 is unlimited).")
        elif row.max_solves < -1:
            out.append("Max Solves is below -1: any negative number is unlimited; write -1.")
    else:
        if row.state not in (OFF, ON, ENABLED, DISABLED):
            out.append(f"State {row.state} is not a GameEventState (1 Enabled, 2 Disabled, 3 Off, 4 On).")
        if row.state == DISABLED:
            out.append("A Disabled event can never be started or stopped: use Off for one that waits.")
        if row.start != -1 and row.end != -1 and row.end <= row.start:
            out.append("The end time is not after the start time: the event would never run.")
        if row.start < -1 or row.end < -1:
            out.append("A time below -1 is not a date: -1 means none.")
    return out


def blocking(row):
    """The problems that stop a save: a name the file or the SQL cannot carry."""
    return [p for p in problems(row) if p.startswith(
        ("It has no name", "The name has", "The name is longer", "The cooldown is below 0", "The message has a backslash"))]


def said(row):
    """The row in a sentence, for under the form."""
    if row.kind == QUEST:
        wait = ("no wait between solves" if row.min_delta <= 0
                else f"{projectsql.span_text(row.min_delta)} between solves")
        solves = ("no limit on solves" if row.max_solves < 0
                  else f"can be solved {projectsql.solves_text(row.max_solves)}")
        return f"Quest {row.name}: {wait}; {solves}."
    times = []
    if row.start != -1:
        times.append(f"turned on after {projectsql.utc_text(row.start)}")
    if row.end != -1:
        times.append(f"turned off after {projectsql.utc_text(row.end)}")
    return (f"Event {row.name}: {projectsql.state_name(row.state)}"
            + ("; " + ", ".join(times) if times else "; no start or end time") + ".")

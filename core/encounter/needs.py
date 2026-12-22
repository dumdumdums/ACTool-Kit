"""What a building block or a generator still needs before it can be written:
the flags beside its box on the Complex Encounter page.

So a step of "+ Add"
whose answers leave out something its template cannot work without is still
made - nothing he made is refused or lost - and the block is flagged:

* **What each template needs** (`NEEDS`) was read from the template's own code
  (`templates.py`: each name below is one it refuses empty, or, for a deaths
  counter, the creatures it counts) and from ACE: a LocalSignal with no name
  is not sent at all (`Entity/Landblock.cs:985-987`, fork `aadedb3`), an event
  generator follows only the event named (`WorldObject_Generators.cs:343-359`),
  and a deaths counter counts only the creatures given a death signal
  (`templates.wait_for_deaths`). Only emptiness is judged, never a name he typed.
* **A stand-in while it is missing.** A missing name is made a word of its own,
  `Needs<n><Field>` ("Needs3DoneSignal"), which the template's checks accept, so
  the block is built whole around it (`stand_ins`). A missing list - the bands of
  "Starts an event by player count", the weenies "One of several" picks from - is
  a stand-in word too, and the template then builds that part not at all
  (`is_token`). The block's record on the draft (`Draft.made_by`) keeps which
  fields stand in for what (`needs`) and where the block was added (`at`).
* **Flagged** (`flags`) is a weenie the draft made (never one of the folder's,
  or one written already) whose record still has a stand-in found in the draft
  - in a weenie, an event file or a record's answers: renamed away in "New from
  a saved encounter…" it is no longer missing - or that is a deaths counter
  counting nothing. One flag a block, on the first of its weenies the tree shows.
* **Filling it in** (`fill`, one undo step): the answers are tried on the
  template first (its own checks, the draft put back after), then every stand-in
  word is replaced in the draft's weenies, event files and records, and a list's
  part is built (`templates.band_sets`, `templates.pick_rows`). The creatures a
  counter counts are ticked on the canvas as "+ Add" ticks them.
* **Not written while flagged** (`blocked`): "Write the files…" lists the
  flagged blocks first and writes nothing (the rest of the
  draft may name them - a row that spawns a block not written would spawn
  nothing - and a draft once written is gone, so nothing he made is lost).
"""
import copy
import re

from ..weenie.identity import camel
from . import templates as tm

TOKEN = re.compile(r"Needs\d+[A-Z][A-Za-z]*")
COUNTS = "children"             # a deaths counter's creatures: no stand-in, its emotes say (`counts_nothing`)

# template key -> [(field, the words a flag says for it)]: what the template cannot work without
NEEDS = {
    "event": [("event", "the event it runs with")],
    "signal": [("signal", "the signal that starts it")],
    "reward": [("signal", "the signal it appears on")],
    "arrival": [("signal", "the signal it sends to start"), ("off_signal", "the signal that arms it again")],
    "pick_one": [("choices", "the weenies it picks from")],
    "waves": [("start_signal", "the signal that starts it"), ("finished_signal", "the signal it sends at the end")],
    "count_deaths": [("done_signal", "the signal it sends"), (COUNTS, "the creatures it counts")],
    "player": [("gone_signal", "the signal it sends when nobody is left")],
    "count_players": [("mark", "the mark put on each player"), ("plus_signal", "the signal it sends")],
    "count_starts": [("plus_signal", "the signal it counts"), ("bands", "the player counts and their events")],
    "stopgap": [("event", "its own event")],
    "aoe": [("pattern", "the pattern it starts or stops"), ("signal", "the signal it waits for")],
    "booter": [("stamp", "the stamp that lets a player stay")],
}
# built not at all while missing: a list, or a pattern (its signals are worked out from it, never typed)
LISTS = {("count_starts", "bands"), ("pick_one", "choices"), ("aoe", "pattern")}
FLAG_WORDS = "Needs: "
FORM_WORDS = "Fill in what it still needs. The boxes it made use the names given from now on."
WRITE_HELD = "Nothing was written: these still need something."
WRITE_HOW = "Click the flag under each box to fill it in, then \"Write the files…\" again."


def is_token(value):
    """Whether a value is a stand-in for an answer not given."""
    return isinstance(value, str) and TOKEN.fullmatch(value.strip()) is not None


def _empty(value):
    return value is None or (isinstance(value, str) and not value.strip()) or \
        (isinstance(value, (list, tuple)) and not value)


def missing(key, values):
    """The fields of template `key` that `values` leaves empty (`NEEDS`); a counter's
    creatures are asked on the canvas, so only an empty tick ([]) counts."""
    out = []
    for field, _words in NEEDS.get(key, ()):
        if field == COUNTS:
            if field in values and values[field] is not None and not values[field]:
                out.append(field)
        elif _empty(values.get(field)):
            out.append(field)
    return out


def _numbers(d):
    """Every stand-in number the draft has used."""
    out = set()
    for rec in d.made_by.values():
        for tok in (rec.get("needs") or {}).values():
            m = re.match(r"Needs(\d+)", str(tok))
            if m:
                out.add(int(m.group(1)))
    return out


def stand_ins(d, key, values):
    """(values with a stand-in for each missing field, {field: stand-in}). A counter
    with no creature ticked is made counting nothing (`templates.count_deaths`)."""
    values = dict(values)
    need = {}
    n = max(_numbers(d), default=0)
    for field in missing(key, values):
        if field == COUNTS:
            values[field] = None
            continue
        n += 1
        need[field] = f"Needs{n}{camel(field.replace('_', ' '))}"
        values[field] = need[field]
    return values, need


def record(d, made, at, need):
    """Note on each record of a block just made (`templates.call`) what stands in and where it was added."""
    for w in made:
        rec = d.made_by.get(w)
        if rec is not None and need:
            rec["needs"] = dict(need)
            rec["at"] = at


# ---- what is flagged --------------------------------------------------------------

def _strings(d):
    """Every word the draft holds where a stand-in can be: its weenies' emotes and text
    properties, its event files and the records' answers."""
    out = []
    for w in d.weenies.values():
        for es in w.emotes:
            out += [v for v in es.fields.values() if isinstance(v, str)]
            for a in es.actions:
                out += [v for v in a.values() if isinstance(v, str)]
        for rows in w.tables.values():
            for r in rows:
                out += [v for v in r.values() if isinstance(v, str)]
    out += [e.name for e in d.events.values()]
    for rec in d.made_by.values():
        out += [v for v in _flat(rec.get("values"))]
    return out


def _flat(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _flat(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _flat(x)


class Flag:
    """One flagged block: the weenie it is drawn on, its template, the fields still
    missing ([(field, words)]) and the WCIDs of the block."""

    def __init__(self, wcid, template, fields, members):
        self.wcid, self.template, self.fields, self.members = wcid, template, fields, members

    @property
    def words(self):
        return FLAG_WORDS + ", ".join(w for _f, w in self.fields)

    @property
    def strings(self):
        return [f for f, _w in self.fields if f != COUNTS]


def _missing_now(d, rec, text):
    need = rec.get("needs") or {}
    out = []
    for field, words in NEEDS.get(rec.get("template"), ()):
        tok = need.get(field)
        if tok and ((rec.get("template"), field) in LISTS or any(tok in s for s in text)):
            out.append((field, words))
    return out


def flags(d):
    """{group: Flag} of the draft's blocks that still need something (module
    docstring): only weenies the draft made, never one of the folder's."""
    if d is None:
        return {}
    text = None
    groups = {}
    for w in sorted(d.new):
        rec = d.made_by.get(w)
        if not rec or rec.get("template") not in NEEDS:
            continue
        g = rec.get("group", w)
        groups.setdefault(g, []).append((w, rec))
    out = {}
    for g, members in groups.items():
        fields = []
        for w, rec in members:
            if rec.get("needs"):
                if text is None:
                    text = _strings(d)
                fields = _missing_now(d, rec, text)
                break
        for w, rec in members:
            if rec.get("template") == "count_deaths" and tm.counts_nothing(d, w):
                fields = [f for f in fields if f[0] != COUNTS] + [(COUNTS, dict(NEEDS["count_deaths"])[COUNTS])]
                break
        if fields:
            wcids = [w for w, _r in members]
            made = {r.get("weenie_Class_Id") for w in wcids for r in d.weenies[w].rows("weenie_properties_generator")}
            top = next((w for w in wcids if w not in made), wcids[0])      # named by the one the others hang under
            out[g] = Flag(top, members[0][1].get("template"), fields, wcids)
    return out


def by_wcid(d):
    """{WCID: Flag} for every weenie of a flagged block: the page draws one flag a
    block, on the first of them the tree shows."""
    out = {}
    for f in flags(d).values():
        for w in f.members:
            out[w] = f
    return out


def findings(d):
    """A row on the Problems page for each flagged block (its creatures to count aside:
    `links.idle_findings` says that). An error: it is not written until filled in."""
    from . import wiring
    out = []
    for f in flags(d).values():
        words = [w for k, w in f.fields if k != COUNTS]
        if not words:
            continue
        out.append(wiring.Finding(
            wiring.ERROR, wiring.NEEDS_FILLING,
            f"{d.label(f.wcid)} still needs {', '.join(words)}: nothing is written until it is given. On the Scripted "
            f"fight tab, click the flag under its box.", list(f.members), [], "the encounter builder's own record"))
    return out


def blocked(d):
    """Sentences for "Write the files…": each flagged block and what it needs; [] when none."""
    return [f"{d.label(f.wcid)}: {f.words[len(FLAG_WORDS):]}." for f in flags(d).values()]


# ---- filling it in ----------------------------------------------------------------

def params(d, wcid):
    """The template's own questions for what this block still needs (its strings and
    lists; the creatures a counter counts are ticked on the canvas)."""
    f = by_wcid(d).get(wcid)
    if f is None:
        return []
    t = tm.BY_KEY[f.template]
    keys = f.strings
    return [p for p in t.params if p.key in keys]


def _values(d, f, answers):
    rec = d.made_by[f.wcid]
    v = copy.deepcopy(rec.get("values") or {})
    for k, a in answers.items():
        if not _empty(a):
            v[k] = a
    return rec, v


def check(d, wcid, answers):
    """Try the answers on the block's template (its own checks), the draft put back
    after. Raises ValueError with its words; returns (sentence, tooltip) for the form."""
    f = by_wcid(d).get(wcid)
    if f is None:
        raise ValueError("Nothing is missing here any more.")
    given = {k: a for k, a in answers.items() if not _empty(a)}
    if not given:
        raise ValueError("Fill in at least one: " + ", ".join(w for k, w in f.fields if k in answers) + ".")
    for k, a in given.items():
        if is_token(a):
            raise ValueError(f"\"{a}\" is the stand-in itself: give the name it stands for.")
    rec, v = _values(d, f, given)
    if f.template == "count_deaths":
        v["children"] = None
    before = d._state()
    try:
        tm.BY_KEY[f.template].fn(d, rec.get("at"), **{k: x for k, x in v.items() if k not in ("host", "stock_pick")})
    except ValueError:
        raise
    except Exception:              # noqa: BLE001 - the place it was added has gone: its own checks are enough
        pass
    finally:
        d._restore(before)
    left = [w for k, w in f.fields if k not in given]
    return ("OK fills it in." + (f" Still to give: {', '.join(left)}." if left else ""),
            "Each name is put in place of its stand-in wherever the block uses it.")


def fill(d, wcid, answers):
    """Fill in what the block of `wcid` needs (inside `Draft.apply`): checked as `check`
    does, then each stand-in replaced and a list's part built. Returns sentences."""
    check(d, wcid, answers)
    f = by_wcid(d)[wcid]
    rec, v = _values(d, f, answers)
    need = dict(rec.get("needs") or {})
    said = []
    for field, ans in answers.items():
        tok = need.get(field)
        if tok is None or _empty(ans):
            continue
        ans = ans.strip() if isinstance(ans, str) else ans
        if (f.template, field) not in LISTS:
            said += _replace(d, tok, ans)
        said.append(f"{d.label(f.wcid)}: {dict(NEEDS[f.template])[field]} is now \"{ans}\".")
        need.pop(field)
        for w in f.members:
            r = d.made_by.get(w)
            if r is not None:
                r.setdefault("values", {})[field] = ans
    # the stand-ins left, as they now read in the records
    for w in f.members:
        r = d.made_by.get(w)
        if r is not None:
            if need:
                r["needs"] = dict(need)
            else:
                r.pop("needs", None)
    for field in [k for k in answers if (f.template, k) in LISTS and k not in need and not _empty(answers[k])]:
        said += _build_list(d, f, d.made_by[f.wcid].get("values") or {})
    return said


def _replace(d, tok, ans):
    """Put `ans` for the stand-in `tok` wherever the draft holds it."""
    def swap(v):
        return v.replace(tok, ans) if isinstance(v, str) and tok in v else v
    for w in d.weenies.values():
        for es in w.emotes:
            for k, v in list(es.fields.items()):
                es.fields[k] = swap(v)
            for a in es.actions:
                for k, v in list(a.items()):
                    a[k] = swap(v)
        for rows in w.tables.values():
            for r in rows:
                for k, v in list(r.items()):
                    r[k] = swap(v)
    said = []
    for key, ef in list(d.events.items()):
        if tok not in ef.name:
            continue
        new = ef.name.replace(tok, ans)
        del d.events[key]
        have = d.event_defined(new)
        if have:
            said.append(f"The event \"{new}\" already has a file ({have}): none is written.")
        else:
            d.add_event(new, ef.state)
    for rec in d.made_by.values():
        if rec.get("values"):
            rec["values"] = _deep_swap(rec["values"], tok, ans)
    return said


def _deep_swap(v, tok, ans):
    if isinstance(v, str):
        return v.replace(tok, ans)
    if isinstance(v, dict):
        return {k: _deep_swap(x, tok, ans) for k, x in v.items()}
    if isinstance(v, list):
        return [_deep_swap(x, tok, ans) for x in v]
    return v


def _build_list(d, f, v):
    """The part of a block a list makes, built now that the list is given."""
    w = d.weenie(f.wcid)
    if f.template == "count_starts":
        plus, rows, shared, stopped, reset = tm.starts_values(v.get("plus_signal"), v.get("bands"),
                                                               v.get("shared_event", ""), v.get("reset_signal", ""),
                                                               v.get("stops", ""))
        return tm.band_sets(d, w, v.get("name") or d.name_of(f.wcid), plus, rows, shared, stopped, reset,
                            v.get("event_files", True), v.get("radius", tm.COUNT_HEARS))
    if f.template == "pick_one":
        picks = tm.choices_of(d, v.get("choices"))
        return tm.pick_rows(d, w, picks, float(v.get("regen", 60.0)))
    if f.template == "aoe":
        start = v.get("action", tm.AOE_START) == tm.AOE_START
        pat, send = tm._aoe_set(d, w, start, v.get("pattern"), v.get("signal"))
        return [f"{d.label(f.wcid)}: on hearing \"{v.get('signal')}\" it sends \"{send}\", which "
                f"{'starts' if start else 'stops'} the pattern {pat.name}."]
    return []

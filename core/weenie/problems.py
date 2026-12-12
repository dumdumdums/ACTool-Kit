"""A weenie's problems for the bottom dock's Problems (step 2 of the window's rebuild, piece 2).

Nothing here is a new rule. It gathers what the toolkit already says about one weenie,
each where it is said today, into `core.problems.Problem`s, worst first:

- every property row through the checks a typed cell gets (`core/propcheck.py`:
  `check_type` with the rows before it, so a second row of one type is said, and
  `check_value`): a refusal is an error, a warning a warning. The Weenie panel says these
  as a value is typed; here they are said of what the weenie holds, whoever wrote it;
- the generator rules (`core/weenie/genrules.py`, `check`), as the Generator tab lists them;
- the emote rules (`core/weenie/emoterules.py`, `check`), as the Emotes tab lists them;
- what the parser found that ACE's schema does not allow (`Weenie.warnings`,
  `core/weenie/sqlread.py`), which the panel says on its status line as the weenie opens.

Each problem's `where` is for the weenie tab alone (`panels/weenie/weenietab.py`,
`go_to_problem`): ("table", table, row) for a property, the row its index in the table;
("generator", row) and ("emotes", set); a schema warning goes nowhere (its line is the file's as opened,
which the SQL tab does not show).
"""
from .. import propcheck
from ..problems import ERROR, NOTE, WARNING, Problem, in_order
from . import emoterules, genrules

LEVEL = {genrules.ERROR: ERROR, genrules.WARNING: WARNING, genrules.NOTE: NOTE}


def _properties(weenie):
    out = []
    for table, words in propcheck.WORDS.items():
        seen = []
        for i, r in enumerate(weenie.rows(table)):
            ty, value = r.get("type"), r.get("value")
            place = f"{words}: {propcheck.prop_name(table, ty)}"
            where = ("table", table, i)
            _t, refused, warned = propcheck.check_type(table, str(ty), seen)
            seen.append(ty)
            if refused:
                out.append(Problem(ERROR, refused, place, where))
                continue
            if warned:
                out.append(Problem(WARNING, warned, place, where))
            if table == "weenie_properties_bool":
                text = "True" if value else "False"
            else:
                text = "" if value is None else str(value)
            _v, refused, warned = propcheck.check_value(table, ty, text)
            if refused or warned:
                out.append(Problem(ERROR if refused else WARNING, refused or warned, place, where))
    return out


def _findings(found, words, kind):
    return [Problem(LEVEL.get(f.level, NOTE), f.text,
                    words if f.row is None else f"{words}, {'row' if kind == 'generator' else 'set'} {f.row + 1}",
                    (kind, f.row), f.source)
            for f in found]


def of_weenie(weenie):
    """Everything the toolkit says about this weenie, worst first; [] for none."""
    if weenie is None:
        return []
    out = _properties(weenie)
    out += _findings(genrules.check(weenie), "Generator", "generator")
    out += _findings(emoterules.check(weenie), "Emotes", "emotes")
    from ..projects import alias_warning          # not at import: core.projects reads core.weenie.index
    alias = alias_warning(weenie.class_id) if getattr(weenie, "class_id", None) else ""
    if alias:
        out.append(Problem(WARNING, alias, f"WCID {weenie.class_id}"))
    for w in getattr(weenie, "warnings", None) or ():
        out.append(Problem(WARNING, w.detail, f"The file as opened, line {w.line}" if w.line else "The file as opened"))
    return in_order(out)

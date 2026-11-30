"""Spells: what they are called, and what a spell book's number means.

A spell book row is `spell, probability`, and the probability is not a probability.
ACE reads it like this (Monster_Magic.cs, TryRollSpell):

    var probability = spell.Value > 2.0f ? spell.Value - 2.0f : spell.Value / 100.0f;
    var rng = ThreadSafeRandom.Next(0.0f, 1.0f);
    if (rng < probability) { cast it; stop looking; }

So 2.05 is a 5% chance, 3.0 is certain, and a bare 2.0 - by far the most common
value in retail data - is 2%, not 200% and not "always". Everything below converts
between that stored number and a plain percentage, so the grid can offer 0-100 and
still write the number ACE wants.

Two things worth knowing beyond the conversion:
  - the roll is per spell, in spell-book order, and the first spell to pass is the
    one cast. Earlier rows therefore shadow later ones; the chances are not shares
    of a whole and do not need to add up to 100.
  - only creatures roll it. An item's spell book is read for its ids alone
    (Creature_Equipment.cs), so the number is ignored on wieldable items.

Names come from two places. The SpellId enum covers every spell id the client
knows; the corpus index covers the ones ACE's own data names, in the form a player
would read ("Flame Bolt I"). Both are offered, because the enum name is what a
script would say and the display name is what the spell is called.
"""
import re

from ..enums._generated import ENUMS

_LEVEL = re.compile(r"^(.*?)(\d+)$")

# ACE's threshold and base, named rather than repeated
BASE = 2.0


def chance(value):
    """ACE's own rule, as a fraction: what are the odds this row is cast."""
    try:
        v = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return v - BASE if v > BASE else v / 100.0


def percent(value):
    """The same, as 0-100. Can exceed 100: a stored 3.5 is a certainty."""
    return chance(value) * 100.0


def to_value(pct):
    """The number to store for a percentage.

    0 stores 0, which never fires. Anything above that stores 2 + pct/100, which is
    how retail writes it. The rounding is there so that typing 5 gives 2.05 rather
    than 2.0499999999999998.
    """
    try:
        p = float(pct)
    except (TypeError, ValueError):
        return None
    if p <= 0:
        return 0.0
    return round(BASE + p / 100.0, 10)


def show_percent(value):
    """The percentage as text for a cell: "5", "0.5", "" for nothing stored."""
    if value is None:
        return ""
    p = percent(value)
    if abs(p - round(p)) < 1e-9:
        return str(int(round(p)))
    return f"{p:g}"


def effective(values):
    """What each row's chance actually comes to, in order.

    The roll is per spell and the first to pass is cast, so a row only gets its
    turn if every row above it has already missed. Six spells all set to 2.05 are
    not six 5% chances but 5, 4.75, 4.51, 4.29, 4.07, 3.87 - which is what
    WeenieFab shows, and why the numbers in a spell book cannot be read straight
    off the column.
    """
    out, left = [], 1.0
    for v in values:
        c = max(0.0, chance(v))
        out.append(left * c)
        left *= 1.0 - c
    return out


def cast_anything(values):
    """The chance any spell at all is cast, ACE's Probability.GetProbabilityAny.

        GetProbabilityNone: probability *= 1 - chance, for every chance
        GetProbabilityAny:  1 - that

    Which is the same as the effective chances added up.
    """
    none = 1.0
    for v in values:
        none *= 1.0 - max(0.0, chance(v))
    return 1.0 - none


def lead_in(values, index):
    """How much of the roll is left by the time row `index` gets its turn.

    1.0 for the first row, and every row above it multiplies what is left by its
    own chance of missing. A row's real chance is its own chance times this.
    """
    left = 1.0
    for v in values[:index]:
        left *= 1.0 - max(0.0, chance(v))
    return left


def for_effective(values, index, pct):
    """The value to store so row `index` really fires `pct` of the time.

    Typing 5% into the fourth row of a book is not asking for 2.05: three rows get
    to roll first, so the row has to be set higher to come out at 5%. Returns
    (value, note) - the note is set when the answer had to be capped, because what
    was asked for cannot be reached:

      - a certainty above it leaves nothing at all, so no value works;
      - otherwise the ceiling is the whole of what is left, which is what a
        certainty on this row would give.
    """
    try:
        want = float(pct) / 100.0
    except (TypeError, ValueError):
        return None, "that is not a percentage"
    if want <= 0:
        return 0.0, ""
    left = lead_in(values, index)
    if left <= 0:
        return None, ("a row above this one always fires, so nothing below it "
                      "can ever be cast")
    own = want / left
    if own > 1.0:
        return to_value(100.0), (f"the most this row can reach is "
                                 f"{left * 100:.2f}%, with the rows above it "
                                 f"as they are")
    return to_value(own * 100.0), ""


def show_fraction(frac):
    """A 0-1 chance as cell text: "5", "4.75", "1.94", "" for nothing.

    Two decimals, because a worked-out chance is a long number - 0.019423... - and
    the fifth decimal place of a monster's odds is nobody's business. Smaller than
    that keeps enough digits to not read as zero.
    """
    if frac is None:
        return ""
    p = frac * 100.0
    if abs(p - round(p)) < 1e-9:
        return str(int(round(p)))
    if abs(p) >= 0.01:
        return f"{p:.2f}".rstrip("0").rstrip(".")
    return f"{p:.6f}".rstrip("0")


def family_level(name):
    """"FlameBolt7" -> ("FlameBolt", 7). A name with no level keeps itself."""
    m = _LEVEL.match(str(name or ""))
    if not m:
        return str(name or ""), None
    return m.group(1), int(m.group(2))


def spells(display_names=None):
    """Every spell, grouped for browsing rather than numbered for storage.

    [(id, enum name, display name)] sorted by family then level, so a search for
    "strength" lands on StrengthOther1..7 together instead of scattered through the
    ids, which retail assigned by spell level across all families at once.
    """
    members = ENUMS.get("SpellId") or {}
    names = display_names or {}
    seen, out = set(), []
    for name, value in members.items():
        if value == 0 or value in seen:
            continue
        seen.add(value)
        fam, lvl = family_level(name)
        out.append((fam, lvl if lvl is not None else 0, value, name,
                    names.get(value) or ""))
    out.sort(key=lambda r: (r[0].lower(), r[1], r[2]))
    return [(value, name, shown) for _f, _l, value, name, shown in out]

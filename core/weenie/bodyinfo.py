"""Body parts: which column means what, and what has to add up.

A body part row carries thirteen numbers nobody can read at a glance. Twelve of
them are hit chances, one per direction an attack can come from, and the
documented rule is that each of those twelve columns adds up to 100% across the
creature's parts.

What ACE actually does with them (Entity/BodyPartTable.cs) is worth knowing,
because it is not quite the rule:

    total = the column's values added up
    rng   = Next(0.0f, total)
    walk the parts adding up until rng < running total -> that part is hit

So the values are weights, normalised by whatever they happen to total. A column
that adds to 50% still works and still picks parts in the same proportions. But a
column that adds to **zero** returns Undefined, and DamageEvent.GetBodyPart turns
that into `Evaded = true` - a creature nothing can hit from that direction, which
looks like a lucky streak rather than a broken weenie.

The thirteenth, BH, is attack height: 1 high, 2 medium, 3 low (0 on Breath). ACE stores it and
never reads it. Both places that would have - the special-attack filter in
Monster_Melee.GetAttackPart and the defender lookup in DamageEvent - are commented
out, and the live code keys off the Breath body part and the quadrant table
instead. Verified against ACE @ the clone this was generated from; if a later
release uncomments either, this note is what to re-check.
"""

# the twelve quadrant columns, in ACE's own order, as (column, heading, meaning)
QUADRANTS = [
    ("h_l_f", "HLF", "High front left"),
    ("m_l_f", "MLF", "Mid front left"),
    ("l_l_f", "LLF", "Low front left"),
    ("h_r_f", "HRF", "High front right"),
    ("m_r_f", "MRF", "Mid front right"),
    ("l_r_f", "LRF", "Low front right"),
    ("h_l_b", "HLB", "High back left"),
    ("m_l_b", "MLB", "Mid back left"),
    ("l_l_b", "LLB", "Low back left"),
    ("h_r_b", "HRB", "High back right"),
    ("m_r_b", "MRB", "Mid back right"),
    ("l_r_b", "LRB", "Low back right"),
]

# a column may be this far from 1.0 and still count as adding up
SLACK = 0.0005

# CombatBodyPart.Breath - the one ACE keeps out of the melee attack parts
BREATH = 22


def heading(column):
    """"h_l_f" -> "HLF". Underscores are a column name, not a word."""
    return str(column).replace("_", "").upper()


ATTACK_HEIGHT = "Attack height"        # b_h, "BH"


def plain(column):
    """A body-part column in plain words, for a table's heading: "h_l_f" is "High
    front left", "b_h" is "Attack height". """
    if column == "b_h":
        return ATTACK_HEIGHT
    return next((m for c, _h, m in QUADRANTS if c == column), heading(column))


def totals(rows):
    """{column: total} for the twelve quadrants, over a weenie's body parts."""
    out = {}
    for col, _h, _m in QUADRANTS:
        out[col] = sum(float(r.get(col) or 0) for r in rows)
    return out


def quadrant_trouble(rows):
    """[(column, total, what is wrong)] - empty when every column adds up.

    Two different things, deliberately kept apart. A column that adds to nothing
    is a defect: the creature cannot be hit from there at all. A column that adds
    to anything else still works, because ACE normalises, but retail always totals
    100% and a column that does not is usually a table half entered.
    """
    out = []
    if not rows:
        return out
    sums = totals(rows)
    for col, _h, _m in QUADRANTS:
        total = sums[col]
        if total <= 0:
            out.append((col, total,
                        "nothing can hit the creature from here - ACE rolls "
                        "Undefined and counts the attack as evaded"))
        elif abs(total - 1.0) > SLACK:
            out.append((col, total,
                        "does not add up to 100% - ACE will normalise it, but "
                        "retail data always totals 100%"))
    return out


def attack_parts(rows):
    """The parts a monster can attack with: d_Val non-zero, and not Breath.

    Monster_Melee.GetAttackPart picks at random among these. None of them and the
    creature cannot melee at all - ACE logs `GetAttackPart failed` and the attack
    comes to nothing.
    """
    return [r for r in rows
            if float(r.get("d_Val") or 0) != 0
            and int(r.get("key") or 0) != BREATH]

"""The part slots of the player skeleton, and how to lay them out.

**Names.** ACE names the first 17 parts of the human male Setup (0x02000001),
in its own source, ClothingTable.cs:58-90 (GetVisualPriority, whose setupId
defaults to 0x02000001):

    0 abdomen          1-4 left upper leg, lower leg, foot, toe
    9 chest            5-8 right upper leg, lower leg, foot, toe
    16 head            10-12 left upper arm, lower arm, hand
                       13-15 right upper arm, lower arm, hand

"Left" is the body's own left. a real dat agrees: a body faces +y (its
hands and toes sit forward of its feet) and its left parts are at -x.

The human male's parts 17-33 are all the invisible placeholder model
0x010001EC, at points such as the shoulders, head and back. ACE names none of
them, so neither does this: they are "attachment 17" and so on.

**Which Setups share the skeleton.** A Setup whose first 17 parent indexes are
the human male's has the same skeleton, so the same slot names hold for it: 110
Setups in a real dat. The reference chain is read from the dat's own
0x02000001, not written down here.

**Other bipeds** - drudges, lugians, golems, tumeroks, skeletons and the rest -
are laid out the same way by `body_slots`, which reads each part's slot from
where it stands in the Default pose. ACE names no slot of theirs; this is a
reading of the geometry, checked by giving ACE's own names on the human.
Measured on a real dat (CLAUDE.md has the count) it finds every multi-part
drudge, golem, tumerok, skeleton, banderling, mite, ruschk, gurog, monouga,
fiun and scarecrow, and misses the marionettes (one-part arms) and the
thrungus. A part that fits no slot - a tail, a second toe - is "part N".
"""
HUMAN_MALE = 0x02000001
BODY = 17

NAMES = {
    0: "abdomen", 1: "left upper leg", 2: "left lower leg", 3: "left foot",
    4: "left toe", 5: "right upper leg", 6: "right lower leg", 7: "right foot",
    8: "right toe", 9: "chest", 10: "left upper arm", 11: "left lower arm",
    12: "left hand", 13: "right upper arm", 14: "right lower arm",
    15: "right hand", 16: "head",
}

# The player skeleton's parts past its body, as the CustomClothingBase mod
# names them (OptimShi's README.md, "Miscellaneous", lines 33-67: HUMAN_TAIL_SEG1
# ... HUMAN_CLOAK_SEG5). ACE names none of them.
ATTACHMENTS = {
    17: "tail seg 1", 18: "tail seg 2", 19: "tail seg 3", 20: "tail seg 4",
    21: "head hair", 22: "head helmet", 23: "shoulder left", 24: "shoulder right",
    25: "knee left", 26: "knee right", 27: "elbow left", 28: "elbow right",
    29: "cloak seg 1", 30: "cloak seg 2", 31: "cloak seg 3", 32: "cloak seg 4",
    33: "cloak seg 5",
}

# Where each slot sits in a body diagram: (row, column), the body seen from the
# front, so its left is on the right of the picture.
DIAGRAM = {
    16: (0, 2),
    13: (1, 1), 9: (1, 2), 10: (1, 3),
    14: (2, 1), 0: (2, 2), 11: (2, 3),
    15: (3, 0), 12: (3, 4),
    5: (3, 1), 1: (3, 3),
    6: (4, 1), 2: (4, 3),
    7: (5, 1), 3: (5, 3),
    8: (6, 1), 4: (6, 3),
}


def skeleton(setup):
    """The parent chain that marks the player skeleton, from a Setup, or None."""
    if setup is None or not setup.parents:
        return None
    return tuple(setup.parents[:BODY])


def is_player_shaped(setup, reference):
    """Whether a Setup has the player skeleton (`reference` = skeleton(human))."""
    return reference is not None and skeleton(setup) == reference


def slot_name(index, body):
    """What to call a part: its slot's name when `body` (body_slots) has it;
    on the player skeleton, past its body, the mod's name (ATTACHMENTS), else
    "attachment N"; "part N" anywhere else. `body` True is the player
    skeleton."""
    if body is True:
        body = {i: i for i in range(BODY)}
    if body and index in body:
        return NAMES[body[index]]
    if body and all(body.get(i) == i for i in range(BODY)):
        return ATTACHMENTS.get(index, f"attachment {index}")
    return f"part {index}"


# ---- other bipeds -----------------------------------------------------------
# Index of each ACE slot within a limb, top first.
LEGS = {"left": (1, 2, 3, 4), "right": (5, 6, 7, 8)}
ARMS = {"left": (10, 11, 12), "right": (13, 14, 15)}
NONE = 0xFFFFFFFF


def body_slots(setup, empty=frozenset(), reference=None):
    """{part index: ACE slot} for a Setup shaped like a body, or None.

    ACE names the human's slots only. Other bipeds - drudges, lugians, golems,
    tumeroks and the rest - build the same body from other part orders and
    other parent chains, so their slots are read from where their parts stand
    in the Default pose (Setup.frames), with the parent chain only to follow
    a limb: this is a reading of the geometry, not something ACE says.

    - A side is the sign of x, beyond a twentieth of the height (left is -x).
    - A leg: the lowest part on a side, followed up its parents while they stay
      on that side; top down, upper leg, lower leg, foot, toe.
    - An arm: of the rest on a side, the part farthest out, followed up the
      same way; its last three are upper arm, lower arm, hand.
    - The head: the highest part between the sides; the abdomen, the one
      between them nearest the tops of the legs; the chest, the part an arm
      hangs from, else the one between nearest the tops of the arms.
    - A model that shows nothing (`empty`) loses a tie to one that shows.

    A Setup is a body only when every one of those is found: both legs and
    both arms at least two parts long. Parts left over (a tail, a second toe,
    the human's attachments) keep their numbers. On the human male this gives
    ACE's own names for parts 0-16, which the suite checks."""
    if setup is None or len(setup.parts) < 9:
        return None
    if reference is not None and is_player_shaped(setup, reference):
        return {i: i for i in range(BODY)}      # ACE's own names
    pos = [o for o, _q in setup.frames()]
    parents = list(setup.parents or [NONE] * len(pos))
    zs = [p[2] for p in pos]
    height = max(zs) - min(zs)
    if height <= 0:
        return None
    eps = height / 40

    def side(i):
        x = pos[i][0]
        return "left" if x < -eps else "right" if x > eps else "middle"

    def rank(i):          # a part that shows wins a tie, then the lower index
        return (setup.parts[i] in empty, i)

    used = set()

    def climb(i, s):
        chain = [i]
        seen = {i}
        p = parents[i]
        while p != NONE and p < len(pos) and p not in seen and p not in used and side(p) == s:
            chain.append(p)
            seen.add(p)
            p = parents[p]
        return chain[::-1], p

    out = {}
    tops = {}
    hips = []
    for s, slots in LEGS.items():
        cands = [i for i in range(len(pos)) if side(i) == s and i not in used]
        if not cands:
            return None
        low = min(cands, key=lambda i: (zs[i],) + rank(i))
        chain, below = climb(low, s)
        if len(chain) < 2:
            return None
        if any(zs[a] < zs[b] - height / 20 for a, b in zip(chain, chain[1:])):
            return None             # a leg runs downward
        hips.append(below)
        for slot, i in zip(slots, chain[:4]):
            out[i] = slot
        used.update(chain[:4])
        tops[s] = zs[chain[0]]
    arm_parent = []
    arm_tops = []
    for s, slots in ARMS.items():
        cands = [i for i in range(len(pos)) if side(i) == s and i not in used]
        if not cands:
            return None
        chain, p = max((climb(i, s) for i in cands),
                       key=lambda cp: (len(cp[0]), abs(pos[cp[0][-1]][0]), -rank(cp[0][-1])[0]))
        if len(chain) < 2:
            return None
        top = chain[0]
        shown = [i for i in chain if setup.parts[i] not in empty]
        chain = (shown if len(shown) >= 2 else chain)[-3:]   # a shoulder above three drops
        for slot, i in zip(slots if len(chain) == 3 else slots[:1] + slots[2:], chain):
            out[i] = slot
        used.update(chain)
        arm_parent.append(p)
        arm_tops.append(zs[top])
    middle = [i for i in range(len(pos)) if side(i) == "middle" and i not in used]
    if not middle:
        return None
    head = max(middle, key=lambda i: (zs[i], -rank(i)[0], -i))
    hip = sum(tops.values()) / 2
    rest = [i for i in middle if i != head]
    if not rest:
        return None
    joined = [p for p in hips if p in rest]
    abdomen = joined[0] if joined else min(rest, key=lambda i: (abs(zs[i] - hip),) + rank(i))
    chests = [p for p in arm_parent if p in middle and p not in (head, abdomen)]
    if chests:
        chest = chests[0]
    else:
        others = [i for i in rest if i != abdomen]
        if not others:
            return None
        shoulder = sum(arm_tops) / 2
        chest = min(others, key=lambda i: (abs(zs[i] - shoulder),) + rank(i))
    if not zs[head] > zs[chest] > zs[abdomen] or min(arm_tops) <= zs[abdomen]:
        return None                 # not stacked as a body is
    out[head], out[abdomen], out[chest] = 16, 0, 9
    return out


# ---- the parts beyond the body ---------------------------------------------
# How far past the body's own cells (rows 0-6, columns 0-4) a part may go.
AROUND = 2


def _fit(us, vs):
    """v = a*u + b by least squares; a flat u gives a = 0 at the mean of v."""
    n = len(us)
    mu, mv = sum(us) / n, sum(vs) / n
    var = sum((u - mu) ** 2 for u in us)
    if var <= 1e-12:
        return 0.0, mv
    a = sum((u - mu) * (v - mv) for u, v in zip(us, vs)) / var
    return a, mv - a * mu


def place_extras(body, where, extras):
    """{part index: (row, column)} for the parts of a body beyond its slots - a
    tail, the human's attachments - each in the free cell of the diagram
    nearest where it stands, so it sits about where it is on the model.

    `where` is each part's (x, z) in the Default pose; the line from x to
    column and from z to row is fitted to the body's own slots, so it holds
    for any body's size. Cells run AROUND beyond the body's own; `extras` are
    placed in the order given (the ones that show first, so they get the
    nearer cells), and one with no free cell left is not placed."""
    known = [(where[i], DIAGRAM[s]) for i, s in body.items() if i < len(where)]
    if not known:
        return {}
    a, b = _fit([w[0] for w, _ in known], [c for _, (_r, c) in known])
    c, d = _fit([w[1] for w, _ in known], [r for _, (r, _c) in known])
    rows = [r for r, _ in DIAGRAM.values()]
    cols = [k for _, k in DIAGRAM.values()]
    free = {(r, k) for r in range(min(rows) - AROUND, max(rows) + AROUND + 1)
            for k in range(min(cols) - AROUND, max(cols) + AROUND + 1)} - set(DIAGRAM.values())
    out = {}
    for i in extras:
        if not free or i >= len(where):
            continue
        want = (c * where[i][1] + d, a * where[i][0] + b)
        cell = min(free, key=lambda rc: ((rc[0] - want[0]) ** 2 + (rc[1] - want[1]) ** 2, rc))
        free.discard(cell)
        out[i] = cell
    return out

"""Images placed by eye: named by looking at them, with nothing in the data to say so.

An input of the icon sort's build (`tools/sort icons.py`, which writes `icon sort.json`): only that
tool and `tests/test_dat.py` import it.

Every other group in the icon sort is proved by something that points at the
image. These are not. Nothing in the weenies, the portal dat's tables or ACE's
source names them, so they were drawn and looked at, and the user agreed on
Nov 4 2026 to label them that way - kept apart, and marked, so that no one
takes them for a fact the dat states.

The retired weapon skills. ACE adds ten retired skills after reading the skill
table, with no icon at all (SkillTable.cs:25-37, AddRetiredSkills). These eight
images sit among the skill icons in id order (0x06000133-0x06000173), are 20x20
like every skill icon, and each shows one retired weapon. Axe and Bow have no
image here: Recklessness's icon (0x0600015D) is an axe and Missile Weapons'
(0x0600015F) a bow, which looks like reuse. The weapon for each is a reading of
the picture and may be wrong.

0x06006A01, a cyan ring of the same size beside Two Handed Combat's icon, is
not identified and is not listed.
"""

# (image id, what it looks like)
BY_EYE = (
    (0x06000160, "retired skill, crossbow"),
    (0x06000162, "retired skill, dagger"),
    (0x06000167, "retired skill, unarmed combat"),
    (0x0600016F, "retired skill, mace"),
    (0x06000178, "retired skill, staff"),
    (0x0600017B, "retired skill, sword"),
    (0x0600017C, "retired skill, thrown weapons"),
    (0x06002052, "retired skill, spear"),
)


def by_image():
    """{image id: what it looks like}"""
    return dict(BY_EYE)

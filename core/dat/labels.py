"""hand labels for images nothing in the data places, and where they sort.

An input of the icon sort's build (`tools/sort icons.py`, which writes `icon sort.json`): only that
tool and `tests/test_dat.py` import it.

The images the icon sort could not place were labelled by hand,
on the page made for that, and the result saved as core/data/icon labels.json.
The categories sit inside the sort's own groups,
not in a list of their own, so each category maps here to a group and an
optional subgroup:

    "weapons"  ->  "inventory icon: weapons"
    "interface" -> "interface icon"          (no subgroup; merges with the
                                              interface icons the DidMappers name)

Where an image's group comes from is still kept: the sort records every label
it used under "labelled" in icon sort.json, and a label never overrides the
data - an image something in the dat or the weenies places keeps that place.

A category with no entry in GROUPS is not guessed at. The sort reports it, and
its images stay "not yet placed" until a line is added here.

To add more labels: label on the page, save, and put the file here in place of
core/data/icon labels.json.
"""
import json
import os

LABELS_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                           "data", "icon labels.json")

# hand category -> (group, subgroup or None)
GROUPS = {
    "interface": ("interface icon", None),
    "chess": ("interface icon", "chess"),
    "overlays": ("overlays", None),
    "splash/loading screen": ("splash/loading screen", None),
    "inventory icon": ("inventory icon", None),
    "weapons": ("inventory icon", "weapons"),
    "Monster Trophies": ("inventory icon", "Monster Trophies"),
    "Crafting Items": ("inventory icon", "Crafting Items"),
    "Coins": ("inventory icon", "Coins"),
    "armor": ("inventory icon", "armor"),
    "Keys": ("inventory icon", "Keys"),
    "clothing": ("inventory icon", "clothing"),
    "imbue": ("inventory icon", "imbue"),
    "spell components": ("inventory icon", "spell components"),
    "LandScape Texture": ("texture", "LandScape Texture"),
    "character textures": ("texture", "character textures"),
    "unused or test art": ("unused or test art", None),
}


class LabelError(Exception):
    pass


def load(path=LABELS_FILE):
    """{image id: (category, note)} from a labels file the page saved."""
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError) as exc:
        raise LabelError(f"{path}: {exc}") from exc
    out = {}
    for key, v in (got.get("labels") or {}).items():
        out[int(key, 16)] = (v["category"], v.get("note", ""))
    return out


def placed(labels):
    """({image id: (group, subgroup)}, {unmapped category: [image id]})"""
    out, unmapped = {}, {}
    for oid, (category, _note) in labels.items():
        where = GROUPS.get(category)
        if where is None:
            unmapped.setdefault(category, []).append(oid)
        else:
            out[oid] = where
    return out, unmapped

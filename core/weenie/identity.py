"""A weenie's identity: its WCID, its name, its class name, and its filename.

These four are not independent, which is why they live together here rather than as
four line edits that each change one thing.

  * `class_Name` carries the WCID inside it. ACE writes `ace44445-eldrytchwebrobe`;
    this project's own content writes `12820153-MagicUrsuin`. Both embed the id, so
    renumbering a weenie and leaving the class name alone produces a file that
    contradicts itself.
  * the filename carries the WCID and the display name: `12820153 Magic Ursuin.sql`.
  * every child row is keyed to the weenie by `object_Id`.

So the rule here is to follow whatever pattern a file already uses rather than impose
one: the prefix, the separator and the case of the existing class name are all read
off the current value and kept.
"""
import os
import re

# "ace44445-eldrytchwebrobe" -> ("ace", "44445", "-", "eldrytchwebrobe")
# "12820153-MagicUrsuin"     -> ("",    "12820153", "-", "MagicUrsuin")
_CLASS_NAME = re.compile(r"^([A-Za-z]*)(\d+)([-_]?)(.*)$", re.S)
_WORDS = re.compile(r"[A-Za-z0-9]+")
# Characters Windows will not accept in a filename. Kept deliberately broad: content
# names really do contain colons ("Corrupted Amber: Girth of the Corrupted Soul.").
_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def camel(name):
    """"Magic Ursuin" -> "MagicUrsuin", keeping capitals already inside a word.

    `PKDamage` stays `PKDamage` rather than becoming `Pkdamage`.
    """
    out = []
    for w in _WORDS.findall(str(name)):
        out.append(w if w[0].isupper() else w[0].upper() + w[1:])
    return "".join(out)


def split_class_name(class_name):
    """(prefix, wcid, separator, slug), or None if it carries no id."""
    m = _CLASS_NAME.match(str(class_name or ""))
    if not m:
        return None
    return m.group(1), int(m.group(2)), m.group(3), m.group(4)


def retarget_class_name(class_name, new_id):
    """The same class name with a different WCID embedded, or None if it has none."""
    parts = split_class_name(class_name)
    if parts is None:
        return None
    prefix, _old, sep, slug = parts
    return f"{prefix}{new_id}{sep}{slug}"


# ACE's `weenie.class_Name` is `varchar(100)` (Database/Base/WorldBase.sql:743-750)
CLASS_NAME_MAX = 100


def name_part(name):
    """The name part of a class name: the Name in CamelCase (`camel`: letters and
    digits kept, each word capitalised, nothing else), or "" when that holds no
    letter - a name of digits alone is treated as an empty name."""
    slug = camel(name or "")
    return slug if any(c.isalpha() for c in slug) else ""


def class_name_for(class_id, name):
    """The toolkit's standard class name: the WCID, a hyphen,
    then the Name in CamelCase - 33060 Dark Monolith is `33060-DarkMonolith`, never
    `ace33060-darkmonolith`. The one place the format lives: New weenie, a copy,
    Duplicate, the NPC Builder and every builder that makes a weenie come here,
    through `suggest_class_name("", …)` where they always have.

    At most `CLASS_NAME_MAX` characters (ACE's column), the name part cut, never the
    WCID. With the hyphen the result is never digits alone, which every ACE command
    taking "wcid or classname" would read as a WCID (`uint.TryParse`,
    AdminCommands.cs:2283-2291). A name with no letter gives `<WCID>-`, what an
    empty name gives."""
    head = f"{class_id}-"
    return head + name_part(name)[:max(0, CLASS_NAME_MAX - len(head))]


def suggest_class_name(class_name, class_id, name):
    """A class name for this id and display name, in the style of the current one.

    With no current class name, or one carrying no WCID, it is the standard one
    (`class_name_for`). Otherwise the current one's style is kept, so an existing
    weenie's class name is never moved to another format by itself: an
    all-lowercase slug stays lowercase (ACE's own style), anything else is
    CamelCased, and the prefix and separator are kept. Either way the name part is
    cut to keep the whole within `CLASS_NAME_MAX`.
    """
    parts = split_class_name(class_name)
    if parts is None:
        return class_name_for(class_id, name)
    prefix, _old, sep, slug = parts
    sep = sep or "-"
    lower = bool(slug) and slug == slug.lower()
    slug = name_part(name)
    if lower:
        slug = slug.lower()
    head = f"{prefix}{class_id}{sep}"
    return head + slug[:max(0, CLASS_NAME_MAX - len(head))]


def trim_name(text):
    """A weenie's Name as typed or pasted: leading and trailing spaces and tabs
    taken off, inner ones kept. Used where a Name is entered, never
    on a name read from a file, which is shown as it is."""
    return str(text if text is not None else "").strip(" \t")


def clean_class_name(text):
    """A class name with no spaces and no underscores, per this project's rule.

    A class name somebody types is always CamelCase, on every weenie, ACE's own
    included: `ace44445-eldrytch web robe` becomes
    `ace44445-EldrytchWebRobe`. `suggest_class_name` is the separate path that
    keeps ACE's lower-case style for the name made by itself.

    Preserving the first word's case as typed was the obvious thing and the wrong
    one: `magic_ursuin` then became `magicUrsuin`, which is neither convention.

    Returns (cleaned, changed) so a caller can say what it did instead of silently
    rewriting what somebody typed.
    """
    raw = str(text or "")
    parts = split_class_name(raw)
    if parts is not None:
        prefix, wcid, sep, slug = parts
        cleaned = f"{prefix}{wcid}{sep or '-'}{_tidy(slug)}"
    else:
        cleaned = _tidy(raw)
    return cleaned, cleaned != raw


def _tidy(slug):
    """Spaces and underscores become word breaks, then CamelCase."""
    bits = [b for b in re.split(r"[\s_]+", str(slug)) if b]
    if not bits:
        return ""
    return "".join(b if b[0].isupper() else b[0].upper() + b[1:] for b in bits)


def safe_filename(name):
    """A display name reduced to something a filesystem will take.

    Spaces are kept - filenames in this project use them - and underscores are
    never written: illegal characters are dropped rather than replaced, and an
    underscore in the name itself becomes a space.
    """
    s = _ILLEGAL.sub("", str(name or "")).replace("_", " ")
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s


def filename_for(class_id, name, ext=".sql", pad=True):
    """The conventional filename: "12820153 Magic Ursuin.sql", "00263 Fish.sql".

    The WCID is padded to five figures, as ACE-World names its files and as ACE's
    `/import-sql` looks for them (`DeveloperContentCommands.cs:292`: `wcid.PadLeft(5,
    '0') + " "`); a number of five figures or more is unchanged. `pad=False` is the old
    unpadded name, kept to recognise a file already saved that way (`panels/weenie/
    saving.py`, the "file keeps its name" note); `wcid_in_filename` reads both."""
    base = safe_filename(name)
    num = f"{int(class_id):05d}" if pad and isinstance(class_id, int) else f"{class_id}"
    return f"{num} {base}{ext}" if base else f"{num}{ext}"


def wcid_in_filename(path):
    """The leading WCID in a filename, or None."""
    m = re.match(r"\s*(\d+)\b", os.path.basename(str(path or "")))
    return int(m.group(1)) if m else None


def filename_matches(path, class_id, name=None):
    """Whether a file's name still describes the weenie inside it.

    The WCID has to match. The display name is only compared when one is given, and
    then loosely: people shorten names in filenames and that is not an error.
    """
    if not path:
        return True
    found = wcid_in_filename(path)
    if found is None or found != int(class_id):
        return False
    return True

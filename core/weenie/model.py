"""The in-memory weenie.

Deliberately close to the SQL shape rather than a prettier domain model: the first
job is lossless round-tripping of 46,958 real files, and every abstraction between
the rows and the writer is somewhere fidelity can leak. The GUI can present it
however it likes on top of this.
"""
from dataclasses import dataclass, field
from typing import Any

# Tables that hang off a weenie, in the order WeenieSQLWriter emits them.
# Order matters: byte-exact output depends on it.
TABLE_ORDER = [
    "weenie_properties_int",
    "weenie_properties_int64",
    "weenie_properties_bool",
    "weenie_properties_float",
    "weenie_properties_string",
    "weenie_properties_d_i_d",
    "weenie_properties_position",
    "weenie_properties_i_i_d",
    "weenie_properties_attribute",
    "weenie_properties_attribute_2nd",
    "weenie_properties_skill",
    "weenie_properties_body_part",
    "weenie_properties_spell_book",
    "weenie_properties_event_filter",
    "weenie_properties_emote",          # emote_action rides along inside each set
    "weenie_properties_create_list",
    "weenie_properties_book",
    "weenie_properties_book_page_data",
    "weenie_properties_generator",
    "weenie_properties_palette",
    "weenie_properties_texture_map",
    "weenie_properties_anim_part",
]

@dataclass
class EmoteSet:
    """One weenie_properties_emote row plus the actions that follow its @parent_id.

    The actions are bound to the set by `SET @parent_id = LAST_INSERT_ID();`, so they
    are only correct relative to the preceding emote row - which is exactly why they
    live here rather than in a flat table list.
    """
    fields: dict[str, Any] = field(default_factory=dict)
    actions: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Weenie:
    class_id: int = 0
    class_name: str = ""
    type: int = 0
    last_modified: str = ""
    # The line ending the file on disk used. Kept so saving a file written on
    # Windows does not rewrite all 400 of its lines to LF, which is a diff nobody
    # asked for and the end of any byte-for-byte comparison.
    newline: str = "\n"
    # table name -> list of rows, each row a {column: value} dict
    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    emotes: list[EmoteSet] = field(default_factory=list)
    # What the parser found that ACE's schema does not allow (sqlread.SqlWarning). Not
    # part of the weenie: never written back, and empty for anything built in code.
    warnings: list = field(default_factory=list, compare=False, repr=False)

    def rows(self, table):
        return self.tables.get(table, [])

    def props(self, table):
        """{type: value} for the (object_Id, type, value) tables."""
        return {r["type"]: r["value"] for r in self.rows(table)}

    @property
    def name(self):
        return self.props("weenie_properties_string").get(1, "")

    def set_name(self, text):
        """Set the display name - string property 1 - adding the row if absent."""
        rows = self.tables.setdefault("weenie_properties_string", [])
        for r in rows:
            if r.get("type") == 1:
                r["value"] = text
                return
        rows.append({"object_Id": self.class_id, "type": 1, "value": text})
        rows.sort(key=lambda r: r.get("type", 0))

    def retarget(self, new_id):
        """Change the WCID, re-keying every child row. Returns the old id.

        Only `object_Id` moves. A `weenie_Class_Id` on a create_list or generator row
        names a *different* weenie - what this one spawns, wields or contains - and
        must not follow, or renumbering a generator would quietly retarget what it
        spawns to itself.
        """
        new_id = int(new_id)
        old, self.class_id = self.class_id, new_id
        for rows in self.tables.values():
            for r in rows:
                if "object_Id" in r:
                    r["object_Id"] = new_id
        for es in self.emotes:
            if "object_Id" in es.fields:
                es.fields["object_Id"] = new_id
        return old

    def foreign_rows(self):
        """Rows written for another weenie: [(that object_Id, table, how many)], in the
        order met. On import a row goes to the weenie its `object_Id` names, so a file
        whose generator rows say 12100142 adds them to 12100142, not to its own weenie.
        Reads what the parser kept and changes nothing."""
        got = {}
        for table, rows in self.tables.items():
            for r in rows:
                v = r.get("object_Id")
                if isinstance(v, int) and v != self.class_id:
                    got[(v, table)] = got.get((v, table), 0) + 1
        for es in self.emotes:
            v = es.fields.get("object_Id")
            if isinstance(v, int) and v != self.class_id:
                key = (v, "weenie_properties_emote")
                got[key] = got.get(key, 0) + 1
        return [(w, t, n) for (w, t), n in got.items()]

    def __repr__(self):
        n = sum(len(v) for v in self.tables.values())
        return (f"<Weenie {self.class_id} {self.class_name!r} type={self.type} "
                f"{n} rows, {len(self.emotes)} emote set(s)>")

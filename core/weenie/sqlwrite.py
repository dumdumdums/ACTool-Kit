"""Emit a weenie .sql byte-for-byte the way ACE's WeenieSQLWriter does.

Ported from ACE.Database/SQLFormatters/World/WeenieSQLWriter.cs and SQLWriter.cs.
The padding is not cosmetic: every ACE-World file was produced by that writer, so
matching it exactly is what lets the round-trip test prove the model is lossless,
and what keeps a git diff limited to what the user actually changed.

Two modes:
  strict=True   a comment we cannot regenerate raises. Used by the round-trip test,
                so coverage is measured honestly rather than papered over.
  strict=False  such a comment falls back to the text the parser read. Used by the
                application, so editing a weenie never corrupts a comment we do not
                understand (wielded-treasure breakdowns, mainly).
"""
from ..enums._generated import NON_HEX_DID, NON_HEX_DID_FROM, ENUMS
from ..enums._opcodes import OPCODES
from .comments import Lookups, MISSING, Unrenderable, property_comment, wielded_breakdown
from .csfmt import (enum_get_name, enum_to_string, fix_null_fields,
                    fmt_decimals_keep,
                    fmt_f6, fmt_n0, fmt_plain, pad_left, pad_right, sql_string,
                    trim_negative_zero)
from .model import TABLE_ORDER

_NON_HEX = set(NON_HEX_DID)
_PCAP_FROM = ENUMS.get("PropertyDataId", {}).get(NON_HEX_DID_FROM or "", None)


def did_is_hex(type_id):
    """PropertyDataId.IsHexData: the listed members and everything from
    PCAPRecordedWeenieHeader up print as decimal; all others as 0x hex."""
    name = enum_get_name("PropertyDataId", type_id)
    if name in _NON_HEX:
        return False
    if _PCAP_FROM is not None and type_id >= _PCAP_FROM:
        return False
    return True


def _label(enum_name, value):
    """' /* Name */' for a value, or '' when the enum has no such member."""
    if value is None:
        return ""
    n = enum_get_name(enum_name, value)
    return f" /* {n} */" if n is not None else ""


class WeenieWriter:
    def __init__(self, lookups=None, strict=False):
        self.lk = lookups if lookups is not None else Lookups()
        self.strict = strict
        self.unrendered = 0

    # ---- helpers -------------------------------------------------------------
    def _values(self, rows, line_for):
        """SQLWriter.ValuesWriter: 'VALUES (' then '     , (', ';' on the last."""
        out = []
        n = len(rows)
        for i in range(n):
            head = "VALUES (" if i == 0 else "     , ("
            line = head + line_for(i)
            if i == n - 1:
                line += ";"
            out.append(fix_null_fields(line))
        return out

    def _comment(self, owner, type_id, value, original):
        try:
            c = property_comment(owner, type_id, value, self.lk)
        except Unrenderable:
            if self.strict:
                raise
            self.unrendered += 1
            return original
        if c is MISSING:
            if self.strict:
                self.unrendered += 1
                return None
            return original
        if c is None:
            return original if (original and not self.strict) else c
        return c

    def _lbl(self, row, col, generated):
        """An inline ' /* label */', falling back to the one the parser kept.

        ACE builds these from tables loaded out of a world database. Where ours is
        incomplete, reusing the label already in the file is strictly better than
        dropping it - the alternative silently deletes a spell or weenie name the
        moment the user saves.
        """
        if generated:
            return f" /* {generated} */"
        if not self.strict:
            kept = (row.get("_labels") or {}).get(col)
            if kept:
                return f" /* {kept} */"
        else:
            self.unrendered += 1
        return ""

    # ---- the property tables -------------------------------------------------
    def _simple(self, w, table, header, fmt_value, owner=None, pad=None):
        rows = w.rows(table)
        lines = [f"INSERT INTO `{table}` (`object_Id`, `type`, `value`)"]

        def line(i):
            r = rows[i]
            t, v = r["type"], r["value"]
            if owner:
                c = self._comment(owner, t, v, r.get("_comment"))
            else:
                c = enum_get_name(header, t)
            body = (f"{w.class_id}, {pad_left(t, 3)}, {fmt_value(v)})")
            return body + (f" /* {c} */" if c else " /*  */")

        lines += self._values(rows, line)
        return lines

    def table_int(self, w):
        return self._simple(w, "weenie_properties_int", "PropertyInt",
                            lambda v: pad_left(fmt_plain(v), 10), owner="PropertyInt")

    def table_int64(self, w):
        return self._simple(w, "weenie_properties_int64", "PropertyInt64",
                            lambda v: pad_left(fmt_plain(v), 10))

    def table_bool(self, w):
        return self._simple(w, "weenie_properties_bool", "PropertyBool",
                            lambda v: pad_right("True" if v else "False", 5))

    def table_float(self, w):
        return self._simple(w, "weenie_properties_float", "PropertyFloat",
                            lambda v: pad_left(fmt_decimals_keep(v, 3), 7))

    def table_string(self, w):
        return self._simple(w, "weenie_properties_string", "PropertyString",
                            lambda v: sql_string(v))

    def table_did(self, w):
        rows = w.rows("weenie_properties_d_i_d")
        lines = ["INSERT INTO `weenie_properties_d_i_d` (`object_Id`, `type`, `value`)"]

        def line(i):
            r = rows[i]
            t, v = r["type"], r["value"]
            c = self._comment("PropertyDataId", t, v, r.get("_comment"))
            val = f"0x{v:08X}" if did_is_hex(t) else fmt_plain(v)
            body = f"{w.class_id}, {pad_left(t, 3)}, {pad_left(val, 10)})"
            return body + (f" /* {c} */" if c else " /*  */")

        lines += self._values(rows, line)
        return lines

    def table_iid(self, w):
        return self._simple(w, "weenie_properties_i_i_d", "PropertyInstanceId",
                            lambda v: pad_left(f"0x{v:08X}", 10))

    def table_position(self, w):
        rows = w.rows("weenie_properties_position")
        lines = ["INSERT INTO `weenie_properties_position` (`object_Id`, `position_Type`, "
                 "`obj_Cell_Id`, `origin_X`, `origin_Y`, `origin_Z`, `angles_W`, `angles_X`, "
                 "`angles_Y`, `angles_Z`)"]
        f6 = lambda v: fmt_f6(trim_negative_zero(v))                      # noqa: E731
        d6 = lambda v: fmt_decimals_keep(trim_negative_zero(v), 6)             # noqa: E731

        def line(i):
            r = rows[i]
            pt = r["position_Type"]
            body = (f"{w.class_id}, {pt}, 0x{r['obj_Cell_Id']:08X}, "
                    + ", ".join(d6(r[k]) for k in ("origin_X", "origin_Y", "origin_Z",
                                                   "angles_W", "angles_X", "angles_Y",
                                                   "angles_Z"))
                    + ")")
            name = enum_get_name("PositionType", pt)
            body += f" /* {name} */" if name else " /*  */"
            body += ("\n/* @teleloc 0x{:08X} [{} {} {}] {} {} {} {} */".format(
                r["obj_Cell_Id"], f6(r["origin_X"]), f6(r["origin_Y"]), f6(r["origin_Z"]),
                f6(r["angles_W"]), f6(r["angles_X"]), f6(r["angles_Y"]), f6(r["angles_Z"])))
            return body

        lines += self._values(rows, line)
        return lines

    def table_attribute(self, w):
        rows = w.rows("weenie_properties_attribute")
        lines = ["INSERT INTO `weenie_properties_attribute` (`object_Id`, `type`, "
                 "`init_Level`, `level_From_C_P`, `c_P_Spent`)"]

        def line(i):
            r = rows[i]
            return (f"{w.class_id}, {pad_left(r['type'], 3)}, "
                    f"{pad_left(fmt_plain(r['init_Level']), 3)}, "
                    f"{fmt_plain(r['level_From_C_P'])}, {fmt_plain(r['c_P_Spent'])})"
                    f" /* {enum_get_name('PropertyAttribute', r['type'])} */")

        lines += self._values(rows, line)
        return lines

    def table_attribute_2nd(self, w):
        rows = w.rows("weenie_properties_attribute_2nd")
        lines = ["INSERT INTO `weenie_properties_attribute_2nd` (`object_Id`, `type`, "
                 "`init_Level`, `level_From_C_P`, `c_P_Spent`, `current_Level`)"]

        def line(i):
            r = rows[i]
            return (f"{w.class_id}, {pad_left(r['type'], 3)}, "
                    f"{pad_left(fmt_plain(r['init_Level']), 5)}, "
                    f"{fmt_plain(r['level_From_C_P'])}, {fmt_plain(r['c_P_Spent'])}, "
                    f"{fmt_plain(r['current_Level'])})"
                    f" /* {enum_get_name('PropertyAttribute2nd', r['type'])} */")

        lines += self._values(rows, line)
        return lines

    def table_skill(self, w):
        rows = w.rows("weenie_properties_skill")
        lines = ["INSERT INTO `weenie_properties_skill` (`object_Id`, `type`, "
                 "`level_From_P_P`, `s_a_c`, `p_p`, `init_Level`, "
                 "`resistance_At_Last_Check`, `last_Used_Time`)"]

        def line(i):
            r = rows[i]
            skill = enum_get_name("Skill", r["type"]) or ""
            sac = enum_get_name("SkillAdvancementClass", r["s_a_c"]) or str(r["s_a_c"])
            return (f"{w.class_id}, {pad_left(r['type'], 2)}, "
                    f"{fmt_plain(r['level_From_P_P'])}, {fmt_plain(r['s_a_c'])}, "
                    f"{fmt_plain(r['p_p'])}, {pad_left(fmt_plain(r['init_Level']), 3)}, "
                    f"{fmt_plain(r['resistance_At_Last_Check'])}, "
                    f"{fmt_plain(r['last_Used_Time'])}) "
                    f"/* {pad_right(skill, 19)} {sac} */")

        lines += self._values(rows, line)
        return lines

    _BODY_COLS = ["d_Type", "d_Val", "d_Var", "base_Armor", "armor_Vs_Slash",
                  "armor_Vs_Pierce", "armor_Vs_Bludgeon", "armor_Vs_Cold",
                  "armor_Vs_Fire", "armor_Vs_Acid", "armor_Vs_Electric",
                  "armor_Vs_Nether", "b_h", "h_l_f", "m_l_f", "l_l_f", "h_r_f",
                  "m_r_f", "l_r_f", "h_l_b", "m_l_b", "l_l_b", "h_r_b", "m_r_b", "l_r_b"]

    def table_body_part(self, w):
        rows = w.rows("weenie_properties_body_part")
        lines = ["INSERT INTO `weenie_properties_body_part` (`object_Id`, `key`, "
                 "`d_Type`, `d_Val`, `d_Var`, `base_Armor`, `armor_Vs_Slash`, "
                 "`armor_Vs_Pierce`, `armor_Vs_Bludgeon`, `armor_Vs_Cold`, "
                 "`armor_Vs_Fire`, `armor_Vs_Acid`, `armor_Vs_Electric`, "
                 "`armor_Vs_Nether`, `b_h`, `h_l_f`, `m_l_f`, `l_l_f`, `h_r_f`, "
                 "`m_r_f`, `l_r_f`, `h_l_b`, `m_l_b`, `l_l_b`, `h_r_b`, `m_r_b`, `l_r_b`)"]
        # widths straight out of the C#: key/d_Type/d_Val 2, d_Var 4, armours 4, b_h bare
        pads = {"d_Type": 2, "d_Val": 2, "d_Var": 4, "base_Armor": 4,
                "armor_Vs_Slash": 4, "armor_Vs_Pierce": 4, "armor_Vs_Bludgeon": 4,
                "armor_Vs_Cold": 4, "armor_Vs_Fire": 4, "armor_Vs_Acid": 4,
                "armor_Vs_Electric": 4, "armor_Vs_Nether": 4, "b_h": 0}
        for c in self._BODY_COLS[13:]:
            pads[c] = 4

        def line(i):
            r = rows[i]
            parts = [f"{w.class_id}", pad_left(r["key"], 2)]
            for c in self._BODY_COLS:
                parts.append(pad_left(fmt_plain(r[c]), pads.get(c, 0)))
            name = enum_get_name("CombatBodyPart", r["key"])
            return ", ".join(parts) + ") " + (f"/* {name} */" if name else "/*  */")

        lines += self._values(rows, line)
        return lines

    def table_spell_book(self, w):
        rows = w.rows("weenie_properties_spell_book")
        lines = ["INSERT INTO `weenie_properties_spell_book` (`object_Id`, `spell`, "
                 "`probability`)"]

        def line(i):
            r = rows[i]
            label = self.lk.spell_names.get(r["spell"])
            if label is None and not self.strict:
                label = r.get("_comment")
            elif label is None:
                self.unrendered += 1
            return (f"{w.class_id}, {pad_left(r['spell'], 5)}, "
                    f"{pad_left(fmt_decimals_keep(r['probability'], 6), 6)})  "
                    f"/* {label if label is not None else ''} */")

        lines += self._values(rows, line)
        return lines

    def table_event_filter(self, w):
        rows = w.rows("weenie_properties_event_filter")
        lines = ["INSERT INTO `weenie_properties_event_filter` (`object_Id`, `event`)"]

        def line(i):
            r = rows[i]
            label = OPCODES.get(r["event"])
            if label is None and not self.strict:
                label = r.get("_comment")
            return (f"{w.class_id}, {pad_left(r['event'], 3)}) "
                    f"/* {label if label else ''} */")

        lines += self._values(rows, line)
        return lines

    def table_create_list(self, w):
        rows = w.rows("weenie_properties_create_list")
        lines = ["INSERT INTO `weenie_properties_create_list` (`object_Id`, "
                 "`destination_Type`, `weenie_Class_Id`, `stack_Size`, `palette`, "
                 "`shade`, `try_To_Bond`)"]

        def line(i):
            r = rows[i]
            wcid = r["weenie_Class_Id"]
            kept_whole = None
            if wcid == 0:
                label = "nothing"
            else:
                nm = self.lk.weenie_names.get(wcid)
                if nm is None and not self.strict:
                    k = r.get("_comment") or ""
                    if k.startswith("Create "):
                        kept_whole = k
                label = f"{nm} ({wcid})" if nm else f" ({wcid})"
            dest = enum_get_name("DestinationType", r["destination_Type"])
            return (f"{w.class_id}, {fmt_plain(r['destination_Type'])}, "
                    f"{pad_left(fmt_plain(wcid), 5)}, "
                    f"{pad_left(fmt_plain(r['stack_Size']), 2)}, "
                    f"{fmt_plain(r['palette'])}, {fmt_decimals_keep(r['shade'], 6)}, "
                    f"{'True' if r['try_To_Bond'] else 'False'})"
                    + (f" /* {kept_whole} */" if kept_whole
                       else f" /* Create {label} for {dest} */"))

        lines += self._values(rows, line)
        return lines

    def table_book(self, w):
        r = w.rows("weenie_properties_book")[0]
        return ["INSERT INTO `weenie_properties_book` (`object_Id`, `max_Num_Pages`, "
                "`max_Num_Chars_Per_Page`)",
                f"VALUES ({w.class_id}, {fmt_plain(r['max_Num_Pages'])}, "
                f"{fmt_plain(r['max_Num_Chars_Per_Page'])});"]

    def table_book_page_data(self, w):
        rows = w.rows("weenie_properties_book_page_data")
        lines = ["INSERT INTO `weenie_properties_book_page_data` (`object_Id`, `page_Id`, "
                 "`author_Id`, `author_Name`, `author_Account`, `ignore_Author`, `page_Text`)"]

        def line(i):
            r = rows[i]
            return (f"{w.class_id}, {fmt_plain(r['page_Id'])}, "
                    f"0x{r['author_Id']:08X}, {sql_string(r['author_Name'])}, "
                    f"{sql_string(r['author_Account'])}, "
                    f"{'True' if r['ignore_Author'] else 'False'}, "
                    f"{sql_string(r['page_Text'])})")

        lines += self._values(rows, line)
        return lines

    def table_generator(self, w):
        rows = w.rows("weenie_properties_generator")
        lines = ["INSERT INTO `weenie_properties_generator` (`object_Id`, `probability`, "
                 "`weenie_Class_Id`, `delay`, `init_Create`, `max_Create`, `when_Create`, "
                 "`where_Create`, `stack_Size`, `palette_Id`, `shade`, `obj_Cell_Id`, "
                 "`origin_X`, `origin_Y`, `origin_Z`, `angles_W`, `angles_X`, `angles_Y`, "
                 "`angles_Z`)"]
        treasure = ENUMS.get("RegenLocationType", {}).get("Treasure", 0x40)
        d6 = lambda v: fmt_decimals_keep(trim_negative_zero(v), 6)              # noqa: E731

        def line(i):
            r = rows[i]
            wcid = r["weenie_Class_Id"]
            whole = None
            if r["where_Create"] & treasure:
                # With the Treasure bit set this column is a treasure TYPE id, not a
                # weenie id, and ACE renders it through GetValueForTreasureData.
                if wcid in self.lk.death_tier:
                    label = (f"RANDOMLY GENERATED TREASURE from Loot Tier "
                             f"{self.lk.death_tier[wcid]} from Death Treasure Table "
                             f"id: {wcid}")
                elif wcid in self.lk.wielded:
                    try:
                        label = (f"something from one or more sets from Wielded Treasure "
                                 f"Table id: {wcid}" + wielded_breakdown(wcid, self.lk))
                    except Unrenderable:
                        if self.strict:
                            raise
                        self.unrendered += 1
                        whole = r.get("_comment")
                        label = None
                else:
                    if self.strict:
                        self.unrendered += 1
                        label = "UNKNOWN RANDOMLY GENERATED TREASURE"
                    else:
                        whole = r.get("_comment")
                        label = None
            else:
                nm = self.lk.weenie_names.get(wcid)
                if nm is None and not self.strict:
                    kept = (r.get("_comment") or "")
                    if kept.startswith("Generate "):
                        whole, label = kept, None
                    else:
                        label = f" ({wcid})"
                else:
                    label = f"{nm} ({wcid})" if nm else f" ({wcid})"
            oc = r.get("obj_Cell_Id")
            cell = (f"0x{oc:08X}" if oc else fmt_plain(oc))
            when = enum_get_name("RegenerationType", r["when_Create"])
            where = enum_get_name("RegenLocationType", r["where_Create"])
            return (f"{w.class_id}, {fmt_decimals_keep(r['probability'], 6)}, "
                    f"{fmt_plain(wcid)}, {fmt_decimals_keep(r['delay'], 6)}, "
                    f"{fmt_plain(r['init_Create'])}, {fmt_plain(r['max_Create'])}, "
                    f"{fmt_plain(r['when_Create'])}, {fmt_plain(r['where_Create'])}, "
                    f"{fmt_plain(r['stack_Size'])}, {fmt_plain(r['palette_Id'])}, "
                    f"{fmt_decimals_keep(r['shade'], 6)}, {cell}, "
                    + ", ".join(d6(r[k]) for k in ("origin_X", "origin_Y", "origin_Z",
                                                   "angles_W", "angles_X", "angles_Y",
                                                   "angles_Z"))
                    + ")"
                    + (f" /* {whole} */" if whole is not None else
                       f" /* Generate {label} (x{fmt_n0(r['init_Create'])} up to max of "
                       f"{fmt_n0(r['max_Create'])}) - Regenerate upon {when} - "
                       f"Location to (re)Generate: {where} */"))

        lines += self._values(rows, line)
        return lines

    def _triple(self, w, table, cols, header):
        rows = w.rows(table)
        lines = [header]
        lines += self._values(
            rows, lambda i: f"{w.class_id}, " + ", ".join(
                fmt_plain(rows[i][c]) for c in cols) + ")")
        return lines

    def table_palette(self, w):
        return self._triple(w, "weenie_properties_palette",
                            ["sub_Palette_Id", "offset", "length"],
                            "INSERT INTO `weenie_properties_palette` (`object_Id`, "
                            "`sub_Palette_Id`, `offset`, `length`)")

    def table_texture_map(self, w):
        return self._triple(w, "weenie_properties_texture_map",
                            ["index", "old_Id", "new_Id"],
                            "INSERT INTO `weenie_properties_texture_map` (`object_Id`, "
                            "`index`, `old_Id`, `new_Id`)")

    def table_anim_part(self, w):
        return self._triple(w, "weenie_properties_anim_part",
                            ["index", "animation_Id"],
                            "INSERT INTO `weenie_properties_anim_part` (`object_Id`, "
                            "`index`, `animation_Id`)")

    # ---- emotes --------------------------------------------------------------
    _ACTION_HEADER = (
        "INSERT INTO `weenie_properties_emote_action` (`emote_Id`, `order`, `type`, "
        "`delay`, `extent`, `motion`, `message`, `test_String`, `min`, `max`, `min_64`, "
        "`max_64`, `min_Dbl`, `max_Dbl`, `stat`, `display`, `amount`, `amount_64`, "
        "`hero_X_P_64`, `percent`, `spell_Id`, `wealth_Rating`, `treasure_Class`, "
        "`treasure_Type`, `p_Script`, `sound`, `destination_Type`, `weenie_Class_Id`, "
        "`stack_Size`, `palette`, `shade`, `try_To_Bond`, `obj_Cell_Id`, `origin_X`, "
        "`origin_Y`, `origin_Z`, `angles_W`, `angles_X`, `angles_Y`, `angles_Z`)")

    _STAT_ENUM = {
        "AwardLevelProportionalSkillXP": "Skill", "AwardSkillPoints": "Skill",
        "AwardSkillXP": "Skill", "InqSkillStat": "Skill", "InqRawSkillStat": "Skill",
        "InqSkillTrained": "Skill", "InqSkillSpecialized": "Skill", "UntrainSkill": "Skill",
        "DecrementIntStat": "PropertyInt", "IncrementIntStat": "PropertyInt",
        "InqIntStat": "PropertyInt", "SetIntStat": "PropertyInt",
        "InqAttributeStat": "PropertyAttribute", "InqRawAttributeStat": "PropertyAttribute",
        "InqBoolStat": "PropertyBool", "SetBoolStat": "PropertyBool",
        "InqFloatStat": "PropertyFloat", "SetFloatStat": "PropertyFloat",
        "InqInt64Stat": "PropertyInt64", "SetInt64Stat": "PropertyInt64",
        "InqSecondaryAttributeStat": "PropertyAttribute2nd",
        "InqRawSecondaryAttributeStat": "PropertyAttribute2nd",
        "InqStringStat": "PropertyString",
    }
    _AMOUNT_ENUM = {"AddCharacterTitle": "CharacterTitle",
                    "AddContract": "ContractId", "RemoveContract": "ContractId"}

    def emote_block(self, w, es):
        f = es.fields
        cat = f["category"]
        lines = ["", "INSERT INTO `weenie_properties_emote` (`object_Id`, `category`, "
                 "`probability`, `weenie_Class_Id`, `style`, `substyle`, `quest`, "
                 "`vendor_Type`, `min_Health`, `max_Health`)"]
        wc = f.get("weenie_Class_Id")
        wc_label = "" if wc is None else self._lbl(
            f, "weenie_Class_Id", self.lk.weenie_names.get(wc))
        style = f.get("style")
        sub = f.get("substyle")
        vt = f.get("vendor_Type")
        body = ("VALUES ("
                f"{w.class_id}, "
                f"{pad_left(cat, 2)}{_label('EmoteCategory', cat)}, "
                f"{pad_left(fmt_decimals_keep(f.get('probability'), 6), 6)}, "
                f"{fmt_plain(wc)}{wc_label}, "
                f"{('0x%08X' % style) if style is not None else ''}"
                f"{_label('MotionStance', style)}, "
                f"{('0x%08X' % sub) if sub is not None else ''}"
                f"{_label('MotionCommand', sub)}, "
                f"{sql_string(f.get('quest')) or ''}, "
                f"{fmt_plain(vt)}{_label('VendorType', vt)}, "
                f"{fmt_decimals_keep(f.get('min_Health'), 6)}, "
                f"{fmt_decimals_keep(f.get('max_Health'), 6)}"
                ");")
        lines.append(fix_null_fields(body))
        if es.actions:
            lines += ["", "SET @parent_id = LAST_INSERT_ID();", ""]
            lines += self.action_block(es.actions)
        return lines

    def action_block(self, actions):
        acts = sorted(actions, key=lambda a: a.get("order", 0))
        lines = [self._ACTION_HEADER]
        d6 = lambda v: fmt_decimals_keep(trim_negative_zero(v), 6)              # noqa: E731

        def line(i):
            a = acts[i]
            et = a["type"]
            etname = enum_get_name("EmoteType", et)
            motion = a.get("motion")
            cell = a.get("obj_Cell_Id")

            teleloc = ""
            if cell is not None and cell > 0:
                f6 = lambda v: fmt_f6(trim_negative_zero(v))               # noqa: E731
                teleloc = (" /* @teleloc 0x{:08X} [{} {} {}] {} {} {} {} */".format(
                    cell, f6(a["origin_X"]), f6(a["origin_Y"]), f6(a["origin_Z"]),
                    f6(a["angles_W"]), f6(a["angles_X"]), f6(a["angles_Y"]),
                    f6(a["angles_Z"])))

            stat, stat_label = a.get("stat"), ""
            if stat is not None and etname in self._STAT_ENUM:
                tgt = self._STAT_ENUM[etname]
                stat_label = f" /* {tgt}.{enum_to_string(tgt, stat)} */"

            amount, amount_label = a.get("amount"), ""
            if amount is not None and etname in self._AMOUNT_ENUM:
                tgt = self._AMOUNT_ENUM[etname]
                amount_label = f" /* {enum_to_string(tgt, amount)} */"

            sp = a.get("spell_Id")
            sp_label = "" if sp is None else self._lbl(
                a, "spell_Id", self.lk.spell_names.get(sp))
            wc = a.get("weenie_Class_Id")
            wc_label = "" if wc is None else self._lbl(
                a, "weenie_Class_Id", self.lk.weenie_names.get(wc))

            return ("@parent_id, "
                    f"{pad_left(a.get('order', 0), 2)}, "
                    f"{pad_left(et, 3)}{f' /* {etname} */' if etname else ''}, "
                    f"{fmt_decimals_keep(a.get('delay'), 6)}, "
                    f"{fmt_decimals_keep(a.get('extent'), 6)}, "
                    f"{('0x%08X' % motion) if motion is not None else ''}"
                    f"{_label('MotionCommand', motion)}, "
                    f"{sql_string(a.get('message')) or ''}, "
                    f"{sql_string(a.get('test_String')) or ''}, "
                    f"{fmt_plain(a.get('min'))}, {fmt_plain(a.get('max'))}, "
                    f"{fmt_plain(a.get('min_64'))}, {fmt_plain(a.get('max_64'))}, "
                    f"{fmt_plain(a.get('min_Dbl'))}, {fmt_plain(a.get('max_Dbl'))}, "
                    f"{fmt_plain(stat)}{stat_label}, "
                    f"{fmt_plain(a.get('display'))}, "
                    f"{fmt_plain(amount)}{amount_label}, "
                    f"{fmt_plain(a.get('amount_64'))}, {fmt_plain(a.get('hero_X_P_64'))}, "
                    f"{fmt_plain(a.get('percent'))}, "
                    f"{fmt_plain(sp)}{sp_label}, "
                    f"{fmt_plain(a.get('wealth_Rating'))}, "
                    f"{fmt_plain(a.get('treasure_Class'))}"
                    f"{_label('TreasureClass', a.get('treasure_Class'))}, "
                    f"{fmt_plain(a.get('treasure_Type'))}"
                    f"{_label('TreasureType', a.get('treasure_Type'))}, "
                    f"{fmt_plain(a.get('p_Script'))}{_label('PlayScript', a.get('p_Script'))}, "
                    f"{fmt_plain(a.get('sound'))}{_label('Sound', a.get('sound'))}, "
                    f"{fmt_plain(a.get('destination_Type'))}"
                    f"{_label('DestinationType', a.get('destination_Type'))}, "
                    f"{fmt_plain(wc)}{wc_label}, "
                    f"{fmt_plain(a.get('stack_Size'))}, "
                    f"{fmt_plain(a.get('palette'))}{_label('PaletteTemplate', a.get('palette'))}, "
                    f"{fmt_decimals_keep(a.get('shade'), 6)}, "
                    f"{fmt_plain(a.get('try_To_Bond'))}, "
                    f"{('0x%08X' % cell) if cell is not None else ''}{teleloc}, "
                    + ", ".join(d6(a.get(k)) for k in ("origin_X", "origin_Y", "origin_Z",
                                                       "angles_W", "angles_X", "angles_Y",
                                                       "angles_Z"))
                    + ")")

        lines += self._values(acts, line)
        return lines

    # ---- the whole file ------------------------------------------------------
    _DISPATCH = {
        "weenie_properties_int": "table_int",
        "weenie_properties_int64": "table_int64",
        "weenie_properties_bool": "table_bool",
        "weenie_properties_float": "table_float",
        "weenie_properties_string": "table_string",
        "weenie_properties_d_i_d": "table_did",
        "weenie_properties_position": "table_position",
        "weenie_properties_i_i_d": "table_iid",
        "weenie_properties_attribute": "table_attribute",
        "weenie_properties_attribute_2nd": "table_attribute_2nd",
        "weenie_properties_skill": "table_skill",
        "weenie_properties_body_part": "table_body_part",
        "weenie_properties_spell_book": "table_spell_book",
        "weenie_properties_event_filter": "table_event_filter",
        "weenie_properties_create_list": "table_create_list",
        "weenie_properties_book": "table_book",
        "weenie_properties_book_page_data": "table_book_page_data",
        "weenie_properties_generator": "table_generator",
        "weenie_properties_palette": "table_palette",
        "weenie_properties_texture_map": "table_texture_map",
        "weenie_properties_anim_part": "table_anim_part",
    }

    def write(self, w):
        self.unrendered = 0
        wt = enum_get_name("WeenieType", w.type)
        out = [f"DELETE FROM `weenie` WHERE `class_Id` = {w.class_id};", ""]
        out.append("INSERT INTO `weenie` (`class_Id`, `class_Name`, `type`, `last_Modified`)")
        out.append(fix_null_fields(
            f"VALUES ({w.class_id}, '{w.class_name}', {w.type}, "
            f"'{w.last_modified}') /* {wt} */;"))

        for table in TABLE_ORDER:
            if table == "weenie_properties_emote":
                for es in w.emotes:
                    out += self.emote_block(w, es)
                continue
            if not w.rows(table):
                continue
            out.append("")
            out += getattr(self, self._DISPATCH[table])(w)

        out.append("")
        return "\n".join(out)

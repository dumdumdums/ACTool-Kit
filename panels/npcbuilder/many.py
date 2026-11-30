"""The NPC Builder's "Many" tab: many NPCs like the one built in the panel, each with its
own name, WCID and quest name - the old NPC Factory rebuilt. The rules are
`core.npcmany`'s; this tab edits the batch, shows the copies before anything is written,
and writes them all or none.

Words on screen are for
someone who has never seen ACE's SQL.

Top to bottom: one line saying what the tab does; "Names" (a box, one name a line, or
"Number them instead" with "How many"); "Quest name pattern", only when the Actions tab gives
the NPC a quest; "Give each a new face"; the WCIDs in words; the copies as a table (#,
WCID, Name, Class name, Quest - the last only with a quest); the problems, one plain line
each; "Save all N" and the line saying what it did. With new faces, a row clicked shows
that copy's face on the 3D view (`many_view_face`).

**Where the work happens.** On the window thread, only while the tab is shown: the
batch is a few dataclasses, and the WCIDs a few hundred calls of `Projects.next_free`
at most. Nothing is read from disk but the NPCs and quests folders' file names.
"""
import os
import random

from PySide6.QtCore import QFile, Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QGroupBox, QHeaderView, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from core.fileact import FileRow
from core.pathsay import said as native
from core import emotefiles, npc, npcanekshay, npcaction, npcmany, npcplating, projectfolders, prompts
from core import projects as PJ
from core.roomy import Flow, loose

MANY_TAB = "Many"
HOLD_KEY = "npcbuilder.many"        # `Projects.hold`: the numbers of a batch not saved
MANY_PROMPT = "npcs.many"          # core/prompts.py: the save confirmation that can be turned off
INTRO = ("Many NPCs like the one built here, each with its own name, WCID and quest name. "
         "Nothing is written until \"Save all\".")
PATTERN_HELP = "{n} is the NPC's number in the batch, {name} its name without spaces."
FACE_TIP = ("Off: every NPC looks the same. On: the same race, sex, body, size, colours, plating and clothes, "
            "but a new face each, picked here, so what the table shows is what is saved. A part ticked "
            "\"Random feature on spawn\" stays so.")
FACE_HELP = "Click a row to see that NPC's face on the 3D view."
HEADERS = ("#", "WCID", "Name", "Class name", "Quest")
ROW_H = 22


class ManyTab:
    """The Many tab, mixed into the panel."""

    def _many_state(self):
        self.many_seed = random.randrange(1 << 30)     # the batch's faces: kept until a batch is saved
        self.many_pattern_of = None   # the NPC's quest name the pattern was started from
        self.many_last = None         # the last core.npcmany.Plan shown
        self.many_row = None          # the copy whose face the 3D view shows, or None
        self.many_yes = None          # a test answers the save's question here: (question) -> bool
        self.many_page = None
        self.many_saved = None        # the names of the batch last saved or let go

    # ---- the tab ---------------------------------------------------------------------
    def _many_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setSpacing(6)
        intro = loose(QLabel(INTRO, page))
        intro.setWordWrap(True)
        v.addWidget(intro)
        names = page                   # no box round it: its frame would make the tab wider than the Actions tab
        nl = v
        nl.addWidget(QLabel("<b>Names</b>", page))
        self.many_names = QPlainTextEdit(names)
        self.many_names.setPlaceholderText("One name per line")
        self.many_names.setToolTip("One name per line; blank lines are ignored.")
        self.many_names.setFixedHeight(self.many_names.fontMetrics().lineSpacing() * 6 + 12)
        self.many_names.textChanged.connect(self.many_refresh)
        nl.addWidget(self.many_names)
        row = QWidget(names)
        f = Flow(row, gap=4)
        self.many_numbered = QCheckBox("Number them instead", row)
        self.many_numbered.setToolTip("Each is the NPC's own name with its number after it: \"Guard 1\", "
                                      "\"Guard 2\" and so on.")
        self.many_numbered.toggled.connect(self.many_refresh)
        f.addWidget(self.many_numbered)
        self.many_count_label = QLabel("How many", row)
        f.addWidget(self.many_count_label)
        self.many_count = QSpinBox(row)
        self.many_count.setRange(1, 999)
        self.many_count.setValue(10)
        self.many_count.valueChanged.connect(self.many_refresh)
        f.addWidget(self.many_count)
        nl.addWidget(row)
        self.many_quest_box = QGroupBox("Quest name pattern", page)
        ql = QVBoxLayout(self.many_quest_box)
        self.many_pattern = QLineEdit(self.many_quest_box)
        self.many_pattern.setToolTip("Each NPC's quest name. " + PATTERN_HELP)
        self.many_pattern.textEdited.connect(self.many_refresh)
        ql.addWidget(self.many_pattern)
        help_ = loose(QLabel(PATTERN_HELP, self.many_quest_box))
        help_.setWordWrap(True)
        ql.addWidget(help_)
        v.addWidget(self.many_quest_box)
        self.many_faces_tick = QCheckBox("Give each a new face", page)
        self.many_faces_tick.setToolTip(FACE_TIP)
        self.many_faces_tick.toggled.connect(self._many_faces_toggled)
        v.addWidget(self.many_faces_tick)
        self.many_face_help = loose(QLabel(FACE_HELP, page))
        self.many_face_help.setWordWrap(True)
        v.addWidget(self.many_face_help)
        self.many_wcids = loose(QLabel("", page))
        self.many_wcids.setWordWrap(True)
        v.addWidget(self.many_wcids)
        self.many_table = QTableWidget(0, len(HEADERS), page)
        t = self.many_table
        t.setHorizontalHeaderLabels(HEADERS)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        t.setTextElideMode(Qt.ElideRight)
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(ROW_H)
        h = t.horizontalHeader()
        h.setStretchLastSection(False)
        h.setMinimumSectionSize(24)
        for c in range(len(HEADERS)):
            h.setSectionResizeMode(c, QHeaderView.Stretch)
        t.setMinimumHeight(ROW_H * 6)
        t.itemSelectionChanged.connect(self._many_row_picked)
        v.addWidget(t, 1)
        self.many_problems = loose(QLabel("", page))
        self.many_problems.setWordWrap(True)
        v.addWidget(self.many_problems)
        # "Save all N NPCs" is a row of File while this tab is shown
        self.many_save_btn = FileRow("Save all NPCs", page, self.save_many,
                                     tip="Write every NPC, and each one's quest files, into the current project. "
                                     "Never over a file; if any cannot be written, none is kept.")
        self.many_said = loose(QLabel("", page))
        self.many_said.setWordWrap(True)
        v.addWidget(self.many_said)
        self.many_page = page
        self.tabs.addTab(page, MANY_TAB)

    # ---- the batch -------------------------------------------------------------------
    def many_names_list(self):
        if self.many_numbered.isChecked():
            return npcmany.numbered(self.name.text(), self.many_count.value())
        return npcmany.names_from(self.many_names.toPlainText())

    def _many_shuffle(self):
        """How a copy's new face is picked: the panel's own Randomise, keeping a Gear
        Knight's body style (it is its plating, the same for all)."""
        if self._creature():
            return lambda f, rng: npcanekshay.randomise(self.race, f, rng)
        own_gk = npcplating.gear(self.race) and not self.donor()

        def shuffle(f, rng):
            g = npc.randomise(self.frace, self.fsex, f, rng)
            if own_gk:
                g = npc.fit(self.frace, self.fsex, dict(g, style=f["style"]))
            return g
        return shuffle

    def _many_quest_own(self):
        """The NPC's own quest name when its Does writes a quest, else ""."""
        r = npcaction.build(self.npc_action(), self.action_names)
        if r.quests and self.npc_action().get("wide"):     # its first quest's name, not its first row's
            return self.npc_action()["quest"]["name"]
        return r.quests[0].name if r.quests else ""

    def many_plan(self):
        """The batch as it would be saved now (core.npcmany.Plan), nothing written."""
        names = self.many_names_list()
        project, folder, why = npc.where_to(self.projects)
        if self.face is None or self.cat is None:
            why = why or "Read the dat and pick a race first."
        wcids, run = [], True
        if project is not None and names:
            want = min(len(names), npcmany.LIMIT)

            def next_free(taken):
                try:
                    return self.projects.next_free(project.name, taken, PJ.NPCS, by=HOLD_KEY)
                except Exception:          # noqa: BLE001 - no number
                    return None
            wcids, run = npcmany.free_numbers(next_free, want, npcmany.files_there(folder))
        quests_dir = projectfolders.folder_for(project, projectfolders.QUESTS) if project is not None else None
        faces = None
        if self.many_faces_tick.isChecked() and self.face is not None:
            faces = npcmany.faces(self.face, min(len(names), npcmany.LIMIT), self.many_seed, self._many_shuffle())
        return npcmany.plan(names, wcids, run, does=self.npc_action(), pattern=self.many_pattern.text(), face=self.face,
                            faces_=faces, quests_dir=quests_dir, base_quests=self.action_quests_base, where_why=why,
                            lookup_names=self.action_names)

    # ---- showing -----------------------------------------------------------------------
    def many_tab_changed(self):
        if self.many_page is None:
            return
        if self.tabs.currentWidget() is self.many_page:
            self.many_refresh()
        elif self.many_row is not None:
            self.many_row = None            # leaving the tab puts the NPC's own face back on the view
            self._refresh_all()

    def many_refresh(self, *_a):
        """Work the batch out again and show it: only while the tab is shown."""
        if self.many_page is None or self.tabs.currentWidget() is not self.many_page:
            return None
        numbered = self.many_numbered.isChecked()
        self.many_names.setEnabled(not numbered)
        self.many_count.setEnabled(numbered)
        self.many_count_label.setEnabled(numbered)
        own = self._many_quest_own()
        self.many_quest_box.setVisible(bool(own))
        if own != self.many_pattern_of:
            self.many_pattern_of = own
            self.many_pattern.setText(npcmany.pattern_from(own) if own else "")
        self.many_face_help.setVisible(self.many_faces_tick.isChecked())
        p = self.many_plan()
        self.many_last = p
        t = self.many_table
        keep = self.many_row
        t.blockSignals(True)
        try:
            t.setColumnHidden(4, not own)
            t.setRowCount(len(p.copies))
            for k, c in enumerate(p.copies):
                for col, text in enumerate((str(c.n), str(c.wcid) if c.wcid is not None else "none",
                                            c.name, c.class_name if c.wcid is not None else "", c.quest)):
                    cell = t.item(k, col)
                    if cell is None:
                        cell = QTableWidgetItem()
                        t.setItem(k, col, cell)
                    if cell.text() != text:
                        cell.setText(text)
                        cell.setToolTip(text)
            if keep is not None and keep < len(p.copies):
                t.selectRow(keep)
            else:
                t.clearSelection()
        finally:
            t.blockSignals(False)
        if keep is not None and keep >= len(p.copies):
            self.many_row = None
        self.many_wcids.setText(npcmany.wcid_words(p))
        self.many_wcids.setToolTip(self.many_wcids.text())
        lines = "\n".join(p.problems)
        self.many_problems.setText(lines)
        self.many_problems.setToolTip(lines)
        self.many_problems.setVisible(bool(lines))
        n = len(p.copies)
        self.many_save_btn.setText(f"Save all {n} NPCs" if n else "Save all NPCs")
        self.many_save_btn.setEnabled(p.ok)
        return p

    def _many_faces_toggled(self, _on):
        self.many_refresh()
        if self.many_row is not None:
            self._refresh_all()

    def _many_row_picked(self):
        rows = self.many_table.selectionModel().selectedRows()
        k = rows[0].row() if rows else None
        if k != self.many_row:
            self.many_row = k
            if self.many_faces_tick.isChecked():
                self._refresh_all()

    def many_view_face(self):
        """The face the 3D view shows: a copy's picked on this tab with new faces, else the NPC's own."""
        p, k = self.many_last, self.many_row
        if (self.many_page is not None and k is not None and p is not None and k < len(p.copies)
                and self.many_faces_tick.isChecked() and self.tabs.currentWidget() is self.many_page
                and p.copies[k].face is not None):
            return p.copies[k].face
        return self.face

    # ---- saving --------------------------------------------------------------------------
    # ---- unsaved work (core/unsaved.py): names typed on this tab and not saved -------------
    def many_unsaved(self):
        names = tuple(npcmany.names_from(self.many_names.toPlainText())) if self.many_page is not None else ()
        if not names or names == self.many_saved:
            return []
        return [f"{len(names)} NPC{'s' if len(names) != 1 else ''} on the Many tab, not saved"]

    def many_held_wcids(self):
        """The WCIDs of the batch on the tab while it is not saved: no other panel offers them
        (`Projects.hold`)."""
        if self.many_last is None or not self.many_unsaved():
            return ()
        return [c.wcid for c in self.many_last.copies if c.wcid]

    def many_save_unsaved(self):
        if not self.many_unsaved():
            return []
        n = len(npcmany.names_from(self.many_names.toPlainText()))
        if self.save_many():
            return []
        return [f"{n} NPCs on the Many tab: " + (self.many_said.text() or "not saved")]

    def many_discard(self):
        if self.many_page is not None:
            self.many_saved = tuple(npcmany.names_from(self.many_names.toPlainText()))

    def _many_say(self, text):
        self.many_said.setText(text)
        self.many_said.setToolTip(text)

    def _many_ask(self, question):
        """The one question before a batch is written; a test answers through `many_yes`.
        Asked only once every check has passed, nothing written over: it can be turned off
        (core/prompts.py)."""
        return prompts.ask(MANY_PROMPT, self, "NPC Builder", question,
                           instead=None if self.many_yes is None else (lambda: self.many_yes(question)))

    def save_many(self):
        """Write every NPC of the batch and each one's quest files, all or none. Returns the
        paths written ([] when nothing is)."""
        from core.dat import tailor
        from core import places as PL
        from core.weenie.sqlread import parse
        from core.weenie.sqlwrite import WeenieWriter
        if self.many_page is None:
            return []
        # the numbers worked out again from the files on disk, at the moment of Save:
        # a WCID another panel wrote since the plan was shown is passed by, and the question says so
        shown = [c.wcid for c in self.many_last.copies] if self.many_last is not None else None
        here = npc.where_to(self.projects)[0]
        if here is not None and hasattr(self.projects, "reread"):
            self.projects.reread(here.name)
        p = self.many_plan()
        moved = shown is not None and [c.wcid for c in p.copies] != shown and bool(shown)
        self.many_last = p
        if not p.ok:
            self._many_say("Not saved: " + (p.problems[0] if p.problems else "no NPCs to make."))
            return []
        project, folder, _why = npc.where_to(self.projects)
        qdir = projectfolders.folder_for(project, projectfolders.QUESTS)
        cid = self.look_file_id() if self.has_look_file() else 0
        nq = sum(len(c.quests) for c in p.copies)
        question = ((f"Some of the WCIDs shown are already used by files written since, so the next free "
                     f"ones are taken.\n\n" if moved else "")
                    + f"Write {len(p.copies)} new NPCs into project {project.name}?\n\n"
                    f"{npcmany.wcid_words(p)}\nInto {native(folder)}"
                    + (f"\nand {nq} quest file{'s' if nq != 1 else ''} into {qdir}" if nq else "")
                    + ("\nand one look file for all of them into the Template staging folder" if cid else "")
                    + ".\n\nNothing is written over.")
        if not self._many_ask(question):
            self._many_say("Not saved: nothing was written.")
            return []
        look_path, written = None, []
        try:
            if cid:
                cloth, note = self.look_file(cid)
                where = self.staging()
                if not where:
                    raise npcmany.ManyError("Not saved: set Folders ▸ Template staging folder for the look file.")
                if tailor.same_folder(where, self.places.get(PL.MOD)):
                    raise npcmany.ManyError("Not saved: the Template staging folder is the clothing mod's own, and "
                                            "the look file is never written where the server reads it.")
            writer = WeenieWriter(self.lookups, strict=False)

            def text_of(w):
                text = writer.write(w)
                if writer.write(parse(text)) != text:
                    raise npcmany.ManyError(f"Not saved: {w.name} would not read back the same (a fault in the "
                                            "toolkit).")
                return text
            files = npcmany.jobs(p, lambda c: self.make(c.wcid, cid or None, name=c.name, face=c.face, does=c.does),
                                 folder, qdir, text_of)
            if cid:
                look_path = tailor.save(where, cloth, note)
            written = npcmany.write_all(files)
        except npcmany.ManyError as err:
            self._many_say(str(err))
            return []
        except Exception as err:          # noqa: BLE001 - "not written", said
            self._many_say(f"Not saved: {err}")
            return []
        finally:
            if look_path and not written:
                try:
                    os.remove(look_path)
                except OSError:
                    pass
        self.projects.wrote(*written)              # the one door every save goes through
        es_said = emotefiles.said(emotefiles.sync_files(written, bin=lambda q: QFile.moveToTrash(q)))
        self.saved_path = written[0]
        self.saved_look = ((cid, self.name.text().strip(), self.race["id"] if self.race else None,
                            self.sex["id"] if self.sex else None) if look_path else None)
        said = f"Saved {len(p.copies)} NPCs in project {project.name}: {npcmany.wcid_words(p)} Into {native(folder)}"
        if nq:
            said += f"; {nq} quest file{'s' if nq != 1 else ''} into {qdir}"
        if look_path:
            said += (f"; one look file for all, {os.path.basename(look_path)}, staged: File \u25b8 Put NPC on server "
                     "puts it on the server")
        if es_said:
            said += "; " + es_said
        self._many_say(said + ".")
        self.saved.setText(said + ".")
        self.saved.setToolTip(said + ".")
        self.open_btn.setEnabled(True)
        self.many_seed = random.randrange(1 << 30)
        self.many_saved = tuple(npcmany.names_from(self.many_names.toPlainText()))
        self._refresh_who()
        self._refresh_put()
        self.many_refresh()
        return written

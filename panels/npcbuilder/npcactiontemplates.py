"""The Actions tab's quest templates: the Quest builder's own, seen from here.

There is **one library of quest templates**: the files of the templates folder's
`quest templates` folder (`core/encounter/questtemplates.py`), listed by the shared
`core.templatelist.TemplateList` and asked for their blanks by the same form
(`core/encounter/questblanks.py`). A template saved here opens in the Quest builder's list
and the other way about; nothing here is a second kind.

**Use a copy** (File ▸ "Quest from a template…", a row of File's Open section like
"Copy what an NPC does…", greyed while an NPC is open for editing as that is): the list in
a window of its own (the tab is full, and a list inside it would be a second long page),
then the one form. The tab edits one NPC, so the NPC blank is that NPC (no question: its
WCID on screen, as the template's `fill` needs a weenie there) and the creature blanks are
not asked (the tab has no creature boxes: it names what each creature carries and never
edits one). The items and rewards are asked, each with "Decide later" where the Quest
builder allows it, and the quest names the new quest will write are shown and checked as
it is typed against the project's quest files and Base ACE's quest names. The tab is then
filled as "Copy what an NPC does…" fills it (`set_action`), saying what it could not hold;
nothing is written until the NPC is saved.

**A template the tab cannot hold** is listed greyed, the reason on hover: one with
creatures that drop the item, or the item's pick-up timer, which are boxes of the Quest
builder alone.

**Save as template…** (a row of File's Save section while the tab holds a quest, greyed
with the reason otherwise) writes the tab's quest as `questtemplates.make` writes a
quest of the Quest builder - the same file in the same folder, after the name is asked -
so the Quest builder's list shows it. The NPC's WCID is the one on screen (a hint only,
as every blank's). It is the one write here besides the NPC's own save.
"""
import copy
import os
from types import SimpleNamespace

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QInputDialog, QLabel, QVBoxLayout

from core import baseace, filemenu, templateproject
from core import npcaction as D
from core.encounter import quests as Q
from core.encounter import questtemplates as QT
from core.encounter.questblanks import run_blanks
from core.fileact import FileRow
from core.roomy import loose
from core.templatelist import TemplateList

USE_TEMPLATE = "Quest from a template…"
SAVE_TEMPLATE = "Save as template…"
USE_TIP = ("Start the quest from a quest template, kept by Encounters' Quest builder or by Save as template: its kind, "
           "lines and numbers fill this tab, and you pick the items and rewards. The template is not changed; "
           "nothing is written until the NPC is saved.")
SAVE_TIP = ("Keep this quest as a template in your templates folder: its kind, lines, timers and numbers, with the "
            "items and rewards left as blanks to fill when it is used. The same templates the Quest builder lists.")
NEEDS_BOXES = ("It needs boxes only Encounters' Quest builder has (creatures that drop the item, or the item's "
               "pick-up timer): use it there.")


class NpcActionTemplates:
    """Mixed into the panel beside `NpcActionTab`."""

    def _templates_state(self):
        # the questions (a test puts its own answers here)
        self.template_chooser = self._choose_template      # () -> the path of a template, or None
        self.ask_blanks = self._run_blanks                 # (template, fixed) -> (name, picks) or None
        self.ask_template_item = lambda title: self._choose_item(title)    # -> WCID or None
        self.ask_template_name = lambda title, default="": (lambda got: got[0] if got[1] else None)(
            QInputDialog.getText(self, "Save as template", title, text=default))
        self._template_reads = {}      # (path, modified, size) -> why the tab cannot hold it ("" it can)

    def _action_template_rows(self, page):
        """The two rows of File: made with the tab's other rows (`_action_open_row`)."""
        self.template_use_btn = FileRow(USE_TEMPLATE, page, lambda: self.use_quest_template(), section="open",
                                        tip=USE_TIP)
        self.template_save_btn = FileRow(SAVE_TEMPLATE, page, lambda: self.save_quest_template(), section="save",
                                         tip=SAVE_TIP)

    # ---- Use a copy -------------------------------------------------------------------------
    def template_why(self, t):
        """Why the tab cannot hold template `t`, in words, or ""."""
        return NEEDS_BOXES if (t.droppers or t.item_timer) else ""

    def _template_blocked(self, path):
        """`TemplateList.blocked`: why the tab cannot hold the template at `path`, or ""."""
        try:
            st = os.stat(path)
            key = (path, st.st_mtime_ns, st.st_size)
        except OSError:
            return ""
        if key not in self._template_reads:
            try:
                why = self.template_why(QT.load(path))
            except (ValueError, OSError) as err:
                why = f"It cannot be read: {err}"
            self._template_reads = {k: v for k, v in self._template_reads.items() if k[0] != path}
            self._template_reads[key] = why
        return self._template_reads[key]

    def template_window(self):
        """The window with the Templates list: (the dialog, the list). Not shown here."""
        dlg = QDialog(self)
        dlg.setWindowTitle(USE_TEMPLATE.rstrip("…"))
        v = QVBoxLayout(dlg)
        head = loose(QLabel("Pick a quest template: its kind, lines and numbers fill the Actions tab, then you pick the "
                            "items and rewards. These are the templates of Encounters' Quest builder too. "
                            "Nothing is written."))
        head.setWordWrap(True)
        v.addWidget(head)
        lst = TemplateList(self.projects, templateproject.QUEST_FOLDER, ext=QT.EXT, noun="quest", edit=False,
                           parent=dlg)
        lst.blocked = self._template_blocked
        lst.refresh()                       # listed again, now with the greying
        lst.use.connect(dlg.accept)
        v.addWidget(lst, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close, dlg)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(460, 420)
        return dlg, lst

    def _choose_template(self):
        dlg, lst = self.template_window()
        self.template_dialog = dlg
        got = []
        lst.use.connect(got.append)
        return got[-1] if dlg.exec() == QDialog.Accepted and got else None

    def _template_names_taken(self):
        """What `questtemplates.taken` reads, as far as this tab knows it: the project's quest
        files and Base ACE's quest names (another quest's emotes are not read here)."""
        rows, _folder = self._quest_rows()
        return SimpleNamespace(rows=rows, base_quests=self.action_quests_base, quests=[])

    def _check_blanks(self, t, name, picks):
        """What stops the form's quest, in words: a name already used."""
        try:
            g = QT.fill(t, name, picks)
        except ValueError as err:
            return [str(err)]
        used = QT.taken(g, self._template_names_taken())
        return [f"Already used in the project or Base ACE: {', '.join(used)}. Give the quest another name."] \
            if used else []

    def _choose_blank(self, b):
        w = self.ask_template_item(f"For {b.label}")
        return None if w is None else (int(w), f"{self.action_names.get(int(w)) or 'WCID'} ({int(w)})")

    def _template_fixed(self, t):
        """{blank key: WCID} the form does not ask: the NPC being built (a number to fill the
        NPC blank with; the template's own when the NPC has none yet), and the creatures."""
        npc = self._template_npc() or t.blank(QT.NPC_KEY).was
        return {QT.NPC_KEY: npc, **{k: 0 for k in t.creatures}}

    def _run_blanks(self, t, fixed):
        return run_blanks(self, t, self._choose_blank, lambda name, picks: self._check_blanks(t, name, picks),
                          None, fixed, saved_by=filemenu.hint("Save NPC"))

    def _template_npc(self):
        """The WCID of the NPC the tab is for: the one open for editing, else the one on screen
        (None when it has none yet)."""
        if self.editing is not None:
            return int(self.editing.wcid)
        return int(getattr(self, "shown_wcid", None) or 0) or None

    def use_quest_template(self, path=None):
        """"Quest from a template…": the tab filled from a quest template, its blanks asked in one
        form, nothing written. The quest's name, or None (said why, on the line under the rows)."""
        if self.editing is not None:
            self._say_open(f"Already editing what {self.editing.label} does: \"Stop editing\" first.")
            return None
        if path is None:
            path = self.template_chooser()
        if not path:
            return None
        try:
            t = QT.load(path)
        except (ValueError, OSError) as err:
            self._say_open(f"The template could not be read: {err}")
            return None
        why = self.template_why(t)
        if why:
            self._say_open(f"The template \"{t.name}\" was not used: {why}")
            return None
        got = self.ask_blanks(t, self._template_fixed(t))
        if got is None:
            self._say_open("No quest was started.")
            return None
        name, picks = got
        try:
            g = QT.fill(t, name, picks)
        except ValueError as err:
            self._say_open(f"No quest was started: {err}")
            return None
        used = QT.taken(g, self._template_names_taken())
        if used:
            self._say_open(f"No quest was started: the quest name{'s' if len(used) != 1 else ''} {', '.join(used)} "
                           f"{'are' if len(used) != 1 else 'is'} already used in the project or Base ACE. Give it "
                           f"another name.")
            return None
        lost = self.set_action(g.does)
        said = [f"A new quest, {g.name}, from the template \"{t.name}\". Nothing is written until "
                f"{filemenu.hint('Save NPC')}."]
        later = [b.label for b in t.blanks if b.key not in t.creatures and not int(picks.get(b.key) or 0)
                 and b.key != QT.NPC_KEY]
        if later:
            said.append(f"Left for later: {', '.join(later)}.")
        if t.creatures:
            said.append("This tab has no creatures to pick: it names what each one carries, under the quest.")
        foot = QT.mention_words(t)
        if foot:
            said.append(foot)
        if lost:
            said.append("The tab cannot show all of it, so these are not carried: " + "; ".join(lost) + ".")
        self._say_open(" ".join(said))
        return g.name

    # ---- Save as template ---------------------------------------------------------------------
    def template_save_blocked(self):
        """Why "Save as template…" cannot be used now, in plain words, or ""."""
        d = self.does
        if d["mode"] != D.QUEST:
            return "This NPC does not give a quest: choose \"Gives a quest\" first."
        if not D.quest_name(d["quest"]["name"]):
            return "Give the quest a name first."
        if self._template_npc() is None:
            return "The NPC has no WCID yet (a template keeps the NPC as a blank, named by its WCID): see the WCID line."
        return ""

    def _template_update(self):
        why = self.template_save_blocked()
        self.template_save_btn.setEnabled(not why)
        self.template_save_btn.setToolTip(f"{SAVE_TEMPLATE}: {why}" if why else f"{SAVE_TEMPLATE}: {SAVE_TIP}")

    def template_graph(self):
        """The quest on the tab as the Quest builder holds one (`questtemplates.make` reads that)."""
        d = copy.deepcopy(self.does)
        return Q.QuestGraph(name=D.quest_name(d["quest"]["name"]), npc=self._template_npc(), does=d)

    def _template_rows(self):
        """{folded name: core.questevent.Quest} of the project's quest rows and Base ACE's, for a
        template of a quest in lists (`questtemplates.make`'s `rows`)."""
        try:
            lib = baseace.library()
            out = dict(Q.base_quest_rows(lib)) if lib is not None else {}
        except Exception:                       # noqa: BLE001 - no library: the project's rows alone
            out = {}
        out.update(self._quest_rows()[0])
        return out

    def save_quest_template(self):
        """"Save as template…": the quest on the tab, as it is now, kept in your templates folder's
        quest templates under a name he gives - the same file the Quest builder writes."""
        why = self.template_save_blocked()
        if why:
            self._say_open("Not saved as a template: " + why)
            return None
        g = self.template_graph()
        name = self.ask_template_name("Save the quest shown as a template. Its name:", g.name)
        if not name or not name.strip():
            self._say_open("Nothing was saved.")
            return None
        npc = g.npc
        label = (lambda w: self.name.text() if w == npc else self.action_names.get(w, ""))    # noqa: E731
        project = self.projects.current_project()
        try:
            t = QT.make(g, name, label, project=project.name if project is not None else "",
                        rows=self._template_rows())
            path, tpl = templateproject.save_file(self.projects, templateproject.QUEST_FOLDER, QT.file_name(name),
                                                  QT.to_text(t))
        except (QT.TemplateRefused, templateproject.TemplateError) as err:
            self._say_open(f"Not saved as a template: {err}" if isinstance(err, QT.TemplateRefused) else str(err))
            return None
        blanks = [b.label for b in t.blanks]
        self._say_open(f"Saved as the template \"{t.name}\" in {tpl}: {os.path.basename(path)}. It keeps the "
                       f"quest's kind, replies, lines, timers and numbers; {', '.join(blanks)} are blanks to fill "
                       f"when it is used. The quest here is unchanged.")
        return path

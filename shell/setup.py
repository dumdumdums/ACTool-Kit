"""The first-run window: where the client's dats, the server's content folder and the
clothing mod are, in one small window (`core/places.py`, "The first-run prompt").

Three rows, each a folder with Browse and what was found by itself already filled in,
a short grey line under each saying what the folder is (`NOTES`), and one tick for the
template staging folder. "Skip for now" is always there. It only gathers what he chose: `Places.apply_setup` sets it, and nothing here touches the disk.
Part of the shell, so no panel's code is imported for it.
"""
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QGridLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout)

from core import theme

# the short grey line under each box, by the row's key
NOTES = {"dats": "Where the game is installed. Found by itself when it can be.",
         "content": "Where your new content is saved: the folder your ACE server reads its "
                    "custom content from.",
         "mod": "Only if the server runs the CustomClothingBase mod."}

# the command behind the content folder, for the tooltip (ACE's own name for the setting)
CONTENT_COMMAND = ("ACE's content_folder setting. In game, /fetchstring content_folder shows "
                   "the folder it names.")

ROWS = (("dats", "Client dat folder",
         "The folder of the client's dats: client_portal.dat, client_cell_1.dat and "
         "client_highres.dat are found in it by what they hold."),
        ("content", "Server content folder",
         "The folder your ACE server reads its custom content from (ACE's content_folder "
         "setting), for example C:\\ACE\\Server\\Content. Projects are made inside it. "
         "In game, /fetchstring content_folder shows it."),
        ("mod", "Clothing mod folder (optional)",
         "The CustomClothingBase mod's folder. Only read; leave it empty if you do not use the mod."))


class SetupDialog(QDialog):
    def __init__(self, parent, suggested, ask_folder):
        super().__init__(parent)
        self.setWindowTitle("Set up folders")
        self.ask_folder = ask_folder
        lay = QVBoxLayout(self)
        intro = QLabel("Point the toolkit at the client and the server. Anything left empty can "
                       "be set later in the Folders menu.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        grid = QGridLayout()
        self.edits = {}
        self.notes = {}
        for row, (key, label, tip) in enumerate(ROWS):
            name = QLabel(label)
            name.setToolTip(tip)
            edit = QLineEdit(suggested.get(key, ""))
            edit.setToolTip(tip + ("\n" + edit.text() if edit.text() else ""))
            edit.setCursorPosition(0)     # the start of a long path shows, not its end
            edit.setPlaceholderText("Not found by itself: Browse")
            browse = QPushButton("Browse…")
            browse.clicked.connect(lambda _=False, k=key, t=label: self._browse(k, t))
            note = QLabel(NOTES[key])
            note.setWordWrap(True)
            if key == "content":
                note.setToolTip(CONTENT_COMMAND)
            theme.secondary(note)
            grid.addWidget(name, row * 3, 0, 1, 2)
            grid.addWidget(edit, row * 3 + 1, 0)
            grid.addWidget(browse, row * 3 + 1, 1)
            grid.addWidget(note, row * 3 + 2, 0, 1, 2)
            self.edits[key] = edit
            self.notes[key] = note
        lay.addLayout(grid)
        self.staging = suggested.get("staging", "")
        self.keep = QCheckBox("Keep templates in " + _documents_name(self.staging))
        self.keep.setToolTip("Templates you save wait in this folder until you put them on the "
                             f"server. Made now, on OK: {self.staging}")
        self.keep.setChecked(True)
        lay.addWidget(self.keep)
        box = QDialogButtonBox()
        self.ok = box.addButton(QDialogButtonBox.Ok)
        self.skip = box.addButton("Skip for now", QDialogButtonBox.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def _browse(self, key, title):
        # opens where the box points, else in the user's Documents (not the toolkit's folder)
        start = self.edits[key].text() or QStandardPaths.writableLocation(
            QStandardPaths.DocumentsLocation)
        got = self.ask_folder(title, start)
        if got:
            self.edits[key].setText(got)

    def values(self):
        """What he chose: the keyword arguments of `Places.apply_setup`."""
        out = {k: e.text().strip() for k, e in self.edits.items()}
        out["staging"] = self.staging if self.keep.isChecked() else ""
        return out


def _documents_name(path):
    """"Documents\\ACToolkit\\staging" from the whole path, for the tick's words."""
    parts = [p for p in path.replace("\\", "/").split("/") if p]
    return "\\".join(["Documents"] + parts[-2:]) if len(parts) >= 2 else path

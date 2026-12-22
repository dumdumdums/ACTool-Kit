# AC Toolkit

A standalone editor for Asheron's Call server content: the weenie `.sql` files an
[ACEmulator](https://github.com/ACEmulator/ACE) server imports, and the client's `.dat`
files. Written in Python with PySide6 (Qt for Python); PySide6 is its only dependency.

It is meant to be used together with the
[AC Toolkit Decal plugin](https://github.com/dumdumdums/ACTool-Kit-Decal-Plugin), which
runs inside the game client and works with the toolkit's projects.

Many thanks to Spigot and Xenocide

## What it does

The window is laid out like a code editor. An icon bar on the left switches the left pane
between **Content** (the Explorer: the current project's weenies, landblocks, quests, events,
recipes and the rest, by folder), **Library** (base ACE's own content, read-only, to look at
or copy from), **Search** and **GitHub**. Whatever you open is a tab in the middle, and a
Problems list along the bottom says what is wrong with the tab shown.

- **Home**: the project you are on at a glance, what is left to do in it, and a search.
- **Plan**: list the weenies a project will need, with names, WCIDs and what each starts from, then make them and see what is still to do.
- **Project**: keep track of which folders and WCID ranges belong to which project, and find numbers used twice.
- **GitHub for projects** (off until you turn it on): sign in through your browser, upload a project to a repository of your own, get the latest, and look through its history and restore an earlier version.
- **Weenies**: open, edit and save weenie `.sql` files, with a 3D look at the weenie, its emotes as an outline or as EmoteScript, and its SQL as text.
- **VS Code, docked** (Windows, where VS Code is installed): a weenie's SQL tab and its Emotes tab's Script view can each show your own VS Code in place of the toolkit's box, editing the same text.
- **Icon Editor**: browse the icons and textures in the client's portal dat, and compose new ones.
- **Appearance editor**: look at any Setup or model from the dat in 3D; swap a part's model and try textures on it.
- **NPC**: make the look of an NPC of any race (body, face, colours) and save it as a new NPC in the current project.
- **Recipes**: crafting, meaning what happens when one item is used on another: the roll, what is made and destroyed, the requirements and the changes.
- **Scripted fight**: make a whole fight from a form (its waves, the boss, what each creature does and when, how it ends and resets), or read a folder as one fight: what spawns what, who sends and hears each signal, and the events.
- **Quest**: a quest on one page: its NPC, what it asks for, its timer and its rewards.
- **Quest rows and events**: make or edit a quest row or an event row and save the `.sql` to import.
- **Landblock editor**: a dungeon's floor plan from the cell dat, with the landblock instances and generator rows placed on it; place, move and turn them, and save them as ACE writes them.
- **Batch maker**: make many copies of one weenie, each with its own WCID and the numbered parts of its text counted up.
- **Search**: find a weenie by name or WCID, or the weenies in a folder that have, or lack, a property, or whose value for it is a given number, name or text.
- **Treasure tables**: build or edit a wielded-treasure table or a death-treasure row, and see each chance as ACE rolls it.

Base ACE data (the stock world's weenies, recipes, landblocks and names) ships with the
program, so every tab can look things up without you having the world database.

The toolkit goes online for two things only, each off until you turn it on and then only
when you press its button: GitHub for projects, and checking for Base ACE updates.

## Installing

Windows only for now. Download one of these from the [Releases](../../releases) page.

**The installer**, `AC Toolkit <version> Setup.exe`:

1. Run it. It installs for your own user only and needs no administrator rights, into `%LOCALAPPDATA%\Programs\AC Toolkit`.
2. It adds a Start menu entry and, ticked by default, a desktop shortcut.
3. To remove it, use Apps in Windows Settings.

**Or the zip**, `AC Toolkit <version> Windows.zip`:

1. Unzip it anywhere.
2. Run `AC Toolkit.exe`. Nothing else needs installing.

Neither is code-signed, so Windows SmartScreen may say "Windows protected your PC".
Click "More info", then "Run anyway".

Several tabs draw in 3D and need working OpenGL.

### Running from source

Needs Python 3.10 or newer and PySide6 6.10.1 or newer (6.10.1 is the first release
that installs on Python 3.14).

```
pip install -r requirements.txt
python app.py
```

## What it needs from you

- **The client's dat files** (`client_portal.dat`, and `client_cell_1.dat` for the Landblock editor), from your own Asheron's Call client install. The program looks in the usual install folders and otherwise asks you to browse. The dat files are never copied or shipped.
- **Your server's content folder**, the folder of `.sql` weenies, events, quests and landblocks your ACEmulator server imports, which you open as a project.

## Licence

AC Toolkit is free software under the GNU Affero General Public License, version 3.
See `LICENSE`.

Copyright (C) 2026 hablahblah

## Credits

- [ACEmulator](https://github.com/ACEmulator/ACE) (ACE, AGPL-3.0): the server whose formats, enums and rules this toolkit follows; the generated enum tables and the SQL and emote formats come from its source.
- [ACE-World-16PY](https://github.com/ACEmulator/ACE-World-16PY) and [ACE-World-16PY-Patches](https://github.com/ACEmulator/ACE-World-16PY-Patches) (world data), and [ace-world](https://github.com/ACEmulator/ace-world): the stock weenies, recipes, landblocks and names in the shipped tables. `core/data/base ace library NOTICE.txt` names the commits.
- OptimShi's CustomClothingBase mod: the clothing JSON format and part names the Appearance editor and NPC Builder write.
- GoArrow: the dungeon names in `core/data/dungeon names from GoArrow.json`.
- ACViewer: the particle and effect behaviour the 3D views follow.
- The Gear Knight Creator: the colour, plating and saved-look behaviour the NPC Builder follows.
- [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/) and Qt (LGPL).

Asheron's Call is a trademark of its owners. AC Toolkit is not affiliated with
Turbine or Warner Bros.

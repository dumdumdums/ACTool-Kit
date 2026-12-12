AC Toolkit v0.10.0

The toolkit is meant to be used together with the AC Toolkit Decal plugin:
https://github.com/dumdumdums/ACTool-Kit-Decal-Plugin

## The window is rebuilt

- The window is laid out like a code editor: an icon bar on the left, an Explorer of the current project's content, tabs in the middle, and a bottom dock with Problems, SQL Preview and Activity.
- Everything opens as a tab of its own: a weenie, a landblock, a recipe, a treasure table, a quest, a quest row, an event, a scripted fight, AoE hot spots, Dereth Surface, an EmoteScript file, a new or saved NPC, the Appearance editor and the Icon Editor. The old list of whole panels is gone.
- A weenie's tab has an Inspector, its References, Undo and Redo (the last 200 steps), and its emotes as Script or Outline. The Batch maker and the Icon Editor are headings of the weenie's tab.
- The Library pane shows base ACE's weenies, recipes, landblocks, quests, events, treasure tables, outdoor spawns, spells, icons and models, read-only, with Make project copy; it also shows other projects, other folders and templates.
- The Search pane finds a weenie by name or WCID, or by property, with the results in the bottom dock.
- New weenie, Duplicate and Rename windows; Ctrl+N opens a New tab; File ▸ Open a file… opens any kind.
- Saved views (View ▸ Saved views), and a tab can be popped out into a window of its own.
- Back and forward through the tabs, as in a browser.
- Night is a dark purple theme, with clearer tick boxes, radio buttons and greyed words.

## New

- VS Code docked (Windows, where VS Code is installed): a weenie's SQL tab and its Emotes tab's Script view can each show your own VS Code in place of the toolkit's box, with an Always tick.
- GitHub pane: a Getting started list, Get a project from GitHub…, Attach into a project that already has files, and picking a repo from a list.
- Landblock editor: a Traps heading (shots down a hall or in four directions, a switch, a pressure plate, a hot spot), the landblock's whole file as SQL beside the map, Copy /loc from a right click, reach circles for hot spots and plates, and cells past a landblock's count hidden.
- Outdoor spawns and Spell tabs.
- Explorer ▸ Clothing mods, Events, Quests, Quest rows, Recipes, Treasure tables, Scripted fights and EmoteScript files.
- Appearance editor: armour shown on every body, swaps kept across bodies, Explorer and Model library tabs over the left pane, templates copied to and used from the templates folder, and Save puts the look on the weenie you came from.
- NPC Builder: a saved NPC's look is read back, Save asks before going over a changed file, and "Edit in NPC Builder" on library NPCs.
- Treasure tables: the kinds explained, and Add item, New set and Remove on a set's heading.
- AoE hot spots: signals written per project, and a warning for WCIDs outside the project's ranges.
- Save renames a weenie's file when its WCID or Name changes.
- Moving a project into the server's content folder in one click.

## Fixed and faster

- Starting the window reads a project's folders once and opens no unchanged file; the Explorer's tree is built far fewer times.
- Saving retries for about a second while Windows says a file is in use, and readers let go of a file as soon as it is read.
- Every property cell is checked for what it takes, and says why when a value is refused.
- A backwards WCID range is refused where it is typed.
- The property adder lists its matches in property-number order.
- Models are no longer drawn see-through after one with a see-through texture.
- A texture swapped onto a part is drawn in the colours the game gives it.
- GeneratorStartTime and GeneratorEndTime are read as times, no longer as an armour type.
- The quest builder no longer stops the NPC Builder opening on Python older than 3.12.
- Dialog buttons are plain words, and every question window's warning sign follows the theme.
- Many smaller fixes to wording, layout and saving across every tab.

"""The id a new recipe is offered, and the line saying whose range it came from or why there is
none. No Qt.

Moved here from the Recipes panel (`RecipePanel.next_id`, step 9 of the window's rebuild) so the
New recipe window, which the shell opens (`core/recipe/recipenew.py`), offers the very id and words the
panel offers: the shell imports no panel's code. The panel's `next_id` asks this.

The current project's next free recipe id when it has recipe id ranges with room (skipping every id
a project's file, base ACE, the folder read and the stock library use: `Projects.next_recipe_id`),
else one past the highest of the folder read and of the stock recipes; "" when neither is in hand.
"""


def recipe_hardcoded(rid):
    from core.projects import recipe_hardcoded as hard      # not at import: core.projects reads core.weenie.index
    return hard(rid)


def plain_next_id(scanned_ids, lib):
    """One past the highest of the recipe ids read (`scanned_ids`) and the stock library's, as text,
    or "" with neither."""
    top = list(scanned_ids or ())
    if lib is not None and lib.entries:
        top.append(lib.highest())
    if not top:
        return ""
    got = max(top) + 1
    while recipe_hardcoded(got):          # an id ACE's own code loads by number is never offered
        got += 1
    return str(got)


def next_id(projects, name, scanned_ids, lib):
    """(the id offered, as text; `id_note`, the line saying whose range it came from or why not).
    `name` is the current project's name or None; `scanned_ids` the ids of the recipe files read
    (the folder the recipe open is in, or the project's recipes folder); `lib` the stock library
    (`core.recipe.library.Library`) or None while it is being read."""
    text, id_note = plain_next_id(scanned_ids, lib), ""
    project = projects.registry.find(name) if projects is not None and name else None
    if project is None:
        if not name:
            id_note = ("No project is chosen: the id is one past the highest recipe "
                       "id in use (ACE's own included).")
        return text, id_note
    if not project.recipe_ranges:
        top = lib.highest() if lib is not None and lib.entries else 0
        if top and text == str(top + 1):
            above = f"one past ACE's highest ({top})"
        else:                         # the folder read has a higher one, or ACE's are not read yet
            above = "one past the highest in use" + (f" ({int(text) - 1})" if text else "")
        id_note = (f"No recipe id range in this project, so the id is {above}. To give the project its own: on the "
                   f"Project tab, under Ranges, choose Recipe ids and press Add a "
                   "range….")
        return text, id_note
    taken = set(scanned_ids or ())
    if lib is not None:
        taken |= {e.id for e in lib.entries}
    got = projects.next_recipe_id(project.name, taken)
    if got is None:
        id_note = f"{project.name}'s recipe id ranges are full."
        return text, id_note
    held = [r for n, r in projects.recipe_range_of(got) if n == project.name]
    id_note = (f"{got} is the next free id in {project.name}'s recipe id range"
               + (f" {held[0].text()}." if held else "."))
    return str(got), id_note

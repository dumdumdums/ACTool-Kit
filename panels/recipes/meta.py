"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, INSPECTOR, MIDDLE, Part

PANEL = PanelSpec(
    id="recipes",
    title="Recipes",
    blurb="Crafting: what happens when one item is used on another - the roll, what "
          "is made and destroyed, the requirements, the changes, and which items it "
          "works on",
    order=50,
    entry="panels.recipes.recipetab:build",      # the registry wants one; only the parts are made (`parts`)
    requires=("lookups",),
    uses=("baseace", "filemenu", "handoff", "projects", "unsaved"),
    # step 9 of the window's rebuild, piece 1: the Recipe tab; step 14 took out the whole panel's code and its row
    # in the panel list
    parts=(
        # Explorer ▸ Recipes (from core): the project's recipes by skill, each a Recipe tab
        Part(CONTENT, "Recipes", "core.recipe.reciperows:RecipeFolder"),
        Part(MIDDLE, "Recipe", "panels.recipes.recipetab:build"),
        Part(INSPECTOR, "Inspector"),
    ),
)

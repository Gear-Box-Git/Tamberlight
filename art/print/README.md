# Printed paper

Every notice, poster, instruction card, note and book spine in the game is a sheet from here. Never draw bars or
leave a card blank to stand for writing: `tools/check/print/bars.py` finds those and CI fails.

| File | What it is |
|---|---|
| `pages/*.html` | The sheets: words and drawings. One `<section class="s" id="name" data-size="WxH">` each, in millimetres |
| `pages/style.css` | Paper colours, type and handwriting |
| `build.py`, `render.cjs` | Draw the pages and pack each set into one picture, `client/assets/print/<set>.png` |
| `sets/<set>.json` | Where each sheet is in that picture, its size, paper colour and words. Built, do not edit |
| `sheet.py` | The paper as a mesh: thin, slightly curled, pinned or taped, with a soft shadow |

## Add or change a sheet

1. Write it in a page. 1 CSS pixel is half a millimetre. Nothing under 13 px; reading text 18 px or more.
   The words are enlarged to fill the sheet by themselves, unless it holds an element of class `fill`.
   `data-px` is dots per millimetre: 2 as standard, 1.5 for large signs, 1.2 for pictures.
2. `python -m art.print.build --look <set> /tmp/look`, and look at the picture. It stops if anything is off the sheet or too small.
3. `python -m art.print.build <set>` (needs node with Playwright), then rebuild the models that use the set.
   Sheets move about in the picture when one is added, so **every** model using that set must be rebuilt.

Facts must be the game's own: prices from `data/market`, fines from `data/law`, people from `data/characters`,
burn times from the map. Do not print the later chapters of `data/stories/HISTORY.md`; they are the story's to tell.
Two places should not hang the same notices.

## Hang it

- Ships: `shipkit.print.printed("tern", "routes", hold="four")`, facing -Y with the wall at y = 0. `spine()` for books.
- Places: `mesh.printed("places", "name", at=(x, y, z), rot=ry(90), hold="tape")`, facing +Z before `rot`.

The model only names the materials `print_<set>` and `print_shadow`. `client/print/print_paper.gd` puts one shared
material on every copy, so a whole set costs one picture and one draw call for each mesh it hangs in, plus one for the shadows.

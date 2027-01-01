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
   For a new set, run Godot's `--import`, set `compress/mode=2`, `mipmaps/generate=true` and `detect_3d/compress_to=0`
   in its `.png.import`, and import again.
   Sheets move about in the picture when one is added, so **every** model using that set must be rebuilt.

Facts must be the game's own: prices from `data/market`, fines from `data/law`, people from `data/characters`,
burn times from the map. Do not print the later chapters of `data/stories/HISTORY.md`; they are the story's to tell.
Two places should not hang the same notices.

## The sets

One set for each ship or place, so that changing one never moves another's sheets. Names and sizes are in `sets/<set>.json`.

| Set | Holds | Made for |
|---|---|---|
| `tern` | board, cards, labels, posters, book spines | the Tern |
| `gannet` | ward notices, thank-you letters, the crew's rules | the Gannet |
| `commons` | 20 notices, five drawn posters `p_*` at 1000 x 700 | the Commons hall |
| `drudge` | shift rota and plates | the Drudge and small Harrow ships |
| `ostrell` | stores tags `tag_01` to `tag_24`, `patience_names` | Ostrell ships, lockers and the memorial |
| `nocturne` | book spines `spine_01` to `spine_16` | the Nocturne |
| `harrow` | ten job slips for any yard, three more for each of six places | `hp_job_board_*`, one board for each place |
| `patchwork` `burrow` | job slips and notices for one board | `pw_job_board`, the Burrow's board |
| `stackhouse` | job slips `s_*`, a card for each box `box_a1` to `box_c12` | `sk_jobboard`, `sk_boxmap` |
| `vantry` | job slips, `v_menu` | the street's board, Oda's |
| `lantern` | drawer labels `seed_01` to `seed_88`, five notices | `ld_seed_shelf`, the domes |
| `goods` | labels for tins, jars, bottles, packets, boxes and crates; the forms on counters | everything in `art/places/vantry/goods.py`, so every place whose shelves use it |
| `corrin` | dock notices `c_*`, notes for the flat `f_*` | the Corrin hangar and Flat 07 |
| `workshop` | clipboard forms, a pump drawing, a licence, a photograph | shared benches and shelves (`kits/props.py`) |
| `forms` | 19 forms for `props.clipboard("name")`, `sick_chart`, book spines `cottage_1` to `cottage_4` | stations of every builder |
| `windfall` | `geysers`, a wall chart, 1700 x 1100 | Windfall |
| `fire` | `bottle`, the label round the fire bottle | every ship's wall, and the one people carry |

## Hang it

- Ships: `shipkit.print.printed("tern", "routes", hold="four")`, facing -Y with the wall at y = 0. `spine()` for books.
- Places: `mesh.printed("vantry", "v_water", at=(x, y, z), rot=ry(90), hold="tape")`, facing +Z before `rot`.
- A label bent round a bottle in a ship: `shipkit.print.round_label("fire", "bottle", r, z0)`, facing -Y.
- A label stuck on a tin or a box, without pins or shadow: `goods.label()` and `goods.label_round()` in `art/places/vantry/goods.py`.

The model only names the materials `print_<set>` and `print_shadow`. `client/print/print_paper.gd` puts one shared
material on every copy, so a whole set costs one picture and one draw call for each mesh it hangs in, plus one for the shadows.

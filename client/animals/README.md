# Animals on screen

`Animal.create(kind)` returns a node for `dune_grazer`, `pack_hunter`, `cave_crab`, `ice_eel`, `gas_drifter` or `sill_giant`, or **null while animals are switched off**. Two switches, both off until build step 7:

- Client: project setting `tamberlight/animals/enabled` (missing means false).
- Server: `enabled` in `data/animals/wildlife.ron`.

To show one: add the node, call `Game.follow(id, node)`, and pass every new state to `node.show_state(...)`. It takes the fields of `Visible` in `crates/tl-animals`: `act`, `act_for`, `speed`, `slip`, `climb`, `turn`. The node picks the clip, blends turning and paces each gait by the true speed, so feet stay put and nothing plays backwards.

Signals: `cue(what)` for sounds and effects (`voice`, `hit`, `gas`, `ice_falls`), `stepped(foot, at)` for footsteps and dust. `foot_at(foot)` gives the ground contact point.

**Test:** `godot --headless --path client -s res://animals/tests/run.gd`, about 5 seconds, or add `-- cave_crab` for one. It plays every gait at three speeds and five amounts of turn, and every change of clip at the start, middle and end.

**Models** come from `art/animals`: `python build.py [names]` with Blender's `bpy`, numpy, scipy, scikit-image and pillow. `--fast` makes small pictures for trying things out. It writes the `.glb`, its pictures in `tex`, and a `.json` with each clip's speed, turn, contact points and events. All of it is made by the scripts; nothing comes from outside.

**Skin:** `skin.gdshader` draws every animal. Its numbers come from `look` in the `.json`, which the art scripts write. The painted pictures give colour and form; the tiling ones in `grain` (made by `art/animals/grain.py`) add relief that holds up at half a metre. Eyes are drawn by the shader; `animal.gd` moves and shuts them. The model carries extra data for this in `UV2`, `CUSTOM0` and `CUSTOM1`, described in the shader.

**Pictures:** `demo/run_demo.sh [names]` makes close-ups and one row for every clip, in a throwaway project. `demo/run_demo.sh test [names]` runs the test there, without importing the whole client.

The jaws are modelled open, so that there is a mouth inside, and every clip shuts them (`gape` in `kit.py`).

Keep these when a model is imported again: `animation/fps=60` and `optimizer/enabled` false in the `.glb.import` files. Godot's defaults (30, and dropping keys) make feet slide.

The clips themselves are checked by `cargo test -p tl-animals`, which reads the `.glb` files.

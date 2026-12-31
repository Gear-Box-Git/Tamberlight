# Gear models

Python scripts that build the hand tool, guns, parts and armour, and export them to `client/assets/gear`.

```sh
venv/bin/pip install bpy==5.3.1 pillow
venv/bin/python art/gear/textures.py   # surface textures, only when they change
venv/bin/python art/gear/tool.py       # one model
```

- `kit.py` has the shapes. Build with the muzzle along +Y and Z up; Godot then sees it pointing along -Z.
- Models hold material *names*. `client/gear/gear_look.gd` says what each one looks like, and takes paint colours, wear and dirt.
- Moving pieces are separate nodes: `trigger`, `mode_lever`, `bolt`, `drum`, `mag`. Empties mark hands (`hand_right`, `hand_left`), `muzzle` or `nozzle`, and part places (`mount_*`).
- To look at a model: `godot --path client -s res://gear/dev/shot.gd -- out.png tool/dray_hand_tool.glb,60,10`.

`GUNS.md` says how a gun model is laid out. `guns_<maker>.py` builds each maker's guns, `parts.py` the parts and `thrown.py` the thrown things and blades.

`cargo.py` builds the parcel and mail sack into `client/assets/cargo`, where `CargoCrate` (client/ships/cargo_crate.gd) finds them. The freight crate is in `art/ships/crate`.

`ARMOUR.md` says how armour is laid out. `armour_<maker>.py` builds each maker's sets on `worn.py`. After changing any, run `check_armour.py`, which needs `stand_in.py` run once first, and `check_worn.py`.

In the game, `GunModel` shows a gun with its parts and moving pieces, and `ArmourModel.wear` hangs armour on a skeleton. Their tests are in `client/gear/tests`.

Rules for the hand tool are in `crates/tl-gear/src/tool.rs`, and its numbers in `data/gear/tool.ron`.
Guns, parts, blades, thrown things and armour are data in `data/gear`, with their rules in the other modules of `tl-gear`. Nothing in the game uses them before step 4.

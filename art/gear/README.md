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

Rules for the hand tool are in `crates/tl-gear/src/tool.rs`, and its numbers in `data/gear/tool.ron`.

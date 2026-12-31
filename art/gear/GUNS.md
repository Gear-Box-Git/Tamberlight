# How a gun model is laid out

One script per maker, `guns_<maker>.py`, writes `client/assets/gear/guns/<id>.glb` for each of its guns in `data/gear/guns.ron`.
Units are metres, muzzle along +Y, up +Z, right side +X. The origin is the middle of the firing hand on the grip.

**Nodes that move** (made with `k.node(name, pivot)`): `trigger`; `mode_lever` if there is more than one mode; `bolt` (slides back along -Y, or is the slide of a pistol); `mag` (comes out along its own -Z); then as needed `pump`, `lever`, `hammer`, `cylinder`, `barrels` (break-open guns).

**Standard fittings that a part can replace** go in their own nodes, only for places the gun lists in `slots`: `std_sight`, `std_muzzle`, `std_barrel`, `std_shroud`, `std_front_grip`, `std_stock`, `std_handle`. Nothing else may poke out of the space they leave. The magazine is always `mag`.

**Empties**
- One `mount_<slot>` for each slot: `mount_sight` on top of the rail, `mount_muzzle` at the barrel end (child of nothing special), `mount_barrel` and `mount_shroud` on the bore line where they leave the receiver, `mount_front_grip` under and `mount_light` beside or on top of the front end, `mount_stock` at the back of the receiver on the bore line, `mount_magazine` at the top of the well, `mount_handle` at the origin.
- `muzzle` on the bore line at the very front, `eject` at the port, `hand_right` at the origin, `hand_left` where the other hand holds, `eye` where the eye sits when aiming (about 5 cm behind a pistol's hand line up to the comb on a stock, on the sight line). Nothing solid may stand between the eye and the target: `client/gear/tests/range_test.gd` looks along every sight on every gun. Glass that is looked through is `pane`. A sight that is a closed tube needs `zoom` of 2 or more, because the game then draws the picture inside it (`scope_view.gd`).

**Limits:** overall length within 4% of `length_mm`; 12,000 to 40,000 triangles; no copied receiver, stock or furniture from a real gun; no real maker's names or marks. Names, warnings and numbers on the gun come from the game's world.

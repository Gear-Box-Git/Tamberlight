# Speed, memory and loading

The computer to be smooth on: GTX 1070 (8 GB), i7-6700HQ, 1920 x 1080 at 75 Hz, which is 13.3 ms a frame. High should hold it. Ultra may go past it.

There is no graphics card where the game is built. **Counts below are exact. Times for the card are estimates** until a log from it says otherwise.

## Budgets

| Asset, most detailed version | Triangles | Surfaces |
|---|---|---|
| Ship, outside, then the two simpler ones | 260,000, 60,000, 12,000 | 220, 110, 60 |
| Ship, inside | 320,000 | 200 |
| Person with clothes, then the two simpler ones | 65,000, 17,000, 4,500 | 21 |
| A place's one-off model, split by area | 900,000 | 350 |
| A repeated piece; one used fewer than ten times | 5,000; 20,000 | 8; 13 |

One view at High: 2,000 draws and 3 million triangles, shadow passes included; 40 lamps in reach of what is in view, 8 of them casting shadows; 3 GB of graphics memory.

Pictures: 4096 for a ship's hull paint, 2048 for people, 1024 for tiling materials.

## What costs most, from Stephen's first log and from counting

1. **Shadows, whenever something moves.** A lamp keeps its shadow until something in its reach moves, then draws everything in its reach again, every frame. Give shadow lamps the shortest reach that looks right.
2. **Lamps.** Each one costs something for every pixel within its reach, through walls.
3. **Things nobody can see.** Say so in code or data: `Place.show_inside`, `ShipRooms`, a piece's `far`.
4. Triangles come last.

## Freezes

The first time the card draws a new kind of surface it needs a small program, or shader. Making a hundred of them takes seconds, and the frame waits. So `client/boot/warm_up.gd` draws each thing once behind the loading curtain.

- Show anything new and heavy to it from `client/boot/start.gd`. Shaders are thrown away with the last material that uses them, so `start.gd` keeps what it loads.
- Setting Godot's soft shadow filter, even to the value it has, throws every shader away. `Quality.apply_to` therefore only sets it when it changes.
- The first use anywhere of light under a surface (skin), or of a reflection probe, makes every shader again. The warm-up uses both before anything loads.

`frame-rate.txt` has a line starting with "freeze" for every frame over 50 ms: how long, how many shaders were made (menu, loading, first drawn, drawn, special cases), memory, and what the game was doing. The third number should stay near 0 once the title shows.

| Shaders made at once, High, counted here | Before | After |
|---|---|---|
| First frame of the title | 125 | 7 |
| Entering the game | 301 | 81 |

A kind of ship not met before used to load in one frame. Now, if it is more than 150 m away, its pictures load on
another thread and its models one each frame (`ShipFiles.load_quietly`), and its materials are ready from the title
(`WarmUp.kin_of`) and imported as they will be worn (`shade_import.gd`). For the Nocturne, measured here without a
graphics card, the longest stop went from 1.5 s to 0.1 s. The time on a GTX 1070 is not measured.

All 23 kinds loaded together take 1.44 GB of video memory, so they are never unloaded: that would swap room we have
for freezes.

## Counting a view

    xvfb-run -a godot --fixed-fps 30 --path client -s res://look/lab/view_costs.gd -- shots=hangar,hold

It fails if a view is over budget. Add `why=1` to see what the shadows go to, or `out=/tmp/shots tall=432` for pictures.

`python tools/build/build.py --views` counts all 13, one at a time. It runs every night (`long-tests.yml`) and stops no
build. Views still over budget have their own limits, a little above today's counts, in `FOR_NOW` in `view_costs.gd`.
When a view gets lighter, lower its limit.

## Ground that settles

A piece of ground that gives way to four finer ones used to jump into its new shape. Now the finer ones come in the shape,
slope and colour of the old one and slide into their own in 0.6 s (`Settling` in `crates/tl-world/src/terrain.rs`). Each
piece knows the coarse shape too: 12 bytes more a point, and about a quarter more time to build, on the threads that do
that. The large rocks of the belt do the same. To see it frame by frame: `slide=` in `tools/inspect/outdoors.gd`.

## Shadows

Each material of a thing costs a draw in each shadow pass. So places and ships get a second mesh as they are imported,
with everything solid joined, which alone casts the shadow (`client/places/shades.gd`). Its shape is
off by 1.5 cm at most, which is about one dot of a shadow. The ground's shadows come from coarser pieces too, except right
around you (`CASTER_OFF` in `crates/tl-world/src/gd.rs`). Pictures with and without this, by day and at dusk, differ no
more than two pictures of the same version. The Tern's hold went from 3.01 to 2.16 million triangles, a landing pad at
Vantry from 4.92 to 4.23 before the city got lighter too. `build.py` imports the models again when the script changes; Godot alone does not. A new `.glb` in `assets/places` or `assets/ships` needs `import_script/path` set
as in the others, which a test checks.

### When a lamp draws its shadow again

Godot keeps a lamp's shadow until something in its light moves. Each of these once woke lamps for nothing:

- **Setting `shadow_enabled`, even to the value it has.** Compare first. A ship did it to its lamps twice a second.
- **Anything that the lamp's `light_cull_mask` takes in**, whether or not its `shadow_caster_mask` does. So a place's lamps
  leave out the rooms of ships (people walk about in there), the player's own head, and a station's turning wheel.
- **Blinking.** A lamp that goes on starts a new shadow, so a ship's blinking lamps have none. Its landing lights do.
- **Lamps that share the shadow picture in parts of different sizes**, which is Godot's own setting: those that want a large
  part take it from each other twice a second. `Quality.LAMP_PARTS` makes 16 equal ones. Never light more shadows than fit.

Distance does not help: a lamp draws every detail level of a thing, near or far, unless only one of them casts. People
(`PersonRig`) and ships (`SHADE_LAYER`) see to that themselves.

    godot --headless --fixed-fps 30 --path client -s res://look/lab/lamp_costs.gd -- view=hold level=ultra

lists what each lamp draws. `view_costs.gd` fails if any lamp draws its shadow while nothing moves.

## When a reflection is taken again

Godot draws all six sides of a reflection probe again whenever the probe has moved, one probe every few frames, and counts none of it
in the draw calls it reports. A ship takes her probes with her, so aboard a moving ship every eighth frame drew every room again, at
every level. Now:

- Under way, and seen from outside, the probes see one plain box for each room (`STAND_IN_LAYER`, which no camera looks at). The real
  rooms are caught once she has rested for a second.
- The probes of a place that drifts past far off draw nothing until it rests (`Place._rest_reflections`).
- A probe only sees lamps that are on its `cull_mask`, by their `layers`, not their `light_cull_mask`. Leave that out and every mirror is black.

`client/look/lab/probe_costs.gd` shows how long frames take at rest and under way, which is the only way to see this.

## Lights far off

Godot leaves panes smaller than about a pixel out of far buildings, so Vantry went dark at night a few hundred metres off.
Now each small lamp or lit window hands over to one soft point before that (`client/places/place_glow.gd`), found as the
model is imported. All points of one kind of house are one draw. Farther than 100 km the whole town is one patch of light
and its buildings are not drawn. Counted at High, at night:

| View of Vantry | Before | After |
|---|---|---|
| From the pad | 875 draws, 835,000 triangles | 905 draws, 918,000 |
| From 1.5 km away | 2,144 draws, 1.37 million | 2,212 draws, 1.46 million |
| From 110 km up | 2,637 draws, 649,000 | 54 draws, 438,000 |

## Before and after

Counted here at High, with the Tern in the hangar.

| View | Before | After |
|---|---|---|
| Hangar, everything | 3,504 draws, 4.4 million triangles | 571 draws, 0.8 million |
| The same after the hangar was rebuilt with more detail | not counted | 717 draws, 1.0 million |

With somebody walking beside the camera, as in play, which makes every shadow lamp near by draw its room again:

| View | Before | After |
|---|---|---|
| Hangar | 2,898 draws, 4.06 million triangles | 1,339 draws, 2.42 million |
| Cockpit, in the hangar | 1,092 draws, 3.89 million | 451 draws, 2.86 million |
| Tern's hold, in the hangar | 1,855 draws, 4.24 million | 805 draws, 3.11 million, still over |
| Tern's galley, in the hangar | 1,535 draws, 3.41 million | 782 draws, 3.06 million, still over |
| Vantry's landing pad | 2,720 draws, 4.24 million | 1,863 draws, 4.19 million, still over |
| Vantry's street | 1,725 draws, 4.38 million | 964 draws, 3.83 million, still over |
| 22 Terns under way beside Corrin | 7,097 draws, 8.52 million | 2,824 draws, 5.69 million, still over |
| Arrivals hall, with the nearest 20 of its own people | not built | 717 draws, 1.09 million |
| Arrivals hall, with 80 players as well | 3,882 draws, 7.41 million | 1,406 draws, 1.70 million |

The cockpit and the hold were counted with whoever happened to walk near by, not with a walker of their own at first, so compare those two with care.

A lamp's `shadow_caster_mask` leaves out only things that are on no other layer. The station's wheel was on two, so every hangar lamp drew all of it.

Each picture in a place or ship is stored on the card at a quarter of its former size or less, and has smaller copies for distance, which the places' pictures had not.

## The download

`tl-release tidy` (`crates/tl-update/src/tidy.rs`) goes over the game's package after Godot has made it. It keeps one copy
of each file, because every ship model brings its own copies of the same tiling pictures, and it compresses each model
whole, where Godot does so in blocks of 4 KB. It stops the build if Godot changes the format of its packages.

Measured on test-6 for Windows: models went from 847 to 488 MB and the package from 1.8 to 1.5 GB, so the installed game
shrinks too. What the installer fetches is 855 MB, where the zip was 1,244 MB. Starting the game without a screen took as
long as before (12.3 to 12.8 seconds both ways); on a real PC with a slow disk nobody has measured it.

Pictures are stored as the graphics card wants them, which is large but fast. Zipped they are a quarter to a half of that.

Both packages must hold the same number of ready-made shaders, or the build stops. Up to test-6 the one for Windows had
78 of 177, because Godot left out all that it had just exported for Linux: the rest were made on the player's first start.

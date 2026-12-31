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

## Shadows

Each material of a thing costs a draw in each shadow pass. So places and ships get a second mesh as they are imported,
with everything solid joined, which alone casts the shadow (`client/places/shades.gd`). It has the same shape, so the
picture is the same at every setting. A new `.glb` in `assets/places` or `assets/ships` needs `import_script/path` set
as in the others, which a test checks.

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

The cockpit and the hold were counted with whoever happened to walk near by, not with a walker of their own at first, so compare those two with care.

A lamp's `shadow_caster_mask` leaves out only things that are on no other layer. The station's wheel was on two, so every hangar lamp drew all of it.

Each picture in a place or ship is stored on the card at a quarter of its former size or less, and has smaller copies for distance, which the places' pictures had not.

## Crowds shooting on foot, on the server

A server step has 33 ms. Measured on 31 December 2026 with `crates/tl-server/examples/load.rs`, on 4 shared 2.3 GHz processors with no graphics. Everybody stands with a gun in hand, holds the trigger half the time and reloads, one in four aiming level. No real players have tried this yet.

The world alone (`load -- game <scene> <players>`), so all 4 processors are the server's:

| Scene | People | Step, mean | 99 in 100 under | Sent to each player |
|---|---|---|---|---|
| `indoors`: one Corrin hangar, automatic guns | 100 | 5.4 ms | 8.4 ms | 420 kbit/s |
| `squads`: groups of 20 on a moon | 500 | 12 ms | 15 ms | 135 kbit/s |
| `gunfight`: all on one landing pad | 300 | 15 ms | 22 ms | 430 kbit/s |
| `gunfight` | 400 | 23 ms | 31 ms | 450 kbit/s |
| `gunfight` | 500 | 28 ms | 38 ms | 480 kbit/s |

With the real server and that many real connections (`load -- net`), the pretend players take half the same 4 processors:

| Scene | People | Steps a second, 30 wanted |
|---|---|---|
| `indoors`, with pistols | 100 | 30 |
| `squads` | 500 | 30 |
| `gunfight` | 300 | 30 |
| `gunfight` | 400 | 21 |
| `gunfight` | 500 | 15 |

So 100 in one hall and 500 in groups run at full speed. On one pad, 300 is the most shown to work with real connections. 500 fit on average only when the server has the processors to itself, and then with some late steps.

In a crowd each player hears every tick of the nearest 8 shots, any that pass within 3 m, and about 2 of the rest in turn. Reloads and hits go the same way.

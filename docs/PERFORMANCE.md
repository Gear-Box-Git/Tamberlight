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

## Counting a view

    xvfb-run -a godot --fixed-fps 30 --path client -s res://look/lab/view_costs.gd -- shots=hangar,hold

It fails if a view is over budget. Add `why=1` to see what the shadows go to, or `out=/tmp/shots tall=432` for pictures.

## Before and after

Counted here at High, with the Tern in the hangar.

| View | Before | After |
|---|---|---|
| Hangar, everything | 3,504 draws, 4.4 million triangles | 571 draws, 0.8 million |
| The same after the hangar was rebuilt with more detail | not counted | 717 draws, 1.0 million |

Each picture in a place or ship is stored on the card at a quarter of its former size or less, and has smaller copies for distance, which the places' pictures had not.

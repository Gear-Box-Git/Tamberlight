# Look

The shared look of the game, over everything the other folders draw.

`boot.gd` adds one `Look` after the world scene. It finds places by itself and follows the player's
graphics settings through `Quality`.

| File | What it does |
|---|---|
| `look.gd` | Grade, exposure, glow, corner shadows, reflections, bounce light, the Sun's shadow reach. All tuning numbers are at the top. |
| `look_rooms.gd` | The air in each room and street of a place, from the boxes in its `probes`. |
| `mirrors.gd` | Hands out the 64 places Godot has for reflection probes. Call `Mirrors.keep` on every new probe, or the 65th closes the game. |
| `lab/mirror_limit.gd` | Draws more probes than there are places, which needs a screen. Run it after changing `mirrors.gd` or Godot. |
| `look_grade.gd` | The film grade, a colour table. |
| `look_lens.gd`, `lens.gdshader` | Film grain and darker corners. The player's grain setting is used. |
| `soften.gd` | "Soften bright flashes". Anything new that flashes or flickers asks it, and gets a case in `tests/soften_test.gd`. |
| `look_measure.gd` | F9 in the game: times each effect on this computer and adds a table to `look-cost.txt`. |
| `lab/look_shots.gd` | Takes pictures framed like the artifact's. |
| `../../tools/look/beside.py` | Puts pictures side by side and prints how their tones compare. |

## Levels

| | Low | Medium | High | Ultra |
|---|---|---|---|---|
| Corner shadows | rough | better | good | best |
| Wet floors and metal mirror what is on screen | no | no | half size | full size |
| Light bounces between near surfaces | no | no | no | yes |
| Light bounces round a whole room | no | no | no | yes |
| Light in the air | plain fog | plain fog | coarse | fine |
| The Sun's shadows reach | 300 m | 900 m | 1500 m | 3000 m |
| The Sun's shadows soften with distance | no | no | no | yes |
| Thin shadows where things touch | no | no | yes | yes |

**The air hides the same at every level**, so no setting lets a player see further. `tests/run.gd` checks it.

**High's budget:** 16.7 ms a frame at 1920x1080 on a GTX 1070, which is 60 frames a second. Ultra may go past it.
A first log from that card, before this folder existed, shows 7 ms in empty space and 16 to 27 ms in the slowest
places. High has not been measured on it yet. Use F9 there before turning anything on at High.

## Who owns what

- Lamps, and which of them cast shadows, belong to the place or ship. So do reflection probes.
- Shadow map sizes, edge smoothing and render size belong to `ui/settings/quality.gd`.
- The sky and the haze outdoors belong to `world`.

Every room needs a reflection probe with its own ambient colour, at every level. Without one, light from the sky
shines through walls, and rooms beside Ondra turn orange.

## Taking pictures

    godot --path client -s res://look/lab/look_shots.gd -- out=/tmp/shots shots=hangar level=ultra
    python3 tools/look/beside.py /tmp/sheet.jpg artifact=theirs.jpg game=/tmp/shots/hangar.png

This works without a graphics card, slowly. It says nothing about speed.

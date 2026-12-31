# Look at an asset from every side

Two tools find what a flattering picture hides. Run both on anything you make or change, and look at the pictures yourself.

## 1. Pictures: `look_round.gd`
Uses the game's own renderer, light and look. Needs the built client (`tools/build/build.py`) and, without a screen, `xvfb-run` and `mesa-vulkan-drivers`.

```sh
G=build/godot/Godot_v4.8-stable_linux.x86_64
xvfb-run -a $G --path client --audio-driver Dummy -s "$PWD/tools/inspect/look_round.gd" -- subject=ship:tern out=/tmp/look size=960x540
python3 tools/inspect/sheet.py /tmp/look            # nine to a sheet, with names
```

| Subject | Sets (all by default; choose with `sets=a,b`) |
|---|---|
| `ship:<name>` | `orbit` 32 sides, above and below. `walk` round it at eye height. `near` an arm's length from the skin. `under` crouched below. `moves` every moving part shut, half and open, from outside and in. `rooms` 4 ways from up to 6 places in each room, up and down. `states` dead, lamps, alarm, all open, half open, thrust, lift, hot, panels. `far` each detail level either side of its change |
| `place:<name>` | `floors` 40 places a player can walk to, 4 ways each. `things` every kind of piece from where a player would stand, from two sides |
| `kit:<file>` | Every piece of a file in `assets/places`, 4 sides, above and below |
| `gun:<name>`, `model:<res path>`, `person:<body>`, `armour:<body>:<maker_weight>` | The same, and a face up close for people |
| `base:<module>` or `base:living+store` | `levels` each level from four sides and above. `states` half-built, worn, broken, switched off, on a slope up and down. `inside` the room |

Other options: `only=<pattern>` for some views, `level=low..ultra`, `list=1` to list the views without taking them,
`cam=x,y,z,tx,ty,tz,fov` with `pose=door_side:1` and `stage=space` for a picture of your own.
`views.json` holds every camera, so the same picture can be taken again after a fix.

**Yellow names on a sheet** mean the machine saw something. The `.check.png` beside the picture shows it: magenta is the back
of a surface, which the player sees through; green is a hole to the outside. Green through a window is fine.

Without a graphics card a picture takes several seconds. Try `only=` first, and `size=960x540`.

## 2. Measurements: `measure.py`
```sh
python3 tools/inspect/measure.py client/assets/ships/tern/tern_in.glb --json /tmp/tern.json
python3 tools/inspect/measure.py --place vantry
```
It lists pieces that touch nothing, surfaces that flicker, paper-thin panels, open sheets and stretched paint, with the size and the
place of each, in the file's own axes. `--place` stands every piece where the game puts it, and also lists small things pushed into each other.

Read its lists as places to look, not as verdicts. Pieces inside a closed part, and glass, are often fine.

## What neither can judge
Whether a thing looks real, or whether it makes sense where it stands. Look at the pictures hard: plain boxes standing for parts,
handles with no mounts, pipes that end in the air, bars standing for text, drawers nobody could open.

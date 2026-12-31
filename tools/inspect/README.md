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
| `ship:<name>` | `orbit` 32 sides, above and below. `walk` round it at eye height. `near` an arm's length from the skin. `under` crouched below. `moves` every moving part shut, half and open, from outside and in. `motion` all of them together a quarter and three quarters of the way, and each turret aimed four ways. `rooms` 4 ways from up to 6 places in each room, up and down. `states` dead, lamps, alarm, all open, half open, thrust, lift, hot, panels. `far` each detail level either side of its change |
| `place:<name>` | `floors` 40 places a player can walk to, 4 ways each. `things` every kind of piece from where a player would stand, from two sides |
| `kit:<file>` | Every piece of a file in `assets/places`, 4 sides, above and below |
| `gun:<name>[+part]` | `still` 4 sides, above, below. `motion` trigger held, shot (early and late), lever half over, magazine leaving and going in |
| `person:<body>[:work, suit_dray or none]` | Moved by the game's own rig. `still` whole, face, hand, feet. `motion` look, walk, run, crouch, fall, swim, float, sit, carry and aim a rifle, and the joints up close. `damaged` hurt leg, hurt arm, down |
| `armour:<body>:<maker_weight>` | `still` with the helmet up close. `motion` squat, reach, aim, run, sit, where plates run into each other |
| `animal:<kind>`, `model:<res path>` | `still`, and `motion` every clip at 30% and 70% |
| `module:<piece of a base>` | `still`, and `damaged` worn and broken, as the game shows it |

`sets=levels` works on every subject: the same views at Low, Medium, High and Ultra. Choose the views with `only=`, or it picks six.

**Damage:** only base modules show it (soot), and people limp or lie down. The game has no damaged look for ships, places, guns or armour,
so there is nothing to photograph there yet.

Ships and places stand in the real world, which is slow. Single models stand in plain daylight and take about two seconds a picture;
`stage=world` puts them in the real world too, and `stage=studio`
gives ships and places the plain daylight, for judging shapes quickly on a machine without a graphics card. Use `size=640x640` for people and guns.

Other options: `only=<pattern>` for some views, `level=low..ultra`, `list=1` to list the views without taking them,
`cam=x,y,z,tx,ty,tz,fov` with `pose=door_side:1` and `stage=space` for a picture of your own. Several go in one run, which is much faster:
`"cam=open@door_side:1@7,-2,-13,3,-2,-15,80;shut@@7,-2,-13,3,-1,-15,80"` (name, pose, numbers).
`views.json` holds every camera, so the same picture can be taken again after a fix.

**Yellow names on a sheet** mean the machine saw something. The `.check.png` beside the picture shows it: magenta is the back
of a surface, which the player sees through; green is a hole to the outside. Green through a window is fine.

In a place, `warm=90` is how many frames its people get to find their stride before the picture.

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

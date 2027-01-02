# Look at an asset from every side

These tools find what a flattering picture hides. Run them on anything you make or change, and look at the pictures yourself.

## 1. Pictures: `look_round.gd`
Uses the game's own renderer, light and look. Needs the built client (`tools/build/build.py`; build it again after a merge, because people are moved by it, and an old one shows old faults) and, without a screen, `xvfb-run` and `mesa-vulkan-drivers`.

```sh
G=build/godot/Godot_v4.8-stable_linux.x86_64
xvfb-run -a $G --path client --audio-driver Dummy -s "$PWD/tools/inspect/look_round.gd" -- subject=ship:tern out=/tmp/look size=960x540
python3 tools/inspect/sheet.py /tmp/look            # nine to a sheet, with names
```

| Subject | Sets (all by default; choose with `sets=a,b`) |
|---|---|
| `ship:<name>` | `orbit` 32 sides, above and below. `walk` round it at eye height. `near` an arm's length from the skin. `under` crouched below. `moves` every moving part shut, half and open, from outside and in, and each inner door from both sides. `motion` all of them together a quarter and three quarters of the way, and each turret aimed four ways. `rooms` 4 ways from up to 6 places in each room, up and down. `states` dead, lamps, alarm, all open, half open, thrust, lift, hot, panels. `flames` every engine, lift engine and thruster burning, from beside and behind, and the glow of entry. `far` each detail level either side of its change |
| `place:<name>` | `floors` 40 places a player can walk to, 4 ways each. `things` every kind of piece from where a player would stand, from two sides. `doors` every door shut, half and open from both sides, and lifts at the bottom, halfway and up. `use` every screen, bed, seat and ladder as the person using it sees it. `reach` crouched, jumping, nose to the wall, along it, over the shoulder, and from on top of things. An outpost stands on its real moon by day, on the ground the game works for it `yard` an outpost from outside: 12 ways in at eye height, 12 along the edge where its slab meets the land, and 4 from the air. An outpost stands on its real moon by day, on the ground the game works for it |
| `spot:<id>` | A spot on a moon from `data/world/places.json`, in daylight: `eye`, `roof` (12 m up) and `air` (250 m up), 4 ways each. Use `frames=6` to judge the ground close by; fewer leave streaks |
| `kit:<file>` | Every piece of a file in `assets/places`, 4 sides, above and below |
| `gun:<name>[+part]` | `still` 4 sides, above, below. `motion` trigger held, shot (early and late), fire lever over, pump, lever or bolt worked by hand, barrels opened, magazine leaving and going in |
| `person:<body>[:work, suit_dray, armour such as harrow_heavy, or none[:<gun to aim>]]` | Moved by the game's own rig. `still` whole, face, hand, feet. `motion` look, walk, run, crouch, fall, swim, float, sit, carry and aim a rifle, and the joints up close. `damaged` hurt leg, hurt arm, down |
| `person:<body>@<name or number>` | The same with a named person's face, or a passer-by's |
| `person:<body>:<set>+<set>+...` | Mixed armour: helmet, chest, arms, legs, boots and pack from each set in turn. `jacket_instructor` and `jacket_flight_school` are jackets over the suit |
| `armour:<body>:<maker_weight>` | `still` with the helmet up close. `motion` squat, reach, aim, run, sit, where plates run into each other |
| `animal:<kind>`, `model:<res path>` | `still`, and `motion` every clip at 30% and 70% |
| `base:<module>` or `base:living+store` | `stages` each level it can be built to, from four sides and above. `close` twelve views from where a person stands beside it. `states` half-built, worn, broken, switched off, on a slope up and down. `inside` the room |
| `cargo:<good>` | `still`: a crate, parcel or sack in its colours, labelled and strapped down |
| `module:<piece of a base>` | `still`, and `damaged` worn and broken, as the game shows it |

`sets=levels` works on every subject: the same views at Low, Medium, High and Ultra. Choose the views with `only=`, or it picks six.

**Damage:** only base modules show it (soot), and people limp or lie down. The game has no damaged look for ships, places, guns or armour,
so there is nothing to photograph there yet.

Ships and places stand in the real world, which is slow. Single models stand in plain daylight and take about two seconds a picture;
`stage=world` puts them in the real world too, and `stage=studio`
gives ships and places the plain daylight, for judging shapes quickly on a machine without a graphics card. Use `size=640x640` for people and guns.

Several of a kind go in one run, which is much faster: `gun:cal_brace,volt_spark`, or a whole folder with `model:res://assets/gear/parts/`.

Other options: `only=<pattern>` for some views, `level=low..ultra`, `list=1` to list the views without taking them,
`cam=x,y,z,tx,ty,tz,fov` with `pose=door_side:1` and `stage=space` for a picture of your own. Several go in one run, which is much faster:
`"cam=open@door_side:1@7,-2,-13,3,-2,-15,80;shut@@7,-2,-13,3,-1,-15,80"` (name, pose, numbers).
`views.json` holds every camera, so the same picture can be taken again after a fix.

**A ship's moving parts, step by step:** `eyes.py` finds the two clearest sides of each outside part and writes seven steps of its way from there.
`torch=3` is a lamp beside the camera, for the dark side of things.
```sh
python3 tools/inspect/eyes.py tern > /tmp/tern.cams
xvfb-run -a $G --path client --audio-driver Dummy -s "$PWD/tools/inspect/look_round.gd" -- subject=ship:tern out=/tmp/tern cam=file:/tmp/tern.cams stage=space torch=3 quick=1 frames=1 warm=2
python3 tools/inspect/sheet.py /tmp/tern --only steps_gear_0a --columns 4 --rows 2 --wide 480 --lift
```

`lamps=0 warm=2` puts out every lamp and keeps only the views indoors: what is still bright in a closed room is sun or planet glow that comes
through its walls. The cure is `indoors=True` on the walls (glow) and a closed box round them with `shadow="only"` (sun), as in `hale_prison.py`.

**Yellow names on a sheet** mean the machine saw something. The `.check.png` beside the picture shows it: magenta is the back
of a surface, which the player sees through; green is a hole to the outside. Green through a window is fine.

**A whole place in one go:** `quick=1` leaves out the moon's ground and the repeats, and `floors=8` takes fewer spots. `seen=<file>` skips pieces of a kit
already photographed at another place. `resume=1` keeps the pictures that exist, for when a run is stopped. `sheet.py --lift` brightens dark
pictures and says how dark they were. One place takes 3 to 8 GB of memory; run Corrin and Vantry alone.

In a place, `warm=90` is how many frames its people get to find their stride before the picture.

Without a graphics card a picture takes several seconds. Try `only=` first, and `size=960x540`.

### Movement: `film.gd` and `people_at.gd`
A single picture hides stiffness, sliding and jumps. `film.gd` shows one person at a row of moments, left to right, in a few seconds:

```sh
xvfb-run -a $G --path client --rendering-method gl_compatibility --fixed-fps 60 --audio-driver Dummy -s "$PWD/tools/inspect/film.gd" -- out=/tmp/film acts=walk,run,stand doing=1
```

`doing=` is what they do while they stand (`Manners.Doing`), `turn=` the side you look from, `seed=` which person. `people_at.gd` shows everybody
who stands about a place, where they stand and with whom: `place=burrow groups=4`, `busy=Lean`, or `rounds=1` for those who walk. Options are at the top of each file.

### Surfaces that flicker: `level.py`

Two colours in exactly one plane flicker as the player moves: a bolt sunk level with its frame, a stripe level with its door.

```sh
python3 tools/inspect/level.py                                       # every model, about a minute; runs with the art tests
python3 tools/inspect/level.py --show places/harrow.glb              # where they are
python3 tools/inspect/level.py --lift places/harrow.glb              # mend them in the file
```

Every exporter of ships, places and gear ends with `level.lift`, which moves the smaller surface 0.6 mm out of the larger one, so a
model built again has none. If the check stops your work because a file was built before that, run `--lift` on it. Draw bolts and labels so
that they stand proud by themselves all the same: a lifted bolt is still a flat one. `level.json` holds what is left; numbers there only go down.
In a place it compares surfaces within one part. `checks.py` looks between parts, along the floors people walk.

## 2. Measurements: `measure.py`
```sh
python3 tools/inspect/measure.py client/assets/ships/tern/tern_in.glb --json /tmp/tern.json
python3 tools/inspect/measure.py --place vantry
```
It lists pieces that touch nothing, surfaces that flicker, paper-thin panels, open sheets and stretched paint, with the size and the
place of each, in the file's own axes. `--place` stands every piece where the game puts it, and lists groups that touch nothing and small things
pushed into each other. In a big town only the parts near where people go are measured; Vantry takes about 45 seconds.

Read its lists as places to look, not as verdicts. Pieces inside a closed part, and glass, are often fine.

### Gaps in walls: `slits.py`
`python3 tools/inspect/slits.py ostrell_bastion` looks round every closed room of a place and lists the thin gaps through which a player sees out,
with where they are and how wide. `all` takes about a minute. Leaves against a window, and bunks in front of one, can show up too: look before you mend.

### Words back to front: `mirrored.py`
`python3 tools/inspect/mirrored.py mastiff stoat` builds a ship quickly from its scripts into a temporary folder and lists painted words that
read back to front because the piece they are on was mirrored. Your models are not touched. Under half a minute a ship.

## 3. Put-together checks: `checks.py`
```sh
pip install numpy embreex
python3 tools/inspect/checks.py ship:tern place:vantry      # prints what it finds
python3 tools/inspect/checks.py all                         # every ship and place, stored in tools/inspect/found/
python3 tools/inspect/checks.py all --only room             # one check again, the others keep their stored rows
python3 tools/inspect/checks.py --limit                     # fails if a changed ship or place has more finds than known.json allows
python3 tools/inspect/checks.py ship:tern --limit --lower   # after a repair: store the new, lower numbers
```
| Check | What it lists |
|---|---|
| `loose` | Something that touches nothing (with the gap to what is next to it), and a row of books, jars or boxes with nothing under it |
| `ends` | A pipe or cable whose cut end is in the air, or that runs into a sign. Bare ends of rails, rods, struts and short hoses have their own names, because many of those are meant. Square ducts and boxed beams overhead that stop short of a wall |
| `signs` | Writing that something covers, seen from up to nine places where a person fits, with the share hidden and what hides it |
| `room` | A drawer or cupboard that hits something before it is open, or leaves no space to stand. A door, control, seat or bed that a person cannot stand at, sit in or see. A place to sit with no chair, stool or bench |
| `trips` | A lip of 2 to 12 cm across a floor, or a slot 10 to 30 cm wide, anywhere a person can walk |
| `flicker` | Two different surfaces in exactly one plane, where somebody walking can see them |
| `gaps` | A slit to the outside in a closed room (`slits.py`) |
| `moves` | A door, hatch, ramp, stair, leg or drawer that goes more than 4 cm into something else on its way, how deep, where, and how far open it is then |
| `parts` | On a ship's outside (`holes.py`): a slit 2.5 cm or wider round a part that is shut, a part that comes more than 6 cm loose from everything on its way, a hole one sees the sky through, a thruster sunk in the hull, an engine whose bell is filled by something else, an engine or thruster whose flame strikes the ship, and a folded wheel that sticks out through its shut door or cuts through it on the way |

The person is the game's own body, 0.60 m wide and 1.80 m tall, on a floor. Drawers come out 35 cm.
All but `moves` and `parts` measure moving parts shut. `parts` poses them 5 times. `moves` poses each one 13 times from shut to open, the way the game does, and leaves out 10 cm
round a hinge, a sliding door inside its own wall end, and anything nobody could see.
In a place only the parts near its arrival points, doors, controls and residents are looked at. The same fault on every copy of a piece
is one row, with `times`. It takes a few seconds to a minute for each ship or place, and up to 3 GB of memory for Vantry.

How far to trust it, from about 100 finds looked at one by one on 31 December 2026: `loose` 8 or 9 in 10 real (gaps of 1 to 4 cm count,
and show from the side); `ends` 3 in 4 for "pipe ends in the air", and only about half of the rail, strut and short hose rows;
`signs` 9 in 10; `room` 8 in 10 for drawers and cupboards, but "out of sight" and "nowhere to stand" for controls and small cockpits are only hints.
Look before you fix.
`trips` lists real drains and channels too. `parts`: loose parts and long slits were real in every case looked at (1 January 2027); slits under half a metre are mostly corners and turret collars. `flicker` and `trips` are new and were looked at only in part.
`moves` about 8 in 10, from about 60 looked at: the false ones are mostly parts crossing inside a closed hull, and doors that graze a raised floor grate.
Square ducts about 6 in 10: the false ones are cupboards, benches and door lintels.

`known.json` holds how many finds each ship and place has now, and a fingerprint of its files. `--limit` skips every model whose files are unchanged,
and allows one find more, or 5 in 100, because a harmless edit can split a row in two. It keeps the count from growing. It does not say that the known finds are fine.

What it does not see: drawers and cupboards at a slant or without a handle, letters painted into a texture, moving parts that cross out of sight, and parts moved only by code.
`python3 -m unittest discover -s tools/inspect` tests the checks on small made-up shapes in under a second.

## 4. The one list of every asset: `assets.py`
`assets/` holds one small file for each ship, place, piece kit and group, with a row for every room, part, piece, gun, suit part, person and animal.
The machine fills in triangles and the counts from section 3. People fill in the rest, through the script:
```sh
python3 tools/inspect/assets.py look ship_tern galley --picture /mnt/project-files/checks/tern-inside/galley.jpg --open "cushions are plain blocks"
python3 tools/inspect/assets.py look ship_tern galley --picture <new picture> --fixed "cushions are plain blocks"
python3 tools/inspect/assets.py status --open
python3 tools/inspect/assets.py update        # after models change, or after checks.py all
```
**An asset only counts as looked at when a picture is named.** `assets.py check` fails otherwise. Edit only the files of your own ships and places and nobody clashes.
If a merge does clash on the machine's counts, take either side and run `update`: it keeps what people wrote.

## 5. Open country, caves, the belt and space: `outdoors.gd`
Draws the same world as the game with none of the game round it: quick to start, and about 2 GB of memory. Each line of a file is one picture,
at any spot, height, hour and weather. The head of the script lists the kinds. Pictures up close need `sharp=1`, which is slow without a graphics card.
```sh
echo "rim spot crater_rim 1.62 60 -6 sun=35" > /tmp/views.txt
xvfb-run -a $G --path client --audio-driver Dummy -s "$PWD/tools/inspect/outdoors.gd" -- views=/tmp/views.txt out=/tmp/out
```
It leaves out people, ships and buildings (but for one outpost at a time), so the last look belongs to the game itself.

## 6. A route through the running game: `tour.gd`
Starts a test world, goes where a file says on foot and by ship, and writes down falls, refusals and places with no way on. Give each run its own
`XDG_DATA_HOME`. With pictures it needs 8 GB and more without a graphics card.

## What none of this can judge
Whether a thing looks real, or whether it makes sense where it stands. Look at the pictures hard: plain boxes standing for parts,
handles with no mounts, pipes that end in the air, bars standing for text, drawers nobody could open.

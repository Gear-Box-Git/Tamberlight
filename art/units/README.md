# The service hatch and its units

One hatch and eight units, one for each `PartKind`, are used on every ship. `build.py` makes the models and `labels.py` the sheet of words for their plates. Both write to `client/assets/units`.

```sh
/opt/tl/venv/bin/python art/units/build.py             # or: build.py hatch tanks
/opt/tl/venv/bin/python art/units/labels.py            # only when words change
godot --headless --path client --import
godot --headless --path client -s res://engineering/tests/run.gd
godot --path client -s res://engineering/dev/shot.gd -- out.png kind=Cooler,maker=Harrow,out=0.2 empty=1,dead=37
```

- **Axes** are Godot's, in metres: +Z comes out of the wall, +Y is up. The hatch's origin is the middle of its frame, on the face of the fitting. A unit's origin is the middle of its own front, and it stands on y = -0.17.
- **Size:** the frame is 0.60 by 0.45. For another size, scale the hatch evenly and keep the unit as its child.
- **Hatch nodes:** `frame`, `cover` (turns about Y at its left hinge, 110 degrees), `lamp`, `mouth`, `fuse_1` at the top to `fuse_8`. Marks: `seat` is where a unit's origin goes, `handle` is on the cover.
- **Unit nodes:** `body`, `patch` (hidden until the unit is mended). Marks: `hand_left`, `hand_right`, and `plate_*` for the words.
- **The bay is not really hollow.** `mouth` is one flat piece, and `client/engineering/hollow.gdshader` draws the inside on it. What is still behind it is hidden by ordinary depth, so a unit seems to slide out of it.
- **Looks** are in `client/engineering/unit_look.gd`: the makers' paints, the colour of each kind, soot, fuses and lamp.

There are 2 mm between a unit's front and the shut cover, and 4 to 5 mm round it in the opening. The test measures both. At most 900 triangles for the hatch and 1,600 for a unit; `build.py` fails above that.

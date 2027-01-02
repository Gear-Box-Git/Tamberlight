# Animation checker

    python tools/check/anim/check.py client/assets/character client/assets/ships [--json out.json] [--allow-empty]

Exit 0: all passed. 1: faults, one line each. 2: a path had no `.glb` ("nothing checked"). Lines starting `note` list what was **not** judged; read them. Tests: `python tools/check/anim/test_check.py`.

## Write `<model>.anim.json` beside `<model>.glb`

An excerpt; `run`, `idle` and `sit_idle` would be listed too.

```json
{"format": 1,
 "forward": [{"front": "nose", "back": "engine_main"}],
 "bones": {"hips": "hips", "head": "head", "foot_l": "foot.L", "toe_l": "toe.L", "hand_l": "hand.L"},
 "poses": {"stand": {"clip": "idle", "at": "start"}, "sit": {"clip": "sit_idle", "at": "start"},
           "open": {"nodes": {"door_side": {"translation": [0, 1, -0.9]}}}},
 "clips": {
  "walk": {"kind": "walk", "velocity": [0, 0, -1.4], "loop": true,
           "transitions": [{"to": "run", "blend": 0.25, "sync": true}]},
  "sit_down": {"kind": "action", "start_pose": "stand", "end_pose": "sit",
               "events": [{"name": "hand_on_seat", "time": 0.4, "touch": ["hand.L", "grip_seat"]}, {"name": "seated", "time": 0.95}],
               "transitions": [{"to": "sit_idle", "blend": 0.2, "from": "end"}]},
  "door_open": {"kind": "door", "start_pose": "shut", "end_pose": "open",
                "events": [{"name": "door_move", "time": 0.1, "node": "door_side", "does": "starts"}]},
  "door_close": {"source": "door_open", "speed": -1, "reverse": true, "kind": "door", "start_pose": "open", "end_pose": "shut",
                 "events": [{"name": "shut", "time": 0.95}]}}}
```

- **Every clip in the `.glb` must be listed.** Unknown fields are faults, so a typo cannot switch a check off.
- `forward`: node pairs that show the facing. Left out, it uses toes and feet, or nodes named nose/cockpit/cab and tail/engine_main. Things with no front: `{"none": "why"}`; not allowed for bodies.
- `bones`: only needed when names are not guessed. Blender (`foot.L`, `DEF-foot.L`), Godot (`LeftFoot`) and Mixamo names are. Animals: `foot_fl`, `foot_fr`, `foot_bl`, `foot_br`.
- `kind`: `walk run crouch sidestep stairs climb swim zero_g` (need `velocity`), `action door mechanism` (need start and end poses; the first two also `events`), `idle`, `pose` (one still frame).
- `velocity`: how fast the game moves the body while the clip plays at `speed`, in m/s, model space (-Z forward, left is -X). **The game must use this same number**, and scale playback with speed. Stairs and ladders include the upward part.
- Direction goes in the name: `walk_back`, `sidestep_left`, `stairs_up`. A walk with no such word must travel forward.
- `speed` (default 1) below 0 needs `"reverse": true`; the clip is then judged as played. `source` lists one clip a second time.
- `poses`: `"rest"`, a moment in **another** clip, or node values. `shut` is always the model as exported.
- `events`: in order, times in seconds as played. Add `node` + `does` (`starts`/`stops`) or `touch` (two nodes) so the event is checked against the movement and not only against your list.
- `transitions`: each is tested leaving at the start, middle and end. `"from": "end"` if the game only allows it there; `sync` matches step phase.
- `exempt` (swim, zero_g only): `{"strokes": "why", "head_leads": "why"}`, for example thrusters. Shown as a note.

## Build it so it passes

- Blender: nose and toes along **+Y**, first key on **frame 0** (starting at frame 1 freezes each loop), last frame equal to the first in loops. No Draco or meshopt.
- Clips stay in place: no travel keyed on the root. At rest the body stands on y = 0, facing forward, doors shut.
- Hands push wide or deep and return close or high; frog kicks go back faster than they return.

## Limits

| Check | Limit |
|---|---|
| ANI-001 planted foot moves back | at least 50% of travel speed; planted within 1.5 cm of the floor |
| ANI-002 head, hands, feet | head within 60 degrees; hands 2 cm further out in the push; kick 1.1 times faster |
| ANI-003 facing | 45 degrees per pair, 20 together, 60 inside a clip |
| ANI-004 poses | 3 cm at any part's edge; hip height must suit stand, sit, crouch, lie |
| ANI-005 events | in order; movement within 0.1 s |
| ANI-007 | slide 0.10 m/s or 10% of speed; floor 2 cm; jump 3 cm (hands, feet 6); loop seam 2 cm; touch 5 cm; blend 3 cm + 4 m/s |
| ANI-008 | negative speed must be marked |

## It cannot see

Clipping between parts; sliding during a blend; flutter kicks played backwards; jumps under the limits or slow glides; a door *exported* open; a sidecar that says something different from what the game does; negative speeds set in Godot scenes or scripts; clips that speed up or slow down their travel. ANI-006, a second pair of eyes, is still needed.

## Reverse play in scripts and scenes (ANI-008)

    python tools/check/anim/reverse.py [folder, default client]

`check.py` judges the clips inside `.glb` files; `reverse.py` reads every `.gd`, `.tscn`, `.tres` and model `.import` for playback turned backwards by hand:

- `play_backwards` and its kin;
- a negative speed given to `play()` or `play_section()`;
- a negative `speed_scale`, `custom_speed` or `TimeScale`;
- ping-pong loops;
- a number below zero given to anything with `speed` in its name.

Reverse play that is meant says why on the same line: `# reverse: the door shuts as it opened` (`;` in scenes and resources).

It does not see a speed worked out elsewhere (`play(clip, -1, rate)` where `rate` is below zero), nor anything played from Rust. Tests: `python tools/check/anim/test_reverse.py`; CI runs them with the others, over the real client.

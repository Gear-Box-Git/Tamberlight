# Sound contract

Generators in this folder write `.ogg` files and one json index per bank into `client/assets/audio`. The client plays sounds by id and never by file name. Shared code: `tl_audio.py`. Run one bank with `python art/audio/gen_ship.py`; needs numpy, scipy and ffmpeg.

Loudness: loops at about -20 dB RMS, quiet beds at -28, one-shots peak at -3 or lower. The mix is done at playback. Steady layers must stay seamless: no tick at the seam and no obvious repeated event. Loops are at least 6 s, beds at least 20 s.

Character: grounded and industrial. Heavy, damped, dry. No laser zaps, no synth sweeps, no cheerful chimes. Interface sounds are small mechanical or filtered tones.

## Bank `ship` (gen_ship.py)

`dray/` is the maker voice: warm, even, slightly throaty, four engines a little out of tune, a well-kept working truck.

| id | what | bus |
|---|---|---|
| `dray/engine_idle`, `engine_mid`, `engine_full` | loops, crossfaded by throttle and slightly re-pitched | Ship |
| `dray/engine_start`, `engine_stop` | valves, igniter, light; and shutdown with ticking metal | Ship |
| `dray/engine_out_near`, `engine_out_far` | loops heard from outside in air: crackle and roar; far is a low rumble | Outside |
| `dray/lift_loop` | lift engines, inside | Ship |
| `dray/lift_out` | lift engines, outside | Outside |
| `ship/rcs.1-4`, `ship/rcs_loop` | thruster thumps and held hiss, through the hull | Ship |
| `ship/gear_loop`, `gear_lock`, `gear_up_lock` | leg motors and locks | Ship |
| `ship/panels_loop`, `panels_lock`, `flap_loop` | heat panels and flaps | Ship |
| `ship/reactor`, `cabin_air`, `cooler` | loops, rooms of a live ship | Ship |
| `ship/creak.1-6` | hull under load | Ship |
| `air/roar`, `air/buffet`, `air/entry`, `air/whistle` | loops: airflow, shaking near stall, re-entry rumble, thin high air | Outside |
| `ship/dust_hiss` | loop: dust on the hull | Outside |
| `ship/touchdown.1-3`, `ship/clank.1-4` | wheels meeting pad; knocks | Ship |
| `ship/burn_start` | long burn begins: a deep shove | Ship |
| `alarm/caution`, `alarm/stall`, `alarm/heat`, `alarm/gear`, `alarm/fuel` | cockpit warnings, distinct in rhythm as well as pitch; captions `alarm.*` | UI |

## Bank `world` (gen_world.py)

| id | what | bus |
|---|---|---|
| `step/<surface>_walk.1-6`, `step/<surface>_run.1-6` | surfaces: `deck`, `grate`, `concrete`, `tile`, `dust`, `stone`, `wood` | Foot |
| `step/<surface>_land.1-3` | landing from a jump | Foot |
| `foot/ladder.1-5`, `foot/cloth.1-6`, `foot/mag.1-4`, `foot/grab.1-3` | rungs, suit rustle, magnetic boots, zero-g handhold | Foot |
| `foot/breath_calm`, `foot/breath_hard` | helmet breathing loops | Foot |
| `door/ship_open`, `ship_close`, `airlock`, `ramp_loop`, `ramp_end`, `hangar_loop`, `hangar_end`, `shop` | doors | World |
| `lift/loop`, `lift/stop` | passenger lift | World |
| `use/switch.1-4`, `lever.1-2`, `button.1-3`, `seat_in`, `seat_out`, `harness` | things you touch | World |
| `crate/lift.1-2`, `crate/set.1-3`, `crate/strap`, `crate/unstrap`, `crate/bump.1-3` | cargo handling | World |
| `ui/move`, `ui/ok`, `ui/back`, `ui/refuse`, `ui/message`, `ui/paid`, `ui/job` | screens and wrist device | UI |
| `radio/open`, `radio/close`, `radio/hiss` | around tower speech; hiss loops | Speech |
| `bed/hangar`, `bed/ring_hall`, `bed/flat`, `bed/vantry_street`, `bed/vantry_pad`, `bed/clinic`, `bed/oru_wind`, `bed/canyon` | stereo place beds, loops of 30 s or more | World |
| `vantry/tram`, `vantry/steam`, `vantry/washing`, `vantry/shutter.1-2`, `hangar/tool.1-5`, `hangar/crane`, `hangar/pa_chime` | placed details over the beds | World |

No intelligible speech in crowd beds.

## Bank `fight` (gen_fight.py)

Guns are dry and heavy, with the room or the open left to the reverb. No science-fiction zaps: beams crackle and rails crack.

| id | what | bus |
|---|---|---|
| `gun/pistol`, `short`, `shotgun`, `rifle`, `long`, `support`, `launcher`, `rail`, `beam`, `torch` | one shot of each kind, 3 or 4 takes | World |
| `gun/far` | a shot from a long way off, rolling | World |
| `gun/mag_out`, `mag_in`, `round_in`, `bolt`, `open`, `close`, `lever`, `empty`, `jam`, `hot` | working the gun | World |
| `hit/wall`, `hit/plate`, `hit/body`, `hit/fall` | a shot landing; someone going down | World |
| `blast/frag`, `flash`, `smoke`, `pulse` | thrown things going off | World |
| `melee/swing`, `throw`, `flare` | a blade or arm through the air; a flare lit | World |

## Bank `combat` (gen_combat.py)

Ship fights, heard through your own hull. Another ship's guns are heard only through air, like the rest of it.

| id | what | bus |
|---|---|---|
| `combat/gun.1-4`, `combat/beam.1-3` | a gun of ours: breech, recoil and case; and switchgear closing | Ship |
| `combat/shield_hit.1-4`, `combat/hull_hit.1-5` | a hit on the shield, and one that got through | Ship |
| `combat/missile_launch`, `combat/decoy`, `combat/blast.1-2` | our missile leaving, decoys thrown, a missile or a ship blowing up | Ship |
| `combat/fuse` | a glass fuse going | Ship |
| `alarm/missile` | five quick pairs while a missile is coming; caption `alarm.missile` | UI |

## Bank `music` (gen_music.py)

| id | what |
|---|---|
| `music/corrin` | Corrin Ring: 60-100 s, plays once |
| `music/oru` | Oru and Vantry: 60-100 s, plays once |
| `music/corrin_short`, `music/oru_short` | 10-20 s endings of the same themes, for payment and return |

## Bank `voice` (gen_voice.py)

Tower speech, licensed synthetic, radio-filtered.

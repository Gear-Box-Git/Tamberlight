# Sound contract

Generators in this folder write `.ogg` files and one json index per bank into `client/assets/audio`. The client plays sounds by id and never by file name. Shared code: `tl_audio.py`. Run one bank with `python art/audio/gen_ship.py`, or part of one by adding names; needs numpy, scipy and ffmpeg.

Loudness: loops at about -20 dB RMS, quiet beds at -28, one-shots peak at -3 or lower. The mix is done at playback. Steady layers must stay seamless: no tick at the seam and no obvious repeated event. Loops are at least 6 s, beds at least 20 s.

Character: grounded and industrial. Heavy, damped, dry. No laser zaps, no synth sweeps, no cheerful chimes. Metal under a boot, a hand or a crate clunks: low, short and with no high notes that ring on, which sound like glass. Interface sounds are small mechanical or filtered tones.

## Bank `ship` (gen_ship.py)

| id | what | bus |
|---|---|---|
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

No science-fiction zaps: beams crackle and rails crack. Guns with powder in them are recordings, in the bank `guns` below.

| id | what | bus |
|---|---|---|
| `gun/rail`, `beam`, `torch` | one shot of each kind, 3 or 4 takes | World |
| `gun/case` | a spent case hopping on a hard floor | World |
| `range/carrier` | loop: the motor that pulls a target along its rail at the firing range | World |
| `gun/lever`, `hot` | the fire selector; a gun too hot to fire | World |
| `hit/wall`, `hit/plate`, `hit/body` | a shot landing | World |
| `blast/frag`, `flash`, `smoke`, `pulse` | thrown things going off | World |
| `melee/swing`, `throw`, `flare` | a blade or arm through the air; a flare lit | World |
| `hit/metal`, `hit/dirt` | a shot meeting hull or ground, where `hit/wall` is stone and plaster | World |
| `throw/bounce`, `throw/stick`, `blast/foam` | a canister on the floor; one that holds on; foam swelling | World |
| `mine/pick`, `mine/pan` | prison work | World |
| `law/hail`, `law/notice` | a marshal's call to stop; becoming wanted | World, UI |
| `care/wrap`, `tie`, `rub` | dressing a wound, patching a suit, helping someone up | Foot |
| `gear/draw`, `sling`, `plate`, `paint`, `pouch` | gear taken, worn, painted and found empty | Foot |
| `body/heart`, `body/wake`, `body/ring` | low on blood; waking; ears after a blast | Foot, UI |
| `felt/shot`, `felt/touch` | your own shot and touch where there is no air | Foot |

## Bank `engines` (gen_engines.py)

Every engine is a low, smooth hum, because a player hears it for hours: almost nothing above 1 kHz aboard and no fast flutter. Throttle brings in more of the hum's upper harmonics and more air, on one note, so the layers never waver against each other. Lift engines hum a fifth higher. From inside a ship everything steady is a dull hum: engines are deeper than in the open and nearly silent above 300 Hz, and the air, coolers and thrusters lie under them with no hiss. Outside there is a soft rush of gas round the hum, with no crackle. Ships are pitched by length, a little, so a maker is known by its chord and how it swells and never by pitch.

Each folder has `engine_idle`, `engine_mid`, `engine_full` and `lift_loop` (aboard), `engine_out_near`, `engine_out_far` and `lift_out` (outside in air), `engine_start` and `engine_stop`.

| folder | maker | voice |
|---|---|---|
| `dray/` | Dray & Sons | four engines a hair out of tune: a warm, round hum that slowly rolls |
| `harrow/` | Harrow | the deepest, felt as a soft throb about twice a second; turned over before it takes |
| `ostrell/` | Ostrell Heavy | dead even and taut, like a big transformer behind a wall; there at once |
| `reef/` | Reefwright | more air than note: long soft breaths, one side and then the other |
| `finch/` | Calloway & Finch | a quiet open chord, clean as an organ pipe |
| `volt/` | Halloran Volt | a rounder, higher note that slowly swells, under a veil of air |
| `patch/` | Patchwork Union | three engines that never agree, wandering in and out |

| id | what | bus |
|---|---|---|
| `engine/misfire.1-4`, `engine/grind` | damaged engines of any maker: a charge that goes off late; loop: a pump that no longer turns evenly | Ship |

`python art/audio/engine_check.py` mixes the engines of all 22 ships as the game does and lets a simple listener name each one's maker from the other ships alone. It also fails any voice that is too bright or flutters. It is a stand-in for a person, and does not replace one.

## Bank `cabin` (gen_cabin.py)

Inside the ship the player is in.

| id | what | bus |
|---|---|---|
| `cabin/fire`, `cabin/leak` | loops, placed in their room: a fire; air going out through a hole | World |
| `cabin/crank`, `cabin/extinguish` | loops: work by hand | World |
| `cabin/fuse_in`, `fuse_out`, `drawer_open`, `drawer_shut` | a fuse; a drawer | World |
| `cabin/turret`, `turret_lock`, `breech`, `relay` | loop: a turret turning; taking it over; a torpedo loaded; power switched | Ship |
| `cabin/shield_down`, `shield_up`, `runaway` | shields failing and back; loop: the reactor out of hand | Ship |
| `cabin/lock` | missiles have a lock | UI |

## Bank `more` (gen_more.py)

| id | what | bus |
|---|---|---|
| `knock/hull.1-4`, `knock/hard.1-2` | something light, or heavy, meets the hull, heard from inside | Ship |
| `knock/scrape` | loop: hull dragged along something, sticking and slipping | Ship |
| `step/water_walk.1-6`, `water_run.1-6`, `water_land.1-3` | shallow water, played like any other surface | Foot |
| `swim/stroke.1-4`, `swim/splash.1-3`, `swim/under` | an arm through water; falling in; loop with the head under | Foot |
| `foot/helmet_on`, `helmet_off`, `foot/fall.1-3` | seal, two latches and air; a body meeting the ground | Foot |
| `suit/jet.1-3` | a puff of cold gas pushing someone who floats | Foot |
| `tool/out`, `tool/away` | hand tool leaving and entering its holster | Foot |
| `tool/beam`, `patch`, `cutter`, `drill`, `scan`, `med` | loops, one for each head, under load | World |
| `weather/wind`, `weather/storm`, `weather/grit` | loops, stereo: wind; a dust storm; dust on a helmet or hull | Outside |
| `weather/snow`, `weather/filings` | loops, stereo: Sill's ice storm; Hale's metal dust ticking on a helmet or hull, faint | Outside |
| `weather/static.1-4` | a spark of static close by, in metal dust, placed | World |
| `weather/thunder.1-3`, `weather/thunder_far.1-3` | a bolt a few kilometres off; one so far that only the low end is left. Placed on the side it comes from, late by its distance | Outside |
| `weather/gust.1-3` | one swell of wind over the loops, stereo | Outside |
| `bed/cave`, `cave/drip.1-3` | stereo place bed; a drop into water, placed | World |
| `wick/warm`, `wick/glass` | loops: the drive taking hold; the thin note left when all else is off | Ship |
| `wick/down.1-4` | one system running down, for each that stops | Ship |
| `wick/snuffed`, `wick/arrive` | the rod cracking; the first pump starting after a crossing | Ship |
| `wick/ember` | the ember settling: small ticks of cooling glass | Ship |
| `seam/crack.1-3` | a hot seam of ore giving way, and its rubble | World |
| `lock/pump` | loop, placed at the door: air pumped into or out of an airlock | World |
| `lock/rush`, `lock/felt.1-2` | a room's air gone at once through an open door; a door felt through the boots with no air | Ship, Foot |
| `rover/hum`, `rover/roll` | loops: the ground rover's motor, low and dull, and its tyres on gravel and dust | World |
| `rover/knock.1-3` | its springs taking a blow | World |
| `place/terminal`, `place/vent` | loops, placed: a screen's fan and hum; an air vent | World |

## Bank `guns` (gen_guns.py)

Real guns, fired and worked by hand. The pieces and where they came from are in `source/guns`; all are CC0. Only CC0 recordings may be added, because this repository is public and passes them on. `client/audio/gun_voice.gd` says which gun has which.

| id | what | bus |
|---|---|---|
| `gun/pistol`, `revolver`, `short`, `rifle`, `lever_rifle`, `support`, `long`, `shotgun`, `launcher` | one shot of each kind, 3 or 4 takes of one gun | World |
| `gun/far` | a shot from a long way off, rolling | World |
| `gun/pistol_out`, `pistol_in`, `slide` | loading a pistol | World |
| `gun/mag_out`, `mag_in`, `bolt` | loading anything else with a magazine | World |
| `gun/open`, `close`, `shell_in`, `round_in` | a gun that breaks open; a shell or a small round pushed in | World |
| `gun/pump`, `work_lever`, `turnbolt` | working the gun between shots | World |
| `gun/empty`, `jam` | a dry trigger; a round that will not go home | World |

## Bank `combat` (gen_combat.py)

Ship fights, heard through your own hull. Another ship's guns are heard only through air, like the rest of it.

| id | what | bus |
|---|---|---|
| `combat/gun.1-4`, `combat/beam.1-3` | a gun of ours: breech, recoil and case; and switchgear closing | Ship |
| `combat/shield_hit.1-4`, `combat/hull_hit.1-5` | a hit on the shield, and one that got through | Ship |
| `combat/missile_launch`, `combat/decoy`, `combat/blast.1-2` | our missile leaving, decoys thrown, a missile or a ship blowing up | Ship |
| `combat/fuse` | a glass fuse going | Ship |
| `alarm/missile` | five quick pairs while a missile is coming; caption `alarm.missile` | UI |

## Bank `animals` (gen_animals.py)

Wild animals, each placed at the animal. Nothing is sampled: the voices come from a model of a throat. `client/audio/animal_sound.gd` says when each plays.

| id | what | bus |
|---|---|---|
| `animal/crab_click.1-3`, `crab_pinch.1-3`, `crab_tuck.1-2`, `crab_hurt.1-2` | plates clicking as a warning; the claw shutting; shell down on rock; pain | World |
| `animal/grazer_call.1-3`, `grazer_snort.1-3`, `grazer_hurt.1-2`, `grazer_down.1-2` | the boom of a full throat sac; breath through the nose; pain; the body falling | World |
| `animal/drifter_call.1-3`, `drifter_gas.1-2`, `drifter_hurt.1-2` | a slow hollow call, carried for kilometres; gas let go; pain | World |
| `animal/eel_threat.1-2`, `eel_bite.1-3`, `eel_hurt.1-2` | heard through water: a rattle of teeth; the strike; pain | World |
| `animal/hunter_call.1-3`, `hunter_growl.1-3`, `hunter_bite.1-3`, `hunter_hurt.1-3`, `hunter_down.1-2` | to the pack; to you; jaws; pain; the body falling | World |
| `animal/giant_call.1-2`, `giant_ice.1-2` | the Sill giant, and ice falling from its back; also felt through the ground | Foot |

## Bank `music` (gen_music.py, music_themes.py)

Everything plays once. When, is in the list at the top of `client/audio/music_cues.gd`. `python art/audio/gen_music.py sill maker_dray` renders only those and leaves the other files alone. Mode, metre and idea of each are at the top of the two scripts. All grow from one cell: up a step, up a fourth, down a step.

| id | what |
|---|---|
| `music/corrin` | Corrin Ring: 60-100 s |
| `music/oru` | Oru and Vantry: 60-100 s |
| `music/sill`, `hale`, `ondra`, `grindstone`, `patience` | the other places: 40-65 s |
| `music/corrin_short`, `oru_short`, `sill_short`, `hale_short`, `ondra_short`, `grindstone_short` | 10-20 s endings of the same themes, for payment and return |
| `music/maker_dray`, `maker_harrow`, `maker_ostrell`, `maker_reef`, `maker_finch`, `maker_volt`, `maker_patch` | one for each ship maker: 14-25 s |

A new piece is note data in `music_themes.py`. Every bar must be full, or the script stops. Sustained notes a semitone apart on a strong beat are left only where they are meant: the flat second of Grindstone, the major sevenths of Sill and Volt, the two thirds of Patch.

## Bank `voice` (gen_voice.py)

Everything in `data/dialogue`, licensed synthetic, radio-filtered: `voice/tower_*` and Rosa over the wrist device, `voice/fd_*`.

## Checks

`python art/audio/check_bank.py` measures every file and exits 1 on a fault. The limits, and why each is where it is, are at the top of the file. A sound that breaks one on purpose is named in `ALLOWED` there. It cannot tell whether a sound is right, only whether it is broken.

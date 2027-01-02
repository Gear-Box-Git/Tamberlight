# Tamberlight requirements checklist

226 requirements. All 102 comparison rows are mapped (16 characters, 16 guns, 28 ships, 20 places, 22 jobs, money, law and friends).

Each line gives an ID, the requirement, how it is accepted, its build step, and its source. `brief` is the master prompt, `#name` is a section of the Tamberlight artifact, and codes such as `S21` are comparison rows, listed in the index at the end. A box is ticked only with evidence: a test that meets its "Accept". Many ticked features are still behind a preview, off in normal play, and a tick says nothing about looks or feel. "Step" is when the item first has to work.

Per step: step 1: 58, step 2: 28, step 3: 27, step 4: 47, step 5: 37, step 6: 11, step 7: 10, step 8: 7, later: 1.

## Step 1 items

- COR-001 No loading screens between hangar, space and street
- COR-002 First and third person views
- COR-003 New player gets a small ship and a guided first job, which they choose
- COR-007 Grounded industrial look, never cartoonish
- FLT-001 Work mode and travel mode in space, air mode lower down
- FLT-002 Adjustable assists: drift, G limit, cruise, boost, hover, landing mode, speed limiter, autoland, descent guide line, stall warning
- FLT-003 Two ways to fly in air: wings, or VTOL thrust that burns more fuel
- FLT-004 Re-entry heat with too-steep and too-shallow outcomes
- FLT-005 Dead engines in air: winged ships glide, VTOL ships use an emergency landing reserve
- FLT-006 Space flight keeps inertia and uses small thrusters
- FLT-007 Long burn of 2-9 minutes: plot, line up, unfold panels, go
- FLT-009 Traffic control: call tower, voice reply, assigned pad, lit path, visible queue
- FLT-010 Rockets only, no air intakes
- FLT-011 Heat panels, gear, cranes and docking noses fold behind doors
- FLT-015 Landing engines usable near ground at high fuel cost
- FLT-017 Space silence turns to roar on descent
- SHP-008 Tern interior of two decks
- CHR-005 Two suit layers: skin suit for temperature, pressure suit for air
- CHR-018 Walk, run, climb, swim and zero-g movement
- GUN-014 One Dray & Sons multi-tool with beam, cutter, drill, med, patch, scan
- WLD-003 Oru approach and Vantry pad area at full scale for step 1
- WLD-018 Home hangar with flat: bed, wardrobe, gun wall, trophy shelf, freight lift
- JOB-003 First delivery job
- SOC-001 Parties of 4, later 12, then linked crews of 50
- SOC-004 Proximity voice that fades and thins in a helmet, radio channels, speech as text
- NET-001 Server-authoritative from day one
- NET-002 4-player persistent dedicated server
- NET-012 Small self-hosted servers
- NET-013 Physics for bullets, debris and NPC ships in a separate module
- UIX-001 Minimal HUD and readable cockpit screens
- UIX-002 Wrist device with nine apps: jobs, map, money, crew, health, ship, friends, news, law
- UIX-004 Subtitles on, full remapping, one-handed layouts, colour-safe cues, text size, low shake, controller and flight stick
- AUD-001 Sparse music, one theme per place and maker, only at real moments
- AUD-002 Only your ship is heard in space
- MON-001 Whole game free, starter ship included
- ANI-001 Walk direction: planted foot moves back past the body
- ANI-002 Swim and zero-g: strokes push back, head leads
- ANI-003 Model facing checked before any animation
- ANI-004 Start and end poses in order
- ANI-005 Event order lists per action
- ANI-006 Independent second look at clips
- ANI-007 No jumps, foot sliding, missed hands or clipping
- ANI-008 Deliberate reverse play only when marked
- QAT-001 Automated tests for every job, ship, door, menu, save and transaction
- QAT-002 Doors, lifts, seats, ladders used thousands of times, by two at once, in moving ships
- QAT-003 Bad network tests
- QAT-005 Each fixed bug gains a regression test
- QAT-006 No step starts until the last one's tests pass; property-loss bugs stop new work
- QAT-008 Captures compared with the artifact
- QAT-009 Public known-faults list
- QAT-010 Never claim untested results
- REP-001 Public repo owned end to end: issues, branches, CI, versions, tags, releases
- REP-002 Own PRs merged only when checks pass; no secrets committed
- REP-003 Full docs maintained
- REP-004 Requirements checklist and style guide in repo
- REP-005 Only original or licensed code, art, audio, fonts; sources logged
- REP-006 Nothing copied from Star Citizen or others
- REP-007 Title conflict check

## COR: Core loop and vision

- [ ] **COR-001** **[STEP 1]** No loading screens between hangar, space and street. _Accept:_ A scripted run hangar > space > Oru air > Vantry pad > street shows no load screen, fade-to-load or input lock over 100 ms. (step 1; brief vision; #places)
- [ ] **COR-002** **[STEP 1]** First and third person views. _Accept:_ Player can switch view on foot and in the ship; every step 1 action works in both. (step 1; brief vision)
- [ ] **COR-003** **[STEP 1]** New player gets a small ship and a guided first job, which they choose. _Accept:_ A fresh account with no outside help finishes the first job in every starting ship and is paid. (step 1; brief core loop, changed by Stephen)
- [ ] **COR-004** Full loop: take job or spot shortage, fit, fly, work, repair, get paid, improve. _Accept:_ A bot completes the loop three times and each run ends with higher trust or better gear. (step 3; brief core loop)
- [ ] **COR-005** Wrecks, shortages and battles persist and create the next jobs. _Accept:_ After a forced shortage and a forced wreck, matching jobs appear on boards without manual seeding. (step 5; brief vision)
- [ ] **COR-006** One finished, dense star system. _Accept:_ All bodies in WLD are reachable on one shard and no area is marked unfinished. (step 5; brief vision; #compare)
- [ ] **COR-007** **[STEP 1]** Grounded industrial look, never cartoonish. _Accept:_ Independent reviewer matches captures to the style guide with no "cartoonish" finding. (step 1; brief vision)

## FLT: Flight, space and air

- [ ] **FLT-001** **[STEP 1]** Work mode and travel mode in space, air mode lower down. _Accept:_ Mode change takes the documented seconds, replicates to observers and unfolds heat panels; panels shut in air. (step 1; S19; #systems)
- [x] **FLT-002** **[STEP 1]** Adjustable assists: drift, G limit, cruise, boost, hover, landing mode, speed limiter, autoland, descent guide line, stall warning. _Accept:_ Each assist toggles alone, defaults on for new players, and a test shows its effect. (step 1; S20; brief flight) _Evidence:_ `crates/tl-flight/tests/flight.rs`: `drift_assist_stops_sideways_drift`, `g_limit_caps_the_pull`, `cruise_holds_speed_and_the_limiter_caps_it`, `boost_pushes_harder_and_drinks_more`, `landing_assist_softens_a_full_stick_drop`, `hover_holds_height_and_costs_far_more_than_wings`, `wings_stall_and_nose_down_recovers`; `tests/descent.rs` for autoland; `tests/regressions.rs`: `the_line_works_all_the_way_round_a_moon`.
- [x] **FLT-003** **[STEP 1]** Every ship flies in air on wings, on VTOL thrust, or on both. Drag, wind and entry heat affect all of them. VTOL flight costs more fuel. _Accept:_ Winged: lift falls past stall angle and nose down recovers. VTOL: holds height at zero speed, never stalls, and uses more fuel than a winged ship of the same mass over the same trip. Gusts move both. (step 1; S21; #air; Stephen, 31 Dec 2026) _Evidence:_ `crates/tl-flight/tests/flight.rs`: `wings_stall_and_nose_down_recovers`, `hover_holds_height_and_costs_far_more_than_wings`, `a_wingless_ship_uses_more_fuel_over_the_same_trip`, `gusts_move_both_kinds`.
- [x] **FLT-004** **[STEP 1]** Re-entry heat with too-steep and too-shallow outcomes. _Accept:_ Steep entry overheats, shallow entry skips out, guide-line entry lands undamaged. (step 1; brief flight; #air) _Evidence:_ `crates/tl-flight/tests/flight.rs`: `entry_too_steep_burns_too_shallow_skips_and_the_line_is_safe`.
- [ ] **FLT-005** **[STEP 1]** Dead engines in air: winged ships glide; VTOL ships fall, with one short emergency burn from a separate reserve. _Accept:_ A correctly timed reserve burn is survivable (step 2 on). Tern with engines off from set height reaches a pad within its glide ratio with hand-lowered gear. (step 1; brief flight; #air; Stephen, 31 Dec 2026)
- [x] **FLT-006** **[STEP 1]** Space flight keeps inertia and uses small thrusters. _Accept:_ With no input and assists off, velocity is constant; turning uses thrusters and flaps do nothing in vacuum. (step 1; brief flight; #air) _Evidence:_ `crates/tl-flight/tests/flight.rs`: `space_keeps_inertia_and_flaps_do_nothing`.
- [ ] **FLT-007** **[STEP 1]** Long burn of 2-9 minutes: plot, line up, unfold panels, go. _Accept:_ Every pair of destinations takes 120-540 s, and players can walk the ship during it. (step 1; S22; brief flight)
- [ ] **FLT-008** Friends can fly inside one burn shell. _Accept:_ Two ships burn together and arrive within 1 km of each other. (step 2; S22)
- [x] **FLT-009** **[STEP 1]** Traffic control: call tower, voice reply, assigned pad, lit path, visible queue. _Accept:_ Landing without clearance draws a fine before any impound; two ships never get one pad. (step 1; S24; #compare) _Evidence:_ `crates/tl-server/tests/game.rs`: `landing_is_noticed_and_only_the_uncleared_are_fined`; `crates/tl-jobs/tests/tower.rs`: `two_ships_never_get_one_pad`.
- [ ] **FLT-010** **[STEP 1]** Rockets only, no air intakes. _Accept:_ Model review of every ship finds no intake or fan; thrust is equal in vacuum and air except nozzle losses. (step 1; brief flight)
- [ ] **FLT-011** **[STEP 1]** Heat panels, gear, cranes and docking noses fold behind doors. _Accept:_ Gear out above limit speed adds drag and shake and can tear off. (step 1; brief flight; #air)
- [ ] **FLT-012** Jammed flaps and lost heat tiles change handling. _Accept:_ Jammed flap gives a steady roll or yaw needing held stick; lost tile raises local belly heat. (step 2; brief flight; #order)
- [ ] **FLT-013** Cargo weight and balance change flight and landing. _Accept:_ Full hold raises landing speed and distance; tail-heavy load trims nose up. (step 3; brief flight; #air)
- [ ] **FLT-014** Three different airs: thick Oru, medium Sill, thin Hale. _Accept:_ Same Tern stalls at three different speeds; Hale landing needs landing engines. (step 5; S21; #places)
- [x] **FLT-015** **[STEP 1]** Landing engines usable near ground at high fuel cost. _Accept:_ Hover burn rate is measurably higher than winged flight. (step 1; #air) _Evidence:_ `crates/tl-flight/tests/flight.rs`: `hover_holds_height_and_costs_far_more_than_wings`.
- [ ] **FLT-016** Ship size and shape change feel. _Accept:_ Gust response falls with mass; Volt and Reefwright glide farther than Harrow; VTOL ships feel heavy and steady, not wing-like. (step 6; #air)
- [x] **FLT-017** **[STEP 1]** Space silence turns to roar on descent. _Accept:_ Outside audio level follows air density curve. (step 1; #air; brief audio) _Evidence:_ `client/audio/tests/run.gd`: "outside level climbs smoothly with air density", "roar only grows on the way down".
- [x] **FLT-018** Pirate net laid by hand, seen by a good scanner. _Accept:_ Travellers can go round, cut it or be stopped by it; each path is tested. (step 4; S23) _Evidence:_ `crates/tl-server/tests/nets.rs`: `flt_018_a_net_nobody_saw_stops_a_ship_and_holds_its_wick_until_it_is_cut`, `flt_018_a_net_the_scanner_shows_is_gone_round`. `client/combat/tests/net.gd` spreads and cuts one in the running game.
- [ ] **FLT-019** The Wick: a faster-than-light drive inside Tamber with its own fuel, lampglass. Rocket burns stay as the slower, cheaper way. _Accept:_ Crossing is instant after a visible warm-up of 60 seconds in all, lining up included; pull, damage, nets and fights stop it and the glass burned is lost; no ship leaves a fight or a bounty for free; glass is mined, melted and sold. (step 4; `docs/WICK_DRIVE.md`; Stephen, 31 Dec 2026) _So far:_ playable with `--preview wick`, switched off otherwise: `crates/tl-flight/tests/wick.rs`, `crates/tl-server/tests/wick.rs` and `online.rs`. A damper can also stop it or pull it short (FLT-020). A pirate net holds it too (FLT-018). Tethers and buying glass are not joined yet.
- [ ] **FLT-020** Interdiction and tending the flame: a damper puts out or pulls short another ship's Wick, and the pilot who is warming flies the flame against it. _Accept:_ The warm-up stays 60 seconds; leaving the flame alone is safe with no damper and tending it well saves glass, rest and dark; a damper needs range, aim and a pilot, and a hit knocks it out; the same rules hold for players and raiders; damping an honest traveller is a crime and damping the wanted is not. (step 4; `docs/WICK_DRIVE.md`) _So far:_ playable with `--preview wick`, switched off otherwise: `crates/tl-flight/tests/flame.rs`, `crates/tl-server/tests/interdict.rs` and `client/boot/tests/interdiction.gd`. No law ships exist to damp anybody.
- [ ] **FLT-021** Jump gates to other star systems. _Accept:_ To be designed. (after step 8; Stephen, 31 Dec 2026)

## SHP: Ships and fitting

- [ ] **SHP-001** 21 hulls, all fly in space and air, all with walkable interiors. _Accept:_ Each passes take-off, space, descent, landing, crash and repair, and a ramp-to-cockpit walk. (step 6; S01; brief ships)
- [ ] **SHP-002** Seven makers, each with small, medium and large. _Accept:_ Roster table below matches shipped data. (step 6; S02; brief ships)
- [ ] **SHP-003** Every one of 17 jobs has a purpose-made ship, and the Tern refits to try most. _Accept:_ Data table maps each job to at least one ship and lists Tern fits. (step 6; S03)
- [ ] **SHP-004** Fighters and haulers have solo and crew versions. _Accept:_ Stoat ships at 17 m solo and 24 m crew of three; haulers follow at step 6. (step 2; S01; #crew)
- [ ] **SHP-005** Ship sizes match the roster. _Accept:_ Bounding length is within 2% of the roster table. (step 6; #ships)
- [ ] **SHP-006** One Tern takes different work: cargo, medical, escort fits. _Accept:_ Fits change weight, power, drag and rooms; escort is +60% armour, 14% slower turn, 8 crates not 24. (step 3; #fit)
- [x] **SHP-007** Fitting screen with part slots showing weight, power, price. _Accept:_ Matches pictured layout; totals equal server values. (step 3; #fit; brief UI) _Evidence:_ `client/engineering/fitting_screen.gd` takes every number from the rules the server uses, `client/ui/tests/test_engineer.gd`. Totals against the server's own rules: `shp_007_the_fitting_screen_says_what_the_server_will_do` in `crates/tl-client/src/combat.rs`. Laid out as `b_fitscreen` in `docs/STYLE_GUIDE.md`.
- [x] **SHP-008** **[STEP 1]** Tern interior of two decks. _Accept:_ Upper: suit room, sick bay, washroom, galley, bunks, lobby. Lower: engineer bay, hold, docking lobby. Cockpit forward; all walkable. (step 1; #inside; brief ships) Evidence: the walk check in `art/ships/check.py`, run by `python art/ships/build.py tern`
- [ ] **SHP-009** Interiors carry the maker's character. _Accept:_ Blind reviewer names the maker from interior captures for all seven. (step 6; #inside)
- [ ] **SHP-010** Makers can be told apart by outline and engine sound. _Accept:_ Silhouette test and blind audio test pass for all seven. (step 6; #ships; #life)
- [ ] **SHP-011** Plain paint earned, special paint bought, no gameplay effect. _Accept:_ Paint does not change scan, flight or hitbox values. (step 4; S28; brief money)
- [ ] **SHP-012** Insurance in three levels, wait depends on size and shown before leaving. _Accept:_ Claim returns exactly the insured items once; wait matches quote. (step 3; S26; brief failure)
- [ ] **SHP-013** Ground vehicles: rover and tug, then mining crawler, snow bike, armoured carrier. _Accept:_ Each drives up a real ramp and is carried in flight without clipping. (step 5; S27)

## SYS: Ship systems, damage and combat

- [x] **SYS-001** Eight reachable parts: reactor, cooler, shield, long drive, air plant, scanner, engines, tanks. _Accept:_ Each sits in a bay a player can walk to, open and pull; flaps and tiles are reached outside. (step 2; S04; brief ship systems) _Evidence:_ on all 22 ships somebody walks to each of the eight parts and every room, and mends them by hand, `sys_001_everything_aboard_every_ship_is_mended_by_hand` in `tests/fleet.rs`. Jammed flaps and lost tiles are mended from outside, `sys_001_flaps_and_tiles_are_in_reach_from_outside` in `crates/tl-systems/tests/reach.rs`. The same walk has each part opened, pulled and put back by requests to the server, the heavy ones only at a port, and two people do it with every part of a Tern, `sys_001_two_people_take_every_part_of_a_tern_out_and_put_it_back` in `crates/tl-server/tests/refit.rs`. Every hatch of all 22 ships is drawn and looked at, `client/engineering/tests/run.gd`, and worked with real keys on a real server, `client/engineering/tests/live.gd`.
- [x] **SYS-002** Part sizes 0-4, bay sets the limit. _Accept:_ Oversize parts are refused by the server. (step 2; S05) _Test:_ `sys_002_the_server_refuses_what_is_too_big_and_keeps_no_money` in `crates/tl-server/tests/refit.rs`, and `sys_002_a_bay_takes_nothing_bigger_than_itself` in `crates/tl-systems/tests/refit.rs` for every ship.
- [x] **SYS-003** Four grades, and the maker is the type. _Accept:_ Ostrell tough, Halloran fast and hot, Reefwright quiet, Harrow heavy and lasting, shown in data and tests. (step 6; S06) _Test:_ `sys_003_the_maker_is_the_type` in `crates/tl-systems/tests/rules.rs`.
- [ ] **SYS-004** Shell, beam and stunner guns in five shapes: cannon, rotary, scatter, rail, cutter. _Accept:_ Ammo or heat is visible on the gun model. (step 2; S07)
- [x] **SYS-005** Gun sizes 1-8; swivel costs one size, turret two. _Accept:_ Fitting validation tests cover every size. (step 2; S08) _Test:_ `sys_005_swivels_cost_one_size_and_turrets_two` in `crates/tl-systems/tests/rules.rs`.
- [x] **SYS-006** Heat, radar and shape locks, sizes 1-9; torpedoes slow, shootable, crew loaded. _Accept:_ Each lock has a working counter; torpedoes can be shot down. (step 2; S09) _Evidence:_ `crates/tl-combat/tests/roles.rs`: `sys_006_every_lock_has_a_counter_in_a_fight`, `sys_006_a_gunner_shoots_a_torpedo_down`, `sys_006_a_gunner_with_a_beam_turret_shoots_a_torpedo_down`, `sys_006_point_defence_shoots_a_torpedo_down`; `crates/tl-combat/tests/fights.rs`: `torpedoes_are_fired_from_a_seat_and_loaded_by_hand`.
- [x] **SYS-007** Crewed, remote and point-defence turrets; crewed ones silent until occupied. _Accept:_ NPC ships obey the same rule: disabled gunner silences the gun. (step 2; S10; #crew) _Evidence:_ `crates/tl-combat/tests/roles.rs`: `sys_007_a_raiders_turret_is_silent_once_her_gunner_is_out`, `sys_007_point_defence_works_by_itself_and_only_on_a_crewed_ship`; `crates/tl-combat/tests/fights.rs`: `sys_007_a_crewed_turret_is_silent_until_somebody_sits_there`, `every_gun_on_every_ship_hits_what_its_crew_aims_at`. Only the Tern's turret has been tried in the running game.
- [x] **SYS-008** Shields in two sides on small ships, four on big; strength can be shifted. _Accept:_ Shift moves strength without creating any. (step 2; S11) _Test:_ `sys_008_shifting_shields_makes_nothing` in `crates/tl-systems/tests/rules.rs`.
- [ ] **SYS-009** Armour is real plates that can be lost and salvaged. _Accept:_ Lost plate shows bare metal, adds one-sided drag in air, and exists as an item. (step 2; S12; brief ship systems) _So far:_ lost plates drag on their side, `sys_009_plates_are_lost_one_by_one_and_drag_on_that_side` in `crates/tl-systems/tests/rules.rs`, and show bare metal until a dock puts one on, `sys_009_a_lost_plate_shows_until_a_dock_puts_one_on` in `crates/tl-combat/tests/fights.rs`. They are not items yet.
- [x] **SYS-010** Power in blocks (24 on Tern), saved set-ups fight, run, work, hide. _Accept:_ One key moves a block; used blocks produce heat. (step 2; S13; #systems) _Evidence:_ the systems screen has the four set-ups and moves single blocks, `client/ui/tests/test_combat.gd`. In the engineer's seat one key moves a block, `client/ui/tests/test_engineer.gd`. Used blocks make heat, `sys_010_used_blocks_make_heat` in `crates/tl-systems/tests/rules.rs`.
- [x] **SYS-011** Engineer screen over a cutaway of your own ship. _Accept:_ Shows rooms, parts, power, heat and next fix; matches server state within 250 ms. (step 2; S14; brief UI) _Evidence:_ `client/combat/systems_screen.gd`, from reports five times a second: rooms, parts, power, heat and a numbered list of what to fix first, over the ship's own model cut open (`test_the_ship_is_cut_open` in `client/ui/tests/test_combat.gd`). `sys_011_the_engineer_is_told_within_250_ms` in `crates/tl-server/tests/combat.rs` counts from the change to what the server sends; the line to the player comes on top.
- [x] **SYS-012** Eight glass fuses per bay, visibly dead, hand swapped. _Accept:_ Dead fuse lowers power; spare from pack restores it. (step 2; S15) _Evidence:_ `crates/tl-systems/tests/rules.rs`: `sys_012_dead_fuses_cut_power_and_spares_bring_it_back`.
- [x] **SYS-013** Fire spreads by room, fought by extinguisher or venting; smoke and doors matter. _Accept:_ Vented room puts fire out and harms anyone without a helmet. (step 2; S16) _Test:_ `sys_013_a_vented_room_harms_whoever_has_no_helmet_and_nobody_else` in `crates/tl-server/tests/refit.rs`. Holes, vents, open ramps and smoke are in the air people breathe, and a vented room puts its fire out, `sys_013_holes_vents_ramps_and_smoke_are_in_the_air_people_breathe` and `sys_013_a_vented_room_puts_its_fire_out_and_keeps_the_rest_of_the_air` in `crates/tl-server/tests/combat.rs`.
- [x] **SYS-014** In-flight patching is partial; dock repair is full. _Accept:_ Patched part shows a scar, runs hotter, and only a dock clears it. (step 2; S17; brief ship systems) _Test:_ `sys_014_patches_are_partial_and_only_a_dock_clears_them` in `crates/tl-systems/tests/rules.rs`, `sys_014_bob_patches_her_in_flight_and_a_dock_does_the_rest_once` in `crates/tl-server/tests/combat.rs`, and `test_holes_and_patches_stay_where_they_were` in `client/ui/tests/test_combat.gd`.
- [x] **SYS-015** Overheat chain: fuses, then parts, then fire. _Accept:_ Forced overheat gives that order in a simulation test. (step 2; #systems) _Test:_ `sys_015_overheating_takes_fuses_then_parts_then_starts_fires` in `crates/tl-systems/tests/rules.rs`.
- [x] **SYS-016** Ships are disabled before they explode. _Accept:_ In 1,000 bot fights nearly all losses pass through a disabled state; share is reported. (step 3; S18; brief ship systems) _Test:_ `sys_016_ships_are_disabled_before_they_explode` in `crates/tl-systems/tests/battles.rs`.
- [x] **SYS-017** One player can fly, fight and land any ship. _Accept:_ Solo bot completes flight and landing in every shipped hull, including the carrier at step 6. (step 2; S25; #crew; brief crew) _Evidence:_ `tests/fleet.rs`: `every_ship_can_be_boarded_flown_and_left`, one player alone in each of the 22 ships, the carrier too, on the real server's game. Behind the `ships` preview.
- [x] **SYS-018** Player ships never have NPC crew. _Accept:_ No code path puts an NPC in a player ship's operating seat. (step 2; #crew; brief crew) _Test:_ `sys_018_nobody_computer_run_is_ever_aboard_a_players_ship` in `crates/tl-server/tests/refit.rs`, on the running server with raiders about and a prize clamped on to. Whole fights with every gang, a prize taken from each, leave only real people aboard players' ships, `sys_018_nobody_computer_run_sits_in_a_players_ship_whoever_attacks` in `crates/tl-combat/tests/roles.rs`, and `sys_018_no_computer_run_crew_on_player_ships` in `crates/tl-systems/tests/rules.rs`.
- [x] **SYS-019** Crew strength 0.9/2.4/3.7/5 for 1/2/3/4. _Accept:_ Bot tournament results fall within 10% of targets. (step 2; #crew; brief crew) _Test:_ `sys_019_crew_strength` in `crates/tl-combat/tests/strength.rs`, fought with the game's own rules.
- [ ] **SYS-020** Gunner role: turrets, mining or salvage arm aim. _Accept:_ Works in fight, descent and work contexts as listed. (step 2; #crew) _So far:_ gunners aim turrets in the running game, `crates/tl-server/tests/battle.rs`.
- [x] **SYS-021** Engineer role: power, fuses, fires, fuel pumping, range. _Accept:_ Crewed engineer measurably extends survival and range. (step 2; #crew) _Evidence:_ `crates/tl-systems/tests/rules.rs`: `sys_021_an_engineer_stretches_fuel_and_power`; `crates/tl-systems/tests/battles.rs`: `sys_021_an_engineer_keeps_the_ship_alive`.
- [x] **SYS-022** Scanner role: earlier targets, jamming, weak spots, wind and ground reading. _Accept:_ Detection range and jam success rise when seat is filled. (step 2; #crew) _Evidence:_ `crates/tl-systems/tests/rules.rs`: `sys_022_a_scanner_sees_further_and_jams_better`.
- [ ] **SYS-023** Loader and medic roles: torpedo reload, strapping, treatment, boarder defence. _Accept:_ Each action works from the hold or sick bay. (step 3; #crew)
- [x] **SYS-024** NPC ships follow the same solo and crew rules. _Accept:_ Hitting an NPC engineer room stops its repairs. (step 2; #crew; brief crew) _Evidence:_ `crates/tl-combat/tests/roles.rs`: `sys_024_hitting_the_engineer_stops_a_raiders_repairs`, `sys_024_another_engineer_takes_over_the_job_of_one_who_fell_on_the_way`; `crates/tl-combat/tests/fights.rs`: `raiders_go_for_a_freighter_and_she_mends_what_they_do`. Raiders and freighters fly, shoot and mend with the same rules, parts and crew posts as players.
- [ ] **SYS-025** Carrier can be flown alone, slowly, turrets silent, lands only on wide ground. _Accept:_ Solo carrier landing passes on a wide site and is refused on narrow ones. (step 6; #crew)

## CHR: Characters, health and armour

- [x] **CHR-001** Character creator: blend up to four heads, drag points, add skin, scars, hair, beard, make-up. _Accept:_ Creates and reloads an identical face; injury scars can be removed at a clinic. (step 4; C01; brief on foot) _Evidence:_ `crates/tl-server/tests/looks.rs` for the face that comes back the same; `crates/tl-server/tests/fight.rs`: `a_bad_head_wound_leaves_a_scar_until_a_clinic_removes_it`; `client/ui/tests/test_look.gd` for the screen; `client/test/tests/loops.gd` (`play_scars`) for the clinic. Injuries and the clinic are behind the `fight` preview.
- [x] **CHR-002** Light, medium, heavy at 20/30/40% plus powered heavy suit needing charge. _Accept:_ Damage tests match; uncharged powered suit cannot walk. (step 4; C02) _Evidence:_ `crates/tl-gear/tests/armour.rs`: `listed_protection_is_twenty_thirty_forty`, `powered_suit_needs_charge_and_all_its_pieces`. Behind the `fight` preview.
- [ ] **CHR-003** Eight mixable pieces with shared mounts. _Accept:_ Every maker mix renders without clipping: skin suit, pressure suit, helmet, chest, arms, legs, boots with gloves, pack. (step 4; C03; brief on foot) _So far:_ `art/gear/test_armour.py` lets no mix get worse, but 229 pairs of pieces are still more than 5 mm inside each other in some pose (`art/gear/posed_known.json`).
- [x] **CHR-004** Chest has a fixed loop grid you fill. _Accept:_ Loadout is what other players see. (step 4; C04) _Evidence:_ `crates/tl-server/tests/gear.rs`: `others_are_told_what_hangs_on_the_chest_and_it_changes_as_it_is_used`; `client/gear/tests/chest_load_test.gd` draws it.
- [x] **CHR-005** **[STEP 1]** Two suit layers: skin suit for temperature, pressure suit for air. _Accept:_ A tear leaks air and is hand patched in 10 s. (step 1; C05) _Evidence:_ `crates/tl-server/tests/survive.rs`: `a_tear_empties_the_gauge_and_ten_seconds_by_hand_shut_it`, `an_empty_suit_brings_someone_home_and_not_to_the_morgue`.
- [x] **CHR-006** Three pack sizes with weight; removable and shareable. _Accept:_ Over-limit load tires faster and jumps lower; light chest refuses heavy pack. (step 3; C06) _Evidence:_ `crates/tl-server/tests/survive.rs`: `a_load_over_the_limit_tires_sooner_and_jumps_lower`; `crates/tl-server/tests/bag.rs`: `a_light_chest_refuses_a_heavy_pack`, `a_full_backpack_taken_off_is_picked_up_with_everything_in_it`.
- [x] **CHR-007** Suits show warmth, air and dose; coldest and hottest piece both count. _Accept:_ Wrong suit gives minutes, not instant death, on Sill and Vantry midday. (step 5; C07; P09) _Evidence:_ `crates/tl-server/tests/survive.rs`: `the_wrong_suit_gives_minutes_on_sill_and_at_vantry_at_midday` (12 and 23 minutes until the cold or heat is all the way in), `a_dose_builds_outside_and_not_indoors`; `client/ui/tests/test_hud.gd` for the words, `client/test/tests/loops.gd` `heat`.
- [x] **CHR-008** Slow hunger and thirst; hot meal gives small long stamina boost. _Accept:_ About one meal per several-hour session; galley works. (step 7; C08) _Evidence:_ `crates/tl-server/tests/survive.rs`: `a_galley_feeds_someone_and_a_counter_wants_paying`; `crates/tl-body/tests/needs.rs`: `one_meal_lasts_an_evening_and_hunger_never_harms`, `a_heavy_load_tires_sooner_and_a_hot_meal_helps`; `client/test/tests/loops.gd` `meal` cooks one in a Tern.
- [x] **CHR-009** Six body parts, three injury steps, armour shows damage. _Accept:_ Each part and step has a symptom test. (step 4; C09; brief on foot) _Evidence:_ `crates/tl-body/tests/body.rs`: `every_part_and_step_has_a_symptom`; the locker and the Gear page list what is left of each plate (`client/fight/tests/run.gd`).
- [x] **CHR-010** Three grades of medical bed; ship sick bay is middle grade and needs stock. _Accept:_ Respawn range follows grade; empty stock blocks it. (step 4; C10; brief on foot) _Evidence:_ `crates/tl-server/tests/fight.rs`: `a_ships_sick_bay_wakes_people_only_while_it_has_supplies` and `a_bed_wakes_people_only_as_far_away_as_its_grade_reaches`.
- [x] **CHR-011** Downed state: talk, light flare, press one wound, be rescued. _Accept:_ Each action slows or signals as designed. (step 4; C11; brief on foot) _Evidence:_ `crates/tl-server/tests/downed.rs`: `someone_down_can_still_be_heard_and_read`, `a_flare_is_seen_by_those_about_and_marked_for_friends` and three more.
- [x] **CHR-012** Equipped gear returns worn; backpack items stay on the body. _Accept:_ Item totals before and after death are equal. (step 4; C12; brief failure) _Evidence:_ `crates/tl-server/tests/fight.rs`: `shots_go_through_armour_put_someone_down_and_death_loses_nothing`.
- [x] **CHR-013** Armour lowers turning tolerance, shown per piece. _Accept:_ Blackout threshold falls by the displayed amount. (step 4; C13) _Evidence:_ `crates/tl-server/tests/survive.rs`: `a_hard_turn_puts_out_who_wears_heavy_plates_sooner_by_what_the_locker_says`.
- [x] **CHR-014** Nine clothing kinds with local shop styles. _Accept:_ Eyewear, footwear, gloves, headgear, legwear, outerwear, shirts, belts, patches all sold. (step 5; C14) _Evidence:_ `crates/tl-server/tests/clothes.rs`: `all_nine_kinds_are_sold_and_paid_for_in_both_shops_without_any_preview`; `client/character/tests/run.gd` puts each on all four bodies, and `client/ui/tests/test_clothes.gd` tries, buys and wears them.
- [x] **CHR-015** Maker colours plus free paint of two colours, trim, wear, number; crew schemes. _Accept:_ Saved scheme applies to all crew. (step 4; C15) _Evidence:_ `crates/tl-server/tests/scheme.rs`, two tests on a real server.
- [x] **CHR-016** Five armour makers, three weights each, readable by outline. _Accept:_ Harrow, Ostrell, Reefwright, Calloway & Finch, Dray & Sons pass a silhouette test. (step 4; C16; #people) _Evidence:_ `python art/gear/check_armour.py outline`: all 15 sets matched to their maker from five angles they were not learned at, 64 pixels tall. No person has been asked yet.
- [x] **CHR-017** Suit locker screen as pictured. _Accept:_ Shows weight, protection, heat range and flying effect live. (step 4; #people; brief UI) _Evidence:_ `crates/tl-gear/tests/locker.rs`: `the_locker_lines_say_what_changes_and_whether_it_is_good`; `client/gear/tests/locker_screen_test.gd` for the screen; `client/fight/tests/play.gd` wears and removes a piece on a real server. Behind the `fight` preview.
- [x] **CHR-018** **[STEP 1]** Walk, run, climb, swim and zero-g movement. _Accept:_ All pass the ANI checks at every speed and direction. (step 1; brief on foot) _Evidence:_ `crates/tl-foot/tests/mover.rs` for the movement; `crates/tl-foot/src/anim/tests.rs` for the animation, with the tests under ANI-001 and ANI-002 and `every_change_of_stance_is_smooth_whenever_it_happens`.

## GUN: Guns on foot

- [x] **GUN-001** Nine kinds: pistol, short gun, shotgun, rifle, long gun, support gun, launcher, thrown, blade. _Accept:_ Every kind is usable; no maker builds all nine. (step 4; G01) _Evidence:_ `crates/tl-gear/tests/data.rs`: `nine_kinds_eight_makers_and_nobody_makes_everything`; `crates/tl-gear/tests/shooting.rs`: `every_gun_fires_and_runs_dry`; `crates/tl-gear/tests/thrown.rs`: `everything_drifts_in_free_fall_until_it_touches`, `takedowns_only_from_behind_and_knock_out_leaves_them_alive`. Behind the `fight` preview.
- [x] **GUN-002** Eight gun makers that each change how a gun works. _Accept:_ Harrow field-fixable, Ostrell shared parts, Reefwright self-mending, Halloran light and hot, Calloway exact and dear, Dray cheap, Patchwork unique, Kettle & Pike no power, never jams. (step 4; G02; #guns; brief on foot) _Evidence:_ `crates/tl-gear/tests/data.rs`: `makers_keep_their_character`, `patchwork_guns_differ_and_even_out`, `fitting_rules`; `crates/tl-gear/tests/shooting.rs`: `reefwright_mends_and_harrow_repairs_in_the_field`, `kettle_never_jams_and_dirt_slows_everything_else`. Behind the `fight` preview.
- [x] **GUN-003** Bullets, rail, beam and cutting heat. _Accept:_ Bullets weigh and kick more in low gravity; energy guns use batteries and heat. (step 4; G03) _Evidence:_ `crates/tl-server/tests/guns.rs`: a bullet gun kicks more where weight is low, and an energy gun uses up its battery and heats.
- [x] **GUN-004** Eight part places on a rifle, plus handle and finish. _Accept:_ Sight, muzzle, barrel, shroud, front grip, light, stock, magazine; size and maker limits enforced. (step 4; G04) _Evidence:_ `crates/tl-gear/tests/data.rs`: `every_part_fits_something_and_every_place_has_a_choice`, `fitting_rules`. Behind the `fight` preview.
- [x] **GUN-005** About 40 functional parts. _Accept:_ At least 40 parts, none colour-only. (step 4; G05; brief on foot) _Evidence:_ `crates/tl-gear/tests/data.rs`: `every_part_gains_and_costs` over 44 parts; each has a model (`tests/models.rs`: `every_part_has_a_model`).
- [x] **GUN-006** Every part has a gain and a cost, shown before buying. _Accept:_ Data test fails any part without both; seven bars shown. (step 4; G06; brief on foot; #guns) _Evidence:_ `crates/tl-gear/tests/data.rs`: `every_part_gains_and_costs`; `client/gear/tests/locker_screen_test.gd` for the bars. Behind the `fight` preview.
- [x] **GUN-007** Per-gun fire modes with a moving lever, charge rail, held cutter. _Accept:_ Lever animates before mode changes. (step 4; G07) _Evidence:_ `crates/tl-gear/tests/shooting.rs`: `lever_moves_before_the_mode_changes`, `rail_gun_charges_then_fires`, `cutter_burns_while_held`. Behind the `fight` preview.
- [x] **GUN-008** Magazines keep count, pack reload is longer, three round types. _Accept:_ Rounds are conserved through every reload and refill. (step 4; G08) _Evidence:_ `crates/tl-gear/tests/shooting.rs`: `rounds_are_never_made_or_lost`, `pack_reload_takes_longer`. Behind the `fight` preview.
- [x] **GUN-009** One handling sum from weight, length, stock, grip. _Accept:_ Long guns swing slower in corridors. (step 4; G09) _Evidence:_ `crates/tl-gear/tests/data.rs`: `long_guns_swing_slower_and_do_not_fit_in_corridors`. Behind the `fight` preview.
- [x] **GUN-010** Lowered, ready, aiming, and resting on objects; held breath uses suit air. _Accept:_ Sway falls when rested; air gauge drops. (step 4; G10) _Evidence:_ `crates/tl-server/tests/guns.rs`: `a_gun_laid_on_something_sways_less`; `crates/tl-server/tests/survive.rs`: `held_breath_uses_the_air_of_the_suit`.
- [x] **GUN-011** Plates wear where hit; hard tip rounds pierce light and medium but hurt bare skin less. _Accept:_ Damage matrix test. (step 4; G11) _Evidence:_ `crates/tl-gear/tests/armour.rs`: `round_types_against_each_weight`, `plates_wear_only_where_hit`. Behind the `fight` preview.
- [x] **GUN-012** Frag, flash, smoke, pulse, sealing foam, sticky light. _Accept:_ Foam seals doors and hull holes; all drift in zero-g until contact. (step 4; G12) _Evidence:_ `crates/tl-gear/tests/thrown.rs`: `foam_seals_doors_and_hull_holes_once_grown`, `everything_drifts_in_free_fall_until_it_touches`. Behind the `fight` preview.
- [x] **GUN-013** Knives, pry bar, hand cutter, takedowns with knock-out. _Accept:_ Knocked-out target counts as alive for bounty. (step 4; G13) _Evidence:_ `crates/tl-gear/tests/thrown.rs`: `takedowns_only_from_behind_and_knock_out_leaves_them_alive`; `crates/tl-server/tests/fight.rs`: `a_robber_brought_in_alive_pays_once`. Behind the `fight` preview.
- [x] **GUN-014** **[STEP 1]** One Dray & Sons multi-tool with beam, cutter, drill, med, patch, scan. _Accept:_ Tool exists at step 1 with beam, patch and scan working; other heads open with their jobs. (step 1; G14) _Evidence:_ `crates/tl-server/tests/handtool.rs` for the beam, sealer, scanner and medical head, `mining.rs` for the cutter and drill; `client/test/tests/loops.gd` `hand_tool` plays it.
- [x] **GUN-015** Craft guns from maker plans; better ore, better barrel; maker's name on it. _Accept:_ Creator name persists through trade. (step 7; G15) _Evidence:_ `crates/tl-craft/tests/crafts.rs`: `better_ore_makes_a_better_gun_with_the_makers_name_on_it`. Behind the `craft` preview.
- [x] **GUN-016** Dust and ice slow guns; warning sound well before a jam; quick clear. _Accept:_ Warning always precedes first jam. (step 4; G16) _Evidence:_ `crates/tl-gear/tests/shooting.rs`: `rough_sound_always_comes_long_before_a_jam`, `jam_is_a_quick_fix`. Behind the `fight` preview.
- [x] **GUN-017** Workbench screen and firing range before purchase. _Accept:_ Part change preview equals actual stats; range test needs no purchase. (step 4; #guns; brief UI) _Evidence:_ `crates/tl-gear/tests/locker.rs`: `the_workbench_preview_is_the_gun_you_get`; `crates/tl-gear/tests/range.rs`: `every_gun_can_be_tried_and_reloaded_for_nothing`; `crates/tl-server/tests/gear.rs`: `a_gun_tried_at_the_range_is_only_lent_and_hurts_nobody`; `client/gear/tests/range_test.gd`; `client/fight/tests/play.gd` goes there and back on a real server. Any gun, owned or for sale, is built whole, tried, and paid for at once without what the player has: `crates/tl-server/tests/fight.rs`: `a_gun_built_at_the_counter_costs_only_what_the_player_has_not_got`; `client/gear/tests/locker_screen_test.gd`; `client/fight/tests/play.gd`. Behind the `fight` preview.

## WLD: World

- [ ] **WLD-001** Tamber system: Ondra and rings, three moons, Corrin Ring, Grindstone belt, eight kinds of station. _Accept:_ Map lists all and each can be visited. (step 5; P01; brief world)
- [ ] **WLD-002** Oru 400 km, Sill 250 km, Hale 180 km across, day and night. _Accept:_ Full circumnavigation without a load; sun angle advances. (step 5; P02; brief world)
- [ ] **WLD-003** **[STEP 1]** Oru approach and Vantry pad area at full scale for step 1. _Accept:_ Descent from orbit to pad is continuous. (step 1; #order)
- [ ] **WLD-004** Vantry city, Corrin Yards town, Sill ice camp with bar, clinic, strip. _Accept:_ All services usable. (step 5; P03)
- [ ] **WLD-005** Vantry cable tram with four stops, plus taxis. _Accept:_ Rideable and missable; no player falls through in 1,000 bot rides. (step 5; P04; brief world)
- [ ] **WLD-006** Eight station builders, each distinct, same basics. _Accept:_ Pad, bed, fuel, repair, shop, job board at each; clinic where stated. (step 5; P05; #stations; brief world)
- [ ] **WLD-007** Stations built from one shared modular kit. _Accept:_ Kit pieces validated for size, collision and pivots. (step 5; #stations)
- [ ] **WLD-008** Harrow refinery with a walkable furnace floor. _Accept:_ Rushed batch costs and wastes more. (step 3; P06; #stations)
- [ ] **WLD-009** Land types per moon. _Accept:_ Oru five, Sill four, Hale three as listed, each captured. (step 5; P07)
- [ ] **WLD-010** Dust, ice and metal-dust storms move across the map. _Accept:_ Storm hides from scanners, drains suits, grounds light ships, visible approaching. (step 5; P08; brief world) _So far:_ three kinds that hide from scanners, drain suits and are seen coming, in `crates/tl-world/tests` and the server's. Nothing keeps light ships on the ground yet.
- [x] **WLD-011** Four cave types: sandstone, ice, flooded, lava tube. _Accept:_ More than one exit each; largest takes the rover. (step 5; P10; brief world) _Evidence:_ `crates/tl-world/tests/cave.rs`: `a_person_can_get_from_every_mouth_to_every_other`; `crates/tl-sim/tests/rover_cave.rs`: `a_cob_drives_through_the_largest_cave`
- [x] **WLD-012** First Landing: one site, five wings, restorable power, doors stay open. _Accept:_ State persists for the next crew. (step 5; P11; brief world) _Evidence:_ `crates/tl-server/tests/old_power.rs`: the order of the switches, the generator and the doors, and all of it after the server starts again. `crates/tl-sim/tests/outposts.rs`: `every_old_switch_of_first_landing_can_be_reached`, `the_old_doors_of_first_landing_hold_shut_and_let_people_through_open`. On for everyone.
- [x] **WLD-013** Lawless Grindstone station with colour keys, timed vault, one ship exit. _Accept:_ No patrols, no tax; run completes by bots. (step 5; P12; brief world) _Evidence:_ `crates/tl-server/tests/vault_run.rs`: `bots_rob_the_vault_and_carry_everything_to_their_ship` (the whole run on foot, and one pad), `no_law_no_patrol_and_no_tax_reach_the_station`, `the_vault_pays_once_and_keys_find_their_way_back`.
- [ ] **WLD-014** About 60 outposts from ten types. _Accept:_ Mine, farm, clinic, relay, garage, fort, smuggler camp, weather post, shelter, scrapyard. (step 5; P13; brief world)
- [x] **WLD-015** Two depots with physical cargo in and out. _Accept:_ Player crates visibly arrive and depart. (step 5; P14) _Evidence:_ `crates/tl-server/tests/depots.rs`: `crates_leave_one_depot_and_arrive_at_the_other_before_everybodys_eyes`, `a_tug_takes_only_what_is_paid_for_and_what_there_is_room_for`. The depots are the Harrow depot and the freight floor in Corrin\'s hall.
- [ ] **WLD-016** Carrier Patience plus about 20 wrecks; player wrecks persist. _Accept:_ Wreck survives server restart. (step 3; P15; brief world)
- [x] **WLD-017** Six animals: dune grazer, pack hunter, cave crab, ice eel, gas drifter, Sill giant. _Accept:_ Each passes ANI checks and can be scanned. (step 7; P16; brief world) _Evidence:_ `client/animals/tests/run.gd` and `cargo test -p tl-animals` for the ANI checks; `crates/tl-server/tests/animals.rs` for homes, behaviour and scanning in the running game. `client/audio/tests/animal_test.gd` for their voices. Part of the preview `animals`
- [ ] **WLD-018** **[STEP 1]** Home hangar with flat: bed, wardrobe, gun wall, trophy shelf, freight lift. _Accept:_ Step 1 ships one size at Corrin; four sizes and invites by step 5. (step 1; P17; #places)
- [x] **WLD-019** Player bases: claims, 12 modules, power, water, drones build offline, joined plots. _Accept:_ Base wears in storms and survives restarts. (step 7; P18; #places; brief social) _Evidence:_ `crates/tl-bases/tests/bases.rs`: `storms_wear_a_base_down_and_drones_mend_it`, `plots_join_and_rent_runs_out_kindly`, `a_crash_at_any_moment_loses_and_copies_nothing`. `crates/tl-server/tests/open_ground.rs` and `client/test/tests/loops.gd` (`play_homestead`, `play_fly_home`) for the trip there and home. On for everyone.
- [ ] **WLD-020** Belt with thin outer and rich unpatrolled middle; rings as quiet option. _Accept:_ Ore quality and danger rise inward. (step 3; P19)
- [ ] **WLD-021** Fuel skimming in Ondra's clouds with balloons and a storm station. _Accept:_ Deeper gas pays more and is more dangerous. (step 5; P20; brief world)

## JOB: Jobs

- [ ] **JOB-001** 17 jobs, each with 10+ variants, beginner to expert. _Accept:_ A job stays closed until 10 variants pass tests; bots finish each alone and in crews. (step 5; J05; brief jobs) _So far:_ 13 of the 17 have 11 variants each that bots finish alone and as a crew of two: `crates/tl-server/tests/peaceful.rs`: `a_careful_pilot_alone_finishes_every_job`, `a_careless_crew_of_two_finishes_every_job_for_less`. The four fighting kinds are left.
- [ ] **JOB-002** Job list shows route, danger, cost of mistakes, trust needed before accepting. _Accept:_ All fields match the server contract. (step 3; J06; #life; brief UI)
- [x] **JOB-003** **[STEP 1]** First delivery job. _Accept:_ Pick up, load, fly, land, hand over, get paid; survives reconnect at every stage. (step 1; #order; brief order) _Evidence:_ `tests/server.rs`: `four_players_deliver_their_first_crate`, `they_still_deliver_on_a_worse_line_that_keeps_dropping`; `tests/careless.rs`: `quitting_at_any_moment_and_coming_back_loses_nothing`.
- [ ] **JOB-004** Racing: Ring Cup in space, canyon cup in air. _Accept:_ Marked gates in a Tern up to unmarked night courses in tuned Volts; server times laps. (step 5; #jobs) _So far:_ 11 variants in `data/jobs/work/racing.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: tuned Volts.
- [ ] **JOB-005** Hauling. _Accept:_ 12 crates in a Tern up to a crewed Slow Lorry; rough landing breaks crates. (step 3; #jobs) _So far:_ 11 variants in `data/jobs/work/hauling.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: a crewed Slow Lorry with that many crates.
- [x] **JOB-006** Courier runs. _Accept:_ Timed small parcels up to unlabelled ones. (step 5; #jobs) _Evidence:_ `crates/tl-server/tests/peaceful.rs`: `a_careful_pilot_alone_finishes_every_job`, `a_careless_crew_of_two_finishes_every_job_for_less`.
- [ ] **JOB-007** Trading. _Accept:_ Water runs up to warehouses and standing orders, own money at risk. (step 3; #jobs) _So far:_ 11 variants in `data/jobs/work/trading.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: warehouses and standing orders.
- [x] **JOB-008** Surveying. _Accept:_ Scan, land, sample, sell map; finds may be sold, shared or kept. (step 5; #jobs) _Evidence:_ `crates/tl-server/tests/peaceful.rs`: `a_careful_pilot_alone_finishes_every_job`, `a_careless_crew_of_two_finishes_every_job_for_less`.
- [ ] **JOB-009** Fuel skimming. _Accept:_ Scoop level flight up to crewed tankers; gas goes to tanks only. (step 5; #jobs) _So far:_ 11 variants in `data/jobs/work/fuel_skimming.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: crewed tankers.
- [ ] **JOB-010** Smuggling. _Accept:_ Hidden panels, cool engine, false papers; one crate of spirits up to a person. (step 5; #jobs) _So far:_ 11 variants in `data/jobs/work/smuggling.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: false papers.
- [ ] **JOB-011** Mining. _Accept:_ Scan, sample, heat, crack, load, refine; overheating shatters rock; hand cutter up to asteroid crews. (step 3; #jobs) _So far:_ 11 variants in `data/jobs/work/mining.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: asteroid crews.
- [ ] **JOB-012** Salvage. _Accept:_ Make safe, cut seams, haul; experts restore and fly a dead ship home. (step 3; #jobs) _So far:_ 11 variants in `data/jobs/work/salvage.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: a dead ship that is flown home for real.
- [ ] **JOB-013** Repair. _Accept:_ Fault find, isolate, replace, test; patches up to keeping a warship alive in battle. (step 5; #jobs) _So far:_ 11 variants in `data/jobs/work/repair.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: a battle round the warship.
- [ ] **JOB-014** Bounty hunting. _Accept:_ Alive pays more; later targets trap, swap ships or bribe. (step 2; #jobs; #order)
- [ ] **JOB-015** Escort. _Accept:_ One fighter and one hauler up to leading a wing; chasing exposes the convoy. (step 2; #jobs; #order) _So far:_ `tl-combat` can run a freighter and a tagged gang for a job, `crates/tl-combat/src/hired.rs`. No job uses them yet.
- [x] **JOB-016** Piracy and boarding. _Accept:_ Disable, clamp, cut, take; crates up to whole ships. (step 4; #jobs) _Evidence:_ `crates/tl-server/tests/boarding.rs`: `a_raider_is_clamped_cut_open_taken_and_sold`, `crates_are_carried_off_a_prize_and_the_rest_goes_with_her`, `her_crew_fight_for_her_until_the_last_is_down`, `a_prize_outlasts_a_restart`; `crates/tl-server/tests/hired.rs`: `pirates_board_a_freighter_and_take_what_is_in_her_hold`. With real keys in the running game: `client/combat/tests/board.gd`.
- [ ] **JOB-017** Hired soldier. _Accept:_ Guard a door up to leading twenty people. (step 4; #jobs)
- [x] **JOB-018** Passengers. _Accept:_ Smooth ride, food and time raise tips; up to a liner with a secret guest. (step 5; #jobs) _Evidence:_ `crates/tl-server/tests/peaceful.rs`: `a_careful_pilot_alone_finishes_every_job`, `a_careless_crew_of_two_finishes_every_job_for_less`, `a_rough_ride_and_a_hot_hull_cost_pay`.
- [ ] **JOB-019** Medical rescue. _Accept:_ Find, stop bleeding, warm, deliver before clock ends; up to hospital in live battles. (step 5; #jobs) _So far:_ 11 variants in `data/jobs/work/medical_rescue.ron`, each finished by a bot alone and as a crew of two in `crates/tl-server/tests/peaceful.rs`. Left: a battle round the hospital.
- [x] **JOB-020** Investigation. _Accept:_ Scan scenes, compare stories; accusing wrongly has results. (step 5; #jobs) _Evidence:_ `crates/tl-server/tests/peaceful.rs`: `a_careful_pilot_alone_finishes_every_job`, `a_careless_crew_of_two_finishes_every_job_for_less`, `clues_choices_clouds_guests_and_seats_all_work`.

## ECO: Economy, contracts and property

- [ ] **ECO-001** Finite stock and prices that move only by making, moving, using. _Accept:_ No shop creates stock; seen prices show their age. (step 3; J01; #life; brief economy)
- [ ] **ECO-002** Five physical crate sizes; cold, fragile and live care. _Accept:_ Lift, strap, drop and break all work. (step 3; J02; brief economy)
- [x] **ECO-003** Four refining methods trading yield, cost, speed; hand improvement. _Accept:_ Outputs match published figures. (step 3; J03; brief economy) _Evidence:_ `crates/tl-market/tests/rules.rs`: `refining_gives_the_published_yield_and_a_little_for_care`, `no_refining_method_beats_another_outright`.
- [x] **ECO-004** Blueprints for guns, armour, tools, ship parts; dismantling teaches. _Accept:_ Better material gives better item. (step 7; J04; brief economy) _Evidence:_ `crates/tl-craft/tests/crafts.rs`: `better_ore_makes_a_better_gun_with_the_makers_name_on_it`, `taking_things_apart_teaches_and_never_pays`. Behind the `craft` preview.
- [ ] **ECO-005** Five trust steps with each maker, city and boss; reasons remembered. _Accept:_ Late, broken and rescue events each change trust; rivals react. (step 3; J07)
- [x] **ECO-006** Player contracts: flat, profit share, or both, in escrow. _Accept:_ Pay is locked at signing and released only on server-verified completion. (step 3; J10; #contracts; brief economy) _Evidence:_ `crates/tl-jobs/tests/deals.rs`: `every_kind_of_contract_pays_what_was_locked`, `a_share_follows_the_goods_even_when_a_friend_gets_them_free`.
- [ ] **ECO-007** Contract kinds: escort, guard, gunner, scout, survey, haul, load, repair, refuel, rescue, bounty on the wanted. _Accept:_ One automated test per kind. (step 3; #contracts) _Rules tested in_ `crates/tl-jobs/tests/deals.rs`: `every_kind_of_contract_pays_what_was_locked`, which goes through every kind in `data/jobs/contracts.ron`. _So far:_ haul, guard, escort, gunner and bounty can be posted, signed and paid in the running game, each with a test. The others are refused until the server can check them: refuel and rescue need a way to find the other ship from far off.
- [x] **ECO-008** Anti-cheat: agreed costs visible, cargo linked, minimum payment, end date, new-account limits. _Accept:_ Zero-price sale to a friend still pays the share. (step 3; #contracts) _Evidence:_ `crates/tl-jobs/tests/deals.rs`: `a_share_follows_the_goods_even_when_a_friend_gets_them_free`, `new_accounts_can_give_little_away_by_any_road`.
- [ ] **ECO-009** Player trade: send money, face to face swap, stalls, standing orders, hired haulers. _Accept:_ Trades are atomic under disconnect. (step 3; J18; brief economy)
- [x] **ECO-010** Money sinks: repair, fuel, docking, insurance; dumped or stolen goods sell lower. _Accept:_ 30-day simulated economy keeps price index within set band. (step 3; #life) _Evidence:_ `crates/tl-market/tests/long_run.rs`: `quiet_month_stays_in_band`, `busy_month_stays_in_band`.
- [x] **ECO-011** Property is never lost or duplicated. _Accept:_ Every credit and crate counted before and after across disconnect, full shard, blocked pad, stuck player, abandoned contract, crash. (step 3; brief failure; #testing) _Evidence:_ `tests/crowds.rs`: `eco_011_nothing_is_lost_or_doubled_whatever_happens_to_a_crowd`; `tests/abuse.rs`: `a_riot_leaves_everything_in_order`.
- [ ] **ECO-012** Contract and trade screens as pictured. _Accept:_ Four-place price comparison with age shown. (step 3; brief UI)

## LAW: Law and police

- [ ] **LAW-001** Four area levels: Calm, Watch, Crackdown, Lockdown at tax 2/4/7/10%. _Accept:_ Levels change patrols, firepower and sentences as in the table, and fall when quiet. (step 4; J08; #police; brief law) _So far:_ tax, sentences, how soon guards come and how many stand at Vantry change with the level and fall when quiet, in `crates/tl-law/tests/law.rs`, and in `crates/tl-server/tests/police.rs`: `more_and_heavier_guards_stand_at_vantry_as_the_threat_rises_and_go_as_it_falls`. Patrol ships come sooner, in greater number and heavier, in `crates/tl-server/tests/patrols.rs`: `a_higher_threat_sends_more_and_heavier_ships_sooner`, `a_lockdown_brings_one_warship_and_no_second`, `a_patrol_on_its_round_scans_a_clean_ship_and_flies_on`, `a_crackdown_puts_out_checkpoints_and_honest_people_are_soon_on_their_way`. Missing: boarding teams at Lockdown who are seen walking through the ship.
- [x] **LAW-002** Only reported murder, piracy and ship theft raise the level. _Accept:_ Unwitnessed crime changes nothing; jamming blocks a report. (step 4; #police) _Evidence:_ `crates/tl-law/tests/law.rs`: `only_reported_serious_crimes_raise_the_threat`; `crates/tl-server/tests/fight.rs`: `nobody_is_punished_for_an_unseen_murder_and_everybody_for_a_seen_one`. Behind the `fight` preview.
- [x] **LAW-003** Outlaws may be freely attacked until time served or paid. _Accept:_ Attacker gets no record. (step 4; #police; brief law) _Evidence:_ `crates/tl-law/tests/law.rs`: `outlaws_are_fair_game_until_they_pay_or_serve`. Behind the `fight` preview.
- [x] **LAW-004** Stray shield hits forgiven; steady fire, hull damage or kill is a crime. _Accept:_ Victim can forgive. (step 4; #police; brief law) _Evidence:_ `crates/tl-law/tests/law.rs`: `stray_shield_hits_are_forgiven_but_steady_fire_is_not`, `a_victim_can_forgive_an_assault_only`. Behind the `fight` preview.
- [x] **LAW-005** Crimes among friends or repeat pairs stop counting. _Accept:_ Collusion bots cannot raise tax. (step 4; #police) _Evidence:_ `crates/tl-law/tests/law.rs`: `five_colluders_cannot_raise_the_tax_or_live_off_bounties`, `friends_never_count_and_a_real_pirate_does`; `crates/tl-server/tests/police.rs`: `what_friends_do_to_each_other_costs_a_fine_and_brings_nobody`. Behind the `fight` preview.
- [x] **LAW-006** Patrol scan, stop, torch search; pay, talk, hide or run. _Accept:_ All four responses have outcomes. (step 4; #life) _Evidence:_ `crates/tl-law/tests/law.rs`: `every_answer_to_a_stop_has_its_own_outcomes`; `crates/tl-server/tests/police.rs`: `a_stop_over_goods_can_be_paid_and_then_they_are_left_alone`, `talking_without_papers_and_saying_nothing_both_end_in_a_record`, `walking_off_from_a_stop_is_running`, `a_guard_who_sees_banned_goods_stops_their_carrier`; from a ship, in `crates/tl-server/tests/patrols.rs`: `whoever_pays_a_patrol_loses_the_goods_and_keeps_a_clean_record`, `saying_nothing_to_a_patrol_is_a_search`, `whoever_runs_from_a_patrol_is_shot_at_until_she_stops`. Behind the `fight` preview.
- [x] **LAW-007** Player marshals: shifts, ranks from borrowed Stoat, alive arrests, reasoned stops on record. _Accept:_ Stop without visible cause is refused or penalised; wanted players cannot join. (step 4; #police; brief law) _Evidence:_ `crates/tl-law/tests/law.rs`: `marshals_need_a_clean_record_and_a_reason`; `crates/tl-server/tests/fight.rs`: `a_marshal_joins_beside_a_guard_and_a_stop_without_cause_is_refused`; `crates/tl-server/tests/police.rs`: `from_the_crime_to_the_way_home`, `a_marshal_loses_the_badge_for_three_stops_without_cause_or_shots_at_the_innocent`; `crates/tl-server/tests/patrols.rs`: `a_marshal_borrows_a_stoat_for_a_shift_and_a_gunship_with_rank`. Behind the `fight` preview.
- [x] **LAW-008** Marshal turned pirate gets double sentence; farming friends' arrests pays nothing; Lockdown call-up pays more. _Accept:_ One test each. (step 4; #police) _Evidence:_ `crates/tl-law/tests/law.rs`: `a_marshal_turned_pirate_serves_double`, `arresting_friends_pays_nothing`, `lockdown_calls_everyone_and_pays_double`; `crates/tl-server/tests/police.rs`: `a_lockdown_calls_up_every_marshal_once`. Behind the `fight` preview.
- [ ] **LAW-009** Prison mine on Hale, 5-40 min, offline time counts. _Accept:_ Dig, repair, cook, trade favours, escape; block earns time at weigh gate. (step 4; J09; brief law; #life)

## SOC: Social and living world

- [ ] **SOC-001** **[STEP 1]** Parties of 4, later 12, then linked crews of 50. _Accept:_ Shared markers, even or role pay split. (step 1; J11; brief social)
- [ ] **SOC-002** Companies: bank, ranks with permissions, hangar, paint, station. _Accept:_ Permission tests cover each rank action. (step 7; J12; brief social)
- [ ] **SOC-003** Company wars: both sign, goal, end date, escrowed stakes, hired allies to an agreed cap. _Accept:_ Bystander hits remain crimes; quitters stay targets one day; stakes pay the winner. (step 7; #wars; brief social)
- [ ] **SOC-004** **[STEP 1]** Proximity voice that fades and thins in a helmet, radio channels, speech as text. _Accept:_ Voice and text work with 4 players. (step 1; J13; brief social)
- [ ] **SOC-005** Mentors take the spare seat; cosmetic rewards, bonus after a month, private ratings. _Accept:_ Mentor cannot take money, cargo or ships from student. (step 2; #mentors; brief social)
- [ ] **SOC-006** Server-wide events grow from world state. _Accept:_ Patience shortage triggers an attack; result persists. (step 8; J15; brief social)
- [ ] **SOC-007** Six story lines of about 2 hours, voiced, inside the shared world. _Accept:_ Bot or reviewer completes each with timing logged. (step 7; J16; brief social)
- [x] **SOC-008** About 5,000 simulated residents with home, job, boss or ship. _Accept:_ Runs within server budget; only nearby ones have bodies. (step 7; J17; brief social) _Evidence:_ `crates/tl-residents/tests/people.rs`: `five_thousand_people_each_have_a_home_a_job_and_a_boss_or_ship`, `only_nearby_people_get_bodies`.
- [x] **SOC-009** About 40 named characters with memory. _Accept:_ Rosa and Vex refer to past player actions. (step 7; #life; brief social) _Evidence:_ `crates/tl-residents/tests/people.rs`: `rosa_and_vex_bring_up_what_you_did`. Behind the `stories` preview.

## NET: Multiplayer and servers

- [x] **NET-001** **[STEP 1]** Server-authoritative from day one. _Accept:_ Client sends intents only; forged position, damage, money and ammo messages are refused. (step 1; #online; brief multiplayer) _Evidence:_ `crates/tl-server/tests/cheats.rs`: `net_001_forged_position_damage_money_and_ammo_get_nowhere`; `tests/nonsense.rs`: `rude_clients_harm_nobody`.
- [x] **NET-002** **[STEP 1]** 4-player persistent dedicated server. _Accept:_ Four bots finish the delivery together; restart keeps state. (step 1; brief order; #order) _Evidence:_ `tests/server.rs`: `four_players_deliver_their_first_crate`, `they_still_deliver_when_the_server_is_killed_again_and_again`.
- [x] **NET-003** Fire events, not bullets, with seeded spread and lag rewind. _Accept:_ Two clients draw identical shots; burst is one message. (step 2; #online; brief multiplayer) _Evidence:_ `crates/tl-systems/tests/rules.rs`: `net_003_a_burst_is_one_message_that_everybody_draws_alike`; `crates/tl-combat/tests/fights.rs`: `net_003_shots_meet_the_target_where_the_shooter_saw_it`.
- [x] **NET-004** Never send unseen enemies. _Accept:_ Packet capture shows no hidden enemy data. (step 4; #online; brief multiplayer) _Evidence:_ `crates/tl-server/tests/cheats.rs`: `net_004_nothing_about_an_unseen_enemy_is_ever_on_the_line`.
- [x] **NET-005** 50 players in one spot. _Accept:_ 50 bots at one place meet tick budget. (step 5; #online; #order) _Evidence:_ `tests/crowds.rs`: `net_005_fifty_players_in_one_spot_keep_time`.
- [x] **NET-006** 500 per shard and in one battle; nearest 50 or so in full detail. _Accept:_ 500 bots hold target tick rate; result reported with hardware. (step 8; #online; brief multiplayer) _Evidence:_ `tests/crowds.rs`: `net_006_five_hundred_players_in_one_battle_keep_time`, with `--release`; reported in `crates/tl-server/SCALE.md`.
- [x] **NET-007** Indoor halls hold about 100, then a copy opens keeping friends together. _Accept:_ 101st player joins a copy; party never split. (step 5; #online; brief multiplayer) _Evidence:_ `crates/tl-server/tests/copies.rs`: `the_101st_player_is_in_a_copy_and_finds_free_floor_there`, `a_party_is_never_split`; `crates/tl-match/tests/placing.rs`: `the_101st_guest_gets_a_copy_and_groups_stay_whole`.
- [ ] **NET-008** Area servers hand over and split under load. _Accept:_ Border crossing has no visible hitch or item loss. (step 8; #online)
- [x] **NET-009** Matching order: group, friends, company, past contacts, seen people. _Accept:_ Placement simulation follows that order and keeps stranger space. (step 5; #friends; brief multiplayer) _Evidence:_ `crates/tl-match/tests/placing.rs`: `closer_ties_win_in_the_promised_order`, `one_company_never_fills_a_shard`.
- [x] **NET-010** Leader reunites the group with one button. _Accept:_ Members move when safe; full shard finds one that fits. (step 5; #friends; brief multiplayer) _Evidence:_ `crates/tl-match/tests/placing.rs`: `a_leader_gathers_everyone_who_can_come`; `crates/tl-server/tests/cluster.rs`: `strangers_fill_one_shard_then_the_next_and_the_leader_brings_a_friend_over`.
- [x] **NET-011** No shard switch in combat, with stolen cargo or a bounty; blocks respected. _Accept:_ Each case is refused. (step 5; #friends; brief multiplayer) _Evidence:_ `crates/tl-match/tests/placing.rs`: `nobody_leaves_a_fight_a_theft_or_a_bounty_behind`, `blocked_people_are_kept_apart_while_there_is_room`.
- [ ] **NET-012** **[STEP 1]** Small self-hosted servers. _Accept:_ Documented download starts a playable server on a clean machine. (step 1; brief multiplayer)
- [ ] **NET-013** **[STEP 1]** Physics for bullets, debris and NPC ships in a separate module. _Accept:_ Module has its own tests and no engine dependency. (step 1; #online)

## UIX: UI, controls and access

- [ ] **UIX-001** **[STEP 1]** Minimal HUD and readable cockpit screens. _Accept:_ Screens legible at 1080p in capture review. (step 1; brief UI; #places) _So far:_ 61 of the 76 screens that pilots look at have letters of 10 pixels (8 on lesser ones) at 1080p, measured by `client/ui/tests/test_cockpit_reading.gd`, which lists the 15 whose glass is too small or far.
- [x] **UIX-002** **[STEP 1]** Wrist device with nine apps: jobs, map, money, crew, health, ship, friends, news, law. _Accept:_ Step 1 ships jobs, map, money, crew, ship, health; rest by their steps; game never pauses, others see it. (step 1; J14; brief UI; #life) _Evidence:_ `client/ui/tests/test_wrist.gd`: `test_every_wrist_app`; `client/ui/tests/test_root.gd`: `test_the_game_goes_on_behind_the_wrist`; `crates/tl-server/tests/fight.rs`: `others_see_who_reads_their_slate_and_only_when_an_arm_is_free`; `client/boot/tests/run.gd` for the arm and the slate that the others see.
- [x] **UIX-003** System map shows trip, fuel, weather, who is there. _Accept:_ Values match the server. (step 5; #places; brief UI) _Evidence:_ `crates/tl-client/tests/map.rs`, against a real server: `minutes_and_fuel_to_every_place_are_the_servers`, `a_trip_that_is_flown_takes_the_minutes_and_the_fuel_on_the_map`, `the_weather_on_the_map_is_the_servers_at_that_place_and_time`, `the_party_is_on_the_map_where_the_server_has_them`, `strangers_are_a_number_and_only_where_there_is_law`, `the_law_on_the_map_is_what_the_server_says_to_those_who_are_there`; `client/ui/tests/test_wrist.gd`: `test_the_map_says_who_is_there_and_how_the_law_is`. The party is behind the `social` preview and the law behind `fight`.
- [x] **UIX-004** **[STEP 1]** Subtitles on, full remapping, one-handed layouts, colour-safe cues, text size, low shake, controller and flight stick. _Accept:_ Every action reachable by keyboard, controller and stick. (step 1; J22; brief UI) _Evidence:_ `client/ui/tests/test_input.gd`: `test_every_action_works_from_every_device`, `test_one_handed_layouts`, `test_press_once_instead_of_holding`; `client/ui/tests/test_keyboard.gd`: typing without a keyboard; `client/ui/tests/test_hud.gd`: `test_status_colours_stay_apart_for_those_they_are_for`. Made-up events only: no real controller or stick has been used.
- [ ] **UIX-005** VR cockpit once ships are finished. _Accept:_ Headset test needs hardware; ships as experimental until tested. (step 6; J22)

## AUD: Audio, music, effects

- [x] **AUD-001** **[STEP 1]** Sparse music, one theme per place and maker, only at real moments. _Accept:_ Trigger list documented; no looping bed. (step 1; J19; brief audio) _Evidence:_ `client/audio/tests/music_test.gd`: "is in the lists of moments", "is not marked as a loop", "music stays rare", and each moment with those beside it that have none.
- [x] **AUD-002** **[STEP 1]** Only your ship is heard in space. _Accept:_ Other ships' sounds are absent in vacuum. (step 1; #life; brief audio) _Evidence:_ `client/audio/tests/run.gd`: "another ship is silent in space", "sound needs air at both ends".
- [ ] **AUD-003** Distinct engine voice per maker. _Accept:_ Blind test names all seven. (step 6; #life; brief audio) _So far:_ all seven sound different to the listener in `art/audio/engine_check.py`, 176 of 176 ships and distances. No person has taken a blind test yet.
- [ ] **AUD-004** Convincing storms, fire and weighty animation. _Accept:_ Capture review against artifact passes. (step 5; brief audio) _So far:_ walls, lightning, ice and metal-dust storms, and fire with smoke; no one has compared them with the artifact yet.

## MON: Free to play

- [ ] **MON-001** **[STEP 1]** Whole game free, starter ship included. _Accept:_ No content check depends on payment. (step 1; J20; J21; #free; brief money)
- [ ] **MON-002** Shop sells looks only. _Accept:_ Data test: shop items carry no gameplay stats; paints, outfits, finishes, decor, emotes, horns, glows. (step 4; #free; brief money)
- [ ] **MON-003** Never sell ships, credits, storage, speed, insurance, slots, random boxes. _Accept:_ Automated rule rejects such items. (step 4; #free; brief money)
- [ ] **MON-004** Fair looks: no hiding, maker outline kept; best looks only earned. _Accept:_ Visibility and silhouette test on every skin. (step 4; #free)
- [ ] **MON-005** Real payments off until an account is supplied. _Accept:_ No payment code active in any build. (step 4; brief money)

## ANI: Animation checks

- [x] **ANI-001** **[STEP 1]** Walk direction: planted foot moves back past the body. _Accept:_ Tested for walk, run, crouch, sidestep, stairs, all speeds and bodies. (step 1; #testing; #backwards; brief quality) _Evidence:_ `crates/tl-foot/src/anim/tests.rs`: `planted_feet_never_slide_and_move_back_past_the_body`, `feet_step_in_turn_and_swing_forwards`, `starting_stopping_and_turning_never_slide`, `stairs_are_stepped_on_not_through`, on three body sizes, six speeds and crouching, in 16 directions.
- [x] **ANI-002** **[STEP 1]** Swim and zero-g: strokes push back, head leads. _Accept:_ Tested at all speeds and directions. (step 1; #backwards; brief quality) _Evidence:_ `crates/tl-foot/src/anim/tests.rs`: `swimmers_go_head_first_and_push_water_back`, `floating_people_lean_towards_where_they_go`.
- [ ] **ANI-003** **[STEP 1]** Model facing checked before any animation. _Accept:_ Every body, animal, vehicle, ship passes a forward-axis test. (step 1; #backwards; brief quality)
- [ ] **ANI-004** **[STEP 1]** Start and end poses in order. _Accept:_ Sit starts standing; door starts shut. (step 1; #backwards)
- [x] **ANI-005** **[STEP 1]** Event order lists per action. _Accept:_ Old magazine leaves before new enters. (step 1; #backwards) _Test:_ `old_magazine_leaves_before_the_new_one_enters` in `crates/tl-gear/tests/shooting.rs`, and what is drawn in `client/gear/tests/gun_handling_test.gd`.
- [ ] **ANI-006** **[STEP 1]** Independent second look at clips. _Accept:_ Reviewer describes clip without label; mismatch opens an issue. (step 1; #backwards)
- [ ] **ANI-007** **[STEP 1]** No jumps, foot sliding, missed hands or clipping. _Accept:_ Each allowed transition tested at start, middle and end. (step 1; #testing; brief quality)
- [x] **ANI-008** **[STEP 1]** Deliberate reverse play only when marked. _Accept:_ Unmarked negative speed fails CI. (step 1; #backwards) _Test:_ `test_the_client_passes` in `tools/check/anim/test_reverse.py`, over every client script.

## QAT: Testing and quality

- [ ] **QAT-001** **[STEP 1]** Automated tests for every job, ship, door, menu, save and transaction. _Accept:_ Coverage list generated from data; anything untested fails CI. (step 1; #testing; brief quality)
- [ ] **QAT-002** **[STEP 1]** Doors, lifts, seats, ladders used thousands of times, by two at once, in moving ships. _Accept:_ Zero stuck or fallen players. (step 1; #testing)
- [x] **QAT-003** **[STEP 1]** Bad network tests. _Accept:_ Delivery passes at 200 ms, 5% loss and forced drops. (step 1; #testing; brief quality) _Test:_ `they_still_deliver_on_a_worse_line_that_keeps_dropping` in `tests/server.rs`, on a simulated line.
- [ ] **QAT-004** 500-bot load and weeks-long soaks. _Accept:_ Memory, tick time and property sums stay stable; run length reported. (step 8; #testing; brief quality)
- [ ] **QAT-005** **[STEP 1]** Each fixed bug gains a regression test. _Accept:_ PR check requires a linked test. (step 1; #testing; brief quality)
- [ ] **QAT-006** **[STEP 1]** No step starts until the last one's tests pass; property-loss bugs stop new work. _Accept:_ Release gate enforces it. (step 1; #testing)
- [ ] **QAT-007** 60 fps on a mid-range PC. _Accept:_ Measured on real GPU hardware, never claimed from software rendering. (step 8; brief quality)
- [ ] **QAT-008** **[STEP 1]** Captures compared with the artifact. _Accept:_ Capture set per step with fix list. (step 1; brief quality)
- [ ] **QAT-009** **[STEP 1]** Public known-faults list. _Accept:_ Linked from README and current each release. (step 1; #testing)
- [ ] **QAT-010** **[STEP 1]** Never claim untested results. _Accept:_ Release notes list tested and untested items. (step 1; brief quality)

## REP: Repository, originality, release

- [ ] **REP-001** **[STEP 1]** Public repo owned end to end: issues, branches, CI, versions, tags, releases. _Accept:_ Tagged release with builds comes out of CI. (step 1; brief GitHub)
- [ ] **REP-002** **[STEP 1]** Own PRs merged only when checks pass; no secrets committed. _Accept:_ Branch rule and secret scan active. (step 1; brief GitHub)
- [ ] **REP-003** **[STEP 1]** Full docs maintained. _Accept:_ Build, play, server, contributing and architecture docs match the release. (step 1; brief GitHub)
- [ ] **REP-004** **[STEP 1]** Requirements checklist and style guide in repo. _Accept:_ Both committed under docs. (step 1; brief inspect)
- [ ] **REP-005** **[STEP 1]** Only original or licensed code, art, audio, fonts; sources logged. _Accept:_ Licence log covers every third-party file, checked in CI. (step 1; brief originality)
- [ ] **REP-006** **[STEP 1]** Nothing copied from Star Citizen or others. _Accept:_ Review of names, shapes and text each release. (step 1; brief originality)
- [ ] **REP-007** **[STEP 1]** Title conflict check. _Accept:_ Web check logged; legal check remains the owner's. (step 1; brief originality; #order)
- [ ] **REP-008** Public release with builds, server package and docs that a new player can use unaided. _Accept:_ Clean-machine install and first delivery succeed. (step 8; brief done)
- [ ] **REP-009** All content in, stable, no critical bugs. _Accept:_ Every box in this file is ticked with evidence. (step 8; brief done)

## Ship roster (reference for SHP items)

| Maker | Small | Medium | Large |
|---|---|---|---|
| Harrow | Pick 12 m | Drudge 37 m | Slow Lorry 205 m |
| Ostrell Heavy | Stoat 17 m solo, 24 m crew | Mastiff 34 m | Patience 300 m |
| Reefwright | Fry 17 m | Conger 30 m | Shoal 140 m |
| Dray & Sons | Wren 14 m | Tern 40 m | Gannet 120 m |
| Calloway & Finch | Linnet 15 m | Evensong 43 m | Nocturne 180 m |
| Halloran Volt | Arc 44 19 m | Relay 30 m | Meridian 90 m |
| Patchwork Union | Stray 10 m | Magpie 35 m | Commons 160 m |

## Conflicts and how they are settled

The brief is newer, so it wins, unless it is only less specific. Then the artifact fills in the detail.

| Topic | The difference | Settled as |
|---|---|---|
| Shape in air | Artifact and brief give every ship lift, stall and gliding; Stephen, 31 Dec 2026, says ships need not be aerodynamic and may use VTOL if the design makes sense, at a higher fuel cost in air | Stephen's newer rule wins. See FLT-003 and FLT-005 |
| Gun makers | The comparison row says six; the artifact's gun section and the brief say eight | Eight (brief) |
| Air intakes | Older hangar art shows ducted fans, and the styles page asks for "deep intakes" on Ostrell | Rockets only, no intakes (brief). Take surface and mood from those pictures, not the engines |
| NPC crew | Artifact mentions a liner "with staff" | No NPC operates a player ship (brief). Liner staff may be passengers' service NPCs only, with no ship function |
| Wreck lifetime | One row says a day, another says until salvaged | At least a day as a live, boardable site, then it stays as a salvageable hull. Matches "wrecks persist" (brief) |
| Sentence length | Brief says 5-40 minutes; Lockdown doubles sentences | 40 minutes is the cap after multipliers (brief) |
| Slow Lorry length | 210 m in job text, 205 m in the ship table | 205 m |
| Grindstone | Used for both the belt and a gutted station | Belt is the Grindstone; the site is Grindstone Station |
| Bounties before law | Bounties open in step 2, law in step 4 | Step 2 bounties target NPC outlaws only |
| 500 players | Artifact says it needs funding and a team; brief sets it as the target | Target stays (brief). Only bot-tested numbers are claimed until real players test it |
| Human judgement | Artifact wants people judging feel; brief wants autonomous work | Independent AI review, with Stephen's playtests welcome but not blocking |
| Step 1 places | Brief says "hangar"; artifact says a hangar on Corrin Ring and a pad in Vantry | Artifact detail used |
| Multi-tool | Row puts all six heads in step 1, but mining, cutting and healing come later | Tool in step 1; heads switch on with their jobs |

## Open decisions (defaults apply until playtested)

- Economy drift band, assist default strengths and tick rate need numbers from the technical plan.
- Voice acting for stories and tower: recorded, or licensed synthetic. Default is licensed synthetic, logged.
- VR, 60 fps and controller or stick feel need real hardware to verify.

## Comparison row index

| Row | Part of the game | Requirements |
|---|---|---|
| C01 | Making your face | CHR-001 |
| C02 | Armour weights | CHR-002 |
| C03 | Separate pieces | CHR-003 |
| C04 | What a chest piece carries | CHR-004 |
| C05 | Undersuit | CHR-005 |
| C06 | Backpacks | CHR-006 |
| C07 | Heat and cold | CHR-007 |
| C08 | Food and drink | CHR-008 |
| C09 | Injuries | CHR-009 |
| C10 | Medical beds | CHR-010 |
| C11 | Being knocked down | CHR-011 |
| C12 | Death and your gear | CHR-012 |
| C13 | Flying in armour | CHR-013 |
| C14 | Everyday clothes | CHR-014 |
| C15 | Colours | CHR-015 |
| C16 | Armour makers | CHR-016 |
| G01 | Kinds of gun | GUN-001 |
| G02 | Makers with their own character | GUN-002 |
| G03 | Bullets and energy | GUN-003 |
| G04 | Places to fit parts | GUN-004 |
| G05 | How many parts there are | GUN-005 |
| G06 | What a part does | GUN-006 |
| G07 | Fire modes | GUN-007 |
| G08 | Magazines and reloading | GUN-008 |
| G09 | Kick and handling | GUN-009 |
| G10 | Breath and stance | GUN-010 |
| G11 | Armour against guns | GUN-011 |
| G12 | Thrown things | GUN-012 |
| G13 | Knives | GUN-013 |
| G14 | The multi-tool | GUN-014 |
| G15 | Making your own guns | GUN-015 |
| G16 | Wear and dirt | GUN-016 |
| S01 | Ships and vehicles | SHP-001, SHP-004 |
| S02 | Ship makers | SHP-002 |
| S03 | Ship roles | SHP-003 |
| S04 | Parts inside a ship | SYS-001 |
| S05 | Part sizes | SYS-002 |
| S06 | Part grades and types | SYS-003 |
| S07 | Ship gun types | SYS-004 |
| S08 | Gun sizes and mounts | SYS-005 |
| S09 | Missiles, torpedoes and bombs | SYS-006 |
| S10 | Turrets | SYS-007 |
| S11 | Shields | SYS-008 |
| S12 | Armour | SYS-009 |
| S13 | Power sharing | SYS-010 |
| S14 | Engineer screen | SYS-011 |
| S15 | Fuses | SYS-012 |
| S16 | Fires | SYS-013 |
| S17 | Repair in flight | SYS-014 |
| S18 | How ships die | SYS-016 |
| S19 | Flight modes | FLT-001 |
| S20 | Flight help | FLT-002 |
| S21 | Flying in air | FLT-003, FLT-014 |
| S22 | Long-range travel | FLT-007, FLT-008 |
| S23 | Stopping other travellers | FLT-018 |
| S24 | Landing and traffic control | FLT-009 |
| S25 | Crew seats | SYS-017 |
| S26 | Insurance and claims | SHP-012 |
| S27 | Ground vehicles | SHP-013 |
| S28 | Paints | SHP-011 |
| P01 | Size of the home system | WLD-001 |
| P02 | World size | WLD-002 |
| P03 | Landing zones | WLD-004 |
| P04 | Getting round a city | WLD-005 |
| P05 | Rest stops | WLD-006 |
| P06 | Refineries | WLD-008 |
| P07 | Land types | WLD-009 |
| P08 | Weather | WLD-010 |
| P09 | Heat, cold and radiation | CHR-007 |
| P10 | Caves | WLD-011 |
| P11 | Underground sites | WLD-012 |
| P12 | Zones where anyone can shoot anyone | WLD-013 |
| P13 | Outposts | WLD-014 |
| P14 | Warehouses | WLD-015 |
| P15 | Wrecks and lost places | WLD-016 |
| P16 | Wildlife | WLD-017 |
| P17 | Your own hangar | WLD-018 |
| P18 | Building your own base | WLD-019 |
| P19 | Asteroid belt | WLD-020 |
| P20 | Clouds of a gas giant | WLD-021 |
| J01 | Buying and selling goods | ECO-001 |
| J02 | Cargo boxes | ECO-002 |
| J03 | Refining ore | ECO-003 |
| J04 | Crafting and blueprints | ECO-004 |
| J05 | Types of work on offer | JOB-001 |
| J06 | The job list | JOB-002 |
| J07 | Reputation | ECO-005 |
| J08 | Law and crime levels | LAW-001 |
| J09 | Prison | LAW-009 |
| J10 | Asking other players for help | ECO-006 |
| J11 | Parties | SOC-001 |
| J12 | Player organisations | SOC-002 |
| J13 | Voice, chat and faces | SOC-004 |
| J14 | The wrist device | UIX-002 |
| J15 | Shared events | SOC-006 |
| J16 | Story | SOC-007 |
| J17 | Computer-run people | SOC-008 |
| J18 | Trading between players | ECO-009 |
| J19 | Music | AUD-001 |
| J20 | What it costs players | MON-001 |
| J21 | Cheapest way in | MON-001 |
| J22 | Controls and settings | UIX-004, UIX-005 |

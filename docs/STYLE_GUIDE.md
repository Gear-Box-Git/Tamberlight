# Tamberlight style guide

Written from the two concept artifacts: the main page "Tamberlight" (all 79 images it displays, viewed one by one) and "Tamberlight realistic styles" (all 15 images). Section 12 lists what was not viewed.

**How to read the numbers.** *Measured* means read from pixels or stated in the artifact. *Derived* means calculated from a measured figure. *Estimate* means judged by eye; change it if play says so. Hex values marked "graded" are sampled from finished pictures, so they already include light and film grade. "Paint" values are our albedo targets, chosen so the graded result lands there.

## 1. Rules that win arguments

1. **Text beats picture. Newer picture beats older picture.** The main page's written rules come first, then its `a_*` and `b_*` images, then `r_*`, then `n_*`, `c_*`, `in_*`, `ch_*`, `gn_*`, `gu_*`, `sy_*`, `li_*`, `board`. The styles artifact supplies surface realism only, never shapes that break a rule.
2. **Rockets only.** No intakes, fan blades, turbofans or intake lips on any ship, sign, toy or background prop. Engines are bell nozzles.
3. **The shape must explain how it flies.** (Stephen, 31 Dec 2026) A ship is either *winged* (closed, smooth hull, wings, flaps) or *VTOL* (any believable shape, held up by thrust), or both. A VTOL ship must show enough downward or swivelling rocket nozzles, set around its centre of mass, with clear space below them. It pays with higher fuel use in air. Both kinds need a heat-proof belly, and loose parts (legs, crane, arm, docking nose, turret) still fold away for entry.
4. **Every maker is recognisable by outline alone**, in grey, at 64 pixels long. Paint is never the only cue, because players repaint.
5. **Nothing cartoonish.** No oversized parts, neon outlines, chunky bevels or glowing trim used as decoration. A light exists because someone needs to see.
6. **The world is used, not ruined.** Everything has been repaired, labelled and cleaned at least once.
7. **UI is quiet.** Thin lines, one typeface, colour only when it means something.

## 2. Global look

### Light
- One hard sun. In space: near-black shadows, no fill except planet bounce from Ondra (warm tan, weak). Stars are almost invisible beside lit hulls. No nebulae, no coloured space.
- On Oru: warm low sun, heavy dust haze that lifts distant values to a pale tan. Depth is read through haze layers.
- On Sill: blue dusk, white work lights, hard glare on ice.
- On Hale: near-black sky, grey ground, floodlit.
- Interiors: rows of plain rectangular ceiling panels (cool white, about 4000-5000 K) or bare warm bulbs (about 2700 K). Red is for alarm or combat lighting only.
- Bloom is small and only on lamps, nozzles, sparks and sunlit glass. Exposure adapts slowly.

### Grade and lens
- Low saturation, slightly warm midtones, soft highlight roll-off, black point just above zero.
- Fine monochrome grain, visible on flat tones only. Default strength about 25% of the mock-ups, with an off switch.
- Mild vignette. In helmet view it is stronger and shaped like the visor (`board`).
- Depth of field only in menus, portraits, photo mode and aiming. No lens dirt, no chromatic aberration.

### World palette

| Use | Graded sample | Paint / design target |
|---|---|---|
| Ondra light band | `#B8A798` | `#C9B295` |
| Ondra dark band | `#9E8C75` | `#8A6547` |
| Rings, sunlit | `#B4ADA3` | `#BDB5A8` |
| Oru rock, sunlit | `#9D755C` | `#A8714F` |
| Oru rock, shade | `#422C23` | from light, not paint |
| Oru haze | `#AD9382` | fog colour |
| Oru sky near horizon | `#BCB7B3` | fog colour |
| Hangar wall | `#929699` | `#9A9EA0` |
| Hangar floor | `#575757` | `#6A6A69` |
| Safety yellow (gantries, stands) | `#857654` | `#B8923A` |
| Hall terrazzo | `#BCB5AE` | `#C9C3BB` |
| Hall timber slats | `#6A5B4D` | `#7A5C43` |
| Vantry sign red | `#935A45` | `#9A3B2C` |
| Vantry sign green | `#757C66` | `#4F7566` |

### Materials
- **Painted metal** is the base material: satin paint, roughness 0.45-0.65, panel seams 3-8 mm, visible fasteners sized for real tools.
- **Heat tile**: dark grey to near-black, roughness 0.8, 15-60 cm tiles, 1-2 replaced tiles in a different shade per few metres.
- **Bare metal** shows only on edges, handholds, hinges and nozzles.
- **Cloth**: canvas, quilting, webbing with visible stitching. Real folds at joints.
- **Glass**: dark from outside in daylight, readable from inside. Copper or gold tint only on visors and Calloway & Finch.

### Wear
Order of wear, light to heavy: dust in seams, handling polish, scratches, chips to primer, rust streaks below fasteners (steel makers only), replaced panels in a mismatched colour, then dents. Wear follows gravity, airflow and hands. Never spread it evenly. Reefwright cracks instead of rusting. Halloran heat-tints instead of rusting.

### Typography
- UI: **Barlow Condensed** (500 and 600) for everything on screen. **Barlow** (400-600) for long text. Both are open-licensed (SIL OFL); record them in the licence log.
- Several mock-ups fall back to a DejaVu-like bold on signs and cockpit screens (`c_cock`, `gu_family`, `r_x_range`, `a_fleet`, `r_x_hall`, `sy_guns`). That is a rendering accident. Use Barlow.
- Maker lettering: Harrow, wide heavy caps with tracking; Dray & Sons, plain bold caps; Ostrell, small stencil; Calloway & Finch and Kettle & Pike, a serif with open tracking; Patchwork, hand-painted; Halloran, small bold caps plus a race number. Choose an open-licensed serif and log it.
- Sentence case in UI. Vantry shop signs are the exception: caps, serif, painted or raised.

## 3. Maker grammar

Paint targets are design values. Outline cues are what a player must see at distance.

| Maker | Outline cue | Surface | Paint targets |
|---|---|---|---|
| Harrow | Blunt wedge, flat sides, external ribs, walkway rail, folding arm | Ribbed steel plate, bolts, rust streaks | Yellow `#C08F2E`, grey `#8F8E88`, black belly `#1C1A18` |
| Ostrell Heavy | One thick faceted wedge, no curves, canted tails | Sharp plates, sawtooth door edges, tiny stencils | Greys `#8C8E90`, `#6F7274`, belly `#2F3133` |
| Reefwright | Manta outline, scalloped trailing edge, no straight lines | Overlapping ceramic scales, ribs, copper membrane | Bone `#D2CCBD`, copper `#9C5C38`, dark edge `#4A4744` |
| Dray & Sons | Shuttle: long round nose, raised cab, stub wings, two rounded fins | Clean panels, square windows, hatches and labels | Off-white `#E4DDD2`, green `#1F4A38`, tile grey `#6B655E` |
| Calloway & Finch | One long unbroken curve, glazed nose, swept sail wings | Gloss ivory, hairline gaps, thin gold line | Ivory `#EFE3CD`, copper `#A25A2C`, brass `#B08A4A` |
| Halloran Volt | Needle with thin swept wings and one huge nozzle | Raw black composite, gold foil in vents | Black `#1B1A1A`, red `#6E1212`, white `#F0EFEC`, yellow line `#D9B52F` |
| Patchwork Union | Lumpy tube with mismatched wings and a crane spine | Every panel from a different donor | Mixed: orange `#B5693A`, green `#6F7F5C`, cream `#D7CDBA`, grey `#A6A29A` |

### How each maker flies in air

A starting split, to be adjusted in play.

| Maker | In air | What that frees |
|---|---|---|
| Harrow | VTOL | Blocky rigs, frames, cranes. Thirsty, never glides |
| Ostrell Heavy | Stoat winged; Mastiff and Patience VTOL | Slab armour, turrets anywhere |
| Reefwright | Winged | Best gliders with Calloway |
| Dray & Sons | Winged, with VTOL for pads; Gannet VTOL | The Tern can do both, so it teaches both |
| Calloway & Finch | Linnet and Evensong winged; Nocturne VTOL | A liner need not be a glider |
| Halloran Volt | Winged | Speed in the canyon cup |
| Patchwork Union | Mixed: Magpie winged, Stray and Commons VTOL | Whatever was found |

### Ships
- **Harrow, Drudge** (`a_harrow`, `b_mine`): black heat-plate belly and nose, large angled cab windows, four drag flaps standing up on the roof when open, side gantry with steps, roof light bar, wide pad feet. The arm folds into the roof.
- **Ostrell, Stoat** (`a_ostrell`, `a_fly`, `b_battle`): four rockets in a row sunk in a flat tail, framed canopy, gun pods beside the nose, slim landing legs. The crew version is longer and adds a top turret.
- **Reefwright, Conger** (`a_reef`): scales overlap toward the tail, copper skin between wing ribs, faint orange glow in cracks **only while shedding heat**, porthole eye, soft-cornered windows.
- **Dray, Tern**: see section 8.
- **Calloway, Evensong** (`a_cal`): row of tall rounded windows, small portholes below, copper panels in the wings and tails, one brass nozzle, saloon visible through the glazed nose.
- **Halloran, Arc 44** (`a_volt`, `b_race`): red heat panels set in the wings, white number patch, white nose cone with yellow ring, long low canopy, wingtip thrusters.
- **Patchwork, Magpie "Second Helping"** (`a_patch`, `a_fps`): bulbous riveted nose, tall cab box, lattice crane folded on the back, one green tail and one blue winglet.

The other 13 hulls are not drawn. Build them from the outline cue in the table and the same surface rules. Large ships repeat the small ship's shape language, not its proportions. Keep window, door and rail sizes constant so scale reads.

### Interiors

| Maker | Image | Rules |
|---|---|---|
| Harrow | `r_in_harrow`, `board` | Yellow frames, open pipe runs with valve wheels, gauges, floor grating, caged warm bulbs. Everything within reach. |
| Ostrell | `in_ostrell`, `n_crew` | Tight sloped walls, grey-green lockers, orange or yellow grab rails, slatted walkway, red alert lamps, square bright ceiling lamps. |
| Reefwright | `in_reef` | Rib arches, no square corners, light lines that follow ribs (cool white, dim), stool pods that rise from the floor, oval screens. |
| Dray | `in_dray`, `r_in_dray`, `b_hold`, `b_cutaway` | White panels, green strap rails, twin ceiling strips, small red and orange handles, mugs and curtains. A good camper van. |
| Calloway | `r_in_cal` | Walnut, russet leather, curved window bay, table lamps, hidden cove light, dark patterned rug. |
| Halloran | not drawn | Bare black composite tub, exposed fasteners, one screen, one seat, orange pull handles. |
| Patchwork | not drawn | Donor rooms joined by welded frames. Every door is a different size and maker. |

### Guns

| Maker | Image | Outline and material |
|---|---|---|
| Harrow | `r_harrow_gun`, `gn_harrow` | Plain milled receiver, tube stock with shell holders, ribbed wooden pump, cord-wrapped grip. The cutter is a yellow box with a gauge, a caged nozzle and a slung tank. |
| Ostrell | `r_ostrell_gun`, `gu_family`, `r_x_parts` | Long slotted handguard, flat top rail, open triangular stock, ribbed magazine. All five guns share the same receiver. |
| Reefwright | `r_reef_gun`, `gn_reef` | Pale curved arms around a dark core, amber pods, no screws. |
| Dray | `r_dray_gun` | Pressed steel receiver, olive furniture, hooded front sight, canvas sling, paper tag. |
| Calloway | `r_cal_gun`, `gn_calloway` | Gloss walnut, engraved side plate, copper trigger, fitted green case. The pistol is ivory, black and copper. |
| Halloran | `r_volt_gun` | Skeleton receiver, long round shroud showing copper coils, heat-tinted muzzle, tall bipod. |
| Patchwork | `r_patch_gun` | Two guns clamped together, hose clips, tape, a carved plank stock. |
| Kettle & Pike | `r_x_kettle` | Brass receiver, walnut, large leather-wrapped lever loop, blued barrel. |

Ship guns (`sy_guns`) follow the same grammar: Ostrell grey rotary, Harrow brown cage, Reefwright shell horn, Halloran white capsule with a red cable, Kettle & Pike black with brass and a drum.

Do not copy any real gun's receiver or furniture. Several mock-ups sit close to real rifle families, so change the magazine angle, stock and controls when modelling.

### Armour (`r_armour`, `r_armour_close`, `ch_layers`)

| Maker | Outline cue | Notes |
|---|---|---|
| Harrow | Square caged lantern helmet, twin outside hoses, big shoulders | Yellow steel over quilted canvas, two gauges and a red valve on the chest |
| Ostrell | Small angular helmet with a slit window, chest magazines | Grey plates on a tan uniform, radio, thigh pouches |
| Reefwright | Rows of overlapping bands, round bubble helmet in an ivory hood | No visible bolts, diagonal strap |
| Calloway | Smooth round helmet, two tall chest panels | Ivory gloss on a tailored suit, copper neck ring, brown leather boots and gloves |
| Dray | Round white helmet with an orange-red stripe, boxy pack | Grey suit, pale rounded plates, small chest screen. Starter suit. |

Layers, inside to out: dark skin suit with red and silver cooling lines; plain grey pressure suit with metal wrist and neck rings; plates; helmet and pack. All makers use the same mounting points.

Clothes (`ch_clothes`): canyon miner tan, pilot green, formal ivory with copper piping, dock worker orange vest over blue-grey, cold-weather quilted white. Simple cuts, big pockets, no logos larger than a hand.

### Stations

| Builder | Image | Outline cue |
|---|---|---|
| Corrin Ringworks | `r_station2`, `r_x_hall` | One wheel, six paired spokes, tall central hub with docking arms on top and solar panels below. White modules with orange accents. |
| Harrow | `r_st_harrow` | Scaffold blocks, three furnace domes and chimneys on a rock, long pier, glowing red radiator wall |
| Reefwright | `r_st_reef2` | Spiral shell; the open newest chamber is the harbour, lit warm inside |
| Stackhouse | `r_st_stack` | Three container towers in rust-red frames, big nameplate |
| Ostrell Bastion | `r_st_bastion2` | Low stepped fortress, gun turrets, letterbox hangars |
| Lantern Gardens | `r_st_lantern` | Three glass drums side by side, green inside |
| Patchwork Union | `c_st_patch` | Partial wheel with lattice filling the gap, old hulls in the middle |
| Burrow & Daughters | `c_st_burrow` | Asteroid with large ringed shaft mouths, dishes, warm light from within |

Corrin Ring turns about twice a minute and feels like normal weight (stated). *Derived:* that needs a radius of about **224 m**, so the wheel is about **450 m** across and 1.4 km round. The floor rises 4.5 degrees over 17.6 m of walking. Build the hall with that curve; `r_x_hall` exaggerates it.

## 4. UI system

Reference size is 1440 x 810, measured on the screens.

- **Margins:** 48 px on all sides for full screens. The flight and foot HUD uses 90 px at the sides.
- **Background:** the real scene, blurred or darkened toward `#0E1416`, about 80-90% cover behind text. Never a flat box floating over play.
- **Text:** primary `#FFFFFF`, titles and labels `#D9ECEC`, secondary `#B5C4C4`.
- **Lines:** 1 px at 20-25% white. The selected item gets a 2 px `#D5E9EA` line above it.
- **Bars:** 4 px high. Fill `#D5E9EA`, track 20% white, white tick for "before" or "standard".
- **Selected row:** light fill `#D5E9EA` with dark text (workbench), or a 15% white tint (jobs, trade). Use the solid fill for the item that is fitted, the tint for the item in focus.
- **Status colours:** good `#7CCB92`, attention `#F19F5C`, danger `#E1785B`, best price amber `#FACB95`. Each always has a word, icon or position too, so the meaning survives colour blindness.
- **Key hints:** outlined key cap, 1 px, 3 px radius, then a plain verb. Bottom left for actions, bottom right for money or context. Swap glyphs for controller and stick.
- **Type sizes:** title 34 px, panel heading 24, row 21, body 19, small 17. Minimum 17 at 1440 wide; scale 80-200%.
- **World labels:** small diamond, name, then distance, on a 60% black plate when the background is bright.
- **Words:** plain sentences. "Put out the fire", not "Hazard detected". No jargon codes.

### Screens
- **Fitting** (`b_fitscreen`): ship large and three-quarter view, a diamond label on each slot. Title top left. "How it will fly" panel top right with weight, power, turning, armour, cargo and one plain sentence. Seven slot columns along the bottom: slot, part, one-line effect, weight, power, price.
- **Power and damage** (`b_power`): cutaway ship across the top, rooms tinted by state with callouts (red fire, amber warm, pale fine). Below: "Fix first" numbered list with who and how far; block columns for guns, shield, engines, long drive, air, cooling; ship bars. Presets F1 to F4: fight, run, work, hide.
- **Map** (`r_m_map`): tilted system view, Ondra in the middle, orbits as hairlines. Your route solid white, trade lanes dashed, raiders dotted orange. Place card at right with picture, trip, fuel, weather, law, crew there. State "Distances are not to scale".
- **Jobs** (`r_m_jobs`): three columns. Groups with counts and filters; job list with pay and danger; detail with route line, client, trust, penalties, crew split and one "Take this job" button.
- **Trade** (`r_m_trade`): goods by place, price large, stock small, age of each price under the place name. Green cheapest, amber dearest. Right side: 10-day line, trip sum worked out line by line, "Plan this trip".
- **Workbench** (`r_m_bench`): gun across the top with leader-line labels, part list bottom left, "What it changes" bottom right with before mark and green or red difference.
- **Suit locker** (`r_m_suit`): pieces and weights left, figure centre, totals right, then paint swatches (main, second, trim) and a wear slider.
- **Wrist** (`li_wrist`): a real folding slate hinged on the forearm, dark screen `#111C1E`. Job list left, vital facts right, nine words along the bottom: Jobs, Map, Money, Crew, Health, Ship, Friends, News, Law. Underline marks the open app. The game keeps running behind it.
- **On-foot HUD** (`a_fps`, `b_hold`, `board`): compass strip top centre, objective top right under a hairline, speech top left (name in bold), body figure with health and air bottom left plus one line of air or gravity status, ammo and key hints bottom right. No crosshair while the gun is lowered.
- **Flight HUD** (`a_fly`, `b_battle`, `b_scan`): ship outline with hull, shield and fuel bottom left; speed left and height right in air, or speed bottom centre in space; horizon ladder and flight-path marker in air only.
- **Cockpit** (`c_cock`): three physical screens. Radar left, attitude and speed centre, ship state right. The physical screens carry the detail and the overlay repeats only what the pilot needs. Damaged parts are filled orange on the outline.

## 5. Places

- **Vantry, wide** (`r_city`, `c_port`, `a_dray`): a deep layered canyon with buildings stacked on both walls in brick, plaster and pale concrete, 3 to 8 storeys. Lattice and arch bridges, cable tram lines, big pale pipes, round landing pads on brackets. Warm window dots even by day. Ondra faint in the sky.
- **Vantry, street** (`r_street`): lane 4-5 m wide (*estimate*), wet stone slabs, painted signs at different heights, striped awnings, wires and washing overhead, open shopfronts lit by bare bulbs, steps at the end. Sunlight reaches only the upper walls.
- **Vantry, port** (`c_port`): concrete apron with cracks, yellow lane lines, stalls down the middle, ships nose-in on both sides, overhead departure boards.
- **Corrin Ring hangar** (`b_hangar`): section 9.
- **Corrin arrivals hall** (`r_x_hall`): white ribs, timber slats, terrazzo, planters, black and yellow signs, shops on the right, Ondra through the left glazing.
- **Oru outpost** (`r_l_outpost`): banded pressure drums on legs, round warm windows, lattice drill tower, greenhouse, turbines, all fading into brown dust.
- **Cave** (`r_l_cave`): almost black. One suit lamp, amber seam, safety line with small green markers, still water.
- **Sill** (`b_mine`, `b_resc`): blue-black sky, pale grey-blue ice, blocky broken ice, white work lamps.
- **Hale** (`a_harrow`, `a_ostrell`, `r_l_prison`): grey dust and spoil terraces, black sky. The prison is a mesh-lined rock tunnel with ore carts, a dial scale and a green "Next" light.
- **Grindstone and salvage yards** (`a_patch`): cut hull rings, piles sorted by nobody, tower cranes.
- **Ondra** (`b_burn`, `a_cal`): cream and tan bands with torn edges, no single storm eye. Cloud tops are warm cumulus with a violet-to-tan sky.

## 6. People and faces

- Ordinary working adults with varied ages, builds and skin tones. Tired eyes, stubble, creases, sun damage. No model faces.
- **Moss** (`r_face_moss`): older, heavy-set, cropped hair, full grey-blond beard, olive work vest with radio.
- **Ari** (`r_face_ari`): short dark curls, small ear stud, olive flight kit with a thick collar and silver buckles.
- **Juno** (`r_face_juno`): dark hair pulled back, earpiece, slim grey technical jacket with a high collar.
- **Vex** (`r_face_vex`): dark swept hair, stubble, red ear defenders round the neck, brown canvas bib over a grey hood.
- Known faults to avoid: painted-looking hairlines, over-deep mouth and forehead creases, wax highlights, cloth that looks like wood grain, eyes without a wet edge, stiff mitten hands. Judge faces at conversation distance (1.5 m) first.
- The character creator is not drawn. Use the suit locker layout: options left, figure centre, sliders right.

## 7. Engines, fire and effects

- Rocket plume in space: narrow white core, blue-violet edge, fades fast. In air: shorter, warmer, with heat shimmer and dust kicked up near the ground.
- Small thrusters: short white cones, a fraction of a second.
- Tracers: short yellow-white dashes with a small glow. Impacts: thin bright star, sparks, then debris that keeps moving.
- Fire: orange, licks upward under gravity. In zero gravity it is a dim blue-orange ball that drifts.
- Cutting sparks fall with gravity and fly straight without it.
- Scanner: thin pale cyan horizontal lines `#BFEFE6` sweeping over rock. The only place a sci-fi overlay touches the world.
- Heat panels glow dull red to orange, never blue.

## 8. Tern: modelling sheet (milestone 1)

Main references: `a_dray`, `b_hangar`, `b_cargo` (outside), `b_burn`, `b_scan` (tail), `b_cutaway` (inside), `a_fleet` (side), `r_in_dray` (cockpit), `in_dray`, `b_hold` (dressing).

### Outside proportions
Side view measured on `a_fleet`: the ship is 364 px long and stated as 40 m, so 9.1 px = 1 m. All eight ships agree on that scale to within about 3%. The printed 10 m bar is about 6% too long, so ignore it.

| Item | Value | Basis |
|---|---|---|
| Length, nozzle to nose | 40 m | stated |
| Height, belly to fin top, gear up | 8.2 m | measured |
| Main hull height, amidships | 5.5-5.7 m | measured |
| Height at the cab roof | about 6.0 m | measured |
| Hull height 4 m behind the nose tip | about 4.6 m | measured |
| Cab position | 80-92% of length from the tail | measured |
| Fins | rearmost 15%, about 2.7 m above the hull top | measured |
| Hull width | about 5.5 m, near-round top, flat belly | estimate |
| Width across engine pods | about 9-10 m | estimate |
| Wingspan, tips unfolded | about 22-24 m | estimate, no plan view exists |
| Belly clearance on gear | about 1.2 m | measured on `b_cutaway` |

- Four bell nozzles in a 2 x 2 block, framed by a dark rounded surround, with a tank pod on each side carrying three stacked tail lights (red, white, red).
- Wide belly flap under the nozzles. Flaps and trailing edges must be separate meshes with hinges.
- Wing is a long thin strake from under the cab, widening to a stub wing at the back. Leading edge is thick grey segmented tile. Tips fold.
- Nose: long rounded cone with a dark grey cap. It opens on hinges to show the docking port. Hinge blocks are visible at the green collar.
- Two blocks of four thruster ports on each side of the nose, one above and one below the green band.
- Cab: raised, eight or more dark panes in a grey frame, flat overhanging roof with a beacon.
- Green band runs along the side, dips under the cab, then wraps round as a collar. "DRAY & SONS" sits inside the band. "117" appears on the fin, side and collar.
- Row of seven or eight square windows on the upper deck, two more behind the cab. Olive and dark replaced panels on the roof. Green dome on the roof.
- Boarding stair folds from the side directly below the cab.
- Gear: twin-wheel main legs far aft, one nose leg about under the cab. Wheels, not pads.
- Shut lines for the heat panels in the wing tops must exist from the first model.

### Inside
Measured on `b_cutaway` at about 35 px = 1 m, so allow 10%.

| Deck | From tail to nose | Length |
|---|---|---|
| Upper | suit room 1.8 m, sick bay 2.9 m, washroom 1.8 m, galley 2.7 m, bunks 2.8 m, lobby 4.6 m | about 18.9 m with walls |
| Lower | engineer's bay 3.5 m, cargo hold 12.6 m, docking lobby 2.4 m | about 18.9 m with walls |

- Clear height: about 2.3 m upper, 2.1 m lower. Keep at least 2.1 m clear so a helmeted player and camera fit.
- Doors 0.9 x 2.0 m. Main passage at least 1.0 m clear. Both are play needs, not measurements.
- Crates are about 1.2-1.3 m cubes, stacked two high along both walls. The standard hold takes **24 crates** (stated); 12.6 m fits six stacks a side, two high, with an aisle.
- The cutaway shows no stair between decks. Put one in the forward lobby, down to the docking lobby, because both are at the same end and next to the cab.
- Engineer's bay: fuse shelf with eight glass fuses, cooler and other units on pull-out rails, extinguisher by the hatch (`sy_engine`).
- Hold dressing (`b_hold`): white ribbed walls, green strap rails at waist and shoulder height, twin ceiling lights, floor rails with yellow lines, ceiling hoist, yellow straps, one hand trolley. Crate colours: green, orange, beige, white.
- Cabin dressing (`in_dray`): bunk curtains, red mugs and kettle, small plant, orange towels, red ladder rungs, labels on everything.

### Cockpit (`r_in_dray`)
- Two worn seats with russet headrests, canvas map pockets and webbing harness. The right seat stays empty when you fly alone.
- Centre console with **four levers, one per engine**, then toggles, a cup holder and a clipboard.
- Dash: round gauges far left, course screen, load screen, gauge block, green systems list. Overhead panel with rows of toggles, a few red guards and small status lamps. Yellow grab handles, small fans, padded brown glare shield.
- Every switch in reach should do something real. Milestone 1 needs: power, engines, gear, lights, mode, heat panels, doors, nose, autoland, tower call.
- The pilot's eye must see the horizon and the pad during approach. Check that before detailing.
- Window frames must match the outside model, not the four flat panes in this picture.

### Order of work
Grey-box hull and rooms to these sizes, walk and fly it, lock doors and seat positions, then detail. Rooms and hull share one origin at the centre of mass of an empty ship. Nose points along the engine's forward axis, and the facing test runs before any animation is attached.

## 9. Hangar on Corrin Ring (milestone 1)

Reference: `b_hangar`. Ignore `r_hangar` (see section 11).

- The Tern fits with room to walk round it. *Estimate:* 65 m long, 45 m wide, 16 m to the roof trusses. Home hangars come in four sizes; this is the medium one.
- Pale grey wall panels in a grid, exposed dark truss roof with rows of rectangular lights, yellow travelling crane, high side windows with warm light.
- Main door at the end: five tall glazed bays in a yellow frame reading "Keep clear of door sweep", with Ondra outside.
- Polished grey concrete floor, a few damp patches, yellow lines. Orange hose, tool carts in teal, red and yellow, workbench with a lit screen, cones, scaffold and stairs, spare **bell-nozzle** rocket on a stand.
- Two or three crew at work. The flat, freight lift and wrist-device tutorial spot open off one side wall.
- The view outside must turn, because the Ring spins about twice a minute, or the hangar must sit on the hub's docking arms where it does not. **Recommendation:** put departures on the hub arms with a lift from the rim, or state that the hangar door faces along the spin axis so the view rolls slowly.

## 10. Vantry (milestone 1)

- Build: one canyon approach, one round pad with cab, stalls and fuel cart (`a_dray`), one street about 60 m long (`r_street`), a clinic counter for the delivery, stairs or a lift between them. The rest is distant dressing.
- Pad: about 60 m across (*estimate*), wet dark slab, low rail, yellow-black kerb marks, small white hut with a green roof, dolly with a tank.
- Canyon floor to rim must feel over 400 m deep (*estimate*), with a clear flying width of at least 250 m near the pad for new pilots.
- Modular buildings: about 10 wall bays, 4 roofs, 6 shopfronts, 12 signs, in three plaster and two brick colours. Vary height and setback, not detail.
- Far walls are instanced blocks with lit window cards under haze. The haze hides distance cheaply and is the look.
- Sound and movement sell it: washing, tram cars, dust, steam, ships passing overhead.

## 11. Contradictions and what we do

| # | Conflict | Decision |
|---|---|---|
| 1 | `r_hangar` and `r_dray_ship` (styles `s1_ship`) show a high-wing Tern with four fan engines. `r_face_moss` and `s1_person` have that ship blurred behind them. | Rocket-only rule wins. Use `a_dray` and `b_*`. |
| 2 | Styles text gives Ostrell "deep intakes", and `s2_ship` has one. | Dropped. Keep the thin edges, sawtooth doors and stencils. |
| 3 | `s5_ship` has an intake-style engine pod. | Dropped. Keep the long curves and hairline gaps. |
| 4 | `s4_ship` and the styles text make Harrow an open-frame rig. The main page wants a closed hull for air. | Both are now allowed, since ships may be VTOL. Harrow is a VTOL maker: ribbed hull, exposed frame and ladders above a solid heat-plate belly. |
| 5 | `s3_ship` is labelled "TERN 117" but is an open truss spacecraft. | Not the Tern. Use its blankets and foil for station modules and satellites. |
| 6 | Dray's band is teal in `r_*` and `s1`, forest green in `a_*` and `b_*`. | Forest green. |
| 7 | `b_hold` looks out through an open end door on to the city. In `b_cutaway` the engineer's bay and engines are behind the hold, and the docking lobby is ahead. | The cutaway wins. Use a wide belly ramp at the front of the hold, where the cutaway already shows a yellow floor hatch. Needs a grey-box test for ramp angle. |
| 8 | `in_dray` is one wide room with bunks, table and kitchen. The cutaway has separate bunks and galley. | Cutaway for layout, `in_dray` for dressing. |
| 9 | `li_wrist` shows glass skyscrapers behind a ramp at "Pad 14". Vantry is a brick canyon city. | Canyon city. Use the picture for the wrist device only. |
| 10 | Text says long burns take 2-9 minutes. The map and jobs say 22 minutes to Vantry, the trade screen 31. | Burn 2-9 minutes. Show whole-trip time in the UI, labelled as door to door, and tune it down in play. |
| 11 | Power is "72 of 90" on the fitting screen and "24 blocks" everywhere else. | 24 blocks on every screen. |
| 12 | The comparison table says six gun makers; the guns section and the brief say eight. | Eight. |
| 13 | Text lists eight armour pieces. The suit locker shows seven rows and no skin suit. | Add a skin suit row and call "Air" the pack. |
| 14 | Five armour makers at launch; `r_armour` shows four. | Five. Dray is in `ch_layers`. |
| 15 | The Ostrell rifle is "Pattern 9" in new images and "MR-6" in `gu_family`; range ammo is 6.5 mm against 6.8 mm. | Pattern 9, 6.8 mm. |
| 16 | `gn_reef` is smooth with printed marks; `r_reef_gun` is grown arms and pods. | `r_reef_gun` sets the look. `gn_reef` must be rebuilt to match as the carbine. |
| 17 | `s5_gun` carries an invented brand, "Hale & Wren". | Not a maker. Do not use the name. |
| 18 | `b_salv` shows the Patience as a wreck; the text also has it as a living carrier, and the map as a wreck. | It starts as a wreck, as the brief says. |
| 19 | `a_harrow` and `a_ostrell` show a pure black sky; the text says all three moons have some air. | Hale only: near-black with a thin pale band at the horizon by day. |

## 12. Image index

Main page, displayed and viewed (79):

| File | Target for |
|---|---|
| `r_station2` | Corrin Ring exterior, title screen |
| `a_fps`, `a_patch` | On-foot HUD, salvage yard, Magpie |
| `a_fly` | Canyon flight, flight HUD, Stoat from behind |
| `r_city`, `c_port`, `r_street` | Vantry wide, port and street |
| `b_hangar` | Home hangar |
| `r_in_dray` | Tern cockpit |
| `r_m_map`, `r_m_jobs`, `r_m_trade`, `r_m_bench`, `r_m_suit`, `b_fitscreen`, `b_power`, `li_wrist` | Screens |
| `r_l_outpost`, `r_l_cave`, `r_l_prison` | Outpost in dust, flooded cave, Hale prison |
| `b_race`, `a_volt` | Arc 44, race gates |
| `b_hold`, `in_dray` | Tern hold and cabin dressing |
| `b_scan`, `b_burn` | Tern tail, Ondra, rings, plumes, scanner effect |
| `b_mine`, `a_harrow` | Drudge, ice mining, Hale ground |
| `b_battle`, `c_cock` | Space combat, fighter cockpit |
| `board` | Harrow corridor, damage, boarding fight |
| `b_resc` | Sill surface, rescue, Tern side view |
| `b_salv` | Hull plates, cutting, zero-g work |
| `a_fleet` | Ship outlines and sizes |
| `b_cutaway` | Tern room plan |
| `n_crew`, `in_ostrell` | Stoat crew cabin, Ostrell troop bay |
| `sy_engine` | Engineer's bay, fuses, fire |
| `sy_guns` | Ship guns, missiles, torpedo |
| `r_armour`, `r_armour_close`, `ch_layers`, `ch_clothes` | Armour, suit layers, clothes |
| `r_x_parts`, `gu_family`, `r_ostrell_gun` | Ostrell gun system |
| `r_x_range` | Gun range, window sight |
| `r_harrow_gun`, `r_reef_gun`, `r_dray_gun`, `r_cal_gun`, `r_volt_gun`, `r_patch_gun`, `r_x_kettle`, `gn_harrow`, `gn_calloway`, `gn_reef` | Guns by maker |
| `r_x_hall` | Corrin arrivals hall |
| `r_st_harrow`, `r_st_reef2`, `r_st_stack`, `r_st_bastion2`, `r_st_lantern`, `c_st_patch`, `c_st_burrow` | Other seven station builders |
| `a_dray`, `a_ostrell`, `a_reef`, `a_cal` | Tern, Stoat, Conger, Evensong |
| `b_cargo`, `b_medic`, `b_escort` | Three Tern fits |
| `r_in_harrow`, `in_reef`, `r_in_cal` | Interiors by maker |
| `r_face_moss`, `r_face_ari`, `r_face_juno`, `r_face_vex` | Characters |

Styles artifact, all 15 viewed: `s1_*` surface realism for Dray, `s2_*` for Ostrell, `s3_*` for station hardware and pressure suits, `s4_*` for Harrow crew and wet night yards, `s5_*` for Calloway and Halloran panel gaps and clothing. `s1_gun`, `s2_gun` and `s4_gun` are the same files as `r_dray_gun`, `r_ostrell_gun` and `r_harrow_gun`.

### Stored in the artifact but not shown on its page (82)
Four were seen: `r_hangar` directly, and `r_dray_ship`, `r_ostrell_ship`, `r_harrow_ship` because the styles artifact uses identical files. The other **78 were not viewed**. They appear to be superseded drafts, judged from names only:

battle, battle_cock, bs_burrow, bs_corrin, bs_lantern, bs_ostrell, bs_patch, bs_stack, ch_lineup, ch_screen, city, cock, conc, crowd, cu_cargo, cu_escort, cu_medic, cutaway, fitscreen, gn_kettle, gn_ostrell, gn_volt, gu_first, gu_makers, gu_parts, gu_screen, hangar, hero, hold, in_calloway, in_harrow, li_jobs, li_prison, li_trade, mine, mk_calloway, mk_dray, mk_harrow, mk_harrow2, mk_ostrell, mk_ostrell2, mk_patch, mk_reef, mk_reef2, mk_volt, n_cal, n_dray, n_fly, n_fps, n_hangar, n_harrow, n_ostrell, n_patch, n_reef, n_volt, pl_cave, pl_clean, pl_harrow, pl_map, pl_outpost, pl_reef, r_cal_ship, r_fly, r_fps, r_patch_ship, r_reef_ship, r_st_bastion, r_st_reef, r_station, r_volt_ship, race, resc, salv, scan, street, sy_fleet, sy_power, sy_travel.

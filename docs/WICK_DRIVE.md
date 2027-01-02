# The Wick drive

Asked for by Stephen, 31 December 2026: "some kind of ftl system with its own fuel". Other star systems are reached by jump gates, added later. The Wick works inside Tamber only.

**State: playable, switched off.** Start the game with `-- --preview=wick`, or a server with `--preview wick`. Every ship that can carry a drive then has one, and landing at a port fills its rack, until shops sell drives and lampglass. Numbers are starting guesses for play. Hits hold the drive when ship combat is on, and the law and the wanted ember count when `fight` is on. A pirate net holds it until it is cut (`crates/tl-server/src/nets.rs`). Not joined yet: tethers (`Wicks::catch`), and buying glass.

Where it is: rules in `crates/tl-flight/src/wick.rs`, the star system in `crates/tl-sim/src/wick.rs`, who has one and the embers in `crates/tl-server/src/wicks.rs`, prediction in `crates/tl-client/src/pilot.rs`. The flame is in `crates/tl-flight/src/flame.rs`. Dampers are in `crates/tl-flight/src/damper.rs`, `crates/tl-server/src/dampers.rs` and `crates/tl-client/src/damping.rs`, and what raiders do in `crates/tl-combat/src/lanterns.rs`.

## In one paragraph

A ship with a Wick holds still, points at where it is going and burns **lampglass**. Its lights go out one by one. When the last one goes, the ship is somewhere else, dark, and its lights come back. It takes no time to cross, but a minute to get ready, and everybody nearby can see it getting ready. It leaves an **ember** where it was, and the ember tells anyone who reads it where the ship went.

## Against the long burn

| | Long burn | Wick |
|---|---|---|
| Ring to Oru, Tern | about 3 min 40 s plus lining up | 1 minute, lining up included |
| Fuel | ordinary | lampglass, about 28 kg for a full Tern |
| Cost at the price suggested below | about 200 credits | about 1,260 credits |
| Which ships | all | 14 of 22, and 6 of those must buy it |
| Under way you can | repair, eat, sort cargo | nothing: it is over |
| Can be followed | yes | yes, by its ember |

The burn stays the everyday way to travel. The Wick is for urgent work and heavy purses.

## Crossing, step by step

1. **Plot.** At least 1,000 km, in a straight line that misses every body. Ondra can be in the way, and then it takes two crossings or a burn.
2. **Get clear.** Out of all air and to where the pull is under 2 m/s². Ships come out about 190 km over Oru, 130 over Sill, 100 over Hale and 1,170 over Ondra, then fly down as usual. At a moon with a town the ship comes out over the town, or as near to it as a straight line can reach.
3. **Open the throttle in travel mode.** This starts the warm-up: **60 seconds for every ship, from the throttle to the jump** (Stephen, 31 December 2026). Glass burns evenly the whole time, and the ship must be under 200 m/s. If it is faster, the computer slows it first.
4. **Line up meanwhile.** The computer turns the ship, and the panels must be open. A Tern takes about 6 seconds, a Patience 36. After 39 seconds the ship must be on its line, or the warm-up waits for it. Once it is lined up the flame lights, the computer holds the ship, and the stick moves the flame instead (below).
5. **Cross.** Instant. The ship keeps the speed it had.
6. **Dark.** 8 seconds with no engines, guns or shields. The hull arrives hot, so heat seekers see it.
7. **Rest.** 36 to 84 seconds before it can warm again, a minute for a Tern. The price of the glass limits how often people cross, not the wait.

## What stops it

Any of these keeps it from lighting. If it was already warming it goes out, **the glass burned so far is lost**, and the crossing must be plotted again.

| Cause | Rule |
|---|---|
| Fighting | A hit given or taken in the last 90 seconds, shields included. Misses do not count, so nobody can be pinned by wild shots |
| Net | Inside a pirate net (FLT-018) |
| Tether | A marshal or bounty hunter has a line on the ship |
| Harbour | Within 10 km of a station |
| Pull or air | Too deep in a moon's pull, or any air at all |
| Damage | Long drive, its fuses or its power, engines dead, or heat panels lost |
| Moving | Over 200 m/s, or 30 km from where it was plotted |
| Cargo | Heavier than when it was plotted |
| Damper | Another ship draws the flame out (below) |
| The pilot | Lets go of the throttle or leaves travel mode for more than 3 seconds |

### What a crew does in the minute

One person can do it alone. More hands make it safer, because anything in the table above costs the glass:

- **Pilot:** keeps the throttle open, and tends the flame with the stick.
- **Engineer:** watches the rod, the fuses and the heat. A fuse that goes must be back before the ship is held up.
- **Gunner or lookout:** the ship is dark from tail to nose and everybody within 100 km can see it. A single hit puts the wick out.
- **Everyone else:** straps cargo down and finds a light. By the end the rod is the only lamp aboard.

### No free escapes

- To leave a fight a ship must go 90 seconds without a hit, then coast with its panels open for its whole warm-up. Each new hit starts both again.
- The ember lasts 2 minutes and shows the destination. **For anyone wanted, with or without a bounty, it lasts 10 minutes** and is shown to marshals and hunters.
- An ember shows from 100 km. Within 5 km the ship reads where it leads, once.
- A chaser with a Wick can read the ember and follow, at their own full cost. Arrivals are spread by 15 km, so nobody can wait on the exact spot.
- The person's record, bounty and stolen goods cross with them. It is never a way to change shard.
- Logging out while warming puts it out.

## Tending the flame

The flame lights when the ship is first lined up. From then on the computer holds the ship, and the stick moves the flame. The pilot keeps it in a ring in the middle of the glass against a draught. The screen shows where the draught will push next. The warm-up is always 60 seconds, tended or not.

**Hands off is fine.** With no damper on the ship, the computer keeps the flame lit and nothing is won or lost. It takes the flame back 3 seconds after the stick is let go. Tending badly costs nothing.

**Tending well** counts how much of the pilot's time on the flame was in the ring, over at least 20 seconds. Half or less earns nothing. 95 % or more earns all of it:

- 20 % of the crossing's glass goes back into the rack.
- The rest afterwards is 40 % shorter.
- The dark is 4 seconds instead of 8.

Each maker's drive burns its own way (`temper` in `wick.ron`):

| Maker | Temper | The flame |
|---|---|---|
| Dray & Sons | Steady | Wanders a little, and never surprises |
| Reefwright | Breathes | The ring swells and shrinks |
| Ostrell | Kicks | Still, then a kick |
| Halloran Volt | Races | A quick figure of eight, and a quick flame |
| Calloway & Finch | Turns | Round and round, evenly |
| Harrow | Heavy | Slow to answer and slow to stop, so lead it |
| Patchwork Union | TwoMinds | Two drives that take turns |

## Dampers

A damper stops another ship's crossing, or pulls it short. The pilot turns it on with the `damper` key (5). It then takes hold by itself of a warming ship ahead of the nose and within reach.

**Who carries one** (`data/ships/drives/damper.ron`). Every ship of these models has one while the Wick is switched on. Small fast ships can hunt with it although they are too small for a Wick.

| Ship | Range | Force |
|---|---|---|
| Patience | 30 km | 1.0 |
| Commons | 26 km | 0.85 |
| Mastiff | 24 km | 0.9 |
| Magpie | 22 km | 0.75 |
| Stoat (crewed) | 20 km | 0.8 |
| Drudge | 20 km | 0.75 |
| Stoat | 18 km | 0.7 |
| Conger | 18 km | 0.65 |
| Tern, Relay | 18 km | 0.6 |
| Stray, Wren | 16 km | 0.55 |
| Pick | 16 km | 0.5 |

- **Cone and reach:** within 20 degrees of the nose. The pull falls to 60 % of the force at the edge of range. It keeps the ship it has while that ship stays in reach, else takes the one nearest the nose.
- **Grip** is how well the drive still holds the crossing, 100 % down to 0. Under a damper the computer cannot hold the flame, so the pilot must. The draught is stronger, a push comes in waves from the damper's side, and the ring is narrower. Grip drains while the flame is outside the ring and comes back slowly inside it. With no damper it comes back faster.
- **Put out:** grip reaches 0. The glass burned so far is lost.
- **Pulled short:** the minute ends with the damper still on and grip under half. The ship comes out on its line, 30 to 80 % of the way, in open space. It leaves an ember, is dark for 14 seconds and saves nothing.
- **Gets across:** grip is half or more at the end, or the damper has let go by then. Good tending still saves.
- **Several:** the strongest counts in full and each other adds a quarter of its force, up to 1.3 in all. The flame is pushed from the strongest one's side.
- **A hit** on the damping ship, shields included, knocks its damper out for 6 seconds (with ship combat on). A hit the warming ship gives or takes puts its own Wick out, so shooting back ends the crossing. An escort's hit does not.
- **Who can use it:** a pilot in the seat, in a ship that works, is not dark, docked, held or in a burn. It turns itself off after 20 seconds with nothing to hold, and when a crossing is plotted.
- **Wick or damper, never both:** turning the damper on clears the crossing, and plotting turns the damper off. Taking hold is a fight, so whoever damps cannot light a Wick for 90 seconds.

## Raiders

With ship combat on, as well as the Wick:

- **The lights draw them.** 12 seconds into a player's warm-up there is a 1 in 100 chance that a gang turns up 11 km away. Ordinary ambushes leave a warming ship alone, so that is the whole of it. None comes if raiders are already within 33 km or the ship is near a job's ships, and one ship draws them at most once in 15 minutes. Only in open space, never near a body's pull. In a test world they come only when the row "Interdiction: hold your own" asks for them.
- **They hold off and damp** instead of closing in, at about half their damper's range, and come in once the Wick is out. One who is under fire, or nearer than 3.5 km, fights as usual. Any raider with a damper uses it on a warming ship in its reach and cone, not only those drawn by it.
- **A beaten one crosses away** if it has a Wick (Magpie or Drudge), has had 90 seconds without a hit and has nobody within 5 km. It warms by the same rules as a player, tends its flame and can be damped. It goes to Oru, Sill, Hale or Ondra, waits there 10 minutes, and its ember lasts as long as for anyone wanted. It tries for 150 seconds and not again.

## The law

With `fight` on, damping counts as shooting:

- Taking hold is like a hit on the shields.
- Costing the other ship its crossing, put out or short, is like a hit on the hull.
- The law that applies is that of the nearest station or moon within 250 km of the damped ship. Beyond that there is no law.
- Damping the wanted is free.

No law ships exist in the game, so none damp anybody.

## Lampglass

*Lampstone*, the amber mineral in cave walls, stores radiation and lets it go as light. Melted clean and drawn into rods, it is **lampglass**. A fresh rod glows amber. A spent one is plain grey glass. The dust is bad to breathe, as it is for lampstone.

- Glass used = (tonnes of loaded ship)^0.75 x (0.5 + 0.25 x powers of ten above 1,000 km) x the drive's thrift. Weight matters far more than distance.
- A rack holds three to five crossings. Rods are a separate fuel: they never feed the engines, and ordinary fuel never feeds the Wick.
- Docked, or in a burn, a crossing can't be plotted: push off or end the burn first.
- The trip panel warns when too little ordinary fuel would be left to land. The warm-up needs a pilot in the seat: standing up puts the Wick out, and the glass is lost.
- Rods go in by hand, 10 kg each, on ships up to the size of a Tern. Larger ships load racks by crane.

## Which ships carry it

`data/ships/drives/wick.ron` holds the numbers.

- **Fitted by the maker:** Relay (shortest rest), Conger and Shoal (use least glass), Evensong, Meridian, Gannet, Nocturne, Patience.
- **Can be bought and fitted in the long-drive bay:** Tern, Mastiff, Magpie, Drudge, Commons, Slow Lorry.
- **Too small, under 28 m:** Pick, both Stoats, Fry, Wren, Linnet, Arc 44, Stray. They need a carrier or a burn. Fighters therefore cannot hunt by Wick without a bigger ship.

## Look and sound

No tunnels, no streaking stars, no blue flash. The whole effect is **light going out and coming back**.

- **Warming, outside:** windows and lamps go out from tail to nose in step with `warmed`. The wick itself, a rod behind thick glass in the long-drive bay, gets brighter amber (`#FACB95`), and shows through the seams of the bay.
- **Warming, inside:** cabin lights fail room by room until the rods light everything. Fans and pumps stop one at a time.
- **Crossing:** one frame of the ship as a black shape, then a single amber spark where it was.
- **Ember:** a small steady amber light. No smoke, no flicker. It fades over its last 20 seconds.
- **Dark:** black windows, then lamps coming back nose to tail while the stars outside are already different.
- **Damper:** a thread of light from the damping ship to the flame, seen by everyone near.
- **Flame outside its ring:** a knock on the glass, quicker as the grip goes.
- **Snuffed:** the rod cracks grey, a thread of grey smoke, and every light comes back at once.
- **Sound:** each system stopping, one at a time, until only breathing and one thin glass note are left. The crossing is silence. Arrival is the first pump starting.
- Space is silent for onlookers: they see the lamps go out and the ember, and hear nothing.
- Players sensitive to flashing get the same effect: nothing in it flashes.

## Joins with other tracks

Each row is work for the step that switches the drive on.

| Track | What it needs |
|---|---|
| Server, `tl-sim`, `tl-core` | Done. `Action::PlotWick`, `Action::Damp`, `GameEvent::Damper` and `Damping`, `GameEvent::Wick` (`Snuffed`, `Damped`, `Crossed`, `Short`) to all who see the ship at either end, `GameEvent::EmberRead`, `EntityKind::Ember` with its seconds, `ShipVisible.dimmed`, and the drive in `Own::Ship` |
| Ship systems | Shares the long-drive bay, fuses and power, so there is no ninth part. Guns and shields off while `dark` is above 0. A damaged drive is already covered by `drive_ready` |
| Market | Goods `lampstone`, about 340 credits a tonne, and `lampglass`, about 45,000 a tonne. 1,000 kg of stone melts down to 10 kg of glass, so that melting a hold full pays about as well as other work. Glass is made at the Harrow refinery and dearest at the Grindstone, then Sill and Corrin Yards. Raw stone is banned on Corrin Ring because of its dust. Rods can be stolen and smuggled |
| Jobs | Mining lampstone seams with masks; carrying rods; urgent runs that need a crossing |
| Law | Damping and the wanted ember are joined. To do, `tl_law::chase`: `Trail::leave` when a ship crosses, then `Trail::sight` with the two ember times; `Tethers::holds` gives `Hold::Tether` |
| Cockpit and map | Glass left, crossings left, warm-up, rest, and the reason from `Wick::trouble` in plain words. The map shows both ways to travel with time and cost |
| Ship models | A lit rod window in the long-drive bay, `light_*` lamps that can go out in order |
| Sound and effects | As above |
| Stories | Who found out how, and when. The *Lantern* took 91 years, so it came later |

Work out the room for a body with `wick::well`. Give the star its own radius as `air_top`, because it has no pull in the data and ships would otherwise come out beside it.

## Room for jump gates

Gates are a separate, later feature: fixed places that lead to other star systems. What this design does so as not to be in their way:

- The Wick never leaves Tamber. A `Crossing` is two positions in one system frame, so it cannot name another star.
- A gate would need a star system id beside `FrameId::System` and in saves. The Wick does not add one, because nothing uses it yet.
- `dark`, embers and arrival spread are written so that a gate could reuse them.

What a gate looks like, costs and runs on is not decided.

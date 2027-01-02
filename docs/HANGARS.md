# Hangars, ship halls and the lifts between them

Every busy port has a **ship hall** where people meet, call a ship and take a lift, and a **hangar array**: many closed bays of three sizes. A bay belongs to a player from the moment their ship is called until it has left, and then goes to the next in the queue.

## How it goes

1. In the hall, use a ship desk (`term_call_1`...) and pick one of your ships.
2. The server gives you the smallest free bay that takes it, or a place in the queue. You are told its number.
3. A ship in this port's store stands in the bay within seconds, for nothing. One left elsewhere is flown in for a fee (`calls.rs`).
4. Take **any** lift. It takes each rider to their own bay. Riders with none go with a member of their party, or else with whoever pressed the button.
5. Fly out. Once the ship is well clear the bay is free.
6. Coming home, the tower gives a bay that fits. The ship stays there. It is taken down into the store only when others are waiting for a hangar, and then only if its owner has left the game, or nobody has been near it for three minutes. You are told, and can call it up again for nothing.

A ship that belongs to a company goes the same way, for whoever in it may fly it. They can also put it away themselves, so that the next one can call it (`firm.rs`).

A ship in the store is out of the world: nobody can see, hit or enter it. Its owner, damage, fuel and cargo stay in the books untouched. That is `store.rs`; the ship seller at Corrin has a store of their own (`yard.rs`), for ships a player owns but has not brought out. Nothing is put in store with a person aboard, and nothing appears in a bay with a person in the way. The store has no limit, so nobody is ever without a place for a ship.

## Sizes

| Bay | Takes ships up to (long x wide x high, m) | Inside, at least | Ships |
|---|---|---|---|
| Small | 24 x 17 x 6 | 26 wide, 32 long, 10 high | Stray, Pick, Wren, Linnet, Fry, Stoat, Arc 44 |
| Medium | 55 x 40 x 12 | today's `corrin_hangar` | Tern, Relay, Conger, Mastiff, Magpie, Drudge, Evensong |
| Large | 210 x 58 x 43 | 70 wide, 220 long, 50 high | Meridian, Gannet, Commons, Nocturne, Slow Lorry |

The Shoal (125 m wide) and the Patience (300 m) fit no bay and lie off the station.

## How many

| Port | Small | Medium | Large |
|---|---|---|---|
| Corrin Ring | 16 | 8 | 2 |
| Vantry | 12 | 6 | the four open pads stay |
| Bastion, Stackhouse, Lantern Gardens, Harrow refinery, Reefwright shell, Odd Lot, Burrow | 6 | 4 | 1 |

## Names the code looks for

One file per kind of bay, stood up as often as needed. In the **port's own file**, a mark says where each stands: `<kind>_origin_<n>`. `n` counts through all the bays of the port without gaps and is the number painted in the bay, and the one the tower says. Kinds:

| Mark | File | For |
|---|---|---|
| `hangar_origin_n` | `corrin_hangar` | medium, door in front |
| `small_origin_n` | `bay_small` | small, door in front |
| `large_origin_n` | `bay_large` | large, door in front |
| `pitsmall_origin_n` | `pit_small` | small, sliding roof, for the ground |
| `pitmedium_origin_n` | `pit_medium` | medium, sliding roof, for the ground |

Corrin numbers its bays 1 to 8 medium (1 to 4 stay where they are), 9 to 24 small, 25 and 26 large. At Vantry pads 1 to 4 stay, and bays count on from 5: 5 to 10 medium, 11 to 22 small.

**In every bay**, all with the floor at y = 0 and the ship's nose towards -Z:

- `pad_1` (spawn): where the ship stands. In `corrin_hangar` it is still called `ship_tern`.
- `door_main_1`...: the leaves of the ship door. Front doors face -Z. Roof doors leave the whole `pad` open to the sky.
- `car_ring` (spawn and `car` volume), `door_ride_ring_a` and `_b`, `ride_ring` (kind `lift`): the lift car, as in `corrin_hangar`. Same car inside everywhere.
- `term_ship`: the desk beside the ship, which fuels it.
- A floor for freight, marked FREIGHT beside the lift. Where it is stands in `data/jobs/spots.ron`.
- `interior` and `gravity` volumes, and groups `home_1`... for the painted numbers, as in `corrin_hangar`. Small bays need 9 to 24, pits 5 to 22.

**In every hall:**

- `car_1`, `car_2`...: lift cars, with `door_ride_<n>_a`, `_b` and `ride_<n>`. Their sign says "Hangars", with no number. At least 4.
- `term_call_1`...: ship desks, at least 6, with room for several people before each.
- `arrive_1`...`arrive_12`: where people appear: new players, and anyone brought home. Free floor, 1 m apart, in or beside the hall.

No lift needs a shaft. A hall and its bays may stand anywhere in the port, in different frames.

## Rules for the layout

- Nothing solid in front of a front door for 400 m, or over a roof door for 300 m, and no bay's way out crosses another's or a turning wheel. Keep 15 m clear of ships' sides.
- Anything used needs 0.9 m of free floor before it. Walkways are 1.2 m wide at least, so that two can pass.
- A hundred people fit in the hall: 2 m² each of free floor.
- A bay nobody is in draws only its outside.

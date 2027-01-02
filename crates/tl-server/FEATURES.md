# Adding a feature to the server

For anyone adding a system such as trading, ship combat or fighting on foot. Your rules live in your own crate or module. `src/game.rs` only gets a few short calls to them.

## The shape

```rust
// src/deals.rs, or your own crate
pub struct Deals { .. }

// src/game.rs
pub struct Game<S> { .., deals: Option<Deals> }
```

- `None` means off: no ticking, no messages, no records written. Every hook is one line that does nothing when it is `None`.
- Your module never sees `Game`. Pass it what it needs (`&mut self.jobs`, `&Near`, poses, the tick) and carry out what it returns. That avoids borrowing trouble and keeps your rules testable without a server.
- If your module needs private fields of `Person` or `Ship`, pass the values, or make it a child module of `game`.

## Switching it on and off

Unfinished features are off unless the server is started with `--preview NAME`. Names are in `src/preview.rs`: `trade`, `fight`, `outposts`, `wick`, `craft` (guns, suits and ship parts of players' own making), `bases`, `social`, `ships`, `stories` (which brings `outposts` with it), `animals`. Do not add a flag of your own. Ship combat is finished enough to be on in every game: its name, `combat`, is still accepted and still listed to clients.

`Preview::OPEN` lists those that are finished: `trade`, `fight` (guns on foot, injuries and the law), `outposts`, `bases`, `stories`, `life` and `social` so far. The server program switches on what `Preview::open_in` gives for the kind of world, so nobody has to name them: all of them, but `social` not in single player. A `Game` in a test has only what the test turns on. `ships` is never added: it lends any ship for nothing, which is for tests. In play, ships are bought, and the seller offers each one that fits a hangar at Corrin.

`Game::turn_on` gets the name right after `open`, before anyone joins. Replace your part of its `match`: read your records, then set your field. It is an error until you do, so nobody switches on something that is not there. Every client is told the names on joining, in `ToClient::Welcome`; `tl-client` hears it before anything else, in `Game::on_message`. To try a feature in the game, start it with `-- --preview=NAME`: the worlds it opens then have it on.

### Outposts

- `notices.rs`: what the screens at weather posts, relays and radios say. On for everyone.
- `fight/beds.rs`: every bed at an outpost is a bunk, and `wards` in `data/fight/fight.ron` says which are clinics, or the one hospital. Nobody wakes in one unless they lay down there last, or died close to a clinic. They go on with `fight`.
- `depots.rs`: a tug takes people's own crates between the Harrow depot and Corrin's freight floor. On for everyone.
- `vault.rs`: the keys and the vault of False Bottom, where no law and no tax reaches. On for everyone. `data/jobs` knows nothing of it: the crates are made like those out of a seam.

### Bases and crafting

Bases are on for everyone, with workshops that make materials. The trip there, claiming, building, flying home and waking there are played by `open_ground.rs` in `tests`, and by the loops `homestead` and `fly_home` in `client/test/tests/loops.gd`. What is left:

- `craft` switches on guns, suits and ship parts of players' own making. They cannot be used without fighting, so it goes on with `fight`.
- Rover bays are marked `later` in `data/bases/modules.ron` and cannot be built until there are rovers.
- Raiders do not come as people with guns. They take from stores while nobody is there, and a gun post lowers the chance.

Something that must be known before the world is built, such as extra buildings, has to be passed to `Game::open` instead.

A save must survive being opened with your feature off again, and one from before your feature must survive being opened with it. `resettle.rs` does that once as a world opens: ships, people and crates that stand where a building or other ground is now are moved to where they can stand. Records of a kind nobody reads are left alone. Items and money you create stay in the ledger, so do not create item kinds that the game cannot load without you.

When your feature is finished, a pull request adds it to `Preview::OPEN`. The name stays, because tests run without it and the game asks for it. Groups move between copies of the system only if `Game::may_leave` knows that everything your feature saves about a player goes along: see `travel.rs`.

## Requests from players

Add one variant to `tl_core::msg::Action` for your whole feature, holding your own enum, for example `Action::Deal(Ask)`. `tl-core` belongs to the client foundation thread; send it as its own small pull request. Clean every number that comes from a player in `tl-net`, and put a limit on every list and string.

In `Game::request`, add one arm. With the feature off it answers `Refusal::Invalid`.

- `ctx.tx` is the same when a request is sent again after a dropped connection. Pass it to the ledger and a repeat does nothing twice. If your request changes only memory, make sure that doing it twice is harmless.
- Check reach and hands on the server with `Near` (`person`, `hands_free`, `apart`). Never trust a position from the client.
- Whatever adds rows to the save for good must go through `job_call`, which allows 12 a minute.

## Where a tick runs your code

`Game::step` runs 30 times a second, in this order:

1. People whose time is up are removed.
2. Inputs are read. Levers go to `Ship::levers`, walking input to `walks`.
3. Every ship moves (`step_ship`).
4. Building doors, ship doors, then people move (`move_people`).
5. `watch_ship` notices take-offs and landings.
6. Once a second: towers, empty hangars, jobs. Slow work such as markets goes here.
7. Twice a second: crates, cargo weight, places reached.
8. `look_around` for a fifth of the players, then `pass_on_notices`.
9. Every ten seconds: `save`.

What changes how something moves goes just before that thing moves. What reacts to where things ended up goes after step 5. A tick has 33 ms for everything, so say in your pull request what yours costs.

The client predicts its own ship and its own person with `tl_sim::step_ship` and `step_person`. Anything that changes that movement has to be in `ShipState` or `FootState`, or in what those functions are given. If it is only on the server, players see themselves jerk back.

Do not read the clock or use `HashMap` order for anything that players can see. Use `self.tick` for game time and `self.now` for calendar time, and take random numbers from the tick and an id.

## Saving

There is one save and one way into it: `self.jobs.ledger_mut().commit(Batch { tx, entries, records })`. A batch is written whole or not at all. `commit` returns before it is on the disk. The answer to the player's request waits until it is, and after a crash only the latest batches can be missing, so never tell anyone outside the server that something is saved for good.

- **Money and items** are `entries`. Never keep a balance or an owner of your own.
- **Everything else** is a record: a kind, a key and JSON bytes. Pick your own kind, such as `ship_systems`, and put the constant in `src/save.rs`.
- Changes that belong together go in one batch: the coins, the goods and the stall's stock. That is what keeps a kill from losing or copying anything.
- What may go back ten seconds, such as heat or damage, goes with the others in `Game::save`: add your records to its list. What may not, commit at once.
- A commit can fail. Change your own memory only after it succeeds. For `NeedsReload`, read your records again.
- Entity ids are new after every restart. Save the `ItemId` of a ship or crate and the `AccountId` of a person.
- Use `#[serde(default)]` on every field you add later, so that old saves open.

## Telling players

- `self.send(who, msg)` reaches one player, if connected.
- `self.send_seen(id, event)` reaches everyone who can see that entity.
- Something the player must be told when they join or reconnect goes at the end of `Game::join`. The client starts from nothing then.

These arrive reliably and in order. What changes many times a second goes in the snapshot (15 a second, may be lost) instead.

## Things of your own in the world

Computer-run ships, people and loose objects that are not in `ships`, `people` or `work`:

1. Take their ids from `self.new_id()`.
2. In `Game::list`, call `all.add` with a `Kind` and an `EntityState` for each one, every tick. Use `add_hidden` for something only some players have found.
3. In `look_around`, send its `Spawn` where the other kinds do.

`sight.rs` decides from that list who is told about what, and how often. A player is never sent anything they could not see, which is also the defence against map cheats, so do not send its place in a message of your own.

Something people bump into also goes in `Game::around`, which `step_person` gets. The client must build the same list (`Crates` in `tl-client/src/doors.rs` does it for crates), or players will jerk whenever they touch it.

## People and ships coming and going

- Leaving a seat or a ship: `leave_seat`. Taking a seat: `sit`.
- Connection lost: `leave`. The body stays for five minutes, so do not clean up yet.
- A ship can be in the store of a port (`store.rs`): `stowed` is set, `in_store()` is true, and it is nowhere in the world. Skip those in anything that goes through `self.ships` and looks at where they are. `make_way` puts ships there that nobody is using when others wait for a hangar, and `calls.rs` brings them up.
- The pad of a station is not its place in `scene()`: ask `tl_sim::pad_list(station)[pad].bay`. Lifts (`rides.rs`) take each rider to the hangar their own ship is in (`bay_of`). docs/HANGARS.md
- Ship doors and the air behind them: `airlock.rs`, with the rules in `tl_sim::air`. Never set a door of a ship yourself; use `ask_ship_door`.
- Whether people can walk out of a ship: ask `can_leave`, not `on_ground`, because a wreck may have no legs.
- Body removed: the first lines of `step`. Close whatever they had open here.

## Halls that open a copy

The arrivals hall holds 100. Whoever comes when it is full is in a copy of it (`copies.rs`, NET-007): the same place, with the same floor, where people of the other copy are not. `Game::copies` knows who is in which. Outside a hall everybody is together.

- People are kept apart by what they are sent: list a person, or anything they carry, with `Sight::add_in`, and nobody in another copy hears of it.
- Anything that looks for people near by has to leave out those for whom `Copies::apart` is true. Talk, voices, shots, blades, blasts, witnesses, care and arrests do.
- Doors, lifts, counters and the computer's people are one for all copies. So are crates that stand on the floor.
- A party comes together in one copy, and whoever is after somebody, in a fight or as a marshal, comes to theirs, full or not. So nobody gets away by going in.
- Whoever steps out has 30 seconds to come back to the same copy.

## Civil ships at the ports

`traffic.rs` flies residents' ships to Corrin Ring's moorings and Vantry's pads while a player is near enough to see them. They follow lanes worked out once from the named pads and the colliders, so a new building or pad moves the lanes, and `tests/traffic.rs` fails if one goes through a wall. They take pads through the tower like everyone else, always leave one free, and wait for players. They are not in `ships`: a feature that looks for every ship must ask `Game::traffic()` too. Nothing of them is saved.

`tl_sim::tram` runs Vantry's cable cars. Where each is depends on the world's clock alone, so nothing is sent or saved: server and players work it out from `client/assets/places/vantry_tram.json`, which `art/places/vantry/canyon.py` lays. Whoever is in a car is carried with it first and then walks about in it. The gates of a platform are solid until a car stands behind them with its doors open. After moving the line, run `cargo test -p tl-sim --test tram` (`TRAM_BOTS=1000` for the long one), which fails if a car or its riders meet a wall. Known limit: a shot at someone in a moving car from outside it is judged where the shooter's game had heard of them, not where it drew them, which is up to a metre or two ahead.

## The law on foot

Part of `fight`. `crates/tl-law` holds the rules and knows nothing of the world. `src/fight/law.rs` keeps the book and says which area a place is in, `police.rs` does what happens between a crime and an arrest, and `prison.rs` what comes after. `src/goods.rs` says what somebody carries that is not theirs to have.

- **Your feature sees a crime:** call `Law::report` with who saw it, then `Fight::raise`, so that marshals hear of it. Without a witness nothing happens.
- **Guards:** a group in `data/fight/fight.ron` can have `when: From(Watch)`, and stands there only at that level or a higher one, or `when: SentFor`, and comes once an outlaw has been about for the level's `arrive` seconds. They come and go where no player is looking.
- **Stops:** a guard stops someone over goods in their hands, a marshal over goods in their ship too, over a report, or for being wanted. The player has 20 seconds. Whoever has been searched is left alone for ten minutes.
- **Ties:** `Here::ties` says whether two people are friends, in one party or company, or at war. Harm between friends costs a fine and brings nobody. Harm in a war both signed for is no crime.

Known limits: nobody but marshals looks into a ship. What a marshal finds in a ship that is a stranger's stays there.

## The law in space

Part of `fight` too. `src/patrols.rs` sends the patrols and hears what ship combat has to say, `src/fight/ships.rs` knows who is wanted and what a blow costs, and `crates/tl-combat/src/police.rs` flies them. Their ships are `patrols` in `data/combat/raiders.ron`.

- **Where there is law:** `area_at` in `police.rs`. In open space the nearest town's law holds as far as its level sends patrols: 50 km, 3,000 km, 15,000 km or everywhere, and never in the middle of the Grindstone. Patrols that are on to somebody follow past that line.
- **Patrols:** one fighter, two, a gunship and a fighter, or a warship of 300 m with a gunship and two fighters, after the level's `arrive` seconds. They hail, wait 15 seconds and fire. Every 75 seconds of firing brings one more, as long as the area has any to spare. Whoever holds still for 20 seconds, or lies dead in space, goes to Hale, and the ship to Corrin for 400 credits. Paying the fines sends them home. Near a port every gun is locked, so they wait outside.
- **Crimes between ships:** hull damage is assault, a ship left dead in space is piracy, and whoever dies aboard was murdered. The ship that was hit calls for help herself. A freighter that somebody was hired to rob is jammed, so only other pilots and patrols within 10 km can tell.
- **Outlaws are fair game.** Every ship with one aboard is `Side::Wanted` to all who see her. Mark her, stop her and clamp on to bring them in alive for the whole bounty. Blowing her up pays two fifths, and they stay wanted.

- **Rounds (`src/rounds.rs`):** every so often (`rounds` in `data/law/law.ron`: 20 minutes on average when it is calm, 4 in a Lockdown) a patrol comes past a ship in flight and scans her for 8 seconds. Hot engines and open crates show, hidden ones less. If something shows, or at any time in a Crackdown or worse, she is told to stop, and her pilot answers from the seat with the same four answers as on foot. They act on it once she has held still for 8 seconds. Who flies on for 45 seconds is running: that goes on record, and they fire until she stops or is away. Nobody is looked over near a port, within 30 seconds of a shot, or within ten minutes of the last search.
- **Ships for marshals (`src/patrol_loans.rs`):** on shift and at a port a marshal can borrow a Stoat, and from the rank of officer a Mastiff. They are `lent`: never saved, no cargo, no Wick. They go back when the shift ends and nobody is aboard, or after standing empty for 15 minutes.

Known limits: whoever comes aboard at the end of a stop or a chase is not seen doing it. Stolen crates that a patrol finds in a hold stay there, and only the fine is paid.

## Desks at the outposts

- **Shops:** `deals::ports()` lists every port with a shop: `PORTS`, then the outposts in `data/market/outposts.ron`. An outpost shares the stock and prices of a row in `data/market/places.ron`, usually its moon's town. One that is a row of its own there, such as the Harrow refinery, can have a furnace. What is bought waits at the site `<scene>.pad`, beside the pad; `cargo run -p tl-sim --example pad_spots` finds room for it in a new outpost. A new shop also needs its scene in `TRADES` in `client/boot/hands.gd`.
- **Repairs:** `src/workshop.rs`. Most outposts have no tower, so a ship on its legs within 150 m of a `term_repair` counts as docked. Whoever stands at the desk hears the price once a second, in `Tell::Workshop`.

## Friends, parties and companies

`src/circle.rs`, on in every shared world (`Preview::open_in`), and not in single player, where nobody else is. Without it, `Game::blocked` is false and `Game::crew` is only the player, so call them without asking whether it is on.

Mentors come with it (`Circles::teach`). A lesson begins when someone who offers to teach, and has finished ten jobs, sits down in the ship of a player who asked for a mentor, with that player aboard. It ends when they are more than 300 m apart, or one is away, for two minutes. While it lasts and for `hands_off_days` after it, `Social::hands_off` and `may_take` say who may take nothing from whom. Trade (`Deals::fair`), bases (`Making::hands_off`), shared pay, companies, lent ships, fuel, repairs and the packs of the dead all ask, and no lesson begins while the two are paid for work together (`Jobs::owe_each_other`). Only new players can ask for a mentor. Anything new that passes money, goods or ships between players has to ask too. Earned looks are put on and taken off under Mentors (`SocialAsk::WearLook`), and everybody in sight is told with `SocialNews::Wears`.

- `Game::blocked(a, b)`: ask before one player's words, voice, request or trade reaches another. When the other did the blocking, answer as if they were not there.
- `Game::crew(who)`: everyone in their party and those linked with it.
- Other players are named by `Who`, never by account.
- Players see where someone is only inside a party, and whether they are online only as a friend, in the party or in the company. Somebody who blocked them always looks away, also in the company's list and in the news of who came (`Game::tell_who_is_here`).
- No two people have one name. Who joins under a name that somebody has, or one that looks like it, gets a number behind it (`Social::called`), and the people screen tells them what others call them. Names are known from the first time someone joins with this on.
- Somebody who goes on flying a ship that is not lent to them any more has ten minutes to land. Then it is towed to a port, and they pay (`src/loans.rs`). A ship that a borrower left far from its owner can be had back with `/tow`.

Known limits: contracts between players are not shared with the party: `Jobs::sign` can already split the pay, but `DealAsk::Sign` gives it nobody. It would take handing it `Circles::split` as `hands_off` is, leaving the poster out, a check that no mentor is paid by a student that way, and a line in the contract that says so.

## What a company owns

Comes with friends and companies (`social`). Ranks, rights and the bank are in `tl-social/src/company.rs`, and everything that stands in the world is in `src/firm.rs`. `tests/company_ranks.rs` goes through every right: who has only that one can, who has all the others cannot.

- **Ships:** given under Company wars by any member (`WarAsk::GiveShip`), 40 at most. `Game::dock` puts one in the store under Corrin, and from then on it is a ship in the world whose owner is `company_account(id)`. Whoever has `Use` finds it in their own list of ships and calls it, flies it and puts it away (`ShipAsk::PutAway`). `Remove` takes it out for good.
- **One person at a time:** `Game::using` says who, from the call or from sitting down at the controls until it is put away, they take another ship, or they leave. After a restart it is worked out from who flew it last. Somebody else can take over a ship that stands at their port with nobody using it. Crates that others left aboard are then put down at that port for them (`put_off_crates`).
- **Who pays:** whoever flies, for the call, fuel, repairs, tows and the rescue of a lost ship (`Game::payer`). The company's bank pays for none of it. The ship comes home damaged as a player's own does, and is never lost.
- **Who answers:** the pilot, to the law and in a war. With nobody at the controls it is the head (`Game::keeper`). Ask those two, never `Ship::owner`, which may be no person.
- **Losing the right:** a call that has not set off is dropped. In the air they have ten minutes to land, as with a lent ship, and on the ground they leave the seat.
- **At stake:** a ship staked in a war is nowhere in the world. `Game::at_stake` covers the moment before it leaves.
- **Bases:** claimed with `company: true`, which needs `Station`. Who claims it pays, and anyone in the company can pay the rent. All members can go in and wake up there. `Use` works there, `Remove` takes goods out, and `Station` builds, renames and gives it up (`tl_bases::Bases::may`). One of them can be called the station (`SocialAsk::SetStation`), which is a name and no more. A company with a base or a ship cannot be ended.
- **Goods:** a company's goods are what is in the stores and racks of its bases. Loose crates are always somebody's own, because carrying, selling and jobs all ask for an owner who is a person.
- **Mentors:** who teaches somebody in the company, or somebody who left it lately, may not fly its ships, take anything out or use its bases (`Social::may_fly`, `may_pass`, `Making::hands_off`).
- **Several copies of the world:** ships and bases are in the first copy only. From another, the page can be read, and ranks, bank, paint and the name of the station can be changed. Calling a ship, giving or taking one and claiming ground cannot.

Known limits: `SetPaint` keeps the key of a scheme, but no ship wears it yet, so the client does not show the right `Paint`.

## Wars between companies

Comes with friends and companies (`social`), so it is on in every shared world. The rules are in `tl-social/src/war.rs`, the messages in `tl-core/src/war.rs` (`SocialAsk::War`, `SocialNews::War`), what players ask and hear and the score in `src/wars.rs`, and what happens in the world in `src/war_world.rs`.

- **Who is an enemy:** `Circles::ties` says so for everybody, on foot and in ships. For a ship it is whoever sits at the controls, or her owner when nobody does (`Game::who_flies`), so a bystander flying an enemy's ship is still a bystander. Players get `WarNews::Foes`, the people and ships in sight that they may fire on. People count only with nothing solid between, because a mark must not give away who hides.
- **Places:** `war_world::PLACES` lists the outposts that can be fought over. Never add a port, a town, a clinic, a shelter or a place that a story needs. Without `outposts` the only goal is cargo.
- **Score:** holding a place is saved by the full minute. Cargo is saved after the lost ship is saved as back home, so a crash can lose a score but never count it twice. Who keeps a station is saved when it changes and once a minute. Time in which the server stood still counts for nobody, and after a start people have five minutes to come back.
- **Ships at stake:** a company's ships are in `war.N` while they are at stake. Anything in a store is nowhere in the world (`add_ship`).
- **Several copies of the world:** the first keeps the wars. The others know who may fight, and send it who stands at a place (`Abroad::holds`) and what was sunk (`Game::take_sunk`). Ships can only be given to a company, or taken, by someone in the first copy.
- **Not told:** what another company has in its bank, who of it is online, and that somebody blocked the one who asked for help.

## Everyday clothes

`src/clothes.rs`, always on. `data/clothes/clothes.ron` lists every piece and the two counters that sell them, the `term_outfitter` of Corrin's hall and of Vantry, where armour is sold too once `fight` is on. What a player bought and has on is in their `SavedPerson`, and the price leaves in the same save. The server never decides whether clothes show: the client does, from the helmet, the armour and `Outfit::on`.

## Voice

`src/radio.rs` decides who hears whom, in speech and in text. A rule about that goes there, and holds for both. Sound is never kept.

| Channel | Who hears it | Needs |
|---|---|---|
| `Nearby` | In speech: people within 30 m who can see each other. In text: within 40 m | |
| `Party` | The party and those linked with it, at any distance | `social`, in every shared world |
| `Company` | Its members, at any distance | `social`, in every shared world |
| `Radio(n)`, 1 to 999 | Everyone tuned to that number, at any distance | `Action::Tune`. One number at a time, and only those on it may use it |

- `tl_net` passes speech on as it arrives, by what `Game::on_air` says once every six ticks, and whenever somebody begins or changes channel. Each packet says what it goes out on (`voice::Over`: near, a radio channel, or both). That is only a wish: `on_air` reaches nobody on a channel the speaker is not on. A channel that cannot exist ends the connection.
- Each listener gets a voice once. Who would hear it both ways hears it through the air within 10 m, and by radio from further off.
- Nobody who is blocked is heard or read, on any channel, either way.
- A listener is sent 12 voices at most: the party's first, then the nearest, then the company, then open channels, and among equals whoever began first. A speaker reaches 200 people by radio at most (`Game::most_ears`), with 75 packets and 10,000 bytes a second, and may change channel about twice a second. Text by radio is limited to one message a second, with eight saved up.
- Somebody heard by radio may never have been seen, so the listener is told the name once: `GameEvent::OnAir`.
- Being tuned in is not saved. The client says it again after every connection.
- `Action::Spoke` is what somebody said aloud, written down by their own computer (`crates/tl-speech`). It reaches those the voice does, is marked `spoken`, and is never an order like `/tow`.

With several copies of the world, text to the party and the company crosses over (`CrewSaid`, `FirmSaid`). Speech does not cross, and neither do open channels: each copy has its own channel 4.

## Old power in ruins
`src/old_power.rs`, always on. A place whose art has the points `term_power_1`, `term_power_2` and so on, `term_start`, and doors named `door_old_...` gets it all: the switches first, then the generator, then the doors. None can be put back. Sand stops the generator after two hours, and what was opened stays open, also after a restart. Lamps in a group named `on_term_start` burn only while it runs.

## Events in the towns

`src/events.rs` looks every ten seconds at the shops, the people's mood and the ships lost, and starts what `data/events/events.ron` says follows from it. It never pays anyone: its jobs are paid by the board as others are. A new kind is a row there, its job a row in `jobs.ron`, and its name a line in `data/events/README.md`. When something of yours ends a ship's voyage or beats raiders, call `Deals::ship_lost` or `Deals::raiders_beaten`.

Events can also be away from the ports, and one that is missed can grow into another: today at the wreck of the Patience, where hunger grows into an attack and an attack into raiders who stay. `src/siege.rs` takes in what players bring there and flies the raiders, only while a player's ship is near. How to write one is in `data/events/README.md`.

## Tests that every feature needs

- With the feature off, nothing changes: the tests in `tests/game.rs` pass untouched.
- Kill and reopen. `MemoryStorage` in `tests/game.rs` shows how: drop the `Game`, open another on the same storage, and check that nothing is lost or doubled.
- The same request twice with the same `TxId`.
- A request from too far away, with full hands, and with numbers that are not numbers.

## Working beside each other

`src/game.rs` is shared by five threads. Keep each change to it small, put your hooks in one pull request of their own, and merge main just before you open it. Do not run `cargo fmt`: it rewrites the whole repository.

Questions go to the multiplayer server thread.

## Rovers

`rovers.rs`, behind the preview `rovers`. How one drives is in `crates/tl-sim/src/rover.rs`, its numbers in `data/vehicles` and its shape in `client/assets/vehicles`. The ship seller at Corrin sells them (`data/market/rovers.ron`), and test worlds hand them out (`TestAsk::Rover`).

- A rover is an item in the ledger. Nothing moves it but `crates/tl-jobs/src/yard.rs`, and where it stands is a record written in the same transaction. A player may own four.
- A new one waits in store. `BringRover` puts it beside their ship in the hangar at Corrin, `StoreRover` puts it away. That is free when it is at Corrin and costs a twentieth of its price from anywhere else, so none is ever lost. One that left the world with a ship comes back the same way, and a crate on it goes to the yard at Corrin. It is sold back from the store for 60 %.
- Its bed takes one crate that a person can carry. In the ledger that crate is in the rover; in the world `Crate::on` ties it to the bed. Only those who may drive it may load it, and a loaded one can't be put away or sold. Loading a rover does not count as loading the ship of a job.

- Its owner drives, and so may whoever may fly their ships. Anyone may sit beside the driver. Nobody gets out above 2.5 m/s.
- Somebody in a seat is measured from the same thing as the rover, never from the rover itself. Each tick puts them where their seat is, and the client draws them where it draws the rover.
- It changes frame on a ramp as people do. In a hold it adds its weight to the ship, charges, and keeps the door from shutting on it.
- It is saved with its ship. While she is out of the world, in a store, so is the rover.
- It fits up the ramps of the Tern, Relay, Shoal, Gannet and Commons. The Drudge's hold is 35 cm too short and the Mastiff's door too narrow.

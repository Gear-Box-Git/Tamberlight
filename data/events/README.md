# Events

Things that happen to a place because of how the world is doing, and that everybody there has a part in. `crates/tl-server/src/events.rs` runs them, wherever the residents and the shops are on.

- `events.ron`: each kind's cause, goal, length, what its two endings do, and its words.
- `jobs.ron`: forms for the job that comes with it, the ports events can be at, and the goods they can be about.

## Kinds, for small talk

Residents can say something about an event where they live: `When::Event("relief")` in `data/characters/setting/residents.ron`. Each kind has three names: the kind itself while it is on, and `_met` or `_missed` after it for the next four hours of play. A line cannot know which good it is about, so leave it out. `Short("food")` is there for that.

| Name | When it is used |
|---|---|
| `relief` | The shop is running out of something people need (water, food, medicine, tea and coffee), and everyone is asked to bring some |
| `relief_met` | Enough came. People are glad, and a freighter is bringing more |
| `relief_missed` | Too little came, and the rest was bought up in a rush |
| `standstill` | Work has stopped for want of ice, plate, fuel, circuits or gas |
| `standstill_met` | It came, and the machines run again |
| `standstill_missed` | The shift went home, and what it would have made is missing from the shop |
| `market_evening` | The warehouse is too full of something, so it is cheap tonight. Lamps, and a band that knows three songs |
| `market_evening_met` | It all went. A good evening |
| `market_evening_missed` | Much was left, and some of it has gone bad |
| `strike` | People have been unhappy for days and have stopped work. The committee wants tea before it talks |
| `strike_met` | They talked and shook hands |
| `strike_missed` | The talks failed. A lot of work was not done, and everyone is sore about it |
| `pirate_scare` | Ships on their way here were lost to raiders. The freighter captains sit in the bar |
| `pirate_scare_met` | Enough raiders were beaten, and the freighters fly again |
| `pirate_scare_missed` | Two more freighters never arrived |
| `patience_hungry` | The cutters who live off the wreck of the Patience are running out of food, and so are people with guns near them. Everyone is asked to bring some to her hangar |
| `patience_hungry_met` | They have enough again, and nobody was attacked |
| `patience_raid` | Nobody fed them in time. Raiders have come to the wreck for what is left |
| `patience_raid_met` | The raiders were beaten and the cutters kept the place |
| `patience_held` | Nobody stopped the raiders. They took the food and the hangar, and stay until somebody beats them |
| `patience_held_met` | Somebody took her back |
| `patience_held_missed` | Only in test worlds: the raiders left by themselves |

The speaker lives at the place. For most kinds that is Vantry or Corrin Ring, the only ports with a shop that players can use. What happens at the Patience is talked of at both of those and by her neighbours, Odd Lot (`patchwork_wheel`) and Grindstone Station.

## At the Patience

She is a wreck with no shop, so her events are at a `ground` and not at a port. What makes them is real: the cutters' store is a place in `data/market/places.ron`, which computer freighters serve only when it pays. When food is dear at Corrin Ring they stay away and it runs low. Food that players buy up at Corrin has the same effect.

1. **Hungry.** Ships that stand in her hangar with an outer door open have their food carried out, one crate a second, until there is enough. It is paid for out of the cutters' till at the price of their store. If a freighter brings enough first, that ends it well too.
2. **Raid.** If the time runs out and food is still short, raiders come: the ships in `ships`, in that order, as many at a time as there are players' ships to meet them. They fly only while a player's ship is within 25 km. Only these raiders count.
3. **Held.** If that time runs out as well, most of the food is gone and raiders stay off the wreck. There is no end to it but beating them.

How it ended (`lasts: true`) stays in the News, and with her neighbours' talk, until something else happens there. All of it is saved. Nobody new comes for six hours of play after an ending.

A player's own story never changes this, and this never changes a story. Nobody here mentions who looks after her lights: that is for *Lights Still On*.

## Changing one

A new kind needs a cause, a goal and effects that `events.rs` already knows, and, if it is about goods at a port, a form in `jobs.ron`. `Grows("other")` among what happens when it is missed turns it into another kind, whose cause is `Grown`. Times are in minutes of play: they stand still while nobody is on the server. In a test world, "Try this" in the menu begins one.

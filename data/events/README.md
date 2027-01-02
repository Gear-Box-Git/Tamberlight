# Events

Things that happen to a place because of how the world is doing, and that everybody there has a part in. `crates/tl-server/src/events.rs` runs them, wherever the residents and the shops are on.

- `events.ron`: each kind's cause, goal, length, what its two endings do, and its words.
- `jobs.ron`: forms for the job that comes with it, the ports events can be at, and the goods they can be about. Also the job that comes with a wreck near a port, which is no event: see `crates/tl-server/src/wrecks.rs`.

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

The speaker lives at the place: today that is Vantry or Corrin Ring, the only ports with a shop that players can use.

## Changing one

A new kind needs a cause, a goal and effects that `events.rs` already knows, and, if it is about goods, a form in `jobs.ron`. Times are in minutes of play: they stand still while nobody is on the server. In a test world, "Try this" in the menu begins one.

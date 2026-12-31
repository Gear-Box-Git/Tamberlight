# Stories, characters and residents

Track O. Step 7 work, running ahead. **Switched off:** nothing on `main` depends on `crates/tl-residents`, and no server or client reads these files yet.

| File | Holds |
|---|---|
| [HISTORY.md](HISTORY.md) | The setting's past, who runs what, and what really happened (spoilers) |
| `data/stories/*.ron` | Six stories |
| `data/characters/*.ron` | 43 named characters |
| `data/characters/setting/places.ron` | Places, spots, jobs and how many residents live where |
| `data/characters/setting/residents.ron` | Needs, moods, names and small talk |

## The six stories

| Story | Person | Job | Starts at |
|---|---|---|---|
| Find the Marrow | Sefa Marrow | Investigation | Oda's Noodles, Vantry |
| Walk the Slow Lorry Home | Abel Quarrie | Hauling | Corrin Yards |
| Lights Still On | Bek Sorley | Salvage | Patchwork Wheel |
| Second Place | Vex Tolliver | Racing | Race office, Vantry |
| Cold Hands | Noor Eskildsen | Medical rescue | Sill Camp |
| Dace Orrin, Alive | Dace Orrin | Bounty hunting | Marshals' office, Corrin Ring |

They can be played in any order. Each has three endings. The minutes on each beat are the writer's estimates, 105 to 135 on every route. They assume rocket burns. A player who pays for a Wick crossing on every trip could save roughly 20 minutes at most. **Nobody has played them yet**, so SOC-007 stays unticked.

## Rules

- A line is `(id, who, text)`, the same as `data/dialogue`: at most 200 characters. An id names a voice recording. Edit the text freely until it is recorded, but do not reuse or rename an id.
- Ids start with the character's id, `res_`, or the story's two letters: `mw`, `sl`, `lo`, `sp`, `ch`, `do`.
- `truth` and `knows` are for writers. Never send them to a client.
- A story belongs to one player. Two players may leave the Patience in different states, so an ending changes that player's facts, News and how people treat them. It does not change the shared world.
- In a group, everyone who is on the same beat and present gets the progress. Each player makes their own choices.
- Failing never takes anything away. The beat is tried again.
- Every goal is something the server can check: a verb, a target and a count.
- Named characters cannot be killed for good.
- Money is a request to the ledger, from a named account. Nothing here creates credits.

`cargo test -p tl-residents` plays every route of every story, and checks names, places, ids, lengths and timings.

## For the server, when step 7 comes

1. `Library::load("data")` once.
2. `StoryRun::start`, then report everything players do with `did`. Carry out the notices.
3. Turn a `Pay` notice's `key` and the account into the `TxId`, so a repeat after a crash pays once. Save the run in the same commit.
4. `Memories::greeting` gives the line when a player walks up to somebody.
5. `Population::near` gives the residents to give bodies to. `Population::day` runs once a ship day with what each place ran short of. `demand` and `output` feed the economy.

## Names other tracks can rely on

Rosa Okell guides the first delivery, Hollis Adeyi is Corrin tower, Yusuf Kerr is Vantry tower, and Pilar Stennett signs for the medicine. From the artifact, and so fixed: Rosa, Vex, Bek, Oda, Dace Orrin and the ship *Marrow*. The surnames of the first four are ours.

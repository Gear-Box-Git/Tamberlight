# Single player

Single player is the same game on a server of your own. It runs the same program, rules, prices and jobs as multiplayer, so nothing has to be built or balanced twice. It needs no internet connection.

## What is separate

| | Single player | Multiplayer |
|---|---|---|
| Started by | `Game.play_solo` | `Game.host_local`, `Game.connect_to` |
| Player's identity | `solo/identity.txt` | `identity.txt` |
| World: character, credits, ships, cargo, jobs, progress | `solo/world` | `world` when hosting here, otherwise the server's own |
| Players | 1, on this computer only | up to the server's limit |

Paths are inside the game's user folder. Settings, key bindings and the player's name are shared, because they belong to the person and not to a character.

There is no way to bring anything across, in either direction. Two things hold that:

- the identities differ, so an account in one world owns nothing in the other;
- the server marks a single-player save when it is begun. Without `--solo` it refuses to open one, and with `--solo` it refuses any other.

The test world (`docs/CLIENT.md`, "Test mode") is a third one, with its own identity and save in `test/`. The server gives things away there, so it refuses to open any other save with `--test`, or that save without it.

Keep it so: never add an import, an export or a shared unlock. Rewards for playing, cosmetic ones included, stay in the world they were earned in. The save file belongs to the player, who can change it, which is one more reason why no server may trust it.

The world stops when you leave and goes on from the same moment. It does not stop while a menu is open.

## What stands in for other players

**These are decisions for work that is mostly not switched on yet, not a list of what works today.** Whoever switches a system on makes it work alone too. Player ships never have NPC crew, here or anywhere.

| Needs others | Alone |
|---|---|
| Crew | You fly every ship by yourself, under the same solo rules and strength. Seats beyond yours stay empty; turrets without a person are silent |
| Contracts posted by players | Residents, stations and companies post them, from real shortages, for the same pay |
| Posting your own contracts | NPC haulers, miners and escorts in their own ships may take them, by the same escrow |
| Trade between players | The markets, and residents who buy and sell |
| Medical rescue, repair calls | NPC rescue ships answer you, and residents in trouble call for you |
| Bounties, piracy, marshals | NPC outlaws, traders and marshals. You can take any side |
| Hired soldier, large battles | NPC ships fill both sides, by the normal ship rules |
| Races | NPC racers, and your own best times |
| Companies | You can found one for its bank, hangar and paint. Ranks have nobody to give them to |
| Company wars | Against NPC companies, with the same signing, goal, end date and stakes |
| Mentors | The guide from the first delivery. Mentor rewards stay multiplayer only |
| Parties, matching, voice | Not shown |
| Server events | Run at a size for one player, from the state of your own world |

A job that cannot be finished alone must not be offered in single player. `local_state()` has `solo`, which `UiState` carries, for screens that need to know.

# Tamberlight

An original, free PC space game in first and third person, set in one star system with no loading screens. It is an early test version: playable, unfinished, and changing every day.

**[Download the newest test build](https://github.com/Gear-Box-Git/Tamberlight/releases)** for Windows or Linux.

- **The easy way:** take `Tamberlight-Setup.exe`, or on Linux `Tamberlight-Setup-linux.tar.gz`, and open it. It installs the game, and each time you play it fetches only what changed since. Your saved games and settings stay. A release that does not list it has only the zips.
- **By hand:** take `Tamberlight-windows.zip` or `Tamberlight-linux.zip`, unzip it and open Tamberlight.

Windows will say that it protected your PC, because the programs are not signed. Choose "More info", then "Run anyway". The installer needs this once, not for every update. A Windows 11 with Smart App Control on may refuse without that choice.

 `HOW TO PLAY.txt` inside has the controls. To run a server for friends, take `tamberlight-server` from the same page and read [its guide](crates/tl-server/README.md).

## What is in it

**In normal play:** you wake in the arrivals hall at Corrin Ring and choose your first job: courier, miner, repairer, surveyor, racer, pilot for hire or bounty hunter. The job comes with a small ship of your own, and a guide leads you through it until you are paid. Most of them take you through space and down through the air of the moon Oru to the city of Vantry. After that there are 17 kinds of work at the two ports, shops and a furnace, contracts with other players, fifteen ships to save up for, and ground of your own on a moon to build a base on. Ships have weapons, shields and systems to mend, and once you have finished a first job raiders may attack. Alone, or with friends on one server: there you can keep a list of friends, fly as a party that shares its pay, lend your ship, start a company with a bank, and learn from a mentor. Beyond the ports there are 60 outposts to look round, on three moons and in space. One is Sill Camp, where ice is cut: it has a landing strip, a bar, a clinic, bunks, a shop and a desk that brings your ship. Another is Corrin Yards on Hale, the town that builds ships: four pads, ten hangars, a hall where you call your ship, a freighter on the slip to climb over, bunks, a clinic, a market, a gunsmith, a clothes shop, repairs, and a committee room with a bar. Most have a job board and a fuel pump, a ship stuck at any of them can call a tow, and the customs post Picket 9 is waiting for its mail. People live and work at every one, and the screens at weather posts and relays tell when a storm is coming, what is running short and what pays. The Harrow depot and Corrin's hall send your crates to each other, and False Bottom, a lawless den in the Grindstone, has a vault to rob. Every bunk can be slept in, nine places have a clinic, and the Quiet Lawn is a hospital. At 27 of the others you can buy and sell, at the prices of the town that supplies them, and 27 can repair your ship. The Harrow refinery has a furnace too. The outposts have no crafting yet.

**Six stories**, in normal play too, have characters of their own and three endings each, and lead out to many of these places. The slate (Tab) says under Stories who to talk to.

**In test mode**, on the title screen, every unfinished feature is on: 22 ships, caves and animals, crafting and the Wick drive. F2 opens a menu that takes you to the start of each. It never touches your saved games. These stay out of normal play until each is good enough.

**Guns and the law**, in normal play too: there are guns to buy and fit out, armour, injuries, and a law that remembers. Guards and patrol ships come for whoever is wanted, and a sentence is worked off in the mine on Hale.

## Known faults and limits

- It has hardly been tried on real computers. Frame rates are aimed at a GTX 1070 with High graphics, but only one short log from such a card exists, from the first test build.
- Several ships still look rough close up. Rebuilt ones are on their way.
- Landing with very little fuel left can still wreck a ship. A ship taken from raiders is lost when the server restarts, or when a single player game is closed.
- Typing needs a keyboard: with a controller there are no letters on the screen. J, C and X on the map, Q and E on the slate and R in base building cannot be changed in Settings.
- 500 players have been tried only with automatic ones, on one machine. See [the numbers](crates/tl-server/SCALE.md).
- Everything else known is in the [open issues](https://github.com/Gear-Box-Git/Tamberlight/issues).

Something wrong? Press F8 in the game. It saves a picture and notes to send with a new issue.

## Working on it

`python3 tools/build/build.py --run` builds and starts the game. It needs Rust and Python, and fetches Godot itself. `cargo test --workspace` checks the rules and the server.

Start with [CLAUDE.md](CLAUDE.md), the short guide to how work is done here. Then:

- [Technical plan](docs/ARCHITECTURE.md)
- [Who owns which folder, and how work lands](docs/WORKSTREAMS.md)
- [Requirements checklist](docs/REQUIREMENTS.md)
- [Working on the client](docs/CLIENT.md)
- [Adding a feature to the server](crates/tl-server/FEATURES.md)
- [Tests](tests/README.md), and [looking at an asset from every side](tools/inspect/README.md)
- [Installing and updating](crates/tl-update/README.md)
- [Speed and memory](docs/PERFORMANCE.md)
- [Style guide](docs/STYLE_GUIDE.md)
- [Single player](docs/SINGLE_PLAYER.md)
- [The Wick drive](docs/WICK_DRIVE.md)
- [Sources and licences](docs/LICENCES.md)

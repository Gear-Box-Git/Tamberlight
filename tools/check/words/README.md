# Words

`python3 tools/check/words/words.py` reads the source and lists what the game can say or do that a
player is never told: refusals and news without a sentence, tower and guide lines without words, keys
that do nothing, ship faults the interface never gets, and things in the playable places that offer
nothing. It needs neither the game nor Godot.

`known.json` holds what is wrong today and why. A new fault fails the check. So does a listed one that
has been mended: take it out of the list.

`tests/words.rs` is the other half. It asks the real game for everything in twelve states and checks
the answers, and puts a ship in trouble to see whether anyone is told.

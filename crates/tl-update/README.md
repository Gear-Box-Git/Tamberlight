# Installing and updating

One small program installs the game, keeps it up to date and starts it. Players get it as `Tamberlight-Setup.exe`, or `Tamberlight-Setup-linux.tar.gz`. Once installed it is `tamberlight-launcher`, and the shortcuts open it. The plain zips stay on the release page for those who would rather do it themselves.

## What players see

- **First time:** a window with one button, Install. On Windows it also offers another folder. It needs no administrator. It makes a shortcut on the desktop and in the start menu, or an entry in the list of programs on Linux.
- **Every time after:** it asks GitHub for the newest release. If there is nothing new, or no connection, the game starts at once. Otherwise it fetches what changed, with a button to play without waiting.
- **Trouble:** it says what went wrong, and offers to try again, play, or check every file and mend what is damaged. The button Log opens `install-log.txt`, which lies beside the game, or in `Tamberlight` among the temporary files if the folder cannot be written. Ask for it when somebody reports a fault.
- **Waiting:** a virus scanner opens each new program as soon as it is written, and nobody else can touch the file until it is done. The installer says that it waits, and goes on by itself. Only after 90 seconds does it stop and name the file.
- **Removing:** the list of installed programs on Windows, or right-click the entry on Linux. Saved games and settings stay.

`tamberlight-setup --help` lists the options. Without a screen it works in the terminal. `--server` installs or updates only the server.

## How it works

A release carries, besides the zips:

| File | What it is |
|---|---|
| `update-1.pack`, and more if one would pass 1.9 GB | All files of the game and the server for both systems, cut into pieces of up to 1 MB, each compressed, each there once |
| `update-game-windows.json.zst` and three like it | The list: every file, its pieces, where each is in the packs, and the SHA-256 of all of them |

The launcher reads the list, takes the pieces it already has from the installed game, and asks for the rest as parts of the pack. `src/cut.rs` cuts the game's package where its files begin, so that one changed model is one changed piece.

That only helps if what did not change stays the same in every build. Godot numbers the parts of models at random each time, so `tl-release tidy` (`src/tidy.rs`) gives them fixed numbers. It also compresses each model whole instead of in blocks of 4 KB. Nothing looks different: a test holds that only the numbers change.

Measured on real builds: test-6 was 1,244 MB as a zip and is 855 MB this way. From test-5 to test-6, in which 15 ships were rebuilt, was 534 MB. From test-6 to the game an hour later was 94 MB.

## What keeps it safe

- **From us:** it only asks `api.github.com` and `github.com/Gear-Box-Git/Tamberlight`, over HTTPS, and follows GitHub only to GitHub's own file store. The list must have the SHA-256 that the release page names. Each piece and each whole file must have the SHA-256 in the list.
- **Nothing is used before all of it is checked.** The new game is put together in `game-next`, checked, and only then swaps places with `game`. A list cannot name a file outside that folder.
- **Stopped at any moment**, it goes on with what it has, or finishes the swap. `src/install.rs` explains the folders.
- **The player's own files** in the game's folder move along. Saved games and settings are elsewhere and never touched.
- **Never backwards:** a withdrawn release does not bring back an older one, because newer saves may not open in it.
- **Not under a running game or server:** it asks to close it.
- **Files held by others:** everything that opens, renames or deletes a file goes through `patient` in `src/patience.rs`. Use it for anything new, because a plain `fs::rename` works here and fails on a PC with a slow scanner. Files being filled stay open until they are full, as each close brings the scanner back.

What it does not protect from: someone who can publish releases in this repository. Signing with a key kept outside GitHub would. So would a code-signing certificate, which also stops the warning of Windows; both are for the owner to decide.

Players who have a test build get every newer release. New players get the newest full release, and test builds while there is no full one.

## Working on it

`cargo test -p tl-update` makes releases, serves them from a small web server that can misbehave, and installs them. On Windows a stand-in for a virus scanner grabs the files meanwhile, and `.github/workflows/installer.yml` runs that on every pull request that changes this folder. `tamberlight-setup --pictures FOLDER` draws the window in every state. `nightly.yml` makes the files after the release itself, installs them on Linux and Windows from GitHub, and plays. If that fails it takes the lists away again, and then launchers do not see the release, which otherwise stands.

Keep `FORMAT` in `src/feed.rs` at 1 as long as you can: an older launcher cannot read a newer format, and its owner has to download the installer again. New fields need `#[serde(default)]`.

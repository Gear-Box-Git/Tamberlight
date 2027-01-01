# Technical plan

Decided 31 December 2026. Priority: fastest route to a good, stable game that this team of AI builders can build and test without a person at a workstation.

## Choices

| Area | Choice | Why |
|---|---|---|
| Client | **Godot 4.8**, Forward+ renderer | 67 MB download, MIT licence, no account. Scenes are text, so many builders can merge them. |
| Game logic | **Rust**, one set of crates used by both server and client | The client predicts with the same code the server decides with. Godot loads it through the `godot` crate (0.5.6). |
| Server | One headless Rust program, `tl-server` | Runs for 4 friends on a home PC, and later as several area servers. No Godot on the server. |
| Physics | `rapier3d-f64` for contacts, our own flight model | 64-bit positions, so no jitter 100,000 km from the star. |
| Network | QUIC through `quinn` | Encrypted. Datagrams carry inputs and snapshots; ordered streams carry requests and property. |
| Saving | SQLite for self-hosting, PostgreSQL for the public service, behind one trait | Money and items move only through a double-entry ledger. |
| Models | Python scripts driving Blender (`bpy` 5.3.1 from PyPI) that export `.glb` | Repeatable, reviewable, parallel. Scripts are the source; the `.glb` is committed too. |
| Sound | Python synthesis, plus licensed recordings where synthesis is not good enough | Every outside file is logged in `docs/LICENCES.md`. |
| Data | RON files in `data/` | Ships, goods, jobs and places change without recompiling. |

### Why not Unreal
Unreal would give better lighting and denser models, and that is a real loss. But Epic recommends 32 GB of memory and a GeForce 2080 for Linux development; a cloud builder here has 15 GB, 4 cores and no graphics card. Its source and builds also sit behind an Epic account. We could not build or test it, so every change would wait for a person. Unity has a similar account problem. Bevy keeps everything in Rust, but we would have to build our own scene, interface and animation tools.

### What this costs
Godot has no equivalent of Nanite, so detail levels are made by our model scripts. Large-world drawing is ours to handle. The artifact pictures took minutes each to draw; expect the same mood with simpler close-ups.

## What was tested in the cloud container

| Check | Result |
|---|---|
| Godot 4.8 starts, imports a model, runs our Rust code | Works |
| Blender 5.3.1 as a Python package builds and exports a `.glb` | Works, about 1 second for a trivial shape |
| Draw a frame and save a picture without a graphics card | Works. A near-empty 1280 x 720 scene took **345 ms a frame** on the processor |
| Build the Rust library for Windows from Linux | Compiles. **Not yet run on Windows** |
| First Rust build with physics and Godot bindings | 1 min 50 s from nothing |

### What the cloud can and cannot do

**Can:** all code, the server, model and sound generation, bots, bad-network tests, save and money tests, animation maths (foot sliding, backwards playback, pose order), still captures to compare with the artifact, Windows and Linux builds.

**Cannot:**
- Measure frame rate. 60 fps on a mid-range PC is unproven until it runs on a real graphics card.
- Judge how flying, sticks, mouse aim or controller rumble feel.
- Hear the mix as a player would, or test microphones.
- Catch graphics driver faults on NVIDIA, AMD or Intel cards.
- Prove 500 real players. Bots can load the server, within 4 cores and 15 GB per container.

So each milestone needs one session on a real gaming PC: run the built-in benchmark, fly the delivery, send back the log.

Until then, builders keep to a budget per view: at most 2,000 draw calls, 3 million triangles, 3 GB of textures, 8 shadowed lights. These are starting guesses, to be corrected by the first real measurement.

## Setting up a cloud container

These are the steps that worked on Ubuntu 24.04. Run downloads and builds outside the repository folder.

```sh
# Godot 4.8
curl -sSLo godot.zip https://github.com/godotengine/godot/releases/download/4.8-stable/Godot_v4.8-stable_linux.x86_64.zip
unzip -q godot.zip      # gives Godot_v4.8-stable_linux.x86_64

# Drawing without a graphics card
sudo apt-get update && sudo apt-get install -y mesa-vulkan-drivers xvfb

# Blender as a Python package (Python 3.13)
python3 -m venv venv && venv/bin/pip install bpy==5.3.1

# Rust library for Windows, built on Linux
rustup target add x86_64-pc-windows-gnu && sudo apt-get install -y mingw-w64
```

Import once, then run with a virtual screen:

```sh
$GODOT --headless --path client --import
xvfb-run -a -s "-screen 0 1280x720x24" $GODOT --path client
```

- `--headless` draws nothing. Use `xvfb-run` for captures, and save them from a script with `get_viewport().get_texture().get_image().save_png(path)`.
- Errors about ALSA or audio drivers are expected: the container has no sound card.
- Frames are slow, so capture a few stills, not video.
- `download.blender.org` is blocked here. PyPI has the same Blender version.

## How it works

**Frames.** A position always names what it is measured from: the star system, a body or station, or the inside of a ship (`tl_core::FrameId`). People walk in their ship's own frame, so rolling and burning cannot throw them through walls unless the game means to. The client draws everything relative to the camera, so Godot only ever sees small numbers.

**Ticks.** The server steps 30 times a second and sends nearby changes 15 times a second, less often for distant things. The client predicts its own player and ship, then corrects. We do not rely on two computers getting bit-identical results.

**Who decides.** Clients send inputs and requests. The server decides movement, hits, cargo and money. It leaves out anything the player should not know about.

**Areas.** The server is split into areas (Vantry, Corrin Ring, open space) that talk only by messages, even while they share one program. That is what lets them move to separate machines at step 8.

**Property.** Every ship, crate and credit has one owner and one place in the ledger. Each change carries a `TxId`; repeating it does nothing. A crash replays from the last saved change. Changes are written in order by a second thread, and a player is told "done" only when theirs is on the disk.

**Flying in air.** Each ship's data lists its wings and its lift engines, and either may be empty (Stephen, 31 Dec 2026). The flight model adds up both. Thrust holding a ship up burns fuel; wings do not, so VTOL ships cost more to run in air. Milestone 1 tests both with the Tern, which has wings and lift engines.

**Terrain.** One height function in Rust makes both what you see and what you hit.

## Conventions

- Metres, seconds, kilograms, kelvin, radians. +Y up, -Z forward.
- In Blender, build with the nose along **+Y** and Z up; the exporter turns that into -Z forward.
- Names inside models: `door_*`, `seat_*`, `ladder_*`, `lift_*`, `bay_*`, `term_*` for things you use; `col_*` for collision; `flap_*`, `gear_*`, `panel_*`, `engine_*` for moving parts; `light_*` for lamps.
- Rockets only. No intakes or fans anywhere on a ship.
- This repository uses Git's SHA-256 format (64-character commit ids). GitHub workflows need `actions/checkout` v6.0.3 or later; older versions fail with "couldn't find remote ref". Check any new Git tool or action against this first.

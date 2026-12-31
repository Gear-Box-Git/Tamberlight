#!/bin/sh
# Runs the person without a server, in a throwaway Godot project outside the client.
#   run_demo.sh            walk about: WASD, mouse, Shift run, C crouch, Space jump/up, Q R roll, E use, V view, X shoulder
#   run_demo.sh capture [motion ...]   contact sheets into $OUT (no motion named: all of them)
#   run_demo.sh test       headless checks
# WHO: body_m, body_f, body_m2 or body_f2. WEAR: suit_dray or work. SIZE: of one picture, 240x300. HELMET: any value puts the helmet on.
# CLOSE: close-ups instead of the whole person, such as face,hand_l or all; see capture.gd for the names.
# GUN: the gun in the gun_ motions, dray_no20.
# GODOT: the Godot program. ASSETS: folder with body_m.glb and suit_dray_body_m.glb. OUT: folder for sheets.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
GODOT=${GODOT:-/tmp/godot/Godot_v4.8-stable_linux.x86_64}
ASSETS=${ASSETS:-$repo/client/assets/character}
OUT=${OUT:-/tmp/tl-foot-sheets}
scratch=${SCRATCH:-/tmp/tl-foot-demo}
mode=${1:-walk}
[ $# -gt 0 ] && shift

(cd "$repo" && cargo build -q -p tl-foot --features godot --example foot_ext)
target=${CARGO_TARGET_DIR:-$repo/target}
mkdir -p "$scratch/assets/character" "$OUT"
for part in character gear ui; do ln -sfn "$repo/client/$part" "$scratch/$part"; done
ln -sfn "$repo/client/assets/gear" "$scratch/assets/gear"
cp -ru "$ASSETS/." "$scratch/assets/character/"
cat > "$scratch/project.godot" <<END
config_version=5
[application]
config/name="Tamberlight person demo"
run/main_scene="res://character/demo/demo.tscn"
[physics]
common/physics_ticks_per_second=30
[rendering]
textures/vram_compression/import_etc2_astc=false
anti_aliasing/quality/msaa_3d=1
END
cat > "$scratch/foot_ext.gdextension" <<END
[configuration]
entry_symbol="gdext_rust_init"
compatibility_minimum=4.4
[libraries]
linux.x86_64="$target/debug/examples/libfoot_ext.so"
windows.x86_64="$target/debug/examples/foot_ext.dll"
macos="$target/debug/examples/libfoot_ext.dylib"
END

# Godot 4.8 aborts on leaving the very first import, when it has just met the library; the work is done by then.
import() { "$GODOT" --headless --path "$scratch" --import > "$scratch/import.log" 2>&1; }
import || import || { cat "$scratch/import.log"; exit 1; }

case $mode in
walk) exec "$GODOT" --path "$scratch" "$@" ;;
test) exec "$GODOT" --headless --path "$scratch" --script res://character/demo/test_rig.gd ;;
capture)
	run="$GODOT --path $scratch --audio-driver Dummy --rendering-driver ${DRIVER:-vulkan} --resolution ${SIZE:-240x300} res://character/demo/capture.tscn -- $OUT $*"
	if [ -n "$DISPLAY" ]; then exec $run; else exec xvfb-run -a -s "-screen 0 640x480x24" $run; fi ;;
*) echo "walk, capture or test?" >&2; exit 2 ;;
esac

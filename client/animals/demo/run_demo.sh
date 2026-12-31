#!/bin/sh
# Pictures of the animals, in a throwaway Godot project outside the client.
#   run_demo.sh [kind ...]        one sheet of close-ups and one of every gait and act, per animal, into $OUT
#   run_demo.sh test [kind ...]   the checks in client/animals/tests
# CLOSE: only these close-ups, such as eyes,mouth, or none. MOVES: only these clips, or none. SIZE: of one picture.
# GODOT: the Godot program. OUT: folder for sheets. SCRATCH: the throwaway project.
set -e
here=$(cd "$(dirname "$0")" && pwd)
client=$(cd "$here/../.." && pwd)
GODOT=${GODOT:-/tmp/godot/Godot_v4.8-stable_linux.x86_64}
OUT=${OUT:-/tmp/tl-animal-sheets}
scratch=${SCRATCH:-/tmp/tl-animal-demo}
mode=capture
[ "$1" = test ] && { mode=test; shift; }

mkdir -p "$scratch/assets/animals/tex" "$OUT"
ln -sfn "$client/animals" "$scratch/animals"
cp -u "$client"/assets/animals/*.* "$scratch/assets/animals/"
cp -u "$client"/assets/animals/tex/* "$scratch/assets/animals/tex/"
# Packing pictures for the graphics card takes minutes and hardly shows; leave it out here.
sed -i 's|^compress/mode=2|compress/mode=0|' "$scratch"/assets/animals/tex/*.import
cat > "$scratch/project.godot" <<END
config_version=5
[application]
config/name="Tamberlight animals demo"
[rendering]
textures/vram_compression/import_etc2_astc=false
textures/default_filters/anisotropic_filtering_level=3
anti_aliasing/quality/msaa_3d=2
END
import() { "$GODOT" --headless --path "$scratch" --import > "$scratch/import.log" 2>&1; }
import || import || { cat "$scratch/import.log"; exit 1; }

if [ $mode = test ]; then
	exec "$GODOT" --headless --path "$scratch" -s res://animals/tests/run.gd -- "$@"
fi
run="$GODOT --path $scratch --audio-driver Dummy --rendering-driver ${DRIVER:-vulkan} --resolution ${SIZE:-480x360} res://animals/demo/capture.tscn -- $OUT $*"
if [ -n "$DISPLAY" ]; then exec $run; else exec xvfb-run -a -s "-screen 0 1280x960x24" $run; fi

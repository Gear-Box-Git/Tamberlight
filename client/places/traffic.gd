class_name Traffic
extends Node
## Flies the small craft through Vantry's canyon. Add it as a child of the Vantry Place, then call run_to(seconds)
## each frame with the shared world clock, so every player sees them in the same spot. They are only for show.

const FILE := "res://assets/places/vantry_traffic.json"

var data: Dictionary = {}
var _paths: Array[PackedVector3Array] = []


func _ready() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	for path: Array in data.paths:
		var out := PackedVector3Array()
		for at: Array in path:
			out.append(Place._v(at))
		_paths.append(out)


func run_to(seconds: float) -> void:
	for c: Dictionary in data.craft:
		var node := get_parent().get_node_or_null(NodePath(c.node)) as Node3D
		if node:
			# The model is stored where the craft is at clock 0.
			var home := Transform3D(Basis(Vector3.UP, deg_to_rad(c.yaw)), Place._v(c.at))
			node.transform = at(_paths[int(c.path)], c.offset + seconds / c.lap) * home.affine_inverse()


## Where something is `u` of the way round a closed path, its nose (+X) the way it is going. It passes each corner of the
## path in a curve from the middle of one side to the middle of the next: a heading turned on its own, while the craft
## still ran straight to the corner, flew it 80 degrees sideways. canyon.py only uses its own sum to place the models.
static func at(path: PackedVector3Array, u: float) -> Transform3D:
	var n := path.size() - 1
	var x := fposmod(u, 1.0) * n
	var i := int(x) % n
	var f := x - floorf(x)
	var s := f + 0.5 if f < 0.5 else f - 0.5
	var corner := i if f < 0.5 else (i + 1) % n
	var v := path[corner]
	var before := path[(corner - 1 + n) % n]
	var after := path[(corner + 1) % n]
	var from := (before + v) * 0.5
	var to := (v + after) * 0.5
	var way := (v - before).lerp(after - v, s)
	return Transform3D(Basis(Vector3.UP, atan2(-way.z, way.x)), from.lerp(v, s).lerp(v.lerp(to, s), s))

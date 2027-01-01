class_name LookRooms
extends Node3D
## The air in the rooms and streets of one place. `Look` adds one to each.

## A room longer than this from corner to corner has the full thickness of air.
const LONG := 60.0

## Air at the camera: how much a metre hides, 0 when it is not in any. For plain fog, its glow.
var air_here := 0.0
var air_tint := Color.BLACK
## The camera is in a closed room, so bounce light can settle.
var in_room := false
## How dim that room was made, 0 to 1. Eyes open up in the darkest few: dens, cellars and cells with nearly black walls.
var dim_here := 0.0
var place: Place

var _air: Array[Dictionary] = []  # box, thick, tint, room
var _fog: Array[FogVolume] = []
var _points := PackedVector3Array()  # where people go
var _all := AABB()  # round all of those


func fit(where: Place) -> void:
	place = where
	for p: Dictionary in place.points():
		var at := Place._v(p.at)
		_all = _all.expand(at) if not _points.is_empty() else AABB(at, Vector3.ZERO)
		_points.append(at)
	for p: Dictionary in place.data.probes:
		var size := Place._v(p.size)
		var box := AABB(Place._v(p.at) - size * 0.5, size)
		# Thickness follows length, so a flat is not misty and a hangar is not clear.
		var thick: float = (Look.ROOM_AIR if p.interior else Look.STREET_AIR) * clampf(size.length() / LONG, 0.15, 1.0)
		_air.append({"box": box, "thick": thick, "tint": Color(p.ambient as String) * float(p.energy), "room": p.interior,
			"dim": dimness(Color(p.ambient as String), p.energy) if p.interior else 0.0})
		var skin := FogMaterial.new()
		skin.density = thick
		skin.albedo = Look.AIR_COLOR
		skin.edge_fade = 0.02
		var f := FogVolume.new()
		f.shape = RenderingServer.FOG_VOLUME_SHAPE_BOX
		f.size = size
		f.position = box.get_center()
		f.material = skin
		add_child(f)
		_fog.append(f)


static func dimness(color: Color, energy: float) -> float:
	return 1.0 - smoothstep(0.04, 0.1, color.srgb_to_linear().get_luminance() * energy)


func show_air(on: bool) -> void:
	for f in _fog:
		f.visible = on


## Metres to the nearest spot where people go, or INF from further than `far`.
func near_people(eye: Vector3, far: float) -> float:
	var at := global_transform.affine_inverse() * eye
	if _points.is_empty() or not is_visible_in_tree() or not _all.grow(far).has_point(at):
		return INF
	var best := INF
	for p in _points:
		best = minf(best, at.distance_squared_to(p))
	return sqrt(best)


func look_from(eye: Vector3) -> void:
	var at := global_transform.affine_inverse() * eye
	air_here = 0.0
	in_room = false
	dim_here = 0.0
	if not is_visible_in_tree():  # places far away are hidden
		return
	for a in _air:
		if (a.box as AABB).has_point(at):
			air_here = a.thick
			air_tint = a.tint
			in_room = a.room
			dim_here = a.dim
			break

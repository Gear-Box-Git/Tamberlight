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
var place: Place

var _air: Array[Dictionary] = []  # box, thick, tint, room
var _fog: Array[FogVolume] = []


func fit(where: Place) -> void:
	place = where
	for p: Dictionary in place.data.probes:
		var size := Place._v(p.size)
		var box := AABB(Place._v(p.at) - size * 0.5, size)
		# Thickness follows length, so a flat is not misty and a hangar is not clear.
		var thick: float = (Look.ROOM_AIR if p.interior else Look.STREET_AIR) * clampf(size.length() / LONG, 0.15, 1.0)
		_air.append({"box": box, "thick": thick, "tint": Color(p.ambient as String) * float(p.energy), "room": p.interior})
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


func show_air(on: bool) -> void:
	for f in _fog:
		f.visible = on


func look_from(eye: Vector3) -> void:
	var at := global_transform.affine_inverse() * eye
	air_here = 0.0
	in_room = false
	if not is_visible_in_tree():  # places far away are hidden
		return
	for a in _air:
		if (a.box as AABB).has_point(at):
			air_here = a.thick
			air_tint = a.tint
			in_room = a.room
			break

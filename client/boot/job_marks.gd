class_name JobMarks
extends Node3D
## The next points of a job: lit rings to fly through, and a small ring over each thing to
## work on or look over, with its steam or sparks. The server decides when one is reached.

const NEXT := Color(0.45, 1.0, 0.7)
const LATER := Color(0.5, 0.62, 0.7)
## Size of the ring over something to scan or look over, metres.
const SMALL := 0.22
const HOVER := 6.0

var _rings: Array[MeshInstance3D] = []
var _looks: Dictionary[String, Array] = {"Steam": [], "Sparks": []}


## `marks` as `Game.local_state()` gives them.
func show_marks(marks: Array) -> void:
	while _rings.size() < marks.size():
		_rings.append(_ring())
	for i in _rings.size():
		_rings[i].visible = i < marks.size()
	for i in marks.size():
		var m: Dictionary = marks[i]
		var ring := _rings[i]
		var size: float = m["radius"] if m["ship"] else m.get("size", SMALL if m["tool"] != null else HOVER)
		var way: Vector3 = m["way"] if m["ship"] or m.has("size") else Vector3.UP
		ring.global_transform = Transform3D(_facing(way).scaled(Vector3.ONE * size), m["position"])
		var paint: StandardMaterial3D = ring.material_override
		paint.albedo_color = NEXT if m["next"] else LATER
		paint.emission = paint.albedo_color
		paint.emission_energy_multiplier = 0.9 if m["next"] else 0.4

	for look in _looks:
		_show_look(look, marks.filter(func(m: Dictionary) -> bool: return m["look"] == look))


func _show_look(look: String, at: Array) -> void:
	var have := _looks[look]
	while have.size() < at.size():
		have.append(PlaceVfx.steam_vent() if look == "Steam" else PlaceVfx.welding_sparks())
		add_child(have[-1])
	for i in have.size():
		have[i].visible = i < at.size()
		if i < at.size():
			have[i].global_position = at[i]["position"]


## A torus lies flat: turns its axis to point along `way`.
static func _facing(way: Vector3) -> Basis:
	return Basis(Quaternion(Vector3.UP, way.normalized())) if way.normalized().y > -0.999 else Basis(Vector3.RIGHT, PI)


func _ring() -> MeshInstance3D:
	var torus := TorusMesh.new()
	torus.inner_radius = 1.0
	torus.outer_radius = 1.05
	torus.rings = 48
	torus.ring_segments = 8
	var paint := StandardMaterial3D.new()
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	paint.emission_enabled = true
	var it := MeshInstance3D.new()
	it.mesh = torus
	it.material_override = paint
	it.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(it)
	return it

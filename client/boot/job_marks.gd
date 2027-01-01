class_name JobMarks
extends Node3D
## The next points of a job: lit rings to fly through, and a small ring over each thing to
## work on or look over, with its steam or sparks. The server decides when one is reached.

const NEXT := Color(0.45, 1.0, 0.7)
const LATER := Color(0.5, 0.62, 0.7)
## Size of the ring over something to scan or look over, metres.
const SMALL := 0.22
const HOVER := 6.0
const BODIES := ["body_m", "body_f", "body_m2", "body_f2"]

var _rings: Array[MeshInstance3D] = []
var _looks: Dictionary[String, Dictionary] = {"Steam": {}, "Sparks": {}, "Person": {}, "Hurt": {}}


## `marks` as `Game.local_state()` gives them.
func show_marks(marks: Array) -> void:
	while _rings.size() < marks.size():
		_rings.append(_ring())
	for i in _rings.size():
		_rings[i].visible = i < marks.size() and marks[i]["ring"]
	for i in marks.size():
		var m: Dictionary = marks[i]
		var ring := _rings[i]
		var size: float = m["radius"] if m["ship"] else m.get("size", HOVER if m["hold"] else SMALL)
		var up: Vector3 = m["up"]
		var way: Vector3 = m["way"] if m["ship"] else up
		ring.global_transform = Transform3D(_facing(way).scaled(Vector3.ONE * size), m["position"] + up * float(m["over"]))
		var paint: StandardMaterial3D = ring.material_override
		paint.albedo_color = NEXT if m["next"] else LATER
		paint.emission = paint.albedo_color
		paint.emission_energy_multiplier = 0.9 if m["next"] else 0.4

	for look in _looks:
		_show_look(look, marks.filter(func(m: Dictionary) -> bool: return m["look"] == look))


## Keyed by `who`, so that nobody changes faces when the one before them is done.
func _show_look(look: String, at: Array) -> void:
	var have := _looks[look]
	for who: int in have:
		have[who].visible = false
	for m: Dictionary in at:
		var who: int = m["who"]
		if not have.has(who):
			have[who] = _make(look, who)
			if have[who].get_parent() == null:
				add_child(have[who])
		have[who].visible = true
		# Upright, whichever way the town's floor is turned.
		have[who].global_transform = Transform3D(_facing(m["up"]), m["position"])


func _make(look: String, number: int) -> Node3D:
	match look:
		"Steam":
			return PlaceVfx.steam_vent()
		"Sparks":
			return PlaceVfx.welding_sparks()
	# The rig walks in its parent's space, so a floor of its own keeps it still and upright.
	var floor_node := Node3D.new()
	var rig := PersonRig.new()
	add_child(floor_node)
	floor_node.add_child(rig)
	var body: String = BODIES[number % BODIES.size()]
	rig.set_look("res://assets/character/%s.glb" % body, "res://assets/character/work_%s.glb" % body, false)
	PersonFace.wear(rig, body, number)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		if delta.y >= 0.0 or from.y < 0.0 or from.y + delta.y > 0.0:
			return {}
		return {"position": from + delta * (-from.y / delta.y), "normal": Vector3.UP})
	rig.set_motion(Vector3.ZERO, Basis(Vector3.UP, number * 1.9), Vector3.ZERO, 0, 0.0, -0.05)
	rig.set_manner(number, Manners.Doing.WAIT)
	rig.set_down(2 if look == "Hurt" else 0)
	return floor_node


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

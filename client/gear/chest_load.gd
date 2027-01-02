## What hangs in the loops of a chest plate: a pouch in each filled loop, with a magazine, a grenade or a dressing
## in it. The loops are a fixed grid of two rows, and fill along the upper one first. How far out each sits is
## measured off the plate itself, once for each chest, so nothing sinks into one and nothing hangs in the air.
class_name ChestLoad
extends RefCounted

## Loops on each weight of chest, as data/gear/armour.ron has them.
const PLACES := {"light": 8, "medium": 12, "heavy": 16, "powered": 16}
## The grid on the chest part, metres from the middle of its bone: how wide, and the middle of each row. The
## number painted on a plate is above the upper row.
const WIDE := 0.34
const ROWS: Array[float] = [0.052, -0.028]
## Tallest and deepest that anything may be, so that it stays flat on the chest, under the arms and the gun.
const TALL := 0.074
const DEEP := 0.046
const CLOTH := {"ostrell": "ostrell_dark", "harrow": "canvas_tan", "dray": "canvas_olive", "reefwright": "reef_dark", "calloway": "leather_dark"}

static var _mounts := {}


## The front of the plate behind each loop, as a Z in the chest part's own space, in the order that loops fill.
static func mounts(maker: String, weight: String) -> Array[Vector3]:
	var key := maker + "_" + weight
	if _mounts.has(key):
		return _mounts[key]
	var across: int = PLACES[weight] / ROWS.size()
	var cell: float = WIDE / across
	var front: Array[float] = []
	front.resize(PLACES[weight])
	front.fill(INF)
	var piece := (load(ArmourModel.FILE % [maker, weight, "chest"]) as PackedScene).instantiate() as Node3D
	var chest := piece.find_child("chest", true, false) as Node3D
	for part: Node3D in [chest, piece.find_child("spine", true, false)]:
		if part == null:
			continue
		for mesh: MeshInstance3D in _meshes(part):
			var to := Transform3D(Basis(), part.position - chest.position) * _within(mesh, part)
			var faces := mesh.mesh.get_faces()
			for i in range(0, faces.size(), 3):
				var a := to * faces[i]
				var b := to * faces[i + 1]
				var c := to * faces[i + 2]
				var low := a.min(b).min(c)
				var high := a.max(b).max(c)
				for n in front.size():
					var at := _spot(n, across)
					if low.x < at.x + cell * 0.45 and high.x > at.x - cell * 0.45 and low.y < at.y + TALL * 0.5 and high.y > at.y - TALL * 0.5:
						front[n] = minf(front[n], low.z)
	piece.free()
	var out: Array[Vector3] = []
	for n in front.size():
		var at := _spot(n, across)
		# A loop that hangs past the edge of a small plate lies as far out as the others in its row.
		var z := front[n]
		if z == INF:
			for m in front.size():
				if m / across == n / across and front[m] != INF:
					z = minf(z, front[m])
		out.append(Vector3(at.x, at.y, z if z != INF else -0.2))
	_mounts[key] = out
	return out


## Where loop `n` is, from the wearer's right to their left as someone facing them reads it, upper row first.
static func _spot(n: int, across: int) -> Vector3:
	var cell: float = WIDE / across
	return Vector3(-WIDE / 2.0 + cell * (n % across + 0.5), ROWS[n / across], 0.0)


## A node holding what `loops` names, to be added to the chest part of the worn plate.
static func make(maker: String, weight: String, loops: Array, paint: Array[Color] = []) -> Node3D:
	var out := Node3D.new()
	out.name = "chest_load"
	var places := mounts(maker, weight)
	var cell: float = WIDE / (PLACES[weight] / ROWS.size())
	var cloth := GearLook.surface(CLOTH.get(maker, "canvas_olive"), paint, 0.3, 0.05)
	for n in mini(loops.size(), places.size()):
		var at := places[n]
		var what := str(loops[n])
		var loop := Node3D.new()
		loop.name = "loop%d_%s" % [n, what.replace(":", "_")]
		loop.position = at
		out.add_child(loop)
		var wide: float = cell * 0.88
		if what == "dressing":
			_box(loop, Vector3(wide, TALL * 0.8, 0.028), Vector3(0, -0.004, -0.014), GearLook.surface("canvas_ivory", [], 0.2, 0.05))
			_box(loop, Vector3(wide * 1.04, 0.012, 0.03), Vector3(0, 0.004, -0.015), GearLook.surface("warn_red", [], 0.2, 0.05))
			continue
		var thing := _thing(what)
		if thing == null:
			continue
		var size: AABB = thing.get_meta("box")
		var grenade := not what.begins_with("mag:")
		var scale := minf(1.0, minf(TALL / size.size.y, minf(wide / size.size.x, DEEP / size.size.z)))
		thing.scale = Vector3.ONE * scale
		var deep := size.size.z * scale
		var high := size.size.y * scale
		# Standing on the bottom of the pouch, its back on the plate.
		var middle := size.get_center() * scale
		thing.position = Vector3(-middle.x, -TALL / 2.0 + high / 2.0 - middle.y, -deep / 2.0 - 0.003 - middle.z)
		loop.add_child(thing)
		var pouch := TALL * (0.4 if grenade else 0.62)
		_box(loop, Vector3(minf(wide, size.size.x * scale + 0.01), pouch, deep + 0.008), Vector3(0, -TALL / 2.0 + pouch / 2.0 - 0.003, -deep / 2.0 - 0.003), cloth)
	return out


## A magazine of this gun, or a thrown thing, dressed, upright and narrow way forward. Its box is in meta `box`.
static func _thing(what: String) -> Node3D:
	var holder := Node3D.new()
	var model: Node3D
	if what.begins_with("mag:"):
		var path := "res://assets/gear/guns/%s.glb" % what.substr(4)
		if not ResourceLoader.exists(path):
			return null
		var gun := (load(path) as PackedScene).instantiate() as Node3D
		var mag := gun.find_child("mag", true, false) as Node3D
		if mag == null:
			gun.free()
			return null
		model = mag.duplicate() as Node3D
		model.transform = Transform3D.IDENTITY
		gun.free()
	else:
		var path := "res://assets/gear/thrown/%s.glb" % what
		if not ResourceLoader.exists(path):
			return null
		model = (load(path) as PackedScene).instantiate() as Node3D
	GearLook.dress(model, [], 0.25, 0.05)
	holder.add_child(model)
	var box := _box_of(holder)
	# The longest side stands up.
	if box.size.z > box.size.y and box.size.z >= box.size.x:
		model.transform = Transform3D(Basis(Vector3.RIGHT, PI / 2.0)) * model.transform
	elif box.size.x > box.size.y:
		model.transform = Transform3D(Basis(Vector3.BACK, PI / 2.0)) * model.transform
	box = _box_of(holder)
	# And the broad side of a magazine lies against the plate.
	if box.size.z > box.size.x:
		model.transform = Transform3D(Basis(Vector3.UP, PI / 2.0)) * model.transform
		box = _box_of(holder)
	holder.set_meta("box", box)
	return holder


static func _box_of(holder: Node3D) -> AABB:
	var out := AABB()
	var first := true
	for mesh: MeshInstance3D in _meshes(holder):
		var box := _within(mesh, holder) * mesh.get_aabb()
		out = box if first else out.merge(box)
		first = false
	return out


static func _meshes(of: Node3D) -> Array:
	var out := of.find_children("*", "MeshInstance3D", true, false)
	if of is MeshInstance3D:
		out.append(of)
	return out


## Where a node is in the space of one of its parents.
static func _within(node: Node3D, parent: Node3D) -> Transform3D:
	var t := Transform3D.IDENTITY
	var n := node
	while n != parent:
		t = n.transform * t
		n = n.get_parent() as Node3D
	return t


static func _box(into: Node3D, size: Vector3, at: Vector3, material: Material) -> void:
	var m := MeshInstance3D.new()
	var shape := BoxMesh.new()
	shape.size = size
	m.mesh = shape
	m.material_override = material
	m.position = at
	into.add_child(m)

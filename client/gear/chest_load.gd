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
const CLOTH := {"ostrell": "canvas_olive", "harrow": "canvas_tan", "dray": "canvas_olive", "reefwright": "reef_dark", "calloway": "leather_dark"}

## And the webbing that is sewn on it.
const WEB := {"ostrell": "skin_cloth", "harrow": "leather_dark", "dray": "dray_olive", "reefwright": "reef_copper", "calloway": "leather"}
const POUCHES := "res://assets/gear/pouches/pouch_%s.glb"
## Width, height and depth that they are made at (art/gear/pouches.py).
const POUCH := Vector3(0.060, 0.050, 0.030)
## Metres from which plain blocks will do.
const PLAIN := 14.0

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


## A node holding what `loops` names, to be added to the chest part of the worn plate. It has one child for each
## filled loop, which only marks the place: what hangs there is drawn all in one, a surface for each material.
static func make(maker: String, weight: String, loops: Array, paint: Array[Color] = []) -> Node3D:
	var out := Node3D.new()
	out.name = "chest_load"
	var places := mounts(maker, weight)
	var cell: float = WIDE / (PLACES[weight] / ROWS.size())
	var cloth := {"canvas_olive": CLOTH.get(maker, "canvas_olive"), "dray_olive": WEB.get(maker, "dray_olive")}
	var near := {}
	var far := {}
	for n in mini(loops.size(), places.size()):
		var what := str(loops[n])
		var loop := Node3D.new()
		loop.name = "loop%d_%s" % [n, what.replace(":", "_")]
		loop.position = places[n]
		out.add_child(loop)
		# Nobody fills eight pouches alike.
		var at := Transform3D(Basis(Vector3.BACK, 0.035 * sin(n * 2.4)), places[n])
		var wide: float = cell * 0.90
		if what == "dressing":
			var size := Vector3(minf(wide, 0.062), TALL * 0.84, 0.030)
			_hang(near, "dressing", at * Transform3D(Basis.from_scale(size / POUCH), Vector3(0, -0.003, 0)), {}, paint)
			_block(far, size, at * Vector3(0, -0.003, -size.z / 2.0), GearLook.surface("canvas_ivory", paint, 0.3, 0.05))
			continue
		var thing := _thing(what)
		if thing == null:
			continue
		var size: AABB = thing.get_meta("box")
		var grenade := not what.begins_with("mag:")
		var scale := Vector3.ONE * minf(1.0, minf((wide - 0.006) / size.size.x, (DEEP - 0.006) / size.size.z))
		if grenade:
			scale = Vector3.ONE * minf(scale.x, TALL / size.size.y)
		else:
			# A long magazine goes deep into its pouch. Only its end shows, so what is out of sight is made shorter.
			scale.y = minf(scale.y, TALL / size.size.y)
		var fit := size.size * scale
		# Standing on the bottom of the pouch, its back on the plate.
		var middle := size.get_center() * scale
		var stands := Transform3D(Basis.from_scale(scale), Vector3(-middle.x, -TALL / 2.0 + fit.y / 2.0 - middle.y, -fit.z / 2.0 - 0.003 - middle.z))
		_add(near, thing, at * stands)
		var pouch := Vector3(fit.x + 0.006, TALL * (0.46 if grenade else 0.64), fit.z + 0.006)
		var low := -TALL / 2.0 + pouch.y / 2.0 - 0.003
		_hang(near, "grenade" if grenade else "magazine", at * Transform3D(Basis.from_scale(pouch / POUCH), Vector3(0, low, 0)), cloth, paint)
		if grenade:
			_hang(near, "strap", at * Transform3D(Basis.from_scale(Vector3(minf(pouch.x / POUCH.x, 1.0), 1.0, pouch.z / POUCH.z)), Vector3(0, -TALL / 2.0 + fit.y, 0)), cloth, paint)
		_block(far, pouch, at * Vector3(0, low, -pouch.z / 2.0), GearLook.surface(cloth["canvas_olive"], paint, 0.3, 0.05))
		_block(far, fit, at * Vector3(0, -TALL / 2.0 + fit.y / 2.0, -fit.z / 2.0 - 0.003), _main_look(thing))
		thing.free()
	for of: Array in [[near, 0.0, PLAIN], [far, PLAIN, 0.0]]:
		if of[0].is_empty():
			continue
		var mesh := MeshInstance3D.new()
		mesh.name = "near" if of[0] == near else "far"
		mesh.mesh = _joined(of[0])
		mesh.visibility_range_begin = of[1]
		mesh.visibility_range_end = of[2]
		out.add_child(mesh)
	return out


## Adds a pouch from art/gear/pouches.py, in the cloth of this maker.
static func _hang(into: Dictionary, name: String, at: Transform3D, cloth: Dictionary, paint: Array[Color]) -> void:
	var pouch := (load(POUCHES % name) as PackedScene).instantiate() as Node3D
	GearLook.dress(pouch, paint, 0.3, 0.05)
	for mesh: MeshInstance3D in _meshes(pouch):
		for i in mesh.mesh.get_surface_count():
			var look := mesh.mesh.surface_get_material(i).resource_name
			if cloth.has(look):
				mesh.set_surface_override_material(i, GearLook.surface(cloth[look], paint, 0.3, 0.05))
	_add(into, pouch, at)
	pouch.free()


## Adds every surface of a dressed model to those of the same material.
static func _add(into: Dictionary, model: Node3D, at: Transform3D) -> void:
	for mesh: MeshInstance3D in _meshes(model):
		for i in mesh.mesh.get_surface_count():
			(into.get_or_add(mesh.get_active_material(i), []) as Array).append([mesh.mesh, i, at * _within(mesh, model)])


static func _block(into: Dictionary, size: Vector3, at: Vector3, material: Material) -> void:
	var shape := BoxMesh.new()
	shape.size = size
	(into.get_or_add(material, []) as Array).append([shape, 0, Transform3D(Basis.IDENTITY, at)])


static func _joined(parts: Dictionary) -> ArrayMesh:
	var out := ArrayMesh.new()
	for material: Material in parts:
		var tool := SurfaceTool.new()
		tool.begin(Mesh.PRIMITIVE_TRIANGLES)
		for part: Array in parts[material]:
			var mesh: Mesh = part[0]
			if mesh is BoxMesh: # which has no colours, and the shader takes that for worn through
				var plain := mesh.surface_get_arrays(0)
				var colours := PackedColorArray()
				colours.resize((plain[Mesh.ARRAY_VERTEX] as PackedVector3Array).size())
				colours.fill(Color(0.0, 0.8, 0.5))
				plain[Mesh.ARRAY_COLOR] = colours
				plain[Mesh.ARRAY_TEX_UV] = null
				plain[Mesh.ARRAY_TANGENT] = null
				mesh = ArrayMesh.new()
				(mesh as ArrayMesh).add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, plain)
			tool.append_from(mesh, part[1], part[2])
		tool.commit(out)
		out.surface_set_material(out.get_surface_count() - 1, material)
	return out


## What most of a model is made of, for drawing it as a block far away.
static func _main_look(model: Node3D) -> Material:
	var most := 0
	var out: Material
	for mesh: MeshInstance3D in _meshes(model):
		for i in mesh.mesh.get_surface_count():
			var n: int = (mesh.mesh as ArrayMesh).surface_get_array_len(i)
			if n > most:
				most = n
				out = mesh.get_active_material(i)
	return out


## A magazine of this gun, or a thrown thing, dressed, upright and broad side on. Its box is in meta `box`.
static func _thing(what: String) -> Node3D:
	var holder := Node3D.new()
	var model: Node3D
	if what.begins_with("mag:"):
		var path := "res://assets/gear/guns/%s.glb" % what.substr(4)
		if not ResourceLoader.exists(path):
			holder.free()
			return null
		var gun := (load(path) as PackedScene).instantiate() as Node3D
		var mag := gun.find_child("mag", true, false) as Node3D
		if mag == null:
			gun.free()
			holder.free()
			return null
		model = mag.duplicate() as Node3D
		# Carried with the cartridges down, so the floor plate is what shows.
		model.transform = Transform3D(Basis(Vector3.BACK, PI), Vector3.ZERO)
		gun.free()
	else:
		var path := "res://assets/gear/thrown/%s.glb" % what
		if not ResourceLoader.exists(path):
			holder.free()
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


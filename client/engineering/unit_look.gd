## Dresses the service hatch and the eight units that slide into it. The models hold only material names (art/units/build.py).
## Everything is at its nominal size, a frame 0.60 m wide: scale the hatch, with its unit as a child, by `wide / 0.6`.
class_name UnitLook

const FILES := "res://assets/units/%s.glb"
## PartKind, as Rust writes it: [file, its colour].
const KINDS := {
	"Reactor": ["unit_reactor", "c79a2b"], "Cooler": ["unit_cooler", "2f6f9b"], "Shield": ["unit_shield", "5b5f9c"], "LongDrive": ["unit_long_drive", "7d4478"],
	"AirPlant": ["unit_air_plant", "4c8258"], "Scanner": ["unit_scanner", "2b837f"], "Engines": ["unit_engines", "a23a2a"], "Tanks": ["unit_tanks", "bd6b2c"],
}
## Maker: the looks of its main paint, second paint and trim, the colour of its plate, then how worn and how dirty its work comes.
const MAKERS := {
	"Harrow": ["harrow_yellow", "harrow_grey", "dark_steel", "c9c6bd", 0.55, 0.14],
	"Ostrell": ["ostrell_grey", "ostrell_dark", "volt_yellow", "a9abac", 0.35, 0.05],
	"Reefwright": ["reef_bone", "reef_dark", "reef_copper", "b98a63", 0.20, 0.05],
	"Dray": ["dray_white", "dray_green", "dray_orange", "e9e4d8", 0.30, 0.05],
	"Calloway": ["cal_ivory", "cal_black", "copper", "c8a466", 0.05, 0.0],
	"Halloran": ["volt_black", "volt_alloy", "volt_red", "e6e4df", 0.20, 0.03],
	"Patchwork": ["patch_orange", "patch_green", "patch_cream", "d7cdba", 0.75, 0.22],
}
## A hatch nobody put a name to: plain grey, at home on any ship.
const PLAIN := ["ostrell_grey", "ostrell_dark", "dray_orange", "b9bbba", 0.35, 0.06]
const PLAIN_PAINT := "8b9091"
## Material name in the model: [gear look, colour, paint slot of that look]. Names not listed are gear looks themselves.
const OTHER := {
	"ceramic": ["cal_ivory", "ddd8ca", 1], "insulator": ["ostrell_dark", "1b1d1e", 2], "fin": ["milled", "", 0], "lead": ["harrow_grey", "63676a", 2],
	"core_glass": ["visor_blue", "", 0], "pipe_cold": ["harrow_yellow", "2f5f86", 1], "pipe_hot": ["harrow_yellow", "96382a", 1],
	"pipe_fuel": ["harrow_yellow", "a8782c", 1], "pipe_oxide": ["harrow_yellow", "58808a", 1], "capacitor": ["harrow_yellow", "2a3035", 1],
	"pleat": ["canvas_ivory", "b9ae94", 2], "hose": ["rubber", "", 0], "board": ["dray_green", "1d4a30", 2], "chip": ["ink", "", 0],
	"valve_red": ["warn_red", "", 0], "warn_yellow": ["dray_white", "d2a62a", 1], "grip": ["rubber", "", 0], "patch_plate": ["steel", "", 0], "fuse_cap": ["brass", "", 0],
}
const LAMPS := {"good": "7ccb92", "attention": "f19f5c", "danger": "e1785b"}
const LABELS := "res://assets/units/labels.png"
const LABEL_KINDS := ["Reactor", "Cooler", "Shield", "LongDrive", "AirPlant", "Scanner", "Engines", "Tanks"]
const LABEL_MAKERS := ["Harrow", "Ostrell", "Reefwright", "Dray", "Calloway", "Halloran", "Patchwork"]
const SMOKE := preload("res://engineering/smoke.gdshader")
const HOLLOW := preload("res://engineering/hollow.gdshader")

## How far the cover swings, in degrees.
const OPEN := 110.0
## How much of a unit lies behind the opening when it is home, and so how far it slides to come clear.
const DEEP := 0.375
## How round the edges of a housing are, and from the middle of a bar to the middle of the palm.
const ROUND := 0.016
const PALM := 0.02
## What lies this far behind a unit's front is never seen while it is home.
const CUT := 0.03
const SOOT := Color("0d0c0b")

static var _cache := {}


## The frame with its cover shut, eight good fuses and the lamp off. Without a maker it is plain grey.
static func hatch(maker := "") -> Node3D:
	var made := (load(FILES % "hatch") as PackedScene).instantiate() as Node3D
	made.set_meta(&"maker", maker)
	_dress(made, maker, "", 0)
	if MAKERS.has(maker):
		_plate(made, "plate_maker", 0.026, _maker_cell(maker), MAKERS[maker][3])
	_plate(made, "plate", 0.036, Rect2(512, 7 * 96, 512, 96), "d8d5cb")
	set_lamp(made, "off")
	return made


## One unit, new. Its origin is the middle of its front, so that it stands on y = -0.17 and goes back to z = -0.37.
static func unit(kind: String, maker: String, size: int) -> Node3D:
	if not KINDS.has(kind):
		push_error("unit: no kind called '%s'" % kind)
		kind = "Tanks"
	var made := (load(FILES % KINDS[kind][0]) as PackedScene).instantiate() as Node3D
	made.set_meta(&"kind", kind)
	made.set_meta(&"maker", maker)
	_plate(made, "plate_kind", 0.0265, Rect2(0, LABEL_KINDS.find(kind) * 96, 512, 96), "d8d5cb")
	_plate(made, "plate_size", 0.0265, Rect2(clampi(size, 0, 4) * 204, 8 * 96, 204, 96), "d8d5cb")
	if MAKERS.has(maker):
		_plate(made, "plate_maker", 0.0255, _maker_cell(maker), MAKERS[maker][3])
	set_state(made, 1.0, false)
	return made


## Health from 0 to 1. Below 0.6 it is smudged, below 0.35 sooty, and wrecked it is burnt black. A patched unit wears a riveted plate.
static func set_state(made: Node3D, health: float, patched: bool) -> void:
	var soot := 0 if health >= 0.6 else (1 if health >= 0.35 else (2 if health > 0.0 else 3))
	if made.get_meta(&"soot", -1) != soot:
		made.set_meta(&"soot", soot)
		_dress(made, made.get_meta(&"maker", ""), made.get_meta(&"kind", ""), soot)
	(made.find_child("patch", true, false) as Node3D).visible = patched


## Fuse 1 is at the top, 8 at the bottom.
static func set_fuse(made: Node3D, i: int, good: bool) -> void:
	var fuse := made.find_child("fuse_%d" % i, true, false) as MeshInstance3D
	if fuse == null:
		push_error("hatch: no fuse %d" % i)
		return
	for s in fuse.mesh.get_surface_count():
		var what := fuse.mesh.surface_get_material(s).resource_name
		if what != "fuse_cap":
			fuse.set_surface_override_material(s, _fuse(what, good))


## "good", "attention", "danger" or "off".
static func set_lamp(made: Node3D, state: String) -> void:
	var key := ["lamp", state]
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		m.roughness = 0.25
		m.albedo_color = Color("343a38")
		if LAMPS.has(state):
			m.albedo_color = Color(LAMPS[state] as String)
			m.emission_enabled = true
			m.emission = m.albedo_color
			m.emission_energy_multiplier = 0.7
		_cache[key] = m
	(made.find_child("lamp", true, false) as MeshInstance3D).set_surface_override_material(0, _cache[key])


## 0 shut to 1 wide open.
static func set_open(made: Node3D, amount: float) -> void:
	(made.find_child("cover", true, false) as Node3D).rotation_degrees.y = -OPEN * clampf(amount, 0.0, 1.0)


## Put a unit, which must be a child of the hatch, `out` metres out of its place, before scale. Without a unit the bay is empty.
static func slide(made: Node3D, held: Node3D, out := 0.0) -> void:
	if held:
		held.position = seat(made) + Vector3(0, 0, out)
	(made.find_child("mouth", true, false) as MeshInstance3D).set_instance_shader_parameter(&"filled", maxf(DEEP - out, 0.0) if held else 0.0)


## Leaves out what of a unit lies behind the opening, or brings it back. Home, nothing of that is to be seen from the front, but
## many walls are thinner than a unit is deep, and it would come out on the other side. Cut meshes are shared like whole ones.
static func tuck(unit: Node3D, home: bool) -> void:
	if unit.get_meta(&"tucked", false) == home:
		return
	unit.set_meta(&"tucked", home)
	for m: MeshInstance3D in unit.find_children("*", "MeshInstance3D", true, false):
		if m.has_meta(&"whole"):
			m.mesh = _front(m.get_meta(&"whole")) if home else m.get_meta(&"whole")
		elif m.mesh.get_aabb().position.z < -CUT:
			m.set_meta(&"whole", m.mesh)
			m.mesh = _front(m.mesh)


static func _front(whole: Mesh) -> ArrayMesh:
	var key := ["front", whole]
	if not _cache.has(key):
		var cut := ArrayMesh.new()
		for s in whole.get_surface_count():
			var part := whole.surface_get_arrays(s)
			var at: PackedVector3Array = part[Mesh.ARRAY_VERTEX]
			var all: PackedInt32Array = part[Mesh.ARRAY_INDEX]
			var some: PackedInt32Array = []
			for t in range(0, all.size(), 3):
				if maxf(at[all[t]].z, maxf(at[all[t + 1]].z, at[all[t + 2]].z)) > -CUT:
					some.append_array(all.slice(t, t + 3))
			for v in at.size(): # long sides end there too
				at[v].z = maxf(at[v].z, -CUT)
			part[Mesh.ARRAY_VERTEX] = at
			part[Mesh.ARRAY_INDEX] = some if some.size() > 0 else PackedInt32Array([0, 0, 0]) # every look keeps its number
			cut.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, part)
			cut.surface_set_material(s, whole.surface_get_material(s))
		_cache[key] = cut
	return _cache[key]


## Where a unit's origin sits when it is home.
static func seat(made: Node3D) -> Vector3:
	var mark := made.find_child("seat", true, false) as Node3D
	var at := mark.position
	var up := mark.get_parent() as Node3D
	while up != made:
		at = up.transform * at
		up = up.get_parent() as Node3D
	return at


## The cabinet that a hatch sits on where its fitting has no flat side, in metres: put it on the hatch's place without its scale.
## With `foot` it stands on a leg of that length too.
static func housing(maker: String, wide: float, tall: float, deep: float, foot := 0.0) -> Node3D:
	var made := Node3D.new()
	made.name = "housing"
	var add := func(shape: Vector3, at: Transform3D, paint: String) -> void:
		var m := MeshInstance3D.new()
		m.mesh = _block(shape)
		m.transform = at
		m.material_override = _material(paint, maker, "", 0)
		made.add_child(m)
	# A little in from the frame, so that the frame is seen to lie on it.
	add.call(Vector3(wide - 0.024, tall - 0.024, deep), Transform3D(), "paint_main")
	if deep > 0.12: # the flange it is bolted on by
		add.call(Vector3(wide - 0.004, tall - 0.004, 0.018), Transform3D(Basis(), Vector3(0, 0, 0.018 - deep)), "paint_second")
	if foot > 0.0:
		var down := Basis(Vector3.RIGHT, -PI / 2) # a block grows along -Z, and this turns that to -Y
		var post := Vector3(wide * 0.52, deep * 0.62, foot + 0.012)
		add.call(post, Transform3D(down, Vector3(0, 0.012 - tall / 2, -deep / 2)), "paint_second")
		add.call(Vector3(wide * 0.70, deep * 0.86, 0.016), Transform3D(down, Vector3(0, -tall / 2 - foot + 0.016, -deep / 2)), "dark_steel")
	return made


## Where a hand takes hold of a unit's upright bar, in the space the unit stands in, which for a carried one is its carrier's: -Z along the fingers, -Y out of the palm, as
## PersonRig.set_hands wants it. `side` is "left" or "right".
static func hand(made: Node3D, side: String) -> Transform3D:
	var at := (made.find_child("hand_" + side, true, false) as Node3D).position
	var palm := Vector3.RIGHT * -signf(at.x)
	var way := made.basis.orthonormalized()
	return Transform3D(way * Basis(-palm.cross(Vector3.BACK), -palm, Vector3.BACK), made.transform * at - way * palm * PALM)


## A block with rounded edges from z = 0 back to -shape.z, its middle on the axis. Alike ones are one mesh.
static func _block(shape: Vector3) -> ArrayMesh:
	shape = shape.snappedf(0.002)
	var key := ["block", shape]
	if _cache.has(key):
		return _cache[key]
	var turn := minf(ROUND, minf(shape.x, shape.y) * 0.3)
	var edge := minf(turn * 0.5, shape.z * 0.4)
	# Once round the block: where, and which way it faces.
	var ring: Array[Vector2] = []
	var out: Array[Vector2] = []
	for corner in 4:
		var mid := Vector2(shape.x / 2 - turn, shape.y / 2 - turn) * ([Vector2(1, 1), Vector2(-1, 1), Vector2(-1, -1), Vector2(1, -1)][corner] as Vector2)
		for step in 4:
			var way := Vector2.from_angle((corner + step / 3.0) * PI / 2)
			out.append(way)
			ring.append(mid + way * turn)
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	# Rows from front to back: how far in, how far back, and how much the surface faces along z there.
	var rows := [[edge, 0.0, 1.0], [0.0, edge, 0.0], [0.0, shape.z - edge, 0.0], [edge, shape.z, -1.0]]
	for row: Array in rows:
		for i in ring.size():
			var face: float = row[2]
			tool.set_normal(Vector3(out[i].x, out[i].y, face).normalized())
			tool.set_color(Color(0.55 if face else 0.2, 1.0 if row[1] < 0.02 else 0.8, 0.4)) # worn at the edges, and darker towards what it stands on
			tool.add_vertex(Vector3(ring[i].x - out[i].x * row[0], ring[i].y - out[i].y * row[0], -row[1]))
	var n := ring.size()
	for r in 3:
		for i in n:
			var k := (i + 1) % n
			for v: int in [i, k, i + n, k, k + n, i + n]: # clockwise from outside
				tool.add_index(r * n + v)
	for cap in 2:
		var z := -shape.z * cap
		var start := (4 + cap) * n
		for i in n:
			tool.set_normal(Vector3(0, 0, 1 - 2 * cap))
			tool.set_color(Color(0.3, 1.0, 0.4))
			tool.add_vertex(Vector3(ring[i].x - out[i].x * edge, ring[i].y - out[i].y * edge, z))
		for i in range(1, n - 1):
			for v: int in ([0, i + 1, i] if cap == 0 else [0, i, i + 1]):
				tool.add_index(start + v)
	_cache[key] = tool.commit()
	return _cache[key]


static func _dress(made: Node3D, maker: String, kind: String, soot: int) -> void:
	for m: MeshInstance3D in made.find_children("*", "MeshInstance3D", true, false):
		if kind and not m.name.begins_with("words"):
			m.material_overlay = _smoke(soot) if m.name != &"patch" else null # the patch came after the fire
		for s in m.mesh.get_surface_count():
			var own := m.mesh.surface_get_material(s)
			if own and own.resource_name != "lamp":
				m.set_surface_override_material(s, _material(own.resource_name, maker, kind, soot))
	for plate: MeshInstance3D in made.find_children("words*", "MeshInstance3D", true, false):
		plate.material_override = _printed(plate.get_meta(&"cell"), plate.get_meta(&"colour"), soot)


static func _material(what: String, maker: String, kind: String, soot: int) -> Material:
	if what == "mouth":
		return _mouth()
	if what == "fuse_glass" or what == "fuse_wire":
		return _fuse(what, true)
	var ways: Array = MAKERS.get(maker, PLAIN)
	var look := what
	var colour := Color.TRANSPARENT
	var slot := 1
	match what:
		"paint_main":
			look = ways[0]
			if not MAKERS.has(maker):
				colour = Color(PLAIN_PAINT)
		"paint_second":
			look = ways[1]
			slot = 2
		"paint_trim":
			look = ways[2]
		"kind":
			look = "harrow_yellow"
			colour = Color(KINDS[kind][1] as String)
		_:
			if OTHER.has(what):
				look = OTHER[what][0]
				slot = OTHER[what][2]
				if slot > 0:
					colour = Color(OTHER[what][1] as String)
	var paint: Array[Color] = [Color.TRANSPARENT, Color.TRANSPARENT, Color.TRANSPARENT]
	if slot > 0:
		paint[slot - 1] = colour
	var clean := GearLook.surface(look, paint, ways[4], ways[5])
	if soot < 3:
		return clean
	# Smoke lies over everything (see _smoke). What has burnt has lost its colour under it as well.
	var key := ["burnt", clean]
	if not _cache.has(key):
		var m := clean.duplicate() as ShaderMaterial
		m.set_shader_parameter("base", (clean.get_shader_parameter("base") as Color).lerp(SOOT, 0.55))
		m.set_shader_parameter("roughness", 0.85)
		_cache[key] = m
	return _cache[key]


static func _smoke(soot: int) -> ShaderMaterial:
	if soot == 0:
		return null
	var key := ["smoke", soot]
	if not _cache.has(key):
		var m := ShaderMaterial.new()
		m.shader = SMOKE
		m.set_shader_parameter("amount", [0.0, 0.3, 0.68, 0.9][soot])
		_cache[key] = m
	return _cache[key]


static func _mouth() -> ShaderMaterial:
	if not _cache.has("mouth"):
		var m := ShaderMaterial.new()
		m.shader = HOLLOW
		_cache["mouth"] = m
	return _cache["mouth"]


static func _fuse(what: String, good: bool) -> StandardMaterial3D:
	var key := [what, good]
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		if what == "fuse_glass":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.roughness = 0.06 if good else 0.45
			m.albedo_color = Color(0.72, 0.84, 0.86, 0.20) if good else Color(0.018, 0.014, 0.012, 0.93)
		elif good:
			m.metallic = 0.6
			m.roughness = 0.35
			m.albedo_color = Color("e0a060")
			m.emission_enabled = true # thin as it is, it has to be seen from a step away
			m.emission = Color("e08a3c")
			m.emission_energy_multiplier = 0.5
		else:
			m.albedo_color = Color("14100d")
		_cache[key] = m
	return _cache[key]


static func _maker_cell(maker: String) -> Rect2:
	return Rect2(512, LABEL_MAKERS.find(maker) * 96, 512, 96)


## Hang a printed plate on one of the model's marks. `cell` is its part of the sheet, in pixels.
static func _plate(made: Node3D, mark: String, tall: float, cell: Rect2, colour: String) -> void:
	var shape := Vector2(tall * cell.size.x / cell.size.y, tall)
	if not _cache.has(shape):
		var quad := QuadMesh.new()
		quad.size = shape
		_cache[shape] = quad
	var plate := MeshInstance3D.new()
	plate.name = "words"
	plate.mesh = _cache[shape]
	plate.material_override = _printed(cell, colour, 0)
	plate.set_meta(&"cell", cell)
	plate.set_meta(&"colour", colour)
	plate.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	made.find_child(mark, true, false).add_child(plate)


static func _printed(cell: Rect2, colour: String, soot: int) -> StandardMaterial3D:
	var key := [cell, colour, soot]
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load(LABELS)
		m.albedo_color = Color(colour).lerp(SOOT, [0.0, 0.25, 0.6, 0.85][soot])
		m.uv1_scale = Vector3(cell.size.x, cell.size.y, 0) / 1024.0
		m.uv1_offset = Vector3(cell.position.x, cell.position.y, 0) / 1024.0
		m.roughness = 0.5
		_cache[key] = m
	return _cache[key]

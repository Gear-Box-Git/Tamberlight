class_name BaseModel
extends Node3D
## Draws a player's base from its list of modules. The base's own frame: the middle of the first plot,
## floor at y=0, +Y up. Pieces and how they go together come from art/bases (assets/bases/bases.json).
##
## A module is {key, cell: Vector2i, turn: quarter turns, level, running, health: 0 to 1}, plus `id` if you
## want to find it again. Level 0 is still being built.

const FILE := "res://assets/bases/bases"
const PLOT_CELLS := 16  ## As in data/bases/rules.ron.
const STAIR := Vector2(0.28, 0.2)  ## One tread: along, down.
const PORCH := 1.4
const RAMP_SLOPE := 0.24
const SHUTTER := 3.4  ## How high a rover bay's shutter hangs.
const SILL := 0.3  ## Ground this much above the floor stops a door from being used.
## Lamps go out this far away: those in rooms, those over doors, and those of yards. Each costs something for every
## pixel it reaches, also through walls, and from further off the lit windows and lamp glasses do the work.
const ROOM_OUT := 14.0
const DOOR_OUT := 26.0
const YARD_OUT := 60.0
const PARTS: Array[String] = ["_near", "_far"]  ## Small things only seen close by, and a plainer model for further off.
const SIGHT := 12000.0  ## Metres. A tall mast is about a pixel by then.
## Damage: soot shows below the first of these, and smoke below the second, where a module stops working (`broken` in
## data/bases/rules.ron). A raid can hurt a whole base, so there is a most of each.
const SCORCHED := 0.75
const BROKEN := 0.25
const MOST_BURNS := 60
const MOST_SMOKE := 6
const SIGHT_BURNS := 120.0
const WARM := Color("#FFC98A")
const COOL := Color("#E6EEFF")

static var spec: Dictionary = {}
static var _meshes: Dictionary = {}

## Metres from the floor down to the ground at (x, z). Set it before `build`.
var ground: Callable = func(_x: float, _z: float) -> float: return 1.5
## 0 to 1, from the weather. Turns the wind towers.
var wind := 0.6
var ghost: Material  ## Set to draw everything in one see-through material, while choosing a place.

var laid: Dictionary = {}  ## What `build` drew: piece -> [[Transform3D, Color]].
var leaves: Dictionary = {}  ## The front door of each module: id -> its node. It slides along its own x, or rolls up.
var panels: Dictionary = {}  ## The base's screen beside each of those doors: id -> the middle of its glass.
var _leaf_of: Dictionary = {}  # piece -> the modules its doors belong to, in the order of `laid`
var _movers: Array = []  # [node, how, module]
var _clock := 0.0
var _burnt := 0
var _smoking := 0


static func load_spec() -> Dictionary:
	if spec.is_empty():
		spec = JSON.parse_string(FileAccess.get_file_as_string(FILE + ".json"))
	return spec


static func piece(name: String) -> Mesh:
	if _meshes.is_empty():
		var root: Node = (load(FILE + ".glb") as PackedScene).instantiate()
		for n in root.find_children("*", "MeshInstance3D", true, false):
			_meshes[String(n.name)] = PlaceMaterials.dress(n.mesh)
		root.free()
	return _meshes.get(name)


## Cells across and deep, once turned.
static func footprint(key: String, turn: int) -> Vector2i:
	var s: Array = load_spec().modules[key].size
	return Vector2i(int(s[1]), int(s[0])) if turn % 2 else Vector2i(int(s[0]), int(s[1]))


## The middle of a module, in metres.
static func middle(key: String, cell: Vector2i, turn: int) -> Vector3:
	var c := (Vector2(cell) + Vector2(footprint(key, turn)) * 0.5 - Vector2.ONE * PLOT_CELLS * 0.5) * float(load_spec().cell)
	return Vector3(c.x, 0.0, c.y)


static func where(m: Dictionary) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, m.turn * PI * 0.5), middle(m.key, m.cell, m.turn))


## Doorways between sealed modules that touch, as in crates/tl-bases/src/base.rs (`meet`): the middle cell of the
## shared edge. Returns positions in metres.
static func links(modules: Array) -> Array[Vector2]:
	var out: Array[Vector2] = []
	var cell := float(load_spec().cell)
	var sealed := modules.filter(func(m: Dictionary) -> bool: return m.level > 0 and spec.modules[m.key].sealed)
	for i in sealed.size():
		for j in range(i + 1, sealed.size()):
			var a := Rect2i(sealed[i].cell, footprint(sealed[i].key, sealed[i].turn))
			var b := Rect2i(sealed[j].cell, footprint(sealed[j].key, sealed[j].turn))
			for ax in 2:
				if a.end[ax] != b.position[ax] and b.end[ax] != a.position[ax]:
					continue
				var o := 1 - ax
				var lo := maxi(a.position[o], b.position[o])
				var hi := mini(a.end[o], b.end[o])
				if hi > lo:
					@warning_ignore("integer_division")
					var mid := lo + (hi - lo - 1) / 2 + 0.5
					var p := Vector2.ZERO
					p[ax] = maxi(a.position[ax], b.position[ax])
					p[o] = mid
					out.append((p - Vector2.ONE * PLOT_CELLS * 0.5) * cell)
					break
	return out


## Every cell that something stands on.
static func cells(modules: Array) -> Dictionary:
	var taken := {}
	for m: Dictionary in modules:
		var f := footprint(m.key, m.turn)
		for x in f.x:
			for z in f.y:
				taken[m.cell + Vector2i(x, z)] = true
	return taken


## The edge of a module's doorway to the outside, facing out along -z, as `way_in` in crates/tl-sim/src/base.rs.
## Empty if it leads into another module, or something stands where its stairs or ramp come down.
static func way_in(m: Dictionary, doors: Array[Vector2], taken: Dictionary, depth: Callable) -> Array:
	var s: Dictionary = load_spec().modules[m.key]
	var at := where(m)
	var cell := float(spec.cell)
	var joined := func(p: Vector3) -> bool: return doors.any(func(d: Vector2) -> bool: return d.distance_to(Vector2(p.x, p.z)) < 0.1)
	var door: Transform3D
	var tread := Vector3(PORCH, STAIR.x, STAIR.y)
	var wide := 0.7
	if s.ramp != null:
		for side in [-0.5, 0.5]:
			if joined.call(at * Vector3(s.ramp[0] + side * cell, 0, s.ramp[1])):
				return []
		door = at * Transform3D(Basis.IDENTITY, Vector3(s.ramp[0], 0, s.ramp[1]))
		tread = Vector3(0.1, cos(atan(RAMP_SLOPE)), sin(atan(RAMP_SLOPE)))
		wide = 3.6
	else:
		var fronts: Array = s.slots.filter(func(k: Dictionary) -> bool: return k.front)
		if fronts.is_empty():
			return []
		door = at * Transform3D(Basis(Vector3.UP, deg_to_rad(fronts[0].turn)), Vector3(fronts[0].at[0], 0, fronts[0].at[1]))
		if joined.call(door.origin):
			return []
	var free := func(p: Vector3) -> bool:
		for side: float in [-wide, wide]:
			var c := p + door.basis.x * side
			if taken.has(Vector2i((Vector2(c.x, c.z) / cell + Vector2.ONE * PLOT_CELLS * 0.5).floor())):
				return false
		return true
	var first := door * Vector3(0, 0, -PORCH)
	if not free.call(first) or depth.call(first.x, first.z) < -SILL:
		return []
	for i in 60:
		var p := door * Vector3(0, -tread.z * i, -tread.x - tread.y * i)
		var last: bool = p.y < -depth.call(p.x, p.z)
		if not free.call(p - door.basis.z if last else p):
			return []
		if last:
			break
	return [door]


## The ids of modules with rooms that nobody could get into from outside, once everything here is built.
static func shut_in(modules: Array, depth: Callable) -> Array:
	var all := modules.map(func(m: Dictionary) -> Dictionary:
		var n := m.duplicate()
		n.level = maxi(m.level, 1)
		return n)
	var doors := links(all)
	var taken := cells(all)
	var shut := all.filter(func(m: Dictionary) -> bool: return spec.modules[m.key].sealed)
	var todo := shut.filter(func(m: Dictionary) -> bool: return not way_in(m, doors, taken, depth).is_empty())
	while not todo.is_empty():
		var here: Dictionary = todo.pop_back()
		shut.erase(here)
		for m: Dictionary in shut:
			if m not in todo and not links([here, m]).is_empty():
				todo.append(m)
	return shut.map(func(m: Dictionary) -> int: return m.id)


## Draws these modules, in place of whatever was there.
func build(modules: Array) -> void:
	for c in get_children():
		remove_child(c)
		c.queue_free()
	laid.clear()
	leaves.clear()
	panels.clear()
	_leaf_of.clear()
	_movers.clear()
	_burnt = 0
	_smoking = 0
	load_spec()
	var doors := links(modules)
	var taken := cells(modules)
	for m: Dictionary in modules:
		_module(m, doors, taken)
	for name: String in laid:
		_draw(name, laid[name])


func _module(m: Dictionary, doors: Array[Vector2], taken: Dictionary) -> void:
	var s: Dictionary = spec.modules[m.key]
	var at := where(m)
	var health: float = m.get("health", 1.0)
	# Damage shows as soot over the paint.
	var tint := Color.WHITE.lerp(Color(0.42, 0.36, 0.33), clampf(1.0 - health, 0.0, 1.0))
	var on: bool = m.get("running", true)
	_legs(s, at, tint)
	for p: Dictionary in s.fixed:
		var bones: bool = p.piece in ["saddle", "drum_floor", "vault_floor", "deck_5", "deck_10", "sun_frame"]
		if m.level >= p.from and m.level <= p.to or (m.level == 0 and bones):
			_add(p.piece, at * Transform3D(Basis(Vector3.UP, deg_to_rad(p.turn)), _v(p.at)), tint, on)
	if m.level == 0:
		return
	var way := way_in(m, doors, taken, ground)
	for k: Dictionary in s.slots:
		_slot(m.get("id", -1), m.key, k, at, doors, not way.is_empty(), tint, on)
	if s.ramp != null and way:
		_add("shutter_leaf", at * Transform3D(Basis.IDENTITY, Vector3(s.ramp[0], SHUTTER, s.ramp[1])), tint, on)
		_leaf_of.get_or_add("shutter_leaf", []).append(m.get("id", -1))
		_panel(m.get("id", -1), "door_panel_shutter", at * Transform3D(Basis.IDENTITY, Vector3(s.ramp[0], 0, s.ramp[1])), tint, on)
		_ramp(at, s.ramp[1], tint)
	for p: Dictionary in s.moving:
		if m.level >= p.from and m.level <= p.to:
			var n := MeshInstance3D.new()
			n.mesh = piece(p.piece)
			n.transform = at * Transform3D(Basis.IDENTITY, _v(p.at))
			n.material_override = ghost
			add_child(n)
			_movers.append([n, p.how, m, n.transform])
	if on and ghost == null:
		_lamps(m.key, s, at)
	if health < SCORCHED and ghost == null:
		_burns(m, s, at, health)


## Soot on the outside of something damaged, more of it and larger the worse it is, and smoke once it is broken. In
## the same places every time, so that nothing jumps about when the base is drawn again.
func _burns(m: Dictionary, s: Dictionary, at: Transform3D, health: float) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([m.key, m.cell])
	var half := Vector3(s.size[0], 0, s.size[1]) * float(spec.cell) * 0.5
	var bad := clampf(1.0 - health / SCORCHED, 0.0, 1.0)
	var flat: bool = s.height < 1.0
	for i in 2 + roundi(bad * 5.0):
		if _burnt >= MOST_BURNS:
			break
		_burnt += 1
		# Round the four walls in turn, and every third on the roof.
		var up := flat or i % 3 == 2
		var way := Vector3.UP if up else Vector3.BACK.rotated(Vector3.UP, PI * 0.5 * i)
		var wide := (2.0 + 2.0 * bad) * rng.randf_range(0.8, 1.25) * (2.5 if flat else 1.0)
		var deep := 1.2 if flat else (3.0 if up else 2.6)
		var from := Vector3(rng.randf_range(-0.7, 0.7) * half.x, minf(s.height, 14.0), rng.randf_range(-0.7, 0.7) * half.z)
		if flat:
			from.y = 0.3
		elif not up:
			from = Vector3(from.x if absf(way.x) < 0.5 else way.x * half.x, minf(s.height * 0.8, 6.0) * rng.randf_range(0.2, 0.9), from.z if absf(way.z) < 0.5 else way.z * half.z)
		var d := CombatScars.soot()
		d.size = Vector3(wide, deep * 2.0, wide)
		var side := way.cross(Vector3.FORWARD if up else Vector3.UP).normalized().rotated(way, rng.randf_range(0, TAU))
		d.transform = at * Transform3D(Basis(side, way, side.cross(way)), from)
		d.distance_fade_begin = SIGHT_BURNS
		d.distance_fade_length = SIGHT_BURNS * 0.3
		add_child(d)
	if health < BROKEN and not flat and _smoking < MOST_SMOKE:
		_smoking += 1
		var p := PlaceVfx.dark_smoke()
		var from := Vector3(half.x * 0.3, minf(s.height, 14.0) * 0.8, half.z * 0.3)
		if s.height > 8.0:  # out of the tower itself, which need not stand in the middle
			for part: Dictionary in s.fixed:
				if part.piece == m.key:
					from = Vector3(part.at[0], from.y, part.at[2])
		p.position = at * from
		add_child(p)


func _slot(module: int, key: String, k: Dictionary, at: Transform3D, doors: Array[Vector2], way: bool, tint: Color, on: bool) -> void:
	var here := at * Transform3D(Basis(Vector3.UP, deg_to_rad(k.turn)), Vector3(k.place[0], 0, k.place[1]))
	var edge := at * Vector3(k.at[0], 0, k.at[1])
	var open := doors.any(func(d: Vector2) -> bool: return d.distance_to(Vector2(edge.x, edge.z)) < 0.1)
	var name: String = k.door if open or k.front else k.plain
	# With no way for anything to drive out, a plain wall in place of the shutter.
	_add(name if way else name.replace("shutter", "plain"), here, tint, on)
	if not k.front or open:
		return
	# The way in from outside: a shut door, a lamp, a landing, and stairs down to wherever the ground is.
	var door := at * Transform3D(Basis(Vector3.UP, deg_to_rad(k.turn)), Vector3(k.at[0], 0, k.at[1]))
	_add("door_leaf", door, tint, on)
	_leaf_of.get_or_add("door_leaf", []).append(module)
	_panel(module, "door_panel_tent" if key == "tent" else "door_panel", door, tint, on)
	_add("door_lamp", door, tint, on)
	if not way:  # no room for stairs
		var y := 0.0
		while y > -ground.call(edge.x, edge.z):
			_add("ladder", door * Transform3D(Basis.IDENTITY, Vector3(0, y, 0)), tint, on)
			y -= 0.5
		return
	_add("porch", door, tint, on)
	for i in 60:
		var p := door * Vector3(0, -STAIR.y * (i + 1), -PORCH - STAIR.x * (i + 0.5))
		if p.y < -ground.call(p.x, p.z):
			break
		_add("step", Transform3D(door.basis, p), tint, on)
		if i % 4 == 3:
			_add("step_post", Transform3D(door.basis, p), tint, on)


## The screen that runs the base, on the wall inside a door that leads out. `door` is where its leaf stands.
func _panel(module: int, name: String, door: Transform3D, tint: Color, on: bool) -> void:
	_add(name, door, tint, on)
	panels[module] = door * piece(name + "_lit").get_aabb().get_center()


func _ramp(at: Transform3D, z: float, tint: Color) -> void:
	var tilt := atan(RAMP_SLOPE)
	for i in 40:
		var p := at * Vector3(0, -sin(tilt) * i, z - cos(tilt) * i)
		_add("ramp", Transform3D(at.basis * Basis(Vector3.RIGHT, -tilt), p), tint, true)
		if p.y < -ground.call(p.x, p.z):
			break


func _legs(s: Dictionary, at: Transform3D, tint: Color) -> void:
	var last := Vector3.INF
	for l: Array in s.legs:
		var top := Vector3(l[0], s.top, l[1])
		var foot := top + Vector3(signf(l[0]) * s.lean, 0, 0)
		var w := at * foot
		foot.y = -maxf(ground.call(w.x, w.z), 0.05)
		var long := maxf(top.y - foot.y, 0.05)
		var b := Basis(Vector3.RIGHT, (top - foot) / 1.0, Vector3.BACK)
		_add("leg", at * Transform3D(b, top), tint, true)
		_add("foot", at * Transform3D(Basis.IDENTITY, foot), tint, true)
		var gap := top - last
		gap.y = 0.0
		if last != Vector3.INF and long > 1.6 and gap.length() < 6.0 and (absf(gap.x) < 0.01 or absf(gap.z) < 0.01):
			var along := gap.normalized()
			_add("brace", at * Transform3D(Basis(along * gap.length(), Vector3.UP * (long - 0.4), along.cross(Vector3.UP)), (top + last) * 0.5), tint, true)
		last = top


func _add(name: String, xf: Transform3D, tint: Color, lit: bool) -> void:
	if name == "":
		return
	if piece(name):
		laid.get_or_add(name, []).append([xf, tint])
	if lit and piece(name + "_lit"):
		laid.get_or_add(name + "_lit", []).append([xf, Color.WHITE])
	for part: String in PARTS if ghost == null else []:
		if piece(name + part):
			laid.get_or_add(name + part, []).append([xf, tint])


func _draw(name: String, items: Array) -> void:
	if _leaf_of.has(name) and ghost == null:
		for i in items.size():  # each opens by itself
			var leaf := MeshInstance3D.new()
			leaf.mesh = piece(name)
			leaf.transform = items[i][0]
			leaf.visibility_range_end = SIGHT
			add_child(leaf)
			leaves[_leaf_of[name][i]] = leaf
		return
	# How far off something is goes by the middle of its node, so what changes with a few metres is drawn one by one.
	var far: float = spec.far.get(name, 0.0)
	var close: bool = spec.near.has(name) or spec.near.has(name + "_far") or (far > 0.0 and far < 12.0)
	if close and ghost == null:
		for item: Array in items:
			_many(name, [item])
	else:
		_many(name, items)


func _many(name: String, items: Array) -> void:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = piece(name)
	mm.instance_count = items.size()
	for i in items.size():
		mm.set_instance_transform(i, items[i][0])
		mm.set_instance_color(i, items[i][1])
	var n := MultiMeshInstance3D.new()
	n.name = name
	n.multimesh = mm
	n.material_override = ghost
	var far: float = spec.far.get(name, 0.0)  # for things indoors
	n.visibility_range_end = (far if far > 0.0 else SIGHT) + n.get_aabb().size.length() * (0.5 if items.size() > 1 else 0.0)
	n.visibility_range_begin = spec.near.get(name, 0.0)
	if name.ends_with("_lit") or name == "foot" or ghost:
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(n)


func _lamps(key: String, s: Dictionary, at: Transform3D) -> void:
	if s.sealed:
		var deep := float(s.size[1]) * float(spec.cell)
		var many := maxi(1, int(s.size[1]) - 1)
		var warm: bool = key in ["living", "tent"]
		for i in many:
			_lamp(at * Vector3(0, 2.0 if key == "tent" else 3.0, (i - (many - 1) * 0.5) * deep / many), WARM if warm else COOL, 1.1 if warm else 1.6, 9.0 if not warm else 7.0, ROOM_OUT)
		for k: Dictionary in s.slots:
			if k.front:
				_lamp(at * Vector3(k.at[0], 2.5, k.at[1] - 0.5), WARM, 1.2, 6.0, DOOR_OUT)
	elif key == "drill":
		_lamp(at * Vector3(1.8, 3.2, -2.9), COOL, 2.0, 12.0, YARD_OUT)
	elif key == "landing_pad":
		for x in [-24.0, 24.0]:
			for z in [-24.0, 24.0]:
				_lamp(at * Vector3(x, 4.7, z), COOL, 3.0, 14.0, YARD_OUT)


func _lamp(at: Vector3, color: Color, energy: float, reach: float, out: float) -> void:
	var n := OmniLight3D.new()
	n.position = at
	n.light_color = color
	n.light_energy = energy
	n.omni_range = reach
	n.shadow_enabled = false
	n.distance_fade_enabled = true
	n.distance_fade_begin = out
	n.distance_fade_length = out * 0.4
	add_child(n)


func _process(delta: float) -> void:
	_clock += delta
	for m: Array in _movers:
		var n: MeshInstance3D = m[0]
		var on: bool = m[2].get("running", true)
		match m[1]:
			"wind":
				n.rotate_object_local(Vector3.BACK, -delta * 2.4 * wind)
			"turn" when on:
				n.rotate_y(delta * 0.8)
			"bore" when on:
				n.position.y = m[3].origin.y + 4.0 * sin(_clock * 0.12)


static func _v(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

class_name Place
extends Node3D
## Draws one place, such as "corrin_hangar" or "vantry", from its files in assets/places.
## Set `place` and add it to the scene. Everything is in the place's own frame.

signal point_moved(point: String, open: float)
signal finished  ## Everything is there. Only `build_slowly` takes long enough to wait for.

const DIR := "res://assets/places/"
const ROUNDS := "res://places/rounds.json"  ## Who walks about in the places whose own files name nobody.
const QUALITY := "res://ui/settings/quality.gd"  ## The player's graphics settings.
## Copies of a piece are drawn in blocks this wide, so unseen blocks are skipped. Blocks are wider far out.
const CELL := 48.0
const FAR_CELL := 192.0
const FAR_OUT := 200.0
const PLAIN_FROM := 420.0  ## Beyond this many metres a piece gives way to its `_far` version, where its kit has one.
const SHADOW_OUT := 350.0  ## Pieces further than this from the place's origin cast no shadow.
const SMALL := 0.9  ## Pieces smaller than this cast no shadow.
const INDOOR_LAYER := 2  ## Render layer for rooms, so light without shadows (Ondra's glow) can leave them out.
const BEACON := 200.0  ## Small pieces meant to be seen from this far, such as pad lamps, ignore the detail setting.
const DETAIL: Array[float] = [0.5, 0.75, 1.0, 1.6]  ## How far small clutter is drawn, by quality level.
const LAMP_SHADOWS: Array[int] = [0, 2, 4, 6]  ## How many of the place's shadow lamps cast one: those nearest the eye.
const MORE_SHADOWS := 2  ## Extra lamps that cast shadows on Ultra,
const FILL := 0.22
const DRIFTING := 6  ## Frames of moving before a place's reflections wait for it to stop.
const DRIFT_NEAR := 100.0
const FLOOD := 25.0  ## An outdoor spotlight that reaches this far, in metres, lights a pad or a yard,
const FLOOD_SHADOWS: Array[int] = [0, 1, 2, 4]  ## and at night, when the Sun draws none, this many of them may cast shadows.
const MORE_NEAR := 8.0  ## if the eye is no further than this outside their light: most are in some other room.
const SHUT_LAYER := 8  ## The same for the furniture of rooms without shadow lamps, such as Flat 07 in its hangar. See _layer.
const OWN_HEAD_LAYER := 0x80000  ## As in PersonRig.
const HULL_LAYER := 4  ## Render layer for a station's outside skin, so the light of the rooms behind it stays off it.
const SHELL := 5.0  ## Lower things than this are furniture and side rooms. Higher ones are the walls that an open hangar shows from far off.
const LIFT_SEEN := 320.0
const INDOOR_SEEN := 450.0  ## Rooms are not drawn from further than this.

## Building in flight may take this long out of each frame, microseconds.
const SLICE := 1500

@export var place := ""
## Build a little each frame instead of all at once, for places that come into view in flight.
@export var slowly := false
var patience := SLICE  ## How long it builds before it waits for the next frame. Less than 0 waits after every piece.
var _in_hand: Node  # the model being taken apart
## Solid boxes for testing in Godot. In play the shared Rust code does this from the .ron file.
@export var with_collision := false

var data := {"instances": [], "points": [], "lights": [], "probes": [], "colliders": [], "spawns": []}
var is_built := false
var residents: Residents  ## The people here, if it has any.
var hull: ShipModel  ## The ship this place is made of, if it is one: a wreck that people walk about in.
var _movers: Dictionary = {}
var _early: Dictionary = {}  # points moved before they were built: name -> how far open
static var _slice := 0  # when this frame's turn at building began, one turn for all that is being built
static var _slice_frame := -1
var _groups: Dictionary = {}
var _clutter: Array = []  # [node, its distance at High]
var _lamps: Array = []  # [lamp, may cast a shadow], strongest first
var _shadow_level := 2
var _was_at := Transform3D.IDENTITY
var _drift := 0  # frames it has been moving, more or less
var _resting := false  # its probes wait for it to stop
var _night := 0.0  # 1 when the Sun is down
var _shadows_from := Vector3.INF  # Where the eye was when the shadow lamps were last chosen.
var _reflections: Array[ReflectionProbe] = []
var _inside: Array[Node3D] = []  # everything in its rooms, for show_inside
var _inside_shown := true
var _hull_entered := false
## The ways its rooms' windows and doors to the outside face, in the place's own frame. Empty if any way.
var openings: Array[Vector3] = []
static var _kits: Dictionary = {}


## Whoever flies off takes this place away, perhaps while it is being built.
func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and is_instance_valid(_in_hand):
		_in_hand.free()


func _ready() -> void:
	if place != "":
		if slowly:
			await _fetch()
		build()


func _process(delta: float) -> void:
	_advance(delta)
	PlaceGlow.tune(get_viewport())


func build() -> void:
	if not data.has("name"):
		data = _read(place)
	_turn()
	for set: Dictionary in data.instances:
		await _copies(set)
	await _own_models()
	if data.has("ship"):
		_ship(data.ship)
		await _rest()
	_take_movers()
	for l: Dictionary in data.lights:
		_light(l)
		await _rest()
	for p: Dictionary in data.probes:
		_probe(p)
		if slowly:  # each draws its surroundings when it appears
			await get_tree().process_frame
	_lamps.sort_custom(func(a: Array, b: Array) -> bool:
		return a[0].light_energy * _reach(a[0]) > b[0].light_energy * _reach(b[0]))
	if data.has("residents"):
		residents = Residents.new(self)
		residents.visible = _inside_shown
		add_child(residents)
		_inside.append(residents)
	if with_collision:
		_solids()
	if ResourceLoader.exists(QUALITY):
		var quality: Variant = load(QUALITY)
		quality.follow(self, func() -> void:
			set_quality(quality.level("shadows"), quality.level("lighting"), quality.level("detail")))
	is_built = true
	for point: String in _early:
		set_point(point, _early[point], 0.0)
	_early.clear()
	finished.emit()


static func _read(of: String) -> Dictionary:
	var out: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + of + ".json"))
	if not out.has("residents"):
		var rounds: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ROUNDS))
		if rounds.has(of):
			out.residents = rounds[of]
	UnlitRooms.add(out)
	return out


## Reads the files on other threads, so that nobody notices.
func _fetch() -> void:
	var out := []
	var task := WorkerThreadPool.add_task(func() -> void: out.append(_read(place)))
	while not WorkerThreadPool.is_task_completed(task):
		await get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(task)
	data = out[0]
	var files := {}
	for set: Dictionary in data.instances:
		files[set.kit] = true
	if data.own:
		files[place] = true
	for file: String in files:
		if _kits.has(file):
			continue
		var path := DIR + file + ".glb"
		ResourceLoader.load_threaded_request(path)
		while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			await get_tree().process_frame
		_turn()
		await _dress(file)


## The same as `meshes`, a little at a time.
func _dress(file: String) -> void:
	var out := {}
	var root: Node = (load(DIR + file + ".glb") as PackedScene).instantiate()
	_in_hand = root
	await _rest()
	for n in root.find_children("*", "MeshInstance3D", true, false):
		for i in n.mesh.get_surface_count():
			var old: Material = n.mesh.surface_get_material(i)
			if old == null:
				continue
			for path in PlaceMaterials.textures(old.resource_name):
				ResourceLoader.load_threaded_request(path)
				while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
					await get_tree().process_frame
		out[String(n.name)] = PlaceMaterials.dress(n.mesh, true)
		if n.name == &"footing":
			PlaceMaterials.earth(n.mesh, file)
		elif n.name == &"lg_lawn":
			PlaceMaterials.turf(n.mesh)
		await _rest()
	root.free()
	_kits[file] = out


## Waits for the next frame once this one has given enough time to building. A station comes with eleven hangars, and
## they share the one turn, or each would take its own out of the same frame.
func _rest() -> void:
	if not slowly or _turn() <= patience:
		return
	await get_tree().process_frame
	while patience >= 0 and _turn() > patience:
		await get_tree().process_frame


## How long this frame has been building, microseconds.
static func _turn() -> int:
	if _slice_frame != Engine.get_process_frames():
		_slice_frame = Engine.get_process_frames()
		_slice = Time.get_ticks_usec()
	return Time.get_ticks_usec() - _slice


## Moves the people here to where they are at `seconds` on the shared clock. Call it every frame.
func run_to(seconds: float, eye: Vector3) -> void:
	if residents and residents.visible:
		residents.run_to(seconds, eye)
	var here := global_transform.affine_inverse() * eye if is_inside_tree() else eye
	if hull:
		var within := hull.data.room_at(here, 0.3) != ""
		if within != _hull_entered:
			_hull_entered = within
			hull.set_aboard(within)
	if is_inside_tree():
		_rest_reflections(here)
	if not _shadows_from.is_finite() or here.distance_squared_to(_shadows_from) > 4.0:
		_choose_shadows(here)


## A ship that flies no more. Its doors stay as they are, and its lamps light whoever comes.
func _ship(made_of: Dictionary) -> void:
	hull = ShipModel.create(made_of.model)
	if hull == null:
		return
	for group: String in made_of.open:
		hull.set_group(StringName(group), 1.0)
	hull.light_everyone()
	if made_of.has("turn"):
		hull.transform = Transform3D(Basis(_q(made_of.turn)), _v(made_of.at))
	if made_of.get("dark", false):
		for group: StringName in hull.light_groups():
			hull.set_lights(group, false)
	_tear(made_of)
	if made_of.get("dark", false):
		_put_out()
	add_child(hull)


## Strips and signs that glow without being lamps go out with the power too.
func _put_out() -> void:
	var out: Dictionary[Material, Material] = {}
	for m: MeshInstance3D in hull.find_children("*", "MeshInstance3D", true, false):
		if m.material_override: # the wick, which is cold already
			continue
		for s in m.mesh.get_surface_count() if m.mesh else 0:
			var lit := m.get_active_material(s) as BaseMaterial3D
			if lit == null or not lit.emission_enabled:
				continue
			if not out.has(lit):
				out[lit] = lit.duplicate()
				out[lit].emission_enabled = false
			m.set_surface_override_material(s, out[lit])


## A wreck has holes, lost parts and burns. The holes are balls in the ship's own axes, cut raggedly.
func _tear(made_of: Dictionary) -> void:
	for lost: Dictionary in made_of.get("lost", []):
		for n: Node3D in hull.find_children(lost.part, "Node3D", true, false):
			if lost.has("at"):  # it lies somewhere near by
				var there: Node3D = n.duplicate(0)
				there.transform = Transform3D(Basis(_q(lost.turn)), _v(lost.at))
				there.visible = true
				add_child(there)
			n.visible = false
	var bites := PackedVector4Array()
	for b: Array in made_of.get("bites", []):
		bites.append(Vector4(b[0], b[1], b[2], b[3]))
	if bites.is_empty():
		return
	for m: MeshInstance3D in hull.find_children("*", "MeshInstance3D", true, false):
		if not m.mesh is ArrayMesh:
			continue
		var at := m.transform
		var up := m.get_parent()
		while up != hull:
			if up is Node3D:
				at = up.transform * at
			up = up.get_parent()
		var left: ArrayMesh = HullTear.torn(m.mesh, at, bites)
		if left:
			for s in left.get_surface_count():
				var back := left.surface_get_material(s) as BaseMaterial3D
				if back and back.cull_mode != BaseMaterial3D.CULL_DISABLED:  # through a hole the backs of walls show
					back = back.duplicate()
					back.cull_mode = BaseMaterial3D.CULL_DISABLED
					left.surface_set_material(s, back)
			m.mesh = left
	for b in bites:
		hull.add_child(CombatScars.burn(Vector3(b.x, b.y, b.z), b.w * 3.2))


## Godot draws a probe's six sides again each time it has moved. A place that drifts past, seen from a ship that is measured
## from something else, would do that all the time. So its probes keep their own light but draw nothing until it rests, or
## somebody is near enough to see what they show. One jump, as when everything is moved nearer the middle of the world,
## does not count.
func _rest_reflections(eye: Vector3) -> void:
	_drift = mini(_drift + 1, DRIFTING * 2) if global_transform != _was_at else maxi(_drift - 1, 0)
	_was_at = global_transform
	var rest := _resting
	if _drift >= DRIFTING:
		rest = not _reflections.any(func(p: ReflectionProbe) -> bool: return eye.distance_to(p.position) < p.size.length() * 0.5 + DRIFT_NEAR)
	elif _drift == 0:
		rest = false
	if rest != _resting:
		_resting = rest
		for p in _reflections:
			p.cull_mask = 0 if rest else 0xFFFFF


## Graphics settings, each 0 Low, 1 Medium, 2 High, 3 Ultra. High is the look the places were made for.
## Only pieces too small to hide behind change distance, so turning settings down shows nobody more.
func set_quality(shadows: int, lighting: int, detail: int) -> void:
	for c: Array in _clutter:
		c[0].visibility_range_end = c[1] * DETAIL[detail]
	if residents:
		residents.most = Residents.MOST[detail]
		residents.shadows = Residents.SHADOWS[shadows]
	_shadow_level = shadows
	PlaceMaterials.show_wear(detail >= 2)
	_choose_shadows(_shadows_from)
	for p in _reflections:  # drawn once each, and they also carry a room's own light, so none is ever removed
		p.enable_shadows = lighting > 2
		p.max_distance = [60.0, 200.0, 400.0, 800.0][lighting]


## Tells the place how dark it is outside, from 0 by day to 1 at night. Its floodlights' shadows come and go with it.
func set_night(dark: float) -> void:
	if is_equal_approx(dark, _night) or not is_built:
		return
	var turned := (dark > 0.0) != (_night > 0.0)
	_night = dark
	for l: Array in _lamps:
		if _is_flood(l[0]):
			l[0].shadow_opacity = dark
	if turned:
		_choose_shadows(_shadows_from)


func _is_flood(l: Light3D) -> bool:
	return l is SpotLight3D and l.spot_range >= FLOOD and not _indoors(l.position)


## Where a lamp matters most: what a floodlight lights is far from its mast.
func _shines_on(l: Light3D) -> Vector3:
	return l.position - l.basis.z * l.spot_range * 0.5 if _is_flood(l) else l.position


## Shadows cost the most of all lamps' work, so only the lamps nearest the eye cast them.
func _choose_shadows(eye: Vector3) -> void:
	_shadows_from = eye
	var left := LAMP_SHADOWS[_shadow_level]
	var more := MORE_SHADOWS if _shadow_level > 2 else 0
	var floods := FLOOD_SHADOWS[_shadow_level] if _night > 0.0 else 0
	var near := _lamps.duplicate()
	if eye.is_finite():
		near.sort_custom(func(a: Array, b: Array) -> bool:
			return eye.distance_squared_to(_shines_on(a[0])) < eye.distance_squared_to(_shines_on(b[0])))
	for l: Array in near:
		var on: bool = l[1] and left > 0
		if on:
			left -= 1
		elif not l[1] and _is_flood(l[0]):  # by day its shadows would only be a cost: the Sun outshines them
			on = floods > 0 and left > 0
			if on:
				floods -= 1
				left -= 1
		elif not l[1] and more > 0 and (not eye.is_finite() or eye.distance_to(l[0].position) < _reach(l[0]) + MORE_NEAR):
			on = true
			more -= 1
		if l[0].shadow_enabled != on:  # saying the same again makes Godot draw the shadow anew
			l[0].shadow_enabled = on


static func _reach(l: Light3D) -> float:
	return l.spot_range if l is SpotLight3D else l.omni_range


func _is_clutter(longest: float, far: float) -> bool:
	return longest < SMALL and far > 0.0 and far < BEACON


## Opens or shuts a door, or moves a lift: 0 is shut or down, 1 is open or up.
## Pass seconds < 0 to use the door's own time, 0 to snap.
func set_point(point: String, open: float, seconds := -1.0) -> void:
	if not is_built:
		_early[point] = open
	if _groups.has("on_" + point):  # what burns only while a switch is on
		_groups["on_" + point].visible = open > 0.5
	if _groups.has("off_" + point):
		_groups["off_" + point].visible = open <= 0.5
	var m: Dictionary = _movers.get(point, {})
	if m.is_empty():
		return
	m.goal = open
	m.seconds = m.spec.seconds if seconds < 0.0 else seconds
	if m.seconds <= 0.0:
		_pose(m, open)
	point_moved.emit(point, open)


## Moves doors and lifts on their way, as the server does (Doors::step in crates/tl-sim/src/place.rs): a lift waits
## until the doors at its landings have shut, or it left through them and through the floor under whoever rides it.
func _advance(delta: float) -> void:
	for m: Dictionary in _movers.values():
		if m.open != m.goal and not m.landings.any(func(d: String) -> bool: return _movers[d].open > 0.0):
			_pose(m, move_toward(m.open, m.goal, delta / m.seconds))


func point_open(point: String) -> float:
	return _movers[point].open if _movers.has(point) else 0.0


func points() -> Array:
	return data.get("points", [])


## Shows or hides a named group, such as "standin_terrain".
func show_group(group: String, on: bool) -> void:
	if not is_built:
		_group(group)
	if _groups.has(group):
		_groups[group].visible = on


func _group(group: String) -> Node3D:
	if group == "":
		return self
	if not _groups.has(group):
		var n := Node3D.new()
		n.name = group
		# Grey boxes, only for judging scale in pictures,.
		# So are the numbers of all but one of the hangars that this is a model of: Bays shows each its own.
		# What belongs to a switch, `on_` and its name, waits for that.
		n.visible = group != "standin_ship" and not group.begins_with("on_") and (not group.begins_with("home_") or group == "home_1")
		add_child(n)
		_groups[group] = n
	return _groups[group]


static func meshes(file: String) -> Dictionary:
	if not _kits.has(file):
		var out := {}
		var root: Node = (load(DIR + file + ".glb") as PackedScene).instantiate()
		for n in root.find_children("*", "MeshInstance3D", true, false):
			out[String(n.name)] = PlaceMaterials.dress(n.mesh, true)
			if n.name == &"footing":
				PlaceMaterials.earth(n.mesh, file)
			elif n.name == &"lg_lawn":
				PlaceMaterials.turf(n.mesh)
		root.free()
		_kits[file] = out
	return _kits[file]


func _copies(set: Dictionary) -> void:
	var mesh: Mesh = meshes(set.kit)[set.piece]
	var longest := mesh.get_aabb().get_longest_axis_size()
	var cells := {}
	for i in set.xf.size():
		var f: Array = set.xf[i]
		var at := Vector3(f[9], f[10], f[11])
		var inside := _indoors(at)
		var wide := FAR_CELL if at.length() > FAR_OUT else CELL
		cells.get_or_add([wide, Vector3i((at / wide).floor()), _layer(at) if inside else 0], []).append(i)
	var outside: Array[Transform3D] = []
	for k: Array in cells:
		var ids: Array = cells[k]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = not set.tint.is_empty()
		mm.mesh = FarPieces.of(mesh) if FarPieces.is_far(set.piece) else mesh
		mm.instance_count = ids.size()
		var o := (Vector3(k[1]) + Vector3.ONE * 0.5) * float(k[0])
		for j in ids.size():
			var f: Array = set.xf[ids[j]]
			mm.set_instance_transform(j, Transform3D(Vector3(f[0], f[1], f[2]), Vector3(f[3], f[4], f[5]),
				Vector3(f[6], f[7], f[8]), Vector3(f[9], f[10], f[11]) - o))
			if mm.use_colors:
				var c: Array = set.tint[ids[j]]
				mm.set_instance_color(j, Color(c[0], c[1], c[2]))
			if k[2] == 0:
				outside.append(mm.get_instance_transform(j).translated(o))
		var n := MultiMeshInstance3D.new()
		n.multimesh = mm
		n.position = o
		if longest < SMALL or o.length() > SHADOW_OUT:
			n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if k[2]:
			_keep_inside(n)
			n.layers = k[2]
			n.visibility_range_end = INDOOR_SEEN
		elif set.group == "hull":
			n.layers = HULL_LAYER
		_seen_from(n, set, k[0])
		if set.far > 0.0:
			n.visibility_range_end = set.far + _spare(set.far, k[0])
			if _is_clutter(longest, set.far):
				_clutter.append([n, n.visibility_range_end])
		if meshes(set.kit).has(set.piece + "_far"):
			var plain := n.duplicate() as MultiMeshInstance3D
			plain.multimesh = MultiMesh.new()  # not duplicate(), which copies a buffer that is not there without a screen
			plain.multimesh.transform_format = mm.transform_format
			plain.multimesh.use_colors = mm.use_colors
			plain.multimesh.mesh = meshes(set.kit)[set.piece + "_far"]
			plain.multimesh.instance_count = mm.instance_count
			for j in mm.instance_count:
				plain.multimesh.set_instance_transform(j, mm.get_instance_transform(j))
				if mm.use_colors:
					plain.multimesh.set_instance_color(j, mm.get_instance_color(j))
			plain.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			plain.visibility_range_begin = PLAIN_FROM + k[0] * 0.5
			n.visibility_range_end = plain.visibility_range_begin
			_group(set.group).add_child(plain)
		if set.get("shadow", true) is String:
			PlaceShades.use_far(n)
		if longest < 1.5 and set.far <= 0.0 and not k[2]:
			PlaceGlow.ends(n)
		_shade(n, meshes(set.kit).get(set.piece + "_shade", meshes(set.kit).get(set.piece + "_far")))
		if k[2]:
			PlaceGlow.use(n)
		_group(set.group).add_child(n)
		await _rest()

	# Two triangles a light are not worth sorting by where they are. Simpler copies for far off have the same lights.
	var glow: GeometryInstance3D = PlaceGlow.of_copies(mesh, outside) if set.get("near", 0.0) <= 0.0 else null
	if glow:
		_group(set.group).add_child(glow)


func _shade(n: GeometryInstance3D, plainer: Mesh = null) -> void:
	var s := PlaceShades.use(n, plainer)
	if s and _clutter and _clutter[-1][0] == n:
		_clutter.append([s, s.visibility_range_end])


## Leaves out what is in the rooms: walls, things, lamps and people. For a place whose rooms nobody can see now.
## Its outside and its doors stay.
func show_inside(on: bool) -> void:
	if on == _inside_shown:
		return
	_inside_shown = on
	for n in _inside:
		n.visible = on
	if on:  # reflections that were caught with the rooms left out are caught again, which moving them does
		for p in _reflections:
			p.position.y += 0.001 if p.position.y == p.get_meta("y") else -0.001


## True if a point in the scene is inside one of the place's rooms. While the camera is, the client can
## pull the sun's shadow distance in to about 60 m, which saves most of the drawing in closed rooms.
func is_indoors(scene_point: Vector3) -> bool:
	return is_built and is_inside_tree() and _indoors(global_transform.affine_inverse() * scene_point)


## True inside one of the place's rooms.
func _indoors(at: Vector3, size := Vector3.ZERO) -> bool:
	for p: Dictionary in data.probes:
		if p.interior:
			var room := AABB(_v(p.at) - _v(p.size) * 0.5, _v(p.size)).grow(0.4)
			if room.has_point(at - size * 0.5) and room.has_point(at + size * 0.5):
				return true
	return false


## Lamps draw their shadows again whenever somebody moves near them. The big lamps of a hangar used to draw every
## chair in the flat behind its wall too, so furniture of rooms that have no such lamp gets a layer they leave out.
func _layer(at: Vector3) -> int:
	var lamps: Array = data.lights.filter(func(l: Dictionary) -> bool: return l.shadow)
	for p: Dictionary in data.probes:
		var room := AABB(_v(p.at) - _v(p.size) * 0.5, _v(p.size)).grow(0.4)
		if p.interior and room.has_point(at) and lamps.any(func(l: Dictionary) -> bool: return room.has_point(_v(l.at))):
			return INDOOR_LAYER
	return SHUT_LAYER


## How much later than made for a model of this half length changes, because its near end is that much closer. Far off half
## of that will do: a fault of a quarter more than a pixel, against a wheel drawn twice as fine as it need be.
static func _spare(far: float, half: float) -> float:
	return half if far < 400.0 else half * 0.5


## A big hull has simpler copies of itself for far off, drawn from `near` metres on, and one that only casts its shadow.
static func _seen_from(n: GeometryInstance3D, how: Dictionary, half: float) -> void:
	if how.get("near", 0.0) > 0.0:
		n.visibility_range_begin = how.near + _spare(how.near, half)
	var shadow: Variant = how.get("shadow", true)
	if shadow is String:
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	elif not shadow:
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _own_models() -> void:
	if not data.own:
		return
	var own := meshes(place)
	for name: String in own:
		var n := MeshInstance3D.new()
		n.name = name
		n.mesh = FarPieces.of(own[name]) if FarPieces.is_far(name) else own[name]
		if _is_mover(name):
			PlaceMaterials.bare(n)
		var how: Dictionary = data.get("how", {}).get(name, {})
		var box: AABB = n.mesh.get_aabb()
		if how.get("indoors", false) or (_indoors(box.get_center(), box.size) and not _is_mover(name)):
			_keep_inside(n)
			n.layers = INDOOR_LAYER  # walls among them, which keep the lamps next door out
			if box.size.y < SHELL:
				n.visibility_range_end = INDOOR_SEEN
		elif data.groups.get(name, "") == "hull":
			n.layers = HULL_LAYER
		_seen_from(n, how, box.get_longest_axis_size() * 0.5)
		if how.get("far", 0.0) > 0.0:
			n.visibility_range_end = how.far + _spare(how.far, box.get_longest_axis_size() * 0.5)
			if _is_clutter(box.get_longest_axis_size(), how.far):
				_clutter.append([n, n.visibility_range_end])
		if how.get("near", 0.0) <= 0.0:  # simpler copies for far off have the same lights
			PlaceGlow.use(n)
		_shade(n)
		if how.get("shadow", true) is String:
			PlaceShades.use_far(n)
		if name.begins_with("door_main"):
			FarPieces.use(n)
		elif _is_mover(name) and not how.has("far"):
			n.visibility_range_end = LIFT_SEEN  # lifts and small doors, which are all indoors or in a wall
		_group(data.groups.get(name, "")).add_child(n)
		await _rest()


## Everything that opens or moves. A ship draws its own doors.
func _take_movers() -> void:
	for p: Dictionary in data.points:
		if p.moves:
			var m := {"node": null if hull else get_node(NodePath(p.name)), "spec": p, "open": 0.0, "goal": 0.0, "seconds": 0.0, "landings": []}
			_movers[p.name] = m
			_pose(m, 0.0)
			if p.kind == "lift" and absf(_v(p.travel).y) > 3.0:
				_light_car(m.node)
	_take_landings()


## Which lift each landing door (`door_lift*`) opens onto: the one with a floor nearest to it, as Place::landing in Rust.
func _take_landings() -> void:
	for door: String in _movers:
		if not door.begins_with("door_lift"):
			continue
		var at := _v(_movers[door].spec.at)
		var nearest := ""
		var far := INF
		for lift: String in _movers:
			var s: Dictionary = _movers[lift].spec
			if s.kind != "lift":
				continue
			for floor_at: Vector3 in [_v(s.origin), _v(s.origin) + _v(s.travel)]:
				if floor_at.distance_squared_to(at) < far:
					far = floor_at.distance_squared_to(at)
					nearest = lift
		if nearest != "":
			_movers[nearest].landings.append(door)


## The lamps of a shaft stay behind, and a car between two floors was black. This one rides along.
func _light_car(car: Node3D) -> void:
	var l := OmniLight3D.new()
	l.name = "CarLamp"
	l.position.y = 2.1
	l.light_color = Color(1.0, 0.87, 0.7)
	l.light_energy = 1.1
	l.light_size = 0.1
	l.light_specular = 0.3
	l.omni_range = 3.6
	l.distance_fade_enabled = true
	l.distance_fade_begin = 14.0
	l.distance_fade_length = 6.0
	car.add_child(l)


## False if light from `way`, a direction in the scene towards the light, cannot reach into the rooms at all.
func lets_in(way: Vector3) -> bool:
	return openings.is_empty() or openings.any(func(o: Vector3) -> bool: return (global_basis * o).dot(way) > 0.0)


func _keep_inside(n: Node3D) -> void:
	n.visible = _inside_shown
	_inside.append(n)


func _is_mover(name: String) -> bool:
	return data.points.any(func(p: Dictionary) -> bool: return p.moves and p.name == name)


func _pose(m: Dictionary, open: float) -> void:
	m.open = open
	var s: Dictionary = m.spec
	# A lift keeps to the server's steady pace, or whoever rides it floats over its floor or sinks through it.
	var e := open if s.kind == "lift" else smoothstep(0.0, 1.0, open)
	if m.node == null:  # the ship draws its own doors
		hull.set_group(StringName(s.name), e)
		return
	m.node.transform = Transform3D(Basis(Vector3.UP, deg_to_rad(s.yaw + s.turn * e)),
		_v(s.origin) + _v(s.travel) * e)


func _light(l: Dictionary) -> void:
	var n: Light3D
	if l.spot == null:
		n = OmniLight3D.new()
		n.omni_range = l.range
	else:
		n = SpotLight3D.new()
		n.spot_range = l.range
		n.spot_angle = l.spot
		if l.spot > 60.0:  # a wide lamp's shadows are coarse towards its edge, and fell down walls in steps
			n.shadow_blur = 2.0
	n.position = _v(l.at)
	n.light_color = Color(l.color as String)
	n.light_energy = l.energy
	n.shadow_enabled = l.shadow
	n.distance_fade_enabled = true
	n.distance_fade_begin = l.far
	n.distance_fade_shadow = l.far * 0.5
	# A ship's rooms have their own lamps. Lamps out here would shine in through the hull, and somebody walking about
	# aboard would make each of them draw everything in its reach again, every frame.
	# The player's own head, which only its shadow shows, is on a layer of its own there too.
	n.light_cull_mask &= ~(ShipModel.INSIDE_LAYER | OWN_HEAD_LAYER)
	n.shadow_caster_mask = ~(ShipModel.INSIDE_LAYER | ShipModel.DETAIL_LAYER | ShipModel.OWN_HULL_LAYER)
	if _indoors(n.position):
		_keep_inside(n)
		n.shadow_caster_mask &= ~HULL_LAYER  # behind the walls
		n.light_cull_mask &= ~HULL_LAYER  # or a station's turning wheel would wake the lamp every frame
	if l.shadow:
		n.shadow_caster_mask &= ~SHUT_LAYER
	_group(l.get("group", "")).add_child(n)
	_lamps.append([n, l.shadow])
	if l.spot != null:
		var aim := _v(l.aim).normalized()
		n.basis = Basis.looking_at(aim, Vector3.RIGHT if absf(aim.y) > 0.9 else Vector3.UP)


## The even light of a room, as if from every wall. Some rooms were made with so little that whatever no lamp reaches was
## black, so the darkest get the most added, and a well-lit one nothing. They keep their order.
static func fill(color: Color, energy: float) -> float:
	var bright := color.srgb_to_linear().get_luminance()
	if bright <= 0.0:
		return energy
	return maxf(energy, (bright * energy * 0.5 + FILL) / bright)


func _probe(p: Dictionary) -> void:
	var n := ReflectionProbe.new()
	n.position = _v(p.at)
	n.size = _v(p.size)
	if p.interior:  # past the walls, or the sky's light fades in along them
		n.size += Vector3.ONE * 2.0
		n.blend_distance = 0.5
		n.reflection_mask &= ~HULL_LAYER
	n.interior = p.interior
	n.box_projection = true
	n.max_distance = 400.0
	n.ambient_mode = ReflectionProbe.AMBIENT_COLOR
	n.ambient_color = Color(p.ambient as String)
	n.ambient_color_energy = fill(Color(p.ambient as String), p.energy) if p.interior else float(p.energy)
	n.set_meta("y", n.position.y)
	Mirrors.keep(n)
	add_child(n)
	_reflections.append(n)


func _solids() -> void:
	for c: Dictionary in data.colliders:
		var body := StaticBody3D.new()
		var shape := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = _v(c.half) * 2.0
		shape.shape = box
		body.add_child(shape)
		body.quaternion = Quaternion(c.rot[0], c.rot[1], c.rot[2], c.rot[3])
		body.position = _v(c.at)
		if c.point == "":
			add_child(body)
		else:
			var n: Node3D = _movers[c.point].node
			n.add_child(body)
			body.transform = n.transform.affine_inverse() * body.transform


## Lets go of a place's own models once nobody shows it. Kits are shared, so they stay.
static func forget(of: String) -> void:
	_kits.erase(of)


static func _q(a: Array) -> Quaternion:
	return Quaternion(a[0], a[1], a[2], a[3])


static func _v(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

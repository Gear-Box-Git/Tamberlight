class_name VfxRoot
extends Node3D
## Flight effects for every ship, and what weather, knocks and doors do that can be seen. Add one to the main
## scene, beside `world` and `entities`: it finds them and the `Game` autoload by itself.
## When a ship's model is ready, call `fit(id, model)` so flames come out of the real nozzles.

## Metres within which a ship's effects change every frame.
const FULL_RATE := 120.0
const SETTINGS := "res://ui/settings/quality.gd"
## Seconds between two of the server's reports.
const REPORT := 1.0 / 15.0
## How freely each moon gives up dust. Sill is ice with a crust; its powder is thin.
const LOOSE := {2: 1.0, 3: 0.5, 4: 0.8}
## A swept pad or street still has a little on it.
const SWEPT := 0.35
## Speed taken away at once, m/s, that shows as sparks and as dust.
const KNOCK := 0.8
## Metres between two reports that no flight explains.
const FAR_STEP := 60.0
## A ship lower than this may be over a pad or a street, metres.
const NEAR_PLACE := 1200.0
## The most boxes shaders/rooms.gdshaderinc holds, and what is added for the walls, metres.
const ROOMS := 8
const WALL := 0.35
## Wind this fast past the eyes is flying, not weather, m/s.
const FLYING := 25.0
## Haze low down over a moon, per kilometre, and how fast the dust in it thins upwards, km. The same as
## world/atmosphere.gdshaderinc, whose haze is drawn before anything see-through.
const HAZE_DUST := 0.120
const HAZE_AIR := 0.0029
const HAZE_TOP := 2.0

static var current: VfxRoot

## 0 low to 3 ultra, for ships here now and ships still to come.
var quality := 2
var ships: Dictionary[int, ShipVfx] = {}
var steps := FootVfx.new()
var bursts := BurstVfx.new()
var wind := WindVfx.new()
## What ShipVfx reads, made once for each report.
var _flat: Dictionary[int, Dictionary] = {}
var _waited: Dictionary[int, float] = {}  # seconds since each ship's last update
var _frame := 0
var _moves: Dictionary[int, Move] = {}
var _leaving: Array[ShipVfx] = []
## What each person carries, and when each thing appeared.
var _held: Dictionary[int, int] = {}
var _since: Dictionary[int, float] = {}
## By the place's instance id.
var _floors: Dictionary[int, Array] = {}
var _origin: Array = []
var _hidden := false
var _game: Node


## How one ship moved between its last two reports.
class Move:
	var frame: Variant
	var pos := Vector3.ZERO
	var vel := Vector3.ZERO
	var spin := Vector3.ZERO
	var at := 0.0
	var push := Vector3.ZERO
	var turn := Vector3.ZERO
	var knocked := 0.0
	var travel := false
	## The floor below, looked for a few times a second.
	var ground := {}
	var looked := -1.0


func _enter_tree() -> void:
	current = self


func _exit_tree() -> void:
	if current == self:
		current = null


func _ready() -> void:
	add_child(steps)
	add_child(bursts)
	add_child(wind)
	add_child(DamperThreads.new())
	_follow_settings()
	listen_to(get_node_or_null("/root/Game"))


func listen_to(game: Node) -> void:
	_game = game
	if game == null:
		return
	game.connect("spawned", func(id: int, info: Dictionary) -> void:
		_remove(id)
		_since[id] = _now()
		if info.get("kind", {}).get("type") == "Ship":
			_add(id))
	game.connect("despawned", func(id: int) -> void:
		_remove(id)
		_forget_floors())
	game.connect("state_changed", _on_state)
	if game.has_signal("connected"):
		game.connect("connected", func(_you: int) -> void:
			var camera := get_viewport().get_camera_3d()
			if camera and VfxFirstUse.wanted():
				camera.add_child(VfxFirstUse.new()))
	game.connect("disconnected", func(_why: Variant) -> void:
		for id: int in ships.keys():
			_remove(id)
		for v in _leaving:
			v.queue_free()
		_leaving.clear()
		_held.clear()
		_since.clear()
		bursts.forget()
		steps.forget()
		_forget_floors())
	if game.has_signal("event"):
		game.connect("event", _on_event)
	if game.has_signal("origin_moved"):
		game.connect("origin_moved", _on_origin_moved)


## The player's "effects" setting. Looked up by path so effects still run without the interface.
func _follow_settings() -> void:
	if ResourceLoader.exists(SETTINGS):
		var settings: GDScript = load(SETTINGS)
		settings.call("follow", self, func() -> void: set_quality(int(settings.call("level", "effects"))))


## Uses the engine_*, panel_* and hull shapes of the finished model instead of the built-in Tern ones.
func fit(id: int, model: Node3D) -> void:
	if ships.has(id) and ships[id].model() != model:
		ships[id].setup(model)


func set_quality(level: int) -> void:
	quality = clampi(level, 0, 3)
	for id: int in ships:
		ships[id].quality = quality


func _add(id: int) -> void:
	var v := ShipVfx.new()
	add_child(v)
	# Entities hears of a ship first, and has its model ready by now.
	var model: Node3D = _stage("ships").get(id)
	if model == null:
		model = Node3D.new()
		v.add_child(model)
	v.quality = quality
	v.setup(model)
	ships[id] = v
	_flat[id] = {}
	_moves[id] = Move.new()


func _remove(id: int) -> void:
	_held.erase(id)
	_since.erase(id)
	if ships.has(id):
		ships[id].let_go()
		_leaving.append(ships[id])
		ships.erase(id)
		_flat.erase(id)
		_waited.erase(id)
		_moves.erase(id)


func _process(dt: float) -> void:
	var camera := get_viewport().get_camera_3d()
	_frame += 1
	for id: int in ships:
		var v := ships[id]
		var m := _moves[id]
		# Most ships stand about with nothing burning.
		if m.push == Vector3.ZERO and m.turn == Vector3.ZERO and not ShipVfx.shows(_flat[id]) and v.is_idle():
			v.resting = true
			continue
		var at: Transform3D = _game.call("transform_of", id)
		v.global_transform = at
		_waited[id] = _waited.get(id, 0.0) + dt
		var every := frames_between(camera.global_position.distance_to(at.origin)) if camera else 1
		if (_frame + id) % every != 0:
			continue
		var state := _flat[id].duplicate()
		_set_scene(state, m, at)
		state["rcs_translate"] = m.push
		state["rcs_rotate"] = m.turn
		v.update(state, _waited[id])
		if camera:
			v.haze = haze_between(camera.global_position, at.origin)
		_ease(m, _waited[id])
		_waited[id] = 0.0
	for v: ShipVfx in _leaving.duplicate():
		v.update({}, dt)
		if v.is_idle():
			_leaving.erase(v)
			v.queue_free()
	_blow(dt)
	_keep_out_of_rooms()


## Flames far away move with their ship every frame but change less often. In a fight of 22 ships, that is most of them.
static func frames_between(away: float) -> int:
	return 1 if away < FULL_RATE else 2 if away < FULL_RATE * 3.0 else 4


## Turns what `Game` sends into what ShipVfx reads: one flat dictionary, velocity in ship axes.
static func ship_state(state: Dictionary) -> Dictionary:
	var out: Dictionary = {}
	if state.get("ship") is Dictionary:
		out = state["ship"].duplicate()
	for key: String in ["air_density", "height", "speed"]:
		if state.has(key):
			out[key] = state[key]
	# A number that is not one arrives as null, and once in a smoothed value it would never leave.
	for key: String in ["air_density", "height", "speed", "throttle", "lift", "gear", "panels", "skin_temp"]:
		if out.has(key) and not (out[key] is int or out[key] is float and is_finite(out[key])):
			out.erase(key)
	var pose: Variant = state.get("pose")
	var vel: Variant = state.get("vel")
	if pose is Dictionary and vel is Dictionary and pose.has("rot") and vel.has("linear"):
		out["velocity"] = _turn(pose["rot"]).inverse() * _axes(vel["linear"])
	return out


# --- the world round a ship ------------------------------------------------

func _world() -> Dictionary:
	var world: Variant = get_parent().get("world") if get_parent() else null
	return world.get("surroundings") if world is Node3D else {}


func _stage(what: String) -> Dictionary:
	var stage: Variant = get_parent().get("entities") if get_parent() else null
	return stage.get(what) if stage is Node else {}


## Up at a drawn point: away from the moon below. Only at a moon's pole, and in a place, is it +Y.
func up_at(at: Vector3) -> Vector3:
	var around := _world()
	if not around.has("planet_center"):
		return Vector3.UP
	var up: Vector3 = at - (get_parent().get("world") as Node3D).global_position - around["planet_center"]
	return up.normalized() if up.is_finite() and up.length_squared() > 1.0 else Vector3.UP


func ground_colour() -> Color:
	return World.LOOKS.get(_world().get("planet", 2), World.LOOKS[2])["sand"]


## How thick the moon's haze is on the way from a camera to something, per metre. Dust, flames and sparks fade by
## it, or a ship lost in a storm would still be given away by its engines.
func haze_between(eye: Vector3, at: Vector3) -> float:
	var around := _world()
	if not around.has("air_thickness"):
		return 0.0
	var away := maxf(eye.distance_to(at) * 0.001, 0.001)
	var dust: float = around["dust"]
	var from: float = around["altitude"] * 0.001
	var to: float = from + (at - eye).dot(up_at(eye)) * 0.001
	var low := (1.0 - dust) * (1.0 - smoothstep(3.0, 15.0, from))
	var far := maxf(away - 4.0, 0.0)
	var path := away - low * (0.92 * away * exp(-away / 1.2) + 0.6 * far * far / (far + 3.0))
	var top: float = around["scale_height"] * 0.001
	var air := HAZE_AIR * away * _mean_density(from / top, to / top)
	var thick := HAZE_DUST * path * _mean_density(from / HAZE_TOP, to / HAZE_TOP)
	if dust > 0.0:
		var storm: Dictionary = World.STORMS[around.get("storm_kind", 0)]
		var high: float = float(around.get("storm_top", 9000.0)) * 0.00055
		thick += HAZE_DUST * (storm.gain - 1.0) * dust * dust * dust * away * _mean_density(from / high, to / high)
	return around["air_thickness"] * (thick + air) / away * 0.001


## Mean of exp(-h) between two heights.
static func _mean_density(a: float, b: float) -> float:
	a = maxf(a, -1.0)
	b = maxf(b, -1.0)
	return exp(-a) if absf(b - a) < 0.01 else (exp(-a) - exp(-b)) / (b - a)


## 1 by day, and next to nothing at night.
func _daylight(up: Vector3) -> float:
	var sun: Vector3 = _world().get("sun_direction", up)
	return lerpf(0.015, 1.0, smoothstep(-0.12, 0.25, sun.dot(up)))


## What is under a ship, for its dust: which way is up, and the ground's height, colour and looseness.
func _set_scene(state: Dictionary, move: Move, at: Transform3D) -> void:
	var around := _world()
	if not around.has("planet") or float(state.get("air_density", 0.0)) <= 0.0:
		return
	state["up"] = up_at(at.origin)
	state["daylight"] = _daylight(state["up"])
	state["wind"] = _axes(around.get("wind", Vector3.ZERO))
	state["ground_colour"] = ground_colour()
	state["dusty"] = LOOSE.get(around["planet"], 1.0)
	if float(state.get("height", INF)) > NEAR_PLACE:
		return
	if _now() - move.looked > 0.25:
		move.looked = _now()
		move.ground = floor_under(at.origin, ShipVfx.DUST_CEILING * 5.0)
	if move.ground.has("height"):
		state["height"] = minf(state.get("height", INF), move.ground["height"])
		state["dusty"] = 0.0 if move.ground["indoors"] else SWEPT


## The floor of a built place below a drawn point: `height` of the point above it and whether it is `indoors`.
## Empty over open ground.
func floor_under(at: Vector3, reach: float) -> Dictionary:
	var out := {}
	for id: int in _stage("places"):
		var place: Place = _stage("places")[id]
		if not is_instance_valid(place) or not place.is_inside_tree():
			continue
		var p := place.global_transform.affine_inverse() * at
		if p.length() > NEAR_PLACE:
			continue
		for f: Array in _floors_of(place):
			var gap: float = p.y - f[2]
			if gap < -0.3 or gap > minf(reach, out.get("height", INF)):
				continue
			var q: Vector2 = (Vector2(p.x, p.z) - f[0]).rotated(f[3])
			if absf(q.x) <= f[1].x and absf(q.y) <= f[1].y:
				out = {"height": gap, "indoors": place.is_indoors(at)}
	return out


## Level tops big enough to set something down on: middle, half size, height and turn.
func _floors_of(place: Place) -> Array:
	var key := place.get_instance_id()
	if not _floors.has(key):
		var all := []
		for c: Dictionary in place.data.get("colliders", []):
			var turn := Quaternion(c.rot[0], c.rot[1], c.rot[2], c.rot[3])
			if c.point == "" and absf(turn.x) + absf(turn.z) < 0.01 and minf(c.half[0], c.half[2]) > 1.5:
				all.append([Vector2(c.at[0], c.at[2]), Vector2(c.half[0], c.half[2]), c.at[1] + c.half[1], turn.get_euler().y])
		_floors[key] = all
	return _floors[key]


func _forget_floors() -> void:
	for place: int in _floors.keys():
		if not is_instance_id_valid(place):
			_floors.erase(place)


# --- what can be seen in how a ship moves ----------------------------------

func _on_state(id: int, state: Dictionary) -> void:
	if ships.has(id):
		_flat[id] = ship_state(state)
		_read_move(id, state)
	elif state.get("person") is Dictionary:
		var carrying: Variant = state["person"].get("carrying")
		if carrying == null and _held.has(id):
			_set_down(_held[id])
			_held.erase(id)
		elif carrying != null:
			_held[id] = carrying


## The server does not send the small thrusters or what a ship runs into. Both show in how its speed changes.
func _read_move(id: int, state: Dictionary) -> void:
	var m := _moves[id]
	if not state.get("vel") is Dictionary or not state.get("ship") is Dictionary or not state.get("pose") is Dictionary:
		return
	var turn := _turn(state["pose"]["rot"])
	var frame: Variant = state["pose"].get("frame")
	var vel := _axes(state["vel"]["linear"])
	var spin := _axes(state["vel"].get("angular", Vector3.ZERO))
	var pos := _axes(state["pose"].get("pos", Vector3.ZERO))
	# Reports come evenly, however unevenly they are read.
	var gone := maxf(roundf((_now() - m.at) / REPORT), 1.0) * REPORT
	var change := vel - m.vel
	# A frame is a name or a dictionary, and those two cannot be compared.
	var same: bool = m.at > 0.0 and typeof(frame) == typeof(m.frame) and frame == m.frame and gone < 0.5
	# Nor did it fly there if it was somewhere else altogether: a crossing, or a ship put back on its pad.
	same = same and pos.distance_to(m.pos) < FAR_STEP + 3.0 * gone * maxf(vel.length(), m.vel.length())
	var twist := turn.inverse() * (spin - m.spin) / gone
	m.frame = frame
	m.pos = pos
	m.vel = vel
	m.spin = spin
	m.at = _now()
	if not same:
		m.push = Vector3.ZERO
		m.turn = Vector3.ZERO
		return
	var ship := _flat[id]
	# A long burn starts and stops as sharply as a knock.
	var burn := m.travel or str(ship.get("mode")) == "Travel"
	m.travel = str(ship.get("mode")) == "Travel"
	if not burn and _knock(id, turn, m, change, gone):
		return
	var push := turn.inverse() * change / gone
	# Engines, wings and weight speed a ship up as well.
	if float(ship.get("lift", 0.0)) > 0.02 or float(ship.get("height", INF)) < 3.0e5:
		push = Vector3.ZERO
	if float(ship.get("throttle", 0.0)) > 0.01 or str(ship.get("mode")) == "Travel":
		push.z = 0.0
	if float(ship.get("air_density", 0.0)) > 0.3 and float(ship.get("speed", 0.0)) > 60.0:
		twist = Vector3.ZERO # it steers with its flaps
	m.push = _worth(push / 8.0)
	m.turn = _worth(twist / 0.8)


static func _worth(v: Vector3) -> Vector3:
	return Vector3.ZERO if v.length() < 0.12 else v.clampf(-1.0, 1.0)


func _ease(m: Move, dt: float) -> void:
	if _now() - m.at > REPORT * 3.0:
		m.push = m.push.lerp(Vector3.ZERO, minf(dt * 8.0, 1.0))
		m.turn = m.turn.lerp(Vector3.ZERO, minf(dt * 8.0, 1.0))
		if m.push.length() + m.turn.length() < 0.01:
			m.push = Vector3.ZERO
			m.turn = Vector3.ZERO


## A wall takes away all the speed towards it at once and gives a little back. Nothing else a ship meets does.
func _knock(id: int, turn: Quaternion, m: Move, change: Vector3, gone: float) -> bool:
	var size := change.length()
	# Quicker than any engine could do it.
	if size < KNOCK + 12.0 * gone or size > 80.0:
		return false
	var out := change / size
	var back := m.vel.dot(out)
	if back < -0.05 or back > size * 0.35 + 0.1:
		return false
	if _now() - m.knocked < 0.4:
		return true
	m.knocked = _now()
	var at: Transform3D = _game.call("transform_of", id)
	# Speeds are in the axes of the frame, positions in drawn ones. They differ only for a ship in another's frame.
	var away := at.basis * (turn.inverse() * out)
	var ship := _flat[id]
	var hard := smoothstep(KNOCK, 8.0, size)
	var spot := ships[id].touching(at.basis.inverse() * -away)
	var on := at * spot
	bursts.haze = _haze_at(on)
	var falls := up_at(on) * -6.0 if _world().has("planet") else Vector3.ZERO
	var on_legs := float(ship.get("gear", 0.0)) > 0.5 and (at.basis.inverse() * away).y > 0.7
	if not on_legs:
		bursts.sparks(on, away, 0.3 + hard, falls, _place_of.bind(id))
	if float(ship.get("air_density", 0.0)) > 0.02 and _world().has("planet"):
		bursts.dust(on, away, (4.0 if on_legs else 1.6) * ships[id].reach, 0.35 + 0.65 * hard, ground_colour())
	return true


## Two ships ran into each other: sparks between them, once. ShipKnocks finds it out.
func ships_met(a: int, b: int, into: float) -> void:
	if not ships.has(a) or not ships.has(b) or _now() - maxf(_moves[a].knocked, _moves[b].knocked) < 0.4:
		return
	_moves[a].knocked = _now()
	_moves[b].knocked = _now()
	var at: Transform3D = _game.call("transform_of", a)
	var other: Transform3D = _game.call("transform_of", b)
	var away := (at.origin - other.origin).normalized()
	var on := (at * ships[a].touching(at.basis.inverse() * -away) + other * ships[b].touching(other.basis.inverse() * away)) * 0.5
	bursts.haze = _haze_at(on)
	bursts.sparks(on, away, 0.3 + smoothstep(0.3, 8.0, into), up_at(on) * -6.0 if _world().has("planet") else Vector3.ZERO, _place_of.bind(a))


# --- people, crates and doors ----------------------------------------------

## A crate let go out of doors, on something that has dust to give.
func _set_down(crate: int) -> void:
	if not _stage("crates").has(crate) or not _world().has("planet") or float(_world().get("air_density", 0.0)) < 0.02:
		return
	if int(_game.call("ship_of", crate)) >= 0:
		return
	var at: Vector3 = _stage("crates")[crate].global_position
	var below := floor_under(at + up_at(at) * 0.5, 2.0)
	if below.get("indoors", false):
		return
	bursts.haze = _haze_at(at)
	bursts.dust(at, up_at(at), 1.1, 0.5 if below.is_empty() else 0.15, ground_colour())


func _place_of(id: int) -> Vector3:
	return (_game.call("transform_of", id) as Transform3D).origin


func _haze_at(at: Vector3) -> float:
	var camera := get_viewport().get_camera_3d()
	return haze_between(camera.global_position, at) if camera else 0.0


func _on_event(e: Dictionary) -> void:
	if e.get("type") == "PointChanged" and ships.has(e["target"]) and float(e["open"]) > 0.5:
		# Straight after a ship appears the server repeats which of its doors stand open.
		if _now() - _since.get(e["target"], 0.0) > 1.0:
			_vent(e["target"], e["point"])


## The air in the lock leaves as the door opens on nothing.
func _vent(id: int, door: String) -> void:
	var model: ShipModel = _stage("ships").get(id)
	if model == null or float(_flat[id].get("air_density", 0.0)) > 0.005:
		return
	var d := model.data.door(door)
	var place := way_out(model.data, d)
	if place == Transform3D():
		return
	var at: Transform3D = _game.call("transform_of", id)
	if floor_under(at * place.origin, 20.0).get("indoors", false):
		return
	bursts.haze = 0.0
	bursts.air(at * place.origin, at.basis * place.basis.y, clampf(sqrt(d.size[0] * d.size[1]) * 0.7, 0.6, 3.0), _place_of.bind(id))


## The middle of a ship's outer door, +Y leading out. Identity for a door between rooms. A door away from the
## walls is a hatch or ramp in the floor.
static func way_out(data: ShipData, d: Dictionary) -> Transform3D:
	if d.is_empty() or not "outside" in d.joins:
		return Transform3D()
	var room := data.room(d.joins[0] if d.joins[1] == "outside" else d.joins[1])
	if room.is_empty():
		return Transform3D()
	var pos: Vector3 = d.pos
	var out := Vector3.ZERO
	var most := -0.8
	for axis: int in [0, 2]:
		for side: float in [-1.0, 1.0]:
			var beyond: float = side * (pos[axis] - (room.max if side > 0.0 else room.min)[axis])
			if beyond > most:
				most = beyond
				out = Vector3.ZERO
				out[axis] = side
	if out == Vector3.ZERO:
		return Transform3D(ShipVfx._level(Vector3.DOWN), pos + Vector3.DOWN * 0.2)
	return Transform3D(ShipVfx._level(out), pos + Vector3.UP * d.size[1] * 0.5 + out * 0.2)


# --- the camera ------------------------------------------------------------

func _aboard() -> ShipModel:
	var models := _stage("ships")
	for id: int in models:
		if is_instance_valid(models[id]) and models[id].is_aboard():
			return models[id]
	return null


## The rooms nearest the camera, for every effect that could reach into them.
func _keep_out_of_rooms() -> void:
	var model := _aboard()
	var camera := get_viewport().get_camera_3d()
	if model == null or camera == null:
		if _hidden:
			_hidden = false
			_tell_all(0, Transform3D(), PackedVector3Array(), PackedVector3Array())
		return
	_hidden = true
	var into := model.global_transform.affine_inverse()
	var boxes := rooms_near(model.data, into * camera.global_position)
	_tell_all(boxes[0].size(), into, boxes[0], boxes[1])


func _tell_all(count: int, into: Transform3D, low: PackedVector3Array, high: PackedVector3Array) -> void:
	for id: int in ships:
		ships[id].keep_out_of(count, into, low, high)
	for v in _leaving:
		v.keep_out_of(count, into, low, high)
	for m in wind.materials() + bursts.materials():
		VfxKit.keep_out_of(m, count, into, low, high)
		VfxKit.over_glass(m, count == 0)


static func rooms_near(data: ShipData, eye: Vector3) -> Array[PackedVector3Array]:
	var boxes: Array = data.rooms.map(func(r: Dictionary) -> AABB: return AABB(r.min, r.max - r.min))
	var gap := func(b: AABB) -> float: return eye.clamp(b.position, b.end).distance_squared_to(eye)
	boxes.sort_custom(func(a: AABB, b: AABB) -> bool: return gap.call(a) < gap.call(b))
	if boxes.size() > ROOMS:
		boxes.resize(ROOMS)
	var low := PackedVector3Array()
	var high := PackedVector3Array()
	for b: AABB in boxes:
		# A canopy can stand out beyond the room it belongs to, with the pilot's head in it.
		if low.is_empty():
			b = b.expand(eye)
		b = b.grow(WALL)
		low.append(b.position)
		high.append(b.end)
	return [low, high]


## Blown dust round whoever is looking.
func _blow(dt: float) -> void:
	var camera := get_viewport().get_camera_3d()
	var around := _world()
	if camera == null or not around.has("planet") or float(around.get("air_density", 0.0)) < 0.02:
		wind.blow(dt, camera.global_position if camera else Vector3.ZERO, null, Vector3.UP, Vector3.ZERO, 0.0, Color.WHITE)
		return
	var eye := camera.global_position
	var up := up_at(eye)
	var blowing := _axes(around.get("wind", Vector3.ZERO))
	var dust := float(around.get("dust", 0.0))
	var want := WindVfx.strength(blowing.length(), dust, LOOSE.get(around["planet"], 1.0))
	var feet: Variant = null
	var model := _aboard()
	if model:
		var id: int = _stage("ships").find_key(model)
		if float(_flat[id].get("speed", 0.0)) > FLYING:
			want = 0.0
		elif float(_flat[id].get("height", INF)) < 30.0:
			feet = model.global_position - up * float(_flat[id]["height"])
	elif want > 0.0:
		var below := floor_under(eye, 4.0)
		if below.get("indoors", false):
			want = 0.0
		feet = _feet(eye, up, below)
	var kind: int = around.get("storm_kind", 0)
	wind.blow(dt, eye, feet, up, blowing, want, ground_colour().lerp(World.STORMS[kind].near, smoothstep(0.1, 0.6, dust)), dust if kind == 2 else 0.0,
			World.storm_light(around) * dust, _axes(_lean()) if want > 0.0 else Vector3.ZERO)


func _lean() -> Vector3:
	var world: Variant = get_parent().get("world") if get_parent() else null
	return world.ground_lean() if world is World else Vector3.ZERO


## The ground under a camera on foot: a floor, or where its own person stands.
func _feet(eye: Vector3, up: Vector3, below: Dictionary) -> Variant:
	if below.has("height"):
		return eye - up * below["height"]
	var people := _stage("people")
	for id: int in people:
		var at: Vector3 = people[id].global_position
		if at.distance_squared_to(eye) < 36.0:
			return at
	return null


# --- moving the world ------------------------------------------------------

## The world is drawn from a new middle. Within one frame everything in the air moves with it. Another frame has
## other axes, and nothing raised before belongs there.
func _on_origin_moved() -> void:
	var now: Array = _game.call("true_place", Vector3.ZERO)
	var was := _origin
	_origin = now
	if was.is_empty() or was[0] != now[0]:
		for id: int in ships:
			ships[id].forget_dust()
		for v in _leaving:
			v.forget_dust()
		bursts.forget()
		steps.forget_puffs()
		return
	var by := Vector3(was[1] - now[1], was[2] - now[2], was[3] - now[3])
	for id: int in ships:
		ships[id].shift_origin(by)
	for v in _leaving:
		v.global_position += by
		v.shift_origin(by)
	bursts.shift_origin(by)
	steps.shift_origin(by)
	wind.shift_origin(by)


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0


## Both read what the server sent, in which a number that is not one is null.
static func _turn(r: Variant) -> Quaternion:
	if r is Array:
		r = Quaternion(r[0], r[1], r[2], r[3]) if r.size() == 4 and not r.has(null) else Quaternion.IDENTITY
	return r.normalized() if r.is_finite() and r.length_squared() > 0.01 else Quaternion.IDENTITY


static func _axes(v: Variant) -> Vector3:
	if v is Array:
		v = Vector3(v[0], v[1], v[2]) if v.size() == 3 and not v.has(null) else Vector3.ZERO
	return v if v is Vector3 and v.is_finite() else Vector3.ZERO

class_name Residents
extends Node3D
## The people who live and work in a place: they stand about and walk their rounds. Only for show: they are not
## solid and the server does not know them. Where each one is depends only on the shared clock, so every
## player sees the same thing. Place adds one of these by itself; call Place.run_to(seconds) every frame.

const BODIES := "res://assets/character/"
const WEAR := {"work": "work_", "dray": "suit_dray_"}  ## What each outfit's files start with.
const ACCEL := 1.6  ## Metres per second, each second, when setting off and stopping.
const TURN := 1.0  ## Seconds to turn round on the spot.
const PUT_AWAY := 1.3  ## Seconds before they set off that their hands are empty again.
const NOTICES := 3.5  ## They look at you this near.
const NEAR := 90.0  ## People further than this are taken away again.
## By quality level: people indoors further than this cast no shadow. Someone who moves in a lamp's light makes it draw
## the shadows of its whole room again, every frame.
const SHADOWS: Array[float] = [0.0, 8.0, 12.0, INF]
const MOST: Array[int] = [8, 14, 20, 32]  ## How many of the nearest are drawn, by quality level.

var most := MOST[2]
var shadows := SHADOWS[2]
var _who: Array[Dictionary] = []
var _rooms: Place


func _init(place: Place) -> void:
	name = "Residents"
	_rooms = place
	for r: Dictionary in place.data.residents:
		_who.append({"spec": r, "plan": plan(r), "rig": null})


## Puts everyone where they are at `seconds`. `eye` is the camera, in the scene.
func run_to(seconds: float, eye: Vector3) -> void:
	var near := global_transform.affine_inverse() * eye if is_inside_tree() else eye
	for w in _who:
		w.pose = pose(w.plan, seconds)
		w.away = near.distance_to(w.pose.at)
		w.eye = near
	_who.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.away < b.away)
	var made := false
	for i in _who.size():
		var w := _who[i]
		# A little slack, so someone at the edge does not come and go.
		var wanted: bool = i < most and w.away < (NEAR + 10.0 if w.rig else NEAR)
		if wanted and w.rig == null and not made:  # loading a person takes a moment, so one a frame
			w.rig = _make(w)
			made = true
		elif not wanted and w.rig:
			w.rig.queue_free()
			w.rig = null
			w.erase("shade")
		if w.rig:
			_move(w)
			_shade(w, w.away < shadows or not _rooms._indoors(w.pose.at))


func count() -> int:
	return _who.filter(func(w: Dictionary) -> bool: return w.rig != null).size()


func _make(w: Dictionary) -> Node3D:
	if not ClassDB.class_exists("PersonRig"):  # no Rust library, as in some tests
		return null
	var rig: Node3D = ClassDB.instantiate("PersonRig")
	var body: String = "body_" + w.spec.body
	rig.set_ground_probe(_floor.bind(w))
	_move(w.merged({"rig": rig}, true))
	add_child(rig)
	if not rig.set_look(BODIES + body + ".glb", BODIES + WEAR[w.spec.wear] + body + ".glb", false):
		push_warning("resident: " + rig.get_error())
	rig.set_light_layer(Place.INDOOR_LAYER if _rooms._indoors(w.pose.at) else 1)
	dress(rig, w.spec.dye)
	PersonFace.wear(rig, body, hash(w.spec.stops))
	if w.plan.steps.any(func(s: Dictionary) -> bool: return s.get("doing") == Manners.Doing.READ):
		Manners.equip(rig, Manners.Doing.READ)
	return rig


func _move(w: Dictionary) -> void:
	var p: Dictionary = w.pose
	var yaw := 0.0
	var pitch := -0.04
	var stands := tilt(p.at) * Basis(Vector3.UP, p.yaw)
	var eye: Vector3 = stands.inverse() * (w.eye - p.at)
	if eye.length() < NOTICES and eye.z < 0.0:
		yaw = clampf(atan2(-eye.x, -eye.z), -1.1, 1.1)
		pitch = clampf(atan2(eye.y - 1.65, Vector2(eye.x, eye.z).length()), -0.4, 0.4)
	Manners.set_doing(w.rig, hash(w.spec.stops), p.get("doing", Manners.Doing.WAIT))
	w.rig.set_motion(p.at, stands, p.vel, 0, yaw, pitch)


func _shade(w: Dictionary, on: bool) -> void:
	if w.get("shade") == on:
		return
	w.shade = on
	for m: MeshInstance3D in w.rig.find_children("*", "MeshInstance3D", true, false):
		if not m.has_meta("no_shadow"):
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if on else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## On a turning wheel the way up changes as people walk along it. `round` is how far the axle is over the floor.
func tilt(at: Vector3) -> Basis:
	var r: float = _rooms.data.get("round", 0.0)
	return Basis(Vector3.RIGHT, -atan2(at.z, r - at.y)) if r > 0.0 else Basis.IDENTITY


## The floor is flat for a step round the person, and wherever their feet are.
func _floor(from: Vector3, delta: Vector3, w: Dictionary) -> Dictionary:
	var up := tilt(w.pose.at).y
	var over := (from - (w.pose.at as Vector3)).dot(up)
	var fall := delta.dot(up)
	if fall >= 0.0 or over < 0.0 or over + fall > 0.0:
		return {}
	return {"position": from - delta * (over / fall), "normal": up}


static var _paint: Dictionary = {}


## Everyone wears one of two outfits, so dye the cloth. Small parts cast no shadow: every lamp that
## casts one would draw them all again.
static func dress(rig: Node3D, dye: String) -> void:
	for m: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
		for i in m.mesh.get_surface_count():
			var old := m.mesh.surface_get_material(i) as BaseMaterial3D
			if old == null:
				continue
			if i == 0 and old.resource_name in ["eyes", "brows", "lashes", "hair", "skin_hands", "suit_visor"]:
				m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				m.set_meta("no_shadow", true)
			if old.resource_name != "suit":
				continue
			var key := [old, dye]
			if not _paint.has(key):
				var dyed := old.duplicate() as BaseMaterial3D
				dyed.albedo_color = Color(dye)
				_paint[key] = dyed
			m.set_surface_override_material(i, _paint[key])


# ---- where people are, worked out from the clock ----------------------------

## A round: a list of steps {kind, start, seconds, ...} that repeats every `lap` seconds.
static func plan(r: Dictionary) -> Dictionary:
	var stops: Array = r.stops
	var order: Array = range(stops.size()) + range(stops.size() - 2, -1, -1)  # there and back
	var steps: Array[Dictionary] = []
	var t := 0.0
	var line: Array[Vector3] = [_at(stops[0])]
	if stops.size() == 1:
		steps.append({"kind": "stand", "start": 0.0, "seconds": 60.0, "at": line[0], "yaw": deg_to_rad(stops[0][4]), "doing": Manners.Doing.READ})
		return {"steps": steps, "lap": 60.0, "phase": fposmod(line[0].x * 7.3 + line[0].z * 3.1, 60.0)}
	var facing := deg_to_rad(stops[0][4])
	for k in range(order.size()):
		var s: Array = stops[order[k]]
		var here := _at(s)
		if k > 0:
			line.append(here)
			if s[3] <= 0.0:
				continue
			# Turn to face the way, walk it, turn to face what they came for.
			var walk := _walk(line, r.speed)
			steps.append({"kind": "turn", "start": t, "seconds": TURN, "at": line[0], "from": facing, "to": _way(walk, 0.0)})
			t += TURN
			walk.start = t
			steps.append(walk)
			t += walk.seconds
			facing = deg_to_rad(s[4])
			steps.append({"kind": "turn", "start": t, "seconds": TURN, "at": here, "from": _way(walk, walk.length), "to": facing})
			t += TURN
			line = [here]
		if k < order.size() - 1:  # the last stop is the first again
			steps.append({"kind": "stand", "start": t, "seconds": float(s[3]), "at": here, "yaw": facing,
				"doing": Manners.Doing.READ if (order[k] + int(absf(here.x))) % 2 == 0 else Manners.Doing.WAIT})
			t += float(s[3])
	return {"steps": steps, "lap": t, "phase": fposmod(steps[0].at.x * 7.3 + steps[0].at.z * 3.1, t)}


## Where someone is at `seconds`: {at, yaw, vel}, in the place's own frame.
static func pose(p: Dictionary, seconds: float) -> Dictionary:
	var t := fposmod(seconds + float(p.phase), p.lap)
	var step: Dictionary = p.steps[-1]
	for s: Dictionary in p.steps:
		if t < s.start + s.seconds:
			step = s
			break
	var u: float = t - step.start
	match step.kind:
		"stand":
			# Whatever they took out is away before they go on.
			var busy: bool = p.steps.size() == 1 or step.seconds - u > PUT_AWAY
			return {"at": step.at, "yaw": step.yaw, "vel": Vector3.ZERO, "doing": step.doing if busy else Manners.Doing.WAIT}
		"turn":
			return {"at": step.at, "yaw": lerp_angle(step.from, step.to, smoothstep(0.0, step.seconds, u)), "vel": Vector3.ZERO}
	var gone := _gone(step, u)
	var ahead := _along(step.line, gone.x + 0.02) - _along(step.line, gone.x - 0.02)
	return {"at": _along(step.line, gone.x), "yaw": _way(step, gone.x), "vel": ahead.normalized() * gone.y}


static func _at(stop: Array) -> Vector3:
	return Vector3(stop[0], stop[1], stop[2])


static func _walk(line: Array[Vector3], speed: float) -> Dictionary:
	var length := 0.0
	for i in line.size() - 1:
		length += line[i].distance_to(line[i + 1])
	var top := minf(speed, sqrt(length * ACCEL))
	return {"kind": "walk", "line": line, "length": length, "top": top, "seconds": length / top + top / ACCEL}


## Distance gone (x) and speed (y), `u` seconds into a walk.
static func _gone(w: Dictionary, u: float) -> Vector2:
	var ramp: float = w.top / ACCEL
	var left: float = w.seconds - u
	if u < ramp:
		return Vector2(0.5 * ACCEL * u * u, ACCEL * u)
	if left < ramp:
		return Vector2(w.length - 0.5 * ACCEL * left * left, ACCEL * maxf(left, 0.0))
	return Vector2(w.top * (u - ramp * 0.5), w.top)


static func _along(line: Array, d: float) -> Vector3:
	d = maxf(d, 0.0)
	for i in line.size() - 1:
		var part: float = line[i].distance_to(line[i + 1])
		if d <= part:
			return line[i].lerp(line[i + 1], d / part)
		d -= part
	return line[-1]


## The way someone faces `d` metres into a walk. Looks a little ahead and behind, so corners are rounded.
static func _way(w: Dictionary, d: float) -> float:
	var v: Vector3 = _along(w.line, d + 0.5) - _along(w.line, d - 0.5)
	return atan2(-v.x, -v.z)

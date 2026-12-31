class_name ShipKnocks
extends SoundPart
## Touchdown, scrapes and blows of every ship, worked out from how the server says it moves. Of the
## ship the player is in also its small thrusters, dust on the hull, the pilot's levers and the cautions.

## Seconds between two of the server's reports.
const REPORT := 1.0 / 15.0
## A blow slower than this is not worth a sound, m/s.
const SOFT := 0.3
## Walls stand only near a port. In open space only another ship can be hit.
const PORT := 3000.0
const LOW := 60.0
const EARSHOT := 150.0
const NEAR := 600.0
## Reports in a row that a push must do nothing, longer than engines take to answer.
const HELD := 6
## What each lever sounds like, by its key in PilotInput.
const LEVERS := {"mode": "use/switch", "gear_down": "use/lever", "panels_open": "use/switch", "lift_engines": "use/switch"}
const SWITCHES := ["hold_velocity", "autoland"]

## Warnings on the HUD (client/ui/hud/warnings.gd) by how they begin. A red one that is not listed gets
## the caution tone. `again` is the seconds before a red one repeats, and
## `eases` how many times longer the wait gets each time, so that none goes on and on.
const TONES := {
	"Stalling": {"tone": "stall", "again": 1.7, "eases": 1.25},
	"Pull up": {"tone": "caution", "again": 2.0, "eases": 1.0},
	"Overheating": {"tone": "heat", "again": 5.0, "eases": 2.0},
	"Gear is up": {"tone": "gear", "again": 4.0, "eases": 2.0},
	"No fuel": {"tone": "fuel", "again": 30.0, "eases": 2.0},
	"Fuel nearly gone": {"tone": "fuel", "again": 30.0, "eases": 2.0},
	"Fuel low": {"tone": "fuel"},
	"Hull skin": {"tone": "heat"},
	"Gear moving": {"tone": ""},
	"Missile coming": {"tone": ""}, # CombatRoot sounds its own
	"Turning at": {"tone": ""},
	"Inertial dampeners off": {"tone": ""},
	"Slow connection": {"tone": ""},
	"Connection lost": {"tone": ""},
}
const CAUTION := {"tone": "caution", "again": 15.0, "eases": 2.0}
## The hull skin is mentioned long before it is in danger. Near the limit it also gets a tone, kelvin.
const SKIN_LIMIT := 1500.0
## A warning that comes back sooner than this is the same one.
const FORGET := 10.0


## What one ship was doing at the last report.
class Motion:
	var state := {}
	var frame := -2
	var at := Vector3.ZERO
	var vel := PackedFloat64Array([0, 0, 0])
	## The speed at the report before the last, and whether the last one came in this frame.
	var was := PackedFloat64Array([0, 0, 0])
	var fresh := false
	## Where it is, exactly: between planets a Vector3 is kilometres out.
	var spot := PackedFloat64Array([0, 0, 0])
	var turn := Vector3.ZERO
	## How its speed was changing, m/s2, and along its own up.
	var pull := Vector3.ZERO
	var climb := 0.0
	var climbing := 0.0
	## Metres up or down since it last stood somewhere.
	var risen := 0.0
	var lift := 0.0
	var lifted := 0.0
	var age := 0.0
	var down := true
	var calm := 0.0
	var since_blow := 9.0
	var blow := 0.0
	var scrape := 0.0
	var held := 0
	var thrust := 0.0


## The ships that are heard, and any other near enough to run into something in sight.
var _watched: Array[int] = []
var _motions: Dictionary[int, Motion] = {}
var _loops: Dictionary[String, LoopLayer] = {}
var _levers := {}
var _seated := 0.0
var _look := 0.0
## By warning: seconds until it may sound again, the wait after that, and seconds since it was last shown.
var _told: Dictionary[String, Vector3] = {}
var _me := {}
## What the pilot weighed at the last six reports, in g, oldest first.
var _felt := PackedFloat32Array()


func forget() -> void:
	_motions.clear()
	_seated = 0.0
	_levers = {}
	_told.clear()


func hear(dt: float, me: Dictionary) -> void:
	_me = me
	_watch()
	for id: int in _motions.keys():
		if not id in _watched:
			_motions.erase(id)
	for id: int in _watched:
		var m: Motion = _motions.get_or_add(id, Motion.new())
		m.age += dt
		m.since_blow += dt
		m.fresh = false
		var state := director.ships[id]._state
		if not is_same(state, m.state) and state.get("ship") is Dictionary and state.get("vel") is Dictionary:
			_report(id, m, state)
	_meet()
	_steady(dt)
	_pull_levers(dt, me)
	_look -= dt
	if _look <= 0.0:
		_warn(0.2)
		_look = 0.2


func _watch() -> void:
	_watched = director.heard_ships.duplicate()
	var camera := get_viewport().get_camera_3d()
	for id: int in director.ships:
		if camera and not id in _watched and camera.global_position.distance_to(director.ships[id].global_position) < NEAR:
			_watched.append(id)


## A new report from the server about one ship.
func _report(id: int, m: Motion, state: Dictionary) -> void:
	var ship: Dictionary = state["ship"]
	var pose: Dictionary = state["pose"]
	var linear: Array = state["vel"]["linear"]
	var pos: Array = pose["pos"]
	var q: Array = pose["rot"]
	var rot := Quaternion(q[0], q[1], q[2], q[3]).normalized()
	var up := rot * Vector3.UP
	var frame := int(pose["frame"].get("value", -1)) if pose["frame"] is Dictionary else -1
	var spin := ShipSound._axes(state["vel"]["angular"])
	# Reports come evenly, however unevenly they are read.
	var gone := maxf(roundf(m.age / REPORT), 1.0) * REPORT
	var change := Vector3(linear[0] - m.vel[0], linear[1] - m.vel[1], linear[2] - m.vel[2])
	var now := Vector3(linear[0], linear[1], linear[2])
	var climb := now.dot(up)
	var climbing := change.dot(up) / gone
	var lift := float(ship.get("lift", 0.0))
	var at := Vector3(pos[0], pos[1], pos[2])
	# Put somewhere else altogether, by a tow or a test world, is not flown there.
	var spot := PackedFloat64Array(pos)
	var jumped := _apart(spot, m.spot).length() > (now.length() + change.length()) * gone * 3.0 + 50.0
	var first := m.state.is_empty() or frame != m.frame or gone > 1.0 or jumped
	# Positions on a moon count from its middle, at a station from the station.
	var station := frame >= 0 and at.length() < PORT
	var port := station or _by_a_port(id)
	var moon := frame >= 0 and not station
	if id == director.aboard:
		if _me.get("ship") is Dictionary and _me["ship"].has("g"):
			_felt.append(_me["ship"]["g"])
			if _felt.size() > 6:
				_felt.remove_at(0)
		else:
			_felt.clear()
	var low := port or float(state.get("height", INF)) < LOW
	if first:
		m.held = 0
		if jumped:
			m.down = low
			m.risen = 0.0
	elif m.since_blow > 1.0:
		m.risen += climb * gone
		# Nothing slides along the floor of a port this fast.
		m.down = m.down and absf(m.risen) < 0.8 and (moon or now.length() < 25.0)
	m.lifted = 3.0 if lift > 0.05 else m.lifted - gone
	if not first and low:
		if not _touch_down(id, m, ship, climbing, lift, now.slide(up).length(), moon):
			_blow(id, m, now, change, gone)
		_drag(id, m, ship, rot.inverse() * now, port)
	else:
		m.scrape = 0.0
	if not first and id == director.aboard:
		_thrust(m, ship, rot.inverse() * change / gone, (spin - m.turn).length() / gone, lift, gone)
	m.state = state
	m.frame = frame
	m.at = at
	m.spot = spot
	m.was = m.vel
	m.fresh = not first
	m.vel = PackedFloat64Array(linear)
	m.turn = spin
	m.climb = climb
	m.climbing = 0.0 if first else climbing
	m.pull = Vector3.ZERO if first else change / gone
	m.lift = lift
	m.age = 0.0


## Ships that run into each other, anywhere. Both reports of a moment come together, so what the one did as seen
## from the other is exact, however fast both go round a planet.
func _meet() -> void:
	for i in range(1, _watched.size()):
		var a := _watched[i]
		var ma := _motions[a]
		for j in i:
			var b := _watched[j]
			var mb := _motions[b]
			if not ma.fresh or not mb.fresh or ma.frame != mb.frame:
				continue
			var off := _apart(ma.spot, mb.spot)
			var reach := (_length(a) + _length(b)) * 0.6
			if off.length() > reach:
				continue
			var before := _apart(ma.was, mb.was)
			var after := _apart(ma.vel, mb.vel)
			var out := (after - before).normalized()
			var into := -before.dot(out)
			# They came together, and in one report no longer do.
			if into < SOFT or after.dot(out) < -0.02 or after.dot(out) > into * 0.45 + 0.1 or off.dot(out) <= 0.0:
				continue
			if minf(ma.since_blow, mb.since_blow) < 0.4:
				continue
			ma.since_blow = 0.0
			mb.since_blow = 0.0
			ma.blow = into
			mb.blow = into
			# Heard once: through the hull of the player's own, or else from the nearer of the two.
			_struck(a if a == director.aboard else b, into)
			if VfxRoot.current:
				VfxRoot.current.ships_met(a, b, into)


static func _apart(a: PackedFloat64Array, b: PackedFloat64Array) -> Vector3:
	return Vector3(a[0] - b[0], a[1] - b[1], a[2] - b[2])


func _length(id: int) -> float:
	var model := director.ships[id]._model()
	return model.data.length if model else 30.0


func _by_a_port(id: int) -> bool:
	if director.stage:
		for place: Place in director.stage.places.values():
			if place.global_position.distance_to(director.ships[id].global_position) < PORT * 0.5:
				return true
	return false


## Legs or belly meet the ground: the fall is checked harder than the lift engines account for.
func _touch_down(id: int, m: Motion, ship: Dictionary, climbing: float, lift: float, across: float, moon: bool) -> bool:
	if m.down or m.climb > -0.15 or lift > m.lift + 0.012 or not (moon or m.lifted > 0.0):
		return false
	# The gentler the fall, the gentler the legs.
	if climbing - m.climbing < (clampf(-3.5 * m.climb, 1.2, 3.0) if m.lifted > 0.0 else 5.0):
		return false
	# Going out of a hangar its weight falls away, and the lift engines throw the ship up a little.
	if not moon and across > 8.0 or not _pressed(id):
		return false
	m.down = true
	m.risen = 0.0
	m.since_blow = 0.0
	m.blow = -m.climb
	var hard := smoothstep(0.2, 4.0, -m.climb)
	if float(ship.get("gear", 0.0)) > 0.5:
		_sound(id, "ship/touchdown", lerpf(-13.0, 0.0, hard))
		if m.climb < -2.0:
			_sound(id, "ship/clank", lerpf(-14.0, -5.0, hard))
	else:
		_sound(id, "knock/hull", lerpf(-8.0, 0.0, hard))
	return true


## Whether the pilot has just been pressed into the seat. Only known to the pilot.
func _pressed(id: int) -> bool:
	if id != director.aboard or _felt.size() < 6:
		return true
	return maxf(_felt[4], _felt[5]) > minf(minf(_felt[0], _felt[1]), minf(_felt[2], _felt[3])) + 0.1


## A wall takes away all the speed towards it at once and gives a little back. Nothing a pilot, the air or
## the flight computer does looks like that: they slow a ship down bit by bit.
func _blow(id: int, m: Motion, now: Vector3, change: Vector3, gone: float) -> void:
	var size := change.length()
	if size < SOFT:
		return
	var out := change / size
	var into := size - now.dot(out)
	var back := now.dot(out)
	if into < SOFT or back < -0.02 or back > into * 0.45 + 0.1:
		return
	# Nor does a wall slow the ship down before it is reached.
	if m.pull.dot(out) * gone > size * 0.4:
		return
	# Rattling against the same wall is one knock.
	if m.down and m.since_blow < 1.0 or m.since_blow < 0.4 and into < m.blow * 1.5:
		return
	m.since_blow = 0.0
	m.blow = into
	_struck(id, into)


func _struck(id: int, into: float) -> void:
	var hard := smoothstep(SOFT, 8.0, into)
	_sound(id, "knock/hull", lerpf(-15.0, 0.0, sqrt(hard)))
	if into > 3.0:
		_sound(id, "knock/hard", lerpf(-8.0, 0.0, hard))
	elif into > 1.2:
		_sound(id, "ship/clank", -12.0)


## Metal dragged along something: sliding on the belly, or pushed at a wall that does not give.
func _drag(id: int, m: Motion, ship: Dictionary, vel: Vector3, port: bool) -> void:
	m.held = m.held + 1 if port and _pushing_in_vain(id, m, ship, vel) else 0
	var speed := vel.length()
	var belly := m.down and float(ship.get("gear", 0.0)) < 0.5
	var on := belly or m.held >= HELD or (m.since_blow < 0.35 and not m.down)
	m.scrape = sqrt(clampf(speed / 8.0, 0.0, 1.0)) if on and speed > 0.4 else 0.0


## The player pushes one way, and the ship moves only across it.
func _pushing_in_vain(id: int, m: Motion, ship: Dictionary, vel: Vector3) -> bool:
	if id != director.aboard or _me.get("context") != "pilot" or m.down:
		return false
	# On its wings a ship does not answer to the thrusters at all.
	if ShipSound._mode(ship) == "Air" and m.since_blow > 2.0:
		return false
	var pilot: Dictionary = _me.get("pilot", {})
	var push := ShipSound._axes(pilot.get("translate"))
	push.z -= float(pilot.get("throttle", 0.0))
	for axis in 3:
		if absf(push[axis]) > 0.2 and absf(vel[axis]) < 0.15:
			return true
	return false


## Small thrusters give themselves away: the ship turns or slides faster or slower, with no main engine to blame.
func _thrust(m: Motion, ship: Dictionary, pushed: Vector3, turned: float, lift: float, gone: float) -> void:
	if lift > 0.05 or m.lift > 0.05:
		pushed.y = 0.0
	if float(ship.get("throttle", 0.0)) > 0.01 or ShipSound._mode(ship) == "Travel":
		pushed.z = 0.0
	# Falling freely is not felt.
	var felt := float(_me["ship"].get("g", INF)) * 9.81 if _me.get("ship") is Dictionary else INF
	var firing := clampf(maxf((minf(pushed.length(), felt) - 2.0) / 7.0, turned / 1.5), 0.0, 1.0)
	if m.since_blow < 0.15 or m.down:
		firing = 0.0
	if firing > 0.2 and m.calm > 0.4:
		director.play("ship/rcs", lerpf(-16.0, -8.0, firing) - 10.0 * AudioMix.air_gain(director.ships[director.aboard].density))
	m.calm = 0.0 if firing > 0.1 else m.calm + gone
	m.thrust = firing


## Loops, which glide between reports.
func _steady(dt: float) -> void:
	var worst := 0.0
	for id: int in _motions:
		if id == director.aboard:
			worst = _motions[id].scrape
	_layer("knock/scrape", worst * 0.8, dt, 0.85 + 0.25 * worst)
	var dust := 0.0
	if director.ships.has(director.aboard):
		var s := director.ships[director.aboard]
		s.thrusting = _motions[director.aboard].thrust
		if VfxRoot.current and VfxRoot.current.ships.has(director.aboard):
			dust = VfxRoot.current.ships[director.aboard].dust_amount
		var world: Variant = director.get_parent().get("world")
		if world is World and s.speed > 15.0:
			var around: Dictionary = world.surroundings
			dust = maxf(dust, float(around.get("dust", 0.0)) * smoothstep(15.0, 90.0, s.speed) * AudioMix.air_gain(s.density))
	_layer("ship/dust_hiss", dust * 0.6, dt)


## In the player's own ship a sound comes through the structure. From others it must cross the air.
func _sound(id: int, sound: String, db: float) -> void:
	if not SoundBank.shared().has(sound):
		return
	if id == director.aboard:
		director.play(sound, db)
		return
	var ship := director.ships[id]
	var gain := AudioMix.outside_gain(director.air_here, float(ship._state.get("air_density", 0.0)))
	var camera := get_viewport().get_camera_3d()
	if gain > 0.01 and camera and camera.global_position.distance_to(ship.global_position) < EARSHOT:
		director.play_at(sound, ship.global_position, db + 10.0 + AudioMix.to_db(gain))


## One click for each change, at the seat. Taking the seat or joining is not a change.
func _pull_levers(dt: float, me: Dictionary) -> void:
	var pilot: Variant = me.get("pilot")
	if me.get("context") != "pilot" or not pilot is Dictionary:
		_seated = 0.0
		return
	_seated += dt
	var now := {}
	for key: String in LEVERS:
		now[key] = pilot.get(key)
	for key: String in SWITCHES:
		now[key] = pilot.get("assists", {}).get(key)
	var throttle := float(pilot.get("throttle", 0.0))
	now["throttle"] = 0 if throttle <= 0.0 else 2 if throttle >= 1.0 else 1
	if now == _levers:
		return
	# A crossing pulls the throttle back by itself, and must stay silent.
	var wick: Dictionary = me["wick"] if me.get("wick") is Dictionary else {}
	if _seated > 0.5 and wick.get("dark_s", 0.0) <= 0.0 and wick.get("warmed", 0.0) < 0.9:
		for key: String in now:
			if now[key] != _levers.get(key) and not (key == "throttle" and now[key] == 1):
				director.play("use/lever" if key == "throttle" else LEVERS.get(key, "use/switch"), -6.0)
				break
	_levers = now


## Sounds a tone for what the HUD shows, and for nothing else, so that ears and eyes agree.
func _warn(dt: float) -> void:
	var ui: Variant = director.get_parent().get("ui")
	var state: UiState = ui.get("state") if ui is Object else null
	if state == null or not state.connected:
		return
	for key in _told:
		_told[key] -= Vector3(dt, 0.0, -dt)
	for w: Dictionary in UiWarnings.of(state):
		var text: String = w["text"]
		var key := " ".join(text.split(" ").slice(0, 2))
		var how := CAUTION
		for start: String in TONES:
			if text.begins_with(start):
				how = TONES[start]
		# Coming down on the lift engines is slow, but it is no stall.
		if text.begins_with("Stalling") and float(state.ship.get("lift", 0.0)) > 0.05:
			continue
		if how["tone"] == "" or (text.begins_with("Hull skin") and state.ship["skin_temp"] < SKIN_LIMIT):
			continue
		var fresh: bool = not _told.has(key) or _told[key].z > (FORGET if how.get("eases", 2.0) >= 2.0 else 3.0)
		var last: Vector3 = _told.get(key, Vector3.ZERO)
		if fresh:
			last = Vector3(0.0, how.get("again", 0.0), 0.0)
		if fresh or (w["tone"] == "danger" and how.has("again") and last.x <= 0.0):
			director.play("alarm/" + how["tone"])
			last.x = last.y
			last.y = minf(last.y * float(how.get("eases", 1.0)), 60.0)
		last.z = 0.0
		_told[key] = last


func _layer(id: String, level: float, dt: float, pitch := 1.0) -> void:
	if not _loops.has(id):
		if level <= LoopLayer.SILENT or not SoundBank.shared().has(id):
			return
		_loops[id] = LoopLayer.new(self, id, false, 0.15, 0.3)
	_loops[id].to(level, dt, pitch)

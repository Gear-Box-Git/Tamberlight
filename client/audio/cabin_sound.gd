class_name CabinSound
extends SoundPart
## What goes on inside the ship the player is in: fires, holes, repairs, turrets, power and drawers.
## Read from the crew's reports (`combat` in Game.local_state). CombatRoot has the guns, hits, fuses and the missile alarm.

## Through a wall or a shut door, decibels.
const WALL := -9.0
const EARSHOT := 40.0
## What work sounds like while it goes on, by how CombatState names it.
const WORK := {"Patch": "tool/patch", "Seal": "tool/patch", "Put out": "cabin/extinguish",
	"Load": "cabin/crank", "Brace": "cabin/crank", "Shut down": "cabin/crank", "Bring": "cabin/crank", "Pull out": "cabin/crank", "Fit": "cabin/crank"}
## The part, and the power, that each of a ship's own sounds needs.
const RUNS := {"ship/reactor": ["Reactor", ""], "ship/cabin_air": ["Air plant", "Air"], "ship/cooler": ["Cooler", "Cooling"]}
const DOCK := ["ship/clank", "knock/hull", "hangar/tool"]

## The last report on this ship, to tell what has changed. Empty until the first, which is never news.
var _was := {}
## Loops under the ship's model, by what they are and the room.
var _spots: Dictionary[String, LoopLayer] = {}
var _loops: Dictionary[String, LoopLayer] = {}
var _aim := Vector2.ZERO
var _aims := {}
## Seconds until the report is read again. It comes five times a second.
var _read := 0.0
## The room the player is in, by its number, or -1.
var _mine := -1
var _look := 0.0
var _crew_turns := 0.0
var _turning := 0.0
var _dock_wait := 2.0
var _model: ShipModel
## Drawers of `_model`: the part, how far out it was, and which way it went.
var _drawers: Dictionary[StringName, Array] = {}
var _heard: Node


func forget() -> void:
	_was = {}
	_model = null
	_drawers.clear()
	for key: String in _spots.keys():
		_drop(key)


func hear(dt: float, me: Dictionary) -> void:
	if _heard != director._game:
		_heard = director._game
		if _heard.has_signal("combat"):
			_heard.connect("combat", _on_news)
	var c: Dictionary = me["combat"] if me.get("combat") is Dictionary else {}
	if director.aboard < 0 or c.get("ship", -1) != director.aboard:
		c = {}
	if c.get("ship", -1) != _was.get("ship", -1):
		_was = {}
	var model: ShipModel = director.stage.ships.get(director.aboard) if director.stage else null
	if model != _model:
		_board(model)
	_slide_drawers()
	_read -= dt
	_work(c, dt)
	_rooms(c, dt)
	_turrets(c, dt)
	if _read <= 0.0 or c.is_empty() != _was.is_empty():
		_read = 0.1
		if not c.is_empty() and not _was.is_empty():
			_changes(c)
		_ship_runs(c)
		_was = c


func _on_news(e: Dictionary) -> void:
	if e.get("type") != "Happened" or _was.is_empty() or e["ship"] != _was["ship"]:
		return
	match e["what"]:
		"ShieldDown": director.play("cabin/shield_down")
		"PartDied": director.play("wick/down", -6.0)
		"Disabled": director.play("wick/down")
		"Revived": director.play("wick/arrive")
		"PlateLost": director.play("knock/hard", -5.0)
		"FlapJammed": director.play("ship/clank", -4.0)
		"Done" when e["text"].begins_with("Done: shut down"): director.play("wick/down", -4.0)
		"Done" when e["text"].begins_with("Done: brace"): director.play("knock/hull", -6.0)


## Things that are heard once, when a report differs from the one before.
func _changes(c: Dictionary) -> void:
	if _blocks(c) != _blocks(_was):
		director.play("cabin/relay")
	if c["tubes"] > _was["tubes"]:
		director.play("cabin/breech")
	if c["turret"] != _was["turret"]:
		director.play("cabin/turret_lock", 0.0 if c["turret"] != null else -4.0)
	for i in mini(c["shield"].size(), _was["shield"].size()):
		if _was["shield"][i] <= 0.0 and c["shield"][i] > 0.0:
			director.play("cabin/shield_up")
			break
	var lock: String = {"Pilot": "lock", "Gunner": "lock", "Loader": "tube_lock"}.get(c["role"], "")
	if lock != "" and c[lock] >= 1.0 and _was[lock] < 1.0:
		director.play("cabin/lock")
	for i in mini(c["guns"].size(), _was["guns"].size()):
		var g: Dictionary = c["guns"][i]
		var old: Dictionary = _was["guns"][i]
		if g["mine"] and (g["hot"] and not old["hot"] or g["rounds"] == 0 and old["rounds"] != 0):
			director.play("cabin/relay", 2.0) # its breaker, or the feed stopping
	var job := _job(c)
	var before := _job(_was)
	if job != before:
		if job.begins_with("Swap"):
			director.play("cabin/fuse_out")
		elif before.begins_with("Swap"):
			director.play("cabin/fuse_in")


static func _blocks(c: Dictionary) -> Array:
	return c["power"].map(func(p: Dictionary) -> int: return p["blocks"])


static func _job(c: Dictionary) -> String:
	return c["doing"]["text"] if c.get("doing") != null else ""


## The player's own hands, a reactor out of control, and a dock's people at work on the hull.
func _work(c: Dictionary, dt: float) -> void:
	var now := ""
	var fight := _fight()
	for start: String in WORK:
		if _job(c).begins_with(start):
			now = WORK[start]
	# A flap or tiles, by somebody outside: it comes through the gloves.
	if now == "" and fight and Time.get_ticks_msec() - int(fight.get("worked_outside")) < 400:
		now = "tool/patch"
	for id: String in ["tool/patch", "cabin/crank", "cabin/extinguish"]:
		_loop(id, 0.7 if id == now else 0.0, dt)
	_loop("cabin/runaway", 1.0 if c.get("runaway") != null else 0.0, dt)
	if c.get("docked") == null or c["docked"]["left"] == null:
		return
	_dock_wait -= dt
	if _dock_wait <= 0.0:
		_dock_wait = randf_range(1.2, 4.5)
		director.play(DOCK.pick_random(), randf_range(-16.0, -9.0))


## The CombatRoot, or null. Without its type, which would bring the whole interface along.
func _fight() -> Node:
	return director.get_parent().get("fight") if director.get_parent() else null


func _loop(id: String, level: float, dt: float, pitch := 1.0) -> void:
	if not _loops.has(id):
		if level <= LoopLayer.SILENT or not SoundBank.shared().has(id):
			return
		_loops[id] = LoopLayer.new(self, id, false, 0.2, 0.3)
	_loops[id].to(level, dt, pitch)


## Fires, and air going out through holes and vents. All of them need air to be heard, at the ear and where they are.
func _rooms(c: Dictionary, dt: float) -> void:
	var ear := get_viewport().get_camera_3d()
	var want := {}
	if _model and ear and not c.is_empty():
		var at := _model.to_local(ear.global_position)
		var rooms: Array = c["rooms"]
		if _read <= 0.0 or _mine >= rooms.size():
			_mine = _room_at(rooms, at)
		var mine := _mine
		var air: float = rooms[mine]["air"] if mine >= 0 else 1.0
		if director.ships.has(director.aboard):
			director.ships[director.aboard].room_air = air
		for i in rooms.size():
			var r: Dictionary = rooms[i]
			if (r["fire"] <= 0.02 and not r["breach"] and not r["vent"]) or at.distance_to(r["at"]) > EARSHOT:
				continue
			var gain := AudioMix.air_gain(AudioMix.SEA_AIR * minf(air, r["air"])) * (1.0 if i == mine else db_to_linear(WALL))
			if r["fire"] > 0.02:
				want["%d cabin/fire" % i] = [r["at"] - Vector3(0, r["half"].y * 0.6, 0), gain * clampf(0.3 + 0.9 * r["fire"], 0.0, 1.0)]
			if r["breach"] and r["air"] > 0.02:
				# Where the hole is drawn.
				var fight := _fight()
				var side := 1.0 if r["at"].x >= 0.0 else -1.0
				want["%d cabin/leak" % i] = [fight.get("wounds").hole_of(i, r)["at"] if fight else r["at"] + Vector3(r["half"].x * side, r["half"].y * 0.2, 0), gain]
			elif r["vent"] and r["air"] > 0.02:
				# The valves are overhead.
				want["%d cabin/leak" % i] = [r["at"] + Vector3(0, r["half"].y * 0.9, 0), gain]
	for key: String in want:
		if not _spots.has(key):
			_spots[key] = LoopLayer.new(_model, key.get_slice(" ", 1), true, 0.8, 1.2)
			_spots[key].player.position = want[key][0]
	for key: String in _spots.keys():
		var l := _spots[key]
		if is_instance_valid(l.player):
			l.to(want[key][1] if want.has(key) else 0.0, dt)
		if not is_instance_valid(l.player) or (l.level <= 0.0 and not want.has(key)):
			_drop(key)


func _drop(key: String) -> void:
	if is_instance_valid(_spots[key].player):
		_spots[key].player.queue_free()
	_spots.erase(key)


static func _room_at(rooms: Array, at: Vector3) -> int:
	for i in rooms.size():
		var off: Vector3 = (at - rooms[i]["at"]).abs() - rooms[i]["half"]
		if maxf(off.x, maxf(off.y, off.z)) < 0.3:
			return i
	return -1


## The motors of the turrets, felt through the frame: the player's own follow the hand, the crew's are fainter.
func _turrets(c: Dictionary, dt: float) -> void:
	var speed := 0.0
	if not c.is_empty() and dt > 0.0:
		_look -= dt
		if _look <= 0.0 and director._game.has_method("turrets_of"):
			_look = 0.2
			var aims: Dictionary = director._game.call("turrets_of", c["ship"])
			_crew_turns = 0.0
			for gun: String in aims:
				if _aims.has(gun) and (c["eye"] == null or c["eye"]["gun"] != gun):
					_crew_turns = maxf(_crew_turns, _aims[gun].angle_to(aims[gun]) / 0.2 * 0.4)
			_aims = aims
		speed = _crew_turns
		var ui: Variant = director.get_parent().get("ui")
		if c["eye"] != null and ui is Node:
			var hand: Object = ui.get("controls")
			var aim := Vector2(hand.get("gun_yaw"), hand.get("gun_pitch"))
			if _was.get("eye") != null:
				speed = maxf(speed, Vector2(angle_difference(_aim.x, aim.x), aim.y - _aim.y).length() / dt)
			_aim = aim
	_turning = lerpf(_turning, minf(speed, 2.0), 1.0 - exp(-dt * 7.0))
	_loop("cabin/turret", smoothstep(0.02, 0.8, _turning), dt, 0.8 + 0.25 * _turning)


## A pump with no power, or shot to pieces, is not heard. On a dead ship none of them is.
func _ship_runs(c: Dictionary) -> void:
	if not director.ships.has(director.aboard):
		return
	var s := director.ships[director.aboard]
	if c.is_empty():
		s.running.clear()
		s.room_air = 1.0
		return
	for id: String in RUNS:
		var level := 1.0 if c["status"] == "Working" else 0.0
		for p: Dictionary in c["parts"]:
			if p["name"] == RUNS[id][0]:
				level *= 0.0 if p["state"] <= 0.02 else 0.5 + 0.5 * p["state"]
		for p: Dictionary in c["power"]:
			if p["id"] == RUNS[id][1] and p["blocks"] == 0:
				level = 0.0
		s.running[id] = level
	for p: Dictionary in c["parts"]:
		if p["name"] == "Engines":
			s.running["engines"] = p["state"]


func _board(model: ShipModel) -> void:
	for key: String in _spots.keys():
		_drop(key)
	_model = model
	_drawers.clear()
	if model:
		for m in model.data.motions:
			if m["group"].begins_with("drawer_"):
				_drawers[StringName(m["group"])] = [model.find_child(m["part"], true, false), model.group_value(m["group"]), 0.0]


func _slide_drawers() -> void:
	for group in _drawers:
		var d := _drawers[group]
		var now := _model.group_value(group)
		var way := signf(now - d[1])
		if way != 0.0 and way != d[2] and is_instance_valid(d[0]):
			director.play_at("cabin/drawer_open" if way > 0.0 else "cabin/drawer_shut", d[0].global_position, 0.0, 0.04, true)
		d[1] = now
		d[2] = way

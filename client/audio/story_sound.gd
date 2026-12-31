class_name StorySound
extends SoundPart
## News of stories, jobs and the suit, and the air of ships: pumps that let it in and out of a room, and the rush
## when a door opens on nothing. The server names those points `wait_`, `warn_` and `air_`, see airlock.rs.

## Seconds after a ship appears in which the server only tells how things stand.
const SETTLE := 1.0
## Counting up, such as kilograms dug, is not worth a sound more often than this, seconds.
const COUNT := 2.0
## Air lost at once that is a rush and no pump.
const RUSH := 0.25
const WALL := -10.0
const REACH := 6.0
## Air that carries no more than this is as good as none. The door opens a moment before the last of it is reported gone.
const THIN := 0.25

var _seen: Dictionary[int, float] = {}
## By ship and room, 1.0 where nothing was said.
var _air: Dictionary[String, float] = {}
## By ship and door, for doors that wait for the pressure to match.
var _pumps: Dictionary[String, LoopLayer] = {}
var _waits: Dictionary[String, bool] = {}
var _counted := 0.0
var _rushed := 0.0


func forget() -> void:
	for key: String in _pumps.keys():
		_drop(key)
	_waits.clear()
	_seen.clear()
	_air.clear()
	director.lock_air = 1.0


func on_event(e: Dictionary) -> void:
	match str(e.get("type", "")):
		"PointChanged":
			_point(int(e["target"]), str(e["point"]), float(e["open"]))
		"JobCount" when _counted <= 0.0:
			_counted = COUNT
			director.play("ui/ok", -8.0)
		"StoryHeard", "StoryFound", "Lesson":
			director.play("ui/message", -6.0)
		"StoryAgain":
			director.play("ui/back")
		"StoryEnded":
			director.play("ui/job")
			director.play_music(director.cues.paid())
		"Back":
			var news: Variant = e["value"]
			if news is Dictionary and news["type"] == "Done":
				director.play("body/wake")
			else:
				director.play("ui/back" if news is String else "ui/message", -6.0)
		"Suit" when str(e.get("news", e.get("value"))) == "BroughtBack":
			director.play("body/wake") # the warnings on the HUD sound for the rest


func hear(dt: float, _me: Dictionary) -> void:
	if director.stage == null:
		return
	_counted -= dt
	_rushed -= dt
	var ships: Dictionary = director.stage.ships
	for id: int in _seen.keys():
		if not ships.has(id):
			_seen.erase(id)
			for all: Dictionary in [_air, _waits]:
				for key: String in all.keys():
					if key.begins_with("%d/" % id):
						all.erase(key)
	for id: int in ships:
		# A long frame counts as a short one, or a slow join would pass for a second.
		_seen[id] = _seen.get(id, 0.0) + minf(dt, 0.1)
	var ship: ShipModel = ships.get(director.aboard)
	var ear := get_viewport().get_camera_3d()
	var room := ""
	director.lock_air = 1.0
	if ship and ear and not (_air.is_empty() and _pumps.is_empty()):
		room = ship.data.room_at(ship.to_local(ear.global_position), 0.3)
		director.lock_air = _air.get("%d/%s" % [director.aboard, room], 1.0)
	for key: String in _pumps.keys():
		var pump := _pumps[key]
		if not is_instance_valid(pump.player):
			_pumps.erase(key)
			continue
		var here := key.begins_with("%d/" % director.aboard) and _waits.has(key)
		var near: bool = here and room in ship.data.door(key.get_slice("/", 1))["joins"]
		pump.to(0.0 if not here else 1.0 if near else db_to_linear(WALL), dt)
		if pump.level <= 0.0 and not _waits.has(key):
			_drop(key)


func _point(id: int, point: String, value: float) -> void:
	if director.stage == null or not director.stage.ships.has(id):
		return
	var ship: ShipModel = director.stage.ships[id]
	var told: bool = _seen.get(id, 0.0) < SETTLE
	var name := point.get_slice("_", 0)
	var key := "%d/%s" % [id, point.trim_prefix(name + "_")]
	match name:
		"air":
			var lost: float = _air.get(key, 1.0) - value
			_air[key] = value
			if not told and lost > RUSH and id == director.aboard and _rushed <= 0.0:
				_rushed = 3.0
				director.play("lock/rush", lerpf(-8.0, 0.0, lost))
		"wait" when value > 0.5:
			_waits[key] = true
			var door := ship.data.door(key.get_slice("/", 1))
			if not _pumps.has(key) and not door.is_empty() and SoundBank.shared().has("lock/pump"):
				_pumps[key] = LoopLayer.new(ship, "lock/pump", true, 0.5, 0.4)
				_pumps[key].player.position = door["pos"] + Vector3.UP * 2.0
		"wait":
			_waits.erase(key)
		"warn" when value > 0.5:
			director.play("alarm/caution")
		"door":
			# In a room with no air, and outside on the hull, a door is only felt.
			var ear := get_viewport().get_camera_3d()
			var door := ship.data.door(point)
			if not told and not door.is_empty() and ear and director.air_here < THIN and ear.global_position.distance_to(ship.to_global(door["pos"])) < REACH:
				director.play("lock/felt")


func _drop(key: String) -> void:
	if is_instance_valid(_pumps[key].player):
		_pumps[key].player.queue_free()
	_pumps.erase(key)

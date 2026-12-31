class_name CargoSound
extends SoundPart
## Crates picked up, put down, strapped, knocked and shifted by dock hands, and ore broken out of rock, by anyone within earshot.

const EARSHOT := 40.0
## The server tells what is strapped and carried just after a crate or person appears. That is not news.
const SETTLE := 1.0
## A crate that is suddenly this far from where it was has been set down there, metres.
const SHIFTED := 1.0

var _game: Node
var _clock := 0.0
var _appeared: Dictionary[int, float] = {}
## By person, the crate in their hands or -1.
var _holds: Dictionary[int, int] = {}
## By crate, where it was last: its frame, then x, y, z.
var _places: Dictionary[int, Array] = {}
var _condition: Dictionary[int, float] = {}
## Seams of ore that are worked out, by place and point.
var _spent: Dictionary[String, bool] = {}
var _bumped := -9.0
var _bumps := 0


func hear(dt: float, _me: Dictionary) -> void:
	_clock += dt
	if _game == null and director._game:
		_game = director._game
		_game.connect("spawned", _on_spawned)
		_game.connect("despawned", _on_despawned)
		_game.connect("state_changed", _on_state)


func forget() -> void:
	for all: Dictionary in [_appeared, _holds, _places, _condition, _spent]:
		all.clear()


func on_event(e: Dictionary) -> void:
	match str(e.get("type", "")):
		"CrateStrapped" when _settled(e["id"]):
			_sound("crate/strap" if e["strapped"] else "crate/unstrap", e["id"])
		"Seam":
			var key := "%d/%s" % [e["target"], e["point"]]
			var gone: bool = e["state"]["gone"]
			if gone and not _spent.get(key, true) and director.stage:
				var rock: Node3D = director.stage.seams.get(key)
				if rock:
					director.play_at("seam/crack", rock.global_position)
			_spent[key] = gone
		"CrateDamaged":
			var id: int = e["id"]
			var lost: float = _condition.get(id, 1.0) - float(e["condition"])
			_condition[id] = e["condition"]
			if _settled(id) and _room_for_bump():
				_sound("crate/bump", id, lerpf(-6.0, 3.0, clampf(lost * 4.0, 0.0, 1.0)))


func _on_spawned(id: int, _info: Dictionary) -> void:
	_on_despawned(id)
	_appeared[id] = _clock


func _on_despawned(id: int) -> void:
	_appeared.erase(id)
	_holds.erase(id)
	_places.erase(id)
	_condition.erase(id)


func _on_state(id: int, state: Dictionary) -> void:
	if state.get("person") is Dictionary:
		var held: Variant = state["person"].get("carrying")
		var now: int = held if held != null else -1
		var before: int = _holds.get(id, now)
		_holds[id] = now
		if now != before and before >= 0:
			_sound("crate/set", before)
			_places.erase(before) # where it was lifted from
		if now != before and now >= 0:
			_sound("crate/lift", now)
	elif state.get("ship") == null and state.get("pose") is Dictionary:
		var pos: Array = state["pose"]["pos"]
		var place := [state["pose"]["frame"], pos[0], pos[1], pos[2]]
		var was: Array = _places.get(id, place)
		_places[id] = place
		if place == was or id in _holds.values() or not _settled(id):
			return
		if place[0] != was[0] or absf(pos[0] - was[1]) + absf(pos[1] - was[2]) + absf(pos[2] - was[3]) > SHIFTED:
			_sound("crate/set", id)


func _settled(id: int) -> bool:
	return _clock - _appeared.get(id, 0.0) > SETTLE


## A hard landing hurts the whole hold at once. Three crates are enough to hear that.
func _room_for_bump() -> bool:
	if _clock - _bumped > 0.3:
		_bumped = _clock
		_bumps = 0
	_bumps += 1
	return _bumps <= 3


func _sound(sound: String, crate: int, db := 0.0) -> void:
	var node: Node3D = director.stage.nodes.get(crate) if director.stage else null
	var camera := get_viewport().get_camera_3d()
	if node == null or camera == null or camera.global_position.distance_to(node.global_position) > EARSHOT:
		return
	# Through a hull, or out of an open hold, it is fainter.
	if int(_game.call("ship_of", crate)) != director.aboard:
		db -= 10.0
	director.play_at(sound, node.global_position, db)

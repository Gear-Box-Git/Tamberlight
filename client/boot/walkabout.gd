class_name Walkabout
extends RefCounted
## Plays the way from bed to the pilot's seat and back with real key presses, for `--walkabout`.
## Wakes in the flat, crosses the hangar, opens the side door from the ground, climbs the steps, sits down,
## gets up, goes down, and climbs back up. On the way it takes the lift to the arrivals hall and back. Places are in the ship's own metres, for the Tern on its pad.

## For one stretch. A server that writes to a busy disk can stand still for six seconds of it.
const SECONDS := 30.0

var boot: Node
var me: int
var ship: int
var hall: Place  ## Set while places are in the hall's own metres.


func run(from: Node) -> bool:
	boot = from
	me = Game.local_state()["id"]
	await _wait(1.0)
	ship = boot.entities.ships.keys().reduce(func(a: int, b: int) -> int: return a if _at(a).length() < _at(b).length() else b)
	if Game.ship_of(me) >= 0 or boot.ui.state.context != "foot":
		return _no("did not wake up at home")
	return await _go([26.4, 20.0], [25.0, 14.6], [23.8, 14.6]) and await _use("Open the door") and await _go([20.0, 14.6]) and await _ring() and await _go([15.0, 20.0], [16.0, 12.0], [13.0, -4.0], [9.0, -15.2], [3.9, -15.9]) \
		and await _use("Open the door", 5.0) and await _up() \
		and await _use("Take the pilot's seat") and _is("pilot") and await _press_use(1.5) and _is("foot") \
		and await _go([0.0, -15.3], [0.0, -13.0], [0.0, -9.6], [-1.75, -9.6], [-1.75, -13.5], [0.6, -13.0], [0.6, -15.0], [6.5, -15.2]) and _aboard(false) and await _up()


## Down to the arrivals hall on the turning wheel, over to the Long Table, and back up.
func _ring() -> bool:
	if not (await _go([10.0, 26.0], [0.0, 31.5]) and await _use("Open the door", 2.5) and await _go([0.0, 33.6]) and await _use("Go down to the Ring", 15.0)):
		return false
	hall = boot.scenery.ring.hall
	if _at(ship).distance_to(Vector3(12.9, 0, -4.5)) > 1.5:
		return _no("the lift did not reach the hall")
	var there: bool = await _go([10.0, -4.5], [3.0, 0.0], [3.0, 12.0], [5.5, 21.0], [8.9, 21.0], [5.5, 21.0], [3.0, 12.0], [3.0, 0.0], [10.0, -4.5], [12.4, -4.5])
	if not (there and await _use("Go up to the hangar", 15.0)):
		return false
	hall = null
	if (_at(ship) * Vector3(1, 0, 1)).distance_to(Vector3(0, 0, 33.6)) > 2.5:
		return _no("the lift did not come back")
	return await _go([0.0, 30.8])


## From the ground beside the side door to the cockpit.
func _up() -> bool:
	return await _go([6.0, -15.2], [1.0, -15.2]) and _aboard(true) and await _go([0.6, -14.8]) and await _open("door_airlock") \
		and await _go([0.6, -13.0], [-1.75, -13.5], [-1.75, -9.6], [0.0, -9.6], [0.0, -13.6]) and await _open("door_cockpit") and await _go([0.0, -15.3], [-0.78, -16.6])


## Opens a door inside the ship, if it is shut.
func _open(door: String) -> bool:
	# Two doors can be in reach, and a slow computer can miss a key: pressed again until this one is open.
	for again in 3:
		if boot.entities.ships[ship].door_open(door) > 0.5:
			return true
		if not await _use("Open the door", 1.5, door):
			return false
		for i in 30:
			if boot.entities.ships[ship].door_open(door) > 0.5:
				return true
			await _wait(0.1)
	return _no("%s stayed shut" % door)


## Walks to each spot in turn, always towards where the camera looks.
func _go(...spots: Array) -> bool:
	for to: Array in spots:
		boot._press(KEY_W, true)
		var left := SECONDS
		while true:
			var way := Vector3(to[0], 0, to[1]) - _at(ship) * Vector3(1, 0, 1)
			if way.length() < 0.3:
				break
			if left <= 0.0:
				boot._press(KEY_W, false)
				return _no("stuck on the way to %s" % [to])
			_face(way)
			await _wait(0.05)
			left -= 0.05
		boot._press(KEY_W, false)
	return true


## Looks around for something that offers this, then presses the key for it. `door` is the one meant, where two are in reach.
func _use(words: String, wait := 1.5, door := "") -> bool:
	var offered := func() -> bool: return boot.hands.use.get("text", "") == words and (door == "" or door in str(boot.hands.use.get("action", "")))
	for turn in 96:
		if offered.call():
			# On a slow computer that can still be from where they looked before, and the key would be for nothing or for another door.
			await _wait(0.15)
			if not offered.call():
				boot.ui.controls.yaw -= TAU / 16
				await _wait(0.3)
			if offered.call():
				return await _press_use(wait)
		boot.ui.controls.yaw += TAU / 16
		boot.ui.controls.pitch = [0.0, -0.5, 0.5][turn / 16 % 3]
		await _wait(0.08 if turn < 48 else 0.3)  # a slow computer may not have looked yet when the head went on
	return _no("was never offered: " + words)


func _press_use(wait: float) -> bool:
	boot._press(KEY_F, true)
	await _wait(0.15)
	boot._press(KEY_F, false)
	await _wait(wait)
	return true


func _face(way: Vector3) -> void:
	var b := hall.global_basis if hall else Game.transform_of(ship).basis
	var ahead: Vector3 = (-boot.camera.global_basis.z).slide(b.y)
	var turn := ahead.signed_angle_to(b * way, b.y)
	boot.ui.controls.yaw += 0.6 if absf(turn) > 3.0 else clampf(turn, -0.6, 0.6)  # straight behind is on neither side
	boot.ui.controls.pitch = 0.0


func _at(of: int) -> Vector3:
	return (hall.global_transform if hall else Game.transform_of(of)).affine_inverse() * Game.transform_of(me).origin


func _aboard(want: bool) -> bool:
	return (Game.ship_of(me) == ship) == want or _no("should be aboard: %s" % want)


func _is(context: String) -> bool:
	return boot.ui.state.context == context or _no("should be: " + context)


func _no(why: String) -> bool:
	print("WALKABOUT: %s. At %s, aboard %d, offered %s" % [why, _at(ship) if ship else Vector3.ZERO, Game.ship_of(me), boot.hands.use.get("text", "nothing")])
	return false


func _wait(seconds: float) -> void:
	await boot.get_tree().create_timer(seconds).timeout

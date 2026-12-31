class_name FleetTour
extends Node
## Borrows every ship from a server with the ships preview, looks at it from the ground, flies it
## for a moment, walks out of the pilot's seat, and saves a picture at each stop. For checks only.
## Set FLEET to some names to try only those.

## The server listens to twelve of these a minute.
const PACE := 5.2
const STEP := 0.1

var boot: Node3D
var folder: String
var _faults := PackedStringArray()
var _asked := -PACE


func _init(from: Node3D, to: String) -> void:
	boot = from
	folder = to


func run() -> void:
	# Drawing is very slow without a graphics card, so only draw the pictures.
	RenderingServer.render_loop_enabled = false
	# Below eight frames a second Godot's clock runs slow, and the server would find every input late.
	Engine.max_physics_steps_per_frame = 120
	DirAccess.make_dir_recursive_absolute(folder)
	while not Game.local_state().has("id"):
		await get_tree().process_frame
	await _wait(2.0)
	# It waits for steady drawing, and only the pictures are drawn.
	for c in boot.get_children():
		if c is Curtain:
			c.queue_free()
	var only := OS.get_environment("FLEET").split(" ", false)
	var count := 0
	for ship in ShipData.names():
		if not FileAccess.file_exists("res://../data/ships/%s.ron" % ship) or (only and not ship in only):
			continue
		var before := _faults.size()
		await _visit(ship)
		count += 1
		print("%s: %s" % [ship, "good" if _faults.size() == before else ", ".join(_faults.slice(before))])
	print("FLEET %s: %d ships, %d faults" % ["OK" if _faults.is_empty() and count > 0 else "FAILED", count, _faults.size()])
	get_tree().quit(0 if _faults.is_empty() and count > 0 else 1)


func _visit(ship: String) -> void:
	# On foot at the door, which must offer to open from down here.
	var id: int = await _borrow(ship, "")
	if id < 0:
		return
	var model: ShipModel = boot.entities.ships[id]
	boot.outside = false
	var feet: Array = model.data.raw["entries"].map(func(e: Dictionary) -> Variant: return e.get("group"))
	var ways := model.data.doors.filter(func(d: Dictionary) -> bool: return "outside" in d["joins"] and d["group"] in feet)
	await _wait(1.0)
	if ways[0].has("buttons"):
		# Its button is a few steps from here, but the foot of the steps will do for the server.
		Game.request(Hands._interact(id, ways[0]["name"]))
	elif boot.hands.use.get("text", "") != "Open the door":
		_faults.append("no door offered at the way in, but %s" % boot.hands.use.get("text", "nothing"))
	else:
		_press(KEY_F)
	var slowest: float = ways.map(func(d: Dictionary) -> float: return d["seconds"]).max()
	if not await _until(func() -> bool: return ways.any(func(d: Dictionary) -> bool: return model.group_value(d["group"]) > 0.98), slowest + 4.0):
		_faults.append("the way in did not open")
	await _picture(ship, "door")

	# At the controls, on the ground and then in the air.
	id = await _borrow(ship, " fly")
	if id < 0:
		return
	if not await _until(func() -> bool: return boot.ui.state.context == "pilot", 4.0):
		_faults.append("not at the controls")
		return
	await _wait(0.5)
	await _picture(ship, "seat")
	boot.outside = true
	await _wait(0.3)
	await _picture(ship, "outside")
	var from := Game.transform_of(id).origin
	boot.ui.controls.lift_engines = true
	_hold(KEY_SPACE, true)
	var jump := 0.0
	var last := from
	var frame := 0.0
	for i in 60:
		await get_tree().process_frame
	last = Game.transform_of(id).origin
	var begun := _now()
	while _now() - begun < 6.0:
		await get_tree().process_frame
		var at := Game.transform_of(id).origin
		frame = get_process_delta_time()
		jump = maxf(jump, last.distance_to(at) - 20.0 * frame)
		last = at
	_hold(KEY_SPACE, false)
	var up := from.distance_to(Game.transform_of(id).origin)
	if up < 3.0:
		_faults.append("only %.1f m up" % up)
	if jump > 1.5:
		_faults.append("jumped %.1f m in one picture" % jump)
	await _picture(ship, "flying")
	boot.outside = false

	# Up from the seat, looking back through the ship.
	Game.request({"type": "LeaveSeat"})
	if not await _until(func() -> bool: return boot.ui.state.context == "foot", 3.0):
		_faults.append("could not get up")
		return
	if Game.ship_of(Game.local_state()["id"]) != id:
		_faults.append("got up outside the ship")
	boot.ui.controls.yaw += PI
	await _wait(0.6)
	await _picture(ship, "inside")


## The new ship's id, or -1.
func _borrow(ship: String, how: String) -> int:
	await _wait(_asked + PACE - _now())
	_asked = _now()
	var old: Array = boot.entities.ships.keys()
	Game.request({"type": "Say", "channel": "Nearby", "text": "/ship " + ship + how})
	var found := [-1]
	var there := func() -> bool:
		for id: int in boot.entities.ships:
			if not id in old and boot.entities.ships[id].data.name == ShipData.load_ship(ship).name:
				found[0] = id
		return found[0] >= 0
	if not await _until(there, 30.0):
		_faults.append("never appeared")
	return found[0]


## Without a screen the rest is still tried, in a tenth of the time.
func _picture(ship: String, what: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	RenderingServer.render_loop_enabled = true
	for i in 6:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s_%s.png" % [folder, ship, what])
	RenderingServer.render_loop_enabled = false
	# Drawing may have held everything up for seconds. Let the game catch up with the server.
	var end := _now() + 2.0
	while _now() < end:
		await get_tree().process_frame


func _until(done: Callable, seconds: float) -> bool:
	var end := _now() + seconds
	while _now() < end:
		if done.call():
			return true
		await get_tree().process_frame
	return done.call()


func _wait(seconds: float) -> void:
	if seconds > 0.0:
		await get_tree().create_timer(seconds).timeout


func _press(code: Key) -> void:
	_hold(code, true)
	await _wait(STEP)
	_hold(code, false)


func _hold(code: Key, down: bool) -> void:
	var key := InputEventKey.new()
	key.physical_keycode = code
	key.pressed = down
	Input.parse_input_event(key)


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0

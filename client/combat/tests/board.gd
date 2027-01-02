extends SceneTree
## Boards a beaten raider in the running game, with real keys: marks her, clamps on, goes out through the
## Tern's airlock, floats across, cuts her door, goes in and takes her controls. Prints BOARDING OK.
##
##   cargo run -p tl-server --example skirmish -- 28400 magpie --beaten
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://combat/tests/board.gd -- --join=127.0.0.1:28400
##
## Started with `--preview fight` as well, her crew shoot back and are fought with the gun a new player has.
##
## With a screen, `--pictures=FOLDER` saves what the player sees.

var ok := true
var boot: Node
var game: Node
var legs: RefCounted ## a Walkabout
var prize := -1
var pictures := ""
var notices: Array[String] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
	RenderingServer.render_loop_enabled = false
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "": print("refused: ", why))
	boot.ui.state.notice.connect(func(words: String, _tone: String) -> void:
		notices.append(words)
		print("notice: ", words))
	await _until(func() -> bool: return not _fight().is_empty() and not _fight()["contacts"].is_empty(), 60)
	if _fight().is_empty():
		print("BOARDING FAILED: no fight to join")
		quit(1)
		return
	await _wait(1.0)
	_key(KEY_3)
	await _until(func() -> bool: return _fight()["target"] != null and _fight().get("clamp") == "ready", 10)
	if _fight().get("clamp") != "ready":
		print("nothing to clamp on to: ", _fight().get("contacts"))
		quit(1)
		return
	say(true, "marked and in reach of the clamps: %s" % [_fight().get("clamp")])
	prize = _fight()["target"]
	await _picture("1_ready")
	_key(KEY_1)
	await _until(func() -> bool: return boot.entities.prizes.has(prize), 5)
	say(boot.entities.prizes.get(prize, {}).get("held") == _fight()["ship"], "clamped on")
	await _wait(3.0)
	await _picture("2_drawing_in")
	await _wait(8.0)
	boot.outside = true
	await _wait(0.5)
	await _picture("3_held")
	boot.outside = false
	say(_fight().get("clamp") == "held", "and the button lets go")

	legs = load("res://boot/walkabout.gd").new()
	legs.boot = boot
	legs.me = game.local_state()["id"]
	legs.ship = game.ship_of(legs.me)
	game.request({"type": "LeaveSeat"})
	await _until(func() -> bool: return game.local_state()["context"] == "foot", 10)
	await _wait(1.5)
	say(await legs._go([0.0, -15.0]) and await legs._open("door_cockpit") and await legs._go([0.0, -13.0], [0.0, -9.6], [-1.75, -9.6], [-1.75, -13.5], [0.6, -13.3]) and await legs._open("door_airlock") and await legs._go([0.6, -15.0], [1.2, -15.6]), "walks into the airlock")
	var tern: Node3D = boot.entities.ships[legs.ship]
	say(await legs._use("Open the door", 1.0), "asks for the outer door")
	await _until(func() -> bool: return tern.group_value("door_side") > 0.9, 15)
	say(tern.group_value("door_side") > 0.9, "and it opens")
	var hers: Node3D = boot.entities.ships[prize]
	var door: Dictionary = hers.data.doors.filter(func(d: Dictionary) -> bool: return "outside" in d["joins"])[0]
	var side := signf(door["pos"].x)
	await _float(func() -> Vector3: return tern.global_transform * Vector3(3.4, -2.05, -15.2), 0.5)
	# Straight out from her door first: a Pick's is between two decks.
	await _float(func() -> Vector3: return hers.global_transform * (door["pos"] + Vector3(side * 3.0, 0.0, 0)), 0.3)
	await _float(func() -> Vector3: return hers.global_transform * (door["pos"] + Vector3(side * 0.9, 0.0, 0)), 0.45) # a Stoat's hull keeps her 0.39 m off
	await _outside(hers, side, door["pos"], "4_from", 0)
	await _outside(hers, side, door["pos"], "4_from", 2)
	await _outside(hers, side, door["pos"], "4_from", 3)
	await _look_at(func() -> Vector3: return hers.global_transform * (door["pos"] + Vector3(0, 1.0, 0)))
	say(boot.hands.use.get("text", "") == "Locked. Cut through the door", "offered: %s" % boot.hands.use.get("text", "nothing"))
	await _picture("4_her_door")
	_key(KEY_L)
	await _wait(0.2)
	await _picture("4_lamp")
	_key(KEY_L)
	_key(KEY_F)
	await _wait(6.0)
	say(boot.hands.use.get("text", "").begins_with("Cutting. Stay by the door"), "offered: %s" % boot.hands.use.get("text", "nothing"))
	await _picture("5_cutting")
	await _outside(hers, side, door["pos"], "5_from", 0)
	await _outside(hers, side, door["pos"], "5_from", 1)
	await _until(func() -> bool: return hers.group_value(door["group"]) > 0.9, 20)
	say(hers.group_value(door["group"]) > 0.9, "she is open")
	say(boot.hands.use.get("text", "") != "Shut the door", "and nothing offers to shut her")
	await _picture("6_open")
	await _outside(hers, side, door["pos"], "6_from", 2)
	await _outside(hers, side, door["pos"], "6_from", 3)
	if game.has_preview("fight"):
		_key(KEY_T)
		await _wait(1.5)
		say(not boot.guns.gun().is_empty(), "her gun is out before she goes in")
	await _float(func() -> Vector3: return hers.global_transform * (door["pos"] - Vector3(side * 1.0, 0, 0)), 0.4)
	if not game.has_preview("fight"):
		await _wait(1.0)
	say(game.ship_of(legs.me) == prize, "inside her")
	await _picture("7_inside")
	if game.has_preview("fight"):
		await _fight_crew()
	else:
		await _until(func() -> bool: return not boot.entities.prizes[prize]["locked"], 5)
	# Whoever dies wakes at home, where she is out of sight.
	if game.has_preview("fight") and (boot.guns.is_down() or not boot.entities.prizes.has(prize)):
		print("     she lost the fight, which can happen: this player stands still and shoots slowly")
	else:
		say(not boot.entities.prizes[prize]["locked"], "her crew are out of it")
		await _take_a_crate(hers)
	print("BOARDING OK" if ok else "BOARDING FAILED")
	game.leave()
	await _wait(0.5)
	legs = null
	boot.queue_free()
	await _wait(0.5)
	quit(0 if ok else 1)


## Floats to the nearest crate in her hold and picks it up.
func _take_a_crate(hers: Node3D) -> void:
	var best := -1
	var at := func(id: int) -> Vector3: return boot.entities.nodes[id].global_position
	for id: int in boot.entities.crates:
		if game.ship_of(id) == prize and (best < 0 or _me().distance_to(at.call(id)) < _me().distance_to(at.call(best))):
			best = id
	say(best >= 0, "there is something in her hold")
	if best < 0:
		return
	# As far as the walls let her, and no higher: there is little room over a crate.
	await _float(func() -> Vector3: return at.call(best) + (_me() - at.call(best)).slide(hers.global_basis.y).limit_length(1.1), 0.5)
	await _look_at(func() -> Vector3: return at.call(best) + hers.global_basis.y * 0.3)
	await _picture("10_crate")
	say(boot.hands.use.get("text", "") == "Pick up the crate", "offered: %s" % boot.hands.use.get("text", "nothing"))
	_key(KEY_F)
	await _wait(1.5)
	say(game.local_state()["person"]["carrying"] == best, "and it is in her hands")
	await _picture("11_carried")


## Goes up to whoever of her crew is nearest and shoots, until nobody is left or the player is down.
func _fight_crew() -> void:
	say(boot.entities.prizes[prize]["locked"], "her crew did not give up")
	var guns: Node = boot.guns
	var seen := {}
	game.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "Fight": seen[e["value"]["type"]] = seen.get(e["value"]["type"], 0) + 1)
	var end := Time.get_ticks_msec() + 60000
	var shown := false
	while Time.get_ticks_msec() < end and boot.entities.prizes.get(prize, {}).get("locked", false) and not guns.is_down():
		var foe := -1
		for id: int in boot.entities.people:
			if id != legs.me and game.ship_of(id) == prize and guns.people.how(id) == "Up" and (foe < 0 or _far(id) < _far(foe)):
				foe = id
		if foe < 0:
			await _wait(0.2)
			continue
		await _face(game.transform_of(foe) * Vector3(0, 1.15, 0) - boot.camera.global_position)
		if not shown:
			shown = true
			await _picture("8_crew")
		for down in [true, false]:
			var e := InputEventMouseButton.new()
			e.button_index = MOUSE_BUTTON_LEFT
			e.pressed = down
			Input.parse_input_event(e)
			await _wait(0.12)
		if guns.loaded() == 0:
			_key(KEY_R)
			await _wait(2.5)
		elif _far(foe) > 2.5:
			boot._press(KEY_W, true)
			await _wait(0.25)
			boot._press(KEY_W, false)
	print("the fight: ", seen, ", player down: ", guns.is_down(), ", ", guns.hurt)
	# They may have shot her in the doorway already, before the counting began.
	say(guns.is_down() or shown and seen.get("Shots", 0) > 0, "somebody is there, and shots are fired")
	await _picture("9_after")


func _far(id: int) -> float:
	return game.transform_of(id).origin.distance_to(_me())


## The doors and what is between them, from a few places in space.
func _outside(hers: Node3D, side: float, door: Vector3, title: String, i: int) -> void:
	if pictures == "":
		return
	var mine: Camera3D = boot.camera
	var cam := Camera3D.new()
	root.add_child(cam)
	var spots := [Vector3(side * 3.0, 2.2, 3.5), Vector3(side * 2.5, -1.5, -4.0), Vector3(side * 1.2, 6.0, 7.0), Vector3(side * 6.0, 14.0, 28.0)]
	cam.global_transform = Transform3D(Basis(), hers.global_transform * (door + spots[i])).looking_at(hers.global_transform * (door + Vector3(side * 0.6, 1.0, 0)), hers.global_basis.y)
	cam.near = 0.05
	cam.far = mine.far
	cam.make_current()
	await _picture("%s_%d" % [title, i])
	mine.make_current()
	cam.queue_free()


func _fight() -> Dictionary:
	return boot.ui.state.combat


func _me() -> Vector3:
	return game.transform_of(legs.me).origin


## On the jets towards a place, facing it, until this near.
func _float(to: Callable, near: float) -> void:
	var left := 25.0
	while left > 0.0:
		var way: Vector3 = to.call() - _me()
		if way.length() < near:
			break
		await _face(way)
		# Short bursts close by: the dampeners stop them in between.
		boot._press(KEY_W, true)
		await _wait(0.1 if way.length() < 2.0 else 0.3)
		boot._press(KEY_W, false)
		await _wait(0.25 if way.length() < 2.0 else 0.05)
		left -= 0.45
	boot._press(KEY_W, false)
	await _wait(0.8)
	if left <= 0.0:
		await _picture("stuck_%.1f" % near)
	say(left > 0.0 or (to.call() - _me()).length() < near, "floats to within %.1f m, now %.2f" % [near, (to.call() - _me()).length()])


func _face(way: Vector3) -> void:
	for i in 3:
		var cam: Basis = boot.camera.global_basis
		var local := cam.inverse() * way.normalized()
		boot.ui.controls.yaw += atan2(-local.x, -local.z)
		boot.ui.controls.pitch += asin(clampf(local.y, -1, 1)) * 0.7
		await _wait(0.05)


func _look_at(at: Callable) -> void:
	for i in 5:
		await _face(at.call() - boot.camera.global_position)
	await _wait(0.3)


func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = code
		e.pressed = down
		Input.parse_input_event(e)


func _picture(title: String) -> void:
	if pictures == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 6:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(pictures.path_join(title + ".png"))
	RenderingServer.render_loop_enabled = false


func say(good: bool, words: String) -> void:
	print("ok   " if good else "FAIL ", words)
	ok = ok and good


func _until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout

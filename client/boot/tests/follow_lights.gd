extends SceneTree
## Calls the towers with the real key, in the running game, and looks for the lights they say to follow: on the way in to
## Vantry and Corrin Ring, and on the way out of a hangar. Prints FOLLOW LIGHTS OK.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/follow_lights.gd
##
## With a screen, `-- --pictures=FOLDER` saves them from the cockpit, and from along the way. `--only=NAME` does one part.

## Out comes before in: a tower does not forget the hangar it gave to a ship that is then put in another one.
## Name, where the ship is put, whose tower, the time of day, and whether she is leaving.
const PARTS := [
	["vantry_day", "flight/vantry", 7, "Noon", false],
	["vantry_night", "flight/vantry", 7, "Night", false],
	["corrin_out", "pad/5/0", 5, "", true],
	["corrin_in", "flight/near", 5, "", false],
]

var ok := true
var boot: Node
var game: Node
var asks: Object
var pictures := ""
var only := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--pictures="):
			pictures = a.trim_prefix("--pictures=")
		if a.begins_with("--only="):
			only = a.trim_prefix("--only=")
	RenderingServer.render_loop_enabled = false
	asks = load("res://test/try_list.gd")
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	await _wait(0.5)
	boot.ui.screen.test_here.emit("Tester", true)
	await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 60)
	await _wait(1.0)
	for ask: Array in [["mend"], ["empty"], ["model", "tern"]]:
		game.request(asks.ask(ask))
	await _wait(1.0)
	say(_lights() == null, "no lights before a tower has said anything")
	for p: Array in PARTS:
		if only == "" or p[0].begins_with(only):
			await _part(p[0], p[1], p[2], p[3], p[4])
	game.leave()
	await _wait(0.5)
	boot.queue_free()
	await _wait(0.5)
	print("FOLLOW LIGHTS OK" if ok else "FOLLOW LIGHTS FAILED")
	quit(0 if ok else 1)


func _part(name: String, spot: String, station: int, hour: String, leaving: bool) -> void:
	if hour != "":
		game.request(asks.ask(["hour", hour]))
		await _wait(2.0)
		await _until(func() -> bool: return boot.ui.state.connected and not boot.ui.state.retrying, 30)
	game.request(asks.ask(["ship", spot]))
	if not await _until(func() -> bool: return boot.ui.state.context == "pilot" and int(game.local_state().get("tower", -1)) == station, 20):
		return say(false, "%s: at the controls near the tower" % name)
	await _wait(0.5)
	boot.ui.controls.throttle = 0.0 # the last flight's would take her out of the hangar before anyone looked
	boot._press(KEY_T, true)
	await _wait(0.2)
	boot._press(KEY_T, false)
	var state := "leaving" if leaving else "cleared"
	await _until(func() -> bool: return game.local_state()["landing"].get("state") == state and _lights() != null, 20)
	var lights := _lights()
	say(lights != null, "%s: the tower's lights are there: %s" % [name, game.local_state()["landing"]])
	if lights == null:
		return
	var way: Dictionary = game.guide_lamps()
	var rows: PackedVector3Array = way["rows"]
	say(way["body"] == station and way["leaving"] == leaving and rows.size() >= 20, "%s: leaving %s, %d lamps in rows, %d round the pad" % [name, way["leaving"], rows.size(), way["edge"].size()])
	# Hung by the port itself, so the ring round the pad is where the ship is told to go.
	var pad := Vector3.ZERO
	for e: Vector3 in way["edge"]:
		pad += lights.to_global(e) / way["edge"].size()
	var away: float = game.local_state()["landing"]["distance"]
	var ship: Vector3 = game.transform_of(game.ship_of(game.local_state()["id"])).origin
	say(absf(pad.distance_to(ship) - away) < 25.0 + away * 0.05, "%s: the ring is %.0f m off, the pad %.0f m" % [name, pad.distance_to(ship), away])
	await _wait(2.0)
	await _picture(name)
	if pictures != "":
		await _along(name, lights, rows)
	# Somewhere else altogether the clearance is over, and so are they.
	game.request(asks.ask(["ship", "flight/sill"]))
	say(await _until(func() -> bool: return _lights() == null, 10), "%s: they go out once the ship is gone" % name)


func _lights() -> Node3D:
	return boot.scenery.guides.hung


## From between the rows, looking along them to the pad, and from beside one lamp.
func _along(name: String, lights: Node3D, rows: PackedVector3Array) -> void:
	boot.set_process(false)
	boot.ui.visible = false
	var up := lights.global_basis.y
	@warning_ignore("integer_division")
	var pairs := rows.size() / 2
	var middle := func(i: int) -> Vector3:
		i = clampi(i, 0, pairs - 1)
		return lights.to_global((rows[i * 2] + rows[i * 2 + 1]) / 2.0)
	for v: Array in [["far", pairs - 1, 5.0], ["half", 10, 4.0], ["near", 3, 3.0]]:
		await _from(middle.call(v[1]) + up * v[2], middle.call(0), up)
		await _picture("%s_%s" % [name, v[0]])
	var lamp := lights.to_global(rows[6])
	await _from(lamp + (middle.call(3) - lamp).normalized() * 3.0 + up * 0.8, lamp, up)
	await _picture(name + "_lamp")
	boot.ui.visible = true
	boot.set_process(true)


func _from(eye: Vector3, to: Vector3, up: Vector3) -> void:
	for i in 40:
		boot.camera.global_transform = Transform3D(Basis.looking_at(to - eye, up), eye)
		var now: Dictionary = game.local_state()
		boot.scenery.run_to(now["time"], eye)
		boot.scenery.light_way(now["lamps"], now["time"])
		var place: Array = game.true_place(eye)
		for part: Node3D in [boot.world, boot.caves, boot.belt]:
			part.global_position = eye
			part.callv("set_view", place)
		await process_frame


func _picture(name: String) -> void:
	if pictures == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 5:
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%s.png" % [pictures, name])
	RenderingServer.render_loop_enabled = false


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame
	return done.call()


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func say(good: bool, what: String) -> void:
	print("ok    " if good else "FAIL  ", what)
	ok = ok and good

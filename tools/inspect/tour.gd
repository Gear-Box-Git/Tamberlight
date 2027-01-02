extends SceneTree
## Plays a route through the running game, in a test world, and takes pictures on the way. See README.md.
##   godot --path client -s "$PWD/tools/inspect/tour.gd" -- route=FILE out=FOLDER [level=high] [size=960x540]
## With strict=1 it ends at the first thing that goes wrong.
## Each run needs an XDG_DATA_HOME of its own, for its world.

## What each line of a route can say. Times are in seconds, directions in degrees clockwise from north.
## On foot:     foot PLACE | walk S | run S | jump S (walking) | face HEADING [PITCH] | turn DEGREES | outside on|off
## In a place:  to X Z (walks there, in the place's own metres) | use POINT (steps up to it, tells what is offered and does it)
##              shut (the screen that it opened)
##              peer X Y Z (faces that spot of the place) | open POINT 0|1 (fails unless that is so)
## In a ship:   ship PLACE | model NAME | throttle 0..1 | mode Work|Air | gear on|off | watch S (how it flies)
##              nose DEGREES S (holds the nose that far above the horizon, wings level, and tells how it flies)
## Anywhere:    hour Morning|Noon|Evening|Night | wait S | key ACTION S | sky (waits for the sky to light the land)
## Pictures:    pic NAME | pano NAME (ahead, right, back, left and down) | near NAME (steps back 5 cm, for flicker)
## PLACE is an id of the test menu, or any place at all: see `anywhere` in crates/tl-sim/src/spots.rs.

var arg := {"route": "", "out": "/tmp/tour", "level": "high", "size": "960x540", "frames": "6", "strict": "0"}
var game: Node
var boot: Node
var ui: Node
var refused: Array[String] = []
var faults := 0
var _nose := ""
var log: FileAccess


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		arg[kv[0]] = kv[1]
	DirAccess.make_dir_recursive_absolute(arg.out)
	log = FileAccess.open(arg.out + "/tour.log", FileAccess.WRITE)
	var wh: PackedStringArray = arg.size.split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	# Frames nobody sees take seconds each without a graphics card.
	RenderingServer.render_loop_enabled = false
	UiSettings.shared().set_value("graphics", arg.level)
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "":
			refused.append(why))
	await _wait(0.5)
	ui.screen.test_here.emit("Tester", true)
	if not await _until(func() -> bool: return ui.state.connected and ui.state.testing, 60):
		return _stop("no test world")
	await _wait(1.0)
	game.request({"type": "Test", "value": {"type": "Safe", "on": true}})
	for line in FileAccess.get_file_as_string(arg.route).split("\n", false):
		var words := line.get_slice("#", 0).split(" ", false)
		if not words.is_empty():
			await _do(words[0], words.slice(1))
			if faults > 0 and arg.strict == "1":
				break
	_stop("")


func _stop(why: String) -> void:
	_say("FAILED: " + why if why != "" else "TOUR DONE, %d steps went wrong" % faults)
	game.leave()
	await _wait(0.5)
	quit(1 if why != "" else 0)


func _do(what: String, with: PackedStringArray) -> void:
	refused.clear()
	if what in ["foot", "ship", "model", "hour"]:
		_say("# %s %s" % [what, with[0]])
	match what:
		"foot", "ship":
			await _ask([what, with[0]])
			# A ship in the air flies on at once, and ground ahead of it is always being built.
			if what == "foot":
				await _settle()
			else:
				await _until(func() -> bool: return not ui.state.retrying and game.local_state().has("ship"), 30)
		"model": await _ask(["model", with[0]])
		"hour":
			var was: float = game.local_state()["time"]
			await _ask(["hour", with[0]])
			await _until(func() -> bool: return not ui.state.retrying and game.local_state().get("time", 0.0) > was + 5.0, 30)
			await _settle()
		"wait": await _wait(float(with[0]))
		"walk", "run", "jump":
			var from := _place()
			_press("foot_forward", true)
			_press("foot_run", what == "run")
			var end := Time.get_ticks_msec() + float(with[0]) * 1000.0
			while Time.get_ticks_msec() < end:
				if what == "jump":
					_press("foot_up", true)
					await _wait(0.1)
					_press("foot_up", false)
				await _wait(0.4)
			_press("foot_run", false)
			_press("foot_forward", false)
			await _wait(0.5)
			var to := _place()
			var far: float = Vector3(to[1] - from[1], to[2] - from[2], to[3] - from[3]).length()
			_say("%s %s s: %.1f m, %s, %s, eyes at %.1f %.1f %.1f" % [what, with[0], far, game.local_state().get("person", {}).get("stance"), _height(), to[1], to[2], to[3]])
			if far < float(with[0]) * 0.5:
				_wrong("hardly moved")
		"face":
			_face(float(with[0]))
			ui.controls.pitch = deg_to_rad(float(with[1])) if with.size() > 1 else 0.0
			await _wait(0.3)
		"turn":
			ui.controls.yaw -= deg_to_rad(float(with[0]))
			await _wait(0.3)
		"outside": boot.outside = with[0] == "on"
		"to": await _walk_to(Vector2(float(with[0]), float(with[1])))
		"peer":
			_look_at(_here().to_global(Vector3(float(with[0]), float(with[1]), float(with[2]))))
			await _wait(0.3)
		"use": await _use(with[0])
		"shut":
			_say("  shuts the screen " + ui.screen_name)
			if ui.screen_name == "":
				_wrong("no screen was open")
			ui.close()
			await _wait(0.3)
		"open":
			var is_open: float = _here().point_open(with[0])
			if is_open != float(with[1]):
				_wrong("%s is %.2f open" % [with[0], is_open])
		"throttle": ui.controls.throttle = float(with[0])
		"mode": ui.controls.flight_mode = with[0]
		"gear": ui.controls.gear_down = with[0] == "on"
		"key":
			_press(with[0], true)
			await _wait(float(with[1]))
			_press(with[0], false)
			await _wait(0.3)
		"watch": await _watch(float(with[0]))
		"nose": await _watch(float(with[1]), float(with[0]))
		"sky": await _draw(24)
		"pic": await _picture(with[0])
		"pano":
			var yaw: float = ui.controls.yaw
			for k: String in ["ahead", "right", "back", "left"]:
				await _wait(0.2)
				await _picture(with[0] + "_" + k)
				ui.controls.yaw -= PI / 2
			ui.controls.yaw = yaw
			ui.controls.pitch = -0.9
			await _wait(0.3)
			await _picture(with[0] + "_down")
			ui.controls.pitch = 0.0
		"near":
			await _picture(with[0] + "_a")
			_press("foot_back", true)
			await _wait(0.06)
			_press("foot_back", false)
			await _wait(0.5)
			await _picture(with[0] + "_b")
		_: _wrong("no step called " + what)
	if not refused.is_empty():
		_wrong("%s %s was refused: %s" % [what, " ".join(with), refused])


func _ask(a: Array) -> void:
	var ask: Dictionary = {"type": "Ship", "model": a[1]} if a[0] == "model" else TryList.ask(a)["value"]
	game.request({"type": "Test", "value": ask})
	await _wait(1.0)


## Until ground, caves and rocks round the camera are built, and outposts, which come a little each frame.
func _settle() -> void:
	await _until(func() -> bool: return not ui.state.retrying and game.local_state().has("id"), 30)
	await _wait(1.0)
	var quiet := [0]
	var done := await _until(func() -> bool:
		var left := 0
		for part: Node in [boot.world, boot.caves, boot.belt]:
			left += int(part.surroundings.get("unfinished", 0))
		quiet[0] = quiet[0] + 1 if left == 0 else 0
		return quiet[0] > 20, 60)
	if not done:
		_wrong("the ground is never finished")
	await _wait(2.0)


func _draw(frames: int) -> void:
	RenderingServer.render_loop_enabled = true
	for i in frames:
		await RenderingServer.frame_post_draw


func _picture(name: String) -> void:
	await _draw(int(arg.frames))
	var im := root.get_texture().get_image()
	RenderingServer.render_loop_enabled = false
	im.save_jpg("%s/%s.jpg" % [arg.out, name], 0.92)
	_say("pic %s at %s, %s, %s" % [name, _place(), _height(), boot._where().replace("\t", " ")])


## Flies on for a while and tells how: a ship should not be hurt, warned about or moved in a jump by flying over open country.
## With `nose` it is flown by key, as by a player, towards that many degrees above the horizon.
func _watch(seconds: float, nose := INF) -> void:
	var said := {}
	var g := 0.0
	var last := -5000
	var steps: Array[String] = []
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while Time.get_ticks_msec() < end:
		var s: Dictionary = game.local_state().get("ship", {})
		if s.is_empty():
			return _wrong("no ship")
		var now := Time.get_ticks_msec()
		for key: String in ["stalling", "too_hot", "sinking_fast", "too_fast_for_gear", "flap_jammed", "gear_lost", "panels_lost"]:
			if s[key]:
				said[key] = true
		g = maxf(g, s.g)
		if now - last >= 5000:
			steps.append("%s at %.0f m/s" % ["%.0f m" % s.height if s.height != null else "in space", s.speed] + ("" if nose == INF else ", " + _nose))
			last = now
		if s.hull < 1.0:
			said["hull %.2f" % s.hull] = true
		if nose != INF:
			_steer(deg_to_rad(nose))
		await _wait(0.1)
	for key: String in ["pitch_up", "pitch_down", "roll_left", "roll_right"]:
		_press(key, false)
	_say("  %s; most %.1f g; %s" % [", ".join(steps), g, "no warnings" if said.is_empty() else ", ".join(said.keys())])


func _steer(nose: float) -> void:
	var p := _place()
	var up := Vector3(p[1], p[2], p[3]).normalized()
	var axes: Basis = boot.camera.global_basis
	var off := nose - asin(clampf((-axes.z).dot(up), -1, 1))
	var lean := axes.x.dot(up)
	_press("pitch_up", off > 0.05)
	_press("pitch_down", off < -0.05)
	_press("roll_left", lean < -0.06)
	_press("roll_right", lean > 0.06)
	_nose = "nose %.0f°" % rad_to_deg(nose - off)


func _place() -> Array:
	return game.true_place(boot.camera.global_position)


func _height() -> String:
	var s: Dictionary = boot.world.surroundings
	return "altitude %.1f, dust %.2f" % [s.get("altitude", 0.0), s.get("dust", 0.0)]


## Turns someone on foot to a heading. Drawn axes are those of the moon they stand on.
func _face(heading: float) -> void:
	var p := _place()
	var up := Vector3(p[1], p[2], p[3]).normalized()
	var east := Vector3.UP.cross(up).normalized()
	var north := up.cross(east)
	var a := deg_to_rad(heading)
	var ahead: Vector3 = (-boot.camera.global_basis.z).slide(up)
	ui.controls.yaw += ahead.signed_angle_to(north * cos(a) + east * sin(a), up)


## The place nearest to whoever plays.
func _here() -> Place:
	var near: Place = null
	for p: Place in boot.entities.places.values():
		var d := p.global_position.distance_to(boot.camera.global_position)
		if near == null or d < near.global_position.distance_to(boot.camera.global_position):
			near = p
	return near


func _look_at(spot: Vector3) -> void:
	var up := _here().global_basis.y.normalized()
	var way: Vector3 = spot - boot.camera.global_position
	ui.controls.yaw += (-boot.camera.global_basis.z).slide(up).signed_angle_to(way.slide(up), up)
	ui.controls.pitch = asin(clampf(way.normalized().dot(up), -1.0, 1.0))


func _walk_to(spot: Vector2, near := 0.3) -> void:
	_press("foot_forward", true)
	var there := await _until(func() -> bool:
		var at: Vector3 = _here().to_local(boot.camera.global_position)
		_look_at(_here().to_global(Vector3(spot.x, at.y, spot.y)))
		return Vector2(at.x, at.z).distance_to(spot) < near, 30)
	_press("foot_forward", false)
	await _wait(0.4)
	var at: Vector3 = _here().to_local(boot.camera.global_position)
	_say("  stands at %.1f %.1f %.1f of %s" % [at.x, at.y, at.z, _here().place])
	if not there:
		_wrong("never reached %s" % spot)


func _use(point: String) -> void:
	var found: Array = _here().points().filter(func(q: Dictionary) -> bool: return q["name"] == point)
	if found.is_empty():
		return _wrong("no point called " + point)
	await _walk_to(Vector2(found[0]["at"][0], found[0]["at"][2]), 0.9)
	# The switch itself, or for what has no part that moves, where it is.
	var spot := Place._v(found[0]["origin"])
	_look_at(_here().to_global(spot if spot != Vector3.ZERO else Place._v(found[0]["at"]) + Vector3.UP * 0.5))
	await _wait(0.5)
	_say("  offered: %s %s" % [boot.hands.use.get("text", "nothing"), boot.hands.use.get("why", "")])
	_press("use", true)
	await _wait(0.1)
	_press("use", false)
	await _wait(1.0)


func _press(action: String, down: bool) -> void:
	var key := InputEventKey.new()
	key.physical_keycode = UiBindings.key_code(UiBindings.shared().get_binding(action, "keys").trim_prefix("key:"))
	key.pressed = down
	Input.parse_input_event(key)


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call():
		if Time.get_ticks_msec() > end:
			return false
		await process_frame
	return true


func _wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func _wrong(what: String) -> void:
	faults += 1
	_say("WRONG: " + what)


func _say(what: String) -> void:
	print(what)
	log.store_line(what)
	log.flush()

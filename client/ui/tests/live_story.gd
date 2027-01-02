extends SceneTree
## Two chapters of "Second Place" with real keys in the real game, in a new test world: a talk with a
## choice, then work with the hand tool. Then a word with one of the residents. About a minute.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://ui/tests/live_story.gd
##
## Needs both programs in client/bin, like live.gd.

var boot: Node3D
var ui: CanvasLayer # naming its class here would load it before the game is there
var ok := true
var heard: Array = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DirAccess.dir_exists_absolute("user://test"):
		print("FAIL  Set XDG_DATA_HOME to an empty folder first. This one belongs to a real player.")
		quit(1)
		return
	UiSettings.shared().path = "user://test_settings.cfg"
	UiBindings.shared().path = "user://test_settings.cfg"
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	ui = boot.ui
	ui.state.said.connect(func(d: Dictionary) -> void: heard.append(d["text"]))
	Game_().play_test("Ann", true)
	await _until(func() -> bool: return ui.state.connected and ui.state.story.get("open", false), 30)
	await _warn()
	await _tune()
	await _greet()
	Game_().leave()
	print("LIVE STORY OK" if ok else "LIVE STORY FAILED")
	quit(0 if ok else 1)


func _warn() -> void:
	print("-- talking to Vex")
	await _join("warn")
	_say(_tale()["chapter"] != "" and _tale()["state"] == "on", "in the story: %s" % _tale()["chapter"])
	await _until(func() -> bool: return boot.story.people().any(func(p: Dictionary) -> bool: return p["who"] == "vex"), 20)
	var vex: Array = boot.story.people().filter(func(p: Dictionary) -> bool: return p["who"] == "vex")
	_say(vex.size() == 1, "Vex is there, with %s" % [boot.story.people().map(func(p: Dictionary) -> String: return p["name"])])
	if vex.is_empty():
		return
	var marks: Array = ui.state.markers.filter(func(m: Dictionary) -> bool: return m["name"] == vex[0]["name"])
	_say(ui.state.objective.get("title") == "Second Place", "told what to do: %s" % ui.state.objective)
	await _walk(vex[0]["at"], 1.8)
	_say(_offered("use").begins_with("Talk to Vex"), "offered: %s, marker %s" % [_offered("use"), marks])
	await _tap(KEY_F)
	await _until(func() -> bool: return ui.screen is UiTalkScreen and not ui.screen.lines.is_empty(), 5)
	_say(ui.screen is UiTalkScreen, "he answers")
	if not ui.screen is UiTalkScreen:
		return
	var talk: UiTalkScreen = ui.screen
	while not talk._last():
		await _tap(KEY_F)
	_say(talk.choices().size() >= 2, "then asks: %s" % [talk.choices().map(func(b: Button) -> String: return b.text)])
	await _tap(KEY_1)
	await _until(func() -> bool: return _tale().get("ask") == null, 5)
	_say(_tale().get("ask") == null, "answered. Next: %s" % _tale()["objective"])
	await _until(func() -> bool: return ui.screen == null or not talk.waiting, 5)
	for i in 12:
		if ui.screen != null:
			await _tap(KEY_1)
	await _until(func() -> bool: return ui.screen == null, 5)
	_say(ui.screen == null, "and the talk is over")


func _tune() -> void:
	print("-- work with the hand tool")
	await _join("tune")
	var mark := func() -> Dictionary:
		var all: Array = Game_().local_state().get("marks", [])
		return all[0] if not all.is_empty() else {}
	await _until(func() -> bool: return not mark.call().is_empty(), 10)
	_say(mark.call().get("tool") == "Patch", "something to seal: %s" % [mark.call()])
	if mark.call().is_empty():
		return
	await _walk(mark.call()["position"], 2.0)
	await _tap(KEY_T)
	for step: String in ["Patch", "Scan"]:
		if boot.tools.head != step:
			await _tap(KEY_T)
		_say(boot.tools.head == step and _offered("tool_use") == boot.tools.DEEDS[step], "%s in hand, offered: %s" % [boot.tools.head, _offered("tool_use")])
		var before: Dictionary = ui.state.objective
		_mouse(true)
		await _until(func() -> bool: return ui.state.objective != before, 12)
		_mouse(false)
		_say(ui.state.objective != before, "done. Now: %s" % [ui.state.objective["steps"][-1]["text"]])
	_say(heard.size() > 0, "Rosa spoke: %s" % [heard])
	await _walk(mark.call()["position"], 1.4)
	_say(_offered("use") == "Read the docket at the end of the bench", "offered: %s" % _offered("use"))
	await _tap(KEY_F)
	await _until(func() -> bool: return _tale()["notes"] != null and not _tale()["notes"].is_empty(), 5)
	_say(not _tale()["notes"].is_empty(), "found: %s" % [_tale()["notes"]])
	_say(_tale()["chapter"] != "" and "Vex" in str(ui.state.objective), "on to: %s" % ui.state.objective)


func _greet() -> void:
	print("-- small talk with one of the many")
	Game_().request({"type": "Test", "value": {"type": "Go", "to": "vantry/npc_street_1", "ship": false}})
	await create_timer(2.0).timeout
	var many := func() -> Array: return boot.story.people().filter(func(p: Dictionary) -> bool: return p.has("resident"))
	await _until(func() -> bool: return many.call().size() >= 3, 30)
	_say(many.call().size() >= 3, "about: %s" % [many.call().map(func(p: Dictionary) -> String: return p["name"])])
	if many.call().is_empty():
		return
	var me: Vector3 = boot.camera.global_position
	var all: Array = many.call()
	all.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return me.distance_to(a["at"]) < me.distance_to(b["at"]))
	await _walk(all[0]["at"], 1.6)
	_say(_offered("use") == "Talk to " + all[0]["name"], "offered: %s" % _offered("use"))
	await _tap(KEY_F)
	await _until(func() -> bool: return ui.screen is UiTalkScreen and not ui.screen.lines.is_empty(), 5)
	_say(ui.screen is UiTalkScreen and ui.screen.lines[-1]["who"] == all[0]["name"], "says: %s" % [ui.screen.lines if ui.screen is UiTalkScreen else []])


func Game_() -> Node:
	return root.get_node("Game")


func _tale() -> Dictionary:
	return ui.state.tale()


## The start of a chapter, in the test world.
func _join(chapter: String) -> void:
	heard.clear()
	Game_().request({"type": "Test", "value": {"type": "Go", "to": "pad/5/0", "ship": true}})
	Game_().request({"type": "Test", "value": {"type": "Story", "story": "second_place", "chapter": chapter}})
	await _until(func() -> bool: return ui.state.context == "foot" and not _tale().is_empty() and boot.camera.rig != null, 20)
	_say(not _tale().is_empty() and ui.state.context == "foot", "standing there, following %s" % ui.state.story.get("following"))
	await create_timer(1.5).timeout


## What the interface offers for a key now.
func _offered(action: String) -> String:
	for p: Dictionary in ui.state.prompts:
		if p["action"] == action:
			return p["text"]
	return ""


## Turns to a point and walks up to it.
func _walk(to: Vector3, near: float) -> void:
	var end := Time.get_ticks_msec() + 10000
	while Time.get_ticks_msec() < end:
		var cam: Camera3D = boot.camera
		var way := to - cam.global_position
		var flat := way.slide(cam.global_basis.y)
		var on := cam.global_transform.basis.inverse() * way
		ui.controls.yaw += clampf(atan2(-on.x, -on.z), -0.1, 0.1)
		if flat.length() > 0.5:
			ui.controls.pitch += clampf(atan2(on.y, Vector2(on.x, on.z).length()), -0.1, 0.1)
		var aimed := absf(on.x) < 0.1 * way.length() and on.z < 0.0
		_key(KEY_W, aimed and flat.length() > near)
		if aimed and flat.length() <= near and absf(on.y) < 0.15 * way.length():
			break
		await process_frame
	_key(KEY_W, false)
	await create_timer(0.3).timeout


func _tap(code: Key) -> void:
	_key(code, true)
	await create_timer(0.08).timeout
	_key(code, false)
	await create_timer(0.12).timeout


func _key(code: Key, down: bool) -> void:
	if Input.is_physical_key_pressed(code) == down:
		return
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _mouse(down: bool) -> void:
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_LEFT
	e.pressed = down
	Input.parse_input_event(e)


func _until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + int(seconds * 1000.0)
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func _say(good: bool, words: String) -> void:
	print("%s  %s" % ["ok  " if good else "FAIL", words])
	ok = ok and good

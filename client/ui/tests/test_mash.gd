extends UiTest
## Random keys and buttons in every state. The runner turns any script error into a failure.

const Root := preload("res://ui/tests/test_root.gd")
const Everywhere := preload("res://ui/tests/test_everywhere.gd")

const KEYS: Array[Key] = [KEY_ESCAPE, KEY_TAB, KEY_ENTER, KEY_SPACE, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_A, KEY_B, KEY_C, KEY_D, KEY_E, KEY_F, KEY_G, KEY_H, KEY_J, KEY_K,
	KEY_L, KEY_M, KEY_N, KEY_P, KEY_Q, KEY_R, KEY_S, KEY_T, KEY_V, KEY_W, KEY_X, KEY_Z, KEY_1, KEY_6, KEY_SHIFT, KEY_CTRL, KEY_BACKSPACE, KEY_DELETE, KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END, KEY_F1, KEY_F2, KEY_F3]
const BACK := {"keys": KEY_ESCAPE, "pad": JOY_BUTTON_START, "stick": 7}

var rng := RandomNumberGenerator.new()


func _button(device: String, which: int, down: bool) -> InputEvent:
	if device == "keys":
		return key(which as Key, down)
	var e := InputEventJoypadButton.new()
	e.button_index = which as JoyButton
	e.pressed = down
	e.device = 7
	if device == "pad": e.set_meta("pad", true)
	return e


func _press(device: String, which: int) -> void:
	Input.parse_input_event(_button(device, which, true))
	await frames(1)
	Input.parse_input_event(_button(device, which, false))
	await frames(1)


func _shake(ui: UiRoot) -> void:
	var now: Dictionary = ui.link.game.now
	match rng.randi_range(0, 11):
		10:
			var name: String = UiRoot.SCREENS.keys()[rng.randi_range(0, UiRoot.SCREENS.size() - 1)]
			if ui.state.connected and not name in ["title", "servers"]: ui.open(name)
		11: now["connected"] = rng.randf() < 0.5
		0: now["context"] = ["foot", "pilot", "menu"][rng.randi_range(0, 2)]
		1: now["terminal"] = ["jobs", "map", "", "trade", "nonsense"][rng.randi_range(0, 4)]
		2: ui.state.notice.emit("Something happened", ["good", "danger", ""][rng.randi_range(0, 2)])
		3: ui.state.said.emit({"who": "Juno", "text": "Hello there", "channel": "Party", "kind": "chat"})
		4: now["deals"] = [{"open": true}, UiDemo.deals(), UiDemo.deals().merged({"swap": UiDemo.swap(), "works": UiDemo.works()}), {}][rng.randi_range(0, 3)]
		5: ui.state.retrying = rng.randf() < 0.3
		6:
			var s := UiState.new()
			if rng.randf() < 0.5: Everywhere.extreme(s)
			else: UiDemo.fill(s, ["foot", "air", "space"][rng.randi_range(0, 2)])
			for k in ["jobs", "offers", "crew", "person", "ship", "landing", "burn", "places", "money", "money_log", "objective", "prompts", "markers"]:
				now[k] = s.get(k)
			now["story"] = Everywhere._tales(rng.randf() < 0.5)
		7: now["wick"] = [{}, UiDemo.wick(rng.randf()), {"dark_s": 3.0}, UiDemo.flame(Vector2(rng.randf(), rng.randf()), "Kicks", rng.randf())][rng.randi_range(0, 3)]
		8: tree.root.size = Everywhere.SIZES[rng.randi_range(0, Everywhere.SIZES.size() - 1)]
		9: now["ship"] = {"hull": rng.randf() - 0.2, "mode": ["Air", "Work", "Travel"][rng.randi_range(0, 2)]}


func _mash(device: String, rounds: int) -> void:
	var made: UiTest = Root.new()
	made.tree = tree
	rng.seed = hash(device + OS.get_environment("MASH"))
	var ui: UiRoot = made._ui()
	ui.quit = func() -> void: pass
	await made._join(ui)
	var visited := {}
	var path: Array = []
	for i in rounds:
		path.clear()
		for j in 60:
			var which: int = KEYS[rng.randi_range(0, KEYS.size() - 1)] if device == "keys" else rng.randi_range(0, 14)
			path.append(which)
			await _press(device, which)
			visited[ui.screen_name] = true
			if rng.randf() < 0.08: _shake(ui)
			if device == "keys" and rng.randf() < 0.1:
				var click := InputEventMouseButton.new()
				click.button_index = MOUSE_BUTTON_LEFT
				click.position = Vector2(rng.randf(), rng.randf()) * tree.root.get_visible_rect().size
				for down in [true, false]:
					click = click.duplicate()
					click.pressed = down
					Input.parse_input_event(click)
			if ui.screen != null and ui.screen_name != "":
				await frames(1)
				var has := tree.root.gui_get_focus_owner()
				if ui.screen != null and has == null:
					await _press(device, KEY_DOWN if device == "keys" else JOY_BUTTON_DPAD_DOWN) # any direction brings it back
					await frames(1)
					has = tree.root.gui_get_focus_owner()
				if ui.screen != null and (has == null or not ui.screen.is_ancestor_of(has)):
					check(false, "%s: nothing has focus on %s after %s" % [device, ui.screen_name, path.slice(-6)])
					ui.free()
					return
		# Whatever happened, the player can always get back to the game.
		var now: Dictionary = ui.link.game.now
		now.merge({"connected": true, "context": "foot", "terminal": "", "deals": {}, "wick": {}}, true)
		ui.state.retrying = false
		await frames(3)
		if not ui.state.connected or ui.screen_name == "title":
			ui.state.take({"connected": true})
			await frames(2)
		var left := 12
		while ui.screen_name != "" and left > 0:
			await _press(device, BACK[device])
			left -= 1
		if ui.screen_name != "":
			check(false, "%s: stuck on %s, bindings %s, after %s" % [device, ui.screen_name, UiBindings.shared().get_binding("menu", device), path])
			break
	print("%s saw %s" % [device, visited.keys()])
	ui.free()
	tree.root.size = Vector2i(UiStyle.REF)


func test_a_direction_brings_lost_focus_back() -> void:
	var made: UiTest = Root.new()
	made.tree = tree
	var ui: UiRoot = made._ui()
	ui.open("servers")
	await frames(3)
	tree.root.gui_get_focus_owner().release_focus()
	await _press("keys", KEY_DOWN)
	await frames(1)
	check(tree.root.gui_get_focus_owner() != null, "arrow keys work again")
	ui.free()


func test_mash_keys() -> void: await _mash("keys", 8)
func test_mash_pad() -> void: await _mash("pad", 8)
func test_mash_stick() -> void: await _mash("stick", 8)

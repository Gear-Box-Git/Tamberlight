extends UiTest
## The keys on the screen, worked through a whole interface as a controller or flight stick would.

const Root := preload("res://ui/tests/test_root.gd")
const Everywhere := preload("res://ui/tests/test_everywhere.gd")


func _ui() -> UiRoot:
	UiServersScreen.path = "user://test_servers.cfg"
	DirAccess.remove_absolute(UiServersScreen.path)
	var made: UiTest = Root.new()
	made.tree = tree
	return made._ui()


func _join(ui: UiRoot) -> void:
	ui.link.game.now = {"connected": true, "context": "foot"}
	await frames(3)


func _button(device: String, which: JoyButton, down: bool) -> InputEvent:
	var e := InputEventJoypadButton.new()
	e.button_index = which
	e.pressed = down
	e.device = 7
	if device == "pad": e.set_meta("pad", true)
	return e


func _press(which: JoyButton, device := "pad") -> void:
	Input.parse_input_event(_button(device, which, true))
	await frames(2)
	Input.parse_input_event(_button(device, which, false))
	await frames(2)


func _type_key(code: Key, ch := "") -> void:
	for down in [true, false]:
		var e := key(code, down)
		e.unicode = ch.unicode_at(0) if ch != "" and down else 0
		Input.parse_input_event(e)
		await frames(2)


## Walks to a key by directions and presses it, as a flight stick must.
func _choose(ui: UiRoot, words: String, device := "stick") -> void:
	var k := ui.keyboard
	var to := Vector2i(-1, -1)
	for y in k.rows.size():
		for x in k.rows[y].size():
			var b: Button = k.rows[y][x]
			if b.text == words or b.get_meta("does") == words:
				to = Vector2i(x, y)
	check(to.x >= 0, "there is a key '%s'" % words)
	if to.x < 0: return
	for i in 20:
		if k.at.y == to.y: break
		await _press(JOY_BUTTON_DPAD_DOWN, device)
	for i in 20:
		if k.at.x == to.x: break
		await _press(JOY_BUTTON_DPAD_RIGHT, device)
	same(k.at, to, "walked to '%s'" % words)
	await _press(JOY_BUTTON_A, device)


func _servers(ui: UiRoot) -> UiServersScreen:
	ui.open("servers")
	await frames(3)
	var s: UiServersScreen = ui.screen
	s.name_edit.grab_focus()
	await frames(2)
	return s


func _done(ui: UiRoot) -> void:
	ui.free()
	Input.flush_buffered_events()


func test_comes_up_for_a_pad_and_a_stick_only() -> void:
	for device: String in ["pad", "stick"]:
		var ui := _ui()
		var s := await _servers(ui)
		await _press(JOY_BUTTON_A, device)
		check(ui.keyboard.is_open() and ui.keyboard.field == s.name_edit, device + " brings up the keys")
		check(ui.controls.typing, device + ": nothing else acts")
		_done(ui)
	var ui := _ui()
	var s := await _servers(ui)
	await _type_key(KEY_ENTER)
	check(not ui.keyboard.is_open(), "not with a keyboard in hand")
	s.join_button.grab_focus()
	await _press(JOY_BUTTON_A)
	check(not ui.keyboard.is_open(), "nor on a button")
	_done(ui)


func test_a_name_and_an_address_by_directions_and_accept_alone() -> void:
	var ui := _ui()
	var s := await _servers(ui)
	var asked := []
	s.join.connect(func(a: String, n: String) -> void: asked.append([a, n]))
	await _press(JOY_BUTTON_A, "stick")
	await _choose(ui, "shift")
	for ch: String in ["S", "a", "m"]:
		await _choose(ui, ch)
	await _choose(ui, "done")
	same(s.name_edit.text, "Sam", "the name")
	check(not ui.keyboard.is_open(), "Done puts the keys away")
	same(ui.screen_name, "servers", "and leaves the screen")
	s.address_edit.grab_focus()
	await _press(JOY_BUTTON_A, "stick")
	for ch in "[::1]:7000":
		await _choose(ui, ch)
	same(s.address_edit.text, "[::1]:7000", "the address")
	await _choose(ui, "done")
	same(asked, [["[::1]:7000", "Sam"]], "Done sends it as Enter would")
	_done(ui)


func test_shift_delete_and_the_longest() -> void:
	var ui := _ui()
	var s := await _servers(ui)
	var heard := []
	s.name_edit.text_changed.connect(func(t: String) -> void: heard.append(t))
	await _press(JOY_BUTTON_A)
	await _choose(ui, "shift")
	await _choose(ui, "A")
	await _choose(ui, "b")
	same(s.name_edit.text, "Ab", "Shift is for one letter")
	same(heard, ["A", "Ab"], "each change is told once")
	await _choose(ui, "shift")
	await _choose(ui, "shift")
	await _choose(ui, "C")
	await _choose(ui, "D")
	same(s.name_edit.text, "AbCD", "twice holds it")
	await _choose(ui, "shift")
	await _choose(ui, "delete")
	same(s.name_edit.text, "AbC", "the Delete key")
	await _press(JOY_BUTTON_X)
	same(s.name_edit.text, "Ab", "X deletes")
	await _press(JOY_BUTTON_Y)
	same(s.name_edit.text, "Ab ", "Y is space")
	await _press(JOY_BUTTON_LEFT_SHOULDER)
	same(ui.keyboard.shift, 1, "LB is shift")
	for i in 5: await _press(JOY_BUTTON_X)
	same([s.name_edit.text, heard[-1]], ["", ""], "to the last letter and no further")
	s.name_edit.max_length = 3
	for i in 5: await _press(JOY_BUTTON_Y)
	same(s.name_edit.text.length(), 3, "no longer than the field allows")
	Input.parse_input_event(_button("pad", JOY_BUTTON_X, true))
	var until := Time.get_ticks_msec() + 900
	while Time.get_ticks_msec() < until: await frames(1)
	Input.parse_input_event(_button("pad", JOY_BUTTON_X, false))
	await frames(2)
	same(s.name_edit.text, "", "held, it goes on deleting")
	_done(ui)


func test_a_stick_has_no_short_cuts() -> void:
	var ui := _ui()
	var s := await _servers(ui)
	s.name_edit.text = "Sam"
	await _press(JOY_BUTTON_A, "stick")
	await _press(JOY_BUTTON_X, "stick")
	await _press(JOY_BUTTON_Y, "stick")
	same(s.name_edit.text, "Sam", "other buttons of a stick change nothing")
	_done(ui)


func test_cancel_closes_the_keys_and_not_the_screen() -> void:
	for device: String in ["pad", "stick"]:
		var ui := _ui()
		var s := await _servers(ui)
		await _press(JOY_BUTTON_A, device)
		await _choose(ui, "q", device)
		await _press(JOY_BUTTON_B, device)
		check(not ui.keyboard.is_open(), "closed")
		same([ui.screen_name, s.name_edit.text], ["servers", "q"], "the screen and the words stay")
		same(tree.root.gui_get_focus_owner(), s.name_edit, "still on the field")
		await _press(JOY_BUTTON_DPAD_DOWN, device)
		same(tree.root.gui_get_focus_owner(), s.address_edit, "and the directions lead on")
		await _press(JOY_BUTTON_B, device)
		same(ui.screen_name, "title", "the next press leaves the screen")
		_done(ui)


func test_typing_on_a_keyboard_puts_the_keys_away() -> void:
	var ui := _ui()
	var s := await _servers(ui)
	s.name_edit.text = "Sa"
	await _press(JOY_BUTTON_A)
	await _type_key(KEY_M, "m")
	check(not ui.keyboard.is_open(), "put away")
	same(s.name_edit.text, "Sam", "the letter goes in after what was there")
	await _press(JOY_BUTTON_A)
	await _type_key(KEY_ESCAPE)
	check(not ui.keyboard.is_open(), "Esc closes the keys")
	same(ui.screen_name, "servers", "and only the keys")
	_done(ui)


func test_chat_is_sent_from_a_controller() -> void:
	for device: String in ["pad", "stick"]:
		var ui := _ui()
		await _join(ui)
		# The chat buttons are held pairs, which the controls make into the action.
		var pair: Array = [JOY_BUTTON_LEFT_SHOULDER, JOY_BUTTON_DPAD_RIGHT] if device == "pad" else [JOY_BUTTON_B, JOY_BUTTON_BACK + 2]
		var want := UiBindings.parse(UiBindings.shared().get_binding("chat", device))
		if device == "stick":
			pair = [int(str(want["hold"]).trim_prefix("b")), int(str(want["input"]).trim_prefix("b"))]
		for b: int in pair:
			Input.parse_input_event(_button(device, b as JoyButton, true))
			await frames(2)
		for b: int in pair:
			Input.parse_input_event(_button(device, b as JoyButton, false))
			await frames(2)
		check(ui.hud.chat.visible and ui.keyboard.is_open(), device + ": the chat button opens chat with the keys up")
		same(ui.keyboard.field, ui.hud.chat.edit, "on the chat line")
		await _choose(ui, "h", device)
		await _choose(ui, "i", device)
		await _choose(ui, "done", device)
		check(ui.link.game.calls.any(func(c: Array) -> bool: return c[0] == "request" and "hi" in str(c[1])), "sent: %s" % [ui.link.game.calls])
		check(not ui.hud.chat.visible and not ui.keyboard.is_open(), "and both are gone")
		same(ui.screen_name, "", "no menu came up")
		check(not ui.controls.typing and not ui.controls.blocked, "the controls are free again")
		_done(ui)


func test_cancel_in_chat_closes_chat_and_chooses_who_hears() -> void:
	var ui := _ui()
	await _join(ui)
	ui.state.crew = [{"name": "Ari"}]
	ui.controls._use_device("pad")
	ui.hud.chat.open()
	await frames(3)
	await _choose(ui, "extra", "pad")
	same(ui.hud.chat.channel, "Party", "the party")
	same(ui.keyboard._title.text, "To party", "said above the words")
	await _press(JOY_BUTTON_B)
	check(not ui.hud.chat.visible and not ui.keyboard.is_open(), "B closes both")
	same(ui.screen_name, "", "and opens nothing")
	_done(ui)


func test_a_field_built_anew_is_taken_on() -> void:
	var ui := _ui()
	var s := await _servers(ui)
	var old := s.name_edit
	old.set_meta("key", "name")
	await _press(JOY_BUTTON_A)
	var new := LineEdit.new()
	new.set_meta("key", "name")
	new.text = "Jo"
	old.add_sibling(new)
	old.get_parent().remove_child(old)
	old.queue_free()
	s.name_edit = new
	new.grab_focus()
	await frames(2)
	await _choose(ui, "e", "pad")
	same(new.text, "Joe", "typed into the new one")
	new.get_parent().remove_child(new)
	new.queue_free()
	await frames(12)
	check(not ui.keyboard.is_open(), "with no field the keys go")
	_done(ui)


func test_every_key_is_reached_and_nothing_cut_off() -> void:
	var r := tree.root
	for text: float in Everywhere.TEXTS:
		UiSettings.shared().set_value("text_scale", text)
		for device: String in ["pad", "stick"]:
			var ui := _ui()
			await _join(ui)
			ui.state.crew = [{"name": "Ari"}]
			ui.controls._use_device(device)
			ui.hud.chat.open()
			ui.hud.chat.edit.text = "WWWW wide words ".repeat(15)
			ui.keyboard._take(ui.hud.chat.edit)
			for dims: Vector2i in Everywhere.SIZES:
				r.size = dims
				await frames(3)
				for f in Everywhere.faults(ui.keyboard, r.get_visible_rect()):
					check(false, "%s, %s, text %s: %s" % [device, dims, text, f])
			var met := {}
			var k := ui.keyboard
			for y in k.rows.size():
				for x in k.rows[k.at.y].size():
					met[k.rows[k.at.y][k.at.x]] = true
					await _press(JOY_BUTTON_DPAD_RIGHT, device)
				await _press(JOY_BUTTON_DPAD_DOWN, device)
			var all := 0
			for row: Array in k.rows: all += row.size()
			same(met.size(), all, "every key, at text %s with a %s" % [text, device])
			_done(ui)
	r.size = Vector2i(UiStyle.REF)

extends UiTest


func _controls(context: String) -> UiControls:
	var c := UiControls.new()
	c.context = context
	tree.root.add_child(c)
	c.set_process(false)
	return c


func test_every_action_bound_everywhere() -> void:
	for d in UiBindings.DEVICES:
		for id in UiActions.ALL:
			var b := UiBindings.shared().get_binding(id, d)
			check(not UiBindings.parse(b).is_empty(), "%s on %s: '%s'" % [id, d, b])
			same(UiBindings.shared().clashes(id, d, b), [] as Array[String], "%s on %s clashes" % [id, d])


func test_one_handed_layouts() -> void:
	# A key may sit in the middle, but no key may be on the far side of the other half.
	var far := {"left": "YUIOPHJKLNM,./;'[]-=7890", "right": "QWERTASDFGZXCVB12345"}
	for layout in far:
		UiBindings.shared().reset("keys", layout)
		for id in UiActions.ALL:
			var b := UiBindings.shared().get_binding(id, "keys")
			check(b.begins_with("key:"), "%s %s needs a mouse" % [layout, id])
			check(not UiBindings.parse(b).is_empty(), "%s %s: '%s'" % [layout, id, b])
			var word := UiBindings.describe(b)
			check(not (word.length() == 1 and word in far[layout] and not (layout == "left" and word == "H")), "%s %s is on the other side: %s" % [layout, id, word])
			same(UiBindings.shared().clashes(id, "keys", b), [] as Array[String], "%s %s clashes" % [layout, id])


func test_flying_answers_quickly() -> void:
	var c := _controls("pilot")
	c.feed(key(KEY_SHIFT))
	c.poll()
	for i in 25: c.pilot_input(0.02)
	same(c.throttle, 1.0, "full power within half a second")
	check(not c.pilot_input(0.02)["boost"], "no boost unless asked")
	c.feed(key(KEY_SHIFT, false))
	c.feed(key(KEY_R))
	c.poll()
	check(c.pilot_input(0.02)["boost"], "R boosts while held")
	c.feed(key(KEY_R, false))
	c.poll()
	check(not c.pilot_input(0.02)["boost"], "and stops when let go")
	var push := InputEventMouseMotion.new()
	push.relative = Vector2(130, 0)
	c.feed(push)
	c.poll()
	same(c.pilot_input(0.001)["rotate"].y, -1.0, "a short push of the mouse is a full turn")
	for i in 25: c.pilot_input(0.02)
	check(absf(c.pilot_input(0.02)["rotate"].y) < 0.15, "which is over half a second later")
	c.free()


func test_new_actions_reach_old_settings_files() -> void:
	var f := ConfigFile.new()
	f.set_value("bind_keys", "gear", "key:R") # this player already uses R
	f.set_value("bind_pad", "gear", "pad:down")
	f.save("user://test_old.cfg")
	var b := UiBindings.new()
	b.path = "user://test_old.cfg"
	b.load_file()
	same(b.get_binding("gear", "keys"), "key:R", "their own key stays")
	same(b.get_binding("boost", "keys"), "", "the new action does not share it")
	same(b.get_binding("boost", "pad"), "pad:rb+a", "and gets its usual button where that is free")
	same(b.get_binding("boost", "stick"), "stick:b1+b2", "also on devices never saved")
	DirAccess.remove_absolute("user://test_old.cfg")


func test_older_settings_get_the_dampeners_key() -> void:
	var f := ConfigFile.new()
	for pair in [["assist_drift", "key:B"], ["talk", "key:Z"], ["tool_head", "key:Q"], ["gear", "key:H"]]:
		f.set_value("bind_keys", pair[0], pair[1])
	f.set_value("bind_pad", "assist_drift", "pad:rb+b") # chosen by the player
	f.save("user://test_old.cfg")
	var b := UiBindings.new()
	b.path = "user://test_old.cfg"
	b.load_file()
	same(["dampeners", "talk", "tool_head", "foot_roll_left", "gear"].map(func(id: String) -> String: return b.get_binding(id, "keys")),
		["key:Z", "key:B", "key:T", "key:Q", "key:H"], "Z for dampeners, and what was on Z and Q makes room")
	same(b.get_binding("dampeners", "pad"), "pad:rb+b", "a button the player chose for it stays")
	b.bind("talk", "keys", "key:Z")
	b.save_file()
	b.load_file()
	same([b.get_binding("talk", "keys"), b.get_binding("dampeners", "keys")], ["key:Z", ""], "but it moves only once")
	DirAccess.remove_absolute("user://test_old.cfg")


func test_dampeners_and_rolling() -> void:
	var press := func(c: UiControls, k: Key) -> void:
		c.feed(key(k))
		c.poll()
		c.feed(key(k, false))
		c.poll()
	var c := _controls("pilot")
	check(c.pilot_input(0.0)["assists"]["hold_velocity"], "on to begin with")
	press.call(c, KEY_Z)
	check(not c.pilot_input(0.0)["assists"]["hold_velocity"], "Z switches them off in the ship")
	c.context = "foot"
	c.floating = true
	check(not c.foot_input(0.0)["dampeners"], "and the suit follows the same switch")
	press.call(c, KEY_Z)
	check(c.foot_input(0.0)["dampeners"], "Z works in the suit too")
	c.feed(key(KEY_Q))
	c.poll()
	same(c.foot_input(0.0)["roll"], 1.0, "Q rolls left")
	c.feed(key(KEY_Q, false))
	c.feed(key(KEY_E))
	c.poll()
	same(c.foot_input(0.0)["roll"], -1.0, "E rolls right")
	c.floating = false
	same(c.foot_input(0.0)["roll"], 0.0, "not while standing")
	press.call(c, KEY_Z)
	check(c.foot_input(0.0)["dampeners"], "and walking about does not touch the switch")
	c.free()


func test_floating_turns_all_the_way_over() -> void:
	var c := _controls("foot")
	c.feed(key(KEY_UP))
	c.poll()
	for i in 100: c.foot_input(0.02)
	same(c.pitch, 1.5, "standing, you stop looking straight up")
	c.floating = true
	var turned := 0.0
	var before := c.pitch
	for i in 150:
		c.foot_input(0.02)
		turned += angle_difference(before, c.pitch)
		before = c.pitch
	check(turned > TAU, "floating, you go right round: %.1f" % turned)
	c.pitch = 3.0
	c.floating = false
	var biggest := 0.0
	for i in 60:
		before = c.pitch
		c.foot_input(0.02)
		biggest = maxf(biggest, absf(c.pitch - before))
	same(c.pitch, 1.5, "upright again when weight returns")
	check(biggest < 0.1, "without a jump: %.2f" % biggest)
	c.feed(key(KEY_UP, false))
	c.free()


func test_foot_axes_match_tl_core() -> void:
	var c := _controls("foot")
	c.feed(key(KEY_W))
	c.poll()
	same(c.foot_input(0.01)["move_dir"], Vector3(0, 0, -1), "forward is -Z")
	check(Input.is_action_pressed("foot_forward"), "it is a real Godot action")
	c.feed(key(KEY_W, false))
	c.feed(key(KEY_D))
	c.poll()
	same(c.foot_input(0.01)["move_dir"], Vector3(1, 0, 0), "right is +X")
	c.free()


func test_quick_tap_is_not_lost() -> void:
	var c := _controls("foot")
	c.feed(key(KEY_F))
	c.feed(key(KEY_F, false))
	c.poll()
	check(c.strength("use") > 0.5, "tap seen once")
	c.poll()
	same(c.strength("use"), 0.0, "and only once")
	c.free()


func test_looking_around_turns_only_the_view() -> void:
	for context in ["pilot", "foot"]:
		var c := _controls(context)
		var step := func() -> Dictionary: return c.pilot_input(0.02) if context == "pilot" else c.foot_input(0.02)
		var push := InputEventMouseMotion.new()
		push.relative = Vector2(200, -100)
		c._held["mouse:middle"] = 1.0
		c.feed(push)
		c.poll()
		var sent: Dictionary = step.call()
		if context == "pilot":
			same(sent["rotate"], Vector3.ZERO, "the ship does not turn")
		else:
			same([sent["yaw"], sent["pitch"]], [0.0, 0.0], "the body does not turn")
		check(c.around.x < -0.4 and c.around.y > 0.2, "right and up: %s" % c.around)
		for i in 50: step.call()
		check(c.around.x < -0.4, "stays while held")
		c._held["mouse:middle"] = 0.0
		c.poll()
		for i in 100: step.call()
		check(c.around.length() < 0.01, "settles back")
		c._tapped["mouse:wheeldown"] = true
		c.poll()
		check(c.zoom > 1.1, "the wheel moves the view off")
		c.free()


func test_the_outside_view_of_a_ship_stays_where_it_is_turned() -> void:
	UiSettings.shared().views.clear()
	var c := _controls("pilot")
	c.view = "medium"
	var look := func(by: Vector2) -> void:
		c.feed(mouse_down(true))
		c.poll()
		var push := InputEventMouseMotion.new()
		push.relative = by
		c.feed(push)
		c.pilot_input(0.02)
		c.feed(mouse_down(false))
		c.poll()
		for i in 100: c.pilot_input(0.02)
	look.call(Vector2(200, -100))
	var kept := c.around
	check(kept.x < -0.4 and kept.y > 0.2, "stays: %s" % kept)
	c.release_all()
	same(c.around, kept, "also when the window loses the keyboard")
	c._tapped["mouse:wheeldown"] = true
	c.poll()
	var far := c.zoom
	# Each size of ship, and the pilot's own eyes, have their own.
	c.view = "small"
	same([c.around, c.zoom], [Vector2.ZERO, 1.0], "another size starts straight")
	c.view = ""
	look.call(Vector2(200, 0))
	check(c.around.length() < 0.01, "a pilot's head turns back")
	c.view = "medium"
	check(c.around.is_equal_approx(kept) and is_equal_approx(c.zoom, far), "comes back: %s" % c.around)
	# And after a restart.
	var again := UiSettings.new()
	again.path = UiSettings.shared().path
	again.load_file()
	same(again.views["medium"], [kept.x, kept.y, far], "saved")
	# Two quick presses put it straight, and one does not.
	c._around_ms = -UiControls.TWICE_MS
	look.call(Vector2.ZERO)
	same(c.around, kept, "one press leaves it")
	look.call(Vector2.ZERO)
	check(c.around.length() < 0.01, "two put it straight: %s" % c.around)
	# Turning it a little and pressing again soon is not that.
	c._around_ms = -UiControls.TWICE_MS
	look.call(Vector2(200, 0))
	look.call(Vector2(200, 0))
	check(c.around.x < -0.9, "two turns add up: %s" % c.around)
	c.free()
	UiSettings.shared().views.clear()


func mouse_down(on: bool) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_MIDDLE
	e.pressed = on
	return e


func test_pilot_signs() -> void:
	var c := _controls("pilot")
	c.feed(axis(JOY_AXIS_LEFT_Y, 1.0))
	c.feed(axis(JOY_AXIS_LEFT_X, -1.0))
	c.poll()
	var r: Vector3 = c.pilot_input(0.01)["rotate"]
	check(r.x > 0.9, "stick back lifts the nose: %s" % r)
	check(r.y > 0.9, "left is positive yaw: %s" % r)
	UiSettings.shared().set_value("invert_pitch", false)
	check(c.pilot_input(0.01)["rotate"].x < -0.9, "can be flipped")
	c.free()


func test_held_pairs() -> void:
	var c := _controls("pilot")
	c.feed(axis(JOY_AXIS_LEFT_Y, -1.0))
	c.feed(pad_button(JOY_BUTTON_LEFT_SHOULDER))
	c.poll()
	same(c.strength("push_forward"), 1.0, "LB + stick slides")
	same(c.strength("pitch_down"), 0.0, "and does not pitch")
	c.free()


func test_switches_and_throttle() -> void:
	var c := _controls("pilot")
	c.feed(key(KEY_G))
	c.poll()
	c.poll()
	same(c.pilot_input(0.0)["gear_down"], false, "one press, one change")
	c.feed(key(KEY_SHIFT))
	c.poll()
	c.pilot_input(5.0)
	same(c.throttle, 1.0, "full power")
	c.feed(key(KEY_X))
	c.poll()
	same(c.throttle, 0.0, "engines off")
	c.free()


func test_stick_lever_is_absolute() -> void:
	var c := _controls("pilot")
	c.feed(axis(3 as JoyAxis, -1.0, false))
	c.poll()
	same(c.pilot_input(0.01)["throttle"], 1.0, "lever forward is full power")
	c.feed(axis(3 as JoyAxis, 1.0, false))
	c.poll()
	same(c.pilot_input(0.01)["throttle"], 0.0, "lever back is off")
	c.feed(axis(3 as JoyAxis, -1.0, false))
	c.cut_engines()
	same(c.pilot_input(0.01)["throttle"], 0.0, "cut engines stay off with the lever still forward")
	c.feed(axis(3 as JoyAxis, 1.0, false))
	c.pilot_input(0.01)
	c.feed(axis(3 as JoyAxis, -1.0, false))
	same(c.pilot_input(0.01)["throttle"], 1.0, "until it has been pulled back once")
	c.free()


func test_focus_loss_and_menus_let_go() -> void:
	var c := _controls("foot")
	c.feed(key(KEY_W))
	c.poll()
	c.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	c.poll()
	same(c.strength("foot_forward"), 0.0, "released when the window loses focus")
	c.feed(key(KEY_W))
	c.blocked = true
	c.poll()
	same(c.strength("foot_forward"), 0.0, "released while a menu is open")
	c.feed(key(KEY_ESCAPE))
	c.poll()
	same(c.strength("menu"), 1.0, "menu key still works")
	c.free()


func test_rebinding_and_saving() -> void:
	var b := UiBindings.shared()
	same(b.bind("lamp", "keys", "key:F"), ["use"] as Array[String], "takes F from use")
	same(b.get_binding("use", "keys"), "", "use is now empty")
	same(b.unbound("keys"), ["use"] as Array[String], "and is listed as such")
	same(b.bind("lamp", "keys", "key:Escape"), ["menu"] as Array[String], "menu refuses")
	same(b.get_binding("menu", "keys"), "key:Escape", "menu keeps Esc")
	b.bind("gear", "keys", "key:F")
	same(b.get_binding("lamp", "keys"), "key:F", "foot and flying can share a key")
	b.save_file()
	UiSettings.shared().set_value("text_scale", 1.4)
	UiSettings.shared().save_file()
	var again := UiBindings.new()
	again.path = b.path
	again.load_file()
	same(again.get_binding("lamp", "keys"), "key:F", "binding survives, and saving settings keeps it")
	var s := UiSettings.new()
	s.path = b.path
	s.load_file()
	same(s.get_value("text_scale"), 1.4, "setting survives")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(b.path))


func test_bad_settings_file() -> void:
	var s := UiSettings.new()
	check(not s.set_value("text_scale", "big"), "words refused")
	check(not s.set_value("nonsense", 1), "unknown key refused")
	check(not s.set_value("fov", NAN), "not a number refused")
	s.set_value("text_scale", 99.0)
	same(s.get_value("text_scale"), 2.0, "kept in range")


func test_the_key_that_sits_you_down_does_not_stand_you_up() -> void:
	var c := _controls("foot")
	c.feed(key(KEY_F, true))
	c.poll()
	check(c.strength("use") > 0.5, "F uses things on foot")
	c.context = "pilot"
	c.poll()
	check(c.strength("leave_seat") < 0.5, "still holding F does not leave the seat")
	c.feed(key(KEY_F, false))
	c.poll()
	c.feed(key(KEY_F, true))
	c.poll()
	check(c.strength("leave_seat") > 0.5, "a new press does")
	c.free()

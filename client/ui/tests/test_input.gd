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


## The keys that answer a patrol were those of walking alone, so nobody at the controls of a ship could answer.
func test_a_patrol_is_answered_from_every_seat() -> void:
	for layout: String in ["", "left", "right"]:
		if layout != "": UiBindings.shared().reset("keys", layout)
		for context: String in ["pilot", "gunner", "station"]:
			var c := _controls(context)
			for id: String in ["stop_pay", "stop_talk", "stop_hide", "stop_run"]:
				var b := UiBindings.shared().get_binding(id, "keys")
				var code := UiBindings.key_code(b.trim_prefix("key:"))
				var others: Array = UiActions.ALL.keys().filter(func(o: String) -> bool: return UiActions.ALL[o][0] in ["any", context] and UiBindings.shared().get_binding(o, "keys") == b)
				var at := "%s %s, %s" % [layout, context, id]
				c.answering = true
				c.feed(key(code))
				c.poll()
				same(c.strength(id), 1.0, at + " works")
				for o: String in others: same(c.strength(o), 0.0, "%s, and %s waits" % [at, o])
				c.answering = false
				c.poll()
				for o: String in others: same(c.strength(o), 0.0, "%s is over, and the same press does not %s" % [at, o])
				c.feed(key(code, false))
				c.poll()
				c.feed(key(code))
				c.poll()
				same(c.strength(id), 0.0, at + " does nothing when nobody asks")
				for o: String in others: same(c.strength(o), 1.0, "%s, and the next press does %s" % [at, o])
				c.feed(key(code, false))
				c.poll()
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


## Presses what a binding says on a made-up device, as the real thing would send it. Devices 7 and 8 are sticks.
func _send(c: UiControls, binding: String, on: bool) -> void:
	var p := UiBindings.parse(binding)
	for input: String in [p["hold"], p["input"]] if on else [p["input"], p["hold"]]:
		if input == "":
			continue
		var e: InputEvent
		var pad: bool = p["device"] == "pad"
		var from := UiSticks.split(input)
		match p["device"]:
			"key": e = key(UiBindings.key_code(input), on)
			"mouse":
				e = InputEventMouseButton.new()
				e.button_index = UiBindings.MOUSE[input]
				e.pressed = on
			_:
				if input.right(1) in ["+", "-"]:
					var name: String = from[1].left(-1)
					e = axis(UiBindings.PAD_AXES[name] if pad else int(name.substr(1)), (1.0 if input.right(1) == "+" else -1.0) if on else 0.0, pad)
				else:
					e = pad_button(UiBindings.PAD_BUTTONS[input] if pad else (UiBindings.HATS[from[1]] if UiBindings.HATS.has(from[1]) else int(from[1].substr(1))), on)
					if not pad: e.remove_meta("pad")
				e.device = 6 + from[0]
		c.feed(e)


func test_every_action_works_from_every_device() -> void:
	# The real way in: the button itself, where it counts, and nothing else of the same moment with it.
	for layout in [["keys", "standard"], ["keys", "left"], ["keys", "right"], ["pad", "standard"], ["stick", "standard"]]:
		var b := UiBindings.shared()
		b.reset(layout[0], layout[1])
		for id: String in UiActions.ALL:
			var c := _controls("foot" if UiActions.ALL[id][0] == "any" else UiActions.ALL[id][0])
			_send(c, b.get_binding(id, layout[0]), true)
			c.poll()
			var late: bool = c._holds.has(b.get_binding(id, layout[0])) and not id in UiControls.HELD
			if late:
				_send(c, b.get_binding(id, layout[0]), false) # it may yet be half of a pair
				c.poll()
			check(c.strength(id) > 0.5, "%s does nothing on %s" % [id, layout])
			for other: String in UiActions.ALL:
				if other != id and c.strength(other) > 0.5 and UiActions.share_context(id, other):
					check(false, "%s on %s also does %s" % [id, layout, other])
			if not late:
				_send(c, b.get_binding(id, layout[0]), false)
			c.poll()
			same(c.strength(id), 0.0, "%s on %s stops when let go" % [id, layout])
			c.free()
		b.reset(layout[0])


func test_stick_throttle_and_pedals_are_told_apart() -> void:
	var c := _controls("pilot")
	UiSticks.order.clear()
	# Plugged in with the throttle first, the stick is still number one.
	UiSticks.look([[7, "TWCS Throttle", "t"], [8, "T16000M", "s"]])
	same(UiSticks.here(), [[1, "T16000M"], [2, "TWCS Throttle"]], "the stick comes first")
	c._use_device("stick")
	c.feed(axis(0 as JoyAxis, 1.0, false)) # device 7, the throttle
	c.poll()
	same(c.pilot_input(0.0)["rotate"].z, 0.0, "the throttle's first axis does not roll the ship")
	var b := UiBindings.shared()
	b.bind("throttle_up", "stick", "stick:s2a0+")
	same(UiBindings.describe("stick:s2a0+"), "Device 2, axis 1 +", "in words")
	same(UiBindings.describe("stick:b1+s2b3"), "Button 2 + Device 2, button 4", "and as a pair across both")
	same(c.pilot_input(0.0)["throttle"], 1.0, "but is the engine lever once bound")
	# The same after a restart, in whatever order they are found, and with a third.
	var kept := UiSticks.order.duplicate()
	b.save_file()
	UiSticks.order.clear()
	b.load_file()
	same(UiSticks.order, kept, "saved")
	UiSticks.look([[0, "Rudder pedals", "p"], [1, "T16000M", "s"], [2, "TWCS Throttle", "t"]])
	same([UiSticks.number(1), UiSticks.number(2), UiSticks.number(0)], [1, 2, 3], "each has its number")
	# Two of a kind, and the other hand.
	UiSticks.order.clear()
	UiSticks.look([[0, "VKB Gladiator", "v"], [1, "VKB Gladiator", "v"]])
	same([UiSticks.number(0), UiSticks.number(1)], [1, 2], "twins")
	UiSticks.next_first()
	same([UiSticks.number(0), UiSticks.number(1)], [2, 1], "changed over")
	# More than there are numbers for.
	UiSticks.order.clear()
	UiSticks.look(range(6).map(func(i: int) -> Array: return [i, "Stick", str(i)]))
	same(UiSticks.here().size(), UiSticks.MOST, "no more than four")
	c.free()
	UiSticks.order.clear()
	UiSticks.look([])


func test_half_of_a_pair_does_nothing_else() -> void:
	var c := _controls("foot")
	c.feed(pad_button(JOY_BUTTON_RIGHT_SHOULDER))
	c.poll()
	c.feed(pad_button(JOY_BUTTON_X))
	c.poll()
	same([c.strength("gun_1"), c.strength("strap")], [1.0, 0.0], "RB and X take the first gun without loading this one")
	c.feed(pad_button(JOY_BUTTON_X, false))
	c.feed(pad_button(JOY_BUTTON_RIGHT_SHOULDER, false))
	c.poll()
	same(c.strength("strap"), 0.0, "nor when let go")
	c.feed(pad_button(JOY_BUTTON_RIGHT_SHOULDER))
	c.poll()
	c.feed(pad_button(JOY_BUTTON_RIGHT_SHOULDER, false))
	c.poll()
	same(c.strength("strap"), 1.0, "RB alone does")
	c.poll()
	same(c.strength("strap"), 0.0, "once")
	c.free()


func test_old_stick_buttons_that_the_hat_presses_are_given_up() -> void:
	for id: String in UiActions.ALL:
		var p := UiBindings.parse(UiActions.default_for(id, "stick"))
		for input: String in [p["hold"], p["input"]]:
			if input.begins_with("b") and not id in ["test_menu", "report"]:
				check(int(input.substr(1)) <= 10, "%s needs more than eleven buttons and a hat: %s" % [id, input])
	check(UiBindings.parse("stick:b12").is_empty(), "button 13 is the hat")
	var f := ConfigFile.new()
	f.set_value("bind_stick", "systems", "stick:b13") # as it came
	f.set_value("bind_stick", "gear", "stick:b6") # chosen
	f.set_value("bind_stick", "wrist", "stick:b8") # chosen
	f.save("user://test_old.cfg")
	var b := UiBindings.new()
	b.path = "user://test_old.cfg"
	b.load_file()
	same(["systems", "gear", "wrist"].map(func(id: String) -> String: return b.get_binding(id, "stick")), ["stick:b1+b4", "stick:b6", "stick:b8"], "the new ones come, and what was chosen stays")
	DirAccess.remove_absolute("user://test_old.cfg")


func test_flight_gear_is_not_a_controller() -> void:
	for name in ["T16000M", "T.16000M", "TWCS Throttle", "Thrustmaster HOTAS Warthog", "Logitech Extreme 3D", "VKBsim Gladiator NXT R", "VPC Stick WarBRD", "Saitek Pro Flight X-56 Rhino Stick", "T-Rudder", "WINWING Orion"]:
		check(UiSticks.is_flight(name), name)
	for name in ["Xbox Series Controller", "PS5 Controller", "DualSense Wireless Controller", "Steam Deck", "8BitDo Pro 2", "Nintendo Switch Pro Controller", "Logitech F310"]:
		check(not UiSticks.is_flight(name), name)


func test_an_unplugged_device_lets_go() -> void:
	var c := _controls("foot")
	c.feed(axis(JOY_AXIS_LEFT_Y, -1.0))
	c.feed(key(KEY_D))
	c.poll()
	c._plugged(7, false)
	c.poll()
	same(c.foot_input(0.01)["move_dir"], Vector3(1, 0, 0), "the stick stops, the key stays")
	c.free()


func test_a_trembling_lever_does_not_take_over() -> void:
	var c := _controls("pilot")
	c.feed(axis(3 as JoyAxis, -1.0, false))
	same(c.device, "stick", "moving it does")
	c.feed(key(KEY_W))
	for v in [-0.99, -1.0, -0.98]: c.feed(axis(3 as JoyAxis, v, false))
	same(c.device, "keys", "resting at its end does not")
	c.feed(axis(3 as JoyAxis, -0.6, false))
	same(c.device, "stick", "until it is moved again")
	c.free()


func test_lever_has_no_dead_zone_and_reaches_its_ends() -> void:
	var c := _controls("pilot")
	UiSettings.shared().set_value("stick_deadzone", 0.3)
	for pair in [[-0.98, 1.0], [0.0, 0.5], [0.98, 0.0]]:
		c.feed(axis(3 as JoyAxis, pair[0], false))
		same(c.pilot_input(0.01)["throttle"], pair[1], "lever at %s" % pair[0])
	c.feed(axis(3 as JoyAxis, 0.1, false))
	check(absf(c.pilot_input(0.01)["throttle"] - 0.448) < 0.01, "and all between: %s" % c.throttle)
	UiSettings.shared().reset()
	c.free()


func test_gentle_middle() -> void:
	var c := _controls("pilot")
	UiSettings.shared().set_value("stick_deadzone", 0.0)
	var turn := func(v: float) -> float:
		c.feed(axis(0 as JoyAxis, v, false))
		c.poll()
		return c.pilot_input(0.0)["rotate"].z
	same(turn.call(-0.5), 0.5, "straight to begin with")
	UiSettings.shared().set_value("soft_middle", 1.0)
	same(turn.call(-0.5), 0.125, "then gentle")
	same(turn.call(-1.0), 1.0, "and as strong at the end")
	same(turn.call(1.0), -1.0, "both ways")
	UiSettings.shared().reset()
	c.free()


func test_press_once_instead_of_holding() -> void:
	var c := _controls("foot")
	c.floating = true
	UiSettings.shared().set_value("hold_keys", false)
	var tap := func() -> void:
		c.feed(key(KEY_ALT))
		c.poll()
		c.feed(key(KEY_ALT, false))
		c.poll()
	tap.call()
	check(c.foot_input(0.0)["hold"] and Input.is_action_pressed("grab"), "stays on")
	tap.call()
	check(not c.foot_input(0.0)["hold"] and not Input.is_action_pressed("grab"), "off again")
	tap.call()
	c.blocked = true
	c.poll()
	c.blocked = false
	c.poll()
	check(not c.foot_input(0.0)["hold"], "a menu ends it")
	tap.call()
	c.context = "pilot"
	c.poll()
	c.context = "foot"
	c.poll()
	check(not c.foot_input(0.0)["hold"], "and so does a seat")
	UiSettings.shared().reset()
	tap.call()
	check(not c.foot_input(0.0)["hold"], "as usual, only while held")
	c.free()


func test_no_setting_is_forgotten() -> void:
	# The field of view was one: a slider that nothing in the game read.
	var all := ""
	for folder in ["boot", "look", "audio", "ui/hud", "ui/input", "ui/settings", "ui/theme"]:
		for f in DirAccess.get_files_at("res://" + folder):
			if f.ends_with(".gd") and f != "ui_settings.gd":
				all += FileAccess.get_file_as_string("res://%s/%s" % [folder, f])
	all += FileAccess.get_file_as_string("res://ui/ui_root.gd")
	for k: String in UiSettings.SPEC:
		check("\"%s\"" % k in all, "nothing reads the setting " + k)
	for k in ["fov", "bob"]:
		check("camera.%s = UiSettings.shared().get_value(\"%s\")" % [k, k] in FileAccess.get_file_as_string("res://boot/boot.gd"), "the player's own view follows " + k)


func test_cruise_and_speed_limit() -> void:
	var c := _controls("pilot")
	var press := func(k: Key) -> Dictionary:
		c.feed(key(k))
		c.poll()
		c.feed(key(k, false))
		c.poll()
		return c.pilot_input(0.0)
	c.throttle = 0.7
	c.speed_now = 212.4
	var sent: Dictionary = press.call(KEY_U)
	same([sent["assists"]["cruise"], sent["throttle"]], [true, 0.0], "the engine holds the speed, so the lever goes back")
	same(press.call(KEY_6)["assists"]["speed_limit"], 212.0, "no faster than now")
	same(press.call(KEY_6)["assists"]["speed_limit"], 0.0, "and off again")
	c.feed(key(KEY_SHIFT))
	c.poll()
	check(not c.pilot_input(0.1)["assists"]["cruise"], "touching the lever takes the speed back")
	c.feed(key(KEY_SHIFT, false))
	press.call(KEY_U)
	check(not press.call(KEY_X)["assists"]["cruise"], "engines off means off")
	press.call(KEY_U)
	press.call(KEY_6)
	c.context = "foot"
	c.context = "pilot"
	same([c.cruise, c.speed_limit], [false, 0.0], "the next flight starts without them")
	c.speed_now = 0.0
	same(press.call(KEY_6)["assists"]["speed_limit"], UiControls.LEAST_LIMIT, "never so low that the ship seems broken")
	# A stick's lever left forward does not end it. Pulling it back and pushing it again does.
	c.feed(axis(3 as JoyAxis, -1.0, false))
	press.call(KEY_U)
	c.feed(axis(3 as JoyAxis, -0.5, false))
	c._use_device("stick")
	check(c.pilot_input(0.0)["assists"]["cruise"], "lever still forward")
	for v in [1.0, -0.5]:
		c.feed(axis(3 as JoyAxis, v, false))
		c.pilot_input(0.0)
	check(not c.cruise, "lever used again")
	c.free()

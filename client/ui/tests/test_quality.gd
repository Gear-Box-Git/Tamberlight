extends UiTest

const GPU := RenderingDevice.DEVICE_TYPE_DISCRETE_GPU
const INSIDE := RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU


func _fresh(card := "NVIDIA GeForce GTX 1070", type := GPU) -> Quality:
	var o := UiSettings.new()
	o.path = "user://test_quality.cfg"
	return Quality.new(o, card, type)


func test_first_choice_by_card() -> void:
	for c: Array in [
			["NVIDIA GeForce GTX 1070", GPU, 2], ["NVIDIA GeForce GTX 1060 6GB", GPU, 1], ["NVIDIA GeForce GTX 1050 Ti", GPU, 0], ["NVIDIA GeForce GTX 1660 SUPER", GPU, 1],
			["NVIDIA GeForce RTX 2060", GPU, 2], ["NVIDIA GeForce RTX 3050", GPU, 1], ["NVIDIA GeForce RTX 3060", GPU, 2],
			["NVIDIA GeForce RTX 3060 Laptop GPU", GPU, 1], ["NVIDIA GeForce RTX 4070 SUPER", GPU, 3], ["NVIDIA GeForce RTX 5090", GPU, 3],
			["AMD Radeon RX 580 Series", GPU, 1], ["AMD Radeon RX 5700 XT", GPU, 1], ["AMD Radeon RX 6600", GPU, 2],
			["AMD Radeon RX 7900 XTX", GPU, 3], ["AMD Radeon RX 9070 XT", GPU, 3], ["AMD Radeon RX 9060 XT", GPU, 2],
			["AMD Radeon(TM) Graphics", INSIDE, 0], ["Intel(R) UHD Graphics 770", INSIDE, 0], ["Intel(R) Arc(TM) A770 Graphics", GPU, 2],
			["Intel(R) Arc(TM) B580 Graphics", GPU, 2], ["llvmpipe (LLVM 17)", RenderingDevice.DEVICE_TYPE_CPU, 0], ["Something new", GPU, 1]]:
		same(Quality.pick(c[0], c[1]), c[2], c[0])


func test_presets_set_every_part() -> void:
	var q := _fresh()
	same(q.preset(), "high", "chosen for a GTX 1070")
	same(q.of("shadows"), 2, "and applied")
	var last := -1
	for i in 4:
		q.opts.set_value("graphics", Quality.LEVELS[i])
		var sum := 0
		for p in Quality.PARTS:
			check(q.of(p) >= 0, "%s is a level" % p)
			sum += q.of(p)
		check(sum > last, "%s asks more than the one before" % Quality.LEVELS[i])
		last = sum
	for key in Quality.PRESETS:
		same(UiSettings.SPEC[key][0], "Graphics", key + " is in the menu")
		for v in Quality.PRESETS[key]:
			check(UiSettings._clean(key, v) == v or (v is float and is_equal_approx(UiSettings._clean(key, v), v)), "%s accepts %s" % [key, v])


func test_changing_one_part_makes_it_your_own() -> void:
	var q := _fresh()
	var told := [0]
	q.changed.connect(func() -> void: told[0] += 1)
	q.opts.set_value("graphics", "ultra")
	same(told[0], 1, "told once for a whole preset")
	q.opts.set_value("q_sky", "low")
	same(q.opts.get_value("graphics"), "custom", "your own")
	same([q.of("sky"), q.of("shadows")], [0, 3], "only that part moved")
	same(told[0], 2, "told once")
	q.opts.reset("Graphics")
	same([q.opts.get_value("graphics"), q.preset()], ["auto", "high"], "back to our choice")


func test_too_slow_steps_down_once_and_remembers() -> void:
	var q := _fresh("NVIDIA GeForce RTX 3060")
	for i in 30: check(not q.watch(16.0, 1.0), "fast enough")
	for i in 5: check(not q.watch(40.0, 1.0), "a short dip is fine")
	for i in 6: q.watch(10.0, 1.0)
	var steps := 0
	for i in 9: steps += int(q.watch(40.0, 1.0))
	same([steps, q.preset(), q.of("sky")], [1, "medium", 1], "one step down")
	var o := UiSettings.new()
	o.path = q.opts.path
	o.load_file()
	same(Quality.new(o, "NVIDIA GeForce RTX 3060", GPU).preset(), "medium", "remembered")
	same(Quality.new(o, "NVIDIA GeForce RTX 5080", GPU).preset(), "ultra", "a new card starts afresh")
	q.opts.set_value("graphics", "high")
	for i in 30: check(not q.watch(90.0, 1.0), "never overrules a choice")
	DirAccess.remove_absolute(q.opts.path)


func test_picture_follows_the_level() -> void:
	var ui: UiRoot = load("res://ui/ui_root.tscn").instantiate()
	tree.root.add_child(ui)
	UiSettings.shared().set_value("graphics", "low")
	same([tree.root.mesh_lod_threshold, tree.root.use_taa], [4.0, false], "low")
	check(is_equal_approx(tree.root.scaling_3d_scale, 0.7), "smaller picture")
	UiSettings.shared().set_value("graphics", "ultra")
	same([tree.root.mesh_lod_threshold, tree.root.positional_shadow_atlas_size], [0.5, 8192], "ultra")
	for quarter in 4:
		same(tree.root.get_positional_shadow_atlas_quadrant_subdiv(quarter), Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_4, "lamps' shadows all get the same room")
	ui.free()


func test_followers_hear_until_they_are_gone() -> void:
	var stays := Node.new()
	var goes := Node.new()
	var heard := []
	Quality.follow(stays, func() -> void: heard.append("stays"))
	Quality.follow(goes, func() -> void: heard.append(goes.name))
	same(heard.size(), 2, "both at once")
	goes.free()
	UiSettings.shared().set_value("graphics", "low")
	same(heard.slice(2), ["stays"], "a freed node is left alone")
	var objects := Performance.get_monitor(Performance.OBJECT_COUNT)
	for i in 20:
		var n := Node.new()
		Quality.follow(n, n.is_inside_tree)
		n.free()
	same(Performance.get_monitor(Performance.OBJECT_COUNT), objects, "keeps nothing of what is freed")
	check(Quality.shared()._followers.size() < 5, "and its list does not grow")
	stays.free()


func test_the_keys_page_goes_to_what_has_nothing_set() -> void:
	var s := UiSettingsScreen.new()
	var state := UiState.new()
	var link := UiGameLink.new(state)
	var controls := UiControls.new()
	UiBindings.shared().bind("use", "keys", "")
	s.setup(state, link, controls)
	tree.root.add_child(s)
	s.open_page("keys")
	await frames(3)
	check(s._to_missing.visible, "a way there")
	s._to_missing.pressed.emit()
	same(tree.root.gui_get_focus_owner(), s.rows["use"], "to the first with nothing set")
	s.free()
	link.free()
	controls.free()


func test_the_title_keeps_its_words_clear_of_the_last_choice() -> void:
	UiSettings.shared().set_value("text_scale", 2.0)
	var s := UiTitleScreen.new()
	var state := UiState.new()
	var link := UiGameLink.new(state)
	var controls := UiControls.new()
	s.setup(state, link, controls)
	tree.root.add_child(s)
	await frames(4)
	var quit: Button = s.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Quit")[0]
	check(s.about.get_global_rect().position.y - quit.get_global_rect().end.y >= UiStyle.px(10) - 1, "a gap")
	var list: ScrollContainer = s.body.find_children("*", "ScrollContainer", true, false)[0]
	check(list.get_global_rect().grow(1).encloses(s.about.get_global_rect()), "and all of them still show")
	s.free()
	link.free()
	controls.free()

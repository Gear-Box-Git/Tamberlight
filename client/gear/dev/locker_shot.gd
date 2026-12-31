## Development only: a picture of the suit locker or the workbench with made-up belongings.
## xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 1440x810 -s res://gear/dev/locker_shot.gd -- out.png suit|chest|bench|sight [text_scale]
extends SceneTree

const WORN := ["dray_light_skin", "ostrell_light_pressure", "ostrell_medium_chest", "ostrell_medium_arms", "harrow_heavy_legs", "ostrell_medium_boots", "ostrell_medium_helmet", "ostrell_medium_pack"]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var a := OS.get_cmdline_user_args()
	UiSettings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	if a.size() > 2:
		UiSettings.shared().set_value("text_scale", float(a[2]))
	root.content_scale_size = Vector2i(UiStyle.REF)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	root.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	var back := ColorRect.new()
	back.color = Color("1d2526")
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(back)
	if a[1].begins_with("range"):
		await _range(a[1])
		root.get_texture().get_image().save_png(a[0])
		quit()
		return
	var bench := a[1] in ["bench", "sight", "stock"]
	var s: GearScreen = WorkbenchScreen.new() if bench else SuitLockerScreen.new()
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	fill(s)
	if not a[1] in ["suit", "bench"]:
		s.open_slot(a[1])
	for i in 6:
		await process_frame
	for b: Button in s.list.find_children("*", "Button", true, false):
		if str(b.get_meta("key")).begins_with("buy:harrow_heavy") or str(b.get_meta("key")).begins_with("buy:sight_scope26"):
			b.grab_focus()
	for i in 10:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a[0])
	quit()


## range, range_hip or range_scope, after ten shots.
func _range(how: String) -> void:
	RangeScreen.trying = {"id": "ostrell_p9", "parts": ["sight_scope26"] if how == "range_scope" else ["sight_window"], "seed": 3}
	var s := RangeScreen.new()
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	s.set_process(false)
	s.go_to(100 if how == "range_scope" else 25)
	for i in 160:
		s.step({"aim": how != "range_hip", "trigger": i > 40 and i % 12 == 0}, 1.0 / 30)
		await process_frame
	await RenderingServer.frame_post_draw


static func fill(s: GearScreen) -> void:
	if s is WorkbenchScreen:
		var parts := []
		for g in ["ostrell_p9", "dray_courier"]:
			for id in GearBook.parts_for(g):
				if not parts.any(func(p: Dictionary) -> bool: return p["id"] == id):
					parts.append({"id": id, "price": GearBook.part(id)["price"], "left": 1})
		s.show_guns([{"id": "ostrell_p9", "parts": ["muzzle_hush34", "sight_window"], "seed": 3, "condition": 0.9}, {"id": "dray_courier", "parts": [], "seed": 4, "condition": 1.0}],
			[{"index": 1, "id": "sight_ring"}, {"index": 2, "id": "sight_ring"}, {"index": 3, "id": "stock_wire"}], parts, 1000)
		return
	var worn := WORN.map(func(id: String) -> Dictionary: return {"id": id, "sides": [0.6, 1.0, 0.9, 1.0]})
	var sale := []
	for maker in ["harrow", "ostrell", "reefwright", "calloway", "dray"]:
		for weight in ["light", "medium", "heavy"]:
			for slot in ArmourModel.SLOTS:
				sale.append({"id": "%s_%s_%s" % [maker, weight, slot], "price": 900, "left": 2})
	s.show_kit(worn, [{"index": 0, "id": "calloway_light_chest", "sides": [1.0, 1.0, 1.0, 1.0]}], sale, 8.5, 6400)

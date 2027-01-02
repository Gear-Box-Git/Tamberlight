## Development only: a picture of the suit locker or the workbench with made-up belongings.
## xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 1440x810 -s res://gear/dev/locker_shot.gd -- out.png suit|crew|chest|bench|build|gun|sight [text_scale]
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
	var bench := a[1] in ["bench", "build", "gun", "sight", "stock"]
	var s: GearScreen = WorkbenchScreen.new() if bench else SuitLockerScreen.new()
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	fill(s)
	if a[1] == "build": # a gun from the counter, half of its parts bought and one the player has
		(s as WorkbenchScreen).money = 9000
		(s as WorkbenchScreen)._choose({"type": "New", "value": "ostrell_p9"})
		(s as WorkbenchScreen)._put(["sight_ring", "muzzle_hush34", "stock_wire"])
	elif a[1] == "crew": # in the colours of a party that the player leads
		(s as SuitLockerScreen).crew = {"scheme": {"colours": [[150, 34, 28], null, null], "wear": 2, "number": null}, "company": false, "on": true, "party_has": true, "company_has": false, "leads": true, "may": false}
		(s as SuitLockerScreen)._fill_paints()
	elif not a[1] in ["suit", "bench"]:
		s.open_slot(a[1])
	s.refresh()
	for i in 6:
		await process_frame
	for b: Button in s.list.find_children("*", "Button", true, false):
		if str(b.get_meta("key")).begins_with("buy:harrow_heavy") or str(b.get_meta("key")).begins_with("buy:sight_scope26"):
			b.grab_focus()
	for i in 10:
		await process_frame
	if a[1] == "crew": # it is below the colours
		for b: Button in s.find_children("*", "Button", true, false):
			if b.get_meta("key", "") == "crew:wear":
				b.grab_focus()
		await process_frame
		for box: ScrollContainer in s.find_children("*", "ScrollContainer", true, false):
			box.scroll_vertical = 9999
		for i in 10:
			await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a[0])
	quit()


static func fill(s: GearScreen) -> void:
	if s is WorkbenchScreen:
		var parts := []
		for g in ["ostrell_p9", "dray_courier"]:
			for id in GearBook.parts_for(g):
				if not parts.any(func(p: Dictionary) -> bool: return p["id"] == id):
					parts.append({"id": id, "price": GearBook.part(id)["price"], "left": 1})
		for g: Array in [["dray_steward", "Steward", 980], ["ostrell_p9", "P-9", 3100]]:
			parts.append({"id": g[0], "kind": "gun", "name": g[1], "price": g[2], "left": 2, "line": "From the counter"})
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

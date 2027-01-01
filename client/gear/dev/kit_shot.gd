## Development only: a picture of the gear screen with made-up belongings.
## xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 1440x810 -s res://gear/dev/kit_shot.gd -- out.png full|empty|pile|over|clothes [text_scale] [key of the thing in focus] [pad]
extends SceneTree

const OUTFIT := {"on": true, "worn": {"shirt": {"id": "jumper", "colour": 1}, "legwear": {"id": "cargo_trousers", "colour": 0}, "footwear": {"id": "work_boots", "colour": 0}}}


static func magazine(gun: String, ammo: String, count: int, of: int, round := "Standard") -> Dictionary:
	return {"gun": gun, "ammo": ammo, "round": round, "count": count, "capacity": of}


static func stored(id: String, more := {}) -> Dictionary:
	return {"id": id, "sides": null, "parts": [], "seed": 1, "condition": 1.0, "loaded": 0, "made": null}.merged(more, true)


static func nothing() -> Dictionary:
	return {"gear": [], "magazines": [], "loose": [], "thrown": [], "dressings": 0, "supplies": 0}


## {"kit", "near", "name", "person"} as Fight keeps them.
static func belongings(how: String) -> Dictionary:
	if how == "empty":
		return {"name": "Pilot", "person": "body_f", "near": [], "kit": {"guns": [], "in_hand": null, "worn": [], "paint": {"colours": [null, null, null], "number": null}, "blade": null,
			"thrown": [], "dressings": 0, "supplies": 0, "weight_kg": 0.0, "limit_kg": 30.0, "belt": [], "loops": 4, "bag": nothing(), "litres": 0.0, "room": 4.0}}
	var sides := [0.55, 1.0, 0.9, 1.0]
	var worn := ["dray_light_skin", "ostrell_light_pressure", "ostrell_medium_chest", "ostrell_medium_arms", "harrow_heavy_legs", "ostrell_medium_boots", "ostrell_medium_helmet", "ostrell_medium_pack"].map(
		func(id: String) -> Dictionary: return {"id": id, "name": GearBook.piece(id, null)["name"], "sides": sides, "made": null})
	worn[3]["sides"] = [0.1, 0.1, 0.2, 0.1]
	var gun := func(id: String, name: String, parts: Array, loaded: int, of: int, left: float) -> Dictionary:
		return {"id": id, "name": name, "parts": parts, "loaded": loaded, "capacity": of, "spare": 90, "mode": 0, "modes": 2, "condition": left, "dirt": 0.1, "seed": 3, "made": null}
	var bag := nothing()
	bag["gear"] = [stored("harrow_breaker", {"condition": 0.4, "loaded": 5}), stored("sight_scope12"), stored("muzzle_hush34"), stored("harrow_light_arms", {"sides": [1.0, 1.0, 1.0, 1.0]}), stored("patchwork_pry_bar")]
	bag["magazines"] = [magazine("ostrell_p9", "Mm68", 30, 30, "HardTip"), magazine("ostrell_p9", "Mm68", 11, 30), magazine("ostrell_sp2", "Mm9", 15, 15)]
	bag["loose"] = [["Shell12", "Standard", 24], ["Mm68", "Hot", 120]]
	var kit := {"guns": [gun.call("ostrell_p9", "P-9", ["muzzle_hider", "sight_window"], 30, 30, 0.9), gun.call("ostrell_sp2", "SP-2", [], 12, 15, 0.3)], "in_hand": 0, "worn": worn,
		"paint": {"colours": [null, null, null], "number": null}, "blade": "ostrell_knife", "thrown": [["ostrell_frag", 2], ["dray_smoke", 3]], "dressings": 6, "supplies": 1,
		"weight_kg": 33.4, "limit_kg": 45.0, "belt": [magazine("ostrell_p9", "Mm68", 30, 30), magazine("ostrell_p9", "Mm68", 30, 30), magazine("ostrell_p9", "Mm68", 7, 30), magazine("ostrell_sp2", "Mm9", 15, 15)],
		"loops": 12, "bag": bag, "litres": 38.3, "room": 52.0}
	if how == "clothes": # only what fits beneath everyday clothes
		kit["worn"] = ["dray_light_skin", "dray_light_pressure", "dray_light_chest", "dray_light_legs", "dray_light_boots", "dray_light_helmet"].map(
			func(id: String) -> Dictionary: return {"id": id, "name": GearBook.piece(id, null)["name"], "sides": [1.0, 1.0, 1.0, 1.0], "made": null})
	if how == "over":
		kit["weight_kg"] = 61.2
		kit["litres"] = 58.0
	var near := []
	if how == "pile":
		var left := nothing()
		left["gear"] = [stored("patch_rattle", {"condition": 0.2, "loaded": 3})]
		left["magazines"] = [magazine("patch_rattle", "Mm9", 20, 20)]
		left["dressings"] = 2
		near = [{"who": 31, "name": "Cutter Bram", "inside": left}, {"who": 32, "name": "Pilot", "inside": nothing().merged({"gear": [stored("calloway_light_chest", {"sides": [1.0, 1.0, 1.0, 1.0]})]}, true)}]
	else:
		var locker := nothing()
		locker["gear"] = [stored("dray_steward", {"loaded": 8}), stored("volt_long44"), stored("harrow_heavy_helmet", {"sides": [1.0, 1.0, 1.0, 1.0]}), stored("calloway_light_pack", {"sides": [1.0, 1.0, 1.0, 1.0]}),
			stored("reefwright_medium_legs", {"sides": [1.0, 1.0, 0.5, 1.0], "made": {"item": 77, "quality": 900, "by": "Ann"}}), stored("barrel_long")]
		locker["loose"] = [["Mm86", "Standard", 60], ["CellVolt", "Standard", 400], ["PodAmber", "Standard", 80], ["Shell40", "Standard", 6], ["Slug4", "Standard", 40], ["Gas", "Standard", 90]]
		near = [{"who": null, "name": "", "inside": locker}]
	return {"name": "Pilot", "person": "body_m", "kit": kit, "near": near}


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
	var s := KitScreen.new()
	var state := UiState.new()
	var c := UiControls.new()
	if a.size() > 4:
		c.device = a[4]
	state.take({"fight": belongings(a[1])})
	if a[1] == "clothes":
		GearStage.own_look = PersonLook.plain("body_m")
		state.take({"outfit": OUTFIT})
	s.setup(state, UiGameLink.new(), c)
	root.add_child(s)
	for i in 5:
		await process_frame
	if a.size() > 3 and a[3] != "":
		var t := s._find(a[3])
		t.grab_focus()
		await process_frame
		t.pressed.emit()
	s.stage.view.render_target_update_mode = SubViewport.UPDATE_DISABLED # slow without a graphics card, and not needed yet
	var end := Time.get_ticks_msec() + 60000
	while (s.pictures._busy or not s.pictures._queue.is_empty()) and Time.get_ticks_msec() < end:
		await process_frame
	s.stage.view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	for i in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a[0])
	quit()

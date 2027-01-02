## Development only: a loaded chest with a long gun and a pistol raised, from the front quarter and both sides.
## xvfb-run -a godot --path client -s res://gear/dev/chest_aim.gd -- OUT.png maker_weight ...
extends SceneTree

const CELL := Vector2i(500, 450)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	root.size = CELL
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("9fb0b8")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.75, 0.75)
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.9, 2.6, 0)
	root.add_child(sun)
	var camera := Camera3D.new()
	camera.fov = 30
	root.add_child(camera)
	camera.make_current()
	var book: Object = root.get_node("Game")
	var guns := ["ostrell_p9", "dray_courier"]
	var sheet := Image.create(CELL.x * 3, CELL.y * (args.size() - 1) * guns.size(), false, Image.FORMAT_RGB8)
	var row := 0
	for which: String in args.slice(1):
		var w := which.split("_")
		for id: String in guns:
			var spec: Dictionary = book.call("gun", id, PackedStringArray())
			var rig := PersonRig.new()
			root.add_child(rig)
			rig.set_look("res://assets/character/body_m.glb", "res://assets/character/suit_dray_body_m.glb", false)
			rig.set_process(false)
			for slot: String in ["chest", "arms"]:
				for h in ArmourModel.wear(rig.get_skeleton(), ArmourModel.BONES, w[0], w[1], slot, [], 0.2, 0.05, "body_m"):
					if h.name.begins_with("chest_chest"):
						var loops := []
						for n in ChestLoad.PLACES[w[1]]:
							loops.append(["mag:ostrell_p9", "mag:dray_courier", "mag:volt_spark", "ostrell_frag", "dray_smoke", "dressing"][n % 6])
						h.get_child(0).add_child(ChestLoad.make(w[0], w[1], loops))
			var gun := GunModel.new()
			rig.tool_mount().add_child(gun)
			gun.build(id)
			gun.set_feed(spec["feed"], spec["ammo"])
			var eye := gun.eye_shouldered(true, false)
			gun.transform = Transform3D(Basis.IDENTITY, Vector3.ZERO)
			var left := gun.point("hand_left")
			for i in 90:
				rig.set_motion(Vector3.ZERO, Basis.IDENTITY, Vector3.ZERO, 0, 0.0, 0.0)
				rig.set_gun(gun.to_local(left.global_position), eye, 1.0, 1.0)
				rig.advance(1.0 / 60.0)
			var col := 0
			for turn: float in [25.0, 90.0, -90.0]:
				var at := Vector3(0, 1.3, -0.15)
				camera.position = at + Vector3(0, 0.1, -2.1).rotated(Vector3.UP, deg_to_rad(turn))
				camera.look_at(at)
				for i in 3:
					await RenderingServer.frame_post_draw
				var got := root.get_texture().get_image()
				got.convert(Image.FORMAT_RGB8)
				sheet.blit_rect(got, Rect2i(Vector2i.ZERO, CELL), Vector2i(CELL.x * col, CELL.y * row))
				col += 1
			row += 1
			rig.free()
	sheet.save_png(args[0])
	quit()

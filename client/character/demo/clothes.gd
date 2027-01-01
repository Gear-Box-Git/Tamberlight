extends SceneTree
## Pictures of everyday clothes, one cell for each outfit, body and turn:
##
##     godot --path client -s res://character/demo/clothes.gd -- out=/tmp/c.png wear=tee:2+trousers:0,tee+long_coat [body=body_m,body_f] [yaw=0,180] [pose=sit] [near=0.4] [cell=420]
##     [scars=80,90,70] [skin=60] [figure=build:100+belly:50,build:-100] [armour=harrow_heavy] [suit=1]
##
## armour: one set, or "mix3" for pieces of any maker and weight by chance 3. Several give one row each.
## figure: one row for each instead of one for each body.
##
## pose: stand, walk, run, sit, crouch. near: 1 is head and shoulders, 0 the whole person. fov and up aim the camera.

func _initialize() -> void:
	var said := {"out": "/tmp/c.png", "wear": "tee+trousers", "body": "body_m", "yaw": "0,90,180", "pose": "stand", "near": "0", "cell": "420", "fov": "", "up": "0", "hair": "", "scars": "0,0,0", "skin": "", "figure": "", "armour": "", "suit": ""}
	for a in OS.get_cmdline_user_args():
		said[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var cell := Vector2i(int(said.cell), int(int(said.cell) * 1.5))
	root.size = cell
	var stage := LookStage.new()
	stage.size = cell
	root.add_child(stage)
	await process_frame
	stage.near = float(said.near)
	stage._near = stage.near
	if said.fov != "":
		stage.camera.fov = float(said.fov)
	stage.camera.v_offset = float(said.up)
	stage.suited = true
	var yaws := (said.yaw as String).split(",")
	var wears := (said.wear as String).split(",")
	var bodies := (said.body as String).split(",")
	var figures := (said.figure as String).split(",")
	if figures.size() > 1:
		bodies.resize(figures.size())
		bodies.fill(bodies[0])
	var armours := (said.armour as String).split(",")
	if armours.size() > 1:
		bodies.resize(armours.size())
		bodies.fill(bodies[0])
	var held: Array[Node3D] = []
	var sheet := Image.create(cell.x * yaws.size() * wears.size(), cell.y * bodies.size(), false, Image.FORMAT_RGB8)
	for b in bodies.size():
		for w in wears.size():
			var look := PersonLook.plain(bodies[b])
			if said.hair != "":
				look.hair = said.hair
			if said.skin != "":
				look.skin = int(said.skin)
			for f in figures[b % figures.size()].split("+", false):
				look.figure[f.get_slice(":", 0)] = int(f.get_slice(":", 1))
			look = PersonLook.scarred(look, Array((said.scars as String).split(",")).map(func(n: String) -> int: return int(n)))
			stage.show_look(look)
			var outfit := {"on": true, "worn": {}}
			for piece in wears[w].split("+"):
				var id := piece.get_slice(":", 0)
				outfit.worn[PersonClothes.item(id).get("kind", id)] = {"id": id, "colour": int(piece.get_slice(":", 1)) if ":" in piece else 0}
			for h in held:
				h.free()
			held.clear()
			if said.armour != "":
				var set_name := armours[b % armours.size()]
				var chance := RandomNumberGenerator.new()
				chance.seed = int(set_name)
				for slot: String in ArmourModel.SLOTS:
					var of := set_name
					if set_name.begins_with("mix"):
						of = "%s_%s" % [["harrow", "ostrell", "reefwright", "calloway", "dray"][chance.randi() % 5], ["light", "medium", "heavy"][chance.randi() % 3]]
						print("%s %s: %s" % [set_name, slot, of])
					held += ArmourModel.wear((stage.rig as PersonRig).get_skeleton(), ArmourModel.BONES, of.get_slice("_", 0), of.get_slice("_", 1), slot, [], 0.2, 0.05, look.body)
			outfit.on = said.suit == ""
			PersonClothes.wear(stage.rig as PersonRig, look.body, outfit, look.hair in ["tail", "bun", "bob", "half"])
			PersonLook.wear(stage.rig, look)
			if said.armour != "":
				(stage.rig as PersonRig).set_covered(PackedStringArray(GearStage.UNDER + ["boots"]))
			stage.stance = {"crouch": 1, "climb": 3, "sit": 6}.get(said.pose, 0)
			stage.moving = Vector3(0, 0, {"walk": -1.5, "run": -4.5}.get(said.pose, 0.0))
			for y in yaws.size():
				stage.turn(deg_to_rad(float(yaws[y])) - stage._yaw)
				RenderingServer.render_loop_enabled = false
				for f in 25 if y == 0 else 3:
					await process_frame
				RenderingServer.render_loop_enabled = true
				await RenderingServer.frame_post_draw
				var shot := stage.view.get_texture().get_image()
				shot.convert(Image.FORMAT_RGB8)
				sheet.blit_rect(shot, Rect2i(Vector2i.ZERO, cell), Vector2i(w * yaws.size() + y, b) * cell)
	if said.out.ends_with(".jpg"):
		sheet.save_jpg(said.out, 0.9)
	else:
		sheet.save_png(said.out)
	print("clothes: ", said.out)
	quit()


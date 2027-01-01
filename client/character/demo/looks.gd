extends SceneTree
## Puts many looks of the character creator side by side in one picture, to judge them by eye:
##
##     godot --path client -s res://character/demo/looks.gd -- sheet=heads out=/tmp/heads.png [body=body_m] [yaw=35] [near=1] [cell=300] [fov=16]
##
## sheet: heads (each at 100), shapes (each slider at -100 and 100), hair, beards, skins, marks, eyes or chance (`from`: the first number).

var _stage: LookStage


func _initialize() -> void:
	var said := {"sheet": "heads", "out": "/tmp/looks.png", "body": "", "yaw": "0", "near": "1", "cell": "300", "from": "1", "suit": "", "only": "", "fov": "16", "up": "0.05"}
	for a in OS.get_cmdline_user_args():
		said[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var looks: Array[Dictionary] = []
	for body in PersonLook.BODIES:
		if said.body == "" or body in (said.body as String).split(","):
			looks.append_array(_looks(said.sheet, body, said))
	var cell := Vector2i(int(said.cell), int(int(said.cell) * 1.15))
	root.size = cell
	_stage = LookStage.new()
	_stage.size = cell
	root.add_child(_stage)
	await process_frame
	_stage.camera.fov = float(said.fov)
	_stage.camera.v_offset = float(said.up)
	_stage.suited = said.suit != ""
	_stage.near = float(said.near)
	_stage._near = _stage.near
	_stage.turn(deg_to_rad(float(said.yaw)))
	var wide := mini(looks.size(), int(said.get("wide", 8)))
	var sheet := Image.create(cell.x * wide, cell.y * ceili(looks.size() / float(wide)), false, Image.FORMAT_RGB8)
	for i in looks.size():
		_stage.show_look(looks[i])
		RenderingServer.render_loop_enabled = false # one picture of each is enough; drawing is slow without a graphics card
		for f in 6:
			await process_frame
		RenderingServer.render_loop_enabled = true
		await RenderingServer.frame_post_draw
		var shot := _stage.view.get_texture().get_image()
		shot.convert(Image.FORMAT_RGB8)
		sheet.blit_rect(shot, Rect2i(Vector2i.ZERO, cell), Vector2i(i % wide, i / wide) * cell)
	if said.out.ends_with(".jpg"):
		sheet.save_jpg(said.out, 0.9)
	else:
		sheet.save_png(said.out)
	print("looks: %d in %s" % [looks.size(), said.out])
	quit()


func _looks(sheet: String, body: String, said: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var add := func(change: Callable) -> void:
		var look := PersonLook.plain(body)
		change.call(look)
		out.append(look)
	match sheet:
		"heads":
			for h in PersonLook.HEADS:
				add.call(func(l: Dictionary) -> void: l.heads[h] = 100)
		"shapes":
			for s in PersonLook.SHAPES:
				if said.only == "" or s in (said.only as String).split(","):
					for v: int in [-100, 100]:
						add.call(func(l: Dictionary) -> void: l.shape[s] = v)
		"hair":
			for h in PersonLook.HAIR:
				add.call(func(l: Dictionary) -> void: l.hair = h)
		"beards":
			for b in PersonLook.BEARDS:
				add.call(func(l: Dictionary) -> void: l.beard = b)
		"skins":
			for s: int in [0, 15, 30, 45, 60, 75, 90, 100]:
				add.call(func(l: Dictionary) -> void: l.skin = s)
		"marks":
			for m in PersonLook.MARKS:
				add.call(func(l: Dictionary) -> void:
					l.marks.stubble = 0
					l.marks[m] = 100)
		"eyes":
			for e: Array in [[58, 36, 24], [104, 76, 44], [150, 100, 38], [118, 104, 56], [82, 106, 92], [84, 112, 140], [110, 120, 126], [60, 140, 90]]:
				add.call(func(l: Dictionary) -> void: l.eyes = e)
		"chance":
			for i in 8:
				var rng := RandomNumberGenerator.new()
				rng.seed = int(said.from) * 1000 + i + hash(body)
				out.append(PersonLook.chance(rng, body))
	return out

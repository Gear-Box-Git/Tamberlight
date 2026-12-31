## Development only: a person in armour sits down in a real ship seat. Six moments from the side, six from behind.
## godot --path client --resolution 300x375 -s res://gear/dev/seated.gd -- out.png ship seat body maker weight
extends SceneTree

const STEP := 1.0 / 60


func _initialize() -> void:
	await process_frame
	var a := OS.get_cmdline_user_args()
	var ship := ShipModel.create(a[1])
	root.add_child(ship)
	var seat := ship.data.seat(a[2])
	var faces: Vector3 = seat.faces
	var basis := Basis.looking_at(faces)
	var pos: Vector3 = seat.pos
	var floor_y := pos.y - 0.45
	var rig := PersonRig.new()
	rig.auto_update = false
	rig.always_animate = true
	rig.light_layer = ShipModel.INSIDE_LAYER
	root.add_child(rig)
	rig.set_ground_probe(func(from: Vector3, delta: Vector3) -> Dictionary:
		return {"position": Vector3(from.x, floor_y, from.z), "normal": Vector3.UP} if from.y >= floor_y and from.y + delta.y <= floor_y else {})
	rig.set_look("res://assets/character/%s.glb" % a[3], "res://assets/character/suit_dray_%s.glb" % a[3], false)
	for hidden: String in ["plates", "pack", "helmet", "visor", "boots"]:
		for n: Node3D in rig.find_children(hidden, "", true, false):
			n.visible = false
	SuitLook.dress(rig, a[4])
	var stow := PackStow.new()
	stow.set_process(false)
	rig.add_child(stow)
	for slot in ArmourModel.SLOTS:
		var held := ArmourModel.wear(rig.get_skeleton(), ArmourModel.BONES, a[4], a[5], slot, [], 0.2, 0.05, a[3])
		if slot == "pack":
			stow.set_up(rig, held)
	# How far behind its own origin does the rig sit?
	for i in 120:
		rig.set_motion(Vector3(0, floor_y, 0), Basis(), Vector3.ZERO, 6, 0.0, 0.0)
		rig.advance(STEP)
	var skeleton := rig.get_skeleton()
	var hips := (skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("pelvis"))).origin.z
	stow.room = PackStow.room_behind(a[1], str(seat.name))
	print("room behind: ", stow.room)
	var lamp := OmniLight3D.new()
	lamp.position = pos + Vector3(0, 1.3, 0) + basis.x * 0.9
	lamp.omni_range = 5
	root.add_child(lamp)
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.fov = 60
	camera.current = true
	var cell := root.size
	var sheet := Image.create(cell.x * 6, cell.y * 2, false, Image.FORMAT_RGB8)
	var frame := 0
	for i in 6:
		while frame < 40 + i * 15 + (60 if i == 5 else 0):
			frame += 1
			rig.set_motion(Vector3(pos.x, floor_y, pos.z) + faces * hips, basis, Vector3.ZERO, 6 if frame > 40 else 0, 0.0, 0.0)
			rig.advance(STEP)
			stow.step(STEP)
		for row in 2:
			var from := basis * (Vector3(1.25, 0.55, 0.1) if row == 0 else Vector3(0.75, 0.75, 1.35))
			camera.look_at_from_position(pos + from, pos + Vector3(0, 0.35, 0) + basis.z * 0.15)
			camera.near = 0.3
			await process_frame
			await RenderingServer.frame_post_draw
			var shot := root.get_texture().get_image()
			shot.convert(Image.FORMAT_RGB8)
			sheet.blit_rect(shot, Rect2i(Vector2i.ZERO, cell), Vector2i(cell.x * i, cell.y * row))
	sheet.save_png(a[0])
	quit()

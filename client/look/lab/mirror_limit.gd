extends SceneTree
## Draws more reflections than Godot has room for, until every one has had its turn, and then checks that one which lost
## its place and got it back looks the same. Needs a screen, because without one nothing is drawn. About a minute:
##   xvfb-run -a godot --path client --resolution 160x90 -s res://look/lab/mirror_limit.gd
## With `-- raw` it leaves Mirrors out, which closes the game: "Reflection probe atlas index invalid".

func _initialize() -> void:
	var raw := "raw" in OS.get_cmdline_user_args()
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.position = Vector3(0, 0, 6)
	camera.make_current()
	var red := StandardMaterial3D.new()
	red.emission_enabled = true
	red.emission = Color.RED
	var steel := StandardMaterial3D.new()
	steel.metallic = 1.0
	steel.roughness = 0.1
	_box(Vector3(0, 0, 8), Vector3(20, 20, 0.5), red)  # behind the camera, so only the mirror shows it
	_box(Vector3.ZERO, Vector3.ONE * 3.0, steel)
	for i in 90:
		var p := ReflectionProbe.new()
		p.size = Vector3.ONE * (20.0 if i == 0 else 1.0)
		p.origin_offset.z = 3.0 if i == 0 else 0.0
		p.interior = true
		p.position = Vector3(0, 0, 0) if i == 0 else Vector3(i % 10 - 5, i / 10 - 4, -20)
		if not raw:
			Mirrors.keep(p)
		root.add_child(p)
	var before := await _look(650)
	camera.position.z = -500.0  # past all of them, so the nearest are now the others
	await _look(100)
	camera.position.z = 6.0
	var after := await _look(400)
	print("the mirror shows %s, and %s after it lost its place" % [before, after])
	var good := before.r > 0.3 and before.r > before.b * 2.0 and absf(before.r - after.r) < 0.05
	print("MIRRORS OK" if good else "FAIL: a mirror is wrong")
	quit(0 if good else 1)


func _box(at: Vector3, size: Vector3, look: Material) -> void:
	var n := MeshInstance3D.new()
	n.mesh = BoxMesh.new()
	n.mesh.size = size
	n.mesh.material = look
	n.position = at
	root.add_child(n)


func _look(frames: int) -> Color:
	for i in frames:
		await process_frame
	await RenderingServer.frame_post_draw
	var shot := root.get_texture().get_image()
	return shot.get_pixel(shot.get_width() / 2, shot.get_height() / 2)

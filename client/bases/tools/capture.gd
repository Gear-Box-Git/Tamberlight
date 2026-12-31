extends SceneTree
## Saves pictures of a made-up base on rolling ground.
##   godot --path client -s res://bases/tools/capture.gd -- out=/tmp/shots [views=hero,inside] [size=1200x800]

const M := preload("res://bases/base_model.gd")
const TOWN := [
	["living", 6, 5, 1, 2], ["living", 4, 4, 0, 1], ["greenhouse", 0, 3, 0, 2], ["workshop", 9, 5, 1, 2], ["store", 6, 6, 1, 1],
	["drill", 13, 5, 0, 1], ["wind_tower", 2, 9, 0, 1], ["wind_tower", 6, 10, 0, 2], ["wind_tower", 11, 11, 0, 3], ["water_works", 12, 8, 0, 2],
	["generator", 5, 9, 0, 1], ["sun_field", 9, 12, 0, 2], ["rover_bay", 13, 1, 0, 1], ["tent", 1, 1, 0, 1], ["watch_mast", 3, 8, 0, 1], ["gun_post", 0, 13, 0, 2], ["shield", 9, 9, 0, 1], ["gun_post", 12, 13, 0, 3],
]
const VIEWS := {
	"hero": [Vector3(-13, 0.2, -40), Vector3(-8, 5.2, 0), 66.0],
	"above": [Vector3(-55, 45, -60), Vector3(0, 0, 0), 55.0],
	"living": [Vector3(-3, 1.7, -12.5), Vector3(-9, 1.4, -12.4), 78.0],
	"green": [Vector3(-32.5, 1.7, -23), Vector3(-34, 1.5, -10), 75.0],
	"shop": [Vector3(19, 1.7, -8.5), Vector3(6, 1.4, -11), 78.0],
	"back": [Vector3(30, 9, 52), Vector3(0, 1, 10), 60.0],
	"side": [Vector3(48, 7, -44), Vector3(4, 5, -5), 60.0],
}


func _initialize() -> void:
	var arg := {"out": "/tmp/shots", "views": "", "size": "1200x800"}
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		arg[kv[0]] = kv[1]
	_run.call_deferred(arg)


static func depth(x: float, z: float) -> float:
	return 2.6 + 0.7 * sin(x * 0.07 + 1.0) * cos(z * 0.06) + 0.35 * sin(x * 0.19 + z * 0.13) + 0.9 * sin(z * 0.03) + 0.05 * sin(x * 0.9) * sin(z * 0.8 + 1.0)


func _run(arg: Dictionary) -> void:
	await process_frame
	var wh: PackedStringArray = arg.size.split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	root.content_scale_size = root.size
	_stage()
	var b := M.new()
	b.ground = depth
	root.add_child(b)
	b.build(TOWN.map(func(t: Array) -> Dictionary:
		return {"key": t[0], "cell": Vector2i(t[1], t[2]), "turn": t[3], "level": t[4], "running": true, "health": 1.0}))
	var cam := Camera3D.new()
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.near = 0.05
	cam.far = 3000.0
	root.add_child(cam)
	cam.current = true
	DirAccess.make_dir_recursive_absolute(arg.out)
	for v: String in VIEWS:
		if arg.views != "" and not arg.views.split(",").has(v):
			continue
		cam.fov = VIEWS[v][2]
		cam.look_at_from_position(VIEWS[v][0], VIEWS[v][1])
		for i in 6:
			await process_frame
		root.get_texture().get_image().save_png("%s/base_%s.png" % [arg.out, v])
		print(v, "  draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			"  triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
	quit()


## Stand-in dunes, dust and a low sun, after the artifact's outpost picture. In play these come from client/world.
func _stage() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	const N := 160
	const W := 480.0
	for i in N + 1:
		for j in N + 1:
			var x := (float(i) / N - 0.5) * W
			var z := (float(j) / N - 0.5) * W
			st.set_uv(Vector2(x, z) / 14.0)
			st.add_vertex(Vector3(x, -depth(x, z), z))
	for i in N:
		for j in N:
			var k := i * (N + 1) + j
			for q in [k, k + N + 1, k + 1, k + 1, k + N + 1, k + N + 2]:
				st.add_index(q)
	st.generate_normals()
	var g := MeshInstance3D.new()
	g.mesh = st.commit()
	var sand := StandardMaterial3D.new()
	sand.albedo_color = Color("#A8643F")
	sand.roughness = 0.95
	sand.cull_mode = BaseMaterial3D.CULL_DISABLED
	sand.normal_enabled = true
	sand.normal_texture = load("res://assets/places/tex/plaster_n.jpg")
	g.mesh.surface_set_material(0, sand)
	root.add_child(g)
	var e := Environment.new()
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color("#8C6F58")
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color("#C4A083")
	e.ambient_light_energy = 0.55
	e.fog_enabled = true
	e.fog_light_color = Color("#8C6F58")
	e.fog_density = 0.0085
	e.ssao_enabled = true
	e.glow_enabled = true
	e.glow_intensity = 0.5
	var we := WorldEnvironment.new()
	we.environment = e
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color("#FFD9AE")
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 160.0
	root.add_child(sun)
	sun.look_at_from_position(Vector3(-0.7, 0.55, -0.6), Vector3.ZERO)

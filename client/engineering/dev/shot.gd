## Development only: takes still pictures of the service hatch and its units, several to a sheet.
## godot --path client -s res://engineering/dev/shot.gd -- out.png [key=value,key=value ...] ...
## Each group of words is one picture. Keys, with what they are when left out:
##   kind=Reactor  maker=Dray  size=1  hatch=      hatch maker, or none for a unit standing on the deck
##   open=1  out=0                                 cover 0 to 1, and metres the unit is drawn out
##   empty=0  health=1  patched=0  dead=           dead is which fuses, such as 2468
##   lamp=good  yaw=25  pitch=15  away=1.3  up=0  cell=480
extends SceneTree


func _initialize() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	var shots := args.slice(1)
	var columns := mini(shots.size(), 4) if shots.size() != 6 and shots.size() != 9 else 3
	var cell := Vector2i(480, 400)
	if shots.size() < 4:
		cell = Vector2i(760, 640)
	var sheet := Image.create(cell.x * columns, cell.y * ceili(shots.size() / float(columns)), false, Image.FORMAT_RGB8)
	var view := _room(cell)
	for i in shots.size():
		var o := {"kind": "Reactor", "maker": "Dray", "size": "1", "hatch": "-", "open": "1", "out": "0", "empty": "0", "health": "1", "patched": "0", "dead": "",
			"lamp": "good", "yaw": "25", "pitch": "15", "away": "1.3", "up": "0"}
		for bit in shots[i].split(",", false):
			o[bit.get_slice("=", 0)] = bit.get_slice("=", 1)
		var stand := Node3D.new()
		view.add_child(stand)
		var unit: Node3D = null
		if o.empty == "0":
			unit = UnitLook.unit(o.kind, o.maker, int(o.size))
			UnitLook.set_state(unit, float(o.health), o.patched == "1")
		var wall := view.get_node("wall") as Node3D
		wall.visible = o.hatch != "none"
		if o.hatch == "none":
			unit.position = Vector3(0, -0.33, 0.18)
			stand.add_child(unit)
		else:
			var hatch := UnitLook.hatch("" if o.hatch == "-" else o.hatch)
			stand.add_child(hatch)
			if unit:
				hatch.add_child(unit)
			UnitLook.slide(hatch, unit, float(o.out))
			UnitLook.set_open(hatch, float(o.open))
			UnitLook.set_lamp(hatch, o.lamp)
			for f in 8:
				UnitLook.set_fuse(hatch, f + 1, not str(f + 1) in o.dead)
		var camera := view.get_node("camera") as Camera3D
		var turn := Basis.from_euler(Vector3(-deg_to_rad(float(o.pitch)), deg_to_rad(float(o.yaw)), 0))
		var middle := Vector3(0, float(o.up), 0.0) if o.hatch != "none" else Vector3(0, -0.33 + float(o.up), 0)
		camera.transform = Transform3D(turn, middle + turn.z * float(o.away))
		for frame in 3:
			await process_frame
		await RenderingServer.frame_post_draw
		var image := view.get_texture().get_image()
		image.convert(Image.FORMAT_RGB8)
		sheet.blit_rect(image, Rect2i(Vector2i.ZERO, cell), Vector2i(i % columns, i / columns) * cell)
		stand.free()
	sheet.save_png(args[0])
	quit()


## A corner of an engineer's bay: a wall, which is solid, a deck, a ceiling lamp and a dimmer one.
func _room(size: Vector2i) -> SubViewport:
	var view := SubViewport.new()
	view.size = size
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("2a2d2f")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_energy = 0.40
	env.sky = Sky.new()
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color("c4c8ca")
	sky.sky_horizon_color = Color("62656a")
	sky.ground_horizon_color = Color("3f3d3b")
	sky.ground_bottom_color = Color("242220")
	sky.sun_angle_max = 0.0
	env.sky.sky_material = sky
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	var world := WorldEnvironment.new()
	world.environment = env
	view.add_child(world)
	var paint := StandardMaterial3D.new()
	paint.albedo_color = Color("8f9493")
	paint.roughness = 0.6
	var floor_paint := StandardMaterial3D.new()
	floor_paint.albedo_color = Color("4a4d4e")
	floor_paint.roughness = 0.8
	for b: Array in [["wall", Vector3(0, 0.3, -0.25), Vector3(1.5, 1.6, 0.5), paint], ["deck", Vector3(0, -0.55, 0), Vector3(6, 0.1, 6), floor_paint]]:
		var n := MeshInstance3D.new()
		n.name = b[0]
		var box := BoxMesh.new()
		box.size = b[2]
		n.mesh = box
		n.material_override = b[3]
		n.position = b[1]
		view.add_child(n)
	for l: Array in [[Vector3(0.5, 1.5, 1.3), 1.5, Color("fff0dc")], [Vector3(-1.4, 0.6, 1.6), 0.6, Color("d2deec")]]:
		var lamp := OmniLight3D.new()
		lamp.position = l[0]
		lamp.light_energy = l[1]
		lamp.light_color = l[2]
		lamp.omni_range = 5.0
		lamp.shadow_enabled = l[1] > 1.0
		view.add_child(lamp)
	var camera := Camera3D.new()
	camera.name = "camera"
	camera.fov = 45
	camera.near = 0.02
	view.add_child(camera)
	return view

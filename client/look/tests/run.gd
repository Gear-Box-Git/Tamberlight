extends SceneTree
## godot --headless --path client -s res://look/tests/run.gd

var _bad := 0
var _checks := 0


func _initialize() -> void:
	_run.call_deferred()
	# A script error stops _run half way, so never wait for ever.
	create_timer(60.0).timeout.connect(func() -> void:
		printerr("FAIL: the test did not finish")
		quit(1))


func ok(cond: bool, what: String) -> void:
	_checks += 1
	if not cond:
		_bad += 1
		printerr("FAIL: ", what)


func _run() -> void:
	_grade()
	_stones()
	_ondra()
	_ground_tiles()
	await _mirrors()
	await _lamps()
	await _in_the_world()
	_softened()
	print("look: %d checks, %d failed" % [_checks, _bad])
	quit(1 if _bad else 0)


## "Soften bright flashes" has a file of its own beside this one.
func _softened() -> void:
	var said := []
	var code := OS.execute(OS.get_executable_path(), ["--headless", "--path", ProjectSettings.globalize_path("res://"), "-s", "res://look/tests/soften_test.gd"], said, true)
	print("\n".join(said))
	ok(code == 0, "softened flashes")


## Godot closes the game at the 65th reflection, and hiding one gives no place back.
func _mirrors() -> void:
	for file in _scripts("res://"):
		var text := FileAccess.get_file_as_string(file)
		ok(text.count("ReflectionProbe.new()") <= text.count("Mirrors.keep("), "%s makes a reflection without Mirrors.keep" % file)
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.make_current()
	var was := Mirrors.placed()
	var row: Array[ReflectionProbe] = []
	for i in 100:
		var p := ReflectionProbe.new()
		p.size = Vector3.ONE * 4.0
		p.position.x = i * 10.0
		Mirrors.keep(p)
		root.add_child(p)
		row.append(p)
		ok(not Mirrors.has_place(p), "a new reflection has a place before anybody looked whether there is room")
	var near := func() -> Array: return range(100).filter(func(i: int) -> bool: return Mirrors.has_place(row[i]))
	Mirrors.share(row)
	ok(near.call() == range(Mirrors.MOST), "the nearest have the places, not %s" % [near.call()])
	camera.position.x = 15.0
	Mirrors.share(row)
	ok(near.call() == range(Mirrors.MOST), "a step or two changes nothing")
	camera.position.x = 990.0
	Mirrors.share(row)
	ok(near.call() == range(100 - Mirrors.MOST, 100), "at the other end the others have them")
	for i in range(90, 100):
		row[i].visible = false
	Mirrors.share(row)
	ok(near.call() == range(90 - Mirrors.MOST, 90), "hidden ones come last")
	var shelf := Node3D.new()
	root.add_child(shelf)
	row[89].reparent(shelf)
	ok(not Mirrors.has_place(row[89]), "one that is moved about waits for its turn")
	Mirrors.share(row)
	ok(Mirrors.has_place(row[89]), "and gets it")
	for p in row:
		p.free()
	ok(Mirrors.placed() == was, "a reflection that is gone keeps its place")
	shelf.free()
	# As near as it gets: aboard the ship with the most rooms, at the port with the most bays, among every other ship.
	var port := Node3D.new()
	root.add_child(port)
	var ring := CorrinRing.new()
	port.add_child(ring)
	for model in DirAccess.get_directories_at("res://assets/ships"):
		var ship := ShipModel.create(model)
		port.add_child(ship)
		ship.set_quality(2, 2, 2)
		ship.set_aboard(model == "gannet")
	for i in 5:
		await process_frame
	var all := port.find_children("*", "ReflectionProbe", true, false)
	ok(all.size() > 64, "more reflections than Godot has room for, only %d" % all.size())
	ok(Mirrors.placed() <= Mirrors.MOST, "%d reflections have a place" % Mirrors.placed())
	port.free()
	camera.free()


func _scripts(folder: String) -> Array[String]:
	var out: Array[String] = []
	for f in DirAccess.get_files_at(folder):
		if f.ends_with(".gd") and "/tests/" not in folder and "/lab/" not in folder:
			out.append(folder.path_join(f))
	for d in DirAccess.get_directories_at(folder):
		if not d.begins_with("."):
			out.append_array(_scripts(folder.path_join(d)))
	return out


func _grade() -> void:
	ok(LookGrade.grade(Color.BLACK).get_luminance() < 0.001, "black stays black")
	ok(LookGrade.grade(Color.WHITE).r > 0.98, "white stays white")
	var last := -1.0
	for i in 101:
		var y := LookGrade.grade(Color.WHITE * (i / 100.0)).get_luminance()
		ok(y >= last - 0.0001, "the grade never turns a brighter grey darker, at %d%%" % i)
		last = y


## People walk through stones, so none may stand higher than crates/tl-world allows for.
func _stones() -> void:
	var world: World = load("res://world/world.tscn").instantiate()
	for fine: int in [2, 1, 0]:
		var box := world._stone(fine).get_aabb()
		ok(box.end.y <= 0.98, "stone %d is no taller than STONE_TOP, %.2f" % [fine, box.end.y])
		ok(box.position.y < -0.2, "and reaches into the ground")
	var at_ground := world._stone(2).surface_get_arrays(0)
	var points: PackedVector3Array = at_ground[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = at_ground[Mesh.ARRAY_NORMAL]
	var out := 0
	for i in points.size():
		out += int(normals[i].dot(points[i] - Vector3(0, 0.16, 0)) > 0.0)
	ok(out == points.size(), "every face of a stone is lit from outside, %d of %d" % [out, points.size()])
	# The shader wears down the edges between the same faces that the stone was cut with. As many as it has room for.
	var skin: ShaderMaterial = world._stone(2).surface_get_material(0)
	var cuts: PackedVector4Array = skin.get_shader_parameter("cuts")
	var code: String = load("res://world/stone.gdshader").code
	ok(cuts.size() > 0 and code.contains("uniform vec4 cuts[%d];" % cuts.size()) and code.contains("i < %d;" % cuts.size()), "the shader knows all %d faces of a stone" % cuts.size())
	var on := 0
	for p in points:
		on += int(range(cuts.size()).any(func(i: int) -> bool: return absf(cuts[i].x * p.x + cuts[i].y * p.y + cuts[i].z * p.z - cuts[i].w) < 0.002))
	ok(on == points.size(), "and where they are, %d of %d" % [on, points.size()])
	for level in 3:
		ok(World.BOULDERS_REACH[level] < World.BOULDERS_REACH[level + 1], "boulders go further with each level")
		ok(World.BOULDERS_REACH[level] > World.STONES_REACH[level], "and further than small stones")
	world.free()


## A count that jumps at some distance draws a line across her, as it once did on Low.
func _ondra() -> void:
	var code: String = load("res://world/sky.gdshader").code
	var jump := RegEx.create_from_string("\\bw\\s*[<>][^;]*\\?")
	var from := code.find("vec3 ondra_surface(")
	var part := code.substr(from, code.find("\n}", from) - from)
	ok(from > 0 and part.contains("smoothstep(0.0016"), "Ondra's finer swirls fade in")
	ok(jump.search(part) == null, "and nothing about her clouds jumps with distance")


## The ground's position jumps back every 4096 m. Whatever reads it must come out the same on both sides, or a dead straight
## line runs over the land for miles, as one did along the far side of Oru.
func _ground_tiles() -> void:
	var code: String = load("res://world/ground.gdshader").code
	var sizes := 0
	for m in RegEx.create_from_string("(?:around\\(place\\.xyz, w, |place\\.\\w+[^;/]*\\) / |place\\.\\w+ / )([0-9.]+)").search_all(code):
		sizes += 1
		ok(is_zero_approx(fmod(4096.0, m.get_string(1).to_float())), "a picture %s m wide fits a whole number of times into 4096 m" % m.get_string(1))
	ok(sizes >= 4, "the ground's pictures were found, %d of them" % sizes)
	ok(RegEx.create_from_string("dot\\(place\\.").search(code) == null, "and nothing turns the position before it is made whole")
	ok(code.contains("vec3 flat_at = vec3(dot(whole_at, east)"), "east and north are measured from the whole position")


## What lamps cost, which the speed test (F5), F9 and the frame rate log all ask.
func _lamps() -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	var cam := Camera3D.new()
	stage.add_child(cam)
	cam.make_current()
	var panel := AreaLight3D.new()  # a ship's long lamps on Ultra. They once stopped the speed test.
	for l: Light3D in [OmniLight3D.new(), SpotLight3D.new(), panel]:
		stage.add_child(l)
		l.position = Vector3(0, 0, -3)
		l.shadow_enabled = true
	await _frames(1)
	var got := ViewCount.lamps(root)
	ok(got["lamps"] == 3 and got["shadow lamps"] == 3, "every kind of lamp is counted: %s" % got)
	for level in 4:
		# On foot or aboard, and a ship that lands.
		var more := 2 * Place.MORE_SHADOWS if level == 3 else 0
		var most: int = Place.LAMP_SHADOWS[level] + maxi(more, ShipModel.CABIN_SHADOWS[level]) + ShipModel.OUTSIDE_SHADOWS[level] + (4 if level == 3 else 0)
		ok(most <= Quality.LAMP_PARTS, "%s: %d shadows at once fit in %d parts" % [Quality.LEVELS[level], most, Quality.LAMP_PARTS])
	panel.area_size = Vector2(3.0, 4.0)
	panel.area_range = 7.0
	ok(is_equal_approx(ViewCount.reach_of(panel), 9.5), "a long lamp reaches from its edges")

	# Lamps draw every detail level of a person into their shadows unless told otherwise.
	var rig: Node3D = ClassDB.instantiate("PersonRig")
	stage.add_child(rig)
	rig.set_look("res://assets/character/body_m.glb", "res://assets/character/work_body_m.glb", false)
	for to: Array in [[3.5, 1], [12.0, 1], [40.0, 1], [2.0, Place.INDOOR_LAYER], [5.0, Place.INDOOR_LAYER], [12.0, Place.INDOOR_LAYER]]:
		var far: float = to[0]
		var layer: int = to[1]
		rig.light_layer = layer
		rig.set_motion(Vector3(0, 0, -far), Basis(), Vector3.ZERO, 0, 0.0, 0.0)
		rig.advance(0.02)
		var levels := {}
		for m: MeshInstance3D in rig.find_children("*", "MeshInstance3D", true, false):
			if m.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON:
				var name := String(m.name)
				levels[name.get_slice("_lod", 1) if "_lod" in name else "0"] = true
		ok(layer != 1 or levels.keys() == ["0" if far < 8.0 else "1" if far < 25.0 else "2"], "from %.0f m a person casts one shadow: %s" % [far, levels.keys()])
		ok(layer == 1 or levels.keys() == ["0" if far < 3.0 else "1" if far < 10.0 else "2"], "indoors a plainer one from %.0f m: %s" % [far, levels.keys()])
	stage.free()


func _in_the_world() -> void:
	var world: Node3D = load("res://world/world.tscn").instantiate()
	root.add_child(world)
	var hangar := Place.new()
	hangar.place = "corrin_hangar"
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.current = true
	var look := Look.new()
	look.world = world
	root.add_child(look)
	root.add_child(hangar)  # after Look, as places are in the game
	var env: Environment = world.get_node("Environment").environment
	var sun: DirectionalLight3D = world.get_node("Sun")

	for key: String in Look.ALWAYS.keys() + Look.LIGHTING.keys():
		ok(key in env, "Environment has " + key)
	ok(world.get_node("OndraLight").light_specular == 0.0, "Ondra's glow does not glare like a lamp")
	ok(world.get_node("OndraLight").light_cull_mask & Look.ROOMS == 0, "Ondra's glow, which has no shadow, stays out of rooms")

	# A lit screen is about 1.3 bright. The first look put a white cloud over it.
	ok(env.ssr_depth_tolerance <= 0.01, "a plate's thin rim is not smeared down a shiny worktop")
	ok(env.glow_hdr_threshold > 1.3, "screens are too dim to glow")

	var settings := UiSettings.shared()
	var middle := Vector3(0.0, 4.0, 0.0)
	var clear := []
	for level in Quality.LEVELS:
		settings.set_value("graphics", level)
		cam.position = middle
		await _frames(3)
		ok(hangar.has_node("LookRooms"), "a place added later gets its air")
		ok(env.volumetric_fog_enabled != env.fog_enabled, level + ": the hangar has one kind of air, not both or none")
		var rooms: LookRooms = hangar.get_node("LookRooms")
		var far: float = Look.ALWAYS.volumetric_fog_length
		clear.append(exp(-rooms.air_here * far) if env.volumetric_fog_enabled else 1.0 - env.fog_density)
		ok(env.volumetric_fog_density == 0.0, level + ": the air is only in the rooms")
		ok(sun.directional_shadow_max_distance == Look.ROOM_SUN_FAR, level + ": short sun shadows in a closed room")
		ok(env.sdfgi_enabled == (level == "ultra"), level + ": bounce light only at Ultra")
		# White walls in the sun were a blank sheet. Said again or not, the Sun must neither creep down nor come back at once.
		var full: float = look._full_sun
		for i in 40:
			if i % 2:
				sun.light_energy = full
			look._process(0.1)
		ok(absf(sun.light_energy - full * Look.PANE) < 0.02 * full and is_equal_approx(look._full_sun, full), level + ": windows take the edge off the Sun: %s of %s" % [sun.light_energy, full])
		ok(absf(sun.light_specular - Look.PANE_GLINT) < 0.03, level + ": and its glint off steel doors")
		cam.position = Vector3(0.0, 4.0, 5000.0)
		await _frames(3)
		ok(not env.volumetric_fog_enabled and not env.fog_enabled, level + ": no air in space")
		ok(sun.directional_shadow_max_distance == Look.SUN_FAR[Quality.level("shadows")], level + ": the Sun's shadows reach as far as the level says")
		cam.position = Vector3(0.0, 4.0, 9000.0)
		var tern := ShipModel.create("tern")
		tern.position = cam.position + Vector3(0.0, 0.0, -30.0)
		root.add_child(tern)
		await _frames(3)
		ok(absf(look.sun_reach(cam.position) - 54.0) < 0.1, level + ": alone in space the Sun's shadows reach over the ship: %s" % look.sun_reach(cam.position))
		look._reach_shadows(54.0, 0.001)
		ok(sun.directional_shadow_max_distance < 60.0 and sun.directional_shadow_split_1 == Look.SHIP_SPLITS[0], level + ": and its steps are even")
		tern.free()
		cam.position = Vector3(0.0, 4.0, 5000.0)
		await _frames(1)
		ok(sun.directional_shadow_max_distance == Look.SUN_FAR[Quality.level("shadows")], level + ": far again at once without it")
	for c: float in clear:
		ok(absf(c - clear[0]) < 0.01, "the air hides as much at every level: %s" % [clear])

	await _measure(look, env, sun)

	var glow := env.glow_intensity
	settings.set_value("flashes", true)
	ok(env.glow_intensity < glow, "softer flashes means softer glow")
	# Decks and yards of stations were black between their lamps.
	world.set_view(5, 0.0, 0.0, 0.0, 0.0)
	var desk: Vector3 = Place._v(hangar.points()[0].at)
	ok(look._in_yard(hangar.global_transform * desk) == 1.0, "where people go at a station, corners get light from its lamps")
	ok(Look.MOON_YARD > 0.0 and Look.MOON_YARD < 0.5, "the yards of a moon get some too, and most of theirs from the sky")
	ok(look._in_yard(Vector3(0.0, 0.0, 5000.0)) == 0.0, "and a ship in flight keeps its dark side")
	hangar.free()
	await _frames(2)  # a place that is gone must not break the next frame
	ok(look._rooms.is_empty(), "a place that is gone is forgotten")

	# On a moon the Sun in a puddle once put a white ball over the landing pad, and flames hid the engine bells.
	for spot: Array in [[7, Vector3(0, 45, -330)], [5, Vector3(900, 300, 900)]]:
		world.set_view(spot[0], spot[1].x, spot[1].y, spot[1].z, 0.0)
		look._process(0.1)
		ok(env.glow_hdr_luminance_cap <= 3.0, "very bright spots glow no more than a lamp, frame %d" % spot[0])
		ok(is_equal_approx(env.ambient_light_sky_contribution, 1.0 if spot[0] == 7 else 0.0), "shade is lit by the sky, or by a fill in space, frame %d" % spot[0])
	ok(env.ambient_light_energy > 0.05 and env.ambient_light_color.get_luminance() > 0.5, "the shaded side of a station is not pure black")
	var last := 1.0
	for up in 60:
		var share := Look.air_share({"planet": 1, "air_top": 60000.0, "altitude": up * 1100.0})
		ok(share <= last and last - share < 0.1, "going up, shade changes little by little")
		last = share
	ok(last == 0.0, "and the sky is gone above the air")
	ok(env.ssao_intensity * env.ssao_light_affect < 1.0, "corners under cupboards are shaded, not black")
	ok(Quality.SHADOW_FILTER[0] == RenderingServer.SHADOW_QUALITY_HARD, "no dotted shadows on Low")
	ok(LookRooms.dimness(Color("#5A4A48"), 0.5) > 0.9 and LookRooms.dimness(Color("#8E7C6A"), 0.65) < 0.1, "eyes open up in the darkest rooms alone")
	ok(Look.room_eyes(1.0, 0.0) > Look.ROOM_EXPOSURE * 1.5 and Look.room_eyes(1.0, 0.9) == Look.ROOM_EXPOSURE, "but not in a mine, where the suit's lamp is on")
	ok(CaveView.turned_down(CaveView.LAMP_NEAR, CaveView.LAMP_NEAR) == 1.0 and CaveView.turned_down(0.7, CaveView.LAMP_NEAR) < 0.45 and CaveView.turned_down(0.0, CaveView.LAMP_NEAR) > 0.0, "the suit's lamp turns down for rock close by, and never goes out")
	ok(CaveView.thrown_back(1) > 2.5 and CaveView.thrown_back(3) < 1.3, "ice throws far more of it back than grey rock")
	ok(CaveView.turned_down(0.7, 7.0, 4.0) < CaveView.turned_down(0.7, 7.0) * 0.35 and CaveView.turned_down(7.0, 7.0, 4.0) == 0.5, "so it turns down further there, most of all up close")
	# A white mug on a table in a mine glowed like a lamp under the suit's own light.
	var suit := UiSuitLamp.make(UiControls.new())
	var worst := 0.0
	for lamp: Array in [[CaveView.MINE_LAMP, suit, Look.ROOM_EXPOSURE], [UiSuitLamp.ENERGY, suit, Look.ROOM_EXPOSURE], [UiSuitLamp.ENERGY, suit, Look.ROOM_EXPOSURE * Look.DIM_ROOM]]:
		for far: float in [0.25, 0.5, 1.0, 2.0, 4.0]:
			worst = maxf(worst, lamp[0] * 0.8 * pow(far, -lamp[1].spot_attenuation) * lamp[2])
	ok(worst < env.glow_hdr_threshold * 1.2, "a white mug under the suit's lamp is as bright as %.1f at most, and glows from %.1f" % [worst, env.glow_hdr_threshold])
	ok(CaveView.LAMP * 0.8 * CaveView.turned_down(2.0, CaveView.LAMP_NEAR) * Look.NIGHT_EXPOSURE < env.glow_hdr_threshold, "nor does it in a cave")
	# It hung beside the camera: from behind it burnt the wearer's back white, and a warder's floated before the brow.
	var body: PersonRig = load("res://character/person.tscn").instantiate()
	root.add_child(body)
	body.set_look("res://assets/character/body_f.glb", "res://assets/character/suit_dray_body_f.glb", false)
	for turn: float in [0.0, 1.3, 3.0]:
		body.rotation.y = turn
		body.advance(0.1)
		var at := UiSuitLamp.on_suit(body, body.view_basis())
		var ahead := -at.basis.z
		var head: Vector3 = body.eye_transform().origin
		ok((head - at.origin).dot(ahead) < 0.0 and head.distance_to(at.origin) < 0.5 and ahead.dot(-body.global_basis.z) > 0.9, "the suit's lamp is at the collar, in front of the face and turned away from it")
	body.queue_free()
	suit.controls.free()
	suit.free()
	settings.set_value("bloom", 0.0)
	ok(env.glow_intensity == 0.0, "nothing glows with the setting at zero")
	settings.set_value("bloom", UiSettings.SPEC["bloom"][2])
	# At a loaded cave, the rock ahead is found the way the lamp points: straight down is the floor.
	var cave: CaveView = load("res://world/cave.tscn").instantiate()
	root.add_child(cave)
	cave.open(world)
	while cave.place(3, Vector3.ZERO).is_empty():
		cave.set_view(2, 0.0, 0.0, 0.0, 0.0)
		await process_frame
	var stand: Array = cave.place(3, Vector3(-65.0, 1.9, -20.0))
	cave.set_view(int(stand[3]), stand[0], stand[1], stand[2], 0.0)
	var down := -cave.holder(3).global_basis.y
	var drop: float = cave.get_node("Walls").ahead(3, down, 7.0)
	ok(drop > 0.5 and drop < 4.0, "the cave's floor is %.1f m under the eyes" % drop)
	ok(cave.get_node("Walls").ahead(3, down, 0.3) == 0.3, "and nothing is nearer than it is")
	# Floors were a smear at the height of a person's eyes, with only noise on them.
	for skin: ShaderMaterial in cave.get_node("Walls").skins:
		ok(skin.get_shader_parameter("trodden") is Texture2D, "cave floor %d has grit and chips on it" % skin.get_shader_parameter("kind"))
	cave.free()
	ok(Look.open_eyes(2.0, 1.0) == Look.EXPOSURE, "a moon's day is as it was")
	ok(Look.open_eyes(0.0, 1.0) > Look.EXPOSURE * 1.8, "eyes open up at night on a moon")
	ok(Look.open_eyes(0.0, 0.0) == Look.EXPOSURE, "but not in a shadow in space")
	ok(Look.open_eyes(2.9, 1.0, 0.1) > Look.EXPOSURE * 1.4, "and some with the Sun low, when most ground is in shade")
	ok(Look.open_eyes(0.0, 1.0, -0.5) == Look.NIGHT_EXPOSURE, "never further than at night")

	# Shade on Hale was black by day, and a storm could only be seen from inside it.
	var moon := {"planet": 4, "sunlight": 1.0, "sun_direction": Vector3(1.0, 0.1, 0.0).normalized(), "planet_center": Vector3(0, -90000, 0), "altitude": 2.0}
	var shade := World.soft_light(moon)
	moon.sun_direction = Vector3(1.0, -0.5, 0.0).normalized()
	ok(shade.length() > World.soft_light(moon).length() * 1.5, "sunny slopes light the shade by day, even with the Sun low")
	world.set_view(2, 0.0, 200500.0, 0.0, 0.0)
	var haze: ShaderMaterial = world.get_node("Haze").material_override
	ok(world.surroundings.dust == 0.0 and haze.get_shader_parameter("atmo_storm_radius") > 1000.0, "the air knows of a storm far off")
	ok((haze.get_shader_parameter("atmo_storm_at") as Vector3).length() > 20000.0, "and where it is")
	settings.set_value("graphics", "high")
	look._process(0.1)
	ok(not sun.shadow_contact_shadows_allow, "no rows of dashes on ground far off")
	world.surroundings["darkness"] = 0.9
	look._process(5.0)
	ok(env.tonemap_exposure > Look.EXPOSURE * 1.8, "eyes open up in a cave by day as well")
	world.set_view(4, 0.0, 90500.0, 0.0, 0.0)
	ok(world.surroundings.storm_kind == 2, "and that Hale's is of metal dust")
	world.set_view(5, 900.0, 300.0, 900.0, 0.0)
	look._process(0.1)
	ok(sun.shadow_contact_shadows_allow, "but thin things on ships and stations touch what they stand on")
	var ondra := Vector3(0.0, 0.0, -10.0)
	ok(absf(World.star_size(5, Vector3.ZERO, Vector3.RIGHT, ondra) - 3.5 / 400.0) < 0.0002, "the star is as big as it is from that far")
	ok(World.star_size(-1, Vector3(7.0e6, 0, 0), Vector3.LEFT, ondra) > 0.5, "and fills the view from close by")


## Timing the effects must leave the picture and the settings as they were.
func _measure(look: Look, env: Environment, sun: DirectionalLight3D) -> void:
	var settings := UiSettings.shared()
	settings.set_value("graphics", "high")
	settings.set_value("q_effects", "low")
	await _frames(2)
	var keys: Array = Look.ALWAYS.keys() + Look.LIGHTING.keys()
	var before := keys.map(func(k: String) -> Variant: return env.get(k))
	var shade := [sun.shadow_enabled, sun.light_angular_distance, sun.directional_shadow_blend_splits, sun.shadow_contact_shadows_allow]
	var m := LookMeasure.new(look)
	m.settle = 1
	m.timed = 1
	m.write_file = false
	root.add_child(m)
	await m.run()
	await _frames(2)
	ok(keys.map(func(k: String) -> Variant: return env.get(k)) == before, "timing the effects puts the light back")
	ok([sun.shadow_enabled, sun.light_angular_distance, sun.directional_shadow_blend_splits, sun.shadow_contact_shadows_allow] == shade, "and the Sun")
	ok(world_parts_visible(look), "and the haze and the lens")
	ok(settings.get_value("graphics") == "custom" and settings.get_value("q_effects") == "low" and settings.get_value("q_lighting") == "high", "and the player's own settings")
	settings.set_value("graphics", "auto")
	await m.run()
	ok(settings.get_value("graphics") == "auto", "and the automatic choice")
	m.free()


func world_parts_visible(look: Look) -> bool:
	return look._lens.visible and look.world.get_node("Haze").visible


func _frames(n: int) -> void:
	for i in n:
		await process_frame

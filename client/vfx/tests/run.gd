extends SceneTree
## godot --headless --path client -s res://vfx/tests/run.gd

const ShipVfxS := preload("res://vfx/ship_vfx.gd")
const PlaceS := preload("res://vfx/place_vfx.gd")
const FootS := preload("res://vfx/foot_vfx.gd")

class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, _type: int, _t: Array[ScriptBacktrace]) -> void:
		seen.append("%s:%d %s %s" % [file, line, code, why])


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


func ship(named: bool) -> Node3D:
	var m := Node3D.new()
	var hull := MeshInstance3D.new()
	hull.name = "hull"
	var b := BoxMesh.new()
	b.size = Vector3(6, 6, 38)
	hull.mesh = b
	m.add_child(hull)
	if named:
		for i in 4:
			var e := MeshInstance3D.new()
			e.name = "engine_%d" % i
			var c := BoxMesh.new()
			c.size = Vector3(1.6, 1.6, 2)
			e.mesh = c
			e.position = Vector3(-1 if i % 2 else 1, -1 if i > 1 else 1, 19)
			m.add_child(e)
		var lift := Node3D.new()
		lift.name = "engine_lift_l"
		lift.position = Vector3(-3, -3, -5)
		m.add_child(lift)
		for i in 6:
			var p := MeshInstance3D.new()
			p.name = "panel_%d" % i
			var pm := BoxMesh.new()
			pm.size = Vector3(3, 0.1, 5)
			pm.material = StandardMaterial3D.new()
			p.mesh = pm
			p.position = Vector3(5, 0, i * 3)
			m.add_child(p)
	root.add_child(m)
	return m


func fitted(m: Node3D) -> Node3D:
	var v: Node3D = ShipVfxS.new()
	m.add_child(v)
	v.setup(m)
	return v


func spin(v: Node3D, s: Dictionary, seconds := 8.0) -> void:
	for i in int(seconds / 0.05):
		v.update(s, 0.05)


func count(v: Node3D, kind: int) -> int:
	return v.engines.filter(func(e: Dictionary) -> bool: return e.kind == kind).size()


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	for named: bool in [true, false]:
		var tag := "named" if named else "fallback"
		var m := ship(named)
		var v := fitted(m)
		ok(v.used_fallback != named, tag + ": fallback flag")
		ok(count(v, 0) == 4, tag + ": four main engines")
		ok(count(v, 1) == (1 if named else 4), tag + ": lift engines")
		ok(count(v, 2) > 0, tag + ": thrusters")
		ok(v.panels.size() == (6 if named else 0), tag + ": panels")
		for e: Dictionary in v.engines:
			if e.kind == 0:
				ok(e.dir.is_equal_approx(Vector3(0, 0, 1)), tag + ": main exhaust is aft")
				ok(e.pos.z >= 19.9, tag + ": plume starts at the nozzle exit")
			elif e.kind == 1:
				ok(e.dir.is_equal_approx(Vector3(0, -1, 0)), tag + ": lift exhaust is down")
		ok(v.is_idle(), tag + ": idle after setup")

		spin(v, {"throttle": 1.0, "lift": 1.0})
		ok(v.plumes.visible and v.plumes.multimesh.visible_instance_count == 4 + count(v, 1), tag + ": plumes on")
		var i := 0
		while DisplayServer.get_name() != "headless" and i < 4:
			ok(v.plumes.multimesh.get_instance_transform(i).basis.z.normalized().z > 0.99, "drawn plume is aft")
			i += 1
		ok(ShipVfxS._facing(Vector3.BACK).z.is_equal_approx(Vector3.BACK), "plume box faces aft")
		ok(ShipVfxS._facing(Vector3.DOWN).z.is_equal_approx(Vector3.DOWN), "plume box faces down")
		ok(not v.shimmer.visible and not v.dust.visible, tag + ": no shimmer or dust in vacuum")
		spin(v, {})
		ok(v.is_idle(), tag + ": idle again with an empty state")
		ok(not v.dust.emitting and not v.sparks.emitting and not v.streaks.emitting, tag + ": nothing emits when idle")

		for k: float in [900.0, 1500.0, 2500.0, 9000.0]:
			spin(v, {"skin_temp": k, "velocity": Vector3(0, 0, -7000), "air_density": 0.0})
			ok(not v.entry_skin.visible and not v.entry_plasma.visible and not v.sparks.visible, tag + ": no entry glow in vacuum at %d K" % int(k))
		var hot := {"skin_temp": 1700.0, "velocity": Vector3(0, -2000, -5000), "air_density": 0.0005}
		spin(v, hot)
		ok(v.entry_skin.visible and v.entry_plasma.visible and v.sparks.emitting, tag + ": entry glow in thin air")
		var before: float = v.entry
		hot.air_density = 0.0
		v.update(hot, 0.016)
		ok(before > 0.9 and v.entry == 0.0, tag + ": glow stops with the air")
		spin(v, {"skin_temp": 700.0, "velocity": Vector3(0, 0, -5000), "air_density": 0.0005})
		ok(not v.entry_skin.visible, tag + ": cool hull does not glow")

		var land := {"lift": 0.8, "air_density": 1.0, "height": 5.0}
		spin(v, land)
		ok(v.dust.emitting and v.dust_sheet.visible, tag + ": dust near the ground")
		land.dusty = 0.05
		spin(v, land)
		ok(v.dust_amount < 0.06, tag + ": wet pad gives little dust")
		land.dusty = 1.0
		land.height = 41.0
		spin(v, land)
		ok(not v.dust.visible and not v.dust_sheet.visible, tag + ": no dust at 41 m")
		land.height = 5.0
		land.air_density = 0.0
		spin(v, land)
		ok(not v.dust.visible, tag + ": no dust without air")
		land.air_density = 1.0
		land.lift = 0.0
		spin(v, land)
		ok(not v.dust.visible, tag + ": no dust without thrust")

		spin(v, {})
		v.update({"throttle": 1.0}, 0.016)
		ok(v.throttle > 0.0 and v.throttle < 0.3, tag + ": sudden throttle is smoothed")
		spin(v, {"panels": 1.0})
		ok(v.is_idle(), tag + ": open panels stay dark while the engines rest")
		spin(v, {"panels": 1.0, "mode": 1})
		ok(v.panel_heat > 0.95, tag + ": panels heat")
		for p: MeshInstance3D in v.panels:
			ok(p.material_overlay != null, tag + ": every heat panel glows")
		spin(v, {}, 40.0) # panels cool slowly
		ok(v.is_idle(), tag + ": idle at the end")
		if named:
			ok(v.panels[0].material_overlay == null, "overlay removed when cold")

		# Translating to starboard must fire gas to port only.
		v.update({"rcs_translate": Vector3(1, 0, 0)}, 0.05)
		for e: Dictionary in v.engines:
			if e.kind == 2 and e.power > 0.0:
				ok(e.dir.x < 0.0, tag + ": thruster gas opposes the push")

		for key: Array in [["mode", 2], ["throttle", 1.0], ["lift", 1.0], ["gear", 1.0], ["panels", 1.0], ["flaps", [0.2, 0.3]],
				["skin_temp", 2000.0], ["air_density", 1.2], ["height", 0.0], ["speed", 900.0], ["velocity", Vector3.ZERO],
				["rcs_translate", Vector3.ONE], ["rcs_rotate", Vector3.ONE], ["ground_colour", Color.GRAY], ["dusty", 1.0], ["up", Vector3.ZERO]]:
			v.update({key[0]: key[1]}, 0.05)
		v.update({"throttle": 1, "lift": 1, "speed": 300, "air_density": 1}, 0.0)
		spin(v, {})

		for q in 4:
			v.quality = q
			ok(v.particle_budget() <= 1500, "particle budget at quality %d" % q)
		v.quality = 0
		spin(v, {"throttle": 1.0, "air_density": 1.2})
		ok(v.plumes.visible and not v.shimmer.visible, tag + ": low quality has no shimmer")
		v.quality = 2
		spin(v, {"throttle": 1.0, "air_density": 1.2})
		ok(v.shimmer.visible, tag + ": shimmer in air")
		var a: Vector3 = v.anchor.global_position
		v.shift_origin(Vector3(100, 0, 5))
		ok((v.anchor.global_position - a).is_equal_approx(Vector3(100, 0, 5)), tag + ": origin shift moves the dust")
		m.free()

	var unset: Node3D = ShipVfxS.new()
	unset.update({"throttle": 1.0}, 0.016)
	unset.shift_origin(Vector3.ONE)
	unset.free()

	for n: Node3D in [PlaceS.steam_vent(), PlaceS.street_dust(Vector3(8, 1, 40)), PlaceS.blowing_dust(Vector3(30, 3, 30)), PlaceS.welding_sparks()]:
		root.add_child(n)
		ok(n.get_child_count() > 0 and n.get_child(0) is GPUParticles3D and n.get_child(0).emitting, "place effect runs: " + n.name)
		n.free()
	var f: Node3D = FootS.new()
	root.add_child(f)
	f.step(Vector3(1, 0, 1))
	f.shift_origin(Vector3.ONE)
	ok(f.get_child(0).visible and f.get_child(0).global_position.is_equal_approx(Vector3(2, 1.02, 2)), "footstep puff")
	f.free()
	ok(FootS.breath_material().shader != null, "breath material")
	_quality()
	_real_ship()
	_every_ship()
	_dust_by_ship()
	_in_the_world()
	_moves()
	_wind()
	_breaking()
	await _first_use()
	for t in 40:
		var b: float = FootS.breath_level(t * 0.3, 0.5, 1.0)
		ok(b >= 0.0 and b <= 1.0, "breath range")
	ok(errors.seen.is_empty(), "no errors: " + "\n".join(errors.seen))
	OS.remove_logger(errors)
	print("vfx: %d checks, %d failed" % [_checks, _bad])
	quit(1 if _bad else 0)


class Skies:
	extends Node
	signal spawned(id: int, info: Dictionary)
	signal despawned(id: int)
	signal state_changed(id: int, state: Dictionary)
	signal disconnected(why: String)
	signal event(e: Dictionary)
	signal origin_moved
	signal connected(you: int)
	var at := Transform3D.IDENTITY
	var middle := [2, 0.0, 200000.0, 0.0, 0.0]
	func transform_of(_id: int) -> Transform3D: return at
	func true_place(_drawn: Vector3) -> Array: return middle.duplicate()
	func ship_of(_id: int) -> int: return -1


class Around:
	extends Node3D
	var surroundings := {}


class Things:
	extends Node
	var ships: Dictionary[int, ShipModel] = {}
	var people: Dictionary[int, Node3D] = {}
	var crates: Dictionary[int, Node3D] = {}
	var places: Dictionary[int, Place] = {}


class Stage:
	extends Node3D
	var world := Around.new()
	var entities := Things.new()
	var game := Skies.new()
	var fx := VfxRoot.new()

	func _init() -> void:
		for n: Node in [world, entities, game, fx]:
			add_child(n)

	func _ready() -> void:
		fx.listen_to(game) # after it found the real one


## Choosing Low must never let anyone see better through dust. lab/cover.gd checks the same by drawing it.
func _quality() -> void:
	for thick: float in [0.10, 0.25, 0.42]:
		var cover := []
		for q in 4:
			# What a cloud blocks goes by billows x area x log of what each lets through.
			cover.append(-log(1.0 - ShipVfxS.billow_density(thick, q)) * ShipVfxS.BILLOWS[q] * pow(ShipVfxS.BILLOW_SIZE[q], 2.0))
		for q in 4:
			ok(absf(cover[q] / cover[2] / ShipVfxS.BILLOW_EXTRA[q] - 1.0) < 0.02 and cover[q] > cover[2] * 0.98, "dust blocks the same at quality %d" % q)
	var game := Skies.new()
	root.add_child(game)
	var all := VfxRoot.new()
	root.add_child(all)
	all.listen_to(game)
	var ship_info := {"kind": {"type": "Ship"}}
	game.spawned.emit(1, ship_info)
	for q in 4:
		all.set_quality(q)
		game.spawned.emit(2, ship_info)
		ok(all.ships[1].quality == q and all.ships[2].quality == q, "quality %d reaches ships old and new" % q)
		var v: ShipVfx = all.ships[2]
		spin(v, {"lift": 0.7, "air_density": 0.9, "height": 5.0}, 4.0)
		ok(v.dust.amount == ShipVfxS.BILLOWS[q], "billow count follows quality")
		var density: float = (v.dust.material_override as ShaderMaterial).get_shader_parameter("density")
		ok(absf(density - ShipVfxS.billow_density(lerpf(0.10, 0.42, v.dust_amount), q)) < 0.001, "billow thickness follows quality")
		ok(v.main_light.shadow_enabled == (q == 3), "only ultra casts engine shadows")
		ok(v.main_light.distance_fade_enabled and v.main_light.distance_fade_shadow < 200.0, "and only near by")
	all.free()
	game.free()


## The Tern's own engine marks. Its small thrusters were once taken for main engines, which put a
## flame at the nose, and its lift engines fired aft.
func _real_ship() -> void:
	var tern: Node3D = ShipModel.create("tern")
	root.add_child(tern)
	var v: ShipVfx = ShipVfxS.new()
	tern.add_child(v)
	v.setup(tern)
	ok(not v.used_fallback and v.engines.size() == tern.data.engines.size(), "one flame for each engine the ship has")
	for kind in 3:
		var want: Array = tern.data.engines_of(["main", "lift", "small"][kind])
		var got: Array = v.engines.filter(func(e: Dictionary) -> bool: return e.kind == kind)
		ok(got.size() == want.size() and not want.is_empty(), "engines of kind %d" % kind)
		for e: Dictionary in got:
			var mark: Array = want.filter(func(w: Dictionary) -> bool: return w.name == String(e.node.name))
			ok(mark.size() == 1 and e.pos.distance_to(mark[0].pos) < 0.01 and e.dir.dot(mark[0].fires) > 0.999 and is_equal_approx(e.radius, mark[0].radius),
					"%s burns where the ship says" % e.node.name)
	# No renderer here, so read the engines rather than the drawn flames.
	spin(v, {"throttle": 1.0})
	var lit: Array = v.engines.filter(func(e: Dictionary) -> bool: return e.power > 0.0)
	ok(lit.size() == 4 and v.plumes.multimesh.visible_instance_count == 4, "full throttle burns four engines")
	ok(lit.all(func(e: Dictionary) -> bool: return e.dir.z > 0.999 and e.pos.z > 10.0), "all at the tail, pointing aft")
	spin(v, {"lift": 1.0, "air_density": 1.0})
	ok(v.engines.all(func(e: Dictionary) -> bool: return e.kind != 1 or e.power == 0.0), "no flame through a shut hatch")
	ok(not v.lift_light.visible, "no light through a shut hatch")
	tern.apply_visible({"lift": 1.0}, 0.0)
	spin(v, {"lift": 1.0, "air_density": 1.0})
	lit = v.engines.filter(func(e: Dictionary) -> bool: return e.power > 0.0)
	ok(lit.size() == 4 and lit.all(func(e: Dictionary) -> bool: return e.dir.y < -0.999), "four lift engines burn downwards")
	ok(v.panels.size() >= 6 and v.panels.all(func(p: MeshInstance3D) -> bool: return String(p.name).begins_with("panel_heat")),
			"hatches, wingtips and covers do not glow with the heat panels")
	tern.free()


## Triangles of the nearest outside model, each part with its transform in ship axes.
func skin(model: ShipModel) -> Array:
	var out := []
	for g: MeshInstance3D in model.get_node("Outside0").find_children("*", "MeshInstance3D", true, false):
		var x := g.transform
		var up := g.get_parent()
		while up != model:
			x = (up as Node3D).transform * x
			up = up.get_parent()
		# Hatches and gear doors stand open in the way of some lift engines.
		if g.mesh and not g.name.begins_with("hatch") and not g.name.begins_with("gear"):
			out.append([x, g.mesh.generate_triangle_mesh()])
	return out


## Metres to the hull from here, INF when nothing is that way.
func gap(parts: Array, from: Vector3, way: Vector3) -> float:
	var best := INF
	for p: Array in parts:
		var into: Transform3D = p[0].affine_inverse()
		var hit: Dictionary = p[1].intersect_ray(into * from, (into.basis * way).normalized())
		if hit:
			best = minf(best, (p[0] * hit.position).distance_to(from))
	return best


## Flames start at the hull, and point away from it.
func _every_ship() -> void:
	for ship_name in ShipData.names():
		var model := ShipModel.create(ship_name)
		root.add_child(model)
		model.apply_visible({"lift": 1.0, "gear": 1.0}, 0.0)
		var v := fitted(model) as ShipVfx
		ok(v.engines.size() == model.data.engines.size() and not v.used_fallback, ship_name + " has a flame for each engine")
		ok(v.panels.is_empty() == model.data.motions_of("panels").is_empty(), ship_name + ": its heat panels glow")
		ok(v._panel_mats.all(func(p: ShaderMaterial) -> bool: return (p.get_shader_parameter("inner") as Vector3).is_normalized()),
				ship_name + ": on their inner side")
		var parts := skin(model)
		for e: Dictionary in v.engines:
			var r: float = e.radius
			var what := "%s %s " % [ship_name, e.node.name]
			ok(gap(parts, e.pos + e.dir * 0.05, -e.dir) < 4.0 * r + 0.4, what + "starts at the hull")
			# The mark may lie a little under a cover or in a recess.
			ok(gap(parts, e.pos + e.dir * (0.5 * r + 0.1), e.dir) > 5.0 * r, what + "fires clear of the hull")
		for l: OmniLight3D in [v.main_light, v.lift_light]:
			ok(l.light_cull_mask & ShipModel.INSIDE_LAYER == 0 and l.light_cull_mask & ShipModel.OWN_HULL_LAYER != 0,
					ship_name + ": engine light reaches the hull and not the rooms")
		var eye := model.data.eye("pilot").origin
		var rooms := VfxRoot.rooms_near(model.data, eye)
		ok(rooms[0].size() == mini(model.data.rooms.size(), VfxRoot.ROOMS), ship_name + ": rooms round the pilot")
		var held := false
		for i in rooms[0].size():
			held = held or AABB(rooms[0][i], rooms[1][i] - rooms[0][i]).has_point(eye)
		ok(held, ship_name + ": the pilot's eyes are in a room that effects stay out of")
		v.keep_out_of(rooms[0].size(), Transform3D(), rooms[0], rooms[1])
		v.keep_out_of(0, Transform3D(), PackedVector3Array(), PackedVector3Array())
		ok((v.entry_skin.material_override as ShaderMaterial).get_shader_parameter("room_count") == 0, "and may be seen again from outside")
		for d in model.data.doors:
			if "outside" in d.joins:
				var way := VfxRoot.way_out(model.data, d)
				ok(way != Transform3D() and model.data.room_at(way * Vector3(0, 1.0, 0)) == "", "%s %s leads out" % [ship_name, d.name])
		model.free()
		ShipFiles._cache.erase(ship_name) # all of them at once take gigabytes


func _dust_by_ship() -> void:
	var spread: Array[float] = []
	for ship_name: String in ["stray", "tern", "patience"]:
		var model := ShipModel.create(ship_name)
		root.add_child(model)
		model.apply_visible({"lift": 1.0}, 0.0)
		var v := fitted(model) as ShipVfx
		var down := -model.data.ground
		spin(v, {"lift": 0.8, "air_density": 1.0, "height": down}, 4.0)
		ok(v.dust_amount > 0.8, ship_name + " raises dust where it stands, however tall it is")
		ok(v.lift_light.position.y > -down, ship_name + ": engine light stays above the ground")
		spread.append((v.dust.process_material as ShaderMaterial).get_shader_parameter("ring"))
		model.free()
		ShipFiles._cache.erase(ship_name)
	ok(spread[0] < spread[1] and spread[1] < spread[2], "a bigger ship raises a wider cloud")


func _in_the_world() -> void:
	var s := Stage.new()
	root.add_child(s)
	var fx := s.fx
	# A quarter of the way round the moon, where up is +X.
	s.game.at.origin = Vector3(10, 0, 0)
	s.world.surroundings = {"planet": 3, "planet_center": Vector3(-125000, 0, 0), "air_density": 0.9, "dust": 0.0, "wind": Vector3(0, 0, 3)}
	s.game.spawned.emit(1, {"kind": {"type": "Ship"}})
	var state := {"ship": {"lift": 0.8}, "air_density": 0.9, "height": 6.0, "speed": 0.0}
	s.game.state_changed.emit(1, state)
	var v := fx.ships[1]
	fx._process(0.05)
	ok(v.lift > 0.79 and v.dust_amount > 0.3, "a ship that appears with its engines lit is lit at once")
	ok(v.anchor.global_basis.y.dot(Vector3.RIGHT) > 0.999, "dust lies on the ground, whichever way is down")
	ok(v.anchor.global_position.is_equal_approx(Vector3(4, 0, 0)), "and at its height")
	var ice: Color = (v.dust.material_override as ShaderMaterial).get_shader_parameter("colour")
	ok(ice.b > ice.r - 0.05, "ice is not raised as red dust")

	fx.wind._last = Vector3(3, 0, 0)
	s.game.origin_moved.emit()
	var from := v.anchor.global_position
	s.game.middle = [2, 1500.0, 200000.0, 0.0, 0.0]
	s.game.origin_moved.emit()
	ok((v.anchor.global_position - from).is_equal_approx(Vector3(-1500, 0, 0)), "dust stays where it was when the origin moves")
	ok(fx.wind._last.is_equal_approx(Vector3(-1497, 0, 0)), "and so does the wind")
	s.game.at.origin.x -= 1500.0
	fx._process(0.05)
	ok(v.dust.visible, "dust goes on after the origin moves")
	s.game.middle[0] = -1
	s.game.origin_moved.emit()
	ok(not v.dust.visible and not v.dust_sheet.visible, "no dust is carried into another frame")

	fx._process(0.05)
	s.game.despawned.emit(1)
	ok(fx.ships.is_empty() and v.dust.visible and not v.plumes.visible and not v.lift_light.visible, "dust outlives the ship that raised it; its flames do not")
	for i in 80:
		fx._process(0.1)
	ok(fx._leaving.is_empty(), "and is cleared away")

	# On a pad high over the canyon floor.
	var pad := Place.new()
	pad.data = {"colliders": [{"at": [0.0, -0.5, 0.0], "half": [20.0, 0.5, 4.0], "rot": [0.0, sin(PI / 8), 0.0, cos(PI / 8)], "point": ""}], "probes": []}
	pad.is_built = true
	s.entities.places[9] = pad
	s.add_child(pad)
	ok(is_equal_approx(fx.floor_under(Vector3(0, 6, 0), 50.0).get("height", 0.0), 6.0), "a pad is ground")
	ok(fx.floor_under(Vector3(10, 6, -10), 50.0).has("height") and fx.floor_under(Vector3(10, 6, 10), 50.0).is_empty(), "pads are found turned the right way")
	ok(fx.floor_under(Vector3(0, -6, 0), 50.0).is_empty(), "a pad overhead is not")
	var over := {"air_density": 0.9, "height": 95.0}
	fx._set_scene(over, VfxRoot.Move.new(), Transform3D(Basis(), Vector3(0, 6, 0)))
	ok(is_equal_approx(over.height, 6.0) and over.dusty < 0.5, "a swept pad gives a little dust, at its own height")
	pad.data.probes = [{"at": [0.0, 5.0, 0.0], "size": [50.0, 20.0, 50.0], "interior": true}]
	over = {"air_density": 0.9, "height": 95.0}
	fx._set_scene(over, VfxRoot.Move.new(), Transform3D(Basis(), Vector3(0, 6, 0)))
	ok(over.dusty == 0.0, "a hangar gives none")
	s.free()


## What a report about a ship says: velocity, turning and what else is given.
func report(vel: Vector3, more := {}, spin_now := Vector3.ZERO, ship_state := {}) -> Dictionary:
	var out := {"ship": ship_state, "pose": {"frame": "System", "rot": [0.0, 0.0, 0.0, 1.0]}, "vel": {"linear": [vel.x, vel.y, vel.z], "angular": [spin_now.x, spin_now.y, spin_now.z]}}
	out.merge(more)
	return out


func _moves() -> void:
	var s := Stage.new()
	root.add_child(s)
	var fx := s.fx
	s.game.spawned.emit(1, {"kind": {"type": "Ship"}})
	var m := fx._moves[1]
	var tell := func(state: Dictionary) -> void:
		if m.at > 0.0:
			m.at = fx._now() - VfxRoot.REPORT
		m.knocked = -1.0
		s.game.state_changed.emit(1, state)
	var sparks := func() -> bool: return fx.bursts._all[BurstVfx.Kind.SPARKS].any(func(p: GPUParticles3D) -> bool: return p.visible)
	tell.call(report(Vector3(0, 0, -50)))
	ok(m.push == Vector3.ZERO, "a ship that appears moving has not just been pushed")
	tell.call(report(Vector3(0.5, 0, -50)))
	ok(m.push.x > 0.5 and absf(m.push.z) < 0.01, "sliding faster shows the side thrusters")
	tell.call(report(Vector3(0.5, 0, -50), {}, Vector3(0, 0.05, 0)))
	ok(m.turn.y > 0.5 and m.push == Vector3.ZERO, "turning faster shows the turning thrusters")
	tell.call(report(Vector3(0.5, 0, -51), {}, Vector3(0, 0.05, 0), {"throttle": 0.5}))
	ok(m.push == Vector3.ZERO and m.turn == Vector3.ZERO, "the main engines are not mistaken for thrusters")
	tell.call(report(Vector3(0.5, -0.4, -51), {"height": 2000.0}))
	ok(m.push == Vector3.ZERO, "nor is falling")
	ok(not sparks.call(), "and none of that is a knock")
	tell.call(report(Vector3(0.5, -0.4, 6)))
	tell.call(report(Vector3(0.5, -0.4, -1)))
	ok(sparks.call(), "sparks where a ship hits a wall")
	var spot := fx.ships[1].touching(Vector3(0, 0, 1))
	ok(spot.z > 15.0 and spot.z < 21.0 and absf(spot.x) < 0.1, "at the end that hit it")
	fx.bursts.forget()
	tell.call(report(Vector3(0, 0, -20), {}, Vector3.ZERO, {"mode": "Travel"}))
	tell.call(report(Vector3(0, 0, 0.5)))
	ok(not sparks.call(), "the end of a long burn is not a knock")
	tell.call(report(Vector3(0, 0, -6)))
	tell.call(report(Vector3(0, 0, -6), {"pose": {"frame": {"type": "Body", "value": 5}, "rot": [0.0, 0.0, 0.0, 1.0]}, "vel": {"linear": [0, 0, 1], "angular": [0, 0, 0]}}))
	ok(not sparks.call(), "going from one frame to another is not a knock")
	tell.call(report(Vector3(0, 0, -6), {"pose": {"frame": "Root", "rot": [0.0, 0.0, 0.0, 1.0]}, "vel": {"linear": [0, 0, 9], "angular": [0, 0, 0]}}))
	ok(m.frame is String and not sparks.call(), "nor is going to one of another kind")

	var tern := ShipModel.create("tern")
	s.add_child(tern)
	s.entities.ships[1] = tern
	var air := func() -> bool: return fx.bursts._all[BurstVfx.Kind.AIR].any(func(p: GPUParticles3D) -> bool: return p.visible)
	var opens := {"type": "PointChanged", "target": 1, "point": "door_side", "open": 1.0}
	fx._since[1] = fx._now()
	s.game.event.emit(opens)
	ok(not air.call(), "doors that stood open already let out no air")
	fx._since[1] = -10.0
	s.game.event.emit({"type": "PointChanged", "target": 1, "point": "door_hold", "open": 1.0})
	ok(not air.call(), "nor do doors between rooms")
	s.game.event.emit(opens)
	ok(air.call(), "an outer door opened on vacuum does")
	fx.bursts.forget()
	fx._flat[1] = {"air_density": 0.8}
	s.game.event.emit(opens)
	ok(not air.call(), "but not where there is air outside")

	var crate := Node3D.new()
	s.add_child(crate)
	s.entities.crates[7] = crate
	var dust := func() -> bool: return fx.bursts._all[BurstVfx.Kind.DUST].any(func(p: GPUParticles3D) -> bool: return p.visible)
	s.game.state_changed.emit(3, {"person": {"carrying": 7}})
	s.game.state_changed.emit(3, {"person": {"carrying": null}})
	ok(not dust.call(), "a crate put down in vacuum raises no cloud")
	s.world.surroundings = {"planet": 2, "planet_center": Vector3(0, -200000, 0), "air_density": 1.0}
	s.game.state_changed.emit(3, {"person": {"carrying": 7}})
	s.game.state_changed.emit(3, {"person": {"carrying": null}})
	ok(dust.call(), "one put down in the desert does")
	s.game.disconnected.emit("")
	ok(fx.ships.is_empty() and fx._leaving.is_empty() and not dust.call(), "nothing is left after leaving")
	s.free()


func _wind() -> void:
	ok(WindVfx.strength(3.0, 0.0, 1.0) == 0.0, "a light wind lifts nothing")
	ok(WindVfx.strength(26.0, 1.0, 1.0) == 1.0 and WindVfx.strength(14.0, 0.0, 1.0) > 0.1, "a strong one does")
	var w := WindVfx.new()
	root.add_child(w)
	for i in 100:
		w.blow(0.05, Vector3.ZERO, Vector3(0, -1.6, 0), Vector3.UP, Vector3(10, 0, 0), 1.0, Color.WHITE)
	var before := w._run
	w.shift_origin(Vector3(5000, 0, 0))
	w.blow(0.0, Vector3(5000, 0, 0), null, Vector3.UP, Vector3(10, 0, 0), 1.0, Color.WHITE)
	ok(w._run.is_equal_approx(before), "grains do not jump when the origin moves")
	w.blow(0.05, Vector3(5000, 0, 0), null, Vector3.UP, Vector3.ZERO, 0.0, Color.WHITE)
	for i in 200:
		w.blow(0.05, Vector3(5000, 0, 0), null, Vector3.UP, Vector3.ZERO, 0.0, Color.WHITE)
	ok(not w.visible, "and are gone when the wind drops")

	# In a storm. Nothing of it may hang on the graphics settings, because it hides people.
	for i in 100:
		w.blow(0.05, Vector3.ZERO, Vector3(0, -1.6, 0), Vector3.UP, Vector3(10, 0, 0), 0.1, Color.WHITE)
	ok(w.visible and not w._fronts.visible, "a windy day has no gust fronts")
	for i in 100:
		w.blow(0.05, Vector3.ZERO, Vector3(0, -1.6, 0), Vector3.UP, Vector3(30, 0, 0), 1.0, Color.WHITE, 1.0, Vector3(0.1, 0.1, 0.1), Vector3(-0.2, 1.0, 0.0).normalized())
	ok(w._fronts.visible, "a storm has")
	ok(w.find_children("*", "GeometryInstance3D", true, false).size() == 3, "all of it is three things to draw")
	for m in w.materials():
		ok(m.get_shader_parameter("sparks") == 1.0 and m.get_shader_parameter("lit") == Vector3(0.1, 0.1, 0.1), "metal dust glints, in the light of the storm")
		ok((m.get_shader_parameter("slope") as Vector2).is_finite() and m.get_shader_parameter("slope") != Vector2.ZERO, "and it follows a slope")
	w.blow(0.05, Vector3.ZERO, Vector3(0, -1.6, 0), Vector3.UP, Vector3(30, 0, 0), 1.0, Color.WHITE)
	for m in w.materials():
		ok(m.get_shader_parameter("slope") == Vector2.ZERO, "without word of the ground it takes it as level")
	w.free()


func _count(fx: VfxRoot) -> int:
	return fx.find_children("*", "", true, false).size()


## Everything that once went wrong in the running game, and what might.
func _breaking() -> void:
	var s := Stage.new()
	root.add_child(s)
	var fx := s.fx
	var clean := _count(fx)
	# The game makes a ship's model before the effects hear of the ship.
	var tern := ShipModel.create("tern")
	s.add_child(tern)
	s.entities.ships[1] = tern
	fx.fit(1, tern)
	s.game.spawned.emit(1, {"kind": {"type": "Ship"}})
	var v := fx.ships[1]
	ok(v.model() == tern and not v.used_fallback, "flames come from the ship's own engines, whoever hears of it first")

	s.world.surroundings = {"planet": 2, "planet_center": Vector3(0, -200000, 0), "air_density": 0.9, "wind": Vector3(NAN, 0, 0),
		"dust": 0.0, "altitude": 10.0, "scale_height": 8000.0, "air_thickness": 1.0, "sun_direction": Vector3.DOWN}
	var hover := report(Vector3.ZERO, {"air_density": 0.9, "height": 6.0, "speed": 0.0}, Vector3.ZERO, {"lift": 0.8, "gear": 1.0})
	tern.apply_visible({"lift": 1.0}, 0.0)
	s.game.state_changed.emit(1, hover)
	fx._process(0.05)
	ok(v.dust.visible and v.dust_amount > 0.3, "a hovering ship raises dust")
	v.setup(tern)
	ok(not v.dust.visible and not v.dust_sheet.visible and v.dust_amount == 0.0, "fitted again, it starts without the old cloud")
	fx._process(0.05)
	ok(v.anchor.global_position.is_equal_approx(Vector3(0, -6, 0)), "and the new one lies on the ground")

	# Numbers that are not numbers: the server sends them as null.
	var bad := report(Vector3(0, 0, -70), {"air_density": NAN, "height": null, "speed": INF}, Vector3.ZERO, {"throttle": NAN, "lift": null, "skin_temp": NAN})
	bad["vel"]["linear"] = [null, null, null]
	bad["pose"]["rot"] = [0.0, 0.0, 0.0, 0.0]
	s.game.state_changed.emit(1, bad)
	for i in 3:
		fx._process(0.05)
	s.game.state_changed.emit(1, hover)
	fx._process(0.05)
	for value: float in [v.throttle, v.lift, v.air, v.dust_amount, v._temp, v._streak, v._head.x]:
		ok(is_finite(value), "no bad number stays behind")
	fx.steps.step(Vector3.ZERO, Color.WHITE, 1.0, Vector3.ZERO)
	fx.steps.step(Vector3.ZERO, Color.WHITE, 1.0, Vector3(NAN, 0, 0))
	fx.steps.step(Vector3(NAN, 0, 0))
	ok(fx.steps._puffs.all(func(p: GPUParticles3D) -> bool: return p.global_transform.is_finite()), "a step with no up lands somewhere")
	fx.bursts.sparks(Vector3.ZERO, Vector3(NAN, 0, 0), 1.0, Vector3.ZERO)
	fx.bursts.dust(Vector3(INF, 0, 0), Vector3.UP, 1.0, 1.0, Color.WHITE)
	ok(fx.bursts._left.keys().all(func(p: GPUParticles3D) -> bool: return not p.visible), "no burst without a place or a way")

	# Nothing burning costs nothing, and waking up does not bring old air along.
	s.game.state_changed.emit(1, report(Vector3.ZERO, {"height": 6.0, "speed": 0.0, "air_density": 0.9}))
	for i in 100:
		fx._process(0.1)
	ok(v.resting and v.is_idle(), "a parked ship rests")
	s.game.state_changed.emit(1, report(Vector3.ZERO, {"height": 9e5, "speed": 0.0, "air_density": 0.0}, Vector3.ZERO, {"throttle": 1.0}))
	fx._process(0.05)
	ok(not v.resting and v.throttle > 0.0 and v.throttle < 0.5 and v.air < 0.01, "and lights its engines smoothly, in the air round it now")

	var near := fx.haze_between(Vector3.ZERO, Vector3(50, 0, 0))
	var far := fx.haze_between(Vector3.ZERO, Vector3(3000, 0, 0))
	s.world.surroundings.dust = 0.8
	var storm := fx.haze_between(Vector3.ZERO, Vector3(1000, 0, 0))
	ok(near * 50.0 < 0.01 and far * 3000.0 > 0.2 and storm * 1000.0 > 1.0, "haze hides far effects, and a storm nearly all")
	s.world.surroundings.dust = 1.0
	for kind in World.STORMS.size():
		s.world.surroundings.storm_kind = kind
		ok(fx.haze_between(Vector3.ZERO, Vector3(1000, 0, 0)) * 1000.0 > 3.0, "in the middle of every kind nothing shows a kilometre off: %d" % kind)
	s.world.surroundings.dust = 0.8
	ok(fx._daylight(Vector3.UP) < 0.05 and fx._daylight(Vector3.DOWN) == 1.0, "dust in the airstream does not glow at night")

	var m := fx._moves[1]
	s.game.state_changed.emit(1, report(Vector3(0, 0, -20)))
	m.at = fx._now() - VfxRoot.REPORT
	var there := report(Vector3(0, 0, 1))
	there["pose"]["pos"] = [5000.0, 0.0, 0.0]
	s.game.state_changed.emit(1, there)
	ok(m.knocked == 0.0, "being put down somewhere else is not a knock")
	var knocks := 0
	for i in 30: # one second of being thrown about
		m.at = fx._now() - VfxRoot.REPORT
		var was := m.knocked
		s.game.state_changed.emit(1, report(Vector3(0, 0, -20.0 if i % 2 == 0 else 2.0)))
		knocks += int(m.knocked != was)
	ok(knocks >= 1 and knocks <= 3, "a ship that grinds along a wall does not restart its sparks each time")

	s.game.at.origin = Vector3(10, 0, 0)
	fx.bursts.forget()
	fx.bursts.air(Vector3(12, 0, 0), Vector3.RIGHT, 1.0, fx._place_of.bind(1))
	var puff: GPUParticles3D = fx.bursts._riding.keys()[0]
	s.game.at.origin = Vector3(40, 0, 0)
	fx.bursts._process(0.05)
	ok(puff.global_position.is_equal_approx(Vector3(42, 0, 0)), "air from a door goes along with a ship under way")
	s.game.at.origin = Vector3(-960, 0, 0)
	fx.bursts.shift_origin(Vector3(-1000, 0, 0))
	fx.bursts._process(0.05)
	ok(puff.global_position.is_equal_approx(Vector3(-958, 0, 0)), "also when the origin moves")

	fx._tell_all(1, Transform3D(), PackedVector3Array([Vector3.ZERO]), PackedVector3Array([Vector3.ONE]))
	ok((v.dust.material_override as ShaderMaterial).render_priority < 0, "from a seat, dust is behind the canopy")
	fx._tell_all(0, Transform3D(), PackedVector3Array(), PackedVector3Array())
	ok((v.dust.material_override as ShaderMaterial).render_priority > 0, "from outside, it is in front of the windows")

	for i in 60:
		s.game.spawned.emit(100 + i, {"kind": {"type": "Ship"}})
		s.game.state_changed.emit(100 + i, hover)
	for q in 4:
		fx.set_quality(q)
		fx._process(0.05)
	fx.steps.breathe(0.1, true, 0.5, 1.0)
	var pad := Place.new()
	pad.data = {"colliders": []}
	fx._floors_of(pad)
	pad.free()
	s.game.disconnected.emit("")
	ok(fx.ships.is_empty() and fx._leaving.is_empty() and fx._floors.is_empty() and not fx.steps._fog.visible, "leaving takes everything along")
	s.free()
	var again := Stage.new()
	root.add_child(again)
	ok(_count(again.fx) == clean, "a new game starts with the same nodes")
	again.free()


## The first landing must not be the first time that its dust is drawn.
func _first_use() -> void:
	var s := Stage.new()
	var eye := Camera3D.new()
	s.add_child(eye)
	root.add_child(s)
	eye.make_current()
	VfxFirstUse._done = false
	s.game.connected.emit(1)
	var shown: Array[Node] = eye.get_children()
	ok(shown.size() == 1, "everything is drawn once behind the curtain")
	await process_frame
	await process_frame
	var v: ShipVfx = shown[0]._ship
	for n: Node3D in [v.plumes, v.shimmer, v.entry_skin, v.entry_plasma, v.sparks, v.streaks, v.dust, v.dust_sheet, v.main_light, v.lift_light]:
		ok(n.visible, "all of it")
	for i in VfxFirstUse.FRAMES + 2:
		await process_frame
	ok(eye.get_child_count() == 0, "and goes away")
	s.game.connected.emit(1)
	ok(eye.get_child_count() == 0, "a second game does without")
	s.free()

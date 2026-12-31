extends SceneTree
## godot --headless --path client -s res://vfx/tests/run.gd

const ShipVfxS := preload("res://vfx/ship_vfx.gd")
const PlaceS := preload("res://vfx/place_vfx.gd")
const FootS := preload("res://vfx/foot_vfx.gd")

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
		ok(v.panel_heat > 0.95, tag + ": panels heat")
		if named:
			ok(v.panels[0].material_overlay != null and v.panels[5].material_overlay == null, "at most four panel overlays")
		spin(v, {}, 20.0)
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
	for t in 40:
		var b: float = FootS.breath_level(t * 0.3, 0.5, 1.0)
		ok(b >= 0.0 and b <= 1.0, "breath range")
	print("vfx: %d checks, %d failed" % [_checks, _bad])
	quit(1 if _bad else 0)


class Skies:
	extends Node
	signal spawned(id: int, info: Dictionary)
	signal despawned(id: int)
	signal state_changed(id: int, state: Dictionary)
	signal disconnected(why: String)
	func transform_of(_id: int) -> Transform3D: return Transform3D.IDENTITY


## Choosing Low must never let anyone see better through dust. lab/cover.gd checks the same by drawing it.
func _quality() -> void:
	for thick: float in [0.10, 0.25, 0.42]:
		var cover := []
		for q in 4:
			# What a cloud blocks goes by billows x area x log of what each lets through.
			cover.append(-log(1.0 - ShipVfxS.billow_density(thick, q)) * ShipVfxS.BILLOWS[q] * pow(ShipVfxS.BILLOW_SIZE[q], 2.0))
		for q in 4:
			ok(absf(cover[q] / cover[2] - 1.0) < 0.02, "dust blocks the same at quality %d" % q)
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
	lit = v.engines.filter(func(e: Dictionary) -> bool: return e.power > 0.0)
	ok(lit.size() == 4 and lit.all(func(e: Dictionary) -> bool: return e.dir.y < -0.999), "four lift engines burn downwards")
	tern.free()

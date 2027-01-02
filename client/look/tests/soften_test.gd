extends SceneTree
## godot --headless --path client -s res://look/tests/soften_test.gd
## "Soften bright flashes": samples each light or effect that flashes, over two seconds at sixty a second, and
## counts how often its brightness jumps. With the setting off, each is as it was. Quits with 1 on failure.

const DT := 1.0 / 60.0
const FRAMES := 120

## Writes down each sprite or beam: with no screen Godot keeps none of it.
class Spy:
	extends CombatSparks.Batch
	var all: Array[Array] = [] # [began, lasts, colour]
	var now := 0.0
	func add(_at: Vector3, _vel: Vector3, life: float, _width: float, _along: Vector3, colour: Color) -> void:
		all.append([now, life, colour])
	func step(dt: float) -> void:
		now += dt


class Errors:
	extends Logger
	var seen: Array[String] = []
	func _log_error(_f: String, file: String, line: int, code: String, why: String, _n: bool, type: int, _t: Array[ScriptBacktrace]) -> void:
		if type == ERROR_TYPE_SCRIPT:
			seen.append("%s:%d %s %s" % [file, line, code, why])


var bad := 0
var checks := 0
var stage := Node3D.new()


func ok(good: bool, what: String) -> void:
	checks += 1
	if not good:
		bad += 1
		printerr("FAIL: ", what)


func _initialize() -> void:
	_run.call_deferred()
	create_timer(90.0).timeout.connect(func() -> void:
		printerr("FAIL: the test did not finish")
		quit(1))


func soften(on: bool) -> void:
	UiSettings.shared().set_value("flashes", on)


## How often the brightness goes up by a tenth of `full` or more.
static func rises(samples: PackedFloat32Array, full: float) -> int:
	var n := 0
	var low := 0.0
	var high := 0.0
	var up := false
	for v in samples:
		if up:
			high = maxf(high, v)
			if v < high - full * 0.1:
				up = false
				low = v
		else:
			low = minf(low, v)
			if v > low + full * 0.1:
				up = true
				high = v
				n += 1
	return n


## The most it changes from one frame to the next.
static func step_of(samples: PackedFloat32Array) -> float:
	var most := 0.0
	var was := 0.0
	for v in samples:
		most = maxf(most, absf(v - was))
		was = v
	return most


## With the setting on: never more than three a second, dim, and no sudden step. `full` is how bright it is with it off.
func calm(what: String, samples: PackedFloat32Array, full: float, seen := true) -> void:
	var most := 0.0
	for v in samples:
		most = maxf(most, v)
	ok(rises(samples, full) <= 6, "%s: %d rises in two seconds" % [what, rises(samples, full)])
	ok(most <= full * 0.45, "%s: %.2f is not much dimmer than %.2f" % [what, most, full])
	ok(step_of(samples) <= full * 0.1, "%s: jumps %.3f of %.2f" % [what, step_of(samples), full])
	if seen:
		ok(most >= full * 0.1, "%s: still seen, %.3f of %.2f" % [what, most, full])


func _run() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	UiSettings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	root.add_child(stage)
	var camera := Camera3D.new()
	stage.add_child(camera)
	camera.make_current()
	camera.position = Vector3(0, 0, 10)
	_glow()
	_guns()
	_sparks()
	_welding()
	_fires()
	_scars()
	_ship_lamps()
	_lightning()
	UiSettings.shared().reset()
	stage.free()
	await process_frame
	ok(errors.seen.is_empty(), "script errors: %s" % [errors.seen])
	print("soften: %d checks, %d failed" % [checks, bad])
	quit(1 if bad else 0)


## The one envelope, which the red of being hit uses too, fed as often as anything fires.
func _glow() -> void:
	for every: float in [0.03, 0.1, 0.35, 0.37, 0.5, 1.0]:
		var g := Soften.Glow.new()
		var s := PackedFloat32Array()
		var next := 0.0
		for i in FRAMES:
			if i * DT >= next:
				g.feed()
				next += every
			s.append(g.step(DT))
		ok(rises(s, 1.0) <= 6, "fed every %.2f s: %d rises" % [every, rises(s, 1.0)])
		ok(step_of(s) <= DT / Soften.RISE + 0.001, "and swells")


func _lights(under: Node) -> float:
	var sum := 0.0
	for l: Node in under.find_children("*", "OmniLight3D", true, false):
		sum += (l as OmniLight3D).light_energy
	return sum


func _fx() -> Node3D:
	var fx: Node3D = load("res://fight/fight_fx.gd").new(stage, null)
	stage.add_child(fx)
	fx.set_process(false)
	return fx


## A gun firing ten times a second: its light, the fire at the muzzle and a beam.
func _guns() -> void:
	for on: bool in [false, true]:
		soften(on)
		var fx := _fx()
		var muzzle := Node3D.new()
		fx.add_child(muzzle)
		var light := PackedFloat32Array()
		var fire := PackedFloat32Array()
		for i in FRAMES:
			if i % 6 == 0:
				fx._flash(fx, Vector3(0, 0, -1), Color("ffd9a0"), 2.2, 0.05)
				fx._fire(muzzle, Color("ffd9a0"), 1.0)
			fx._process(DT)
			light.append(_lights(fx))
			var bright := 0.0
			for m: Node in muzzle.get_children():
				if not m.is_queued_for_deletion():
					bright += (m.material_override as StandardMaterial3D).albedo_color.r
			fire.append(bright)
			for n: Node in fx.find_children("*", "Node3D", true, false):
				if n.is_queued_for_deletion():
					n.free()
		if on:
			calm("muzzle light", light, 2.2)
			calm("muzzle fire", fire, 5.0)
		else:
			ok(is_equal_approx(light[0], 2.2 * (0.05 - DT) / 0.05), "off: the flash is as it was: %f" % light[0])
			ok(rises(light, 2.2) >= 15, "off: every shot flashes")
			ok(is_equal_approx(fire[0], 5.0), "off: and the fire")
		fx.free()
	for on: bool in [false, true]:
		soften(on)
		var fx := _fx()
		fx._beam(fx, Vector3.ZERO, Vector3(0, 0, -9), Color("8fe8ff"))
		var line: MeshInstance3D = fx.get_child(0)
		var c := (line.material_override as StandardMaterial3D).albedo_color
		if on:
			ok(c.b < 0.01, "a softened beam starts from nothing")
			for i in 12:
				fx._swell(DT)
			c = (line.material_override as StandardMaterial3D).albedo_color
			ok(c.b > 0.3 and c.b < 3.0 * 0.45, "and swells, dim: %f" % c.b)
		else:
			ok(c == Color("8fe8ff") * 3.0, "off: a beam is as it was")
		# A blast.
		fx._flash(fx, Vector3(5, 0, 0), Color.WHITE, 40.0, 0.3, 40.0)
		var s := PackedFloat32Array()
		for i in FRAMES:
			fx._process(DT)
			s.append(_lights(fx))
		if on:
			calm("flash grenade", s, 40.0)
		else:
			ok(is_equal_approx(s[0], 40.0 * (0.3 - DT) / 0.3), "off: a blast is as it was")
		fx.free()


## Sprites and beams of a ship fight, added up as their shaders draw them.
func _sparks() -> void:
	for on: bool in [false, true]:
		soften(on)
		var sparks := CombatSparks.new()
		stage.add_child(sparks)
		sparks.set_process(false)
		var flashes := _spy(sparks, "_flash")
		var dashes := _spy(sparks, "_dash")
		var s := PackedFloat32Array()
		for i in FRAMES:
			if i % 2 == 0:
				sparks.flash(Vector3.ZERO, Vector3.ZERO, 0.06, 0.2, CombatSparks.WHITE)
			sparks._process(DT)
			s.append(_shine(flashes, on))
		if on:
			calm("welding and muzzle sprites", s, CombatSparks.WHITE.r)
			ok(flashes.paint.get_shader_parameter("soft") == 1.0 and dashes.paint.get_shader_parameter("soft") == 1.0, "the shaders are told")
		else:
			ok(flashes.all.size() == 60 and flashes.all[0][2] == CombatSparks.WHITE, "off: every flash, as bright as it was")
			ok(is_equal_approx(flashes.all[0][1], 0.06), "off: and as short")
			ok(flashes.paint.get_shader_parameter("soft") == 0.0, "off: the shader does as before")
		sparks.clear()
		flashes.all.clear()
		# The two flashes of a ship blowing up, and another ship's somewhere else.
		sparks.flash(Vector3.ZERO, Vector3.ZERO, 1.4, 60.0, CombatSparks.YELLOW)
		sparks.flash(Vector3.ZERO, Vector3.ZERO, 0.3, 140.0, CombatSparks.WHITE)
		sparks.flash(Vector3(500, 0, 0), Vector3.ZERO, 0.1, 2.0, CombatSparks.WHITE)
		ok(flashes.all.size() == 3, "nothing needed is left out")
		sparks.beam(Vector3.ZERO, Vector3(0, 0, -50), 0.1, Color(4.5, 1.6, 0.6))
		var c: Color = dashes.all[-1][2]
		ok(c.r < 1.5 if on else is_equal_approx(c.r, 4.5), "beams: %s" % c)
		sparks.free()


func _spy(sparks: CombatSparks, which: String) -> Spy:
	var real: CombatSparks.Batch = sparks.get(which)
	var spy := Spy.new()
	spy.multimesh = real.multimesh
	spy.paint = real.paint
	sparks.add_child(spy)
	sparks.set(which, spy)
	real.free()
	return spy


func _shine(b: Spy, on: bool) -> float:
	var sum := 0.0
	for f: Array in b.all:
		var age: float = (b.now - f[0]) / f[1]
		if age >= 0.0 and age < 1.0:
			sum += (f[2] as Color).r * (pow(sin(PI * age), 2.0) if on else pow(1.0 - age, 2.0))
	return sum


func _welding() -> void:
	for on: bool in [false, true]:
		soften(on)
		var weld := PlaceVfx.welding_sparks()
		stage.add_child(weld)
		var arc: PlaceVfx.ArcLight = weld.find_children("*", "OmniLight3D", true, false)[0]
		arc.set_process(false)
		arc._t = 3.0
		var s := PackedFloat32Array()
		var same := true
		for i in FRAMES:
			arc._process(DT)
			s.append(arc.light_energy)
			var t := arc._t
			var lit := sin(t * 1.3) + sin(t * 0.57 + 1.0) > -0.9
			same = same and is_equal_approx(arc.light_energy, (1.3 + 0.9 * sin(t * 71.0) * sin(t * 43.0)) if lit else 0.0)
		if on:
			calm("welding arc", s, 2.2)
		else:
			ok(same, "off: the arc flickers as it did")
			ok(arc.paint.albedo_color.is_equal_approx(Color(5, 5.4, 6)), "off: its tip is as bright")
		weld.free()


func _fires() -> void:
	for on: bool in [false, true]:
		soften(on)
		var fires := CombatFires.new()
		stage.add_child(fires)
		var rooms := [{"fire": 0.5, "at": Vector3.ZERO, "half": Vector3(2, 1.2, 2)}]
		var s := PackedFloat32Array()
		for i in FRAMES:
			fires.show_rooms(rooms, Transform3D(), i * DT)
			s.append(fires._lights[0].light_energy)
		var least := 99.0
		var most := 0.0
		for v in s:
			least = minf(least, v)
			most = maxf(most, v)
		var full := 0.7 + 2.6 * 0.5
		if on:
			ok(most - least < 0.001 and most > full * 0.8, "a fire's light holds steady")
			ok(fires._paint.get_shader_parameter("pace") < 0.5, "and its tongues move slowly")
		else:
			ok(least >= full * 0.72 - 0.001 and most <= full * 1.28 + 0.001 and most - least > full * 0.1, "off: it wavers as it did")
			ok(fires._paint.get_shader_parameter("pace") == 1.0, "off: at the same pace")
		fires.free()


## A mark on a hull that is hit again and again.
## One strike of lightning, as the world tells of it: three strokes, one after the other.
func _lightning() -> void:
	for on: bool in [false, true]:
		soften(on)
		var s := PackedFloat32Array()
		var same := true
		for i in FRAMES:
			var age := i * DT
			var light := 0.0
			for stroke: Vector2 in [Vector2(0, 1), Vector2(0.1, 0.7), Vector2(0.25, 0.6)]:
				if age >= stroke.x:
					light += stroke.y * exp(-(age - stroke.x) / 0.055)
			var now := World.strike_light({"age": age, "power": 1.0, "light": minf(light, 1.0)}) if age < 0.8 else 0.0
			s.append(now)
			same = same and (age >= 0.8 or is_equal_approx(now, minf(light, 1.0)))
		if on:
			calm("lightning", s, 1.0)
			ok(rises(s, 1.0) <= 1, "and its strokes are one")
		else:
			ok(same, "off: lightning is as it was")


func _scars() -> void:
	for on: bool in [false, true]:
		soften(on)
		var scars := CombatScars.new()
		stage.add_child(scars)
		scars.set_process(false)
		var decal := Decal.new()
		decal.emission_energy = 0.0
		scars.add_child(decal)
		scars.marks.assign([{"decal": decal, "at": Vector3.ZERO, "size": 1.0, "hot": 0.0}])
		var s := PackedFloat32Array()
		for i in FRAMES:
			if i % 6 == 0:
				scars.marks[0]["hot"] = 1.0
			scars._process(DT)
			s.append(decal.emission_energy)
		if on:
			calm("scorch on a hull", s, 6.0)
		else:
			var hot := 1.0 - DT / CombatScars.COOLS
			ok(is_equal_approx(s[0], 6.0 * hot * hot), "off: it glows as it did")
		scars.free()


## A ship's blinking lamps come on less than once a second either way; softened they are dim.
func _ship_lamps() -> void:
	var levels := {}
	for on: bool in [false, true]:
		soften(on)
		var tern := ShipModel.create("tern")
		stage.add_child(tern)
		tern.set_lights(ShipModel.BLINKING, true)
		var sum := 0.0
		for i in tern._lamps.size():
			if tern.data.lamps[i].group == ShipModel.BLINKING:
				sum += tern._lamps[i].light_energy
		levels[on] = sum
		tern.free()
	ok(levels[false] > 0.0 and is_equal_approx(levels[true], levels[false] * Soften.DIM), "blinking lamps: %s" % levels)
	ok(ShipModel.BLINK_ON + ShipModel.BLINK_OFF > 0.34, "and they blink slowly")

class_name RoverModel
extends Node3D
## A ground vehicle on screen: wheels that roll, steer and follow the ground, lamps, its dash screen, sound and the
## dust behind it. `Game` moves the node itself; everything else is worked out here from `Game.rover_look`.

const FOLDER := "res://assets/vehicles"
## Where each level of detail takes over from the one before, metres.
const LEVELS := [0.0, 22.0, 70.0]
const GONE := 1500.0
## Further off than this nobody sees what its wheels do.
const ALIVE := 120.0
## A steering wheel turns this much further than the road wheels. Handlebars turn with the skis.
const GEARING := 2.2
## The middle of a palm lies this far outside the rim, metres, or over a handlebar, which is thicker.
const GRIP := 0.02
const GRIP_BAR := 0.032
const DUST_FROM := 2.5 ## m/s
const SCREEN := Vector2i(256, 160)

static var _shapes: Dictionary[String, Dictionary] = {}

var id := -1
var model := ""
var shape := {}
## What `Game.rover_look` last said. For the tests too.
var look := {}
## Whether the player sits in it. Set by whoever knows.
var own := false
## Who is at the wheel, or null. Their hands are kept on it.
var driver: PersonRig = null:
	set(to):
		if is_instance_valid(driver) and driver != to:
			driver.set_hands(null, null)
		driver = to

var _levels: Array[Dictionary] = [] # for each: "wheels", "arms", "steering", each with its pose at rest
var _roll := 0.0
var _heads: Array[SpotLight3D] = []
var _bar: SpotLight3D
var _glow := {} # "head", "bar" and "tail": the materials that light up
var _sound: RoverSound
var _dust: GPUParticles3D
var _view: SubViewport
var _speed: Label
var _charge: Label
var _level: ColorRect
var _belt: BaseMaterial3D ## of a snow bike
var _drawn := 1.0 # seconds since the screen was


## What the model's builder wrote about it.
static func shape_of(name: String) -> Dictionary:
	if not _shapes.has(name):
		var read: Variant = JSON.parse_string(FileAccess.get_file_as_string("%s/%s/%s.json" % [FOLDER, name, name]))
		_shapes[name] = read if read is Dictionary else {}
	return _shapes[name]


static func create(name: String, number := -1) -> RoverModel:
	var r := RoverModel.new()
	r.id = number
	r.model = name
	r.shape = shape_of(name)
	r._build()
	return r


static func vec(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


## Where each crate on its bed stands, in its own axes.
func beds() -> Array:
	return shape["crates"].map(func(c: Dictionary) -> Vector3: return vec(c["pos"]))


## Where somebody in this seat has their hips, in its own axes.
func seat(called: String) -> Dictionary:
	for s: Dictionary in shape["seats"]:
		if s["name"] == called:
			return s
	return {}


## How high that seat is over the floor the feet are on.
func seat_height(called: String) -> float:
	var s := seat(called)
	return s["pos"][1] - s["floor"] if s else 0.0


## How far what somebody sits astride reaches to each side at their knees, or 0 in a seat.
func seat_astride(called: String) -> float:
	return seat(called).get("knees", 0.0)


func _build() -> void:
	for i in LEVELS.size():
		var root := (load("%s/%s/%s_lod%d.glb" % [FOLDER, model, model, i]) as PackedScene).instantiate() as Node3D
		add_child(root)
		for m: GeometryInstance3D in root.find_children("*", "GeometryInstance3D", true, false):
			m.visibility_range_begin = LEVELS[i]
			m.visibility_range_end = LEVELS[i + 1] if i + 1 < LEVELS.size() else GONE
		var parts := {"wheels": [], "arms": []}
		for w: Dictionary in shape["wheels"]:
			parts["wheels"].append(_part(root, w["name"]))
		for a: Dictionary in shape["suspension"]["arms"]:
			parts["arms"].append(_part(root, a["name"]))
		parts["steering"] = _part(root, shape["steering"]["node"])
		if shape.has("belt"):
			parts["belt"] = _part(root, shape["belt"]["node"])
			_scroll(parts["belt"][0] as MeshInstance3D)
		_levels.append(parts)
		for kind: String in ["head", "bar", "tail"]:
			_light_up(root.find_child("lamp_" + kind, true, false) as MeshInstance3D, kind)
		if i == 0:
			_build_screen(root.find_child("screen", true, false) as MeshInstance3D)
	for l: Dictionary in shape["lamps"]:
		if l["kind"] == "tail":
			continue
		var s := SpotLight3D.new()
		var way := vec(l["dir"])
		if l["kind"] == "head":
			way.y -= 0.06 # on to the ground ahead, not into people's eyes
		s.transform = Transform3D(Basis.looking_at(way.normalized()), vec(l["pos"]) + way * 0.06)
		s.spot_range = 45.0 if l["kind"] == "head" else 60.0
		s.spot_angle = 30.0 if l["kind"] == "head" else 48.0
		s.light_energy = 6.0
		s.light_color = Color(1.0, 0.95, 0.86)
		s.distance_fade_enabled = true
		s.distance_fade_begin = 150.0
		s.distance_fade_length = 60.0
		s.visible = false
		add_child(s)
		if l["kind"] == "head":
			_heads.append(s)
		else:
			_bar = s
	_sound = RoverSound.new()
	add_child(_sound)


## The belt does not turn: its picture runs along it.
func _scroll(belt: MeshInstance3D) -> void:
	if belt == null:
		return
	for i in belt.mesh.get_surface_count():
		if _belt == null:
			_belt = belt.mesh.surface_get_material(i).duplicate() as BaseMaterial3D
		belt.set_surface_override_material(i, _belt)


static func _part(root: Node, called: String) -> Array:
	var n := root.find_child(called, true, false) as Node3D
	return [n, n.transform if n else Transform3D()]


func _light_up(lamp: MeshInstance3D, kind: String) -> void:
	if lamp == null:
		return
	for i in lamp.mesh.get_surface_count():
		if not _glow.has(kind):
			var m := lamp.mesh.surface_get_material(i).duplicate() as BaseMaterial3D
			m.emission_enabled = true
			m.emission = Color(0.9, 0.06, 0.03) if kind == "tail" else Color(1.0, 0.95, 0.86)
			m.emission_energy_multiplier = 0.0
			_glow[kind] = m
		lamp.set_surface_override_material(i, _glow[kind])


func _build_screen(on: MeshInstance3D) -> void:
	if on == null:
		return
	_view = SubViewport.new()
	_view.size = SCREEN
	_view.disable_3d = true
	_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_view)
	var back := ColorRect.new()
	back.color = Color("0d1416")
	back.size = SCREEN
	_view.add_child(back)
	# The rim of the steering wheel hides the lowest third from the driver.
	_speed = _words(Vector2(0, 44), 60)
	_charge = _words(Vector2(0, 20), 24)
	var frame := ColorRect.new()
	frame.color = Color("2b3a3e")
	frame.position = Vector2(28, 8)
	frame.size = Vector2(200, 14)
	_view.add_child(frame)
	_level = ColorRect.new()
	_level.position = frame.position
	_level.size = frame.size
	_view.add_child(_level)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color.BLACK
	m.emission_enabled = true
	m.emission_texture = _view.get_texture()
	m.emission_energy_multiplier = 1.2
	m.roughness = 0.35
	on.material_override = m


func _words(at: Vector2, points: int) -> Label:
	var l := Label.new()
	l.position = at
	l.size = Vector2(SCREEN.x, points * 1.3)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", points)
	l.add_theme_color_override("font_color", Color("e8eef0"))
	_view.add_child(l)
	return l


func _process(dt: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if id < 0 or cam == null or not own and cam.global_position.distance_to(global_position) > ALIVE:
		_sound.run(dt, 0.0, 0.0, own)
		return
	look = Game.rover_look(id)
	if look.is_empty():
		return
	show_look(dt)
	var on := 0
	for w: float in look["wheels"]:
		on += int(w > -shape["suspension"]["down"] + 0.005)
	_sound.run(dt, look["speed"], on / 4.0, own)
	_sound.knock(look.get("knock", 0.0))
	_raise_dust(on)


## Puts every part where `look` says.
func show_look(dt: float) -> void:
	var s: Dictionary = shape["suspension"]
	_roll = wrapf(_roll - look["speed"] * dt / shape["wheels"][0]["radius"], -PI, PI)
	if _belt:
		_belt.uv1_offset.y = fposmod(_belt.uv1_offset.y + look["speed"] * dt * shape["belt"]["v_per_metre"], 1.0)
	# A belt is one piece, and goes up and down as a whole.
	var both: float = (look["wheels"][2] + look["wheels"][3]) / 2.0
	for level in _levels:
		if level.has("belt") and level["belt"][0]:
			var belt: Array = level["belt"]
			belt[0].transform = belt[1].translated(Vector3.UP * both)
		for i in 4:
			var high: float = both if _belt and i > 1 else look["wheels"][i]
			var w: Dictionary = shape["wheels"][i]
			var a: Dictionary = s["arms"][i]
			var turn: float = a["turn_up"] * high / s["up"] if high > 0.0 else a["turn_down"] * -high / s["down"]
			var swing := Basis(Vector3.BACK, turn)
			var arm: Array = level["arms"][i]
			if arm[0]:
				arm[0].transform = Transform3D(swing * arm[1].basis, arm[1].origin)
			var wheel: Array = level["wheels"][i]
			if wheel[0]:
				var pivot := vec(a["pivot"])
				var hub := pivot + swing * (vec(w["hub"]) - pivot)
				var to := Basis(Vector3.UP, look["steer"] if w["steers"] else 0.0) * Basis(Vector3.RIGHT, _roll if w.get("rolls", true) else 0.0)
				wheel[0].transform = Transform3D(to * wheel[1].basis, wheel[1].origin + hub - vec(w["hub"]))
		var wheel: Array = level["steering"]
		if wheel[0]:
			wheel[0].transform = wheel[1] * Transform3D(Basis(vec(shape["steering"]["local_axis"]), look["steer"] * _gearing()))
	_light(int(look["lamps"]))
	_hold()
	_drawn += dt
	if _view and own and _drawn > 0.1:
		_drawn = 0.0
		_speed.text = "%d" % roundi(absf(look["speed"]) * 3.6)
		_charge.text = "km/h    %d%%" % roundi(look["charge"])
		_level.size.x = 200.0 * look["charge"] / 100.0
		_level.color = Color("d9503f") if look["charge"] < 15.0 else Color("8fb8a4")
		_view.render_target_update_mode = SubViewport.UPDATE_ONCE


func _light(lamps: int) -> void:
	for h in _heads:
		h.visible = lamps > 0
		h.shadow_enabled = own and h == _heads[0]
	if _bar:
		_bar.visible = lamps > 1
	for kind: String in _glow:
		_glow[kind].emission_energy_multiplier = 3.0 if lamps > (1 if kind == "bar" else 0) else 0.0


func _bars() -> bool:
	return shape["steering"].get("kind", "wheel") == "bars"


func _gearing() -> float:
	return 1.0 if _bars() else GEARING


## The driver's hands on the rim or the bars, turning with them.
func _hold() -> void:
	if not is_instance_valid(driver):
		return
	var hands := [hand(0), hand(1)]
	driver.set_hands(hands[0], hands[1])


## Where the left (0) or right (1) palm is, from the floor under the driver, as `PersonRig.set_hands` wants it.
func hand(side: int) -> Transform3D:
	var wheel: Dictionary = shape["steering"]
	var axis := vec(wheel["axis"]).normalized()
	var middle := vec(wheel["pos"])
	var turn := Basis(axis, look.get("steer", 0.0) * _gearing())
	var s := seat("seat_driver")
	var floor_under := Vector3(s["pos"][0], s["floor"], s["pos"][2])
	if _bars():
		# The palms lie on top of the grips, and the fingers go round them from above.
		var along := (turn * (vec(shape["hands"][1]) - vec(shape["hands"][0]))).normalized()
		var to := Basis(along, 0.2) * Basis(along, along.cross(Vector3.UP).cross(along).normalized(), along.cross(Vector3.UP).normalized())
		return Transform3D(to, middle + turn * (vec(shape["hands"][side]) - middle) + to.y * GRIP_BAR - floor_under)
	var out := vec(shape["hands"][side]) - middle
	out -= axis * out.dot(axis)
	var at := middle + turn * (out + out.normalized() * GRIP)
	# The fingers go forward round the rim, and the palm faces the middle of the wheel.
	var back := axis
	var up := (turn * out).normalized()
	return Transform3D(Basis(up.cross(back), up, back), at - floor_under)


func _raise_dust(wheels_down: int) -> void:
	var root := VfxRoot.current
	var fast := absf(look["speed"])
	# No dust lies in a ship's hold.
	var on: bool = root != null and wheels_down > 0 and fast > DUST_FROM and Game.ship_of(id) < 0
	if on and _dust == null:
		_dust = _make_dust(root.ground_colour())
		add_child(_dust)
	if _dust:
		_dust.emitting = on
		if on:
			var planet: int = root._world().get("planet", 2)
			_dust.amount_ratio = clampf(fast / 14.0, 0.15, 1.0) * VfxRoot.LOOSE.get(planet, 1.0)


func _make_dust(colour: Color) -> GPUParticles3D:
	var m := PlaceVfx._process(Vector3(0, 0.5, 1).normalized(), 30.0, 0.4, 1.5)
	m.gravity = Vector3.ZERO
	m.damping_min = 0.5
	m.damping_max = 1.0
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = Vector3(0.75, 0.05, 0.15)
	m.scale_min = 0.5
	m.scale_max = 1.2
	m.scale_curve = PlaceVfx._grow(0.3)
	var p := VfxKit.particles(48, 1.6, m, PlaceVfx._puff(colour, 0.16, 0.35, 0.08), VfxKit.quad(), AABB(Vector3(-20, -4, -20), Vector3(40, 10, 40)))
	p.local_coords = false
	p.position = Vector3(0, 0.15, 1.3)
	p.emitting = false
	return p

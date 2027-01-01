class_name StoryProps
extends RefCounted
## The things that stand about in story scenes, built in code. `make` gives one by its name in
## data/stories/stage: origin at the bottom middle, front to -Z, metres. Meshes and materials are shared.

const Kit := preload("prop_kit.gd")
const NEAR := 60.0
const FAR := 300.0
const SPACE := 6000.0
## The turn that stands a flat sheet up to face -Z, its top upwards.
const FRONT := Vector3(90, 180, 0)
const WARM := Color(1.0, 0.72, 0.42)

## name: [look in GearLook, colour, texture repeats per metre, wear, dirt]
const LOOKS := {
	"green": ["patch_green", "566352", 2.2, 0.6, 0.12],
	"grey": ["patch_green", "7e817e", 2.2, 0.6, 0.12],
	"dark": ["patch_green", "33373a", 2.2, 0.6, 0.12],
	"cream": ["patch_cream", "bfb59f", 2.2, 0.6, 0.12],
	"orange": ["patch_orange", "96573a", 2.2, 0.6, 0.12],
	"yellow": ["harrow_yellow", "a08244", 2.2, 0.6, 0.1],
	"blue": ["patch_green", "35587a", 2.2, 0.6, 0.08],
	"red": ["patch_orange", "7c3529", 3.0, 0.6, 0.06],
	"enamel": ["dray_green", "2f5a55", 6.0, 0.45, 0.02],
	"steel": ["milled", "8f8f8b", 4.0, 0.2, 0.1],
	"brass": ["brass", "a5733c", 6.0, 0.2, 0.05],
	"copper": ["copper", "a4552e", 7.0, 0.2, 0.05],
	"burnt": ["heat_tint", "9c8f88", 4.0, 0.2, 0.05],
	"black": ["bore", "0b0b0c", 5.0, 0.0, 0.05],
	"rubber": ["rubber", "1d1d1e", 12.0, 0.3, 0.15],
	"hose": ["rubber", "80492f", 12.0, 0.3, 0.15],
	"wood": ["plank", "7a5a3c", 1.3, 0.3, 0.08],
	"canvas": ["canvas_olive", "6a6a52", 5.0, 0.3, 0.06],
	"wool": ["canvas_grey", "7c3f30", 5.0, 0.2, 0.03],
	"linen": ["canvas_ivory", "bdb6a8", 5.0, 0.2, 0.02],
	"rope": ["cord", "7f7864", 16.0, 0.3, 0.08],
	"paper": ["paper", "d2cab4", 3.0, 0.0, 0.0],
	"kraft": ["kraft", "8f6a42", 5.0, 0.0, 0.0],
	"dial": ["ink_pale", "d9d3c2", 3.0, 0.0, 0.0],
	"ink": ["ink", "22211f", 3.0, 0.0, 0.0],
}
## Lit parts: colour and strength.
const LIT := {"bulb": ["ffcf94", 2.6], "amber": ["ff9a2e", 1.8], "ok": ["7fd08a", 1.1], "beacon": ["ffb05a", 6.0]}

static var _meshes := {}
static var _looks := {}
static var _smoke: Array[Material] = []


static func make(model: String) -> Node3D:
	var root := Node3D.new()
	root.name = model.to_pascal_case()
	match model:
		"bench":
			_show(root, model, _bench).rotation_degrees.y = 90.0  # built along Z, the way wood grain runs
		"buoy":
			_show(root, model, _buoy, SPACE)
			_light(root, Vector3(0, 2.82, 0), 14.0, 2.0).distance_fade_begin = 150.0
			root.add_child(_glint(Vector3(0, 2.82, 0)))
		"cable":
			_show(root, model, _cable)
		"door":
			_show(root, model, _door, FAR)
		"ice":
			_show(root, model, _ice)
		"kettle":
			_show(root, model, _kettle)
		"lamp":
			_show(root, model, _lamp)
			_light(root, Vector3(0, 0.17, 0), 5.0, 0.9)
		"locker":
			_show(root, model, _locker)
		"mug":
			_show(root, model, _mug, 25.0)
		"nozzle":
			_show(root, model, _nozzle)
		"panel":
			_show(root, model, _panel)
		"papers":
			_show(root, model, _papers).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		"prints":
			_show(root, model, _prints).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		"reel":
			_show(root, model, _reel)
		"smoke":
			root.add_child(_column())
		"stretcher":
			_show(root, model, _stretcher)
		"tank":
			_show(root, model, _tank)
		_:
			root.free()
			return null
	return root


static func _show(root: Node3D, model: String, build: Callable, far := NEAR) -> MeshInstance3D:
	if not _meshes.has(model):
		_meshes[model] = build.call()
	var it := MeshInstance3D.new()
	it.mesh = _meshes[model]
	it.visibility_range_end = far
	it.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	root.add_child(it)
	return it


static func _light(root: Node3D, where: Vector3, reach: float, energy: float) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = where
	l.light_color = WARM
	l.light_energy = energy
	l.omni_range = reach
	l.shadow_enabled = false
	l.distance_fade_enabled = true
	l.distance_fade_begin = NEAR * 0.6
	l.distance_fade_length = NEAR * 0.4
	root.add_child(l)
	return l


static func _material(look: String) -> Material:
	if _looks.has(look):
		return _looks[look]
	var m: ShaderMaterial
	if look == "ice":
		m = ShaderMaterial.new()
		m.shader = preload("prop_ice.gdshader")
		m.set_shader_parameter("noise", VfxKit.noise2())
	elif LIT.has(look):
		m = GearLook.surface("readout", [], 0.0, 0.0).duplicate()
		var c := Color(LIT[look][0] as String)
		m.set_shader_parameter("base", c)
		m.set_shader_parameter("glow", c)
		m.set_shader_parameter("glow_energy", LIT[look][1])
	else:
		var l: Array = LOOKS[look]
		m = GearLook.surface(l[0], [], l[3], l[4]).duplicate()
		m.set_shader_parameter("base", Color(l[1] as String))
		m.set_shader_parameter("scale", l[2])
	m.resource_name = look
	_looks[look] = m
	return m


## Lines of writing on something flat: short dark strokes, not real words.
static func _writing(k: Kit, centre: Vector3, size: Vector2, lines: int, turn := Vector3.ZERO) -> void:
	var was := k.at
	k.at = k.at * Transform3D(Basis.from_euler(turn * PI / 180.0), centre)
	var step := size.y / lines
	for i in lines:
		var long: float = size.x * [1.0, 0.92, 0.97, 0.6][i % 4]
		k.sheet("ink", Vector3((long - size.x) * 0.5, 0, (i + 0.5) * step - size.y * 0.5), Vector2(long, step * 0.26))
	k.at = was


# Every bench is built along Z and turned: +X here is the front.
static func _bench() -> ArrayMesh:
	var k := Kit.new(3)
	for i in 4:
		k.box("wood", Vector3(-0.225 + 0.15 * i, 0.875, 0), Vector3(0.147, 0.05, 1.6 - 0.006 * (i % 2)), 0.005)
	for z: float in [-0.7, 0.7]:
		for x: float in [-0.25, 0.25]:
			k.box("green", Vector3(x, 0.425, z), Vector3(0.055, 0.85, 0.055), 0.006)
			k.box("dark", Vector3(x, 0.01, z), Vector3(0.1, 0.02, 0.1), 0.004)
		k.box("green", Vector3(0, 0.82, z), Vector3(0.45, 0.06, 0.045))
		k.box("green", Vector3(0, 0.2, z), Vector3(0.45, 0.05, 0.04))
	for x: float in [-0.25, 0.25]:
		k.box("green", Vector3(x, 0.815, 0), Vector3(0.04, 0.07, 1.35))
		k.box("green", Vector3(x, 0.2, 0), Vector3(0.04, 0.05, 1.35))
	k.box("grey", Vector3(0, 0.23, 0), Vector3(0.52, 0.015, 1.36), 0.004)
	# Two drawers at one end, a tool box and a tin on the shelf.
	k.box("grey", Vector3(0.0, 0.66, 0.42), Vector3(0.5, 0.26, 0.48), 0.006)
	for y: float in [0.72, 0.6]:
		k.box("green", Vector3(0.255, y, 0.42), Vector3(0.018, 0.108, 0.44), 0.005)
		k.box("steel", Vector3(0.275, y, 0.42), Vector3(0.022, 0.016, 0.13), 0.005)
	k.box("red", Vector3(0.03, 0.33, -0.33), Vector3(0.22, 0.18, 0.44), 0.012)
	k.box("red", Vector3(0.03, 0.435, -0.33), Vector3(0.23, 0.03, 0.45), 0.012)
	k.tube("steel", Kit.smooth([Vector3(0.03, 0.445, -0.43), Vector3(0.03, 0.49, -0.4), Vector3(0.03, 0.49, -0.26), Vector3(0.03, 0.445, -0.23)], 3), 0.007)
	k.lathe("cream", [Vector2(0, 0), Vector2(0.075, 0), Vector2(0.075, 0.19), Vector2(0.08, 0.195), Vector2(0.075, 0.2), Vector2(0, 0.2)], 14, Vector3(0.05, 0.238, 0.1))
	return k.mesh(_material)


static func _buoy() -> ArrayMesh:
	var k := Kit.new(4)
	# A weighted foot, a banded body, three struts with plates that echo a radar, and the lamp on a mast.
	k.lathe("dark", [Vector2(0, 0), Vector2(0.15, 0), Vector2(0.17, 0.02), Vector2(0.17, 0.3), Vector2(0.07, 0.36), Vector2(0.07, 0.72)], 16)
	k.lathe("grey", [Vector2(0.07, 0.62), Vector2(0.3, 0.7), Vector2(0.42, 0.8), Vector2(0.43, 0.82), Vector2(0.43, 0.98)], 20)
	k.lathe("orange", [Vector2(0.43, 0.98), Vector2(0.45, 0.99), Vector2(0.45, 1.24), Vector2(0.43, 1.25)], 20)
	k.lathe("cream", [Vector2(0.43, 1.25), Vector2(0.43, 1.42)], 20)
	k.lathe("orange", [Vector2(0.43, 1.42), Vector2(0.45, 1.43), Vector2(0.45, 1.66), Vector2(0.43, 1.67)], 20)
	k.lathe("grey", [Vector2(0.43, 1.67), Vector2(0.42, 1.72), Vector2(0.3, 1.82), Vector2(0.12, 1.88), Vector2(0.1, 1.9), Vector2(0.1, 1.96), Vector2(0, 1.96)], 20)
	for i in 3:
		k.at = Transform3D(Basis(Vector3.UP, TAU * i / 3.0), Vector3.ZERO)
		k.box("dark", Vector3(0, 1.33, -0.47), Vector3(0.09, 0.84, 0.07), 0.01)
		k.rod("steel", Vector3(0, 0.92, -0.48), Vector3(0, 0.2, -0.74), 0.022)
		k.rod("steel", Vector3(0, 0.2, -0.74), Vector3(0, 0.24, -0.14), 0.016)
		k.box("orange", Vector3(0, 0.28, -0.74), Vector3(0.3, 0.42, 0.014), 0.005, Vector3(-20, 0, 0))
		k.rod("steel", Vector3(0, 1.74, -0.38), Vector3(0, 2.5, -0.09), 0.013)
		k.box("cream", Vector3(0, 2.12, -0.12), Vector3(0.01, 0.3, 0.24), 0.0)
		for y: float in [1.03, 1.62]:
			k.rod("steel", Vector3(0, y, -0.5), Vector3(0, y, -0.52), 0.02, 6)
	k.at = Transform3D.IDENTITY
	k.rod("dark", Vector3(0, 1.9, 0), Vector3(0, 2.62, 0), 0.035, 10)
	k.lathe("dark", [Vector2(0, 2.6), Vector2(0.12, 2.6), Vector2(0.13, 2.61), Vector2(0.13, 2.67), Vector2(0.1, 2.68)], 16)
	k.lathe("beacon", [Vector2(0.095, 2.68), Vector2(0.1, 2.72), Vector2(0.1, 2.88), Vector2(0.095, 2.92)], 16)
	k.lathe("dark", [Vector2(0.12, 2.92), Vector2(0.13, 2.93), Vector2(0.12, 2.96), Vector2(0.04, 3.0), Vector2(0, 3.0)], 16)
	k.lathe("dark", [Vector2(0.12, 2.92), Vector2(0, 2.92)], 16, Vector3.ZERO, Vector3.ZERO, true)
	for i in 4:
		var way := Vector3(cos(TAU * (i + 0.5) / 4), 0, sin(TAU * (i + 0.5) / 4)) * 0.118
		k.rod("steel", way + Vector3(0, 2.66, 0), way + Vector3(0, 2.94, 0), 0.006, 5)
	# A service hatch and the plate with its number.
	k.box("grey", Vector3(0.0, 1.335, 0.44), Vector3(0.3, 0.3, 0.05), 0.012)
	k.box("steel", Vector3(0.09, 1.335, 0.47), Vector3(0.02, 0.12, 0.02))
	return k.mesh(_material)


static func _cable() -> ArrayMesh:
	var k := Kit.new(5)
	var rng := RandomNumberGenerator.new()
	rng.seed = 12
	# Dropped loops, then a run that wanders off to the plug.
	var points := PackedVector3Array()
	const ROUND := 9
	for i in ROUND * 4 + 3:
		var a := TAU * i / ROUND
		var turn := i / ROUND
		var out := 0.27 + 0.035 * turn + rng.randf_range(-0.022, 0.022)
		points.append(Vector3(cos(a) * out + 0.02 * turn, 0.018 + 0.017 * turn + rng.randf_range(0.0, 0.008), sin(a) * out * 0.9))
	for p: Vector2 in [Vector2(-0.15, 0.55), Vector2(-0.42, 0.6), Vector2(-0.72, 0.42), Vector2(-0.86, 0.12), Vector2(-0.8, -0.16)]:
		points.append(Vector3(p.x, 0.018, p.y))
	k.tube("hose", Kit.smooth(points, 2), 0.017)
	var end := points[points.size() - 1]
	k.box("dark", end + Vector3(0.012, 0.012, -0.06), Vector3(0.06, 0.055, 0.12), 0.012, Vector3(0, -12, 0))
	for x: float in [-0.013, 0.013]:
		k.rod("brass", end + Vector3(0.025 + x, 0.012, -0.12), end + Vector3(0.032 + x, 0.012, -0.155), 0.005, 6)
	# A thinner black lead lies across it, with two turns of tape holding the bundle.
	points.clear()
	for i in 14:
		var a := TAU * i / 8.0 + 1.0
		points.append(Vector3(cos(a) * 0.2 - 0.02, 0.05 + rng.randf_range(0.0, 0.03), sin(a) * 0.21))
	for p: Vector3 in [Vector3(0.36, 0.09, 0.1), Vector3(0.52, 0.01, 0.24), Vector3(0.74, 0.01, 0.2), Vector3(0.9, 0.01, 0.34)]:
		points.append(p)
	k.tube("rubber", Kit.smooth(points, 3), 0.0095, 5)
	k.rod("copper", points[points.size() - 1], points[points.size() - 1] + Vector3(0.035, 0, 0.03), 0.005, 5)
	for a: float in [0.5, 3.4]:
		var out := Vector3(cos(a), 0, sin(a))
		points.clear()
		for i in 12:
			points.append(out * (0.285 + cos(TAU * i / 12) * 0.088) + Vector3(0, 0.043 + sin(TAU * i / 12) * 0.045, 0))
		for side: float in [-0.007, 0.007]:
			k.at = Transform3D(Basis.IDENTITY, out.cross(Vector3.UP) * side)
			k.tube("linen", points, 0.007, 4, true)
	k.at = Transform3D.IDENTITY
	return k.mesh(_material)


static func _door() -> ArrayMesh:
	var k := Kit.new(6)
	for x: float in [-0.72, 0.72]:
		k.box("dark", Vector3(x, 1.15, -0.02), Vector3(0.16, 2.3, 0.2), 0.012)
	k.box("dark", Vector3(0, 2.22, -0.02), Vector3(1.29, 0.16, 0.2), 0.012)
	k.box("dark", Vector3(0, 0.05, -0.02), Vector3(1.29, 0.1, 0.2), 0.012)
	k.box("black", Vector3(0, 1.12, 0.04), Vector3(1.3, 2.06, 0.02), 0.0)
	# The leaf, stiffened by ribs.
	k.box("green", Vector3(0, 1.12, -0.01), Vector3(1.25, 2.01, 0.07), 0.012)
	for x: float in [-0.58, 0.58]:
		k.box("green", Vector3(x, 1.12, -0.055), Vector3(0.075, 1.99, 0.03), 0.008)
	for y: float in [0.155, 0.62, 1.42, 2.085]:
		k.box("green", Vector3(0, y, -0.055), Vector3(1.08, 0.075, 0.03), 0.008)
	# Eight draw bolts, all on this side, shot home into the frame.
	for side: float in [-1.0, 1.0]:
		for y: float in [0.33, 0.85, 1.36, 1.88]:
			k.rod("steel", Vector3(side * 0.42, y, -0.115), Vector3(side * 0.775, y, -0.115), 0.021, 10)
			for x: float in [0.47, 0.6]:
				k.box("dark", Vector3(side * x, y, -0.085), Vector3(0.045, 0.085, 0.09), 0.008)
			k.box("dark", Vector3(side * 0.73, y, -0.135), Vector3(0.075, 0.1, 0.06), 0.008)
			k.rod("steel", Vector3(side * 0.535, y, -0.115), Vector3(side * 0.535, y - 0.055, -0.15), 0.011, 6)
	# The wheel, and the order at eye height.
	k.lathe("dark", [Vector2(0.09, 0), Vector2(0.09, 0.02), Vector2(0.045, 0.03), Vector2(0.035, 0.1), Vector2(0, 0.105)], 14, Vector3(0, 1.0, -0.04), Vector3(-90, 0, 0))
	k.hoop("red", Vector3(0, 1.0, -0.13), 0.17, 0.014, 22, Vector3(90, 0, 0), 7)
	for i in 4:
		var a := TAU * i / 4 + 0.5
		k.rod("red", Vector3(cos(a) * 0.02, 1.0 + sin(a) * 0.02, -0.13), Vector3(cos(a) * 0.17, 1.0 + sin(a) * 0.17, -0.13), 0.01, 6)
	k.box("steel", Vector3(0, 1.71, -0.05), Vector3(0.36, 0.43, 0.012), 0.004)
	k.sheet("paper", Vector3(0, 1.71, -0.0575), Vector2(0.31, 0.38), FRONT)
	_writing(k, Vector3(0, 1.69, -0.0585), Vector2(0.24, 0.26), 9, FRONT)
	k.sheet("ink", Vector3(0, 1.86, -0.0585), Vector2(0.17, 0.018), FRONT)
	for x: float in [-0.165, 0.165]:
		for y: float in [1.51, 1.91]:
			k.rod("brass", Vector3(x, y, -0.05), Vector3(x, y, -0.062), 0.007, 6)
	return k.mesh(_material)


static func _ice() -> ArrayMesh:
	var k := Kit.new(7)
	k.box("ice", Vector3(0, 0.2, 0), Vector3(0.8, 0.4, 0.5), 0.022, Vector3(0, 4, 0))
	k.box("ice", Vector3(-0.07, 0.565, 0.02), Vector3(0.56, 0.33, 0.42), 0.02, Vector3(0, -11, 0))
	# Pieces knocked off the corners.
	k.box("ice", Vector3(0.42, 0.05, -0.31), Vector3(0.15, 0.1, 0.11), 0.02, Vector3(4, 35, 8))
	k.box("ice", Vector3(0.25, 0.028, -0.38), Vector3(0.08, 0.055, 0.07), 0.014, Vector3(0, 60, 12))
	k.box("ice", Vector3(-0.45, 0.03, -0.27), Vector3(0.09, 0.06, 0.06), 0.014, Vector3(10, 20, 0))
	return k.mesh(_material)


static func _kettle() -> ArrayMesh:
	var k := Kit.new(8)
	k.lathe("steel", [Vector2(0, 0), Vector2(0.088, 0), Vector2(0.092, 0.004), Vector2(0.092, 0.014)], 24)
	k.lathe("enamel", [Vector2(0.092, 0.014), Vector2(0.102, 0.02), Vector2(0.107, 0.035), Vector2(0.105, 0.065), Vector2(0.096, 0.098), Vector2(0.08, 0.125), Vector2(0.062, 0.14), Vector2(0.058, 0.146)], 24)
	k.lathe("steel", [Vector2(0.058, 0.144), Vector2(0.063, 0.147), Vector2(0.06, 0.152)], 24)
	k.lathe("enamel", [Vector2(0.06, 0.15), Vector2(0.045, 0.16), Vector2(0.012, 0.166), Vector2(0, 0.166)], 20)
	k.lathe("black", [Vector2(0.007, 0.164), Vector2(0.007, 0.172), Vector2(0.015, 0.178), Vector2(0.015, 0.186), Vector2(0.01, 0.191), Vector2(0, 0.191)], 12)
	# The spout points to +X, so that it shows from the front.
	var spout := Kit.smooth([Vector3(0.08, 0.05, 0), Vector3(0.12, 0.066, 0), Vector3(0.143, 0.1, 0), Vector3(0.168, 0.137, 0)], 3)
	for i in spout.size() - 1:
		k.tube("enamel", [spout[i], spout[i + 1]], lerpf(0.022, 0.0125, float(i) / spout.size()), 10)
	k.hoop("steel", spout[spout.size() - 1], 0.0125, 0.0028, 10, Vector3(0, 0, -35), 5)
	# The handle, with cord round the top, and the mend in the side.
	var bow := PackedVector3Array()
	for i in 13:
		var a := PI * i / 12.0
		bow.append(Vector3(-cos(a) * 0.082, 0.128 + sin(a) * 0.112, 0))
	k.tube("steel", bow, 0.0042, 6)
	k.tube("rope", bow.slice(4, 9), 0.0088, 8)
	for x: float in [-0.082, 0.082]:
		k.box("steel", Vector3(x, 0.125, 0), Vector3(0.012, 0.03, 0.022), 0.003, Vector3(0, 0, 25 * signf(x)))
	k.box("brass", Vector3(-0.03, 0.062, -0.1), Vector3(0.036, 0.028, 0.006), 0.003, Vector3(6, 17, 0))
	return k.mesh(_material)


## Held in a fist, so its middle is at the origin. The fingers go round the cup, the handle points ahead.
static func _mug() -> ArrayMesh:
	var k := Kit.new(5)
	k.lathe("enamel", [Vector2(0, -0.05), Vector2(0.03, -0.05), Vector2(0.034, -0.046), Vector2(0.036, 0.046)], 20)
	k.hoop("steel", Vector3(0, 0.047, 0), 0.0355, 0.0016, 20)
	k.lathe("cream", [Vector2(0.034, 0.047), Vector2(0.034, 0.02)], 20, Vector3.ZERO, Vector3.ZERO, true)
	k.lathe("hose", [Vector2(0.0338, 0.026), Vector2(0, 0.026)], 20)
	var bow := PackedVector3Array()
	for i in 9:
		var a := PI * i / 8.0
		bow.append(Vector3(0, cos(a) * 0.028, -0.034 - sin(a) * 0.024))
	k.tube("enamel", bow, 0.0042, 6)
	return k.mesh(_material)


static func _lamp() -> ArrayMesh:
	var k := Kit.new(9)
	k.lathe("yellow", [Vector2(0, 0), Vector2(0.083, 0), Vector2(0.09, 0.007), Vector2(0.09, 0.05), Vector2(0.083, 0.058), Vector2(0.055, 0.07), Vector2(0.055, 0.082), Vector2(0, 0.082)], 20)
	k.lathe("bulb", [Vector2(0.044, 0.082), Vector2(0.052, 0.095), Vector2(0.056, 0.13), Vector2(0.056, 0.205), Vector2(0.05, 0.245)], 18)
	k.lathe("yellow", [Vector2(0.07, 0.243), Vector2(0.074, 0.247), Vector2(0.074, 0.262), Vector2(0.066, 0.27), Vector2(0.03, 0.292), Vector2(0, 0.295)], 20)
	k.lathe("dark", [Vector2(0.07, 0.243), Vector2(0, 0.243)], 16, Vector3.ZERO, Vector3.ZERO, true)
	for i in 6:
		var a := TAU * (i + 0.5) / 6
		var out := Vector3(cos(a), 0, sin(a))
		k.tube("dark", [out * 0.07 + Vector3(0, 0.055, 0), out * 0.073 + Vector3(0, 0.1, 0), out * 0.073 + Vector3(0, 0.22, 0), out * 0.066 + Vector3(0, 0.258, 0)], 0.0036, 5)
	k.hoop("dark", Vector3(0, 0.162, 0), 0.0735, 0.0036, 20, Vector3.ZERO, 5)
	var bow := PackedVector3Array()
	for i in 9:
		var a := PI * i / 8.0
		bow.append(Vector3(-cos(a) * 0.072, 0.258 + sin(a) * 0.095, 0))
	k.tube("dark", bow, 0.005, 6)
	k.tube("rubber", bow.slice(3, 6), 0.0105, 8)
	k.lathe("dark", [Vector2(0.015, 0), Vector2(0.015, 0.012), Vector2(0.012, 0.016), Vector2(0, 0.016)], 10, Vector3(0, 0.03, -0.088), Vector3(-90, 0, 0))
	return k.mesh(_material)


static func _locker() -> ArrayMesh:
	var k := Kit.new(10)
	k.box("dark", Vector3(0, 0.04, 0.01), Vector3(0.74, 0.08, 0.44), 0.004)
	k.box("grey", Vector3(0, 0.99, 0.01), Vector3(0.8, 1.82, 0.48), 0.01)
	k.box("black", Vector3(0, 0.99, -0.228), Vector3(0.75, 1.76, 0.01), 0.0)
	# The right-hand door came from another locker.
	for side: float in [-1.0, 1.0]:
		var paint := "grey" if side > 0.0 else "green"
		var x := side * 0.187
		k.box(paint, Vector3(x, 0.99, -0.238), Vector3(0.366, 1.75, 0.024), 0.006)
		k.box(paint, Vector3(x, 0.99, -0.252), Vector3(0.27, 0.86, 0.01), 0.004)
		for i in 5:
			for y: float in [1.55, 0.27]:
				k.box("black", Vector3(x, y + i * 0.038, -0.2505), Vector3(0.2, 0.013, 0.002), 0.0)
				k.box(paint, Vector3(x, y + 0.011 + i * 0.038, -0.255), Vector3(0.21, 0.012, 0.014), 0.003, Vector3(-28, 0, 0))
		var h := side * 0.055
		k.box("dark", Vector3(h, 1.06, -0.253), Vector3(0.045, 0.17, 0.01), 0.003)
		k.box("steel", Vector3(h, 1.05, -0.268), Vector3(0.018, 0.1, 0.022), 0.005)
		k.box("steel", Vector3(x, 1.47, -0.252), Vector3(0.12, 0.045, 0.006), 0.002)
		k.sheet("paper", Vector3(x, 1.47, -0.2558), Vector2(0.1, 0.03), FRONT)
		_writing(k, Vector3(x, 1.47, -0.2566), Vector2(0.075, 0.016), 2, FRONT)
		for y: float in [0.3, 1.0, 1.7]:
			k.rod("steel", Vector3(side * 0.385, y - 0.04, -0.243), Vector3(side * 0.385, y + 0.04, -0.243), 0.009, 6)
	# A strip of tape, and a tin left on top.
	k.box("dial", Vector3(0.24, 0.75, -0.2575), Vector3(0.11, 0.028, 0.002), 0.0, Vector3(0, 0, 6))
	k.box("yellow", Vector3(-0.18, 1.96, 0.04), Vector3(0.26, 0.12, 0.2), 0.01, Vector3(0, 14, 0))
	return k.mesh(_material)


static func _nozzle() -> ArrayMesh:
	var k := Kit.new(11)
	# Lies along X on two wooden chocks, its mouth to +X.
	const HIGH := 0.142
	k.at = Transform3D(Basis(Vector3.BACK, -PI / 2), Vector3(-0.2, HIGH, 0))
	k.lathe("steel", [Vector2(0, 0), Vector2(0.03, 0), Vector2(0.034, 0.004), Vector2(0.034, 0.035), Vector2(0.06, 0.037), Vector2(0.064, 0.041), Vector2(0.064, 0.09), Vector2(0.06, 0.094), Vector2(0.045, 0.096)], 20)
	k.lathe("steel", [Vector2(0.045, 0.105), Vector2(0.088, 0.105), Vector2(0.092, 0.109), Vector2(0.092, 0.121), Vector2(0.088, 0.125), Vector2(0.05, 0.125)], 24)
	k.lathe("black", [Vector2(0.045, 0.094), Vector2(0.045, 0.107)], 16)
	var bell: PackedVector2Array = [Vector2(0.056, 0.123), Vector2(0.044, 0.15), Vector2(0.042, 0.165), Vector2(0.052, 0.195), Vector2(0.078, 0.245), Vector2(0.101, 0.305), Vector2(0.118, 0.37), Vector2(0.126, 0.41)]
	k.lathe("burnt", bell, 28)
	k.lathe("steel", [Vector2(0.126, 0.404), Vector2(0.132, 0.407), Vector2(0.132, 0.417), Vector2(0.127, 0.421), Vector2(0.12, 0.418)], 28)
	var lining := PackedVector2Array()
	for p in bell.slice(2):
		lining.append(p - Vector2(0.005, 0))
	k.lathe("black", lining, 24, Vector3.ZERO, Vector3.ZERO, true)
	for p: Vector2 in [Vector2(0.069, 0.222), Vector2(0.095, 0.283), Vector2(0.114, 0.347)]:
		k.hoop("steel", Vector3(0, p.y, 0), p.x + 0.002, 0.004, 26, Vector3.ZERO, 5)
	for i in 8:
		var a := TAU * i / 8
		k.rod("dark", Vector3(cos(a) * 0.077, 0.098, sin(a) * 0.077), Vector3(cos(a) * 0.077, 0.133, sin(a) * 0.077), 0.0075, 6, 0.002)
	k.at = Transform3D.IDENTITY
	# Fuel and air lines into the head.
	for z: float in [-1.0, 1.0]:
		k.tube("copper", Kit.smooth([Vector3(-0.135, HIGH + 0.02, z * 0.055), Vector3(-0.138, HIGH + 0.045, z * 0.1), Vector3(-0.09, HIGH + 0.06, z * 0.108), Vector3(-0.03, HIGH + 0.035, z * 0.075), Vector3(-0.005, HIGH + 0.018, z * 0.05)], 4), 0.0085, 8)
	k.rod("brass", Vector3(-0.135, HIGH + 0.05, 0), Vector3(-0.135, HIGH + 0.105, 0), 0.017, 6)
	k.rod("steel", Vector3(-0.135, HIGH + 0.1, 0), Vector3(-0.135, HIGH + 0.128, 0), 0.01, 8)
	for c: Vector2 in [Vector2(-0.135, 0.076), Vector2(0.125, 0.04)]:
		for z: float in [-1.0, 1.0]:
			k.box("wood", Vector3(c.x, c.y * 0.5, z * 0.068), Vector3(0.05, c.y, 0.09), 0.004)
		k.box("wood", Vector3(c.x, c.y * 0.32, 0), Vector3(0.048, c.y * 0.64, 0.06), 0.004)
	# The workshop's tag.
	k.tube("rope", [Vector3(-0.135, HIGH + 0.048, -0.018), Vector3(-0.15, HIGH, -0.085), Vector3(-0.16, 0.03, -0.128)], 0.0015, 4)
	k.sheet("kraft", Vector3(-0.17, 0.006, -0.155), Vector2(0.075, 0.042), Vector3(0, 24, 4))
	_writing(k, Vector3(-0.168, 0.0075, -0.154), Vector2(0.05, 0.022), 2, Vector3(0, 204, -4))
	return k.mesh(_material)


static func _dial(k: Kit, x: float, y: float, z: float, r: float, reads: float) -> void:
	k.lathe("dark", [Vector2(r, 0), Vector2(r, 0.022), Vector2(r - 0.004, 0.026), Vector2(r - 0.01, 0.026), Vector2(r - 0.012, 0.016)], 16, Vector3(x, y, z), Vector3(-90, 0, 0))
	k.lathe("dial", [Vector2(r - 0.01, 0.017), Vector2(0, 0.017)], 16, Vector3(x, y, z), Vector3(-90, 0, 0))
	for i in 7:
		var a := deg_to_rad(-120.0 + 40.0 * i)
		k.box("ink", Vector3(x - sin(a) * r * 0.68, y + cos(a) * r * 0.68, z - 0.0175), Vector3(r * 0.05, r * 0.2, 0.002), 0.0, Vector3(0, 0, rad_to_deg(a)))
	k.box("red", Vector3(x - sin(reads) * r * 0.24, y + cos(reads) * r * 0.24, z - 0.0205), Vector3(r * 0.08, r * 0.8, 0.003), 0.0, Vector3(0, 0, rad_to_deg(reads)))
	k.rod("dark", Vector3(x, y, z - 0.016), Vector3(x, y, z - 0.024), r * 0.12, 8)


static func _panel() -> ArrayMesh:
	var k := Kit.new(12)
	k.box("dark", Vector3(0, 0.012, 0.02), Vector3(0.44, 0.024, 0.34), 0.005)
	for x: float in [-0.18, 0.18]:
		for z: float in [-0.11, 0.15]:
			k.rod("steel", Vector3(x, 0.022, z), Vector3(x, 0.04, z), 0.014, 6)
	k.box("dark", Vector3(0, 0.42, 0.03), Vector3(0.12, 0.82, 0.09), 0.008)
	# The cabinet with its face sunk a little.
	const Z := -0.112
	k.box("cream", Vector3(0, 1.16, 0.0), Vector3(0.62, 0.74, 0.2), 0.012)
	k.box("green", Vector3(0, 1.16, -0.102), Vector3(0.56, 0.68, 0.02), 0.004)
	for x: float in [-0.27, 0.27]:
		for y: float in [0.83, 1.49]:
			k.rod("steel", Vector3(x, y, -0.105), Vector3(x, y, -0.118), 0.008, 6)
	_dial(k, 0.165, 1.365, Z, 0.08, 0.5)
	_dial(k, -0.025, 1.365, Z, 0.08, -0.7)
	_dial(k, -0.19, 1.395, Z, 0.052, 1.2)
	for i in 3:
		k.lathe(["ok", "ok", "amber"][i], [Vector2(0.011, 0), Vector2(0.011, 0.006), Vector2(0.006, 0.011), Vector2(0, 0.012)], 10, Vector3(-0.15 - 0.04 * i, 1.3, Z), Vector3(-90, 0, 0))
	# Switches with their labels, then a row of fuses.
	for i in 6:
		var x := 0.215 - 0.086 * i
		k.box("steel", Vector3(x, 1.18, Z - 0.002), Vector3(0.034, 0.05, 0.006), 0.002)
		k.rod("dial", Vector3(x, 1.18, Z), Vector3(x, 1.18 + (0.022 if i != 3 else -0.022), Z - 0.036), 0.0065, 6)
		k.box("dial", Vector3(x, 1.228, Z), Vector3(0.05, 0.014, 0.003), 0.0)
	k.box("dark", Vector3(0, 1.035, Z), Vector3(0.5, 0.15, 0.012), 0.004)
	for i in 8:
		var x := 0.206 - 0.0588 * i
		k.rod("dial" if i != 5 else "red", Vector3(x, 1.0, Z - 0.014), Vector3(x, 1.065, Z - 0.014), 0.013, 8)
		for y: float in [0.992, 1.073]:
			k.box("brass", Vector3(x, y, Z - 0.013), Vector3(0.024, 0.016, 0.026), 0.003)
	k.box("dial", Vector3(0.1, 0.895, Z), Vector3(0.26, 0.05, 0.003), 0.0)
	_writing(k, Vector3(0.1, 0.895, Z - 0.0025), Vector2(0.22, 0.032), 2, FRONT)
	k.lathe("red", [Vector2(0.03, 0), Vector2(0.03, 0.02), Vector2(0.024, 0.028), Vector2(0, 0.03)], 14, Vector3(-0.17, 0.895, Z), Vector3(-90, 0, 0))
	# A line runs up past it with a flanged joint and the valve.
	const PIPE := -0.375
	k.rod("grey", Vector3(PIPE, 0.0, 0.02), Vector3(PIPE, 1.7, 0.02), 0.03, 12)
	for y: float in [0.03, 0.98, 1.02, 1.66]:
		k.rod("dark", Vector3(PIPE, y - 0.012, 0.02), Vector3(PIPE, y + 0.012, 0.02), 0.055, 12)
	k.box("dark", Vector3(PIPE + 0.05, 1.36, 0.02), Vector3(0.08, 0.04, 0.05))
	k.lathe("dark", [Vector2(0.036, -0.075), Vector2(0.05, -0.04), Vector2(0.05, 0.04), Vector2(0.036, 0.075)], 12, Vector3(PIPE, 0.72, 0.02))
	k.rod("steel", Vector3(PIPE, 0.72, 0.0), Vector3(PIPE, 0.72, -0.115), 0.012, 8)
	k.hoop("red", Vector3(PIPE, 0.72, -0.105), 0.078, 0.0095, 18, Vector3(90, 0, 0))
	for i in 3:
		var a := TAU * i / 3
		k.rod("red", Vector3(PIPE, 0.72, -0.105), Vector3(PIPE + cos(a) * 0.078, 0.72 + sin(a) * 0.078, -0.105), 0.007, 5)
	k.tube("rubber", Kit.smooth([Vector3(0.2, 0.8, 0.03), Vector3(0.21, 0.6, 0.04), Vector3(0.12, 0.3, 0.05), Vector3(0.09, 0.02, 0.06)], 4), 0.013)
	return k.mesh(_material)


static func _papers() -> ArrayMesh:
	var k := Kit.new(13)
	const A4 := Vector2(0.21, 0.29)
	# Written to be read from the front, so everything is turned to -Z.
	k.at = Transform3D(Basis(Vector3.UP, PI), Vector3.ZERO)
	for s: Array in [[Vector3(0.12, 0.001, 0.015), 17.0], [Vector3(0.15, 0.0025, -0.02), -9.0], [Vector3(0.175, 0.004, 0.01), 5.0]]:
		k.sheet("paper", s[0], A4, Vector3(0, s[1], 0), 0.022)
		_writing(k, s[0] + Vector3(0, 0.0012, 0), Vector2(0.15, 0.17), 9, Vector3(0, s[1], 0))
	# The clipboard.
	k.at = k.at * Transform3D(Basis(Vector3.UP, 0.16), Vector3(-0.14, 0, 0))
	k.box("wood", Vector3(0, 0.004, 0), Vector3(0.235, 0.005, 0.33), 0.002)
	k.box("paper", Vector3(0, 0.009, 0.01), Vector3(0.205, 0.006, 0.28), 0.0)
	k.sheet("paper", Vector3(0.002, 0.0125, 0.012), A4 * 0.985, Vector3(0, -1.5, 0), 0.012)
	k.sheet("ink", Vector3(-0.045, 0.0138, -0.085), Vector2(0.08, 0.009))
	_writing(k, Vector3(0, 0.0138, 0.0), Vector2(0.16, 0.13), 8)
	k.box("steel", Vector3(0, 0.015, -0.145), Vector3(0.11, 0.012, 0.028), 0.003)
	k.tube("steel", [Vector3(-0.035, 0.022, -0.152), Vector3(-0.02, 0.028, -0.172), Vector3(0.02, 0.028, -0.172), Vector3(0.035, 0.022, -0.152)], 0.003, 5)
	k.rod("yellow", Vector3(0.07, 0.0185, 0.02), Vector3(0.045, 0.0165, 0.145), 0.0038, 6)
	k.rod("ink", Vector3(0.045, 0.0165, 0.145), Vector3(0.0432, 0.0163, 0.154), 0.002, 5)
	return k.mesh(_material)


# Eight prints walking to -Z. A left and a right sole share one picture.
static func _prints() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Vector3.UP)
	st.set_tangent(Plane(1, 0, 0, 1))
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for i in 8:
		var left := i % 2 == 0
		var turn := Basis(Vector3.UP, (0.14 if left else -0.14) + rng.randf_range(-0.06, 0.06))
		var where := Vector3((-0.1 if left else 0.1) + rng.randf_range(-0.015, 0.015), 0.006, 1.2 - i * 0.345 + rng.randf_range(-0.03, 0.03))
		for c: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
			st.set_uv(Vector2((c.x + (0.0 if left else 1.0)) * 0.5, c.y))
			st.add_vertex(where + turn * Vector3((c.x - 0.5) * 0.17, 0, (c.y - 0.5) * 0.36))
	var made := st.commit()
	made.surface_set_material(0, _sole())
	return made


static func _sole() -> StandardMaterial3D:
	const W := 128
	const H := 272
	var ink := Image.create_empty(W * 2, H, true, Image.FORMAT_RGBA8)
	var deep := Image.create_empty(W * 2, H, false, Image.FORMAT_RGBA8)
	for y in H:
		for x in W * 2:
			var right := x >= W
			var p := Vector2((x % W + 0.5) / W - 0.5, (y + 0.5) / H) * Vector2(0.17, 0.36)
			if right:
				p.x = -p.x
			# Metres inside the outline: a ball, a waist and a heel.
			var ball := 0.05 - ((p - Vector2(-0.004, clampf(p.y, 0.075, 0.15))) * Vector2(1.0, 0.9)).length()
			var waist := 0.032 - absf(p.x - 0.004) if p.y > 0.14 and p.y < 0.24 else -1.0
			var heel := 0.036 - (p - Vector2(0.003, clampf(p.y, 0.255, 0.3))).length()
			var inside := maxf(ball, maxf(heel, waist))
			var pressed := smoothstep(-0.003, 0.004, inside)
			var tread := smoothstep(0.25, 0.55, absf(fposmod(p.y / 0.0165, 1.0) - 0.5) * 2.0) if inside > 0.009 else 1.0
			if waist > maxf(ball, heel):
				tread = 0.25
			if not right and heel > 0.0 and p.x < 0.0:
				tread = 1.0  # the left heel is worn flat on its outer side
			var depth := pressed * (0.45 + 0.55 * tread)
			# A low rim is pushed up round the print.
			var rim := smoothstep(-0.016, -0.004, inside) * (1.0 - pressed)
			ink.set_pixel(x, y, Color(0.09, 0.085, 0.085, depth * 0.62 + rim * 0.12))
			var g := 0.5 - 0.5 * depth + 0.3 * rim
			deep.set_pixel(x, y, Color(g, g, g))
	ink.generate_mipmaps()
	deep.bump_map_to_normal_map(5.0)
	deep.generate_mipmaps()
	var m := StandardMaterial3D.new()
	m.albedo_texture = ImageTexture.create_from_image(ink)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.normal_enabled = true
	m.normal_texture = ImageTexture.create_from_image(deep)
	m.roughness = 0.9
	return m


static func _reel() -> ArrayMesh:
	var k := Kit.new(15)
	const HIGH := 0.47
	# The drum turns about X, between two A frames.
	k.at = Transform3D(Basis(Vector3.BACK, PI / 2), Vector3(0, HIGH, 0))
	for side: float in [-1.0, 1.0]:
		var x := side * 0.19
		k.lathe("blue", [Vector2(0, x - 0.008), Vector2(0.4, x - 0.008), Vector2(0.408, x - 0.004), Vector2(0.408, x + 0.004), Vector2(0.4, x + 0.008), Vector2(0, x + 0.008)], 32)
		k.hoop("blue", Vector3(0, x, 0), 0.408, 0.013, 32, Vector3.ZERO, 5)
		for i in 6:
			var a := TAU * i / 6
			k.box("blue", Vector3(cos(a) * 0.23, x + side * 0.012, sin(a) * 0.23), Vector3(0.28, 0.014, 0.036), 0.004, Vector3(0, -rad_to_deg(a), 0))
		k.lathe("dark", [Vector2(0.075, 0), Vector2(0.07, 0.022), Vector2(0.035, 0.026), Vector2(0.03, 0.05), Vector2(0, 0.05)], 16, Vector3(0, side * 0.2, 0), Vector3(0.0 if side > 0.0 else 180.0, 0, 0))
	# Hose lying in even turns.
	var wound: PackedVector2Array = []
	for i in 9:
		var x := -0.18 + 0.04 * i
		for s in 4:
			var a := PI * (s / 3.0)
			wound.append(Vector2(0.315 + sin(a) * 0.014, x + 0.02 - cos(a) * 0.019))
	k.lathe("rubber", wound, 22)
	k.at = Transform3D.IDENTITY
	for side: float in [-1.0, 1.0]:
		var x := side * 0.255
		for z: float in [-1.0, 1.0]:
			k.rod("yellow", Vector3(x, 0.03, z * 0.3), Vector3(x, HIGH + 0.02, z * 0.02), 0.019, 8)
		k.box("yellow", Vector3(x, 0.025, 0), Vector3(0.05, 0.05, 0.7), 0.008)
		k.box("dark", Vector3(x, HIGH, 0), Vector3(0.045, 0.1, 0.1), 0.01)
	for z: float in [-0.31, 0.31]:
		k.rod("yellow", Vector3(-0.25, 0.03, z), Vector3(0.25, 0.03, z), 0.016, 8)
	# The crank, and the loose end with its brass coupling.
	k.rod("steel", Vector3(-0.27, HIGH, 0), Vector3(-0.31, HIGH, 0), 0.016, 8)
	k.box("steel", Vector3(-0.31, HIGH - 0.075, -0.045), Vector3(0.014, 0.19, 0.03), 0.004, Vector3(31, 0, 0))
	k.rod("black", Vector3(-0.31, HIGH - 0.145, -0.087), Vector3(-0.41, HIGH - 0.145, -0.087), 0.015, 8)
	k.tube("rubber", Kit.smooth([Vector3(0.1, HIGH + 0.05, -0.325), Vector3(0.1, HIGH - 0.1, -0.345), Vector3(0.09, 0.2, -0.375), Vector3(0.06, 0.12, -0.38)], 4), 0.02, 8)
	k.rod("brass", Vector3(0.062, 0.13, -0.38), Vector3(0.05, 0.05, -0.38), 0.025, 8)
	return k.mesh(_material)


static func _stretcher() -> ArrayMesh:
	var k := Kit.new(16)
	const HIGH := 0.45
	# The head is at -Z. The poles stand a little above the cloth.
	for x: float in [-0.305, 0.305]:
		k.rod("steel", Vector3(x, HIGH, -0.95), Vector3(x, HIGH, 0.95), 0.018, 10)
		for z: float in [-1.0, 1.0]:
			k.rod("rubber", Vector3(x, HIGH, z * 0.83), Vector3(x, HIGH, z * 0.952), 0.0215, 10)
	k.box("canvas", Vector3(0, HIGH - 0.007, 0), Vector3(0.58, 0.014, 1.6), 0.005)
	for x: float in [-0.305, 0.305]:
		for i in 4:
			k.rod("canvas", Vector3(x, HIGH, -0.78 + 0.41 * i), Vector3(x, HIGH, -0.45 + 0.41 * i), 0.0225, 10)
	# Folding legs, crossed under each end.
	for z: float in [-0.55, 0.55]:
		for side: float in [-1.0, 1.0]:
			k.rod("steel", Vector3(side * 0.29, HIGH - 0.02, z + side * 0.018), Vector3(-side * 0.29, 0.025, z + side * 0.018), 0.013, 8)
			k.box("rubber", Vector3(side * 0.292, 0.014, z - side * 0.018), Vector3(0.05, 0.028, 0.045), 0.008)
		k.rod("dark", Vector3(0, 0.234, z - 0.04), Vector3(0, 0.234, z + 0.04), 0.016, 8)
	k.rod("steel", Vector3(0, 0.234, -0.55), Vector3(0, 0.234, 0.55), 0.01, 8)
	# A low pillow, a blanket over the foot, and two straps.
	k.cushion("linen", Vector3(0, HIGH - 0.002, -0.64), Vector3(0.48, 0.065, 0.3))
	k.box("wool", Vector3(0, HIGH + 0.004, 0.5), Vector3(0.6, 0.012, 0.62), 0.005)
	k.box("wool", Vector3(0, HIGH + 0.012, 0.215), Vector3(0.602, 0.02, 0.1), 0.009)
	for x: float in [-0.331, 0.331]:
		k.box("wool", Vector3(x, HIGH - 0.075, 0.5), Vector3(0.011, 0.19, 0.62), 0.005, Vector3(0, 0, 3 * signf(x)))
		k.box("linen", Vector3(x * 1.021, HIGH - 0.142, 0.5), Vector3(0.012, 0.02, 0.622), 0.003, Vector3(0, 0, 3 * signf(x)))
	k.box("orange", Vector3(0, HIGH + 0.002, -0.22), Vector3(0.64, 0.006, 0.05), 0.002)
	k.box("steel", Vector3(0.12, HIGH + 0.006, -0.22), Vector3(0.05, 0.008, 0.062), 0.002)
	for x: float in [-0.327, 0.327]:
		k.box("orange", Vector3(x, HIGH - 0.05, -0.22), Vector3(0.005, 0.13, 0.05), 0.002)
	return k.mesh(_material)


static func _tank() -> ArrayMesh:
	var k := Kit.new(17)
	# Two bottles strapped in a skid frame, joined to one regulator.
	k.box("dark", Vector3(0, 0.045, 0), Vector3(0.68, 0.03, 0.4), 0.006)
	for z: float in [-0.16, 0.16]:
		k.box("dark", Vector3(0, 0.017, z), Vector3(0.7, 0.034, 0.06), 0.006)
	for x: float in [-0.32, 0.32]:
		k.box("dark", Vector3(x, 0.52, 0.16), Vector3(0.045, 0.95, 0.045), 0.006)
	for y: float in [0.38, 0.8]:
		k.box("dark", Vector3(0, y, 0.165), Vector3(0.64, 0.05, 0.03), 0.005)
		for x: float in [-0.155, 0.155]:
			k.hoop("steel", Vector3(x, y, 0), 0.143, 0.006, 24, Vector3.ZERO, 4)
	for side: float in [-1.0, 1.0]:
		var paint := "orange" if side > 0.0 else "cream"
		var foot := Vector3(side * 0.155, 0.06, 0)
		k.lathe(paint, [Vector2(0.12, 0), Vector2(0.138, 0.012), Vector2(0.14, 0.03), Vector2(0.14, 0.86), Vector2(0.131, 0.905), Vector2(0.105, 0.945), Vector2(0.065, 0.968), Vector2(0.04, 0.973)], 24, foot)
		k.lathe("dark", [Vector2(0.1405, 0.7), Vector2(0.1415, 0.702), Vector2(0.1415, 0.728), Vector2(0.1405, 0.73)], 24, foot)
		k.lathe("brass", [Vector2(0.032, 0.965), Vector2(0.032, 1.0), Vector2(0.02, 1.005), Vector2(0.02, 1.06), Vector2(0, 1.06)], 12, foot)
		k.rod("red", foot + Vector3(0, 1.065, 0), foot + Vector3(0, 1.085, 0), 0.04, 12)
		k.rod("steel", foot + Vector3(0, 1.05, 0), foot + Vector3(0, 1.07, 0), 0.01, 6)
		# An open guard round the valve.
		for i in 3:
			var out := Vector3(cos(TAU * i / 3 + PI / 2), 0, sin(TAU * i / 3 + PI / 2)) * 0.085
			k.rod(paint, foot + out + Vector3(0, 0.93, 0), foot + out + Vector3(0, 1.12, 0), 0.009, 6)
		k.hoop(paint, foot + Vector3(0, 1.12, 0), 0.085, 0.011, 18)
		k.sheet("dial", foot + Vector3(0, 0.55, -0.1412), Vector2(0.09, 0.12), FRONT)
		_writing(k, foot + Vector3(0, 0.55, -0.1422), Vector2(0.065, 0.085), 5, FRONT)
		k.tube("copper", Kit.smooth([foot + Vector3(0, 1.035, -0.015), foot + Vector3(0, 1.035, -0.1), foot + Vector3(-side * 0.06, 1.0, -0.165), Vector3(side * 0.03, 0.96, -0.17)], 4), 0.008)
	k.box("brass", Vector3(0, 0.96, -0.17), Vector3(0.08, 0.05, 0.045), 0.008)
	_dial(k, 0, 1.02, -0.165, 0.038, 0.6)
	k.tube("rubber", Kit.smooth([Vector3(0, 0.94, -0.175), Vector3(0.0, 0.8, -0.2), Vector3(0.02, 0.45, -0.2), Vector3(0.0, 0.2, -0.17)], 4), 0.012)
	k.rod("brass", Vector3(0, 0.22, -0.173), Vector3(0, 0.15, -0.162), 0.018, 8)
	return k.mesh(_material)


## Seen from far off as a spark, always the same size on the screen.
static func _glint(where: Vector3) -> MeshInstance3D:
	if not _meshes.has("glint"):
		var fade := Gradient.new()
		fade.colors = [Color.WHITE, Color(1, 1, 1, 0.12), Color(1, 1, 1, 0)]
		fade.offsets = [0.0, 0.3, 1.0]
		var spot := GradientTexture2D.new()
		spot.gradient = fade
		spot.fill = GradientTexture2D.FILL_RADIAL
		spot.fill_from = Vector2(0.5, 0.5)
		spot.fill_to = Vector2(1.0, 0.5)
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		m.fixed_size = true
		m.albedo_texture = spot
		m.albedo_color = Color(2.4, 1.5, 0.7)
		var quad := VfxKit.quad(Vector2.ONE * 0.012)
		quad.material = m
		_meshes["glint"] = quad
	var it := MeshInstance3D.new()
	it.mesh = _meshes["glint"]
	it.position = where
	it.visibility_range_end = SPACE
	it.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return it


## Thin dark smoke, about 12 m tall, leaning a little as it goes up.
static func _column() -> GPUParticles3D:
	if _smoke.is_empty():
		var p := ParticleProcessMaterial.new()
		p.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
		p.emission_sphere_radius = 0.18
		p.direction = Vector3.UP
		p.spread = 4.0
		p.initial_velocity_min = 1.5
		p.initial_velocity_max = 1.9
		p.gravity = Vector3(0.09, 0.0, 0.03)
		p.angle_max = 360.0
		p.anim_offset_max = 1.0
		p.scale_min = 0.8
		p.scale_max = 1.25
		var grow := Curve.new()
		grow.add_point(Vector2(0, 0.2), 0, 1.0)
		grow.add_point(Vector2(1, 1), 0.7, 0)
		var size := CurveTexture.new()
		size.curve = grow
		p.scale_curve = size
		_smoke = [p, VfxKit.material("puff", {"noise2": VfxKit.noise2(), "colour": Color(0.17, 0.165, 0.16), "density": 0.6, "soft": 0.4, "fade_in": 0.06})]
	var it := VfxKit.particles(64, 7.0, _smoke[0], _smoke[1], VfxKit.quad(), AABB(Vector3(-2, -0.5, -2), Vector3(7, 16, 6)))
	it.preprocess = 7.0
	it.visibility_range_end = FAR
	return it

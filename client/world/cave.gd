class_name CaveView
extends Node3D
## Draws the caves round one camera, beside world.tscn.
## See README.md in this folder.

## Paint for each kind: middle, dark and pale rock, and what lies on the floor.
const LOOKS: Array[Dictionary] = [
	{"mid": Color("a56a49"), "dark": Color("6e402d"), "pale": Color("c99a70"), "ground": Color("ad805c")},
	{"mid": Color("7fa9be"), "dark": Color("2f5a73"), "pale": Color("cfdfe6"), "ground": Color("c4d0d8")},
	{"mid": Color("936349"), "dark": Color("5b3a2c"), "pale": Color("b79679"), "ground": Color("ad805c")},
	{"mid": Color("5d5751"), "dark": Color("35312e"), "pale": Color("847b70"), "ground": Color("7a756e")},
	{"mid": Color("8b8a86"), "dark": Color("5f5e5c"), "pale": Color("b5b3ac"), "ground": Color("8f8d88")},
]
const LINE := Color("8f8a7c")
const LAMP := 3.6
## In a mine, which is narrow and has lamps of its own.
const MINE_LAMP := 2.4
const MINE := 4
## The lamp turns down for rock nearer than this many metres. A real eye would do that by itself.
const LAMP_NEAR := 7.0
const MINE_LAMP_NEAR := 3.5
const CLOSE := 0.35
## And for rock that is paler than this, as the ice and the sand of Threadneedle are. How much light it throws back, of 1.
const PLAIN := 0.15
## What a covered lamp still lets out.
const COVERED := 0.05
const MARKER := Color("4fd08a")

@export var rock: ShaderMaterial
@export var water: ShaderMaterial
@export var line_shader: Shader

var _world: World
## The last answer: near, unfinished, and when inside a cave also cave, darkness, wind and under_water.
var surroundings := {}

var _dressed := {}
var _haze: ShaderMaterial
var _lamp := SpotLight3D.new()
var _spill := OmniLight3D.new()
var _open := 1.0 ## how much of the lamp is not covered
var _near := 1.0 ## how far the lamp is turned down for rock close by

@onready var _walls: Node3D = $Walls


func _ready() -> void:
	for kind in LOOKS.size():
		var skin: ShaderMaterial = rock.duplicate()
		skin.set_shader_parameter("kind", kind)
		for key: String in LOOKS[kind]:
			skin.set_shader_parameter(key, LOOKS[kind][key])
		_walls.skins.append(skin)
	UiSuitLamp.even_out(_lamp)
	_lamp.spot_angle = 48.0
	_lamp.spot_angle_attenuation = 2.6
	_lamp.light_size = 0.03
	_lamp.shadow_bias = 0.08
	# The lamp sits near the eye, so every low step of a floor would be drawn round in black.
	_lamp.shadow_normal_bias = 3.0
	_lamp.shadow_enabled = true
	_lamp.visible = false
	add_child(_lamp)
	# What comes back from the walls round about.
	_spill.omni_range = 14.0
	_spill.omni_attenuation = 0.5
	_spill.light_specular = 0.0
	_spill.light_color = _lamp.light_color
	_lamp.add_child(_spill)


## Cuts the holes in the ground. Call once, before the first `set_view` of either scene.
func open(world: World) -> void:
	_world = world
	world.get_node("Ground").open_caves()
	_haze = (world.get_node("Haze") as MeshInstance3D).material_override


## Call every frame after moving this node to the camera, with the same numbers as
## `World.set_view` and after it.
func set_view(frame: int, x: float, y: float, z: float, seconds: float) -> void:
	surroundings = _walls.look(frame, x, y, z, seconds)
	# For `Look`: eyes open up in here whatever the hour outside.
	if _world and surroundings.has("darkness"):
		_world.surroundings["darkness"] = surroundings.darkness
	# The haze pass takes all air to be sunlit. `World.set_view` puts this back every frame.
	if _haze and surroundings.has("cave"):
		var sunny: Vector3 = _haze.get_shader_parameter("atmo_sun_color")
		_haze.set_shader_parameter("atmo_sun_color", sunny * sqrt(1.0 - surroundings.darkness))
	for id: int in _dressed.keys():
		if id not in surroundings.near:
			_dressed.erase(id)
	for id: int in surroundings.near:
		if id not in _dressed:
			_dressed[id] = _walls.describe(id)
			_dress(_walls.holder(id), _dressed[id])


## The suit's lamp: comes on by itself as it gets dark round someone on foot. Call after `set_view`.
## `covered` is a hand over its glass, for someone who would rather not be seen. `worn` is where the lamp sits in the scene and
## which way it points; without it, beside the camera.
func light_way(eyes: Basis, on_foot: bool, covered := false, worn: Variant = null) -> void:
	if worn is Transform3D:
		eyes = worn.basis
	var mine: bool = _dressed.get(surroundings.get("cave", -1), {}).get("kind", -1) == MINE
	var from := Vector2(0.25, 0.8) if mine else Vector2(0.1, 0.45)  # a cave's mouth has no lamps of its own
	var dark: float = smoothstep(from.x, from.y, surroundings.get("darkness", 0.0)) if on_foot else 0.0
	_open = move_toward(_open, COVERED if covered else 1.0, get_process_delta_time() * 4.0)
	dark *= _open
	_lamp.visible = dark > 0.0
	if dark > 0.0:
		var most := MINE_LAMP_NEAR if mine else LAMP_NEAR
		var kind: int = _dressed.get(surroundings.get("cave", -1), {}).get("kind", -1)
		var back := 1.0 if mine or kind < 0 else thrown_back(kind)
		_near = lerpf(turned_down(_walls.ahead(surroundings.get("cave", -1), -eyes.z, most), most, back), _near, exp(-get_process_delta_time() * 8.0))
	var bright := (MINE_LAMP if mine else LAMP) * _near
	_lamp.light_energy = bright * dark
	_spill.light_energy = bright * 0.06 * dark
	_lamp.global_transform = worn if worn is Transform3D else Transform3D(eyes, global_position + eyes * Vector3(0.14, 0.05, 0.0))


## True while it shines by itself, so that the one someone switches on is not added to it.
func is_lit() -> bool:
	return _lamp.visible


## How much of its light the lamp gives with rock `ahead` metres off, which throws `back` as much of it back as plain rock.
## Far off it makes up for half of how pale the rock is.
static func turned_down(ahead: float, most: float, back := 1.0) -> float:
	return lerpf(CLOSE, 1.0, minf(ahead / most, 1.0)) * lerpf(1.0 / back, 1.0 / sqrt(back), ahead / most)


## How many times as much light a kind of cave throws back as plain rock does, and never less than once.
static func thrown_back(kind: int) -> float:
	return maxf((LOOKS[kind].ground as Color).srgb_to_linear().get_luminance() / PLAIN, 1.0)


## A point in a cave's own frame as [x, y, z, moon].
func place(id: int, at: Vector3) -> Array:
	return _walls.place(id, at.x, at.y, at.z)


func holder(id: int) -> Node3D:
	return _walls.holder(id)


func _dress(holder_node: Node3D, about: Dictionary) -> void:
	if about.has("water"):
		_walls.skins[about.kind].set_shader_parameter("water_level", about.water_level)
		var pool := MeshInstance3D.new()
		pool.mesh = about.water
		pool.position.y = about.water_level - pool.mesh.get_aabb().position.y
		pool.material_override = water
		pool.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		holder_node.add_child(pool)
	_hang(holder_node, about)


## The safety line, with small green markers to feel your way out by.
func _hang(holder_node: Node3D, about: Dictionary) -> void:
	var points: PackedVector3Array = about.line
	if points.is_empty():
		return
	var day: PackedFloat32Array = about.line_day
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in points.size() - 1:
		_rod(st, points[i], points[i + 1], 0.006, day[i], day[i + 1])
	for i in points.size():
		_rod(st, points[i], points[i] - about.line_normals[i] * 0.18, 0.012, day[i], day[i])
	var cord := ShaderMaterial.new()
	cord.shader = line_shader
	cord.set_shader_parameter("cord", LINE)
	st.set_material(cord)
	var line := MeshInstance3D.new()
	line.mesh = st.commit()
	line.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	holder_node.add_child(line)

	var tag := BoxMesh.new()
	tag.size = Vector3(0.035, 0.05, 0.035)
	var lit := StandardMaterial3D.new()
	lit.albedo_color = MARKER
	lit.emission_enabled = true
	lit.emission = MARKER
	lit.emission_energy_multiplier = 0.9
	lit.disable_ambient_light = true
	tag.material = lit
	var tags := MultiMesh.new()
	tags.transform_format = MultiMesh.TRANSFORM_3D
	tags.mesh = tag
	tags.instance_count = about.markers.size()
	for k in about.markers.size():
		tags.set_instance_transform(k, Transform3D(Basis.IDENTITY, points[about.markers[k]]))
	var many := MultiMeshInstance3D.new()
	many.multimesh = tags
	many.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	holder_node.add_child(many)


func _rod(st: SurfaceTool, a: Vector3, b: Vector3, thick: float, day_a: float, day_b: float) -> void:
	var along := (b - a).normalized()
	var u := along.cross(Vector3.UP if absf(along.y) < 0.9 else Vector3.RIGHT).normalized()
	var v := along.cross(u)
	for k in 5:
		var p := u * cos(k * TAU / 5.0) + v * sin(k * TAU / 5.0)
		var q := u * cos((k + 1) * TAU / 5.0) + v * sin((k + 1) * TAU / 5.0)
		for corner: Array in [[a, p], [b, q], [a, q], [a, p], [b, p], [b, q]]:
			st.set_normal(corner[1])
			st.set_color(Color(day_a if corner[0] == a else day_b, 0.0, 0.0))
			st.add_vertex(corner[0] + corner[1] * thick)

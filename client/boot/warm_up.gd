class_name WarmUp
extends Node3D
## Gets the graphics card's programs, or shaders, made behind the curtain, a few in each frame. Otherwise the
## first look at a ship or a room waits for hundreds of them in a single frame, which takes many seconds.
##
## First it draws a few small shapes under every kind of light the game uses, because Godot prepares a loading model
## only for the effects it has seen in use. Later, `show_all` draws the real things themselves, once each.

## Drawn often enough for effects that use the frames before. After that only the curtain is drawn, so loading is not held up.
const FRAMES := 4
## Things shown in one frame, fewer while frames are slow, so that the curtain keeps moving.
const MOST := 8
const SLOW_MS := 40

var _drawn := 0
var _batch := 2
var _last := 0
var _things: Array[Node3D] = []  # still to be shown
var _now: Array[Node3D] = []


func _ready() -> void:
	Quality.shared().apply_to(get_viewport())
	var level := Quality.level("lighting")
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.tonemap_mode = Look.ALWAYS["tonemap_mode"]
	env.adjustment_enabled = true
	env.glow_enabled = true
	for key: String in Look.LIGHTING:
		env.set(key, Look.LIGHTING[key][level])
	env.sdfgi_enabled = level == 3
	env.volumetric_fog_enabled = Look.AIR_CELLS[Quality.level("effects")][0] > 0
	var holder := WorldEnvironment.new()
	holder.environment = env
	add_child(holder)
	var camera := Camera3D.new()
	camera.position.z = 4.0
	add_child(camera)
	camera.make_current()
	var plain := StandardMaterial3D.new()
	var clear := StandardMaterial3D.new()
	clear.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	clear.albedo_color.a = 0.5
	var skin := StandardMaterial3D.new()  # light that goes under a surface needs every shader made another way
	skin.subsurf_scatter_enabled = true
	skin.subsurf_scatter_strength = 0.2
	for m: Material in [plain, clear, skin, PlaceGlow.material(), PlaceGlow.fading(PlaceMaterials.get_material("window_warm")),
			PlaceMaterials.worn("wall_panel"), PlaceMaterials.worn("paint_white")]:
		var shape := MeshInstance3D.new()
		shape.mesh = BoxMesh.new()
		shape.material_override = m
		shape.position.x = get_child_count() * 1.2 - 3.0
		add_child(shape)
	var bulb := OmniLight3D.new()
	bulb.omni_shadow_mode = OmniLight3D.SHADOW_DUAL_PARABOLOID
	for l: Light3D in [DirectionalLight3D.new(), OmniLight3D.new(), bulb, SpotLight3D.new()]:
		l.shadow_enabled = true
		l.position = Vector3(0, 2, 2)
		add_child(l)
	var mirror := ReflectionProbe.new()
	mirror.size = Vector3.ONE * 10.0
	mirror.update_mode = ReflectionProbe.UPDATE_ALWAYS
	Mirrors.keep(mirror)
	add_child(mirror)


func _process(_dt: float) -> void:
	_drawn += 1
	for n in _now:
		n.queue_free()
	_now.clear()
	var ms := Time.get_ticks_msec() - _last
	_last += ms
	_batch = clampi(_batch * 2 if ms < SLOW_MS else _batch / 2, 2, MOST)
	for i in mini(_batch, _things.size()):
		_now.append(_things.pop_back())
		_now[-1].visible = true
		_now[-1].process_mode = PROCESS_MODE_INHERIT
	_draw(_drawn < FRAMES or not _now.is_empty())


func _exit_tree() -> void:
	_draw(true)


func _draw(on: bool) -> void:
	RenderingServer.viewport_set_disable_3d(get_viewport().get_viewport_rid(), not on)


func is_done() -> bool:
	return _drawn >= FRAMES and _things.is_empty() and _now.is_empty()


## Draws a mesh once in front of the camera, with the materials it wears in the game.
func show_mesh(mesh: Mesh, over: Material = null, by_surface: Array = []) -> void:
	var n := MeshInstance3D.new()
	n.mesh = mesh
	n.material_override = over
	for i in by_surface.size():
		n.set_surface_override_material(i, by_surface[i])
	n.position = -mesh.get_aabb().get_center()
	_later(n)


## The same for every mesh below a node that has been built, which is not changed.
func show_all(of: Node) -> void:
	for m: MeshInstance3D in of.find_children("*", "MeshInstance3D", true, false):
		if m.mesh:
			show_mesh(m.mesh, m.material_override, range(m.mesh.get_surface_count()).map(func(i: int) -> Material: return m.get_surface_override_material(i)))


## What decides which shader Godot makes for a material: what it does, not its colours or its pictures.
static func kind_of(m: Material) -> String:
	if m is ShaderMaterial:
		return (m as ShaderMaterial).shader.resource_path
	var out: PackedStringArray = []
	for p: Dictionary in m.get_property_list() if m else []:
		if p["usage"] & PROPERTY_USAGE_STORAGE and not p["name"].begins_with("resource_"):
			var v: Variant = m.get(p["name"])
			if p["type"] == TYPE_OBJECT:
				v = v != null
			if v is bool and v or v is int and v != 0:
				out.append("%s=%s" % [p["name"], v])
	return " ".join(out)


## The materials that other ships have and the Tern lacks, made from those of the Tern: some paint nothing on the
## mesh itself, and some have lights painted on. `has` holds the kinds there are, by `kind_of`, and is added to.
static func kin_of(m: Material, has: Dictionary) -> Array[Material]:
	var out: Array[Material] = []
	var plain := m.duplicate() as BaseMaterial3D if m is BaseMaterial3D else null
	if plain == null:
		return out
	plain.vertex_color_use_as_albedo = false
	var lit := plain.duplicate() as BaseMaterial3D
	lit.emission_enabled = true
	lit.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	lit.emission_texture = lit.albedo_texture
	var tinted := lit.duplicate() as BaseMaterial3D  # lights painted on, and other paint cut into the same skin
	tinted.vertex_color_use_as_albedo = true
	var others: Array[BaseMaterial3D] = [plain]
	if plain.normal_enabled and plain.cull_mode == BaseMaterial3D.CULL_DISABLED:
		others.append_array([lit, tinted])
	elif plain.detail_albedo:  # worn walls with paint on the mesh as well
		var painted := plain.duplicate() as BaseMaterial3D
		painted.vertex_color_use_as_albedo = true
		others.append(painted)
	if plain.cull_mode == BaseMaterial3D.CULL_DISABLED:  # the outside of a ship has backs, and its rooms wear the same without
		for two_sided: BaseMaterial3D in [m, plain]:
			var one_sided := two_sided.duplicate() as BaseMaterial3D
			one_sided.cull_mode = BaseMaterial3D.CULL_BACK
			others.append(one_sided)
	for other in others:
		var kind := kind_of(other)
		if not has.has(kind):
			has[kind] = true
			out.append(other)
	return out


## A ship's flames, glow, sparks and dust, which stay hidden in the game until the first take-off or landing.
func show_effects() -> void:
	var all := ShipVfx.new()
	add_child(all)
	var bare := Node3D.new()
	all.add_child(bare)
	all.setup(bare)
	all.process_mode = PROCESS_MODE_DISABLED
	for m: MultiMeshInstance3D in [all.plumes, all.shimmer]:
		m.multimesh.visible_instance_count = -1
	for n: Node3D in all.find_children("*", "GeometryInstance3D", true, false):
		if n is GPUParticles3D:
			n.emitting = true
		n.reparent(self, false)
		n.position = Vector3.ZERO
		_hide_until_shown(n)
	all.queue_free()


## A person, near enough for each of their levels of detail. `own_face`: as a player makes one, with a skin that takes any colour. `clothed`: in everyday clothes.
func show_person(body: String, wear: String, own_face := false, clothed := false) -> void:
	if not ClassDB.class_exists("PersonRig"):  # no Rust library, as in some tests
		return
	for far: float in [3.0, 15.0, 30.0]:
		var rig: Node3D = ClassDB.instantiate("PersonRig")
		_later(rig)  # first, because it asks where it stands
		if rig.set_look(body, wear, true):
			if own_face:
				load("res://character/person_look.gd").wear(rig, load("res://character/person_look.gd").plain())
			if clothed: # cloth, bare arms, leather, glass and a patch
				load("res://character/person_clothes.gd").wear(rig, "body_m", {"on": true, "worn": {"shirt": {"id": "tee", "colour": 0},
					"belt": {"id": "leather_belt", "colour": 0}, "eyewear": {"id": "tinted_glasses", "colour": 0}, "patch": {"id": "patch_ondra", "colour": 0}}})
			rig.set_motion(Vector3(0, -1, 4.0 - far), Basis(), Vector3.ZERO, 0, 0.0, 0.0)
		else:
			_things.erase(rig)
			rig.free()


func _later(n: Node3D) -> void:
	add_child(n)
	_hide_until_shown(n)


func _hide_until_shown(n: Node3D) -> void:
	n.visible = false
	n.process_mode = PROCESS_MODE_DISABLED
	_things.append(n)

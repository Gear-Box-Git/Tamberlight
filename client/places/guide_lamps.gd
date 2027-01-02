class_name GuideLamps
extends Node3D
## The lights that a tower means when it says "follow the lights". Small lamps that fly by themselves hang in two rows
## along the way to the pad, hangar or port you were given, with a ring of them round where you stop. Light runs along
## the rows the way you have to go, in or out. All of it is green, which nothing else at a port or in the sky is. crates/tl-sim/src/lamps.rs says where
## they hang, so that a ship between them meets nothing.

const GREEN := Color(0.04, 1.0, 0.36)
const SHADER := preload("guide_lamps.gdshader")
## Seconds until all of them are lit or out.
const SECONDS := 1.5
## Farther than this a lamp's body is smaller than its light, metres.
const BODY_SEEN := 250.0

static var _glow: ShaderMaterial
static var _flying: ArrayMesh
static var _lying: ArrayMesh

## Which way they show now, as `lamps` of Game.local_state() counts them. 0 for none.
var number := 0
## What hangs there now, or null. Its axes are those of the body that `way` names.
var hung: Node3D
var _lit := 0.0


## One for all of them: the world tells it what the air is like.
static func glow() -> ShaderMaterial:
	if _glow == null:
		_glow = ShaderMaterial.new()
		_glow.shader = SHADER
		_glow.render_priority = 2
	return _glow


## Puts out what was lit, and lights `way`, from Game.guide_lamps(), unless it is empty.
func change(to: int, way: Dictionary) -> void:
	number = to
	if hung:
		hung.queue_free()
		hung = null
	_lit = 0.0
	if not way.is_empty():
		hung = hang(way)
		add_child(hung)


## Call every frame with the shared game time, so that everyone aboard sees the same.
func run_to(seconds: float, dt: float) -> void:
	if hung:
		_lit = minf(_lit + dt / SECONDS, 1.0)
		glow().set_shader_parameter("lit", _lit)
		glow().set_shader_parameter("seconds", fposmod(seconds, 3600.0))


## The lamps of one way, as Game.guide_lamps() has it, in the axes of the body they hang by.
static func hang(way: Dictionary) -> Node3D:
	var out := Node3D.new()
	var rows: PackedVector3Array = way["rows"]
	var edge: PackedVector3Array = way["edge"]
	@warning_ignore("integer_division")
	var pairs := rows.size() / 2
	var lights := _copies(QuadMesh.new(), rows.size() + edge.size(), true)
	for i in rows.size():
		# Which pair it is, counted the way the light runs; how far along that is; and that it runs at all.
		@warning_ignore("integer_division")
		var pair := i / 2
		var nth := turn_of(pair, pairs, way["leaving"])
		lights.multimesh.set_instance_transform(i, Transform3D(Basis.IDENTITY, rows[i]))
		lights.multimesh.set_instance_color(i, GREEN)
		lights.multimesh.set_instance_custom_data(i, Color(nth, float(nth) / maxf(pairs, 1.0), 1.0, 0.0))
	for i in edge.size():
		var k := rows.size() + i
		lights.multimesh.set_instance_transform(k, Transform3D(Basis.IDENTITY, edge[i] + Vector3.UP * 0.1))
		lights.multimesh.set_instance_color(k, GREEN)
		lights.multimesh.set_instance_custom_data(k, Color(0, 0.0 if way["leaving"] else 1.0, 0.0, 0.0))
	lights.material_override = glow()
	lights.name = "Lights"
	out.add_child(lights)
	for of: Array in [["Flying", rows, flying()], ["Lying", edge, lying()]]:
		var at: PackedVector3Array = of[1]
		if at.is_empty():
			continue
		var bodies := _copies(of[2], at.size(), false)
		for i in at.size():
			bodies.multimesh.set_instance_transform(i, Transform3D(Basis.IDENTITY, at[i]))
		bodies.name = of[0]
		out.add_child(bodies)
	return out


## When the light gets to a pair of lamps, counted from where it starts. Pair 0 is the one at the pad.
static func turn_of(pair: int, pairs: int, leaving: bool) -> int:
	return pair if leaving else pairs - 1 - pair


static func _copies(mesh: Mesh, count: int, marked: bool) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = marked
	mm.use_custom_data = marked
	mm.mesh = mesh
	mm.instance_count = count
	var out := MultiMeshInstance3D.new()
	out.multimesh = mm
	out.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	out.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	out.extra_cull_margin = 200.0  # a far light is drawn larger than it is
	return out


## A lamp that flies: a lens between two caps, on four stubs with a nozzle each. 0.9 m across.
static func flying() -> ArrayMesh:
	if _flying == null:
		var parts := [[_drum(0.2, 0.2, 0.2), Vector3.ZERO, true], [_drum(0.16, 0.27, 0.1), Vector3(0, 0.15, 0), false], [_drum(0.27, 0.14, 0.18), Vector3(0, -0.19, 0), false]]
		for i in 4:
			var way := Vector3.RIGHT.rotated(Vector3.UP, TAU * (i + 0.5) / 4.0)
			parts.append([_bar(way), way * 0.28 - Vector3(0, 0.16, 0), false])
			parts.append([_drum(0.075, 0.095, 0.16), way * 0.38 - Vector3(0, 0.16, 0), false])
		_flying = _joined(parts)
	return _flying


## A lamp on the floor round a pad, low enough to roll over.
static func lying() -> ArrayMesh:
	if _lying == null:
		_lying = _joined([[_drum(0.14, 0.2, 0.05), Vector3.ZERO, false], [_drum(0.09, 0.11, 0.03), Vector3(0, 0.035, 0), true]])
	return _lying


static func _drum(top: float, bottom: float, tall: float) -> Mesh:
	var m := CylinderMesh.new()
	m.top_radius = top
	m.bottom_radius = bottom
	m.height = tall
	m.radial_segments = 16
	m.rings = 0
	return m


static func _bar(way: Vector3) -> Mesh:
	var m := BoxMesh.new()
	m.size = Vector3(0.05, 0.05, 0.05) + way.abs() * 0.18
	return m


## `parts` are a mesh, where it is and whether it is the lens.
static func _joined(parts: Array) -> ArrayMesh:
	var out := ArrayMesh.new()
	for lens: bool in [false, true]:
		var tool := SurfaceTool.new()
		for p: Array in parts:
			if p[2] == lens:
				tool.append_from(p[0], 0, Transform3D(Basis.IDENTITY, p[1]))
		tool.commit(out)
		var paint := StandardMaterial3D.new()
		paint.albedo_color = Color(0.7, 0.9, 0.78) if lens else Color(0.16, 0.16, 0.17)
		paint.metallic = 0.0 if lens else 0.5
		paint.roughness = 0.3 if lens else 0.55
		paint.emission_enabled = lens
		paint.emission = Color(0.35, 1.0, 0.6)
		paint.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_DITHER
		paint.distance_fade_min_distance = BODY_SEEN
		paint.distance_fade_max_distance = BODY_SEEN * 0.7
		out.surface_set_material(out.get_surface_count() - 1, paint)
	return out

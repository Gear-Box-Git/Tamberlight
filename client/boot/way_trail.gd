class_name WayTrail
extends MultiMeshInstance3D
## Small arrows on the floor along the way to the next step, running ahead from your feet.

const COLOUR := Color(0.45, 1.0, 0.7)
const MOST := 14
## Metres over the floor, so that it never sinks into one.
const OVER := 0.04

var _flow := 0.0


func _ready() -> void:
	top_level = true
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = _arrow()
	multimesh.instance_count = MOST
	multimesh.visible_instance_count = 0
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# It moves with the player, so no box round it would hold.
	custom_aabb = AABB(Vector3.ONE * -5000.0, Vector3.ONE * 10000.0)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	material_override = m


func _process(dt: float) -> void:
	_flow = fposmod(_flow + dt * 1.4, 4.0)


## `spots` as `Game.way_to` gives them, from `feet` on.
func show_way(spots: PackedVector3Array, feet: Vector3, up: Vector3) -> void:
	var n := mini(spots.size(), MOST)
	multimesh.visible_instance_count = n
	var last := feet
	for i in n:
		var ahead := spots[i + 1] - spots[i] if i + 1 < spots.size() else spots[i] - last
		if ahead.length() < 0.01 or absf(ahead.normalized().dot(up)) > 0.97:
			ahead = up.cross(Vector3.RIGHT if absf(up.x) < 0.9 else Vector3.BACK)
		multimesh.set_instance_transform(i, Transform3D(Basis.looking_at(ahead, up), spots[i] + up * OVER))
		# A brighter one runs along it, and the far end fades out.
		var lit := 0.32 + 0.4 * maxf(0.0, 1.0 - absf(fposmod(i - _flow + 2.0, 4.0) - 2.0))
		var fade := (1.0 - float(i) / MOST) * clampf(feet.distance_to(spots[i]) - 0.5, 0.0, 1.0)
		multimesh.set_instance_color(i, Color(COLOUR, lit * fade))
		last = spots[i]


## A flat chevron that points along -Z.
static func _arrow() -> ArrayMesh:
	var tip := [Vector3(0, 0, -0.2), Vector3(0.2, 0, 0.06), Vector3(0.2, 0, 0.18), Vector3(0, 0, -0.07), Vector3(-0.2, 0, 0.18), Vector3(-0.2, 0, 0.06)]
	var s := SurfaceTool.new()
	s.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i: int in [0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5]:
		s.add_vertex(tip[i])
	return s.commit()

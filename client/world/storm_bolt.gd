class_name StormBolt
extends MeshInstance3D
## One bolt of lightning at the edge of a storm, for the fraction of a second that it burns. Drawn in one piece, and not
## at all the rest of the time. `paint` needs the atmo_ values of world.gd, for the air in front of it.

const STEPS := 26
## Of the storm's height: where it comes out of the cloud, and how far back from its foot.
const HIGH := 0.42
const BACK := 0.22

var paint := ShaderMaterial.new()
var _id := -1


func _init() -> void:
	paint.shader = preload("storm_bolt.gdshader")
	material_override = paint
	cast_shadow = SHADOW_CASTING_SETTING_OFF
	gi_mode = GI_MODE_DISABLED
	visible = false


## `strike` is one of World.surroundings.strikes, and the rest as seen from the camera.
func show_strike(strike: Dictionary, up: Vector3, storm_at: Vector3, top: float) -> void:
	if strike.id != _id:
		_id = strike.id
		mesh = shape(_id, top)
	var back := storm_at - (strike.at as Vector3)
	back = (back - up * back.dot(up)).normalized()
	position = strike.at
	basis = Basis(up.cross(back), up, back)
	paint.set_shader_parameter("light", float(strike.light))
	visible = true


## Its foot is at nothing and it leans back along +Z into the cloud. Everybody sees the same one.
static func shape(id: int, top: float) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = id * 7919 + 13
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var high := Vector3(rng.randf_range(-0.06, 0.06), HIGH, BACK) * top
	var main := _way(rng, high, Vector3.ZERO, STEPS)
	_strip(st, main, 1.0, 1.0, 0.3)
	for i in 4:
		var k := rng.randi_range(4, STEPS - 8)
		var down := main[k] + Vector3(rng.randf_range(-0.07, 0.07), -rng.randf_range(0.04, 0.10), rng.randf_range(-0.04, 0.04)) * top
		down.y = maxf(down.y, 30.0)
		_strip(st, _way(rng, main[k], down, 9), 0.5, 0.0, 0.0)
	return st.commit()


## From a to b in so many crooked steps.
static func _way(rng: RandomNumberGenerator, a: Vector3, b: Vector3, steps: int) -> PackedVector3Array:
	var out := PackedVector3Array()
	var off := Vector3.ZERO
	var kink := a.distance_to(b) / steps * 0.55
	for i in steps + 1:
		var t := float(i) / steps
		out.append(a.lerp(b, t) + off * sin(t * PI))
		off += Vector3(rng.randfn(), rng.randfn() * 0.4, rng.randfn()) * kink
	return out


## The shader makes it as wide as it has to be. `UV` is which side, and how bright; the normal is the way along it. It comes
## out of the cloud over its first part `from`.
static func _strip(st: SurfaceTool, way: PackedVector3Array, bright: float, at_end: float, from: float) -> void:
	for i in way.size() - 1:
		var along := (way[i + 1] - way[i]).normalized()
		var near := _bright(float(i) / (way.size() - 1), at_end, from) * bright
		var far := _bright(float(i + 1) / (way.size() - 1), at_end, from) * bright
		for corner: Array in [[i, -1.0, near], [i + 1, -1.0, far], [i, 1.0, near], [i, 1.0, near], [i + 1, -1.0, far], [i + 1, 1.0, far]]:
			st.set_normal(along)
			st.set_uv(Vector2(corner[1], corner[2]))
			st.add_vertex(way[corner[0]])


static func _bright(t: float, at_end: float, from: float) -> float:
	return lerpf(1.0, at_end, t) * (smoothstep(0.0, from, t) if from > 0.0 else 1.0)

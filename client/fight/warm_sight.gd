## What a warm sight shows: people and animals glow through dust, smoke and dark. Walls still hide them, and nothing is
## drawn that the player's game was not already told of.
class_name WarmSight
extends RefCounted

## Warm things further off than this are lost in the noise, metres.
const REACHES := 400.0

var _lit: Array[GeometryInstance3D] = []
var _glow := ShaderMaterial.new()


func _init() -> void:
	var shader := Shader.new()
	# Over smoke and dust, which are drawn see-through, and out of the fog. Hidden only by what is solid.
	shader.code = """shader_type spatial;
render_mode unshaded, fog_disabled, depth_draw_never, cull_back, blend_mix;
void fragment() {
	float rim = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	ALBEDO = mix(vec3(0.95, 0.35, 0.08), vec3(1.0, 0.93, 0.72), rim);
	ALPHA = 0.95;
}
"""
	_glow.shader = shader
	_glow.render_priority = Material.RENDER_PRIORITY_MAX


## The meshes that glow now.
func shown() -> int:
	return _lit.size()


## `warm` are the nodes of everyone and everything with blood in it. Called every frame; `on` is whether the eye is at
## a warm sight.
func show(on: bool, warm: Array, from: Vector3) -> void:
	var now: Array[GeometryInstance3D] = []
	if on:
		for node: Node3D in warm:
			if not is_instance_valid(node) or node.global_position.distance_to(from) > REACHES:
				continue
			for mesh: GeometryInstance3D in node.find_children("*", "MeshInstance3D", true, false):
				if mesh.material_overlay == null or mesh.material_overlay == _glow:
					mesh.material_overlay = _glow
					now.append(mesh)
	for mesh in _lit:
		if is_instance_valid(mesh) and mesh not in now:
			mesh.material_overlay = null
	_lit = now

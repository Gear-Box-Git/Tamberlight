## The two soft layers under the armour, in each maker's own cloth. Both start from the game's shared meshes in
## assets/character: the pressure suit from the suit files, the skin suit from the body files.
class_name SuitLook
extends RefCounted

const SHADER := preload("res://gear/suit.gdshader")
## Dray & Sons made the shared suit, so it is worn as it comes.
## cloth, trim, weave, repeats across the texture, bump, tone, gloss, quilting
const PRESSURE := {
	"harrow": ["5f4a31", "4a2c1c", "canvas", 18.0, 0.8, 0.45, 0.0, 1.0], # Canvas 9
	"ostrell": ["34383b", "5d5641", "canvas", 34.0, 0.6, 0.25, 0.05, 0.0], # Field cloth 4
	"reefwright": ["5a4c42", "6e3d27", "leather", 14.0, 0.9, 0.35, 0.28, 0.0], # Second skin
	"calloway": ["191a20", "a4552e", "canvas", 48.0, 0.25, 0.12, 0.18, 0.0], # Travelling suit
}
## knit, side panels, warm line, cold line
const SKIN := {
	"harrow": ["4a3d2c", "2a211a", "b5812a", "a8a49a"], # Drip line
	"ostrell": ["44484b", "26292b", "5c1a16", "7d8186"], # Under grey
	"reefwright": ["8d8374", "4a4744", "8a4526", "c9c1b0"], # Inner skin
	"calloway": ["cbc2b2", "23222a", "a4552e", "d9d4c8"], # Silk line
}
const SKIN_PARTS := ["suit_knit", "suit_side", "line_red", "line_silver"]

static var _cache := {}


## Dress every suit mesh under `root` in `maker`'s cloth. Works on suit files and body files alike, and can be
## called again to change maker.
static func dress(root: Node, maker: String, dirt := 0.05) -> void:
	for mesh: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		for i in mesh.mesh.get_surface_count():
			var made := mesh.mesh.surface_get_material(i) as BaseMaterial3D
			if not made:
				continue
			if made.resource_name == "suit" and mesh.name in ["suit_pressure", "ankles", "gloves", "ring_neck"]:
				mesh.set_surface_override_material(i, _pressure(made, maker, snappedf(dirt, 0.05)) if PRESSURE.has(maker) else null)
			elif made.resource_name in SKIN_PARTS:
				mesh.set_surface_override_material(i, _skin(made, maker) if SKIN.has(maker) else null)


static func _pressure(made: BaseMaterial3D, maker: String, dirt: float) -> Material:
	var key := [made.albedo_texture, maker, dirt]
	if not _cache.has(key):
		var l: Array = PRESSURE[maker]
		var m := ShaderMaterial.new()
		m.shader = SHADER
		m.resource_name = "suit_" + maker
		m.set_shader_parameter("suit_colour", made.albedo_texture)
		m.set_shader_parameter("suit_normal", made.normal_texture)
		m.set_shader_parameter("suit_orm", made.roughness_texture)
		m.set_shader_parameter("weave", load(GearLook.TEX % l[2]))
		m.set_shader_parameter("cloth", Color(l[0] as String))
		m.set_shader_parameter("trim", Color(l[1] as String))
		var names := ["weave_scale", "bump", "tone", "gloss", "quilt"]
		for i in names.size():
			m.set_shader_parameter(names[i], l[3 + i])
		m.set_shader_parameter("dirt", dirt)
		_cache[key] = m
	return _cache[key]


static func _skin(made: BaseMaterial3D, maker: String) -> Material:
	var key := [made, maker]
	if not _cache.has(key):
		var m := made.duplicate() as BaseMaterial3D
		m.albedo_color = Color(SKIN[maker][SKIN_PARTS.find(made.resource_name)] as String)
		_cache[key] = m
	return _cache[key]

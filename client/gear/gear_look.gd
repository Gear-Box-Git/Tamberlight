## Dresses gear models. Models carry only material names; the looks live here.
class_name GearLook

const SHADER := preload("res://gear/gear.gdshader")
const TEX := "res://assets/gear/tex/%s.png"

## name: [texture, colour, metallic, roughness, repeats per metre, bump, tone, bare colour, bare metallic, paint slot]
## Paint slot 1 main, 2 second, 3 trim, 0 never repainted.
const LOOKS := {
	# bare and treated metal
	"steel": ["metal", "8d8f90", 1.0, 0.34, 7.0, 0.4, 0.10, "b9bbbc", 1.0, 0],
	"milled": ["brushed", "a3a29d", 1.0, 0.36, 9.0, 0.4, 0.16, "c4c3bf", 1.0, 0],
	"dark_steel": ["metal", "26282a", 0.75, 0.46, 7.0, 0.5, 0.14, "8b8c8c", 1.0, 0],
	"blued": ["metal", "15181f", 0.9, 0.27, 7.0, 0.3, 0.12, "7f8286", 1.0, 0],
	"bore": ["metal", "060606", 0.2, 0.8, 7.0, 0.2, 0.2, "060606", 0.0, 0],
	"brass": ["metal", "a5733c", 1.0, 0.34, 6.0, 0.3, 0.10, "c9a666", 1.0, 0],
	"copper": ["metal", "a4552e", 1.0, 0.30, 7.0, 0.4, 0.22, "d08a5f", 1.0, 0],
	"coil": ["brushed", "b4602c", 1.0, 0.34, 40.0, 0.8, 0.25, "d08a5f", 1.0, 0],
	"heat_tint": ["metal", "77588a", 1.0, 0.28, 5.0, 0.3, 0.60, "c09a56", 1.0, 0],
	"engraved": ["metal", "c3c1ba", 1.0, 0.27, 30.0, 1.6, 0.25, "dedcd6", 1.0, 0],
	# painted and coated
	"ostrell_grey": ["polymer", "63676b", 0.15, 0.56, 19.8, 0.27, 0.22, "a5a7a8", 0.9, 1],
	"ostrell_dark": ["polymer", "2f3234", 0.05, 0.62, 19.8, 0.36, 0.22, "77797a", 0.5, 2],
	"harrow_yellow": ["metal", "b5812a", 0.10, 0.52, 5.0, 0.6, 0.30, "8a8680", 0.9, 1],
	"harrow_grey": ["metal", "85847e", 0.35, 0.50, 5.0, 0.6, 0.25, "b0afa9", 1.0, 2],
	"dray_white": ["polymer", "dcd5ca", 0.0, 0.46, 15.4, 0.18, 0.14, "8e8f8d", 0.8, 1],
	"dray_green": ["polymer", "1f4a38", 0.0, 0.48, 15.4, 0.18, 0.18, "8e8f8d", 0.8, 2],
	"dray_grey": ["polymer", "6b6a66", 0.0, 0.58, 17.6, 0.32, 0.20, "97978f", 0.4, 2],
	"dray_olive": ["polymer", "4c5140", 0.0, 0.62, 17.6, 0.36, 0.20, "7c7f6e", 0.0, 2],
	"dray_orange": ["polymer", "b9502a", 0.0, 0.48, 15.4, 0.18, 0.15, "8e8f8d", 0.6, 3],
	"volt_black": ["polymer", "1b1a1a", 0.10, 0.38, 19.8, 0.18, 0.25, "5a5a5a", 0.4, 1],
	"volt_red": ["polymer", "8a1515", 0.10, 0.36, 19.8, 0.14, 0.15, "9a9a9a", 0.8, 3],
	"volt_yellow": ["polymer", "d2a62a", 0.0, 0.42, 19.8, 0.14, 0.15, "9a9a9a", 0.8, 3],
	"volt_alloy": ["brushed", "7d8186", 1.0, 0.36, 9.0, 0.4, 0.14, "c0c2c4", 1.0, 2],
	"cal_ivory": ["polymer", "ebe0cd", 0.0, 0.16, 11.0, 0.05, 0.06, "a2683d", 1.0, 1],
	"cal_black": ["polymer", "0d0c0c", 0.0, 0.18, 11.0, 0.05, 0.10, "a2683d", 1.0, 2],
	"patch_orange": ["metal", "a9612f", 0.10, 0.60, 5.0, 0.7, 0.40, "7c7772", 0.9, 1],
	"patch_green": ["metal", "62714f", 0.10, 0.62, 5.0, 0.7, 0.40, "7c7772", 0.9, 2],
	"patch_cream": ["metal", "c9bfab", 0.05, 0.60, 5.0, 0.7, 0.35, "7c7772", 0.9, 3],
	# grown
	"reef_bone": ["ceramic", "bdb6a6", 0.0, 0.42, 9.0, 0.8, 0.25, "e2dccf", 0.0, 1],
	"reef_dark": ["ceramic", "4a4744", 0.0, 0.42, 9.0, 1.0, 0.30, "7a746c", 0.0, 2],
	"reef_amber": ["ceramic", "4e1a06", 0.0, 0.10, 14.0, 0.15, 0.95, "a8551a", 0.0, 0],
	"reef_copper": ["leather", "6e3d27", 0.45, 0.45, 9.0, 0.8, 0.35, "a5643f", 0.6, 3],
	# wood, cloth, rubber, glass
	"walnut": ["wood", "46281a", 0.0, 0.46, 3.2, 0.18, 0.60, "7a5238", 0.0, 0],
	"walnut_gloss": ["wood", "4a2817", 0.0, 0.16, 3.2, 0.05, 0.65, "7a5238", 0.0, 0],
	"plank": ["wood", "6b4c31", 0.0, 0.70, 2.6, 0.35, 0.60, "94754f", 0.0, 0],
	"leather": ["leather", "4f2c1a", 0.0, 0.52, 14.0, 0.8, 0.40, "8a5c3b", 0.0, 0],
	"leather_dark": ["leather", "2a1b14", 0.0, 0.56, 14.0, 0.8, 0.40, "6a4a36", 0.0, 0],
	"cord": ["canvas", "57523f", 0.0, 0.86, 30.0, 1.0, 0.40, "7a745e", 0.0, 0],
	"canvas_tan": ["canvas", "7a5a35", 0.0, 0.88, 7.0, 1.0, 0.45, "a58359", 0.0, 2],
	"canvas_olive": ["canvas", "5d5641", 0.0, 0.88, 7.0, 1.0, 0.40, "877e64", 0.0, 2],
	"canvas_grey": ["canvas", "8f9392", 0.0, 0.84, 7.0, 0.9, 0.30, "b0b3b1", 0.0, 2],
	"canvas_ivory": ["canvas", "b9b0a0", 0.0, 0.84, 7.0, 0.8, 0.25, "d4ccbd", 0.0, 2],
	"skin_cloth": ["canvas", "35383b", 0.0, 0.82, 12.0, 0.7, 0.30, "55585b", 0.0, 0],
	"tape": ["canvas", "6b6963", 0.0, 0.70, 16.0, 0.6, 0.35, "8e8c86", 0.0, 0],
	"rubber": ["polymer", "161616", 0.0, 0.78, 19.8, 0.36, 0.30, "2e2e2e", 0.0, 0],
	"glass": ["polymer", "05070a", 0.0, 0.05, 4.0, 0.00, 0.0, "05070a", 0.0, 0],
	"visor": ["polymer", "0a0c10", 0.6, 0.06, 4.0, 0.00, 0.0, "0a0c10", 0.6, 0],
	"visor_gold": ["polymer", "7a4520", 1.0, 0.09, 4.0, 0.00, 0.0, "7a4520", 1.0, 0],
	"visor_blue": ["polymer", "2c4f94", 1.0, 0.08, 4.0, 0.00, 0.0, "101a35", 0.8, 0],
	"kraft": ["canvas", "8f6a42", 0.0, 0.88, 9.0, 0.3, 0.28, "b08a5c", 0.0, 0],
	"paper": ["canvas", "c9bfa3", 0.0, 0.90, 9.0, 0.4, 0.30, "c9bfa3", 0.0, 0],
	"ink": ["polymer", "1a1917", 0.0, 0.70, 9.0, 0.00, 0.10, "1a1917", 0.0, 0],
	"ink_pale": ["polymer", "cfcdc6", 0.0, 0.60, 9.0, 0.00, 0.10, "cfcdc6", 0.0, 0],
	"warn_red": ["polymer", "8e221a", 0.0, 0.42, 19.8, 0.09, 0.15, "8e8f8d", 0.8, 0],
	"reflective": ["canvas", "b8babb", 0.2, 0.40, 14.0, 0.4, 0.15, "d0d2d2", 0.0, 0],
	# lit
	"screen": ["polymer", "0c1618", 0.0, 0.12, 4.0, 0.00, 0.0, "0c1618", 0.0, 0],
	"readout": ["polymer", "d5e9ea", 0.0, 0.4, 4.0, 0.00, 0.0, "d5e9ea", 0.0, 0],
	"lamp": ["polymer", "fff3dc", 0.0, 0.2, 4.0, 0.00, 0.0, "fff3dc", 0.0, 0],
	"lamp_red": ["polymer", "ff3a1c", 0.0, 0.2, 4.0, 0.00, 0.0, "ff3a1c", 0.0, 0],
}
const GLOW := {"readout": 1.6, "lamp": 5.0, "lamp_red": 3.0}

static var _cache := {}


## Give every surface under `root` its look. `paint` holds up to three colours: main, second, trim.
static func dress(root: Node, paint: Array[Color] = [], wear := 0.3, dirt := 0.05) -> void:
	for mesh: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		for i in mesh.mesh.get_surface_count():
			var mat := mesh.mesh.surface_get_material(i)
			if mat:
				mesh.set_surface_override_material(i, surface(mat.resource_name, paint, wear, dirt))


static func surface(look: String, paint: Array[Color], wear: float, dirt: float) -> ShaderMaterial:
	if not LOOKS.has(look):
		push_error("gear: no look called '%s'" % look)
		look = "steel"
	var l: Array = LOOKS[look]
	var colour := Color(l[1] as String)
	if l[9] > 0 and l[9] <= paint.size():
		colour = paint[l[9] - 1]
	# Share materials between identical pieces so a crowd costs few draw changes.
	var key := [look, colour, snappedf(wear, 0.05), snappedf(dirt, 0.05)]
	if _cache.has(key):
		return _cache[key]
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.resource_name = look
	m.set_shader_parameter("detail", load(TEX % l[0]))
	m.set_shader_parameter("base", colour)
	m.set_shader_parameter("metallic", l[2])
	m.set_shader_parameter("roughness", l[3])
	m.set_shader_parameter("scale", l[4])
	m.set_shader_parameter("bump", l[5])
	m.set_shader_parameter("tone", l[6])
	m.set_shader_parameter("bare", Color(l[7] as String))
	m.set_shader_parameter("bare_metallic", l[8])
	m.set_shader_parameter("wear", key[2])
	m.set_shader_parameter("dirt", key[3])
	if GLOW.has(look):
		m.set_shader_parameter("glow", colour)
		m.set_shader_parameter("glow_energy", GLOW[look])
	_cache[key] = m
	return m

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
	"pane": ["polymer", "9fc4e8", 0.0, 0.05, 4.0, 0.00, 0.0, "9fc4e8", 0.0, 0], # looked through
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
const PANE := preload("res://gear/gear_pane.gdshader")
const GLOW := {"readout": 1.6, "lamp": 5.0, "lamp_red": 3.0}

const NUMBERED := preload("res://gear/gear_number.gdshader")
const DIGITS := "res://assets/gear/tex/digits.png"
## Where a number goes, clear of labels, straps and valves: how tall in metres, then the middle as a share of the part's own box, from
## its left and bottom as someone facing it sees them. A reefwright's light pack has no room for one.
const PACK_NUMBERS := {
	"harrow_light": [0.055, 0.33, 0.40], "harrow_medium": [0.042, 0.385, 0.195], "harrow_heavy": [0.05, 0.5, 0.82],
	"ostrell_light": [0.045, 0.5, 0.84], "ostrell_medium": [0.05, 0.5, 0.865], "ostrell_heavy": [0.055, 0.5, 0.82], "ostrell_powered": [0.06, 0.5, 0.17],
	"reefwright_medium": [0.10, 0.5, 0.5], "reefwright_heavy": [0.06, 0.77, 0.36],
	"calloway_light": [0.045, 0.5, 0.5], "calloway_medium": [0.065, 0.5, 0.47], "calloway_heavy": [0.08, 0.5, 0.42],
	"dray_light": [0.06, 0.5, 0.10], "dray_medium": [0.07, 0.5, 0.10], "dray_heavy": [0.08, 0.5, 0.215],
}
const CHEST_NUMBERS := {
	"harrow_light": [0.035, 0.5, 0.51], "harrow_medium": [0.035, 0.5, 0.52], "harrow_heavy": [0.04, 0.5, 0.60],
	"ostrell_light": [0.03, 0.63, 0.53], "ostrell_medium": [0.045, 0.65, 0.52], "ostrell_heavy": [0.04, 0.65, 0.60], "ostrell_powered": [0.04, 0.80, 0.61],
	"reefwright_light": [0.045, 0.23, 0.50], "reefwright_medium": [0.045, 0.23, 0.50], "reefwright_heavy": [0.045, 0.23, 0.55],
	"calloway_light": [0.045, 0.70, 0.38], "calloway_medium": [0.05, 0.71, 0.38], "calloway_heavy": [0.06, 0.71, 0.38],
	"dray_light": [0.05, 0.5, 0.48], "dray_medium": [0.05, 0.5, 0.48], "dray_heavy": [0.05, 0.5, 0.50],
}
const SHOULDER_NUMBER := [0.035, 0.5, 0.5]

## The part a patch is on, where that is not the shoulder.
const PATCH_PARTS := {"calloway_heavy": "upper_arm_l"}
## Shoulders whose largest flat piece is a poor place for a patch: [the way it faces, its middle, how wide].
const PATCH_PLACES := {
	# The plate under the lames, which are too narrow.
	"calloway_heavy": [Vector3.LEFT, Vector3(-0.112, -0.170, 0.0), 0.054],
	# Above the raised number.
	"ostrell_powered": [Vector3(-0.8485, 0.5292, 0.0), Vector3(-0.151, 0.054, -0.013), 0.060],
}

static var _cache := {}


## Give every surface of `root` and under it its look. `paint` holds up to three colours: main, second, trim.
## A clear one leaves the maker's own.
static func dress(root: Node, paint: Array[Color] = [], wear := 0.3, dirt := 0.05) -> void:
	for mesh: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false) + ([root] if root is MeshInstance3D else []):
		for i in mesh.mesh.get_surface_count():
			var mat := mesh.mesh.surface_get_material(i)
			if mat:
				var paper := PrintPaper.is_print(mat.resource_name)
				mesh.set_surface_override_material(i, PrintPaper.material(mat.resource_name) if paper else surface(mat.resource_name, paint, wear, dirt))


## Paint a number from 0 to 999 on this part of a piece that is already dressed, if that part carries one, and what
## the wearer earned by teaching: a patch in place of the number on the left shoulder, and the stripes of a scheme.
static func number(part: Node3D, slot: String, value: int, maker: String, weight: String, looks := []) -> void:
	var scheme := EarnedLooks.one(looks, "paint")
	var pattern := EarnedLooks.pattern(scheme, slot, part.name)
	var patch := EarnedLooks.one(looks, "patch") if slot == "arms" and part.name == PATCH_PARTS.get("%s_%s" % [maker, weight], "shoulder_l") else ""
	var where := []
	var side := Vector3.BACK
	var set_name := "%s_%s" % [maker, weight]
	match "%s/%s" % [slot, part.name]:
		"pack/chest":
			where = PACK_NUMBERS.get(set_name, [])
		"chest/chest":
			where = CHEST_NUMBERS.get(set_name, [])
			side = Vector3.FORWARD
		"arms/shoulder_l", "arms/shoulder_r":
			where = SHOULDER_NUMBER
			side = Vector3.LEFT if part.name.ends_with("_l") else Vector3.RIGHT
	var numbered := not where.is_empty() and value >= 0 and patch == ""
	if not numbered and patch == "" and pattern == 0:
		return
	if where.is_empty():
		where = [0.0, 0.5, 0.5]
	var meshes := part.find_children("*", "MeshInstance3D", true, false)
	if part is MeshInstance3D:
		meshes.append(part)
	var box := AABB()
	for m: MeshInstance3D in meshes:
		box = m.get_aabb() if box.size == Vector3.ZERO else box.merge(m.get_aabb())
	# Across is what lies to the right of someone facing it.
	var across := Vector3.UP.cross(side)
	var spot: Vector3 = box.get_center() + across * (where[1] - 0.5) * absf(across.dot(box.size)) + Vector3.UP * (where[2] - 0.5) * box.size.y
	var up := Vector3.UP
	var wide := 0.0
	if patch:
		var flat: Array = PATCH_PLACES.get(set_name, _flattest(part, meshes, side))
		side = flat[0]
		spot = flat[1]
		wide = flat[2]
		up = side.cross(Vector3.UP.cross(side).normalized())
	# Light figures on dark armour and dark on light, one colour for the whole number.
	var biggest := 0
	var under := Color.WHITE
	for m: MeshInstance3D in meshes:
		for i in m.mesh.get_surface_count():
			var n: int = m.mesh.surface_get_array_len(i)
			if n > biggest and LOOKS[m.mesh.surface_get_material(i).resource_name][9] > 0:
				biggest = n
				under = (m.get_surface_override_material(i) as ShaderMaterial).get_shader_parameter("base")
	# The fruit in a heavy reefwright pack is darker than the bone round it.
	if slot == "pack" and set_name == "reefwright_heavy":
		under = Color.BLACK
	var ink := Color("16181a") if under.get_luminance() > 0.22 else Color("e6e2d8")
	for m: MeshInstance3D in meshes:
		for i in m.mesh.get_surface_count():
			var plain := m.get_surface_override_material(i) as ShaderMaterial
			if plain.shader != SHADER:
				continue
			var striped := pattern if LOOKS[plain.resource_name][9] == 1 else 0
			var key := [plain, part.name, slot, value if numbered else -1, box, ink, striped, scheme, patch]
			if not _cache.has(key):
				var mat := plain.duplicate() as ShaderMaterial
				var text := str(value) if numbered else "0"
				mat.shader = NUMBERED
				mat.set_shader_parameter("digits", load(DIGITS))
				mat.set_shader_parameter("figures", Vector3i(int(text[0]), int(text[1]) if text.length() > 1 else 0, int(text[2]) if text.length() > 2 else 0))
				mat.set_shader_parameter("count", text.length() if numbered else 0)
				mat.set_shader_parameter("pattern", striped)
				if striped:
					mat.set_shader_parameter("stripe", EarnedLooks.stripe(scheme))
				if patch:
					mat.set_shader_parameter("patch", load(EarnedLooks.FILES % patch + ".png"))
					mat.set_shader_parameter("patch_wide", wide)
				mat.set_shader_parameter("spot", spot)
				mat.set_shader_parameter("side", side)
				mat.set_shader_parameter("up", up)
				mat.set_shader_parameter("tall", where[0])
				mat.set_shader_parameter("ink", ink)
				_cache[key] = mat
			m.set_surface_override_material(i, _cache[key])


## Where on a shoulder a patch lies best: [the way it faces, its middle, how wide it may be]. The largest nearly flat
## piece of painted surface that faces outwards.
static func _flattest(part: Node3D, meshes: Array, out: Vector3) -> Array:
	var from: String = part.scene_file_path if part.scene_file_path else str(meshes[0].mesh.get_rid().get_id())
	var key := ["flat", from, out]
	if _cache.has(key):
		return _cache[key]
	var faces: Array[Vector3] = []
	var middles: Array[Vector3] = []
	var sizes: Array[float] = []
	for m: MeshInstance3D in meshes:
		for i in m.mesh.get_surface_count():
			if LOOKS[m.mesh.surface_get_material(i).resource_name][9] == 0:
				continue
			var arrays := m.mesh.surface_get_arrays(i)
			var at: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			for t in range(0, index.size(), 3):
				var a := at[index[t]]
				var n := (at[index[t + 2]] - a).cross(at[index[t + 1]] - a)
				if n.length() > 1e-8 and n.normalized().dot(out) > 0.2:
					faces.append(n.normalized())
					middles.append((a + at[index[t + 1]] + at[index[t + 2]]) / 3.0)
					sizes.append(n.length() * 0.5)
	var best := [out, Vector3.ZERO, 0.0]
	var most := 0.0
	for tilt: float in [0.0, 0.3, 0.6, 0.9, 1.1]:
		for turn: float in [-0.35, 0.0, 0.35]:
			var way := out.rotated(Vector3.UP, turn)
			way = (way * cos(tilt) + Vector3.UP * sin(tilt)).normalized()
			# By depth, 12 mm at a time, because plates often lie one over the other.
			var layers := {}
			for f in faces.size():
				if faces[f].dot(way) > 0.93:
					var layer := floori(middles[f].dot(way) / 0.012)
					for l: int in [layer, layer + 1]:
						var sum: Array = layers.get_or_add(l, [0.0, Vector3.ZERO])
						sum[0] += sizes[f]
						sum[1] += middles[f] * sizes[f]
			for l: int in layers:
				var area: float = layers[l][0]
				# Seen from the side is better than from above.
				if area * (0.4 + way.dot(out)) > most:
					most = area * (0.4 + way.dot(out))
					best = [way, layers[l][1] / area, clampf(sqrt(area) * 0.95, 0.04, 0.075)]
	_cache[key] = best
	return best


## The three colours as the server sends them: `[r, g, b]` from 0 to 255, or null for the maker's own.
## A fourth carries how worn the paint is, from 0 to 1, in its red.
static func paint_from(sent: Dictionary) -> Array[Color]:
	var out: Array[Color] = []
	for c: Variant in sent.get("colours", []):
		out.append(Color8(c[0], c[1], c[2]) if c != null else Color.TRANSPARENT)
	if sent.get("wear", 0) > 0 and out.size() == 3:
		out.append(Color(float(sent["wear"]) / 100.0, 0.0, 0.0, 0.0))
	return out


## The number sent with them, or -1 for none.
static func number_from(sent: Dictionary) -> int:
	return sent["number"] if sent.get("number") != null else -1


static func surface(look: String, paint: Array[Color], wear: float, dirt: float) -> ShaderMaterial:
	if not LOOKS.has(look):
		push_error("gear: no look called '%s'" % look)
		look = "steel"
	var l: Array = LOOKS[look]
	var colour := Color(l[1] as String)
	if l[9] > 0 and l[9] <= paint.size() and paint[l[9] - 1].a > 0:
		colour = paint[l[9] - 1]
	# Worn paint shows on what is painted, over whatever the piece has been through.
	if l[9] > 0 and paint.size() > 3:
		wear = minf(wear + paint[3].r, 1.0)
	# Share materials between identical pieces so a crowd costs few draw changes.
	var key := [look, colour, snappedf(wear, 0.05), snappedf(dirt, 0.05)]
	if _cache.has(key):
		return _cache[key]
	var m := ShaderMaterial.new()
	m.shader = PANE if look == "pane" else SHADER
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

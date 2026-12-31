class_name PrintPaper
## The materials for printed paper: posters, notices, labels, book spines. Ships and places name them in their
## models as "print_<set>" and "print_shadow", and every copy shares the one made here, so a set is loaded once.
## The sheets themselves are drawn by art/print.

const DIR := "res://assets/print/"
const SHADOW := "print_shadow"
## How dark the shadow behind a sheet is at its darkest.
const DARK := 0.5

static var _made: Dictionary[String, StandardMaterial3D] = {}


static func is_print(name: String) -> bool:
	return name.begins_with("print_")


## Null, with an error, when there is no such set.
static func material(name: String) -> StandardMaterial3D:
	if _made.has(name):
		return _made[name]
	var m := StandardMaterial3D.new()
	m.resource_name = name
	if name == SHADOW:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_texture = _fade()
		m.texture_repeat = false
		m.render_priority = -1          # under any other see-through thing at the same spot
	else:
		var path := DIR + name.trim_prefix("print_") + ".png"
		if not ResourceLoader.exists(path):
			push_error("No printed sheets for '%s': %s is missing. Run python -m art.print.build" % [name, path])
			return null
		m.albedo_texture = load(path)
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		m.texture_repeat = false
		m.roughness = 0.85
		m.metallic_specular = 0.3
	_made[name] = m
	return m


## Clear on the left, dark on the right, and gentle at both ends.
static func _fade() -> GradientTexture1D:
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.25, 0.5, 0.75, 1.0])
	g.colors = PackedColorArray([Color(0, 0, 0, 0), Color(0, 0, 0, DARK * 0.10), Color(0, 0, 0, DARK * 0.4), Color(0, 0, 0, DARK * 0.8), Color(0, 0, 0, DARK)])
	var t := GradientTexture1D.new()
	t.width = 64
	t.gradient = g
	return t

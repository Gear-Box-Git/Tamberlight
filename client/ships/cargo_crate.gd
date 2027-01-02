class_name CargoCrate
extends Node3D
## A crate, parcel or sack of goods at the server's size, standing on its origin with its front towards -Z.
##   var crate := CargoCrate.create("cold_medicine", "Cold medicine")
##   crate.set_strapped(true)
## Goods with a folder of their own in assets/cargo use that model. The rest come in the crate made by art/ships/crate.

const FOLDER := "res://assets/cargo"
const FONT := preload("res://assets/fonts/BarlowCondensed-SemiBold.ttf")
## Outside of a full crate in metres, where it is not the usual one. The same as crate_edge_m in data/goods; a test compares them.
const USUAL_EDGE := 0.6
const EDGES: Dictionary[String, float] = {
	"blood_plasma": 0.4, "ceramic": 0.8, "core_ice": 0.8, "drinking_water": 0.8, "evidence_boxes": 0.4,
	"film_reels": 0.4, "fine_steel": 0.8, "fuses": 0.4, "hull_plate": 0.8, "metal_ore": 0.8,
	"ondra_fuel": 0.8, "ondra_gas": 0.8,
	"parcel": 0.4, "reactor_part": 0.8, "resin": 0.8, "rich_ore": 0.8, "scrap": 0.8, "ship_parts": 0.8,
	"stolen_plate": 0.8, "vaccine": 0.4,
}
## Freight, sold by the tonne. Its goods end in this.
const FREIGHT := "_tonne"
const FREIGHT_EDGE := 1.2
const COLOURS: Array[String] = ["green", "green", "orange", "green", "white"]
const FAR := 18.0
## Middle of a bar to the middle of the palm.
const PALM := 0.02
const LABEL_FAR := 12.0

## Edge of the crate in metres.
var edge: float
var strapped := false
var _straps: Array[Node3D] = []
var _labels: Array[Label3D] = []
var _hands := {}


static func edge_of(good: String) -> float:
	return FREIGHT_EDGE if good.ends_with(FREIGHT) else EDGES.get(good, USUAL_EDGE)


## The same goods always come in the same colour. label: words on the paper, or made from the good's key.
static func create(good: String, label := "") -> CargoCrate:
	var c := CargoCrate.new()
	c.edge = edge_of(good)
	var model := good if ResourceLoader.exists("%s/%s/%s_out_lod0.glb" % [FOLDER, good, good]) else "crate"
	var stem := "%s/%s/%s" % [FOLDER, model, model]
	var about: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(stem + ".json"))
	var size: float = c.edge / float(about.edge)
	c._load_levels(stem, "crate_" + COLOURS[absi(good.hash()) % COLOURS.size()] if model == "crate" else "", size)
	for side: String in about.hands:
		var h: Dictionary = about.hands[side]
		var at := _vector(h.pos) * size
		var palm := Vector3.RIGHT * -signf(at.x)
		# across the bar, as near to straight ahead as a hand can hold it
		var fingers := Vector3.FORWARD if absf(h.bar[1]) > 0.5 else Vector3(0, -0.6, -0.8)
		c._hands[side] = Transform3D(Basis(-palm.cross(-fingers), -palm, -fingers), at - palm * PALM)
	for l: Dictionary in about.labels:
		c._add_label(l, size)
	c.set_label(label if label else good.trim_suffix(FREIGHT).replace("_", " ").capitalize())
	c.set_strapped(false)
	return c


## Show the straps that hold it to the floor.
func set_strapped(on: bool) -> void:
	strapped = on
	for s in _straps:
		s.visible = on


func set_label(text: String) -> void:
	for l in _labels:
		l.text = text


## Where a hand takes hold, in the crate's own space. side: "left" (at -X) or "right", for someone facing its back.
## Laid out as the body rig's set_hands wants it: -Z along the fingers, -Y out of the palm.
func hand(side: String) -> Transform3D:
	return _hands[side]


func _load_levels(stem: String, coloured: String, size: float) -> void:
	var levels := 2 if ResourceLoader.exists(stem + "_out_lod1.glb") else 1
	for level in levels:
		var n := (load("%s_out_lod%d.glb" % [stem, level]) as PackedScene).instantiate() as Node3D
		n.name = "Level%d" % level
		n.scale = Vector3.ONE * size
		add_child(n)
		if coloured == "":
			GearLook.dress(n)
		for g: GeometryInstance3D in n.find_children("*", "GeometryInstance3D", true, false):
			if g.name == "straps":
				_straps.append(g)
			elif g.name.begins_with("crate_") and g.name != coloured:
				g.free()
				continue
			if level == 1:
				g.visibility_range_begin = FAR
			elif levels == 2:
				g.visibility_range_end = FAR


func _add_label(about: Dictionary, size: float) -> void:
	var l := Label3D.new()
	var wide: float = about.size[0] * size * 0.9
	l.font = FONT
	l.font_size = 48
	l.outline_size = 0
	l.pixel_size = float(about.size[1]) * size * 0.4 / 58.0           # two lines fit
	l.width = wide / l.pixel_size
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.line_spacing = -8.0
	l.modulate = Color("2a2723")
	l.shaded = true
	l.alpha_cut = Label3D.ALPHA_CUT_DISCARD
	l.double_sided = false
	l.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	l.visibility_range_end = LABEL_FAR
	var out := _vector(about.faces)
	l.transform = Transform3D(Basis.looking_at(-out, Vector3.FORWARD if absf(out.y) > 0.9 else Vector3.UP), _vector(about.pos) * size + out * 0.002)
	add_child(l)
	_labels.append(l)


static func _vector(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

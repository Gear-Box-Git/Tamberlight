## A place that holds things, on the gear screen: its name, how full it is, and a tile for each thing. Drop things anywhere on it.
class_name KitBox
extends PanelContainer

var tiles: HFlowContainer
var nook: Variant
var drops: Object
var _title: Label
var _said: Label
var _bar: UiBar
var _none: Label


static func make(name: String, to: Variant, screen: Object, empty := "Nothing") -> KitBox:
	var b := KitBox.new()
	b.nook = to
	b.drops = screen
	b.mouse_filter = Control.MOUSE_FILTER_STOP
	b.add_theme_stylebox_override("panel", UiStyle.box(Color.TRANSPARENT, Color.TRANSPARENT, 0, 0))
	var v := UiKit.vbox(7)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(v)
	var h := UiKit.hbox(12)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(h)
	b._title = UiKit.label(name, "Heading")
	b._title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b._title.clip_text = true
	b._title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	h.add_child(b._title)
	b._said = UiKit.label("")
	h.add_child(b._said)
	b._bar = UiBar.make(0, true)
	b._bar.visible = false
	v.add_child(b._bar)
	b.tiles = HFlowContainer.new()
	b.tiles.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.tiles.add_theme_constant_override("h_separation", 6)
	b.tiles.add_theme_constant_override("v_separation", 6)
	v.add_child(b.tiles)
	b._none = UiKit.wrapped(empty, "Quiet")
	v.add_child(b._none)
	return b


func say(words: String, share := -1.0, tone := "") -> void:
	_said.text = words
	if tone != "":
		_said.add_theme_color_override("font_color", UiStyle.tone(tone))
	_bar.visible = share >= 0.0
	_bar.value = share


func put(t: KitTile) -> void:
	t.nook = nook
	t.drops = drops
	tiles.add_child(t)
	_none.visible = false


func light(on: bool) -> void:
	add_theme_stylebox_override("panel", UiStyle.box(Color(1, 1, 1, 0.05) if on else Color.TRANSPARENT, Color.TRANSPARENT, 0, 0))


func _can_drop_data(_at: Vector2, data: Variant) -> bool:
	return data is Dictionary and data.has("thing") and drops.may_drop(data["thing"], nook, {})


func _drop_data(_at: Vector2, data: Variant) -> void:
	drops.drop(data["thing"], nook, {})

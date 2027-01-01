## One thing on the gear screen: its picture, its name, how many, and how worn it is. Press it to choose what to do with
## it, drag it where it should go, or press twice for the first thing that could be done.
class_name KitTile
extends Button

signal twice
signal looked ## the mouse is over it, or it has focus

const SIZES := {"small": Vector2(92, 76), "slot": Vector2(98, 80), "normal": Vector2(120, 94), "wide": Vector2(290, 62)}

var thing := {} ## empty for a place with nothing in it
var place := "" ## what belongs here, when there is nothing
var drops: Object ## the screen: may_drop(thing, tile) and drop(thing, tile)
var nook: Variant = null ## where things dropped here go
var wide := false ## the picture stands beside the words, not above them
var _picture: TextureRect
var _seen: Texture2D
var _name: Label
var _count: Label


static func make(t: Dictionary, size_name := "normal", empty := "") -> KitTile:
	var b := KitTile.new()
	b.thing = t
	b.place = empty
	b.wide = size_name == "wide"
	b.set_meta("key", t.get("key", "empty:" + empty))
	var s := float(UiSettings.shared().get_value("text_scale"))
	b.custom_minimum_size = SIZES[size_name] * Vector2(maxf(1.0, s * 0.9), maxf(1.0, lerpf(1.0, s, 0.6)))
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL if size_name == "wide" else Control.SIZE_FILL
	return b


func _ready() -> void:
	clip_contents = true
	add_theme_stylebox_override("normal", UiStyle.box(Color(0, 0, 0, 0.28 if thing else 0.12), UiStyle.LINE, 1, 0))
	add_theme_stylebox_override("hover", UiStyle.box(Color(1, 1, 1, 0.08), UiStyle.LINE, 1, 0))
	add_theme_stylebox_override("pressed", UiStyle.box(UiStyle.TINT, UiStyle.FILL, 2, 0))
	add_theme_stylebox_override("focus", UiStyle.box(Color(1, 1, 1, 0.07), UiStyle.FILL, 2, 0))
	_picture = TextureRect.new()
	_picture.texture = _seen
	_picture.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_picture)
	_name = UiKit.label(thing.get("name", place), "Small", "" if thing else "quiet")
	_name.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	_name.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_name.offset_left = 11
	_name.offset_right = -7
	_name.offset_bottom = -5
	_name.clip_text = true
	_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	add_child(_name)
	_picture.offset_bottom = -_name.get_combined_minimum_size().y - 3
	_picture.offset_top = 4
	if wide:
		_picture.anchor_left = 0.3
		_picture.offset_bottom = -4
	if thing.get("n", 1) > 1:
		_count = UiKit.label(UiWords.number(thing["n"]), "Strong")
		_count.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
		_count.grow_horizontal = Control.GROW_DIRECTION_BEGIN
		_count.offset_right = -7
		_count.offset_top = 2
		add_child(_count)
	focus_entered.connect(looked.emit)
	mouse_entered.connect(looked.emit)


## Also before the tile is on the screen, as one that was taken before is there at once.
func show_picture(p: Texture2D) -> void:
	_seen = p
	if _picture != null:
		_picture.texture = p


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.double_click and thing:
		twice.emit()
		accept_event()


## A bar down the left side: how much is left of it, or how full it is.
func _draw() -> void:
	var left: float = thing.get("full", thing.get("left", -1.0))
	if left < 0.0 or (left > 0.995 and not thing.has("full")):
		return
	var tone := UiStyle.FILL if thing.has("full") or left > 0.35 else (UiStyle.attention() if left > 0.15 else UiStyle.danger())
	var tall := size.y - 12.0
	draw_rect(Rect2(3, 6, 3, tall), UiStyle.TRACK)
	draw_rect(Rect2(3, 6 + tall * (1.0 - left), 3, tall * left), tone)


func _get_drag_data(_at: Vector2) -> Variant:
	if thing.is_empty():
		return null
	var ghost := TextureRect.new()
	ghost.texture = _picture.texture
	ghost.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ghost.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	ghost.size = SIZES["normal"]
	ghost.position = -ghost.size / 2
	var hold := Control.new()
	hold.add_child(ghost)
	if ghost.texture == null:
		var words := UiKit.label(thing["name"], "Strong")
		words.theme = UiStyle.theme()
		hold.add_child(words)
	set_drag_preview(hold)
	return {"thing": thing}


func _can_drop_data(_at: Vector2, data: Variant) -> bool:
	return data is Dictionary and data.has("thing") and drops != null and drops.may_drop(data["thing"], nook, thing)


func _drop_data(_at: Vector2, data: Variant) -> void:
	drops.drop(data["thing"], nook, thing)

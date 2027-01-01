class_name FieldCard
extends CanvasLayer
## What the player knows of the animal in their scanner. It stays a few seconds after they look away.

const STAYS := 5.0
const WIDE := 340.0

var ui: UiRoot
var _panel: PanelContainer
var _name: Label
var _bar: UiBar
var _lines: VBoxContainer
var _left := 0.0
var _shown := []


func _init(root: UiRoot = null) -> void:
	ui = root
	layer = 9 # just under the interface


func _ready() -> void:
	_panel = PanelContainer.new()
	_panel.theme = UiStyle.theme()
	_panel.theme_type_variation = "Plate"
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.custom_minimum_size.x = WIDE
	var all := UiKit.vbox(8)
	_name = UiKit.label("", "Heading")
	_bar = UiBar.make(WIDE - 40.0, true)
	_lines = UiKit.vbox(6)
	all.add_child(_name)
	all.add_child(_bar)
	all.add_child(_lines)
	_panel.add_child(all)
	add_child(_panel)
	visible = false


## An `AnimalCard` of tl-core.
func show_notes(notes: Dictionary) -> void:
	_left = STAYS
	_name.text = notes["name"]
	_bar.value = notes["scanned"]
	var words: Array = notes["lines"].duplicate()
	if words.size() < notes["of"]:
		words.append("Keep the scanner on it to learn more.")
	else:
		words.append("Your notes on it are complete.")
	if words == _shown:
		return
	_shown = words
	UiKit.clear(_lines)
	for i in words.size():
		var line := UiKit.wrapped(words[i], "Small" if i == words.size() - 1 else "Body")
		line.custom_minimum_size.x = WIDE - 40.0
		_lines.add_child(line)


func _process(dt: float) -> void:
	_left -= dt
	visible = _left > 0.0 and (ui == null or ui.screen == null)
	if visible:
		_panel.reset_size()
		var room := _panel.get_viewport_rect().size
		_panel.position = Vector2(room.x - _panel.size.x - 40.0, (room.y - _panel.size.y) * 0.28)

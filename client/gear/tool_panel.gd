class_name ToolPanel
extends CanvasLayer
## The hand tool on screen: charge and sealant while it is out, the work in front of it in `gauge`, and what a
## scan found, which stays a few seconds.

const STAYS := 7.0
const WIDE := 300.0

var ui: UiRoot
## Another card in the same corner, which goes first. Null for none.
var first: CanvasLayer
var _card: PanelContainer
var _name: Label
var _lines: VBoxContainer
var _cell: VBoxContainer
var _left_in_it: Label
var _charge: UiBar
var gauge := WorkGauge.new()
var _left := 0.0


func _init(root: UiRoot = null) -> void:
	ui = root
	layer = 9 # just under the interface


func _ready() -> void:
	_card = PanelContainer.new()
	_card.theme = UiStyle.theme()
	_card.theme_type_variation = "Plate"
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_card.custom_minimum_size.x = WIDE
	var all := UiKit.vbox(8)
	_name = UiKit.wrapped("", "Heading")
	_name.custom_minimum_size.x = WIDE - 40.0
	_lines = UiKit.vbox(6)
	all.add_child(_name)
	all.add_child(_lines)
	_card.add_child(all)
	add_child(_card)
	_cell = UiKit.vbox(6)
	_cell.theme = UiStyle.theme()
	_cell.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_left_in_it = UiKit.label("", "HudBody")
	_left_in_it.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_charge = UiBar.make(160)
	for c: Control in [_left_in_it, _charge]:
		c.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		_cell.add_child(c)
	add_child(_cell)
	add_child(gauge)
	_card.visible = false
	_cell.visible = false


## A `Reading` of tl-core.
func show_reading(reading: Dictionary) -> void:
	var words := ToolWords.reading(reading)
	_left = STAYS
	_name.text = words["title"]
	UiKit.clear(_lines)
	for l: Array in words["lines"]:
		var line := UiKit.wrapped(l[0], "Body")
		line.custom_minimum_size.x = WIDE - 40.0
		if l[1] != "":
			line.add_theme_color_override("font_color", UiStyle.tone(l[1]))
		_lines.add_child(line)


## The player is looking at a screen or their wrist.
func busy() -> bool:
	return ui != null and (ui.screen != null or ui.slate != null and ui.slate.raised())


## `work` is for `gauge`: {} for none. Rock takes no charge, so the cell is left out while it is worked.
func show_cell(out: bool, charge: float, filler: int, work: Dictionary, dt: float) -> void:
	gauge.put({} if busy() else work, dt)
	_cell.visible = out and not busy() and not work.has("heat")
	_left_in_it.text = "Charge %d%%   Sealant %d" % [ceili(charge * 100.0), filler] if charge > 0.0 else "No charge   Sealant %d" % filler
	_charge.value = charge


func _process(dt: float) -> void:
	_left -= dt
	_card.visible = _left > 0.0 and (ui == null or ui.screen == null) and (first == null or not first.visible)
	var room := _card.get_viewport_rect().size
	if _card.visible:
		_card.reset_size()
		_card.position = Vector2(room.x - _card.size.x - 40.0, (room.y - _card.size.y) * 0.28).round()
	if _cell.visible:
		_cell.reset_size()
		_cell.position = Vector2((room.x - _cell.size.x) * 0.5, room.y - 92.0 - _cell.size.y).round()

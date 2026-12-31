class_name UiScreen
extends Control
## Base for full screens. The game keeps running behind; nothing here ever pauses it.

signal closed
signal go(screen: String) ## ask the root to open another screen

var state: UiState
var link: UiGameLink
var controls: UiControls
## 0 clear .. 1 black. The world stays visible, blurred, behind menus.
var cover := 0.85

var hints: HFlowContainer
var body: Control


func setup(s: UiState, l: UiGameLink, c: UiControls) -> UiScreen:
	state = s
	link = l
	controls = c
	return self


func _ready() -> void:
	theme = UiStyle.theme()
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var m := MarginContainer.new()
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right"]:
		m.add_theme_constant_override("margin_" + side, int(UiStyle.MARGIN))
	m.add_theme_constant_override("margin_top", 30)
	m.add_theme_constant_override("margin_bottom", 24)
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(m)
	var v := UiKit.vbox(16)
	m.add_child(v)
	body = MarginContainer.new()
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(body)
	hints = HFlowContainer.new() # on two rows if the words are large
	hints.add_theme_constant_override("h_separation", 24)
	v.add_child(hints)
	build()
	UiNav.add_to(self)
	first_focus.call_deferred()


## Subclasses fill `body` and `hints` here.
func build() -> void:
	pass


## Something must always have focus, or a controller cannot move.
func first_focus() -> void:
	if is_inside_tree():
		var c := find_next_valid_focus()
		if c != null and c != self and is_ancestor_of(c):
			c.grab_focus()


func hint(id: String, text: String, literal := "") -> void:
	hints.add_child(UiKeyHint.make(id, text, controls, false, literal))


## Hints for menu keys, which are fixed: rows of [keyboard, controller, verb]. A flight stick follows from the controller.
func show_hints(rows: Array) -> void:
	for r in rows:
		var k := UiKeyHint.make("", r[2], null, false, r[0])
		k.set_meta("caps", r)
		hints.add_child(k)
	if controls != null:
		controls.device_changed.connect(_relabel)
		_relabel(controls.device)


func _relabel(device: String) -> void:
	for k in hints.get_children():
		if k is UiKeyHint and k.has_meta("caps"):
			k.fixed = k.get_meta("caps")[0 if device == "keys" else 1]
			if device == "stick":
				k.fixed = {"A": "Button 1", "B": "Button 2", "D-pad": "Hat"}.get(k.fixed, "")
			k.visible = k.fixed != "" # with a stick, other pages are reached through their list
			k.refresh()


## Return true when the screen used "back" itself, such as leaving a sub-page.
func back() -> bool:
	return false


func close() -> void:
	closed.emit()

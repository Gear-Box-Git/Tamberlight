class_name UiKeyHint
extends HBoxContainer
## A key cap and a plain verb. Follows the player's bindings and the device in their hand.

var action := ""
var fixed := "" ## shown instead of a binding, for menu keys such as "Enter"
var controls: UiControls
var _cap: Label
var _text: Label


## `cap_last` puts the cap on the right, as on the HUD.
static func make(id: String, text: String, c: UiControls = null, cap_last := false, literal := "") -> UiKeyHint:
	var k := UiKeyHint.new()
	k.action = id
	k.controls = c
	k.fixed = literal
	k.add_theme_constant_override("separation", 9)
	k.mouse_filter = Control.MOUSE_FILTER_IGNORE
	k._cap = UiKit.label("", "Body")
	var s := UiStyle.box(Color(0, 0, 0, 0.25), Color(UiStyle.FILL, 0.6), 1, 0)
	s.set_corner_radius_all(3)
	s.anti_aliasing = true
	s.content_margin_left = 7
	s.content_margin_right = 7
	k._cap.add_theme_stylebox_override("normal", s)
	k._cap.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	k._text = UiKit.label(text, "HudBody" if cap_last else "Body")
	if cap_last:
		k.alignment = BoxContainer.ALIGNMENT_END
		k.add_child(k._text)
		k.add_child(k._cap)
	else:
		k.add_child(k._cap)
		k.add_child(k._text)
	return k


func _ready() -> void:
	if controls != null:
		controls.device_changed.connect(func(_d: String) -> void: refresh())
	UiBindings.shared().changed.connect(refresh)
	refresh()


func refresh() -> void:
	_cap.text = fixed if fixed != "" else UiBindings.shared().glyph(action, controls.device if controls else "keys")


func fold(most: float) -> void:
	UiHudDraw.fold(_text, most, UiStyle.SIZE_BODY)
	_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT


func shown() -> String:
	return "%s %s" % [_cap.text, _text.text]

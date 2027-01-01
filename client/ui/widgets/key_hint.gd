class_name UiKeyHint
extends HBoxContainer
## A key cap and a plain verb. Follows the player's bindings and the device in their hand.

## A flight stick's word for a controller's, where it has the same thing. With no word the hint is hidden.
const STICK := {"A": "Button 1", "B": "Button 2", "D-pad": "Hat", "Right stick": "Twist"}

var action := ""
var fixed := "" ## shown instead of a binding, for menu keys such as "Enter"
var caps: Array = [] ## for menu keys, which are fixed: [keyboard, controller, flight stick]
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


## A hint for a menu key: its cap on a keyboard and on a controller. A flight stick's follows unless given.
static func menu(keys: String, pad: String, text: String, c: UiControls, stick: Variant = null) -> UiKeyHint:
	var k := make("", text, c)
	k.caps = [keys, pad, STICK.get(pad, "") if stick == null else stick]
	return k


func _ready() -> void:
	if controls != null:
		controls.device_changed.connect(_on_device)
	UiBindings.shared().changed.connect(refresh)
	refresh()


func _on_device(_d: String) -> void:
	refresh()


func refresh() -> void:
	var device := controls.device if controls else "keys"
	if not caps.is_empty():
		fixed = caps[UiBindings.DEVICES.find(device)]
		visible = fixed != ""
	_cap.text = fixed if fixed != "" else UiBindings.shared().glyph(action, device)


func fold(most: float) -> void:
	UiHudDraw.fold(_text, most, UiStyle.SIZE_BODY)
	_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT


func shown() -> String:
	return "%s %s" % [_cap.text, _text.text]

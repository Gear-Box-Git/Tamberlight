class_name UiTips
extends PanelContainer
## Short tips for new players, one at a time, each at the moment it helps. A tip goes once its key has
## been used, or after a while, and does not come back. "Tips for new players" in settings turns them off.

const WAIT_S := 1.5 ## how long its moment must have lasted
const SHOW_S := 14.0
const GAP_S := 7.0
## Its moment is short, so it takes the place of another tip, which comes back later.
const AT_ONCE := "slide"
## Places whose name is a moon's are open ground: a port goes by its own.
const MOONS: Array[String] = ["Oru", "Sill", "Hale"]

## id: [when it helps (contexts), words, the keys that show it was understood]. `_helps` has the rest.
## {action} becomes the key for it and {look} whatever turns the view.
const TIPS := {
	"walk": [["foot"], "Walk with {walk}, look with {look}", ["foot_forward", "foot_back", "foot_left", "foot_right"]],
	"wrist": [["foot"], "Your wrist device has the map, your jobs and your money: {wrist}", ["wrist"]],
	"view_foot": [["foot"], "See yourself from outside, and back again: {view}", ["view"]],
	"around_foot": [["foot"], "The outside view turns with {look}. {zoom_in} comes closer, {zoom_out} goes further, {shoulder} changes shoulder", ["zoom_in", "zoom_out", "shoulder"]],
	"slide": [["pilot"], "{push_up} rises. Slide the ship with {slide}, turn it with {look_ship}", ["push_forward", "push_back", "push_left", "push_right"]],
	"view_ship": [["pilot"], "See your ship from outside, and back again: {view}", ["view"]],
	"around_ship": [["pilot"], "Hold {look_around} and move {look} to turn the outside view. It stays where you leave it. {look_around} twice goes back behind the ship. {zoom_in} comes closer, {zoom_out} goes further", ["look_around", "zoom_in", "zoom_out"]],
	"engines": [["pilot"], "Main engines: more {throttle_up}, less {throttle_down}, off {throttle_cut}", ["throttle_up"]],
	"course": [["pilot"], "To go somewhere, open the map in your wrist device ({wrist}), pick a place and choose Set course", []],
	"dampeners": [["pilot"], "Let go and the ship comes to rest by itself. To drift instead, turn that off: {dampeners}", ["dampeners"]],
	"drive": [["drive"], "Drive with {drive}, brake hard with {drive_brake}. {drive_lamps} switches the lamps and {view} changes the view", ["drive_brake", "drive_lamps"]],
	"base": [["foot"], "You can build a base on open ground. Stand where you want it, open the menu ({menu}) and choose Your bases", []],
}

var controls: UiControls
var showing := ""
var _looked := false ## the outside view has been tried since the game began
var _left := 0.0
var _pause := 3.0
var _ripe := {}
var _label: Label


static func make(c: UiControls) -> UiTips:
	var t := UiTips.new()
	t.controls = c
	t.theme_type_variation = "Plate"
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	t._label = UiKit.label("", "Body")
	t._label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t._label.clip_text = true # so that only the size worked out in `fit` counts
	t.add_child(t._label)
	t.visible = false
	return t


## `free` is false while something more pressing is on screen.
func tick(s: UiState, free: bool, dt: float) -> void:
	if controls == null:
		return
	_looked = _looked or controls.strength("view") > 0.5
	var known := UiSettings.shared()
	if not known.get_value("tips"):
		_stop()
		return
	for id: String in TIPS:
		var helps: bool = s.context in TIPS[id][0] and not known.tips_seen.has(id) and _helps(id, s)
		if helps and TIPS[id][2].any(func(a: String) -> bool: return controls.strength(a) > 0.5):
			known.see_tip(id) # they know this one
			helps = false
		_ripe[id] = _ripe.get(id, 0.0) + dt if helps else 0.0
	if showing != "" and _ripe[showing] <= 0.0:
		_stop()
	if _ripe[AT_ONCE] > 0.0 and showing != AT_ONCE:
		showing = AT_ONCE
		_left = SHOW_S
	if not free:
		visible = false # it waits, and its time with it
		return
	if showing != "":
		if visible: # it is not, when the HUD had no room for it
			_left -= dt
		visible = true
		if _left <= 0.0:
			known.see_tip(showing)
			_stop()
		return
	_pause -= dt
	if _pause > 0.0:
		return
	for id: String in TIPS:
		if _ripe[id] >= WAIT_S:
			showing = id
			_left = SHOW_S
			visible = true
			return


func fit(width: float) -> void:
	if showing != "":
		_label.text = words(showing)
		UiHudDraw.fold(_label, width - 48.0, UiStyle.SIZE_BODY)
		if _label.custom_minimum_size != Vector2.ZERO:
			_label.custom_minimum_size.y *= 1.25 # a label leaves space between its lines
		else:
			_label.custom_minimum_size = UiStyle.font().get_string_size(_label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)) + Vector2(2, 0)


func words(id: String) -> String:
	var keys := {}
	for a in UiActions.ALL:
		keys[a] = UiBindings.shared().glyph(a, controls.device)
	var hands: String = UiSettings.shared().get_value("layout")
	var arrows := "%s %s %s %s" % [keys["look_up"], keys["look_left"], keys["look_down"], keys["look_right"]]
	keys["look"] = four(["look_up", "look_left", "look_down", "look_right"], controls.device) if controls.device != "keys" \
		else "the mouse" if hands == "standard" else arrows
	keys["walk"] = four(["foot_forward", "foot_left", "foot_back", "foot_right"], controls.device)
	keys["drive"] = four(["drive_forward", "drive_left", "drive_back", "drive_right"], controls.device)
	keys["slide"] = four(["push_forward", "push_left", "push_back", "push_right"], controls.device)
	keys["look_ship"] = four(["pitch_down", "yaw_left", "pitch_up", "yaw_right"], controls.device) if controls.device != "keys" \
		else "the mouse" if hands == "standard" else "%s %s %s %s" % [keys["pitch_down"], keys["yaw_left"], keys["pitch_up"], keys["yaw_right"]]
	return TIPS[id][1].format(keys)


func _helps(id: String, s: UiState) -> bool:
	var leaving: bool = s.landing.get("state", "") == "cleared" and s.landing.get("leaving", false)
	var speed: Variant = s.ship.get("speed")
	var free: bool = not leaving and speed != null and speed > 3.0 and s.ship.get("mode", "") != "Air"
	var going: bool = s.burn.get("to", "") != "" or s.wick.get("to", "") != ""
	match id:
		"base": return s.making.get("bases", false) and s.making.get("mine", []).is_empty() and s.place in MOONS
		"wrist": return UiSettings.shared().tips_seen.has("walk")
		"view_foot": return UiSettings.shared().tips_seen.has("wrist")
		"around_foot", "around_ship": return _looked
		"slide": return leaving and controls.lift_engines and float(s.landing.get("door_s", 0.0)) <= 0.0
		"engines": return free and not going
		"course": return free and not going and UiSettings.shared().tips_seen.has("engines")
		"dampeners": return free and not going and s.dampeners and UiSettings.shared().tips_seen.has("course")
	return true


func _stop() -> void:
	if showing != "":
		_pause = GAP_S
	showing = ""
	visible = false


## Four directions in as few words as they allow: one stick, one hat switch, or four keys.
static func four(ids: Array, device: String) -> String:
	var b := UiBindings.shared()
	var glyphs := ids.map(func(id: String) -> String: return b.glyph(id, device))
	var parts := ids.map(func(id: String) -> Dictionary: return UiBindings.parse(b.get_binding(id, device)))
	if device == "keys" or parts.any(func(p: Dictionary) -> bool: return p.is_empty() or p["hold"] != parts[0].get("hold")):
		return " ".join(PackedStringArray(glyphs))
	var named := ""
	for kind: Array in [["l", "the left stick"], ["r", "the right stick"], ["a", "the stick"], ["h", "the hat switch"]]:
		if parts.all(func(p: Dictionary) -> bool: return p["input"].begins_with(kind[0]) and (kind[0] == "h" or p["input"].right(1) in ["+", "-"])):
			named = kind[1]
	if named == "":
		return " ".join(PackedStringArray(glyphs))
	return named if parts[0]["hold"] == "" else "%s and %s" % [glyphs[0].get_slice(" + ", 0), named]

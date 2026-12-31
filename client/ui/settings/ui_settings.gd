class_name UiSettings
extends RefCounted
## Player settings, saved to user://settings.cfg. Read with get_value, listen to `changed`.
## The settings screen is built from SPEC, so a new row here appears there by itself.

signal changed(key: String)

const PATH := "user://settings.cfg"

## key: [page, label, default, kind, extra, plain explanation]
## kind "switch"; "range" with [min, max, step, unit]; "choice" with {value: words}.
const SPEC := {
	"subtitles": ["Reading", "Subtitles", true, "switch", null, "Show what people say, with their name."],
	"subtitle_plate": ["Reading", "Dark plate behind subtitles", false, "switch", null, "Easier to read over bright ground."],
	"sound_captions": ["Reading", "Describe important sounds", false, "switch", null, "Alarms, docking clamps and warnings as text."],
	"text_scale": ["Reading", "Text size", 1.0, "range", [0.8, 2.0, 0.1, "%"], "Changes all text, on the HUD and in menus."],
	"colours": ["Reading", "Status colours", "standard", "choice", {"standard": "Standard", "red_green": "Safe for red-green", "blue_yellow": "Safe for blue-yellow"}, "Every colour also has a word or a shape."],
	"hud_opacity": ["Reading", "HUD strength", 1.0, "range", [0.3, 1.0, 0.1, "%"], "How solid the flight and foot HUD looks."],

	"shake": ["Comfort", "Camera shake", 1.0, "range", [0.0, 1.0, 0.1, "%"], "Zero turns shaking off completely."],
	"head_bob": ["Comfort", "Head movement when walking", 1.0, "range", [0.0, 1.0, 0.1, "%"], "Zero keeps the view level."],
	"flashes": ["Comfort", "Soften bright flashes", false, "switch", null, "Dims explosions and lightning."],
	"motion_blur": ["Comfort", "Motion blur", false, "switch", null, ""],
	"grain": ["Comfort", "Film grain", 0.25, "range", [0.0, 1.0, 0.05, "%"], ""],
	"fov": ["Comfort", "Field of view", 75.0, "range", [60.0, 110.0, 1.0, "°"], ""],

	"layout": ["Controls", "Keyboard layout", "standard", "choice", {"standard": "Two hands", "left": "Left hand only", "right": "Right hand only"}, "One-handed layouts need no mouse. Choosing one replaces your keys."],
	"mouse_look": ["Controls", "Mouse speed", 1.0, "range", [0.1, 3.0, 0.1, "%"], ""],
	"stick_look": ["Controls", "Controller look speed", 1.0, "range", [0.1, 3.0, 0.1, "%"], ""],
	"invert_look": ["Controls", "Flip up and down on foot", false, "switch", null, ""],
	"invert_pitch": ["Controls", "Pull back to climb", true, "switch", null, "Applies to the mouse, controller and flight stick when flying."],
	"deadzone": ["Controls", "Stick dead zone", 0.12, "range", [0.0, 0.5, 0.01, "%"], "Raise this if you drift with your hands off."],
	"hold_run": ["Controls", "Hold to run", true, "switch", null, "Off means press once to start, once to stop."],
	"hold_crouch": ["Controls", "Hold to crouch", false, "switch", null, ""],
	"rumble": ["Controls", "Controller rumble", 1.0, "range", [0.0, 1.0, 0.1, "%"], ""],

	"assist_hold": ["Flying", "Stop drifting", true, "switch", null, "Small thrusters cancel sideways movement."],
	"assist_g": ["Flying", "Limit turning force", true, "switch", null, "Keeps you awake in hard turns."],
	"assist_stall": ["Flying", "Prevent stalls", true, "switch", null, "Lowers the nose before the wings let go."],

	"vol_main": ["Sound", "Everything", 0.8, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_effects": ["Sound", "Ship and world", 1.0, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_speech": ["Sound", "Characters", 1.0, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_music": ["Sound", "Music", 0.7, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_voice": ["Sound", "Other players", 1.0, "range", [0.0, 1.0, 0.05, "%"], ""],
	"voice_mode": ["Sound", "Your microphone", "push", "choice", {"off": "Off", "push": "Hold a key to talk", "open": "Always on"}, "People near you hear you. Walls and helmets muffle it."],
	"voice_text": ["Sound", "Show speech from players as text", false, "switch", null, "Needs a server that offers it."],

	"window": ["Picture", "Window", "borderless", "choice", {"window": "Window", "borderless": "Borderless", "full": "Full screen"}, ""],
	"vsync": ["Picture", "Match screen refresh", true, "switch", null, ""],
	"fps_cap": ["Picture", "Frame limit", 0.0, "range", [0.0, 240.0, 10.0, "fps"], "Zero means no limit."],
	"render_scale": ["Picture", "Render size", 1.0, "range", [0.5, 1.0, 0.05, "%"], "Lower is faster. Text stays sharp."],
	"show_fps": ["Picture", "Show frame rate", false, "switch", null, ""],
}

static var _shared: UiSettings

var path := PATH
var _values := {}


static func shared() -> UiSettings:
	if _shared == null:
		_shared = UiSettings.new()
		_shared.load_file()
	return _shared


static func pages() -> Array[String]:
	var out: Array[String] = []
	for k in SPEC:
		if SPEC[k][0] not in out:
			out.append(SPEC[k][0])
	return out


func get_value(key: String) -> Variant:
	return _values.get(key, SPEC[key][2])


## Refuses unknown keys and wrong types, and keeps numbers in range.
func set_value(key: String, value: Variant) -> bool:
	var clean: Variant = _clean(key, value)
	if clean == null:
		return false
	if clean == get_value(key):
		return true
	_values[key] = clean
	if key in ["text_scale", "colours"]:
		UiStyle.refresh()
	changed.emit(key)
	return true


func reset(page := "") -> void:
	for k in SPEC:
		if page == "" or SPEC[k][0] == page:
			set_value(k, SPEC[k][2])


func load_file() -> void:
	var f := ConfigFile.new()
	if f.load(path) != OK or not f.has_section("settings"):
		return
	for k in f.get_section_keys("settings"):
		var v: Variant = _clean(k, f.get_value("settings", k))
		if v != null:
			_values[k] = v


func save_file() -> Error:
	var f := ConfigFile.new()
	f.load(path) # keep the bindings section
	for k in SPEC:
		f.set_value("settings", k, get_value(k))
	return f.save(path)


static func _clean(key: String, value: Variant) -> Variant:
	if not SPEC.has(key):
		return null
	var s: Array = SPEC[key]
	match s[3]:
		"switch":
			return value if value is bool else null
		"range":
			if not (value is float or value is int) or not is_finite(value):
				return null
			return clampf(snappedf(value, s[4][2]), s[4][0], s[4][1])
		"choice":
			return value if value is String and s[4].has(value) else null
	return null

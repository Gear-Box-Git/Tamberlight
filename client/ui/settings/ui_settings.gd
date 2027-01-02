class_name UiSettings
extends RefCounted
## Player settings, saved to user://settings.cfg. Read with get_value, listen to `changed`.
## The settings screen is built from SPEC, so a new row here appears there by itself.

signal changed(key: String)

const PATH := "user://settings.cfg"

const LEVEL_WORDS := {"low": "Low", "medium": "Medium", "high": "High", "ultra": "Ultra"}

## key: [page, label, default, kind, extra, plain explanation]
## kind "switch"; "range" with [min, max, step, unit]; "choice" with {value: words}.
const SPEC := {
	"subtitles": ["Reading", "Subtitles", true, "switch", null, "Show what people say, with their name."],
	"subtitle_plate": ["Reading", "Dark plate behind subtitles", false, "switch", null, "Easier to read over bright ground."],
	"sound_captions": ["Reading", "Describe important sounds", false, "switch", null, "Alarms, gunshots, leaks, doors and other sounds that matter, as text, with where they come from."],
	"text_scale": ["Reading", "Text size", 1.0, "range", [0.8, 2.0, 0.1, "%"], "Changes all text, on the HUD and in menus."],
	"colours": ["Reading", "Status colours", "standard", "choice", {"standard": "Standard", "red_green": "Safe for red-green", "blue_yellow": "Safe for blue-yellow"}, "Every colour also has a word or a shape."],
	"hud_opacity": ["Reading", "HUD strength", 1.0, "range", [0.3, 1.0, 0.1, "%"], "How solid the flight and foot HUD looks."],
	"tips": ["Reading", "Tips for new players", true, "switch", null, "Each shows once, when it helps. Switch off and on to see them all again."],

	"flashes": ["Comfort", "Soften bright flashes", false, "switch", null, "Flashes of guns, blasts and welding are dim and swell gently. Flickering lights hold steady."],
	"grain": ["Comfort", "Film grain", 0.25, "range", [0.0, 1.0, 0.05, "%"], ""],
	"fov": ["Comfort", "Field of view", 75.0, "range", [60.0, 110.0, 1.0, "°"], "How much you see at once, from top to bottom. Wider can help with motion sickness."],
	"bob": ["Comfort", "View moves with your steps", 0.35, "range", [0.0, 1.0, 0.05, "%"], "At zero the view stays still while you walk, run, land and are hit."],

	"layout": ["Controls", "Keyboard layout", "standard", "choice", {"standard": "Two hands", "left": "Left hand only", "right": "Right hand only"}, "One-handed layouts need no mouse. Choosing one replaces your keys."],
	"mouse_look": ["Controls", "Mouse speed", 1.0, "range", [0.1, 3.0, 0.1, "%"], ""],
	"stick_look": ["Controls", "Controller look speed", 1.0, "range", [0.1, 3.0, 0.1, "%"], ""],
	"invert_look": ["Controls", "Flip up and down on foot", false, "switch", null, ""],
	"invert_pitch": ["Controls", "Pull back to climb", true, "switch", null, "Applies to the mouse, controller and flight stick when flying."],
	"deadzone": ["Controls", "Controller dead zone", 0.12, "range", [0.0, 0.5, 0.01, "%"], "Raise this if you drift with your hands off."],
	"stick_deadzone": ["Controls", "Flight stick dead zone", 0.05, "range", [0.0, 0.5, 0.01, "%"], "The same for a flight stick and pedals. An engine lever has none."],
	"soft_middle": ["Controls", "Gentle middle when flying", 0.0, "range", [0.0, 1.0, 0.1, "%"], "Small movements of a stick turn the ship less. All the way over is as strong as ever."],
	"hold_run": ["Controls", "Hold to run", true, "switch", null, "Off means press once to start, once to stop."],
	"hold_crouch": ["Controls", "Hold to crouch", false, "switch", null, ""],
	"hold_keys": ["Controls", "Hold to aim, grip and boost", true, "switch", null, "Off means press once to start, once to stop. Also for looking closer at a turret and flying back to the ship."],
	"rumble": ["Controls", "Controller rumble", 1.0, "range", [0.0, 1.0, 0.1, "%"], "When something hits your ship."],

	"assist_g": ["Flying", "Limit turning force", true, "switch", null, "Keeps you awake in hard turns."],
	"assist_stall": ["Flying", "Prevent stalls", true, "switch", null, "Lowers the nose before the wings let go."],
	"assist_landing": ["Flying", "Gentle near the ground", true, "switch", null, "With the landing gear down, the ship answers more softly and sinks more slowly."],

	"vol_main": ["Sound", "Everything", 0.8, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_effects": ["Sound", "Ship and world", 1.0, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_speech": ["Sound", "Characters", 1.0, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_music": ["Sound", "Music", 0.7, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_voice": ["Sound", "Other players", 1.0, "range", [0.0, 1.0, 0.05, "%"], ""],
	"vol_radio": ["Sound", "Other players by radio", 1.0, "range", [0.0, 1.0, 0.05, "%"], "On top of the one above."],
	"radio_mute": ["Sound", "Silence the radio", false, "switch", null, "Nobody's voice comes over the radio. What they type still shows."],
	"radio_channel": ["Sound", "Talk by radio to", "party", "choice", {"party": "Your party", "company": "Your company", "open": "An open channel"}, "Hold the radio key to talk. They hear you however far off they are, and people beside you do not, unless you hold the other key too."],
	"radio_number": ["Sound", "Open channel", 0.0, "range", [0.0, 999.0, 1.0, ""], "You hear everybody who is on the same number, and they hear you. Zero switches it off."],
	"write_speech": ["Sound", "Write down what I say", false, "switch", null, "Whoever hears you can also read you. Your own computer does it, in English only, and sends no sound anywhere for it. Uses 150 MB of memory."],
	"voice_mode": ["Sound", "Your microphone", "push", "choice", {"off": "Off", "push": "Hold to talk", "open": "Always on"}, "People near you hear you. Walls and helmets muffle it."],

	"window": ["Picture", "Window", "borderless", "choice", {"window": "Window", "borderless": "Borderless", "full": "Full screen"}, ""],
	"vsync": ["Picture", "Match screen refresh", true, "switch", null, ""],
	"fps_cap": ["Picture", "Frame limit", 0.0, "range", [0.0, 240.0, 10.0, "fps"], "Zero means no limit."],
	"show_fps": ["Picture", "Show frame rate", false, "switch", null, ""],

	"graphics": ["Graphics", "Overall quality", "auto", "choice", {"auto": "Choose for me", "low": "Low", "medium": "Medium", "high": "High", "ultra": "Ultra", "custom": "My own"}, "Sets everything below. Changing one of them makes this your own mix. No choice here lets anyone see more of other players."],
	"render_scale": ["Graphics", "Render size", 1.0, "range", [0.5, 1.5, 0.05, "%"], "The biggest single cost. Lower is faster. Above 100% is sharper still, for powerful cards. Text stays sharp either way."],
	"smoothing": ["Graphics", "Smooth edges", "smooth", "choice", {"off": "Off", "fast": "Fast", "smooth": "Smooth", "best": "Best"}, "Best looks sharpest when moving and costs the most."],
	"q_shadows": ["Graphics", "Shadows", "high", "choice", LEVEL_WORDS, "How sharp shadows are and how far away they are drawn."],
	"q_lighting": ["Graphics", "Light and reflections", "high", "choice", LEVEL_WORDS, "Light bouncing off surfaces, soft shade in corners, and reflections."],
	"q_sky": ["Graphics", "Sky and air", "high", "choice", LEVEL_WORDS, "How finely clouds, haze and stars are worked out. Cloud is equally thick at every level."],
	"q_effects": ["Graphics", "Effects", "high", "choice", LEVEL_WORDS, "Engine flames, dust, sparks and smoke. Dust hides the same amount at every level."],
	"q_detail": ["Graphics", "Detail", "high", "choice", LEVEL_WORDS, "Ground, rocks and small objects. Ships and people are always drawn from the same distance."],
	"q_textures": ["Graphics", "Surface sharpness", "high", "choice", LEVEL_WORDS, "How crisp surfaces look when seen at a slant."],
}

static var _shared: UiSettings

var path := PATH
## What Quality learned about this computer: the best level that ran well, and on which card.
var auto_level := -1
var auto_card := ""
## Ids of the tips this player has had, from UiTips.
var tips_seen: Array = []
## How the player left each outside view: [turned left, turned up, times the usual distance]. The keys
## are UiControls.view.
var views := {}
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
	if key == "tips" and clean:
		tips_seen.clear()
	if key in ["text_scale", "colours"]:
		UiStyle.refresh()
	changed.emit(key)
	return true


func reset(page := "") -> void:
	for k in SPEC:
		if page == "" or SPEC[k][0] == page:
			set_value(k, SPEC[k][2])
	if page in ["", SPEC["graphics"][0]]:
		auto_level = -1
		set_value("graphics", SPEC["graphics"][2]) # last, because each part above makes it "custom"


func load_file() -> void:
	var f := ConfigFile.new()
	if f.load(path) != OK or not f.has_section("settings"):
		return
	for k in f.get_section_keys("settings"):
		var v: Variant = _clean(k, f.get_value("settings", k))
		if v != null:
			_values[k] = v
	var level: Variant = f.get_value("computer", "graphics_level", -1)
	auto_level = level if level is int and level < 4 else -1
	var had: Variant = f.get_value("tips", "seen", [])
	tips_seen = had if had is Array else []
	for k in f.get_section_keys("views") if f.has_section("views") else PackedStringArray():
		var v: Variant = f.get_value("views", k)
		if v is Array and v.size() == 3 and v.all(func(n: Variant) -> bool: return n is float and is_finite(n)):
			views[k] = v
	auto_card = str(f.get_value("computer", "graphics_card", ""))


func save_file() -> Error:
	var f := ConfigFile.new()
	f.load(path) # keep the bindings section
	for k in SPEC:
		f.set_value("settings", k, get_value(k))
	f.set_value("computer", "graphics_level", auto_level)
	f.set_value("computer", "graphics_card", auto_card)
	f.set_value("tips", "seen", tips_seen)
	for k: String in views:
		f.set_value("views", k, views[k])
	return f.save(path)


func keep_view(view: String, how: Array) -> void:
	if views.get(view) != how:
		views[view] = how
		save_file()


func see_tip(id: String) -> void:
	if not tips_seen.has(id):
		tips_seen.append(id)
		save_file()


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

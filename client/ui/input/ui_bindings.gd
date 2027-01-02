class_name UiBindings
extends RefCounted
## The player's current bindings, and the words shown for them.

signal changed

const DEVICES: Array[String] = ["keys", "pad", "stick"]

const PAD_BUTTONS := {
	"a": JOY_BUTTON_A, "b": JOY_BUTTON_B, "x": JOY_BUTTON_X, "y": JOY_BUTTON_Y,
	"lb": JOY_BUTTON_LEFT_SHOULDER, "rb": JOY_BUTTON_RIGHT_SHOULDER,
	"ls": JOY_BUTTON_LEFT_STICK, "rs": JOY_BUTTON_RIGHT_STICK,
	"back": JOY_BUTTON_BACK, "start": JOY_BUTTON_START, "guide": JOY_BUTTON_GUIDE,
	"up": JOY_BUTTON_DPAD_UP, "down": JOY_BUTTON_DPAD_DOWN,
	"left": JOY_BUTTON_DPAD_LEFT, "right": JOY_BUTTON_DPAD_RIGHT,
}
const PAD_AXES := {
	"lx": JOY_AXIS_LEFT_X, "ly": JOY_AXIS_LEFT_Y, "rx": JOY_AXIS_RIGHT_X, "ry": JOY_AXIS_RIGHT_Y,
	"lt": JOY_AXIS_TRIGGER_LEFT, "rt": JOY_AXIS_TRIGGER_RIGHT,
}
## Godot reports a flight stick's hat as these buttons.
const HATS := {"h0u": JOY_BUTTON_DPAD_UP, "h0d": JOY_BUTTON_DPAD_DOWN, "h0l": JOY_BUTTON_DPAD_LEFT, "h0r": JOY_BUTTON_DPAD_RIGHT}
const MOUSE := {
	"left": MOUSE_BUTTON_LEFT, "right": MOUSE_BUTTON_RIGHT, "middle": MOUSE_BUTTON_MIDDLE,
	"side1": MOUSE_BUTTON_XBUTTON1, "side2": MOUSE_BUTTON_XBUTTON2,
	"wheelup": MOUSE_BUTTON_WHEEL_UP, "wheeldown": MOUSE_BUTTON_WHEEL_DOWN,
}
const PAD_WORDS := {
	"lb": "LB", "rb": "RB", "lt": "LT", "rt": "RT", "ls": "Left stick press", "rs": "Right stick press",
	"back": "View", "start": "Menu", "guide": "Home",
	"up": "D-pad up", "down": "D-pad down", "left": "D-pad left", "right": "D-pad right",
	"lx-": "Left stick left", "lx+": "Left stick right", "ly-": "Left stick up", "ly+": "Left stick down",
	"rx-": "Right stick left", "rx+": "Right stick right", "ry-": "Right stick up", "ry+": "Right stick down",
	"lt+": "LT", "rt+": "RT",
}
const MOUSE_WORDS := {"left": "Left mouse", "right": "Right mouse", "middle": "Middle mouse", "side1": "Mouse 4", "side2": "Mouse 5", "wheelup": "Wheel up", "wheeldown": "Wheel down"}
const KEY_WORDS := {"Escape": "Esc", "BracketLeft": "[", "BracketRight": "]", "Semicolon": ";", "Apostrophe": "'", "Comma": ",", "Period": ".", "Slash": "/", "Minus": "-", "Equal": "=", "CapsLock": "Caps", "Backspace": "Back"}

## Settings files from before the dampeners had their own key hold this action. Its usual keys, and
## the usual keys of the actions that made room for Z, Q and E.
const OLD_DAMPENERS := "assist_drift"
const OLD_DAMPENER_KEYS: Array[String] = ["key:B", "key:5", "key:Minus", "pad:lb+b", "stick:b1+b8"]
const MOVED := {"talk": "key:Z", "tool_head": "key:Q"}

## The usual stick buttons before those that the hat also presses were given up. From files with no "sticks" section.
const OLD_STICK := {"systems": "stick:b13", "answer": "stick:b1+b14", "zoom_in": "stick:b1+b4", "zoom_out": "stick:b1+b11", "test_menu": "stick:b14", "report": "stick:b15", "strap": "stick:b8", "shoulder": "stick:b1+b2", "mend": "stick:b1+b12", "strike": "stick:b12", "grab": "stick:b11", "lamp": "stick:b1+b8", "kit": "stick:b1+b15", "helmet": "stick:b1+b13", "gear": "stick:b8", "panels": "stick:b9", "tower": "stick:b1+b13", "missile": "stick:b1+b8", "decoy": "stick:b12", "next_target": "stick:b1+b12", "fight_power": "stick:b1+b15", "damper": "stick:b16", "fire_stun": "stick:b11", "gun_stun": "stick:b11", "seat_decoy": "stick:b12", "seat_torpedo": "stick:b8", "seat_load": "stick:b9"}

static var _shared: UiBindings

var path := UiSettings.PATH
## device -> action -> binding string, "" when unbound
var _map := {}


static func shared() -> UiBindings:
	if _shared == null:
		_shared = UiBindings.new()
		_shared.load_file()
	return _shared


func _init() -> void:
	for d in DEVICES:
		reset(d)


func reset(device: String, layout := "standard") -> void:
	var m := {}
	for id in UiActions.ALL:
		m[id] = UiActions.default_for(id, device, layout)
	_map[device] = m
	changed.emit()


func get_binding(id: String, device: String) -> String:
	return _map[device].get(id, "")


## Actions that would clash if `id` used `binding`.
func clashes(id: String, device: String, binding: String) -> Array[String]:
	var out: Array[String] = []
	if binding == "":
		return out
	for other in UiActions.ALL:
		if other != id and _map[device][other] == binding and UiActions.share_context(id, other):
			out.append(other)
	return out


## Binds and clears the same input from any action it would clash with. Returns those actions.
## The menu can never lose its last keyboard key.
func bind(id: String, device: String, binding: String) -> Array[String]:
	var hit := clashes(id, device, binding)
	if device == "keys" and "menu" in hit:
		return ["menu"]
	if binding != "" and parse(binding).is_empty():
		return []
	for o in hit:
		_map[device][o] = ""
	_map[device][id] = binding
	changed.emit()
	return hit


func unbound(device: String) -> Array[String]:
	var out: Array[String] = []
	for id in UiActions.ALL:
		if _map[device][id] == "":
			out.append(id)
	return out


## {"device", "hold": input or "", "input": input}; empty when not understood.
static func parse(binding: String) -> Dictionary:
	var cut := binding.find(":")
	if cut < 1:
		return {}
	var device := binding.left(cut)
	var rest := binding.substr(cut + 1)
	var hold := ""
	var plus := rest.find("+")
	if plus > 0 and plus < rest.length() - 1:
		hold = rest.left(plus)
		rest = rest.substr(plus + 1)
	if not _known(device, rest) or (hold != "" and not _known(device, hold)):
		return {}
	return {"device": device, "hold": hold, "input": rest}


static func _known(device: String, input: String) -> bool:
	match device:
		"key": return key_code(input) != KEY_NONE
		"mouse": return MOUSE.has(input)
		"pad": return PAD_BUTTONS.has(input) or (PAD_AXES.has(input.left(-1)) and input.right(1) in ["+", "-"])
		"stick":
			input = UiSticks.split(input)[1]
			if HATS.has(input): return true
			if input.begins_with("b"): return input.substr(1).is_valid_int() and not int(input.substr(1)) in HATS.values() # those are the hat
			return input.begins_with("a") and input.right(1) in ["+", "-"] and input.substr(1, input.length() - 2).is_valid_int()
	return false


static func key_code(name: String) -> Key:
	return OS.find_keycode_from_string(name)


## The input an event stands for, as {"device", "input", "strength"}, or empty.
static func read(event: InputEvent) -> Dictionary:
	var joy_is_pad := (event is InputEventJoypadButton or event is InputEventJoypadMotion) and UiSticks.is_pad(event)
	if event is InputEventKey:
		if event.echo:
			return {}
		var code: Key = event.physical_keycode if event.physical_keycode != KEY_NONE else event.keycode
		return {"device": "key", "input": OS.get_keycode_string(code), "strength": 1.0 if event.pressed else 0.0}
	if event is InputEventMouseButton:
		var name: Variant = MOUSE.find_key(event.button_index)
		return {} if name == null else {"device": "mouse", "input": name, "strength": 1.0 if event.pressed else 0.0}
	if event is InputEventJoypadButton:
		var b: String
		if joy_is_pad:
			var n: Variant = PAD_BUTTONS.find_key(event.button_index)
			if n == null: return {}
			b = n
		else:
			var h: Variant = HATS.find_key(event.button_index)
			b = UiSticks.join(event.device, h if h != null else "b%d" % event.button_index)
		return {"device": "pad" if joy_is_pad else "stick", "input": b, "strength": 1.0 if event.pressed else 0.0}
	if event is InputEventJoypadMotion:
		var axis: String
		if joy_is_pad:
			var n: Variant = PAD_AXES.find_key(event.axis)
			if n == null: return {}
			axis = n
		else:
			axis = UiSticks.join(event.device, "a%d" % event.axis)
		return {"device": "pad" if joy_is_pad else "stick", "input": axis, "axis": true, "strength": event.axis_value}
	return {}


## What to print on the key cap.
func glyph(id: String, device: String) -> String:
	return describe(get_binding(id, device))


static func describe(binding: String) -> String:
	var p := parse(binding)
	if p.is_empty():
		return "Not set"
	var out := _word(p["device"], p["input"])
	return out if p["hold"] == "" else "%s + %s" % [_word(p["device"], p["hold"]), out]


static func _word(device: String, input: String) -> String:
	match device:
		"key": return KEY_WORDS.get(input, input)
		"mouse": return MOUSE_WORDS[input]
		"pad": return PAD_WORDS.get(input, input.to_upper())
	var from := UiSticks.split(input)
	if from[0] > 1:
		return "Device %d, %s" % [from[0], _word(device, from[1]).to_lower()]
	if HATS.has(input):
		return {"h0u": "Hat up", "h0d": "Hat down", "h0l": "Hat left", "h0r": "Hat right"}[input]
	if input.begins_with("b"):
		return "Button %d" % (int(input.substr(1)) + 1)
	return "Axis %d %s" % [int(input.substr(1, input.length() - 2)) + 1, input.right(1)]


func load_file() -> void:
	var f := ConfigFile.new()
	if f.load(path) != OK:
		return
	var sticks: Variant = f.get_value("sticks", "order", [])
	if sticks is Array and sticks.size() <= UiSticks.MOST and sticks.all(func(g: Variant) -> bool: return g is String):
		UiSticks.order.assign(sticks)
	var fresh := [] # actions added to the game since this file was saved
	for d in DEVICES:
		if not f.has_section("bind_" + d):
			continue
		var from_before := f.has_section_key("bind_" + d, OLD_DAMPENERS)
		var old := str(f.get_value("bind_" + d, OLD_DAMPENERS, ""))
		if from_before and not old in OLD_DAMPENER_KEYS and not f.has_section_key("bind_" + d, "dampeners"):
			f.set_value("bind_" + d, "dampeners", old) # the player had chosen this one
		var old_stick: bool = d == "stick" and not f.has_section("sticks")
		for id in UiActions.ALL:
			if old_stick and OLD_STICK.has(id) and f.get_value("bind_stick", id, "") == OLD_STICK[id]:
				fresh.append([d, id])
				continue
			if from_before and MOVED.has(id) and f.get_value("bind_" + d, id, "") == MOVED[id]:
				fresh.append([d, id])
				continue
			if not f.has_section_key("bind_" + d, id):
				fresh.append([d, id])
				continue
			var v: Variant = f.get_value("bind_" + d, id)
			if v is String and (v == "" or not parse(v).is_empty()):
				_map[d][id] = v
			else:
				fresh.append([d, id])
	for n: Array in fresh:
		_map[n[0]][n[1]] = "" # so that two that move at once do not stop each other
	for n: Array in fresh:
		var usual := UiActions.default_for(n[1], n[0], UiSettings.shared().get_value("layout"))
		_map[n[0]][n[1]] = usual if clashes(n[1], n[0], usual).is_empty() else "" # never take a key the player chose
	if _map["keys"]["menu"] == "":
		_map["keys"]["menu"] = UiActions.default_for("menu", "keys")
	changed.emit()


func save_file() -> Error:
	var f := ConfigFile.new()
	f.load(path) # keep the settings section
	f.set_value("sticks", "order", UiSticks.order)
	for d in DEVICES:
		if f.has_section_key("bind_" + d, OLD_DAMPENERS):
			f.erase_section_key("bind_" + d, OLD_DAMPENERS)
		for id in UiActions.ALL:
			f.set_value("bind_" + d, id, _map[d][id])
	return f.save(path)

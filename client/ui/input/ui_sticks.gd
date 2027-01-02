class_name UiSticks
extends RefCounted
## Which joystick is which. A stick, a throttle and pedals are often three devices, and each counts its buttons and
## axes from nought, so the first keeps the plain names ("stick:a0") and the others get a number ("stick:s2a0").
## The order is kept by what the devices are, not by the order they were plugged in, so bindings survive a restart.

const MOST := 4
## Flight gear that Godot's list of controllers also holds. As controllers, half of their buttons would have no name.
const FLIGHT := "t\\.?-?16000|twcs|hotas|warthog|t-?flight|extreme 3d|attack 3|gladiator|gunfighter|vkb|virpil|\\bvpc\\b|x-?5[256]\\b|winwing|sidewinder|saitek|fighterstick|flight|throttle|rudder|pedals|yoke"
## These are never the stick itself, so they come after it when both are new.
const BESIDE := "throttle|twcs|pedal|rudder|quadrant"

static var order: Array[String] = [] ## what each number is, by GUID; two of a kind stand in it twice
static var _numbers := {} # Godot's device -> number from 1
static var _names := {} # number -> name of a connected one
static var _flight: RegEx
static var _beside: RegEx


## From a controller, with its buttons where every controller has them? Tests mark their events instead.
static func is_pad(event: InputEvent) -> bool:
	return event.has_meta("pad") or (Input.is_joy_known(event.device) and not is_flight(Input.get_joy_name(event.device)))


static func is_flight(name: String) -> bool:
	if _flight == null:
		_flight = RegEx.create_from_string("(?i)" + FLIGHT)
	return _flight.search(name) != null


## Looks at what is connected. `found` is [[device, name, guid]], from Godot unless a test gives it.
static func look(found: Array = _connected()) -> void:
	_numbers.clear()
	_names.clear()
	if _beside == null:
		_beside = RegEx.create_from_string("(?i)" + BESIDE)
	found.sort_custom(func(a: Array, b: Array) -> bool:
		var late := [_beside.search(a[1]) != null, _beside.search(b[1]) != null]
		return late[1] if late[0] != late[1] else a[0] < b[0])
	var fresh := []
	for f: Array in found:
		var at := _free_place(f[2])
		if at < 0: fresh.append(f)
		else: _seat(f, at)
	for f: Array in fresh:
		if order.size() < MOST:
			order.append(f[2])
			_seat(f, order.size() - 1)
			continue
		# All numbers are given out: take the last that nobody here has.
		for at in range(MOST - 1, -1, -1):
			if not _names.has(at + 1):
				order[at] = f[2]
				_seat(f, at)
				break


static func _connected() -> Array:
	var out := []
	for d in Input.get_connected_joypads():
		var name := Input.get_joy_name(d)
		if Input.is_joy_known(d):
			if not is_flight(name): continue
			Input.remove_joy_mapping(Input.get_joy_guid(d)) # its own buttons and axes, not a controller's
		out.append([d, name, Input.get_joy_guid(d)])
	return out


static func _free_place(guid: String) -> int:
	for i in order.size():
		if order[i] == guid and not _names.has(i + 1): return i
	return -1


static func _seat(f: Array, at: int) -> void:
	_numbers[f[0]] = at + 1
	_names[at + 1] = f[1]


## 1 for the first, and for one that we know nothing of.
static func number(device: int) -> int:
	return _numbers.get(device, 1)


## [[number, name]] of those connected, by number.
static func here() -> Array:
	var all := _names.keys()
	all.sort()
	return all.map(func(n: int) -> Array: return [n, _names[n]])


## The next connected device becomes the first, which the usual buttons are for.
static func next_first() -> void:
	var on := here()
	if on.size() < 2: return
	var a: int = on[0][0]
	var b: int = on[1][0]
	if on.size() > 2: # round all of them, so that each gets its turn
		for i in range(1, on.size()): _swap(on[i - 1][0], on[i][0])
	else:
		_swap(a, b)


static func _swap(a: int, b: int) -> void:
	var was := order[a - 1]
	order[a - 1] = order[b - 1]
	order[b - 1] = was
	var name: String = _names[a]
	_names[a] = _names[b]
	_names[b] = name
	for d: int in _numbers:
		_numbers[d] = {a: b, b: a}.get(_numbers[d], _numbers[d])


## "s2a0" -> [2, "a0"], "a0" -> [1, "a0"]
static func split(input: String) -> Array:
	if input.length() > 2 and input[0] == "s" and input[1].is_valid_int() and int(input[1]) in range(2, MOST + 1):
		return [int(input[1]), input.substr(2)]
	return [1, input]


static func join(device: int, input: String) -> String:
	var n := number(device)
	return input if n == 1 else "s%d%s" % [n, input]

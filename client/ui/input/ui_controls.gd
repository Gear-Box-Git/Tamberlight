class_name UiControls
extends Node
## Turns raw input into Godot actions, and into the FootInput and PilotInput fields of tl-core.
##
## Every id in UiActions is a real Godot action, so Input.is_action_just_pressed("use") works
## anywhere. We drive them ourselves because InputMap cannot do "hold LB and press A".
## Call foot_input() or pilot_input() once per tick.

signal device_changed(device: String)

const LEVER_SPEED := 2.5 ## of the whole engine lever, per second while its key is held
const LEAST_LIMIT := 5.0 ## m/s: with less, a ship could seem broken
const AIM_PER_PIXEL := 0.008 ## how far the mouse moves the flight stick: 125 pixels is all the way
const AIM_RETURN := 4.0 ## how fast that stick springs back, per second
const AROUND_RETURN := 5.0 ## how fast the view settles back after looking around, per second
const ZOOMS := [0.4, 3.0] ## nearest and furthest outside view, times the usual distance
const ZOOM_STEP := 1.15
const TWICE_MS := 350 ## pressing "look around" again within this puts the view straight again
const NEARLY := 0.05 ## a view let go this close to straight ahead, radians, goes back to it
const KEEP_S := 1.0 ## a view is saved once it has been still this long
const NECK := Vector2(1.9, 1.2) ## how far a driver can turn their head, radians
const LOOK_LIMIT := 1.5 ## radians up or down while standing

## "foot", "pilot", "drive", "gunner", "station" (any other working seat) or "none". Actions of the other context stay released.
## Used by menus to choose and to go back, and by the game for other things.
const MENU_KEYS: Array[String] = ["key:Enter", "key:Space", "key:Escape", "pad:a", "pad:b", "stick:b0", "stick:b1"]

## What is held down for as long as it is wanted. See the setting "hold_keys".
const HELD: Array[String] = ["tool_aim", "grab", "suit_home", "boost", "gun_slow"]

var context := "foot": set = _set_context
## A menu, the wrist device or chat is open: only "any" actions other than looking work.
var blocked := false:
	set(on):
		if blocked and not on:
			# The press that closed the menu must not also crouch or jump.
			# Nor the one that opens your gear, which also shuts it, open it again.
			for k: String in MENU_KEYS + _parsed.get("kit", []).map(func(p: Dictionary) -> String: return p["key"]):
				if _held.get(k, 0.0) > 0.0: _stale[k] = true
				_tapped.erase(k)
		blocked = on
## A patrol ship waits for an answer from somebody in a seat. The keys for that work there too, and whatever else
## is on them waits. The press that gave the answer does nothing more once it is over.
var answering := false:
	set(on):
		if on != answering:
			for id in _parsed:
				if id.begins_with("stop_"):
					for p: Dictionary in _parsed[id]:
						if _held.get(p["key"], 0.0) > 0.0: _stale[p["key"]] = true
						_tapped.erase(p["key"])
		answering = on
## A text box has the keyboard: every action stays released, so typing "v" cannot change the view.
var typing := false
## Last used: "keys", "pad" or "stick". Key hints follow it.
var device := "keys"
## The same, for what has no controls of its own, such as the slate.
static var in_hand := "keys"

var throttle := 0.0
var flight_mode := "Work"
var gear_down := true
var panels_open := false
var lift_engines := false
var autoland := false
## Of the rover being driven: 0 off, 1 near, 2 far too.
var lamps := 0
## Where its driver looks, from straight ahead: x to the left, y up.
var wheel_look := Vector2.ZERO
var _looked_s := 0.0 # seconds since they turned it
## Inertial dampeners: let go and the ship, or you in your suit, comes to rest. One switch for both.
## On every time the game starts.
var dampeners := true
## Keep the speed the ship has, with the engine lever at nothing.
var cruise := false
## The main engines go no faster, m/s. 0 is no limit.
var speed_limit := 0.0
## How fast the ship goes now, for setting those. From UiRoot.
var speed_now := 0.0
var yaw := 0.0
var pitch := 0.0
## Where a gunner aims, in the ship's own axes, radians.
var gun_yaw := 0.0
var gun_pitch := 0.0
## How far the view is turned away from straight ahead while looking around: x to the left, y up.
var around := Vector2.ZERO
var zoom := 1.0
## Which view this is, a key for `UiSettings.views`: a size of ship seen from outside, "foot", or "" for
## a pilot's own eyes. From outside a ship `around` stays where the player leaves it.
var view := "": set = _set_view
## Set while the player floats without weight, so that they can turn all the way over.
var floating := false

var _held := {} # "key:W" -> strength
var _stale := {} # held since before the controls changed, so waiting to be let go
var _tapped := {} # pressed and let go before the next poll
var _live := {}
var _mouse := Vector2.ZERO
var _aim := Vector2.ZERO
var _run := false
var _crouch := false
var _parsed := {}
var _around_ms := -TWICE_MS # when "look around" was last pressed
var _turned := 0.0 # how far the view was turned since then, radians
var _straighten := false
var _unsaved := -1.0 # seconds since the view last changed, or less than 0 when it is saved
var _axes := {} # "stick:a3" -> where it is, -1 to 1
var _rest := {} # the same, where it last counted as the player's doing
var _holds := {} # what some pair wants held down, such as "pad:rb"
var _paired := {} # those of them that are down with something else
var _alone := {} # those just let go that were not
var _on := {} # those of HELD that are on though nothing is pressed
var _was_down := {}
var _lever_waits := false # a stick's lever counts again once it has been pulled back


func _ready() -> void:
	process_priority = -100
	for id in UiActions.ALL:
		if not InputMap.has_action(id):
			InputMap.add_action(id)
	UiBindings.shared().changed.connect(_reparse)
	UiSticks.look()
	Input.joy_connection_changed.connect(_plugged)
	_reparse()


func _exit_tree() -> void:
	release_all()
	_save_view()


func _notification(what: int) -> void:
	# Alt-tabbing away must not leave an engine or a leg running.
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		release_all()


func _input(event: InputEvent) -> void:
	feed(event)


func _process(dt: float) -> void:
	poll()
	if _unsaved >= 0.0:
		_unsaved += dt
		if _unsaved > KEEP_S:
			_save_view()


func feed(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		_mouse += event.relative
		if event.relative.length() > 4.0:
			_use_device("keys")
		return
	var r := UiBindings.read(event)
	if r.is_empty():
		return
	var kind: String = r["device"]
	if r.has("axis"):
		var v: float = r["strength"]
		var name := "%s:%s" % [kind, r["input"]]
		if absf(v) > 0.5: _pair_up()
		_held[name + "+"] = _dead(v, kind)
		_held[name + "-"] = _dead(-v, kind)
		_axes[name] = v
		# A lever left at one end trembles all the time. Only a real move says what is in the player's hands.
		if absf(v) <= 0.5:
			_rest[name] = v
		elif absf(v - _rest.get(name, 0.0)) > 0.25:
			_rest[name] = v
			_use_device(kind)
		return
	var key := "%s:%s" % [kind, r["input"]]
	if r["strength"] > 0.0:
		_pair_up() # before this one is down itself
	_held[key] = r["strength"]
	if r["strength"] <= 0.0:
		if _holds.has(key) and not _paired.has(key) and not _stale.has(key):
			_alone[key] = true
		_paired.erase(key)
		_stale.erase(key)
	if r["strength"] > 0.0:
		_tapped[key] = true
		_use_device("keys" if kind in ["key", "mouse"] else kind)


## Something was pressed, so whatever "hold" buttons are down are being used as such.
func _pair_up() -> void:
	for h: String in _holds:
		if _held.get(h, 0.0) >= 0.5: _paired[h] = true


## Works out every action's strength. Runs once a frame.
func poll() -> void:
	var now := {}
	for id in UiActions.ALL:
		now[id] = _strength(id)
	_tapped.clear()
	_alone.clear()
	_keep_on(now)
	for id in now:
		var s: float = now[id]
		if s > 0.0:
			Input.action_press(id, s)
		elif _live.get(id, 0.0) > 0.0:
			Input.action_release(id)
	var before := _live
	_live = now
	for id in now:
		if now[id] >= 0.5 and before.get(id, 0.0) < 0.5:
			_pressed(id)


## With "hold" turned off in settings, one press starts these and the next one stops them.
func _keep_on(now: Dictionary) -> void:
	var hold: bool = UiSettings.shared().get_value("hold_keys")
	for id in HELD:
		var down: bool = now[id] >= 0.5
		if hold or blocked or typing or UiActions.ALL[id][0] != context:
			_on.erase(id)
		elif down and not _was_down.get(id, false):
			if _on.has(id): _on.erase(id)
			else: _on[id] = true
		_was_down[id] = down
		if not hold:
			now[id] = 1.0 if _on.has(id) else 0.0


## A stick or controller came or went. What an unplugged one held down would stay down for ever.
func _plugged(_device: int, on: bool) -> void:
	UiSticks.look()
	if on:
		return
	for d: Dictionary in [_held, _stale, _tapped, _axes, _rest, _paired]:
		for k: String in d.keys():
			if not (k.begins_with("key:") or k.begins_with("mouse:")):
				d.erase(k)


func strength(id: String) -> float:
	return _live.get(id, 0.0)


func release_all() -> void:
	_held.clear()
	_stale.clear()
	_tapped.clear()
	_on.clear()
	_alone.clear()
	_paired.clear()
	_mouse = Vector2.ZERO
	_aim = Vector2.ZERO
	for id in _live:
		if _live[id] > 0.0:
			Input.action_release(id)
	_live = {}
	_run = false
	if not stays():
		around = Vector2.ZERO


## Shuts the engines whatever the lever says.
func cut_engines() -> void:
	throttle = 0.0
	cruise = false
	_lever_waits = true


## Fields of tl_core::msg::FootInput. move_dir: +X right, +Y up, -Z forward.
func foot_input(dt: float) -> Dictionary:
	var look := _look(dt)
	yaw = wrapf(yaw - look.x, -PI, PI)
	var flip := -1.0 if UiSettings.shared().get_value("invert_look") else 1.0
	var to := pitch - look.y * flip
	if floating:
		pitch = wrapf(to, -PI, PI)
	elif absf(pitch) > LOOK_LIMIT: # weight came back while upside down: come upright, not in one jump
		pitch = move_toward(pitch, signf(pitch) * LOOK_LIMIT, dt * 4.0)
	else:
		pitch = clampf(to, -LOOK_LIMIT, LOOK_LIMIT)
	var m := Vector3(
		strength("foot_right") - strength("foot_left"),
		strength("foot_up") - strength("foot_down"),
		strength("foot_back") - strength("foot_forward"))
	var hold_run: bool = UiSettings.shared().get_value("hold_run")
	var hold_crouch: bool = UiSettings.shared().get_value("hold_crouch")
	if Vector2(m.x, m.z).length() < 0.1 and not hold_run:
		_run = false
	return {
		"move_dir": m.limit_length(1.0), "yaw": yaw, "pitch": pitch, "dampeners": dampeners,
		"roll": strength("foot_roll_left") - strength("foot_roll_right") if floating else 0.0,
		"run": strength("foot_run") > 0.5 if hold_run else _run,
		"crouch": strength("foot_down") > 0.5 if hold_crouch else _crouch,
		"jump": strength("foot_up") > 0.5,
		"hold": floating and strength("grab") > 0.5,
		"home": floating and strength("suit_home") > 0.5,
	}


## Fields of tl_core::ship::PilotInput.
## Turning is right-handed: nose up, yaw left and roll left are positive.
func pilot_input(dt: float) -> Dictionary:
	var opts := UiSettings.shared()
	var look := _look(dt, true)
	# The binding for "nose up" is stick back. Without "pull back to climb" axes swap over.
	var up := _soft(strength("pitch_up") - strength("pitch_down"))
	if not opts.get_value("invert_pitch") and device != "keys":
		up = -up
	var mouse_up: float = look.y if opts.get_value("invert_pitch") else -look.y
	var rot := Vector3(
		clampf(up + mouse_up, -1, 1),
		clampf(_soft(strength("yaw_left") - strength("yaw_right")) - look.x, -1, 1),
		clampf(_soft(strength("roll_left") - strength("roll_right")), -1, 1))
	var lever := _lever()
	if lever >= 0.0 and lever < 0.05:
		_lever_waits = false
	if lever >= 0.0:
		throttle = 0.0 if _lever_waits else lever
	else:
		throttle = clampf(throttle + (strength("throttle_up") - strength("throttle_down")) * dt * LEVER_SPEED, 0, 1)
	if throttle > 0.02:
		cruise = false # the pilot has the lever again
	return {
		"translate": Vector3(
			strength("push_right") - strength("push_left"),
			strength("push_up") - strength("push_down"),
			strength("push_back") - strength("push_forward")),
		"rotate": rot, "throttle": throttle, "boost": strength("boost") > 0.5, "mode": flight_mode,
		"gear_down": gear_down, "panels_open": panels_open, "lift_engines": lift_engines,
		"assists": {
			"hold_velocity": dampeners, "limit_g": opts.get_value("assist_g"),
			"prevent_stall": opts.get_value("assist_stall"), "autoland": autoland,
			"cruise": cruise, "speed_limit": speed_limit, "landing": opts.get_value("assist_landing"),
		},
		"trigger": _trigger("fire", "fire_stun"),
	}


## Fields of tl_core::rover::DriveInput, and `look`. `behind`: seen from outside, where the view goes all the way round.
## Left alone while driving, the view comes back to the road.
func drive_input(dt: float, behind: bool, speed: float) -> Dictionary:
	var by := _look(dt)
	var flip := -1.0 if UiSettings.shared().get_value("invert_look") else 1.0
	_looked_s = 0.0 if by.length() > 0.001 else _looked_s + dt
	wheel_look -= Vector2(by.x, by.y * flip)
	wheel_look.x = wrapf(wheel_look.x, -PI, PI) if behind else clampf(wheel_look.x, -NECK.x, NECK.x)
	wheel_look.y = clampf(wheel_look.y, -NECK.y, NECK.y)
	if _looked_s > 1.5 and absf(speed) > 2.0:
		wheel_look *= exp(-2.5 * dt)
	return {
		"throttle": clampf(strength("drive_forward") - strength("drive_back"), -1, 1),
		"steer": clampf(strength("drive_left") - strength("drive_right"), -1, 1),
		"brake": strength("drive_brake") > 0.5, "lamps": lamps, "look": wheel_look,
	}


## The gun fields of PilotInput, for somebody at a turret. Everything about flying stays as it is.
func gunner_input(dt: float) -> Dictionary:
	var look := _look(dt) * (0.35 if strength("gun_slow") > 0.5 else 1.0)
	gun_yaw = wrapf(gun_yaw - look.x, -PI, PI)
	var flip := -1.0 if UiSettings.shared().get_value("invert_look") else 1.0
	gun_pitch = clampf(gun_pitch - look.y * flip, -LOOK_LIMIT, LOOK_LIMIT)
	var way := Basis.from_euler(Vector3(gun_pitch, gun_yaw, 0)) * Vector3.FORWARD
	return {"aim": way, "trigger": _trigger("gun_fire", "gun_stun")}


## Bit 1 is the guns, bit 2 the stunners, as in tl-core.
func _trigger(guns: String, stunners: String) -> int:
	return int(strength(guns) > 0.5) | int(strength(stunners) > 0.5) << 1


## Whether the view stays where the player turns it.
func stays() -> bool:
	return view not in ["", "foot"]


func _set_view(to: String) -> void:
	if to == view:
		return
	_save_view()
	view = to
	_straighten = false
	var kept: Array = UiSettings.shared().views.get(to, [0.0, 0.0, 1.0])
	around = Vector2(wrapf(kept[0], -PI, PI), clampf(kept[1], -LOOK_LIMIT, LOOK_LIMIT)) if stays() else Vector2.ZERO
	zoom = clampf(kept[2], ZOOMS[0], ZOOMS[1])


func _save_view() -> void:
	if _unsaved >= 0.0 and view != "":
		var to := Vector2.ZERO if _straighten or not stays() else around
		UiSettings.shared().keep_view(view, [to.x, to.y, zoom])
	_unsaved = -1.0


func _pressed(id: String) -> void:
	if id == "autoland":
		cruise = false
	match id:
		"look_around":
			_straighten = stays() and _turned < NEARLY and Time.get_ticks_msec() - _around_ms < TWICE_MS
			_around_ms = -TWICE_MS if _straighten else Time.get_ticks_msec()
			_turned = 0.0
			if _straighten:
				_unsaved = 0.0
		"foot_run": _run = not _run
		"foot_down": _crouch = not _crouch
		"foot_up": _crouch = false
		"throttle_cut":
			throttle = 0.0
			cruise = false
		"cruise":
			var on := not cruise
			cut_engines()
			cruise = on
		"speed_limit": speed_limit = maxf(roundf(speed_now), LEAST_LIMIT) if speed_limit == 0.0 else 0.0
		"gear": gear_down = not gear_down
		"panels": panels_open = not panels_open
		"lift_engines": lift_engines = not lift_engines
		"autoland": autoland = not autoland
		"drive_lamps": lamps = (lamps + 1) % 3
		"dampeners":
			if not blocked and (context == "pilot" or floating):
				dampeners = not dampeners
		"zoom_in", "zoom_out":
			if not blocked:
				zoom = clampf(zoom * (ZOOM_STEP if id == "zoom_out" else 1.0 / ZOOM_STEP), ZOOMS[0], ZOOMS[1])
				_unsaved = 0.0
		"flight_mode":
			flight_mode = {"Work": "Travel", "Travel": "Air", "Air": "Work"}[flight_mode]


## How hard this is pressed even while a menu is up, for a screen that takes such keys itself.
func held(id: String) -> float:
	return 0.0 if typing else _bound(id)


func _strength(id: String) -> float:
	if typing or not _here(id) or blocked and UiActions.ALL[id][0] != "any":
		return 0.0
	if blocked and id.begins_with("look_"):
		return 0.0
	return _bound(id)


## Whether this can be done where the player is.
func _here(id: String) -> bool:
	return UiActions.ALL[id][0] in ["any", context] or answering and id.begins_with("stop_")


func _bound(id: String) -> float:
	var best := 0.0
	for p in _parsed.get(id, []):
		if answering and not id.begins_with("stop_") and _answers(p):
			continue
		var s := _raw(p["key"])
		# RB straps a crate and RB with X takes a gun. Which one it is shows only when RB is let go.
		if p["hold"] == "" and _holds.has(p["key"]) and not id in HELD:
			s = 1.0 if _alone.has(p["key"]) else 0.0
		if s <= 0.0:
			continue
		if p["hold"] != "":
			if _raw(p["hold"]) < 0.5:
				continue
		elif _covered(p["key"]):
			continue
		best = maxf(best, s)
	return best


func _answers(p: Dictionary) -> bool:
	return _parsed.keys().any(func(id: String) -> bool: return id.begins_with("stop_") and p in _parsed[id])


## The key that sat you down must not also stand you up again, so whatever is held as the controls
## change between walking and flying only counts once it has been let go. Levers are where they are.
func _set_context(to: String) -> void:
	if to != context and not "none" in [to, context]:
		_tapped.clear()
		for key: String in _held:
			if _held[key] > 0.0 and not (key.ends_with("+") or key.ends_with("-")):
				_stale[key] = true
		cruise = false
		speed_limit = 0.0
	context = to


func _raw(key: String) -> float:
	if _stale.has(key):
		return 0.0
	return maxf(_held.get(key, 0.0), 1.0 if _tapped.has(key) else 0.0)


## A plain binding gives way when the same input is part of a held pair.
func _covered(key: String) -> bool:
	for id in _parsed:
		if not _here(id):
			continue
		for p in _parsed[id]:
			if p["hold"] != "" and p["key"] == key and _raw(p["hold"]) >= 0.5:
				return true
	return false


func _reparse() -> void:
	_parsed.clear()
	for id in UiActions.ALL:
		var list := []
		for d in UiBindings.DEVICES:
			var p := UiBindings.parse(UiBindings.shared().get_binding(id, d))
			if not p.is_empty():
				list.append({
					"key": "%s:%s" % [p["device"], p["input"]],
					"hold": "" if p["hold"] == "" else "%s:%s" % [p["device"], p["hold"]],
				})
		_parsed[id] = list
	_holds.clear()
	for list: Array in _parsed.values():
		for p: Dictionary in list:
			if p["hold"] != "": _holds[p["hold"]] = true


## A flight stick's throttle lever sets power directly. -1 when there is none in use.
func _lever() -> float:
	if device != "stick" or context != "pilot" or blocked:
		return -1.0
	var p := UiBindings.parse(UiBindings.shared().get_binding("throttle_up", "stick"))
	if p.is_empty() or p["hold"] != "" or not p["input"].right(1) in ["+", "-"]:
		return -1.0
	var axis: String = "stick:" + p["input"].left(-1)
	if not _axes.has(axis):
		return -1.0
	var at: float = _axes[axis] * (1.0 if p["input"].right(1) == "+" else -1.0)
	# Few levers reach their very ends.
	return clampf(remap(at, -0.97, 0.97, 0, 1), 0, 1)


## Radians on foot; -1..1 deflection when flying. x is right, y is down.
func _look(dt: float, flying := false) -> Vector2:
	var opts := UiSettings.shared()
	var mouse := _mouse * float(opts.get_value("mouse_look"))
	_mouse = Vector2.ZERO
	if blocked:
		mouse = Vector2.ZERO
	var held := strength("look_around") > 0.5
	var stick := Vector2(strength("look_right") - strength("look_left"), strength("look_down") - strength("look_up")) * dt * 2.6 * float(opts.get_value("stick_look"))
	if held or (flying and stick != Vector2.ZERO):
		var by := stick + (mouse * 0.0025 if held else Vector2.ZERO)
		_turned += by.length()
		if by != Vector2.ZERO and (_turned > NEARLY or not _straighten):
			_straighten = false
			_unsaved = 0.0
		around = Vector2(wrapf(around.x - by.x, -PI, PI), clampf(around.y - by.y * (-1.0 if opts.get_value("invert_look") else 1.0), -LOOK_LIMIT, LOOK_LIMIT))
	elif not stays() or around.length() < NEARLY:
		around *= exp(-AROUND_RETURN * dt)
	if _straighten:
		around *= exp(-AROUND_RETURN * dt)
		_straighten = around.length() > 0.002
	if held:
		mouse = Vector2.ZERO
		stick = Vector2.ZERO
	if blocked:
		return Vector2.ZERO
	if flying:
		# The mouse moves a stick that springs back to the middle.
		_aim = (_aim * exp(-AIM_RETURN * dt) + mouse * AIM_PER_PIXEL).limit_length(1.0)
		return _aim
	return mouse * 0.0025 + stick


## Less near the middle and the same at the ends. Keys are all or nothing, so they stay as they are.
func _soft(v: float) -> float:
	return lerpf(v, v * v * v, UiSettings.shared().get_value("soft_middle"))


func _dead(v: float, kind: String) -> float:
	var d: float = UiSettings.shared().get_value("stick_deadzone" if kind == "stick" else "deadzone")
	return clampf((v - d) / (1.0 - d), 0, 1)


func _use_device(d: String) -> void:
	if d != device:
		device = d
		in_hand = d
		device_changed.emit(d)

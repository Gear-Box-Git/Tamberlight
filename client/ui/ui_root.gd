class_name UiRoot
extends CanvasLayer
## The whole interface. Boot adds res://ui/ui_root.tscn once and leaves it there.
## It finds the Game autoload by itself and decides which screen is up.

signal screen_changed(name: String) ## "" when only the HUD shows
signal suits_asked(there: Dictionary) ## at an outfitter: the suits and armour behind the same counter
signal look_done ## the character creator closed after a player's first look was chosen

## Whether the character creator opens by itself for a player who has no look. Boot turns it off for captures and
## automatic runs, and it is off from the start under a script, such as the tests.
static var ask_for_look := not ("-s" in OS.get_cmdline_args() or "--script" in OS.get_cmdline_args())

const SCREENS := {
	"title": preload("res://ui/screens/title_screen.gd"),
	"look": preload("res://ui/screens/look_screen.gd"),
	"clothes": preload("res://ui/screens/clothes_screen.gd"),
	"outfitter": preload("res://ui/screens/clothes_screen.gd"),
	"servers": preload("res://ui/screens/servers_screen.gd"),
	"pause": preload("res://ui/screens/pause_screen.gd"),
	"settings": preload("res://ui/screens/settings_screen.gd"),
	"credits": preload("res://ui/screens/credits_screen.gd"),
	"map": preload("res://ui/screens/map_screen.gd"),
	"jobs": preload("res://ui/screens/jobs_screen.gd"),
	"begin": preload("res://ui/screens/begin_screen.gd"),
	"trade": preload("res://ui/screens/trade_screen.gd"),
	"ships": preload("res://ui/screens/ships_screen.gd"),
	"yard": preload("res://ui/screens/yard_screen.gd"),
	"works": preload("res://ui/screens/works_screen.gd"),
	"contract": preload("res://ui/screens/contract_screen.gd"),
	"swap": preload("res://ui/screens/swap_screen.gd"),
	"bench": preload("res://bases/craft_screen.gd"),
	"stores": preload("res://bases/stores_screen.gd"),
	"base": preload("res://bases/base_screen.gd"),
	"base_stores": preload("res://bases/stores_screen.gd"),
	"bases": preload("res://bases/homes_screen.gd"),
	"stories": preload("res://ui/screens/stories_screen.gd"),
	"talk": preload("res://ui/screens/talk_screen.gd"),
	"people": preload("res://ui/screens/people_screen.gd"),
	"nearby": preload("res://ui/screens/nearby_screen.gd"),
	"wrist": preload("res://ui/wrist/wrist_flat.gd"),
	"test": preload("res://test/test_screen.gd"),
	"shelf": preload("res://fight/shelf_screen.gd"),
	"systems": preload("res://combat/systems_screen.gd"),
	"fitting": preload("res://engineering/fitting_screen.gd"),
	"suit_locker": preload("res://gear/locker/suit_locker.gd"),
	"workbench": preload("res://gear/locker/workbench.gd"),
	"range": preload("res://gear/locker/range_screen.gd"),
	"kit": preload("res://gear/kit/kit_screen.gd"),
}
const MOVES: Array[String] = ["ui_up", "ui_down", "ui_left", "ui_right", "ui_accept", "ui_focus_next", "ui_focus_prev"]
## Sound bus for each volume setting. Missing buses are skipped.
const BUSES := {"vol_main": "Master", "vol_effects": "Effects", "vol_speech": "Speech", "vol_music": "Music", "vol_voice": "Voice"}

var state := UiState.new()
var link: UiGameLink
var sound: UiSound
var controls: UiControls
var keyboard: UiKeyboard ## keys on the screen, for a controller or stick
var quit := func() -> void: get_tree().quit()
var _burn := {} ## the burn as it was a frame ago
var _next_by := 0 ## When to stop waiting for the second burn of a course that goes round a moon.
var _gave_up := false ## the pilot took the course away
var _plot_later := "" ## a place chosen before taking the pilot's seat
var _autoland := false
## Share of a tank a landing from space may take, with a little to spare, and metres that count as high.
const LANDING_FUEL := 0.4
const HIGH := 30_000.0
var _warming := false
var _damped := false
var _grip := 1.0 ## on the crossing, when it was last seen warming
var _crossing_to := ""
var _hull_last := 0.0 ## a frame ago
var _stuck_at := Vector3.INF ## where the pushing began; for a ship only x, its distance from the pad
var _stuck := 0.0 # seconds of pushing without moving; below 0 for a while after saying so
var _hull := -1.0 # as last spoken of; below 0 when there is none
var hud: UiHud
var screen: UiScreen
var screen_name := ""
## The 3D slate on the player's arm, once the character has one. Until then a flat one shows.
var slate: UiWristSlate

var _backdrop: ColorRect
var _trail: Array[String] = [] # screens to return to
var _player := "Pilot"
var _joining := false
var _untold: Array = [] ## how the joining goes, [words, tone], for when a screen that can say it is up again
var _wrist_page := "" ## the page the flat wrist was on, to come back to
var _chatting := false
var _beginning := false # there was a first job to choose, as last heard
var _begin_waits := false # it could not come up yet, because something else was open
var _shown_frame := -1 # focus moving by itself as a screen opens makes no sound
var _look_asked := false ## once for each time we join


func _ready() -> void:
	if not InputMap.has_action("ui_click"):
		InputMap.add_action("ui_click")
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		InputMap.action_add_event("ui_click", click)
	# Godot gives these two no part in menus.
	for pair: Array in [["ui_accept", JOY_BUTTON_A], ["ui_cancel", JOY_BUTTON_B]]:
		var b := InputEventJoypadButton.new()
		b.button_index = pair[1]
		b.device = -1
		if not InputMap.action_has_event(pair[0], b):
			InputMap.action_add_event(pair[0], b)
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	var w := get_window()
	w.content_scale_size = Vector2i(UiStyle.REF)
	w.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	w.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	controls = UiControls.new()
	add_child(controls)
	link = UiGameLink.new(state)
	add_child(link)
	add_child(UiSuitLamp.make(controls, link))
	sound = UiSound.new(state)
	get_viewport().gui_focus_changed.connect(_on_focus)
	hud = UiHud.new()
	hud.setup(state, link, controls)
	var fight := CombatHud.make(state)
	fight.visible_now = func() -> bool: return hud.visible and not hud.quiet
	fight.avoid = hud.blocks
	add_child(fight)
	add_child(hud)
	keyboard = UiKeyboard.make(controls, sound)
	hud.chat_open.connect(func(on: bool) -> void:
		_chatting = on
		_settle()
		if not on:
			keyboard.close()
		elif controls.device != "keys":
			keyboard.open(hud.chat.edit))
	_backdrop = ColorRect.new()
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = preload("res://ui/theme/backdrop.gdshader")
	_backdrop.material = m
	_backdrop.visible = false
	add_child(_backdrop)
	state.changed.connect(_on_state)
	link.told.connect(_on_told)
	add_child(keyboard) # last, so that it hears presses first
	link.ended.connect(func(reason: String) -> void:
		if _joining and reason != "" and not state.connected:
			join_failed(reason))
	UiSettings.shared().changed.connect(_apply)
	for k in UiSettings.SPEC:
		if UiSettings.shared().get_value(k) != UiSettings.SPEC[k][2] or k in ["window", "vsync"]:
			_apply(k)
	Quality.follow(self, func() -> void: Quality.shared().apply_to(get_viewport()))
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	var game := get_node_or_null("/root/Game")
	if game != null:
		link.attach(game)
		link.pull()
	if state.connected:
		_settle()
	else:
		open("title")


func _process(dt: float) -> void:
	sound.look()
	if state.connected and get_window().has_focus() \
			and Quality.shared().watch(RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()), dt):
		state.notice.emit("Graphics lowered to %s to keep the game smooth" % UiSettings.LEVEL_WORDS[Quality.shared().preset()], "")
	controls.context = state.context if state.context in ["foot", "pilot", "drive", "gunner"] else "none"
	if UiState.at_station(state.combat, state.context, state.person):
		controls.context = "station"
	controls.speed_now = float(state.ship.get("speed", 0.0))
	_watch_burn()
	_watch_autoland()
	_watch_wick()
	_watch_damper()
	_watch_hull()
	_watch_stuck(dt)
	_ask_first_look()
	state.dampeners = controls.dampeners
	if screen is UiSettingsScreen and (screen as UiSettingsScreen).is_listening():
		return
	if keyboard.took_the_press():
		controls.typing = controls.typing or keyboard.is_open()
		return
	if hud.chat_closed_frame == Engine.get_process_frames():
		return
	if screen != null:
		if get_viewport().gui_get_focus_owner() == null and MOVES.any(func(a: String) -> bool: return Input.is_action_just_pressed(a)):
			screen.first_focus() # a click beside a text field takes the focus away
		controls.typing = get_viewport().gui_get_focus_owner() is LineEdit
		var leave := Input.is_action_just_pressed("menu") or Input.is_action_just_pressed("ui_cancel")
		if leave and screen_name != "title":
			sound.play("back")
		elif _pressed_button():
			sound.play("ok")
		if leave:
			if not screen.back():
				close()
		elif screen_name in ["wrist", "systems", "test"] and Input.is_action_just_pressed("test_menu" if screen_name == "test" else screen_name):
			close()
	elif not _chatting:
		if slate != null and slate.raised():
			if Input.is_action_just_pressed("wrist") or (Input.is_action_just_pressed("menu") and not slate.apps.back()):
				slate.close()
				_settle()
		elif Input.is_action_just_pressed("menu"):
			open("pause")
		elif Input.is_action_just_pressed("answer") and state.tale().get("ask") != null:
			open("talk")
		elif Input.is_action_just_pressed("wrist"):
			open("wrist")
		elif state.testing and Input.is_action_just_pressed("test_menu"):
			open("test")
		elif Input.is_action_just_pressed("helmet") and state.context == "foot" and not "helmet" in UiActions.NOT_YET:
			link.request({"type": "Helmet", "on": not state.person.get("helmet", false)}, UiWords.HELMET)
		elif Input.is_action_just_pressed("kit") and not state.fight.is_empty() and not state.fight.get("down", false):
			open("kit")
		elif Input.is_action_just_pressed("systems") and not state.combat.is_empty():
			open("systems")


## Somebody new chooses how they look before anything else. Not in a test world, which is for looking for faults.
## Asked here and not when the facts arrive, because they arrive one at a time.
## The choice of a first job waits beneath it.
func _ask_first_look() -> void:
	if not state.connected:
		_look_asked = false
	elif ask_for_look and not _look_asked and state.look_known and state.look.is_empty() and not state.testing \
			and (screen == null or screen_name == "begin") and not _chatting and not (slate != null and slate.raised()):
		_look_asked = true
		open("look")


## The lever is still at full when a burn ends, and would carry the ship straight past the place.
func _watch_burn() -> void:
	var b := state.burn
	if not b.is_empty():
		_next_by = 0
	elif _next_by > 0 and Time.get_ticks_msec() > _next_by:
		_next_by = 0
		controls.cut_engines()
		state.notice.emit("No way on from here. Set the course again on the map", "attention")
	if _plot_later != "" and state.context == "pilot" and not state.retrying:
		var place := _plot_later
		_plot_later = ""
		if b.is_empty() and not near(place):
			_set_course(place)
	if b.is_empty() and not _burn.is_empty() and state.context == "pilot" and not state.retrying:
		var how: String = state.ship.get("burn_ended", "")
		if _burn.get("state") == "burning" and how == "arrived" and _burn.get("round") != null:
			# The second burn is plotted by itself, and the lever stays open for it.
			_next_by = Time.get_ticks_msec() + 3000
			state.notice.emit("Round %s. Now on to %s" % [_burn["round"], _burn.get("to", "")], "good")
		elif _burn.get("state") == "burning":
			controls.cut_engines()
			if how != "arrived" and (how != "" or float(_burn.get("left_s", 0.0)) > 2.0):
				state.notice.emit("The burn stopped early. %s" % _why_no_burn(), "danger")
			else:
				state.notice.emit("The burn is over. Engines off", "good")
		elif _burn.get("waits", false):
			pass # it was the other ship's course, and the server says what became of it
		elif state.ship.get("burn_ended", "") == "strayed" and not state.destination.is_empty() and str(state.wick.get("to", "")) == "":
			link.set_course(str(state.destination["body"]), "set_course") # from here, without bothering the pilot
		elif not _gave_up:
			state.notice.emit("The course to %s was dropped. %s" % [_burn.get("to", ""), _why_no_burn()], "attention")
	_burn = b


## What ended a burn or its plan: what the game says, or else what the facts show.
func _why_no_burn() -> String:
	var v := state.ship
	var told: String = UiWords.BURN_ENDED.get(v.get("burn_ended", ""), "")
	if told != "" and not v.get("panels_lost", false): return told
	if v.get("hull") != null and v["hull"] <= 0.0: return "The ship is wrecked"
	if v.get("fuel") != null and v["fuel"] <= 0.0: return "No fuel"
	if v.get("panels_lost", false): return "The heat panels are torn off"
	if _burn.get("state") == "burning":
		if controls.flight_mode != "Travel": return "You left travel mode"
		if not controls.panels_open: return "The heat panels were shut"
	return "Set it again on the map"


## The landing computer needs a pad from the tower, or a moon with open ground below. Left on, it would
## take the next one by surprise.
func _watch_autoland() -> void:
	var landing: String = state.landing.get("state", "")
	var may: bool = state.context == "pilot" and landing in ["cleared", "open"] and not state.landing.get("leaving", false)
	if controls.autoland and may and not _autoland and landing == "open":
		_to_open_ground()
	if controls.autoland and not may:
		controls.autoland = false
		if landing in ["landed", "down"]:
			_at_rest()
		if not _autoland and state.context == "pilot":
			state.notice.emit("Ask the tower for a pad first (%s)" % UiBindings.shared().glyph("tower", controls.device), "attention")
		elif state.context == "pilot" and not landing in ["landed", "down"] and not state.landing.get("leaving", false):
			state.notice.emit("The landing computer is off, you have no pad now", "attention")
	_autoland = controls.autoland
	state.landing_itself = _autoland


## It works in air mode with the panels shut, and a beginner should not have to know. Says where it is
## going, because whoever wanted a port has to ask the tower.
func _to_open_ground() -> void:
	controls.flight_mode = "Air"
	controls.panels_open = false
	var fuel: Variant = state.ship.get("fuel")
	var where: String = "at %s" % state.landing["base"] if state.landing.has("base") else "on open ground"
	if fuel != null and fuel < LANDING_FUEL and float(state.landing.get("height", state.ship.get("height", 0.0))) > HIGH:
		state.notice.emit("Landing %s. The fuel may not last from this high" % where, "danger")
	else:
		state.notice.emit("Landing %s. For a port, ask its tower (%s)" % [where, UiBindings.shared().glyph("tower", controls.device)], "")


## The levers are where they were in the air, and would take a ship that was set down off again.
func _at_rest() -> void:
	controls.cut_engines()
	controls.gear_down = true
	controls.lift_engines = false


## The same after a crossing. If the wick went out instead, the glass is lost, so say so and why.
func _watch_wick() -> void:
	var w := state.wick
	var warming: bool = w.get("state", "") == "warming"
	if _warming and not warming and not w.is_empty() and w.get("to", "") == "" and state.context == "pilot" and not state.retrying:
		controls.cut_engines()
		if w.get("short", false):
			state.notice.emit("Pulled out short of %s by a damper" % _crossing_to, "danger")
		elif float(w.get("dark_s", 0.0)) > 0.0:
			state.notice.emit("You are across", "good")
		else:
			var why: String = UiWords.WICK["damped"] if _damped and _grip < 0.1 else UiWords.wick_trouble(w)
			state.notice.emit("The wick went out and its glass is lost" + (". " + why if why != "" else ""), "danger")
	elif _warming and not warming and state.context == "foot" and not state.retrying:
		state.notice.emit("The wick went out and its glass is lost. It needs a pilot in the seat", "danger")
	var damped: bool = warming and w.get("damped") is Dictionary
	if damped and not _damped:
		state.notice.emit("A damper is on you. Steer to hold the flame in the ring", "danger")
	_damped = damped
	_warming = warming
	if warming:
		_crossing_to = str(w.get("to", ""))
		_grip = float(w["flame"].get("grip", 1.0)) if w.get("flame") is Dictionary else 1.0


## The damper of the ship we fly. The server has the last word on whether it may.
func _watch_damper() -> void:
	if state.damper.is_empty() or state.context != "pilot" or controls.blocked or not Input.is_action_just_pressed("damper"):
		return
	link.set_damper(not state.damper.get("on", false))


## A knock shows at once, not only once the hull is nearly gone.
func _watch_hull() -> void:
	var now: Variant = state.ship.get("hull") if state.context == "pilot" else null
	if now != null and _hull >= 0.0 and _hull_last - now > 0.004 and controls.device == "pad":
		var hard: float = clampf((_hull_last - now) * 8.0, 0.25, 1.0) * UiSettings.shared().get_value("rumble")
		for pad in Input.get_connected_joypads():
			Input.start_joy_vibration(pad, hard, hard, 0.25)
	_hull_last = now if now != null else 0.0
	if now != null and _hull == 0.0 and now > 0.0:
		_at_rest()
		state.notice.emit("Towed to port and patched up", "good")
	if now == null or now > _hull:
		_hull = -1.0 if now == null else now
	elif _hull - now >= 0.05:
		_hull = now
		if now > 0.0:
			state.notice.emit("The hull took a knock, %s left" % UiWords.percent(now), "danger" if now < 0.25 else "attention")


## The server tows a ship that stands still near a port when asked in chat, but nobody would guess that.
func _watch_stuck(dt: float) -> void:
	if _stuck < 0.0:
		_stuck = minf(_stuck + dt, 0.0)
		return
	if state.context == "foot":
		_stuck_on_foot(dt)
		return
	var pushing := controls.throttle > 0.5 or ["push_forward", "push_back", "push_left", "push_right", "push_up"].any(func(a: String) -> bool: return controls.strength(a) > 0.5)
	# On its legs with the lift engines off, or behind a shut door, the ship is not stuck: the hints say what to do.
	var free: bool = state.context == "pilot" and controls.lift_engines and state.landing.get("state", "") in ["cleared", "none", ""] \
			and float(state.landing.get("door_s", 0.0)) <= 0.0 and float(state.ship.get("hull", 1.0)) > 0.0
	# A ship jammed in a doorway shakes, so its speed alone does not tell.
	var at := float(state.landing.get("distance", 0.0))
	var still: bool = state.ship.get("speed") != null and (state.ship["speed"] < 0.5 or (at > 0.0 and state.ship["speed"] < 5.0 and absf(at - _stuck_at.x) < 2.0))
	if not (pushing and free and still and state.here != ""):
		_stuck = 0.0
		_stuck_at.x = at
		return
	_stuck += dt
	if _stuck >= 8.0:
		_stuck = -60.0
		state.notice.emit("Stuck? Type /tow in chat (%s) to be towed to a pad, for 150 credits" % UiBindings.shared().glyph("chat", controls.device), "attention")


func _stuck_on_foot(dt: float) -> void:
	var walking := ["foot_forward", "foot_back", "foot_left", "foot_right"].any(func(a: String) -> bool: return controls.strength(a) > 0.5)
	if not walking or link.spot == Vector3.INF or link.spot.distance_to(_stuck_at) > 0.5:
		_stuck = 0.0
		_stuck_at = link.spot
		return
	_stuck += dt
	if _stuck >= 8.0:
		_stuck = -60.0
		state.notice.emit("Stuck? Type /back in chat (%s) or choose Bring me back in the menu" % UiBindings.shared().glyph("chat", controls.device), "attention")


## Opens a screen by name. `page` picks a wrist app or a settings page.
func open(name: String, page := "") -> void:
	if name == "quit":
		quit.call()
		return
	if name == "controls":
		open("settings", "keys")
		return
	if name == "jobs" and not state.begin.is_empty():
		name = "begin" # no other work before the first
	if name == "crew":
		open("wrist", "Crew")
		return
	if name == "wrist" and slate != null:
		_drop()
		_trail.clear()
		slate.apps.open_app(page if page != "" else "Jobs")
		slate.open()
		_settle()
		return
	if not SCREENS.has(name):
		push_warning("No screen called %s" % name)
		return
	if name in _trail: # going round between screens that lead to each other
		_trail = _trail.slice(0, _trail.find(name))
	elif screen_name != "" and screen_name != name:
		_trail.append(screen_name)
	_show(name, page)


## Leaves the current screen for the one before it, or for the game.
func close() -> void:
	if screen_name == "title":
		return
	if _joining and screen_name == "servers": # the settings can be looked at while a game starts
		_give_up()
	if not _trail.is_empty():
		var before: String = _trail.pop_back()
		_show(before, _wrist_page if before == "wrist" else "")
	elif state.connected:
		_drop()
		_settle()
		if _begin_waits:
			_offer_begin()
	else:
		_show("title", "")


func close_all() -> void:
	_trail.clear()
	_drop()
	_settle()
	if _begin_waits and state.connected:
		_offer_begin()


## Whether the player looks at their wrist, on the arm itself or flat, so that the others can be shown it.
func is_reading() -> bool:
	return screen is UiWristFlat or (slate != null and slate.raised())


## The character calls this when its arm has a slate. Pass null when the body goes away or cannot be
## seen from its own eyes: then the flat one shows instead.
func use_slate(s: UiWristSlate) -> void:
	if s == slate:
		return
	if is_instance_valid(slate) and slate.raised():
		slate.close()
	slate = s
	_settle()
	if s != null and not s.folded.is_connected(_settle):
		s.apps.course_chosen.connect(_set_course)
		s.apps.go.connect(func(to: String) -> void:
			s.close()
			open(to))
		s.folded.connect(_settle)


func _input(event: InputEvent) -> void:
	if slate != null and slate.raised() and screen == null:
		if event is InputEventMouse:
			var cam := get_viewport().get_camera_3d()
			if cam != null and slate.send_mouse(cam, event):
				get_viewport().set_input_as_handled()
		elif slate.send_event(event):
			get_viewport().set_input_as_handled()


## A button was just used, by key, controller or mouse.
func _pressed_button() -> bool:
	var c: Control = null
	if Input.is_action_just_pressed("ui_accept"):
		c = get_viewport().gui_get_focus_owner()
	elif Input.is_action_just_pressed("ui_click"):
		c = get_viewport().gui_get_hovered_control()
	return c is BaseButton and not (c as BaseButton).disabled


func _on_focus(_to: Control) -> void:
	if screen != null and Engine.get_process_frames() > _shown_frame + 2:
		sound.play("move")


func _show(name: String, page: String) -> void:
	_drop()
	_shown_frame = Engine.get_process_frames()
	screen_name = name
	screen = SCREENS[name].new()
	screen.setup(state, link, controls)
	if name == "wrist" and page != "":
		screen.start_app = page
	if name == "map" and UiMapView.PLACES.has(page):
		screen.look_at_first = page
	if name == "outfitter":
		screen.at_shop = true
		screen.suits.connect(func(there: Dictionary) -> void: suits_asked.emit(there))
	if name == "base_stores":
		screen.at_base = true
	screen.closed.connect(close)
	screen.go.connect(open)
	match name:
		"title":
			screen.play_here.connect(_play_solo)
			screen.test_here.connect(_play_test)
		"test":
			screen.done.connect(close_all)
		"servers":
			screen.join.connect(_join)
			screen.host.connect(_host)
			screen.stop.connect(_give_up)
		"pause":
			screen.leave_game.connect(_leave)
			screen.bring_back.connect(func() -> void: link.request({"type": "BringBack"}, UiWords.BACK))
		"look":
			var creator: UiLookScreen = screen
			creator.closed.connect(func() -> void:
				if creator.first and creator.chosen:
					look_done.emit())
		"trade":
			screen.planned.connect(func(place: String) -> void: open("map", place))
		"map", "wrist":
			screen.course_chosen.connect(_set_course)
			if screen.has_signal("crossing_chosen"):
				screen.crossing_chosen.connect(_set_course.bind("set_crossing"))
	add_child(screen)
	if name == "jobs" and state.connected:
		link.request({"type": "ListJobs"})
	elif screen.has_method("first_ask") and state.connected:
		screen.first_ask()
	move_child(hud, -1) # speech and danger warnings stay readable over a menu
	move_child(keyboard, -1)
	if name == "settings" and page != "":
		screen.open_page(page)
	if not _untold.is_empty():
		_say(_untold[0], _untold[1])
	_settle()


func _drop() -> void:
	keyboard.close()
	if screen is UiWristFlat:
		_wrist_page = screen.apps.app
	if screen != null:
		remove_child(screen)
		screen.queue_free()
	screen = null
	screen_name = ""


## Makes the mouse, backdrop and controls agree with what is open.
func _settle() -> void:
	var menu := screen != null
	var busy := menu or (slate != null and slate.raised())
	controls.blocked = busy or _chatting
	controls.typing = _chatting
	hud.quiet = busy
	hud.titled = screen_name != "talk"
	hud.visible = state.context != "menu" and screen_name != "title"
	_backdrop.visible = menu and screen.cover > 0.0
	if menu:
		(_backdrop.material as ShaderMaterial).set_shader_parameter("cover", screen.cover)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if busy or _chatting or not state.connected else Input.MOUSE_MODE_CAPTURED
	screen_changed.emit(screen_name)


## Someone you walked up to answers face to face. The rest is heard in passing.
func _on_told(news: Dictionary) -> void:
	var free: bool = screen == null and not _chatting and state.context == "foot" and not (slate != null and slate.raised())
	if screen is UiTalkScreen:
		screen.hear(news)
	elif free and news["type"] in ["StoryTalk", "StoryEnded"]:
		var before := link.take_lines()
		open("talk")
		screen.hear({"type": "StoryHeard", "lines": before})
		screen.hear(news)
	else:
		link.pass_on(news)


func _on_state(part: String) -> void:
	match part:
		"connected":
			if state.connected:
				_joining = false
				_untold = []
				close_all()
				_offer_begin()
				if state.testing:
					state.notice.emit("Test world. %s opens the test menu" % UiBindings.shared().glyph("test_menu", controls.device), "")
			else:
				_trail.clear()
				state.begin = [] # the next world says for itself
				_beginning = false
				var lost := not _joining
				_show("title", "")
				if lost:
					screen.show_status(link.last_reason if link.last_reason != "" else "The connection was lost.", "attention")
		"retrying":
			if not state.retrying and state.connected and screen_name == "jobs":
				link.request({"type": "ListJobs"}) # the board was emptied by the drop
			elif not state.retrying and state.connected and screen != null and screen.has_method("first_ask"):
				screen.first_ask()
		"context":
			_settle()
		"begin":
			if state.begin.is_empty():
				_beginning = false
			elif not _beginning and state.connected:
				_offer_begin()
		"deals":
			# Both sides said yes, so the table comes up by itself, and goes when it is over.
			var trading: bool = not state.deals.get("swap", {}).is_empty()
			if trading and screen_name != "swap":
				close_all()
				open("swap")
			elif not trading and screen_name == "swap":
				close()
		"terminal":
			if state.terminal in ["jobs", "map"]:
				open(state.terminal)
			elif state.terminal == "" and screen_name in ["jobs", "map", "begin"] and _trail.is_empty():
				close_all()


## A new player's choice comes up by itself, once, as soon as nothing else is open.
func _offer_begin() -> void:
	_begin_waits = not state.begin.is_empty()
	if not _begin_waits:
		return
	_beginning = true
	if screen == null and not _chatting and not (slate != null and slate.raised()):
		_begin_waits = false
		open("begin")


func _join(address: String, player: String) -> void:
	_start("connect_to", [address, player], "Connecting to %s." % address)


func _play_solo(player: String) -> void:
	_start("play_solo", [player], "Starting your system.")


func _play_test(player: String, fresh: bool) -> void:
	TestScreen.safe = false
	_start("play_test", [player, fresh], "Starting the test world.")


func _host(player: String) -> void:
	_start("host_local", [player], "Starting a server on this computer.")


func _start(method: String, args: Array, words: String) -> void:
	if link.game == null or not link.game.has_method(method):
		_say("This build has no game to join yet.", "attention")
		return
	_player = args[1] if method == "connect_to" else args[0]
	_joining = true
	_say(words)
	link.game.callv(method, args)


## Boot calls this when a connection attempt fails. `why` is a plain sentence.
func join_failed(why: String) -> void:
	_joining = false
	_say(why, "danger")
	if screen is UiServersScreen:
		screen.set_busy(false)


func _say(text: String, tone := "") -> void:
	var heard := screen != null and screen.has_method("show_status")
	if heard:
		screen.show_status(text, tone)
	_untold = [] if heard and not _joining else [text, tone]


func _give_up() -> void:
	_joining = false
	_untold = []
	if link.game != null and link.game.has_method("leave"):
		link.game.call("leave")


func _leave() -> void:
	_joining = true # so the title does not say the connection was lost
	if link.game != null and link.game.has_method("leave"):
		link.game.call("leave")
	state.take({"connected": false, "context": "menu"})
	_joining = false


func _name_of(place: String) -> String:
	for s: Dictionary in state.sites:
		if str(s["body"]) == place: return s["name"]
	return UiMapView.PLACES[place][0] if UiMapView.PLACES.has(place) else place.capitalize()


## At the same moon, where no long burn goes.
func near(place: String) -> bool:
	if state.here == "":
		return false
	for s: Dictionary in state.sites:
		if str(s["body"]) == place: return s["at"] == state.here
	return state.here == "oru" if place == "vantry" else state.here == place


## `how` is the call Game has for it: a burn, or a crossing with the Wick drive.
func _set_course(place: String, how := "set_course") -> void:
	var name := _name_of(place)
	_plot_later = ""
	if state.retrying:
		state.notice.emit("Wait until the connection is back.", "attention")
	elif place != "" and state.context != "pilot" and link.head_for(place):
		_plot_later = place
		state.notice.emit("%s is marked. The course is set once you are in the pilot's seat" % name, "good")
	elif place != "" and how == "set_course" and near(place) and link.head_for(place):
		state.notice.emit("%s is marked. It is near, so fly there yourself" % name, "good")
	elif link.set_course(place, how):
		_gave_up = place == "" or how == "set_crossing"
		var job := UiMapView.job_elsewhere(state, place, int(place) if place.is_valid_int() else -1)
		if place != "" and job != "":
			state.notice.emit("You are going to %s. Your job goes to %s" % [name, job], "attention")
	else:
		state.notice.emit("The course computer is not ready.", "attention")


func _apply(key: String) -> void:
	var v: Variant = UiSettings.shared().get_value(key)
	if BUSES.has(key):
		var i := AudioServer.get_bus_index(BUSES[key])
		if i >= 0:
			AudioServer.set_bus_volume_db(i, linear_to_db(maxf(v, 0.0001)))
			AudioServer.set_bus_mute(i, v <= 0.0)
		return
	match key:
		"window":
			if DisplayServer.get_name() != "headless":
				get_window().mode = {"window": Window.MODE_WINDOWED, "borderless": Window.MODE_FULLSCREEN, "full": Window.MODE_EXCLUSIVE_FULLSCREEN}[v]
		"vsync":
			if DisplayServer.get_name() != "headless":
				DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if v else DisplayServer.VSYNC_DISABLED)
		"fps_cap": Engine.max_fps = int(v)

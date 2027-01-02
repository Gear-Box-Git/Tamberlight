class_name UiHud
extends Control
## The foot and flight HUD. Reads UiState every frame and shows only what it is given.
## Places are those of the artifact pictures on a 1440 x 810 screen, kept to the same edges
## on wider and taller ones.

signal chat_open(on: bool)

const TOP := 78.0
const BOTTOM := 77.0
const GAP := 14.0

var state: UiState
var link: UiGameLink
var controls: UiControls
## Set while a menu or the wrist device is up: only speech, voices, notices and danger show.
var quiet := false
## What is up has a title in the top left corner, where speech usually is.
var titled := true
## Frame on which chat last closed. A menu key pressed on that frame belonged to chat.
var chat_closed_frame := -10
var camera: Camera3D ## defaults to the viewport's own

var compass: UiCompassStrip
var objective: UiObjective
var speech: UiSpeech
var markers: UiMarkers
var ladder: UiLadder
var status: UiStatusBlock
var speed: UiReadout
var height: UiReadout
var space_speed: UiReadout
var warnings: UiWarnings
var trip: UiTripPanel
var party: UiPartyList
var hints: UiHintList
var chat: UiChatBox
var radio: UiRadioBox
var tips: UiTips
var helpless := false ## down or dead: no time to learn the keys for walking
var net: Label

var _vignette: ColorRect
var _faint: Control # follows the HUD strength setting


func setup(s: UiState, l: UiGameLink, c: UiControls) -> UiHud:
	state = s
	link = l
	controls = c
	return self


func _ready() -> void:
	theme = UiStyle.theme()
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_vignette = ColorRect.new()
	_vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_vignette.material = ShaderMaterial.new()
	_vignette.material.shader = preload("res://ui/theme/vignette.gdshader")
	add_child(_vignette)
	_faint = Control.new()
	_faint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_faint.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_faint)
	markers = UiMarkers.make()
	ladder = UiLadder.make()
	compass = UiCompassStrip.make()
	objective = UiObjective.make(controls)
	status = UiStatusBlock.make()
	speed = UiReadout.make(HORIZONTAL_ALIGNMENT_LEFT, 2)
	height = UiReadout.make(HORIZONTAL_ALIGNMENT_RIGHT, 2)
	space_speed = UiReadout.make(HORIZONTAL_ALIGNMENT_CENTER)
	trip = UiTripPanel.make()
	hints = UiHintList.make(controls)
	for w in [ladder, markers, compass, objective, status, speed, height, space_speed, trip, hints]:
		_faint.add_child(w)
	for w: Control in [ladder, markers]:
		w.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	speech = UiSpeech.make(state)
	party = UiPartyList.make()
	warnings = UiWarnings.make(state)
	chat = UiChatBox.make(link, controls)
	radio = UiRadioBox.make(state, controls)
	tips = UiTips.make(controls)
	net = UiKit.label("", "HudSmall")
	for w in [speech, party, warnings, chat, radio, tips, net]:
		add_child(w)
	chat.opened.connect(_chat_changed)
	radio.opened.connect(_chat_changed)
	UiSettings.shared().changed.connect(_setting)
	_setting("")
	refresh(0.0)


func _setting(_key: String) -> void:
	_faint.modulate.a = UiSettings.shared().get_value("hud_opacity")
	speech.restyle()
	compass.queue_redraw()


func _process(dt: float) -> void:
	if state.context != "menu" and not quiet and not (controls != null and controls.blocked) and InputMap.has_action("chat"):
		if Input.is_action_just_pressed("chat"):
			chat.open()
		elif Input.is_action_just_pressed("radio_pick"):
			radio.open()
	refresh(dt)


func refresh(dt: float) -> void:
	speech.tick(dt)
	warnings.tick(dt)
	visible = state.context in ["foot", "pilot", "drive", "gunner"]
	if not visible:
		chat.close()
		radio.close()
		return
	_faint.visible = not quiet
	_vignette.visible = not quiet
	var flying := state.context == "pilot"
	var air: bool = flying and state.ship.get("mode", "") == "Air"
	var cam := camera if is_instance_valid(camera) else get_viewport().get_camera_3d()
	var fov := vertical_fov(cam)
	compass.show_state(state, cam)
	objective.show_state(state)
	if state.fight.get("stopped", false):
		objective.visible = false # the law's panel takes its room (FightHud)
	status.show_state(state)
	trip.show_state(state)
	hints.show_state(state)
	party.show_state(state, not quiet)
	warnings.show_state(state, quiet)
	tips.tick(state, not quiet and not helpless and not chat.visible and not radio.visible and not state.retrying and not state.fight.get("stopped", false), dt)
	speed.put(UiReadout.speed_of(state) if air else [], _kept())
	height.put(UiReadout.height_of(state) if air else [], UiReadout.air_facts(state))
	var s := UiReadout.speed_of(state) if flying and not air else []
	if state.context == "drive" and not state.rover.is_empty():
		space_speed.put(["%d" % roundi(absf(state.rover["speed"]) * 3.6), "km/h, battery %d%%" % roundi(state.rover["charge"])])
	else:
		space_speed.put([] if s.is_empty() else ["%s %s" % s, _space_note()])
	var net_words: Array[String] = []
	if UiSettings.shared().get_value("show_fps"):
		net_words.append("%d fps" % Engine.get_frames_per_second())
		if state.connected: net_words.append("%d ms" % state.ping_ms)
	net.text = ", ".join(net_words)
	_layout(air)
	ladder.show_state(state, fov)
	if not air: ladder.on = false
	markers.show_state(state, cam, fov)


## Camera3D gives the vertical angle unless it is told to keep width.
func vertical_fov(cam: Camera3D) -> float:
	if cam == null:
		return UiSettings.shared().get_value("fov")
	if cam.keep_aspect == Camera3D.KEEP_WIDTH:
		return rad_to_deg(2.0 * atan(tan(deg_to_rad(cam.fov / 2.0)) * size.y / maxf(size.x, 1.0)))
	return cam.fov


## What the engines do by themselves about the speed.
func _kept() -> Array[String]:
	var out: Array[String] = []
	if controls != null and controls.cruise: out.append("Keeping this speed")
	if controls != null and controls.speed_limit > 0.0: out.append("Limit %s %s" % UiWords.speed(controls.speed_limit))
	return out


func _space_note() -> String:
	if not _kept().is_empty():
		return ", ".join(_kept())
	if state.ship.get("assists") is Dictionary and state.ship["assists"].get("hold_velocity") == false:
		return "Drifting"
	return UiWords.MODES.get(state.ship.get("mode", ""), "")


## Every block has a corner. The middle ones give way to the corners, and lists get shorter
## before anything overlaps.
func _layout(_air: bool) -> void:
	var w := size.x
	var h := size.y
	var side := UiStyle.HUD_SIDE
	var scale_now := float(UiSettings.shared().get_value("text_scale"))
	var floor_y := h - BOTTOM
	_put(compass, Vector2((w - compass.custom_minimum_size.x) / 2.0, 44), Vector2(compass.custom_minimum_size.x, 24 + UiStyle.px(17) * 1.15))
	net.position = Vector2(side, 14)

	# Left: speech, speed, party, status.
	var status_size := status.get_combined_minimum_size() if status.visible and not quiet else Vector2.ZERO
	var status_top := floor_y - status_size.y
	_put(status, Vector2(side, status_top), status_size)
	var speed_h := speed.get_combined_minimum_size().y if speed.visible and not quiet else 0.0
	var left_mid := h / 2.0 - 21.0
	if speed_h > 0.0:
		left_mid = minf(left_mid, status_top - GAP - speed_h)
		_put(speed, Vector2(side, left_mid), Vector2(300, speed_h))
	speech.size.x = clampf(290.0 * scale_now, 290.0, 400.0)
	speech.position = Vector2(side, TOP + 2)
	speech.fit((left_mid if speed_h > 0.0 else h * 0.5) - GAP - TOP)
	speech.size.y = 0
	var party_top := maxf(left_mid + speed_h + GAP if speed_h > 0.0 else h * 0.5, speech.position.y + speech.size.y + GAP)
	party.fit(status_top - GAP - party_top)
	var party_size := party.get_combined_minimum_size()
	_put(party, Vector2(side, status_top - GAP - party_size.y), party_size)

	speech.over_menu = quiet
	if quiet and titled:
		# A menu is up. Its title is top left, so speech moves to the bottom middle.
		speech.size.x = minf(640.0, w - 2.0 * (UiStyle.MARGIN + party_size.x + GAP))
		speech.fit(150.0 * scale_now)
		speech.size.y = 0
		speech.position = Vector2((w - speech.size.x) / 2.0, h - 60.0 - speech.get_combined_minimum_size().y)
		party.position = Vector2(w - UiStyle.MARGIN - party_size.x, h - 60.0 - party_size.y)

	# Right: objective, height, key hints.
	var right := w - side
	var obj_w := clampf(248.0 * scale_now, 248.0, 360.0)
	objective.size.x = obj_w
	objective.position = Vector2(right - obj_w, TOP)
	var height_size := height.get_combined_minimum_size() if height.visible else Vector2.ZERO
	objective.fit((h * 0.48 if not height.visible else h * 0.5 - 30.0) - TOP)
	objective.size = Vector2(obj_w, 0)
	var obj_end := TOP + objective.get_combined_minimum_size().y if objective.visible else TOP
	hints.fit(floor_y - obj_end - GAP * 2.0 - height_size.y, w * 0.27)
	var hint_size := hints.get_combined_minimum_size()
	_put(hints, Vector2(right - hint_size.x, floor_y - hint_size.y), hint_size)
	if height.visible:
		var y := clampf(h / 2.0 - 21.0, obj_end + GAP, maxf(obj_end + GAP, floor_y - hint_size.y - GAP - height_size.y))
		_put(height, Vector2(right - height_size.x, y), height_size)

	# Middle: chat, trip panel, speed in space, rising from the bottom.
	var room := 2.0 * minf(w / 2.0 - (side + status_size.x) - 24.0, right - hint_size.x - w / 2.0 - 24.0)
	var y := floor_y
	if space_speed.visible and not quiet:
		var ss := space_speed.get_combined_minimum_size()
		y -= ss.y
		_put(space_speed, Vector2((w - ss.x) / 2.0, y), ss)
		y -= GAP
	if trip.visible and not quiet:
		var corner := maxf(status_size.x, party_size.x)
		trip.fit(w - 2.0 * (side + corner + GAP))
		var ts := trip.get_combined_minimum_size()
		ts.x = maxf(ts.x, 340.0)
		if ts.x > room:
			# Too wide to sit between the corners, so stand on top of them.
			y = minf(y, minf(status_top, floor_y - hint_size.y) - GAP)
			if y - ts.y < maxf(speech.position.y + speech.get_combined_minimum_size().y, obj_end) + GAP:
				trip.fit(w - 2.0 * (side + maxf(corner, maxf(speech.size.x, obj_w)) + GAP))
				ts = trip.get_combined_minimum_size()
				ts.x = maxf(ts.x, 340.0)
		if CombatHud.armed(state.combat) and not trip.flame.visible and y - ts.y < h / 2.0 + 50.0:
			trip.visible = false # large text would put it over the gunsight
		else:
			y -= ts.y
			_put(trip, Vector2((w - ts.x) / 2.0, y), ts)
			y -= GAP
	if chat.visible:
		var cs := chat.get_combined_minimum_size()
		cs.x = 520.0
		y = minf(y, minf(status_top, floor_y - hint_size.y) - GAP) - cs.y
		if y < maxf(speech.position.y + speech.get_combined_minimum_size().y, obj_end) + GAP:
			cs.x = minf(cs.x, w - 2.0 * (side + maxf(speech.size.x, obj_w) + GAP)) # up between the corners
		chat.fit(cs.x)
		_put(chat, Vector2((w - cs.x) / 2.0, y), cs)
	elif radio.visible:
		var rs := radio.get_combined_minimum_size()
		y = minf(y, minf(status_top, floor_y - hint_size.y) - GAP) - rs.y
		_put(radio, Vector2((w - rs.x) / 2.0, y), rs)
	if tips.visible:
		tips.fit(minf(room, 560.0))
		var tip := tips.get_combined_minimum_size()
		if state.context == "foot" and not state.fight.is_empty():
			y = minf(y, h - 83.0 - 63.0 * scale_now) # the rounds left and the mine's count stand below (FightHud)
		if y - tip.y < h * 0.5 or tip.x > room:
			tips.visible = false # no space for it now
		else:
			y -= tip.y
			_put(tips, Vector2((w - tip.x) / 2.0, y), tip)
			y -= GAP
	var alert_y := 44.0 + 34.0 + UiStyle.px(17) * 1.15
	if quiet and titled:
		alert_y = 6.0 # over a menu, above its title and the money beside it
	var corners := maxf(speech.size.x if not quiet else 0.0, obj_w if objective.visible and not quiet else 0.0)
	var alert_w := w - 2.0 * (side + corners + GAP)
	var low := y if (w + alert_w) / 2.0 < right - hint_size.x else minf(y, floor_y - hint_size.y)
	warnings.fit(alert_w, low - alert_y - GAP)
	var alert := warnings.get_combined_minimum_size()
	_put(warnings, Vector2((w - alert.x) / 2.0, alert_y), alert)

	var inner_l := side + 330.0
	ladder.clear = Rect2(inner_l, alert_y + alert.y + 6, w - inner_l * 2.0, maxf(0.0, y - alert_y - alert.y - 16))
	markers.ring = Rect2(inner_l + 10, alert_y + 50, w - (inner_l + 10) * 2.0, maxf(120.0, y - alert_y - 90))
	markers.avoid = blocks()
	if CombatHud.armed(state.combat):
		markers.avoid.append(Rect2(size / 2.0 - Vector2(170, 110), Vector2(340, 220))) # names of places stay off the sights


## Screen places of every block now showing. Used to keep labels off them, and by the tests.
func blocks() -> Array[Rect2]:
	var out: Array[Rect2] = []
	for b: Control in [compass, objective, speech, status, speed, height, space_speed, trip, hints, party, warnings, chat, radio, tips]:
		if b.is_visible_in_tree() and b.size.x > 1 and b.size.y > 1 and b.get_combined_minimum_size().y > 1:
			out.append(Rect2(b.position, b.size))
	return out


static func _put(c: Control, at: Vector2, dims: Vector2) -> void:
	c.position = at.round()
	c.size = dims


func _chat_changed(on: bool) -> void:
	if controls != null:
		controls.blocked = on
		controls.set("typing", on) # letters must not also work as keys
	if not on:
		chat_closed_frame = Engine.get_process_frames()
	chat_open.emit(on)

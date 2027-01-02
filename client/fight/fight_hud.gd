class_name FightHud
extends CanvasLayer
## Drawn over the world while on foot: the crosshair, rounds left, what the player is busy with,
## time left in the mine, and how it looks to be hurt, down or dead.

## How long the mark of a hit stays, and the mark of being hit, seconds.
const MARK := 0.28
const FROM := 1.1
const HURT := preload("res://fight/hurt.gdshader")

var fight: Fight
var _hurt: ColorRect
var _cross: Control
var _breath := BreathSign.new()
var _scope: ScopeView
var _gun: VBoxContainer
var _rounds: Label
var _mode: Label
var _metres: Label
var _busy: VBoxContainer
var _busy_words: Label
var _busy_bar: UiBar
var _mine: Label
var _down: VBoxContainer
var _stop: PanelContainer
var _stop_by: Label
var _stop_why: Label
var _stop_bar: UiBar
var _stop_rows: VBoxContainer
var _stop_note: Label
var _stop_shape := 0
var _title: Label
var _line: Label
var _bar: UiBar
var _sting := 0.0
var _landed := 0.0 ## the player's last shot that hit: 1 just now, down to 0
var _landed_as := "" ## "body", "plate" or "fell"
var _stung: Array = [] ## [where from, how hard, seconds left]
var _most := 1.0 ## seconds left when the player went down


func _init(owner_fight: Fight) -> void:
	fight = owner_fight
	layer = 9 # just under the interface, so its words stay readable


func _ready() -> void:
	_hurt = ColorRect.new()
	_hurt.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_hurt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hurt.material = ShaderMaterial.new()
	(_hurt.material as ShaderMaterial).shader = HURT
	add_child(_hurt)
	_scope = ScopeView.new()
	add_child(_scope)
	_cross = Control.new()
	_cross.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cross.draw.connect(_draw_cross)
	add_child(_cross)
	_metres = _label("Small")
	add_child(_metres)
	_gun = _stack()
	_rounds = _label("Heading")
	_mode = _label("Small")
	_gun.add_child(_rounds)
	_gun.add_child(_mode)
	_busy = _stack()
	_busy_words = _label("Body")
	_busy_bar = UiBar.make(220, true)
	_busy.add_child(_busy_words)
	_busy.add_child(_busy_bar)
	_mine = _label("Body")
	add_child(_mine)
	_down = _stack()
	_title = _label("Title")
	_line = _label("Body")
	_bar = UiBar.make(320)
	_down.add_child(_title)
	_down.add_child(_line)
	_down.add_child(_bar)
	_stop = PanelContainer.new()
	_stop.theme = UiStyle.theme()
	_stop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var plate := UiStyle.box(UiStyle.PLATE, Color.TRANSPARENT, 0, 14)
	plate.set_corner_radius_all(3)
	_stop.add_theme_stylebox_override("panel", plate)
	add_child(_stop)
	var inside := UiKit.vbox(6)
	_stop.add_child(inside)
	_stop_by = _label("Heading")
	_stop_why = _label("Body")
	_stop_bar = UiBar.make(100)
	_stop_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_stop_rows = UiKit.vbox(5)
	_stop_note = _label("Small")
	for c: Control in [_stop_by, _stop_why, _stop_bar, _stop_rows, _stop_note]:
		inside.add_child(c)
	_stop.visible = false


func _stack() -> VBoxContainer:
	var v := UiKit.vbox(4)
	v.theme = UiStyle.theme()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(v)
	return v


func _label(style: String) -> Label:
	var l := UiKit.label("", "Hud" + style)
	l.theme = UiStyle.theme()
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	return l


## The player was hit.
func stung() -> void:
	_sting = 1.0


## The player's own shot landed on someone.
func landed(plate: bool, fell: bool) -> void:
	# A last shot is not hidden by the pellets and rounds after it.
	if _landed_as == "fell" and _landed > 0.0 and not fell:
		return
	_landed = 1.0
	_landed_as = "fell" if fell else "plate" if plate else "body"


## The player was hit from there, 0 to 1 hard.
func stung_from(at: Vector3, hard: float) -> void:
	for s: Array in _stung:
		if s[0].distance_to(at) < 3.0:
			s[1] = maxf(s[1], hard)
			s[2] = FROM
			return
	_stung.append([at, hard, FROM])


func _process(dt: float) -> void:
	_landed = maxf(0.0, _landed - dt / (MARK * (2.0 if _landed_as == "fell" else 1.0)))
	for s: Array in _stung:
		s[2] -= dt
	_stung = _stung.filter(func(s: Array) -> bool: return s[2] > 0.0)
	_sting = maxf(0.0, _sting - dt * 2.5)
	var heard := _breath.step(fight.hands["winded"])
	if heard != "" and AudioDirector.current != null:
		AudioDirector.current.play(heard)
	var foot := fight.ui.state.context == "foot"
	visible = fight.on and (foot or fight.wakes_in >= 0.0 or fight.is_stopped())
	if not visible:
		fight.ui.hud.markers.cover = Rect2()
		return
	var quiet := fight.ui.screen != null or (fight.ui.slate != null and fight.ui.slate.raised())
	var down := fight.is_down()
	var dead := fight.wakes_in >= 0.0
	var m := _hurt.material as ShaderMaterial
	m.set_shader_parameter("blur", clampf(fight.hurt["blur"], 0, 1))
	m.set_shader_parameter("red", clampf(1.0 - fight.hurt["blood"], 0.0, 0.8) + _sting * 0.5)
	m.set_shader_parameter("dark", 1.0 if dead else (0.55 if down else 0.0))
	_hurt.visible = down or dead or _sting > 0.0 or fight.hurt["blur"] > 0.01 or fight.hurt["blood"] < 0.98
	var size := _cross.size
	_cross.visible = foot and not down and not quiet
	_cross.queue_redraw()
	_scope.closeness = 0.0 if down or quiet else fight.scoped
	_scope.warm = fight.spec().get("warm", false)
	if _scope.closeness > 0.0:
		_scope.off = _wander()
	var wanted: bool = fight.prison.is_empty() and fight.record.get("wanted", false)
	_mine.visible = (not fight.prison.is_empty() or wanted) and not quiet
	if _mine.visible and wanted:
		_mine.text = "Wanted. %s on your head" % UiWords.number(fight.record["bounty"])
		UiHudDraw.fold(_mine, size.x * 0.36, UiStyle.SIZE_BODY)
		_middle(_mine, size, size.y - 71 - _mine.get_combined_minimum_size().y)
	elif _mine.visible:
		var p := fight.prison
		_mine.text = "Hale mine, block %s. %s left. Your block has dug %s kg" % [["A", "B", "C", "D"][p["block"]], FightWords.minutes(p["left"]), UiWords.number(p["dug"][p["block"]] / 1000.0)]
		_mine.text += "\n" + MineWatch.advice(p)
		UiHudDraw.fold(_mine, size.x * 0.36, UiStyle.SIZE_BODY) # between the corners of the HUD
		_middle(_mine, size, size.y - 71 - _mine.get_combined_minimum_size().y) # below the rounds, clear of the notices above
	_show_gun(size, foot and not down and not quiet)
	_show_metres(size, foot and not down and not quiet)
	_show_stop(size, foot, fight.is_stopped() and not down and not quiet)
	_show_busy(size, not dead)
	_down.visible = down and not quiet
	if not down:
		_most = 1.0
	if _down.visible:
		_show_down(size, dead)


## Who stopped the player, why, how long is left and the ways to answer, above the rounds.
func _show_stop(size: Vector2, foot: bool, on: bool) -> void:
	_stop.visible = on
	fight.ui.hud.markers.cover = Rect2()
	if not on:
		_stop_shape = 0
		return
	var stop := fight.stopped
	# The speech and the body stay where they are on the left, so the panel keeps clear of them.
	var left := 24.0
	for c: Control in [fight.ui.hud.speech, fight.ui.hud.status, fight.ui.hud.party]:
		if c.is_visible_in_tree() and c.get_combined_minimum_size().y > 1:
			left = maxf(left, c.position.x + c.size.x + 16.0)
	if not foot:
		left = 24.0
	var right := size.x - 24.0
	var wide := minf(UiStyle.px(460), right - left) - 28.0
	var answers := fight.answers() if fight.can_answer() else []
	var shape := hash([stop["by"], stop["why"], answers, wide, UiStyle.px(UiStyle.SIZE_BODY), foot])
	if shape != _stop_shape:
		_stop_shape = shape
		_stop_by.text = fight.stopper()
		_stop_why.text = FightWords.WHY.get(stop["why"], "")
		_stop_note.text = FightWords.ship_note(stop["seconds"]) if stop["ship"] != "" else FightWords.stop_note(stop["why"], stop["seconds"]) if foot else "Leave the seat to answer."
		UiHudDraw.fold(_stop_by, wide, UiStyle.SIZE_HEADING, true)
		UiHudDraw.fold(_stop_why, wide, UiStyle.SIZE_BODY)
		UiHudDraw.fold(_stop_note, wide, UiStyle.SIZE_SMALL)
		UiKit.clear(_stop_rows)
		for a: Dictionary in answers:
			var words: String = a["text"] if a["off"] == "" else "%s: %s" % [a["text"], a["off"]]
			var k := UiKeyHint.make(a["action"], words, fight.ui.controls)
			_stop_rows.add_child(k)
			UiHudDraw.fold(k._text, wide - UiStyle.px(44), UiStyle.SIZE_BODY)
			if a["off"] != "":
				k.modulate.a = 0.6
		_stop.custom_minimum_size.x = wide + 28.0
		_stop.reset_size()
	_stop_bar.value = stop["left"] / maxf(stop["seconds"], 0.1)
	var tall := _stop.get_combined_minimum_size()
	var x := clampf((size.x - tall.x) / 2.0, left, maxf(left, right - tall.x))
	var floor_y := minf(size.y - 92, _gun.position.y if _gun.visible else INF) - 8.0
	var hints := fight.ui.hud.hints
	if hints.is_visible_in_tree() and hints.size.x > 1 and hints.position.x < x + tall.x:
		floor_y = minf(floor_y, hints.position.y - 8.0)
	if not foot and stop["ship"] != "":
		x = maxf(left, right - tall.x) # clear of the crosshair, where the job usually stands
	_stop.size = tall
	_stop.position = Vector2(x, maxf(8.0, floor_y - tall.y) if foot else size.y * 0.2).round()
	fight.ui.hud.markers.cover = Rect2(_stop.position, tall)


func _show_gun(size: Vector2, on: bool) -> void:
	var g := fight.gun()
	_gun.visible = on and not g.is_empty()
	if not _gun.visible:
		return
	var h := fight.hands
	_rounds.text = "Jammed" if h["jammed"] else ("Reloading" if h["reloading"] else "%d / %s" % [fight.loaded(), UiWords.number(h["spare"])])
	var low: bool = fight.loaded() <= maxi(1, int(g.get("capacity", 1)) / 5)
	_rounds.add_theme_color_override("font_color", UiStyle.danger() if h["jammed"] or fight.loaded() == 0 and not h["reloading"] else UiStyle.attention() if low and not h["reloading"] else UiStyle.TITLE)
	var modes: Array = fight.spec().get("modes", [])
	var words: String = FightWords.MODES.get(modes[g["mode"]], "") if modes.size() > g["mode"] else ""
	_mode.text = "%s. %s" % [g["name"], "Too hot" if h["heat"] > 0.95 else "Resting on something, steady" if h["rested"] else words]
	_middle(_gun, size, minf(size.y - 92, _mine.position.y if _mine.visible else INF) - _gun.get_combined_minimum_size().y)


## What the range finder reads, beside what the sights are on.
func _show_metres(size: Vector2, on: bool) -> void:
	var far: int = fight.hands.get("range", 0)
	_metres.visible = on and far > 0 and fight.spec().get("ranges", false)
	if _metres.visible:
		_metres.text = "%d m" % far
		_metres.size = _metres.get_combined_minimum_size()
		_metres.position = size / 2.0 + Vector2(28, 18)


func _show_busy(size: Vector2, on: bool) -> void:
	var words := ""
	var part := 0.0
	if not fight.doing.is_empty():
		words = FightWords.WORK.get(fight.doing["work"], "")
		part = fight.doing["gone"] / maxf(fight.doing["seconds"], 0.1)
	elif fight.letting_go > 0.0:
		words = "Letting go"
		part = fight.letting_go / Fight.LET_GO_HOLD
	_busy.visible = on and words != "" and not _stop.visible # there is not room for both
	if _busy.visible:
		_busy_words.text = words
		_busy_bar.value = part
		_middle(_busy, size, minf(size.y * 0.62, (_gun.position.y if _gun.visible else size.y) - _busy.get_combined_minimum_size().y))


func _show_down(size: Vector2, dead: bool) -> void:
	var left: Variant = fight.hurt["left"]
	_bar.visible = left != null and not dead
	if dead:
		_title.text = "You died"
		_line.text = "You wake in %d seconds. Your backpack lies where you fell" % ceili(fight.wakes_in)
	elif left == null:
		_title.text = "You are out cold"
		_line.text = "You will come round by yourself, or someone can help you up"
	else:
		_title.text = "You are down"
		_line.text = "%s left. Someone can dress your wounds and help you up" % FightWords.minutes(left)
		_most = maxf(_most, left)
		_bar.value = left / _most
	_middle(_down, size, size.y * 0.34)


static func _middle(c: Control, size: Vector2, y: float) -> void:
	c.reset_size()
	c.position = Vector2((size.x - c.size.x) / 2.0, y).round()


## Pixels for one degree, in the middle of the view.
func _per_degree() -> float:
	var fov := fight.ui.hud.vertical_fov(get_viewport().get_camera_3d())
	return _cross.size.y / 2.0 / tan(deg_to_rad(fov) / 2.0) * tan(deg_to_rad(1.0))


## How far the sights have wandered from the middle of the view, in pixels.
func _wander() -> Vector2:
	var off: Vector2 = Game.sway(fight.hands["sway"])
	return Vector2(off.x, -off.y) * _per_degree()


## As wide apart as the shots may stray, and gone while looking through the sights. A gun that throws many
## pellets has a ring, one that lobs has steps below for the drop, and any other has four ticks.
func _draw_cross() -> void:
	var centre := _cross.size / 2.0
	_draw_from(centre)
	if fight.watch != null:
		fight.watch.draw(_cross, centre)
	# Nothing is fired while stopped, and the panel stands below the middle.
	if fight.gun().is_empty() or fight.is_stopped():
		return
	var h := fight.hands
	_breath.draw(_cross, centre)
	var shown := clampf(1.0 - fight.aimed * 2.5, 0.0, 1.0) * clampf(h["raised"] * 2.0 - 1.0, 0.0, 1.0)
	var gap := maxf(4.0, h["cone"] * _per_degree())
	centre += _wander()
	if shown > 0.0:
		var kind: String = fight.spec().get("kind", "")
		if kind == "Shotgun":
			for i in 4:
				var from := PI / 2 * i + 0.35
				_cross.draw_arc(centre, gap, from, from + PI / 2 - 0.7, 14, Color(0, 0, 0, 0.5 * shown), 4.0, true)
				_cross.draw_arc(centre, gap, from, from + PI / 2 - 0.7, 14, Color(UiStyle.TEXT, shown), 1.5, true)
			_cross.draw_circle(centre, 1.5, Color(UiStyle.TEXT, shown))
		else:
			for way: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
				_tick(centre + way * gap, centre + way * (gap + 9.0), Color(UiStyle.TEXT, shown), 1.5)
			if kind == "Launcher":
				for i in 3:
					var y := gap + 20.0 + 13.0 * i
					_tick(centre + Vector2(-7 + i * 2, y), centre + Vector2(7 - i * 2, y), Color(UiStyle.TEXT, shown), 1.5)
	if _landed > 0.0:
		# A small cross for a hit. Plates that took it leave it open and pale, someone put down makes it large.
		var fell := _landed_as == "fell"
		var colour := Color(UiStyle.danger() if fell else UiStyle.attention() if _landed_as == "plate" else UiStyle.TEXT, minf(1.0, _landed * 2.0))
		var near := (9.0 if _landed_as == "plate" else 5.0) + 5.0 * (1.0 - _landed)
		var long := 13.0 if fell else 7.0
		for way: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			_tick(centre + way.normalized() * near, centre + way.normalized() * (near + long), colour, 2.5 if fell else 2.0)


func _tick(a: Vector2, b: Vector2, colour: Color, wide: float) -> void:
	_cross.draw_line(a, b, Color(0, 0, 0, 0.5 * colour.a), wide + 2.5)
	_cross.draw_line(a, b, colour, wide)


## A red arc on the side that a hit came from.
func _draw_from(centre: Vector2) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	for s: Array in _stung:
		var way: Vector3 = (s[0] - camera.global_position) * camera.global_basis.orthonormalized()
		var angle := atan2(way.x, -way.z) - PI / 2
		var strong: float = clampf(s[2] / FROM * 1.5, 0.0, 1.0)
		var half := 0.16 + 0.22 * float(s[1])
		_cross.draw_arc(centre, 128.0, angle - half, angle + half, 20, Color(0, 0, 0, 0.4 * strong), 11.0, true)
		_cross.draw_arc(centre, 128.0, angle - half, angle + half, 20, Color(UiStyle.danger(), 0.9 * strong), 6.0, true)

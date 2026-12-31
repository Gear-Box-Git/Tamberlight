class_name FightHud
extends CanvasLayer
## Drawn over the world while on foot: the crosshair, rounds left, what the player is busy with,
## time left in the mine, and how it looks to be hurt, down or dead.

const HURT := preload("res://fight/hurt.gdshader")

var fight: Fight
var _hurt: ColorRect
var _cross: Control
var _scope: ScopeView
var _gun: VBoxContainer
var _rounds: Label
var _mode: Label
var _busy: VBoxContainer
var _busy_words: Label
var _busy_bar: UiBar
var _mine: Label
var _down: VBoxContainer
var _title: Label
var _line: Label
var _bar: UiBar
var _sting := 0.0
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


func _process(dt: float) -> void:
	_sting = maxf(0.0, _sting - dt * 2.5)
	var foot := fight.ui.state.context == "foot"
	visible = fight.on and (foot or fight.wakes_in >= 0.0)
	if not visible:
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
	_cross.visible = not down and not quiet
	_cross.queue_redraw()
	_scope.closeness = 0.0 if down or quiet else fight.scoped
	if _scope.closeness > 0.0:
		_scope.off = _wander()
	_mine.visible = not fight.prison.is_empty() and not quiet
	if _mine.visible:
		var p := fight.prison
		_mine.text = "Hale mine, block %s. %s left. Your block has dug %s kg" % [["A", "B", "C", "D"][p["block"]], FightWords.minutes(p["left"]), UiWords.number(p["dug"][p["block"]] / 1000.0)]
		UiHudDraw.fold(_mine, size.x * 0.36, UiStyle.SIZE_BODY) # between the corners of the HUD
		_middle(_mine, size, size.y - 71 - _mine.get_combined_minimum_size().y) # below the rounds, clear of the notices above
	_show_gun(size, not down and not quiet)
	_show_busy(size, not dead)
	_down.visible = down and not quiet
	if not down:
		_most = 1.0
	if _down.visible:
		_show_down(size, dead)


func _show_gun(size: Vector2, on: bool) -> void:
	var g := fight.gun()
	_gun.visible = on and not g.is_empty()
	if not _gun.visible:
		return
	var h := fight.hands
	_rounds.text = "Jammed" if h["jammed"] else ("Reloading" if h["reloading"] else "%d / %s" % [fight.loaded(), UiWords.number(h["spare"])])
	_rounds.add_theme_color_override("font_color", UiStyle.danger() if h["jammed"] or fight.loaded() == 0 else UiStyle.TITLE)
	var modes: Array = fight.spec().get("modes", [])
	var words: String = FightWords.MODES.get(modes[g["mode"]], "") if modes.size() > g["mode"] else ""
	_mode.text = "%s. %s" % [g["name"], "Too hot" if h["heat"] > 0.95 else words]
	_middle(_gun, size, minf(size.y - 92, _mine.position.y if _mine.visible else INF) - _gun.get_combined_minimum_size().y)


func _show_busy(size: Vector2, on: bool) -> void:
	var words := ""
	var part := 0.0
	if not fight.doing.is_empty():
		words = FightWords.WORK.get(fight.doing["work"], "")
		part = fight.doing["gone"] / maxf(fight.doing["seconds"], 0.1)
	elif fight.letting_go > 0.0:
		words = "Letting go"
		part = fight.letting_go / Fight.LET_GO_HOLD
	_busy.visible = on and words != ""
	if _busy.visible:
		_busy_words.text = words
		_busy_bar.value = part
		_middle(_busy, size, minf(size.y * 0.62, (_gun.position.y if _gun.visible else size.y) - _busy.get_combined_minimum_size().y - 6.0))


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


## Four ticks as wide apart as the shots may stray. Gone while looking through the sights.
## Pixels for one degree, in the middle of the view.
func _per_degree() -> float:
	var fov := fight.ui.hud.vertical_fov(get_viewport().get_camera_3d())
	return _cross.size.y / 2.0 / tan(deg_to_rad(fov) / 2.0) * tan(deg_to_rad(1.0))


## How far the sights have wandered from the middle of the view, in pixels.
func _wander() -> Vector2:
	var off: Vector2 = Game.sway(fight.hands["sway"])
	return Vector2(off.x, -off.y) * _per_degree()


func _draw_cross() -> void:
	var centre := _cross.size / 2.0
	if fight.gun().is_empty():
		return
	var h := fight.hands
	var shown := clampf(1.0 - fight.aimed * 2.5, 0.0, 1.0) * clampf(h["raised"] * 2.0 - 1.0, 0.0, 1.0)
	if shown <= 0.0:
		return
	var gap := maxf(4.0, h["cone"] * _per_degree())
	centre += _wander()
	for way: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		var a := centre + way * gap
		_cross.draw_line(a, a + way * 9.0, Color(0, 0, 0, 0.5 * shown), 4.0)
		_cross.draw_line(a, a + way * 9.0, Color(UiStyle.TEXT, shown), 1.5)

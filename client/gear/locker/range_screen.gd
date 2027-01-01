## The firing range behind the counter: try a gun, or a gun with other parts, before paying for it. It costs nothing and
## changes nothing. The gun is the real one from tl-gear, so it kicks, wanders and scatters here as it will in a fight.
class_name RangeScreen
extends UiScreen

const DISTANCES := [10, 25, 50, 100, 200, 300]
const FOV := 60.0
const TURN := 30.0 ## degrees a second with a stick
const LOOK_TO := Vector2(24.0, 16.0) ## the walls of the range, degrees
## Where a left hand goes for the next rounds, out of sight.
const BELT := Vector3(-0.2, -0.6, -0.25)
const HIP := Vector3(0.13, -0.15, -0.30)           # the gun's eye point from the player's eye, held ready
const VOICES := {"pistol": "pistol", "shortgun": "short", "shotgun": "shotgun", "rifle": "rifle", "longgun": "long", "supportgun": "support", "launcher": "launcher", "blade": "torch"}
const MOMENTS := {"Empty": "gun/empty", "TooHot": "gun/hot", "LeverMoving": "gun/lever", "Jammed": "gun/jam", "Cleared": "gun/bolt",
	"MagazineOut": "gun/mag_out", "MagazineIn": "gun/mag_in", "Opened": "gun/open", "RoundIn": "gun/round_in", "Closed": "gun/close", "Worked": "gun/bolt"}

## What to try, set by whoever opens the screen: {id, parts, seed}.
static var trying := {}

var gun := RangeGun.new()
var model: GunModel
var metres := 25
var holes := PackedVector2Array() ## degrees right and up of the middle of the target
var shots := 0
## Presses from outside the mouse, for tests and other controls.
var pressed := {}
var _view: SubViewport
var _box: SubViewportContainer
var _camera: Camera3D
var _hand: Node3D
var _left: Node3D ## where a left hand would be
var _board: Node3D
var _scope: ScopeView
var _dot: Control
var _rounds: Label
var _breath := BreathSign.new()
var _paper: RangePaper
var _facts: VBoxContainer
var _ways: HFlowContainer
var _look := Vector2.ZERO ## where the player points, degrees right and up
var _push := 0.0 ## the last shots' kick not yet settled, degrees
var _now := {}
var _mouse := Vector2.INF ## where it last was
var _was := {} ## what was held a frame ago


func build() -> void:
	cover = 0.95
	var about: Dictionary = GearBook.bench(trying.get("id", ""), PackedStringArray(trying.get("parts", [])), int(trying.get("seed", 0)), int(trying.get("quality", 500)), "", "")
	var v := UiKit.vbox(14)
	body.add_child(v)
	v.add_child(UiKit.label("Firing range: %s" % about.get("name", "no gun"), "Title"))
	var columns := UiKit.hbox(30)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	_box = SubViewportContainer.new()
	_box.stretch = true
	_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_box.size_flags_stretch_ratio = 2.6
	_box.mouse_filter = Control.MOUSE_FILTER_STOP
	columns.add_child(_box)
	_build_world()
	_dot = Control.new()
	_dot.set_anchors_preset(Control.PRESET_FULL_RECT)
	_dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dot.draw.connect(_draw_cross)
	_box.add_child(_dot)
	_scope = ScopeView.new()
	_box.add_child(_scope)
	_rounds = UiKit.label("", "HudHeading")
	_rounds.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_rounds.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_rounds.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_rounds.offset_top = -56
	_rounds.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dot.add_child(_rounds)
	var right := UiKit.vbox(10)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	columns.add_child(right)
	right.add_child(UiKit.label("How far", "Heading"))
	_ways = HFlowContainer.new()
	right.add_child(_ways)
	_paper = RangePaper.new()
	right.add_child(_paper)
	_facts = UiKit.vbox(8)
	right.add_child(UiKit.scroll(_facts))
	right.add_child(UiKit.button("New paper", func() -> void: _clear()))
	hint("tool_use", "Fire")
	hint("tool_aim", "Aim")
	hint("strap", "Reload")
	if about.get("modes", 1) > 1:
		hint("gun_mode", "Single or automatic")
	hint("foot_run", "Hold your breath")
	hint("menu", "Back")
	if about.is_empty() or not gun.load(trying["id"], PackedStringArray(trying.get("parts", [])), int(trying.get("seed", 0)), int(trying.get("quality", 500))):
		_facts.add_child(UiKit.wrapped("Pick a gun at the counter first.", "Quiet"))
		set_process(false)
		return
	set_meta("about", about)
	model = GunModel.new()
	_hand.add_child(model)
	var parts: Array[String] = []
	parts.assign(trying.get("parts", []))
	model.build(trying["id"], parts, [] as Array[Color], 0.05)
	model.set_feed(about["feed"], about["ammo"])
	_left = Node3D.new()
	_hand.add_child(_left)
	go_to(metres)


func _build_world() -> void:
	_view = SubViewport.new()
	_view.own_world_3d = true
	_view.msaa_3d = Viewport.MSAA_4X
	_view.handle_input_locally = false
	_box.add_child(_view)
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("14191a")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("a9b6b8")
	env.ambient_light_energy = 0.5
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	world.environment = env
	_view.add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 25, 0)
	sun.light_energy = 1.4
	_view.add_child(sun)
	# A tunnel cut in rock: floor, walls and roof, with a lamp and a painted line at each distance.
	for wall: Array in [[Vector3(8, 0.2, 340), Vector3(0, -1.7, -160), "4a4d4c"], [Vector3(0.2, 5, 340), Vector3(-4, 0.7, -160), "3a3d3c"],
			[Vector3(0.2, 5, 340), Vector3(4, 0.7, -160), "3a3d3c"], [Vector3(8, 5, 0.2), Vector3(0, 0.7, -325), "5a4c3a"]]:
		_block(wall[0], wall[1], Color(wall[2] as String))
	for m: int in DISTANCES:
		_block(Vector3(7.8, 0.01, 0.12), Vector3(0, -1.595, -m), Color("c9a02c"))
		var post := Label3D.new()
		post.text = "%d m" % m
		post.font_size = 96
		post.pixel_size = 0.004
		post.position = Vector3(-3.2, -0.6, -m)
		_view.add_child(post)
	_board = Node3D.new()
	_view.add_child(_board)
	var paper := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(RangePaper.WIDE, RangePaper.WIDE)
	paper.mesh = quad
	var face := SubViewport.new()
	face.size = Vector2i(512, 512)
	face.render_target_update_mode = SubViewport.UPDATE_ONCE
	var rings := Control.new()
	rings.size = Vector2(512, 512)
	rings.draw.connect(func() -> void: RangePaper.paint(rings, Rect2(0, 0, 512, 512)))
	face.add_child(rings)
	_view.add_child(face)
	var look := StandardMaterial3D.new()
	look.albedo_texture = face.get_texture()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paper.material_override = look
	_board.add_child(paper)
	for x: float in [-0.62, 0.62]:
		var leg := _block(Vector3(0.05, 2.3, 0.05), Vector3(x, -0.5, -0.04), Color("6b4c31"))
		leg.reparent(_board, false)
	_camera = Camera3D.new()
	_camera.fov = FOV
	_camera.near = 0.02
	_camera.far = 400
	_view.add_child(_camera)
	_hand = Node3D.new()
	_camera.add_child(_hand)


func _block(size_of: Vector3, at: Vector3, colour: Color) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = size_of
	m.mesh = box
	m.position = at
	var mat := StandardMaterial3D.new()
	mat.albedo_color = colour
	mat.roughness = 0.9
	m.material_override = mat
	_view.add_child(m)
	return m


## Sends the paper out to this distance, with no holes in it.
func go_to(m: int) -> void:
	metres = m
	_board.position = Vector3(0, 0, -m)
	UiKit.clear(_ways)
	for d: int in DISTANCES:
		var b := UiKit.button("%d m" % d, go_to.bind(d), "RowButton")
		b.toggle_mode = true
		b.button_pressed = d == m
		b.set_meta("key", "far:%d" % d)
		_ways.add_child(b)
	first_focus.call_deferred()
	_clear()


func first_focus() -> void:
	for b: Button in _ways.get_children():
		if b.button_pressed and b.is_inside_tree():
			b.grab_focus()
			return
	super()


func _clear() -> void:
	holes = PackedVector2Array()
	shots = 0
	_show()


func _process(dt: float) -> void:
	if model == null:
		return
	var over := _box.get_global_rect().has_point(get_global_mouse_position())
	var mouse := _box.get_local_mouse_position()
	if over and _box.size.y > 0 and mouse != _mouse:
		var from := (mouse - _box.size / 2.0) / _box.size.y
		_look = Vector2(rad_to_deg(atan(from.x * 2.0 * tan(deg_to_rad(FOV) / 2.0))), -rad_to_deg(atan(from.y * 2.0 * tan(deg_to_rad(FOV) / 2.0)))) * 0.6
	_mouse = mouse
	_look += Vector2(_held("look_right") - _held("look_left"), _held("look_up") - _held("look_down")) * dt * TURN / maxf(1.0, _zoom())
	_look = _look.clamp(-LOOK_TO, LOOK_TO)
	step({
		"trigger": pressed.get("trigger", _held("tool_use") > 0.5 and (over or not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT))),
		"aim": pressed.get("aim", _held("tool_aim") > 0.5),
		"reload": pressed.get("reload", _just("strap")),
		"next_mode": pressed.get("next_mode", _just("gun_mode")),
		"breath": pressed.get("breath", _held("foot_run") > 0.5),
	}, dt)


## The player's own keys, which the menu otherwise keeps from the game.
func _held(id: String) -> float:
	return controls.held(id) if controls != null else 0.0


func _just(id: String) -> bool:
	var down := _held(id) > 0.5
	var fresh: bool = down and not _was.get(id, true) # not the press that opened the range
	_was[id] = down
	return fresh


func _zoom() -> float:
	return lerpf(1.0, maxf(1.25, _now.get("zoom", 1.0)), _now.get("aimed", 0.0))


func step(input: Dictionary, dt: float) -> void:
	_now = gun.step(input, dt)
	var points := _look + Vector2(0, _push)
	for s: Array in _now["shots"]:
		holes.append(points + Vector2(s[0], s[1]))
	var about: Dictionary = get_meta("about")
	for e: Array in _now["events"]:
		if e[0] == "Shot":
			shots += 1
			_push += e[1] * lerpf(0.8, 0.55, _now["aimed"])
			_land()
			_sound("gun/" + {"beam": "beam", "rail": "rail"}.get(about["energy"], VOICES.get(about["kind"], "rifle")))
		elif MOMENTS.has(e[0]):
			_sound(MOMENTS[e[0]])
		elif e[0] == "NothingToLoad":
			state.notice.emit("It is fully loaded", "")
		elif e[0] == "ReloadStarted":
			_sound("gear/pouch")
			model.loading.begin(int(e[1]) >= 2, about["reload"] * (GunLoading.FROM_PACK if int(e[1]) % 2 == 1 else 1.0))
		model.show_event(e[0], int(e[1]), about["gap"])
	if _now["shots"].size() > 0:
		_show()
	var heard := _breath.step(_now["winded"])
	if heard != "":
		_sound(heard)
	model.hold_open(_now["loaded"] == 0 and not _now["reloading"])
	model.loading.step(dt, _left)
	_push *= exp(-dt / 0.22)
	_pose()


func _pose() -> void:
	var aimed: float = smoothstep(0.0, 1.0, _now["aimed"])
	var zoom: float = maxf(1.25, _now["zoom"])
	_camera.rotation_degrees = Vector3(_look.y + _push, -_look.x, 0)
	_camera.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(FOV) / 2.0) / lerpf(1.0, zoom, aimed)))
	var sway := Vector2(_now["sway"][0], _now["sway"][1])
	var eye := model.eye()
	var turn := Basis.from_euler(Vector3(deg_to_rad(sway.y - (1.0 - _now["raised"]) * 35.0), deg_to_rad(-sway.x), 0))
	var held := Transform3D(turn, HIP.lerp(Vector3.ZERO, aimed) - turn * eye)
	var load := model.loading
	model.transform = held * Transform3D(Basis(load.turn), load.shift)
	_left.transform = model.transform * Transform3D(GunLoading.hand_basis(load.fingers, load.palm), load.hand)
	_left.position = _left.position.lerp(BELT, load.belt)
	_scope.closeness = ScopeView.closeness_for(_now["zoom"], _now["aimed"])
	_scope.off = Vector2(sway.x, -sway.y) * _per_degree()
	model.visible = _scope.closeness == 0.0
	_count()
	_dot.queue_redraw()


func _per_degree() -> float:
	return _box.size.y / 2.0 / tan(deg_to_rad(_camera.fov) / 2.0) * tan(deg_to_rad(1.0))


func _count() -> void:
	var about: Dictionary = get_meta("about")
	var left: int = _now["loaded"]
	var how: String = FightWords.MODES.get(_now["mode"], "")
	_rounds.text = "Loading" if _now["reloading"] else "Empty. Press %s to load" % UiBindings.shared().glyph("strap", controls.device if controls != null else "keyboard") if left == 0 else "%d / %d   %s" % [left, int(about.get("capacity", left)), how]
	_rounds.add_theme_color_override("font_color", UiStyle.danger() if left == 0 and not _now["reloading"] else UiStyle.TITLE)


## Four short lines round the cone the shots will stay in.
func _draw_cross() -> void:
	_breath.draw(_dot, _dot.size / 2.0)
	if _now.get("aimed", 0.0) > 0.5:
		return
	var gap := maxf(4.0, float(_now.get("cone", 1.0)) * _per_degree())
	for way: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
		var a := _dot.size / 2.0 + way * gap
		_dot.draw_line(a, a + way * 9.0, UiStyle.TEXT, 1.5)


## The holes in metres, at the distance of the paper.
func on_paper() -> PackedVector2Array:
	var out := PackedVector2Array()
	for h in holes:
		out.append(Vector2(tan(deg_to_rad(h.x)), tan(deg_to_rad(h.y))) * metres)
	return out


func _show() -> void:
	var at := on_paper()
	_paper.holes = at
	UiKit.clear(_facts)
	var hit := Array(at).filter(func(h: Vector2) -> bool: return maxf(absf(h.x), absf(h.y)) <= RangePaper.WIDE / 2.0)
	var total := 0
	for h: Vector2 in hit:
		total += RangePaper.points(h)
	_facts.add_child(UiKit.fact("Shots", str(shots)))
	_facts.add_child(UiKit.fact("On the paper", "%d of %d" % [hit.size(), at.size()] if at.size() > 0 else "0"))
	_facts.add_child(UiKit.fact("Points", str(total)))
	_facts.add_child(UiKit.fact("Widest apart", "%.0f cm" % (RangeGun.group(holes, metres) * 100.0) if at.size() > 1 else "Two shots or more"))
	_facts.add_child(UiKit.fact("Harm of one hit here", "%.0f" % gun.harm_at(metres)))


func _sound(id: String, db := 0.0) -> void:
	if AudioDirector.current != null and SoundBank.shared().has(id):
		AudioDirector.current.play(id, db + FightSound.OWN)


## The shot meets the bank behind the paper, and the sound of that has to come back.
func _land() -> void:
	get_tree().create_timer(metres / 220.0).timeout.connect(_sound.bind("hit/dirt", -4.0 - linear_to_db(metres / 10.0)))

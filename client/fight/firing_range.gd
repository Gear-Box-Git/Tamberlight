class_name FiringRange
extends Node3D
## The player's own lane at the gunsmith's firing range: the paper on its carrier, the holes in it, and the screen
## beside the counter. The server lends the gun and decides every shot. The paper is only drawn here, so that other
## people's papers are not seen. The lanes themselves are built by art/places/sites/firing_range.py.

signal changed ## holes, distance or lane
signal arrived(way: Vector3) ## the lane is drawn, and lies this way

const PLACE := "firing_range"
const LANES: Array[float] = [-3.6, -1.2, 1.2, 3.6]
const DISTANCES: Array[int] = [5, 10, 25, 50, 100]
const RAIL := 2.62
const MIDDLE := 1.56 ## height of the middle of the paper, metres
const SCREEN := Transform3D(Basis(Vector3.UP, deg_to_rad(32.0)), Vector3(-0.69, 1.56, -1.02))
const SCREEN_SIZE := Vector2(0.5, 0.34)
const PIXELS := 1200.0 ## of the screen, for each metre
const FASTEST := 16.0 ## of the carrier, m/s
const PICKS_UP := 9.0 ## m/s²
const SWING := Vector2(30.0, 1.6) ## how hard the paper swings back, and how soon it rests
const SHAKE := 0.35 ## radians a second from one hit
const MOTOR := "range/carrier"
const BUSES := ["World"]

static var current: FiringRange

var lane := -1
var metres := 10
var holes := PackedVector2Array() ## metres right and up of the middle
var shots := 0
## {target, point}: what the player stands at with no lane of their own, which a gun can be asked for.
var door := {}
var land: Node3D ## the open ground, which no window in here looks out on
var _place: Place
var _entities: Node
var _name := ""
var _carrier: Node3D
var _paper: Node3D ## turns about the clips
var _far := 1.5 ## where the carrier is now
var _speed := 0.0
var _angle := 0.0
var _turning := 0.0
var _face: SubViewport
var _screen: SubViewport
var _coming: Array = [] # [seconds left, hole]
var _motor: AudioStreamPlayer3D
var _echo := AudioEffectReverb.new()
var _echoing := false
var _black: ColorRect
var _dark := 0.0


func _init(entities: Node) -> void:
	_entities = entities


func _enter_tree() -> void:
	current = self


func _exit_tree() -> void:
	_ring(false)
	if current == self:
		current = null


func _ready() -> void:
	# A long hard tunnel with soft walls: a clear slap back from the far end, and a short tail.
	_echo.room_size = 0.72
	_echo.damping = 0.62
	_echo.predelay_msec = 95.0
	_echo.predelay_feedback = 0.28
	_echo.hipass = 0.12
	_echo.wet = 0.32
	_echo.dry = 1.0
	var over := CanvasLayer.new()
	over.layer = 50
	_black = ColorRect.new()
	_black.color = Color.BLACK
	_black.set_anchors_preset(Control.PRESET_FULL_RECT)
	_black.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_black.visible = false
	over.add_child(_black)
	add_child(over)


## The server gave the player a lane, or -1 when they leave.
func take(which: int) -> void:
	if which == lane:
		return
	_dark = 1.0
	_clear_away()
	lane = which
	metres = 10
	_far = 1.5
	_speed = 0.0
	new_paper()


## The gun they hold now, for the screen. A new gun gets a new paper.
func holds(name: String) -> void:
	if name != _name:
		_name = name
		new_paper()


func new_paper() -> void:
	holes = PackedVector2Array()
	shots = 0
	_coming.clear()
	_redraw()


## Runs the paper out to this distance, with no holes in it.
func send(to: int) -> void:
	metres = to
	new_paper()


func leave() -> void:
	lane = -1
	_clear_away()


func _clear_away() -> void:
	for n: Variant in [_carrier, _screen, _face]:
		if is_instance_valid(n):
			n.queue_free()
	_carrier = null
	_screen = null
	_face = null
	if is_instance_valid(_motor):
		_motor.queue_free()
	_motor = null


func _process(dt: float) -> void:
	if _entities == null: # in tests
		return
	if not is_instance_valid(_place):
		_place = null
		for p: Variant in _entities.places.values():
			if p is Place and p.place == PLACE:
				_place = p
	var inside := _place != null and _place.is_built and _inside()
	_ring(inside)
	if land != null and land.visible == inside:
		land.visible = not inside
	# The room is there before the player sees it.
	if lane < 0 or inside:
		_dark = maxf(0.0, _dark - dt / 0.5)
	_black.visible = _dark > 0.0
	_black.color.a = smoothstep(0.0, 1.0, _dark)
	if lane < 0 or _place == null or not _place.is_built:
		return
	if _carrier == null:
		if not inside:
			return
		_build()
		arrived.emit(-_place.global_basis.z)
	_run(dt)
	for i in range(_coming.size() - 1, -1, -1):
		_coming[i][0] -= dt
		if _coming[i][0] <= 0.0:
			_mark(_coming[i][1])
			_coming.remove_at(i)


func _inside() -> bool:
	var eye := get_viewport().get_camera_3d()
	return eye != null and _place.is_indoors(eye.global_position)


## Echo on everything in the world, while the player's ears are in here.
func _ring(on: bool) -> void:
	if on == _echoing:
		return
	_echoing = on
	for bus: String in BUSES:
		var b := AudioServer.get_bus_index(bus)
		if b < 0:
			continue
		if on:
			AudioServer.add_bus_effect(b, _echo)
		else:
			for i in range(AudioServer.get_bus_effect_count(b) - 1, -1, -1):
				if AudioServer.get_bus_effect(b, i) == _echo:
					AudioServer.remove_bus_effect(b, i)


# The carrier


func _run(dt: float) -> void:
	var left := float(metres) - _far
	var want := signf(left) * minf(FASTEST, sqrt(2.0 * PICKS_UP * 0.8 * absf(left)))
	var was := _speed
	_speed = move_toward(_speed, want, PICKS_UP * dt)
	if absf(left) < 0.02 and absf(_speed) < 0.5:
		_far = metres
		_speed = 0.0
	else:
		_far += _speed * dt
	# The paper hangs, so it lags behind the carrier and swings on when that stops.
	_turning += (-_angle * SWING.x - _turning * SWING.y - (_speed - was) / maxf(dt, 0.001) * 0.5) * dt
	_angle = clampf(_angle + _turning * dt, -0.9, 0.9)
	_carrier.position.z = -_far
	_paper.rotation.x = _angle
	var moving := absf(_speed) > 0.3
	if _motor != null and moving != _motor.playing:
		_motor.playing = moving
	if _motor != null:
		_motor.pitch_scale = lerpf(0.75, 1.15, absf(_speed) / FASTEST)


func _build() -> void:
	_carrier = Node3D.new()
	_place.add_child(_carrier)
	_carrier.position = Vector3(LANES[lane], RAIL, -_far)
	_box(_carrier, Vector3(0.16, 0.1, 0.3), Vector3(0, 0.0, 0), Color("23282a"), 0.5)
	_box(_carrier, Vector3(0.06, 0.06, 0.06), Vector3(0, -0.07, 0.1), Color("c9a02c"), 0.5)
	for x: float in [-0.45, 0.45]:
		_box(_carrier, Vector3(0.02, 0.30, 0.02), Vector3(x, -0.2, 0), Color("5b6164"), 0.4)
	_box(_carrier, Vector3(1.0, 0.03, 0.03), Vector3(0, -0.055, 0), Color("5b6164"), 0.4)
	# A lamp goes along with the paper, or nobody could see it at a hundred metres.
	var lamp := SpotLight3D.new()
	lamp.light_color = Color("fff3dc")
	lamp.light_energy = 3.2
	lamp.spot_range = 3.2
	lamp.spot_angle = 50.0
	lamp.light_specular = 0.1
	_carrier.add_child(lamp)
	lamp.transform = Transform3D(Basis.looking_at(Vector3(0, -0.95, -0.85)), Vector3(0, -0.02, 0.85))
	_box(_carrier, Vector3(0.3, 0.04, 0.08), Vector3(0, 0.0, 0.85), Color("23282a"), 0.5)
	_box(_carrier, Vector3(0.02, 0.02, 0.7), Vector3(0, 0.0, 0.5), Color("5b6164"), 0.4)
	_paper = Node3D.new()
	_carrier.add_child(_paper)
	var clips := MIDDLE + RangePaper.WIDE / 2.0 - RAIL
	_paper.position.y = clips - 0.03
	_box(_paper, Vector3(1.05, 0.035, 0.03), Vector3(0, 0.02, 0), Color("6b4c31"), 0.8)
	var sheet := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * RangePaper.WIDE
	sheet.mesh = quad
	sheet.position = Vector3(0, -RangePaper.WIDE / 2.0 + 0.03, 0.004)
	_face = _canvas(Vector2i(768, 768), _draw_face)
	var look := StandardMaterial3D.new()
	look.albedo_texture = _face.get_texture()
	look.albedo_color = Color(0.92, 0.92, 0.92)
	look.roughness = 0.95
	look.cull_mode = BaseMaterial3D.CULL_DISABLED
	look.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	# Light from the lamps behind shows through it a little.
	look.backlight_enabled = true
	look.backlight = Color(0.25, 0.23, 0.2)
	sheet.material_override = look
	_paper.add_child(sheet)
	var glass := MeshInstance3D.new()
	var pane := QuadMesh.new()
	pane.size = SCREEN_SIZE
	glass.mesh = pane
	_screen = _canvas(Vector2i(SCREEN_SIZE * PIXELS), _draw_screen)
	var shine := StandardMaterial3D.new()
	shine.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	shine.albedo_color = Color(1.9, 1.9, 1.9) # it gives its own light
	shine.albedo_texture = _screen.get_texture()
	shine.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	glass.material_override = shine
	_place.add_child(glass)
	glass.transform = Transform3D(Basis.IDENTITY, Vector3(LANES[lane], 0, 0)) * SCREEN * Transform3D(Basis.IDENTITY, Vector3(0, 0, 0.004))
	_screen.tree_exiting.connect(glass.queue_free)
	if SoundBank.shared().has(MOTOR):
		_motor = AudioStreamPlayer3D.new()
		_motor.stream = SoundBank.shared().stream(MOTOR)
		_motor.bus = "World"
		_motor.unit_size = 2.0
		_carrier.add_child(_motor)
	_redraw()


func _box(on: Node3D, size_of: Vector3, at: Vector3, colour: Color, rough: float) -> void:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size_of
	m.mesh = b
	m.position = at
	var look := StandardMaterial3D.new()
	look.albedo_color = colour
	look.roughness = rough
	look.metallic = 0.0 if rough > 0.6 else 0.6
	m.material_override = look
	on.add_child(m)


func _canvas(size_of: Vector2i, draw: Callable) -> SubViewport:
	var v := SubViewport.new()
	v.size = size_of
	v.disable_3d = true
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
	var c := Control.new()
	c.size = size_of
	c.draw.connect(draw.bind(c))
	v.add_child(c)
	add_child(v)
	return v


func _redraw() -> void:
	for v: Variant in [_face, _screen]:
		if is_instance_valid(v):
			v.get_child(0).queue_redraw()
			v.render_target_update_mode = SubViewport.UPDATE_ONCE
	changed.emit()


# Shots


## Where the player's own shot went, as `FightFx.paths` gets it. Shots fly straight.
func shot(paths: Array, speed: float) -> void:
	if lane < 0 or _carrier == null:
		return
	shots += 1
	for p: Dictionary in paths:
		if p.get("to") == null or p.get("from") == null:
			continue
		var at: Variant = through(_place.to_local(p["from"]), _place.to_local(p["to"]), LANES[lane], _far)
		if at != null:
			_coming.append([_far / speed if speed > 0.0 else 0.0, at])
	_redraw()


## Where a line crosses the upright plane that far down a lane: metres right and up of the middle of the paper.
## Null if it does not get that far.
static func through(from: Vector3, to: Vector3, lane_x: float, far: float) -> Variant:
	if from.z <= -far or to.z >= -far:
		return null
	var at := from.lerp(to, (from.z + far) / (from.z - to.z))
	return Vector2(at.x - lane_x, at.y - MIDDLE)


func _mark(hole: Vector2) -> void:
	holes.append(hole)
	if on_paper(hole):
		_turning -= SHAKE * (0.6 + 0.8 * randf()) * clampf(0.5 - hole.y, 0.2, 1.0)
	_redraw()


static func on_paper(hole: Vector2) -> bool:
	return maxf(absf(hole.x), absf(hole.y)) <= RangePaper.WIDE / 2.0


## What the screen says: shots, hits, points and how far the furthest two hits are apart, in metres.
func results() -> Dictionary:
	var hits := Array(holes).filter(on_paper)
	var points := 0
	var widest := 0.0
	for i in hits.size():
		points += RangePaper.points(hits[i])
		for k in i:
			widest = maxf(widest, hits[i].distance_to(hits[k]))
	return {"shots": shots, "marks": holes.size(), "hits": hits.size(), "points": points, "widest": widest}


func _draw_face(on: Control) -> void:
	var box := Rect2(Vector2.ZERO, on.size)
	RangePaper.paint(on, box)
	var scale_of := on.size.x / RangePaper.WIDE
	for h: Vector2 in Array(holes).filter(on_paper):
		var at := on.size / 2.0 + Vector2(h.x, -h.y) * scale_of
		# Torn edges, pale on the black and grey on the white, round a hole that the dark shows through.
		on.draw_circle(at, 0.0085 * scale_of, Color("b9b2a0"))
		on.draw_circle(at, 0.0055 * scale_of, Color("050505"))


func _draw_screen(on: Control) -> void:
	var w := on.size
	on.draw_rect(Rect2(Vector2.ZERO, w), Color("0b1213"))
	on.draw_rect(Rect2(0, 0, w.x, 62), Color("15393a"))
	var font := UiStyle.theme().default_font
	var text := func(at: Vector2, what: String, size_of: int, colour: Color) -> void:
		on.draw_string(font, at, what, HORIZONTAL_ALIGNMENT_LEFT, -1, size_of, colour)
	text.call(Vector2(20, 43), "LANE %d" % (lane + 1), 34, Color("ffd68a"))
	var side := w.y - 62 - 24
	on.draw_set_transform(Vector2(12, 74))
	var box := Rect2(0, 0, side, side)
	RangePaper.paint(on, box)
	for h: Vector2 in Array(holes).filter(on_paper):
		var at := box.size / 2.0 + Vector2(h.x, -h.y) * side / RangePaper.WIDE
		on.draw_circle(at, 6.0, Color("f4efe2"))
		on.draw_circle(at, 4.5, Color("d2331f"))
	on.draw_set_transform(Vector2.ZERO)
	var size_of := 32
	var room := w.x - 180
	while size_of > 18 and font.get_string_size(_name, HORIZONTAL_ALIGNMENT_LEFT, -1, size_of).x > room:
		size_of -= 1
	text.call(Vector2(170, 43), _name, size_of, Color("e9f2ee"))
	var r := results()
	var y := 110.0
	for row: Array in [["Distance", "%d m" % metres], ["Shots", str(r["shots"])], ["Hits", "%d of %d" % [r["hits"], r["marks"]] if r["marks"] > 0 else "0"],
			["Points", str(r["points"])], ["Spread", "%.0f cm" % (r["widest"] * 100.0) if r["hits"] > 1 else "-"]]:
		text.call(Vector2(side + 34, y), row[0], 23, Color("86a6a2"))
		text.call(Vector2(side + 34, y + 33), row[1], 33, Color("e9f2ee"))
		y += 60.0

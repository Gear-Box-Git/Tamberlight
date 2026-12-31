class_name BasePlan
extends Control
## The base from above: plots, what stands on them, doorways, and the module being placed.
## Arrow keys, the stick or the mouse move the cell; the screen decides what a press means.

signal moved(cell: Vector2i)
signal pressed(cell: Vector2i)

const LETTERS := {"wind_tower": "Wind", "sun_field": "Sun", "generator": "Fuel", "water_works": "Water", "watch_mast": "Watch", "gun_post": "Gun", "shield": "Shield", "tent": "Tent",
	"living": "Living", "greenhouse": "Green", "drill": "Drill", "store": "Store", "workshop": "Shop", "rover_bay": "Rovers", "landing_pad": "Pad"}

var base: Dictionary = {}
var at := Vector2i(8, 8)
var chosen := -1  ## A module's id.
var placing := ""
var turn := 0
var why := ""  ## Why it can't go here, or "".
var _bounds := Rect2i()


func _init() -> void:
	focus_mode = Control.FOCUS_ALL
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL


func show_base(b: Dictionary) -> void:
	base = b
	var n := int(BaseBook.all().base.plot_cells)
	_bounds = Rect2i()
	for p: Vector2i in b.get("plots", []):
		var r := Rect2i(p * n, Vector2i(n, n))
		_bounds = r if _bounds.size == Vector2i.ZERO else _bounds.merge(r)
	queue_redraw()


func _scale() -> float:
	return minf(size.x / maxf(_bounds.size.x, 1), size.y / maxf(_bounds.size.y, 1))


func to_screen(cell: Vector2) -> Vector2:
	var s := _scale()
	return (cell - Vector2(_bounds.position)) * s + (size - Vector2(_bounds.size) * s) * 0.5


func cell_at(p: Vector2) -> Vector2i:
	var s := _scale()
	return Vector2i(((p - (size - Vector2(_bounds.size) * s) * 0.5) / s).floor()) + _bounds.position


func module_at(cell: Vector2i) -> Dictionary:
	for m: Dictionary in base.get("modules", []):
		if Rect2i(m.cell, BaseModel.footprint(m.key, m.turn)).has_point(cell):
			return m
	return {}


func move_to(cell: Vector2i) -> void:
	cell = cell.clamp(_bounds.position, _bounds.end - Vector2i.ONE)
	if cell != at:
		at = cell
		moved.emit(at)
		queue_redraw()


func _gui_input(e: InputEvent) -> void:
	for d: Array in [["ui_left", Vector2i.LEFT], ["ui_right", Vector2i.RIGHT], ["ui_up", Vector2i.UP], ["ui_down", Vector2i.DOWN]]:
		# At the edge the press is left alone, so that it moves on to the next control.
		if e.is_action_pressed(d[0], true) and _bounds.has_point(at + d[1]):
			move_to(at + d[1])
			accept_event()
			return
	if e.is_action_pressed("ui_accept"):
		pressed.emit(at)
		accept_event()
	elif e is InputEventMouseMotion and placing != "":
		_hover(e.position)
	elif e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
		grab_focus()
		_hover(e.position)
		pressed.emit(at)
		accept_event()


func _hover(p: Vector2) -> void:
	var c := cell_at(p)
	if _bounds.has_point(c):
		move_to(c)


func _box(cell: Vector2i, f: Vector2i, inset := 1.5) -> Rect2:
	return Rect2(to_screen(cell), Vector2(f) * _scale()).grow(-inset)


func _draw() -> void:
	if base.is_empty():
		return
	var n := int(BaseBook.all().base.plot_cells)
	var s := _scale()
	var legs: float = BaseBook.all().base.legs_m
	for p: Vector2i in base.plots:
		var r := Rect2(to_screen(p * n), Vector2(n, n) * s)
		draw_rect(r, Color(1, 1, 1, 0.05))
		for x in n:
			for z in n:
				var d := BaseBook.depth(base, p * n + Vector2i(x, z))
				var c := Rect2(to_screen(p * n + Vector2i(x, z)), Vector2(s, s))
				if d < 0.0 or d > legs:  # hatched, so it reads without colour
					draw_line(c.position, c.end, Color(UiStyle.attention(), 0.5), 1.0)
					draw_line(c.position + Vector2(s, 0), c.position + Vector2(0, s), Color(UiStyle.attention(), 0.5), 1.0)
				else:
					draw_rect(c, Color(1, 1, 1, 0.07 * (1.0 - d / legs)))
		for i in range(1, n):
			draw_line(r.position + Vector2(i * s, 0), r.position + Vector2(i * s, r.size.y), Color(1, 1, 1, 0.05))
			draw_line(r.position + Vector2(0, i * s), r.position + Vector2(r.size.x, i * s), Color(1, 1, 1, 0.05))
		draw_rect(r, UiStyle.LINE, false, 1.0)
	var font := UiStyle.font(true)
	var px := UiStyle.px(UiStyle.SIZE_SMALL)
	for m: Dictionary in base.modules:
		var b := _box(m.cell, BaseModel.footprint(m.key, m.turn))
		var on: bool = m.running and m.level > 0
		var fill := UiStyle.FILL if m.id == chosen else Color(UiStyle.FILL, 0.3 if on else 0.12)
		draw_rect(b, fill)
		draw_rect(b, UiStyle.FILL if m.level > 0 else UiStyle.LINE, false, 1.0)
		if m.health < 0.5:
			draw_rect(Rect2(b.position, Vector2(b.size.x, 3)), UiStyle.danger())
		var word: String = LETTERS.get(m.key, "")
		var wide := font.get_string_size(word, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
		if wide > b.size.x - 4 and b.size.y > wide:  # up the side of a narrow one
			draw_set_transform(b.get_center() + Vector2(px * 0.35, wide * 0.5), -PI * 0.5)
			draw_string(font, Vector2.ZERO, word, HORIZONTAL_ALIGNMENT_LEFT, -1, px, UiStyle.DARK if m.id == chosen else UiStyle.TEXT)
			draw_set_transform(Vector2.ZERO)
		else:
			if wide > b.size.x - 2:
				word = word.left(1)
				wide = font.get_string_size(word, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
			draw_string(font, b.get_center() + Vector2(-wide * 0.5, px * 0.35), word, HORIZONTAL_ALIGNMENT_LEFT, -1, px, UiStyle.DARK if m.id == chosen else UiStyle.TEXT)
	for l in BaseModel.links(base.modules):
		draw_circle(to_screen(l / float(BaseBook.all().base.cell_m) + Vector2.ONE * n * 0.5), maxf(s * 0.14, 3.0), UiStyle.TEXT)
	if placing != "":
		var b := _box(at, BaseModel.footprint(placing, turn), 0.0)
		var c := UiStyle.good() if why == "" else UiStyle.danger()
		draw_rect(b, Color(c, 0.35))
		draw_rect(b, c, false, 2.0)
		if why != "":
			draw_line(b.position, b.end, c, 2.0)
	elif has_focus():
		draw_rect(_box(at, Vector2i.ONE, 0.0), UiStyle.FILL, false, 2.0)

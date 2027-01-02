## The name of what is in each place on a gun, on a plate near it with a line to the spot. No plate lies over another
## or off the picture, and the chosen one is filled.
class_name GunLabels
extends Control

const GAP := 8.0
const PAD := Vector2(9, 3)
const ROWS := 4
const STEP := 16.0
## Places under a gun, whose names go below it. The others go above.
const BELOW := ["mount_front_grip", "mount_magazine", "mount_handle", "mount_shroud"]

var stage: GearStage
var places: Array = []: ## [marker on the gun, words, chosen, place]
	set(v):
		places = v
		queue_redraw()
## The place whose row is in focus in the list, marked as the chosen one is.
var marked := "":
	set(v):
		if v != marked:
			marked = v
			queue_redraw()
## Words that lie over the picture, which no plate may cover.
var keep_off: Array[Control] = []
var _seen := []


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)


func _process(_dt: float) -> void:
	# Room for a row above and below the gun, which follows the size of text.
	stage.margin = plate_height() + 3.0 * GAP
	var now := [stage.turned(), stage.camera.transform, stage.size, plate_height(), keep_off.map(func(c: Control) -> Rect2: return c.get_global_rect())]
	if now != _seen:
		_seen = now
		queue_redraw()


func plate_height() -> float:
	return float(UiStyle.px(UiStyle.SIZE_BODY)) * 1.2 + PAD.y * 2


## Where the gun is in the picture.
func gun_rect() -> Rect2:
	var out := Rect2()
	var gun := stage.turntable.get_child(0) as GunModel if stage.turntable.get_child_count() > 0 else null
	if gun == null:
		return out
	for mesh: MeshInstance3D in gun.find_children("*", "MeshInstance3D", true, false):
		if not mesh.is_visible_in_tree():
			continue
		var box := mesh.get_aabb()
		for i in 8:
			var at := stage.camera.unproject_position(mesh.global_transform * box.get_endpoint(i))
			out = Rect2(at, Vector2.ZERO) if out == Rect2() else out.expand(at)
	return out


## Where each plate goes: `[words, chosen, its rectangle, the point on the gun]`. Each is put in one of a few rows
## above or below the gun, as near its point as the others leave room for, left to right.
func laid_out() -> Array:
	var gun := stage.turntable.get_child(0) as GunModel if stage.turntable.get_child_count() > 0 else null
	if gun == null:
		return []
	var out := []
	for p: Array in places:
		var mark := gun.point(p[0])
		if mark != null:
			var chosen: bool = p[2] or (p.size() > 3 and p[3] == marked)
			# Rolled right over, its underside is the one away from whoever looks.
			var above: bool = (not p[0] in BELOW) == (cos(stage.turned()) >= 0.0)
			out.append([p[1], chosen, Rect2(), stage.camera.unproject_position(mark.global_position), above])
	out.sort_custom(func(a: Array, b: Array) -> bool: return a[3].x < b[3].x)
	var body := gun_rect()
	var taken: Array[Rect2] = []
	for c in keep_off:
		if c.is_visible_in_tree():
			taken.append(Rect2(c.global_position - global_position, c.size).grow(2))
	var lines: Array = []
	for o: Array in out:
		var wide := _wide(o[0]) + PAD.x * 2
		o[2] = _place(Vector2(wide, plate_height()), o[3], o[4], body, taken, lines)
		taken.append(o[2])
		lines.append([_from(o[2], o[3]), o[3]])
	return out


func _place(plate: Vector2, at: Vector2, above: bool, body: Rect2, taken: Array[Rect2], lines: Array) -> Rect2:
	var best := Rect2()
	var least := INF
	var reach := int(ceil(size.x / STEP))
	var rows: Array = []
	for i in ROWS:
		var up := body.position.y - GAP * 2 - plate.y - i * (plate.y + GAP)
		var down := body.end.y + GAP * 2 + i * (plate.y + GAP)
		# A row that would be off the picture is pushed back on to it.
		rows.append([clampf(up, 0, size.y - plate.y), i * 50.0 + (0.0 if above else 130.0)])
		rows.append([clampf(down, 0, size.y - plate.y), i * 50.0 + (130.0 if above else 0.0)])
	# Anywhere at all, for when the rows are full.
	var y := 0.0
	while y <= size.y - plate.y:
		rows.append([y, 2000.0])
		y += plate.y / 2.0
	for row: Array in rows:
		if row[1] >= 2000.0 and least < 2000.0:
			break
		for step in range(-reach, reach + 1):
			var x := clampf(at.x - plate.x / 2.0 + step * STEP, 0, maxf(0, size.x - plate.x))
			var r := Rect2(Vector2(x, row[0]), plate)
			var cost: float = row[1] + absf(r.get_center().x - at.x) + absf(r.get_center().y - at.y) * 0.3
			if r.intersects(body):
				cost += 400.0
			if cost >= least or taken.any(func(t: Rect2) -> bool: return t.grow(GAP / 2.0).intersects(r)):
				continue
			var from := _from(r, at)
			for l: Array in lines:
				if Geometry2D.segment_intersects_segment(from, at, l[0], l[1]) != null:
					cost += 220.0
			if cost < least:
				least = cost
				best = r
	return best


## Where the line leaves the plate.
static func _from(r: Rect2, to: Vector2) -> Vector2:
	return Vector2(clampf(to.x, r.position.x + 10, r.end.x - 10), r.end.y if to.y > r.get_center().y else r.position.y)


func _wide(words: String) -> float:
	return UiStyle.font(true).get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x


func _draw() -> void:
	var tall := UiStyle.px(UiStyle.SIZE_BODY)
	var all := laid_out()
	# Every line first, so that none runs over a name. The chosen one last, on top.
	all.sort_custom(func(a: Array, b: Array) -> bool: return not a[1] and b[1])
	for o: Array in all:
		var from := _from(o[2], o[3])
		draw_line(from, o[3], Color(0, 0, 0, 0.6), 4.0 if o[1] else 3.0, true)
		draw_line(from, o[3], UiStyle.TEXT if o[1] else Color(UiStyle.TEXT, 0.65), 2.0 if o[1] else 1.0, true)
	for o: Array in all:
		var at: Vector2 = o[3]
		var r := 7.0 if o[1] else 5.0
		var diamond := PackedVector2Array([at + Vector2(0, -r), at + Vector2(r, 0), at + Vector2(0, r), at + Vector2(-r, 0)])
		draw_colored_polygon(diamond, UiStyle.TEXT if o[1] else UiStyle.DARK)
		diamond.append(diamond[0])
		draw_polyline(diamond, UiStyle.DARK if o[1] else UiStyle.TEXT, 1.5, true)
		var plate: Rect2 = o[2]
		draw_rect(plate, UiStyle.FILL if o[1] else Color(UiStyle.DARK, 0.88))
		draw_rect(plate, UiStyle.TEXT if o[1] else UiStyle.LINE, false, 1.0)
		var font := UiStyle.font(true)
		var base := plate.position.y + (plate.size.y - font.get_height(tall)) / 2.0 + font.get_ascent(tall)
		draw_string(font, Vector2(plate.position.x + PAD.x, base), o[0], HORIZONTAL_ALIGNMENT_LEFT, -1, tall, UiStyle.DARK if o[1] else UiStyle.TEXT)

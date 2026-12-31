class_name UiFigure
extends Control
## The outline of the player or their ship. Hurt parts are filled, and named beside it.

var _person := true
var _hurt := {}


func show_state(s: UiState) -> void:
	_person = s.context == "foot"
	var next := {}
	if _person:
		for k in s.person.get("limbs", {}):
			var v := float(s.person["limbs"][k])
			if v < 0.95: next[k] = v
	else:
		for p in s.ship.get("parts", []):
			var v := float(p.get("state", 1.0))
			var side := side_of(str(p.get("name", "")))
			if v < 0.6: next[side] = minf(v, next.get(side, 1.0))
	var want := Vector2(24, 72) if _person else Vector2(64, 64)
	if next != _hurt or custom_minimum_size != want:
		_hurt = next
		custom_minimum_size = want
		queue_redraw()


static func side_of(part: String) -> String:
	var n := part.to_lower()
	if "left" in n: return "left"
	if "right" in n: return "right"
	return "middle"


func _draw() -> void:
	if _person: _body()
	else: _ship()


func _shape(id: String, points: Array) -> void:
	var p := PackedVector2Array(points)
	if _hurt.has(id):
		draw_colored_polygon(p, UiStyle.danger() if _hurt[id] < 0.35 else UiStyle.attention())
	p.append(p[0])
	UiHudDraw.stroke(self, p, UiStyle.TITLE, 1.2)


func _body() -> void:
	if _hurt.has("head"):
		draw_circle(Vector2(12, 6), 5.5, UiStyle.danger() if _hurt["head"] < 0.35 else UiStyle.attention())
	draw_arc(Vector2(12, 6), 5.5, 0, TAU, 24, Color(0, 0, 0, 0.45), 3.0, true)
	draw_arc(Vector2(12, 6), 5.5, 0, TAU, 24, UiStyle.TITLE, 1.2, true)
	_shape("chest", [Vector2(6, 14), Vector2(18, 14), Vector2(17, 38), Vector2(7, 38)])
	# We look at the figure from behind, so left is left.
	_shape("left_arm", [Vector2(5, 14), Vector2(5, 20), Vector2(3, 38), Vector2(0.5, 38), Vector2(2, 17)])
	_shape("right_arm", [Vector2(19, 14), Vector2(22, 17), Vector2(23.5, 38), Vector2(21, 38), Vector2(19, 20)])
	_shape("left_leg", [Vector2(7, 40), Vector2(11.5, 40), Vector2(10, 69), Vector2(5.5, 69)])
	_shape("right_leg", [Vector2(12.5, 40), Vector2(17, 40), Vector2(18.5, 69), Vector2(14, 69)])


func _ship() -> void:
	_shape("left", [Vector2(1, 26), Vector2(11, 26), Vector2(11, 61), Vector2(1, 61)])
	_shape("right", [Vector2(53, 26), Vector2(63, 26), Vector2(63, 61), Vector2(53, 61)])
	_shape("middle", [Vector2(32, 1), Vector2(41, 34), Vector2(43, 62), Vector2(21, 62), Vector2(23, 34)])
	for x in [[11, 22], [53, 42]]:
		UiHudDraw.stroke(self, PackedVector2Array([Vector2(x[0], 36), Vector2(x[1], 40)]), UiStyle.TITLE, 1.2)

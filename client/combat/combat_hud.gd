class_name CombatHud
extends Control
## Sights, marks over ships, and the state of guns, shields and repairs. Drawn over the world and
## the same at every graphics level. Nothing shows while the ship has no combat reports.

const REACH := 34.0

var state: UiState
var _s := {}


static func make(from: UiState) -> CombatHud:
	var h := CombatHud.new()
	h.state = from
	h.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return h


func _process(_dt: float) -> void:
	_s = state.combat
	visible = not _s.is_empty() and state.connected and visible_now.call()
	if visible:
		queue_redraw()


## The interface root sets this to say whether a menu is up.
var visible_now: Callable = func() -> bool: return true


## Whether guns matter now: something to shoot at, or a gun in hand away from port.
static func armed(s: Dictionary) -> bool:
	return s.get("role") != null and (s["role"] != "Engineer" or s.get("turret") != null) and (not s["held"] or not hostile(s).is_empty())


static func hostile(s: Dictionary) -> Array:
	return s["contacts"].filter(func(c: Dictionary) -> bool: return c["raider"] and c["status"] == "Working")


func _draw() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null or _s.is_empty():
		return
	var mid := size / 2.0
	var fighting := armed(_s)
	if fighting:
		for c: Dictionary in _s["contacts"]:
			_mark(cam, c)
		if _s["role"] == "Gunner" or _s["turret"] != null:
			_sight(mid, UiStyle.TEXT)
		elif _s["role"] == "Pilot":
			var nose := _ahead(cam)
			if nose.is_finite():
				_sight(nose, UiStyle.TEXT)
		_guns(mid + Vector2(230, 60))
		_ship(mid + Vector2(-230, 60))
	for m: Dictionary in _s["incoming"]:
		_missile(cam, m)
	if _s["doing"] != null:
		var d: Dictionary = _s["doing"]
		UiHudDraw.text(self, mid + Vector2(0, 90), "%s, %d s" % [d["text"], ceili(d["left"])], UiStyle.SIZE_ROW, UiStyle.TEXT, 0, true)


## Where the nose points, on screen, or INF when the view is turned away from it.
func _ahead(cam: Camera3D) -> Vector2:
	# Not by its name, or nothing that uses this class would load in a test.
	var ship: Transform3D = get_node("/root/Game").transform_of(_s["ship"])
	# As far off as what it aims at. From outside the camera is well away from the guns, and the sight
	# would lie beside the lead mark when the aim is good.
	var far := 2000.0
	for c: Dictionary in _s["contacts"]:
		if c["id"] == _s["target"]:
			far = maxf(c["far"], 50.0)
	var p := ship.origin - ship.basis.z * far
	return Vector2.INF if cam.is_position_behind(p) else _on_screen(cam, p)


func _on_screen(cam: Camera3D, p: Vector3) -> Vector2:
	return cam.unproject_position(p) * size / cam.get_viewport().get_visible_rect().size


func _sight(at: Vector2, colour: Color) -> void:
	for way in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		UiHudDraw.stroke(self, PackedVector2Array([at + way * 20, at + way * 30]), colour, 1.5)
	draw_circle(at, 1.5, colour, true, -1, true)


## Raiders wear a chevron and brackets, others a plain diamond, so that shape says who is who.
func _mark(cam: Camera3D, c: Dictionary) -> void:
	var chosen: bool = c["id"] == _s["target"]
	var there: Vector3 = c["position"]
	var gone: bool = c["status"] != "Working"
	var colour := UiStyle.SECONDARY if gone else (UiStyle.danger() if c["raider"] else UiStyle.good())
	var words := "%s  %s" % [c["name"], UiWords.distance(c["far"])]
	if c["status"] == "Disabled": words += "  dead in space"
	elif c.get("running", false): words += "  running"
	var at := _on_screen(cam, there)
	if cam.is_position_behind(there) or not Rect2(Vector2.ZERO, size).grow(-30).has_point(at):
		if chosen or (c["raider"] and not gone):
			_pointer(cam, there, words if chosen else "", colour)
		return
	var r := clampf(14.0 / tan(deg_to_rad(cam.fov / 2.0)) * size.y / maxf(c["far"], 1.0), 12.0, 90.0)
	if not c["raider"]:
		UiHudDraw.diamond(self, at + Vector2(0, -r - 8), 5, colour)
	else:
		UiHudDraw.stroke(self, PackedVector2Array([at + Vector2(-6, -r - 12), at + Vector2(0, -r - 5), at + Vector2(6, -r - 12)]), colour, 2.0)
		var k := r * (0.4 if chosen else 0.25)
		for sx in [-1, 1]:
			for sy in [-1, 1]:
				var p := at + Vector2(sx * r, sy * r)
				UiHudDraw.stroke(self, PackedVector2Array([p - Vector2(sx * k, 0), p, p - Vector2(0, sy * k)]), colour, 2.5 if chosen else 1.5)
	if chosen or c["far"] < 1500.0:
		UiHudDraw.text(self, at + Vector2(0, maxf(r, 32.0) + 14), words, UiStyle.SIZE_SMALL, colour if not chosen else UiStyle.TEXT, 0, chosen)
	if not chosen:
		return
	if c["lead"] != null and not gone and not cam.is_position_behind(c["lead"]):
		# Shoot here. Open in the middle, so it never hides a small ship. Four ticks once in range.
		var p := _on_screen(cam, c["lead"])
		draw_arc(p, 11, 0, TAU, 32, UiStyle.best(), 1.5, true)
		if c["in_range"]:
			for way in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
				UiHudDraw.stroke(self, PackedVector2Array([p + way * 11, p + way * 17]), UiStyle.best(), 2.5)
	if _s["missiles"] > 0 and not gone:
		var lock: float = _s["lock"]
		if lock > 0.0:
			draw_arc(at, r + 24, -PI / 2, -PI / 2 + TAU * lock, 48, UiStyle.best(), 2.0, true)
		if lock >= 1.0:
			UiHudDraw.text(self, at + Vector2(0, -r - 34), "Locked", UiStyle.SIZE_BODY, UiStyle.best(), 0, true)
	if _s.get("tubes", 0) > 0 and not gone and _s["tube_lock"] > 0.0:
		var ready: float = _s["tube_lock"]
		draw_arc(at, r + 30, -PI / 2, -PI / 2 + TAU * ready, 48, UiStyle.TEXT, 2.0, true)
		if ready >= 1.0:
			UiHudDraw.text(self, at + Vector2(0, -r - 54), "Torpedo locked", UiStyle.SIZE_BODY, UiStyle.best(), 0, true)


func _pointer(cam: Camera3D, there: Vector3, words: String, colour: Color) -> void:
	var local := cam.global_transform.affine_inverse() * there
	var way := Vector2(local.x, -local.y).normalized()
	if way == Vector2.ZERO: way = Vector2.DOWN
	var at := UiMarkers.to_edge(Rect2(size * 0.24, size * 0.52), way)
	var n := Vector2(-way.y, way.x)
	UiHudDraw.stroke(self, PackedVector2Array([at - way * 9 + n * 8, at, at - way * 9 - n * 8]), colour, 2.5)
	if words != "":
		UiHudDraw.text(self, at - way * 26, words, UiStyle.SIZE_SMALL, colour, 0)


func _missile(cam: Camera3D, m: Dictionary) -> void:
	if m["position"] == null:
		return
	var there: Vector3 = m["position"]
	var at := _on_screen(cam, there)
	var words := "Missile  %s" % UiWords.distance(m["far"])
	if cam.is_position_behind(there) or not Rect2(Vector2.ZERO, size).grow(-30).has_point(at):
		_pointer(cam, there, words, UiStyle.danger())
		return
	UiHudDraw.stroke(self, PackedVector2Array([at + Vector2(0, -12), at + Vector2(11, 8), at + Vector2(-11, 8), at + Vector2(0, -12)]), UiStyle.danger(), 2.0)
	UiHudDraw.text(self, at + Vector2(0, 22), words, UiStyle.SIZE_SMALL, UiStyle.danger(), 0, true)


func _guns(at: Vector2) -> void:
	var y := at.y
	if _s["held"]:
		UiHudDraw.text(self, Vector2(at.x, y), "Guns locked near port", UiStyle.SIZE_SMALL, UiStyle.SECONDARY)
		return
	for g: Dictionary in _s["guns"]:
		if not g["mine"]:
			continue
		var words := str(g["model"])
		if g["rounds"] != null: words += "  %d" % g["rounds"]
		var out: bool = g["rounds"] != null and int(g["rounds"]) == 0
		if out: words = "%s  empty" % g["model"]
		elif g["hot"]: words += "  too hot"
		UiHudDraw.text(self, Vector2(at.x, y), words, UiStyle.SIZE_BODY, UiStyle.danger() if out or g["hot"] else UiStyle.TEXT, 1, true)
		_bar(Vector2(at.x, y + 14), g["heat"], g["heat"] > 0.75)
		y += 34
	if _s["missiles"] > 0:
		UiHudDraw.text(self, Vector2(at.x, y), "%s  %d" % [_s["missile"], _s["missiles"]], UiStyle.SIZE_BODY, UiStyle.TEXT)
		y += 24
	if _s.get("torpedo") != null:
		var words := "%s  %d ready, %d to load" % [_s["torpedo"], _s["tubes"], _s["spares"]]
		UiHudDraw.text(self, Vector2(at.x, y), words, UiStyle.SIZE_BODY, UiStyle.TEXT if _s["tubes"] > 0 else UiStyle.SECONDARY)


func _ship(at: Vector2) -> void:
	var names := ["Shield front", "Shield back", "Shield left", "Shield right"]
	var y := at.y
	for i: int in _s["shield"].size():
		var v: float = _s["shield"][i]
		var down := v <= 0.01
		UiHudDraw.text(self, Vector2(at.x, y), names[i] + (" down" if down else ""), UiStyle.SIZE_SMALL, UiStyle.danger() if down else UiStyle.TEXT, -1)
		_bar(Vector2(at.x - 90, y + 13), v, v < 0.25)
		y += 30
	var hull: float = _s["hull"]
	UiHudDraw.text(self, Vector2(at.x, y), "Hull %s" % UiWords.percent(hull), UiStyle.SIZE_SMALL, UiStyle.danger() if hull < 0.35 else UiStyle.TEXT, -1)
	_bar(Vector2(at.x - 90, y + 13), hull, hull < 0.35)


func _bar(at: Vector2, value: float, bad: bool) -> void:
	draw_rect(Rect2(at, Vector2(90, 4)), Color(0, 0, 0, 0.5))
	draw_rect(Rect2(at, Vector2(90 * clampf(value, 0, 1), 4)), UiStyle.danger() if bad else UiStyle.FILL)

class_name CombatHud
extends Control
## Sights, marks over ships, and the state of guns, shields and repairs. Drawn over the world and
## the same at every graphics level. Nothing shows while the ship has no combat reports.

const REACH := 34.0

var state: UiState
var _s := {}
var k := 1.0 ## how much larger than usual the text is, so the rows keep apart
var avoid: Callable = func() -> Array[Rect2]: return [] ## where the rest of the HUD stands
var words_at: Array[Rect2] = [] ## what is written, from the last drawing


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
## The ids of the pirate nets there are to mark. CombatNets keeps them.
static var nets: Array = []


## Whether guns matter now: something to shoot at, or a gun in hand away from port.
static func armed(s: Dictionary) -> bool:
	return s.get("role") != null and (s["role"] != "Engineer" or s.get("turret") != null) and (not s["held"] or not hostile(s).is_empty())


## Whether the power is this pilot's to set with one key. With an engineer at the fuses, it is theirs.
static func sets_power(s: Dictionary) -> bool:
	return s.get("role") == "Pilot" and not s.get("engineer", false)


## A raider, or a ship that a war between companies lets you fire on.
static func is_foe(c: Dictionary) -> bool:
	return c["raider"] or c.get("foe", false)


static func hostile(s: Dictionary) -> Array:
	return s["contacts"].filter(func(c: Dictionary) -> bool: return is_foe(c) and c["status"] == "Working")


func _draw() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null or _s.is_empty():
		return
	var mid := size / 2.0
	k = maxf(1.0, UiSettings.shared().get_value("text_scale"))
	words_at.clear()
	var fighting := armed(_s)
	if fighting:
		if _s["role"] == "Gunner" or _s["turret"] != null:
			_sight(mid, UiStyle.TEXT)
		elif _s["role"] == "Pilot":
			var nose := _ahead(cam)
			if nose.is_finite():
				_sight(nose, UiStyle.TEXT)
		_guns(mid + Vector2(230, 60))
		_ship(mid + Vector2(-230, 60))
		for c: Dictionary in _s["contacts"]: # who comes first keeps its place, so the chosen one, then missiles
			if c["id"] == _s["target"]: _mark(cam, c)
	for m: Dictionary in _s["incoming"]:
		_missile(cam, m)
	if fighting:
		for c: Dictionary in _s["contacts"]:
			if c["id"] != _s["target"]: _mark(cam, c)
	_nets(cam)
	if not fighting and _s["doing"] == null:
		_repairs(cam, get_node("/root/Game").transform_of(_s["ship"]))
	if _s["doing"] != null:
		var d: Dictionary = _s["doing"]
		_label(mid + Vector2(0, 90), "%s, %d s" % [d["text"], ceili(d["left"])], UiStyle.SIZE_ROW, UiStyle.TEXT, true)


## Every pirate net the scanner shows, and how far off its hub is.
func _nets(cam: Camera3D) -> void:
	for id: int in nets:
		var there: Variant = get_node("/root/Game").net_at(id)
		if there == null or cam.is_position_behind(there):
			continue
		var at := _on_screen(cam, there)
		if not Rect2(Vector2.ZERO, size).grow(-30).has_point(at):
			continue
		UiHudDraw.diamond(self, at, 7 * k, UiStyle.danger(), false)
		_label(at + Vector2(0, 20 * k), "Net  %s" % UiWords.distance(cam.global_position.distance_to(there)), UiStyle.SIZE_SMALL, UiStyle.SECONDARY)


## A mark on each part in this room that needs work, and what it needs once it is within reach.
func _repairs(cam: Camera3D, ship: Transform3D) -> void:
	for r: Dictionary in _s.get("repairs", []):
		var there: Vector3 = ship * r["at"]
		var at := _on_screen(cam, there)
		if cam.is_position_behind(there) or not Rect2(Vector2.ZERO, size).grow(-30).has_point(at):
			continue
		UiHudDraw.diamond(self, at, 8 * k if r["near"] else 6 * k, UiStyle.attention(), true)
		_label(at + Vector2(0, 22 * k), r["text"], UiStyle.SIZE_SMALL, UiStyle.TEXT if r["near"] else UiStyle.SECONDARY)


## Words in the middle of `at`, or a little to the side of it or below, where they have room.
## With none they stay out, unless they `must` show. The mark itself is there either way.
func _label(at: Vector2, words: String, px: int, colour: Color, must := false) -> void:
	var dims := UiStyle.font(must).get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(px))
	var others: Array[Rect2] = avoid.call()
	others.append_array(words_at)
	var room := false
	for way: Vector2 in [Vector2.ZERO, Vector2(0.15, 0), Vector2(-0.15, 0), Vector2(0.45, 0), Vector2(-0.45, 0), Vector2(0, 1), Vector2(0.45, 1), Vector2(-0.45, 1), Vector2(0, 2), Vector2(0.45, 2), Vector2(-0.45, 2)]:
		var box := Rect2(at + (way - Vector2(0.5, 0.5)) * dims, dims)
		if not others.any(func(o: Rect2) -> bool: return o.intersects(box)):
			at = box.get_center()
			room = true
			break
	if room or must:
		_words(at, words, px, colour, 0, must)


func _words(at: Vector2, words: String, px: int, colour: Color, align := 1, strong := false) -> void:
	words_at.append(UiHudDraw.text(self, at, words, px, colour, align, strong))


## Moves a block of rows up until it is clear of the rest of the HUD.
func _clear(block: Rect2) -> float:
	var low_first: Array[Rect2] = avoid.call()
	low_first.sort_custom(func(a: Rect2, b: Rect2) -> bool: return a.position.y > b.position.y)
	for o in low_first:
		if o.intersects(block): block.position.y = o.position.y - block.size.y - 4.0
	return maxf(block.position.y, 0.0)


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


## What still keeps the clamps from a beaten raider, and how fast she and this ship pass each other.
static func clamp_words(s: Dictionary) -> String:
	if not s.get("clamp") in ["far", "fast"]:
		return ""
	var drift := float(s["clamp_drift"])
	if drift <= s["clamp_slow"]:
		return ". Come nearer to clamp on"
	return ". Passing at %d m/s, %s%d to clamp on" % [roundi(drift), "come nearer and slow to " if s["clamp"] == "far" else "slow to ", roundi(s["clamp_slow"])]


## Raiders, outlaws and enemies in a war wear a chevron and brackets, others a plain diamond, so that shape says who is who.
func _mark(cam: Camera3D, c: Dictionary) -> void:
	var chosen: bool = c["id"] == _s["target"]
	var there: Vector3 = c["position"]
	var gone: bool = c["status"] != "Working"
	var foe: bool = is_foe(c) or c.get("wanted", false)
	var colour := UiStyle.SECONDARY if gone else (UiStyle.danger() if foe else UiStyle.good())
	var words := "%s  %s" % [c["name"], UiWords.distance(c["far"])]
	if c["status"] == "Disabled": words += "  dead in space" + (clamp_words(_s) if chosen and c["far"] < 2000.0 else "")
	elif c.get("running", false): words += "  running"
	elif c.get("wanted", false): words += "  wanted"
	elif c.get("patrol", false): words += "  patrol"
	if c.get("foe", false): words += "  enemy"
	var at := _on_screen(cam, there)
	if cam.is_position_behind(there) or not Rect2(Vector2.ZERO, size).grow(-30).has_point(at):
		if chosen or (foe and not gone):
			_pointer(cam, there, words if chosen else "", colour)
		return
	var r := clampf(14.0 / tan(deg_to_rad(cam.fov / 2.0)) * size.y / maxf(c["far"], 1.0), 12.0, 90.0)
	if not foe:
		UiHudDraw.diamond(self, at + Vector2(0, -r - 8), 5, colour)
	else:
		UiHudDraw.stroke(self, PackedVector2Array([at + Vector2(-6, -r - 12), at + Vector2(0, -r - 5), at + Vector2(6, -r - 12)]), colour, 2.0)
		var arm := r * (0.4 if chosen else 0.25)
		for sx in [-1, 1]:
			for sy in [-1, 1]:
				var p := at + Vector2(sx * r, sy * r)
				UiHudDraw.stroke(self, PackedVector2Array([p - Vector2(sx * arm, 0), p, p - Vector2(0, sy * arm)]), colour, 2.5 if chosen else 1.5)
	if chosen or c["far"] < 1500.0:
		_label(at + Vector2(0, maxf(r, 32.0) + 14 * k), words, UiStyle.SIZE_SMALL, colour if not chosen else UiStyle.TEXT, chosen)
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
			_words(at + Vector2(0, -r - 24 - 10 * k), "Locked", UiStyle.SIZE_BODY, UiStyle.best(), 0, true)
	if _s.get("tubes", 0) > 0 and not gone and _s["tube_lock"] > 0.0:
		var ready: float = _s["tube_lock"]
		draw_arc(at, r + 30, -PI / 2, -PI / 2 + TAU * ready, 48, UiStyle.TEXT, 2.0, true)
		if ready >= 1.0:
			_words(at + Vector2(0, -r - 24 - 30 * k), "Torpedo locked", UiStyle.SIZE_BODY, UiStyle.best(), 0, true)


func _pointer(cam: Camera3D, there: Vector3, words: String, colour: Color) -> void:
	var local := cam.global_transform.affine_inverse() * there
	var way := Vector2(local.x, -local.y).normalized()
	if way == Vector2.ZERO: way = Vector2.DOWN
	var at := UiMarkers.to_edge(Rect2(size * 0.24, size * 0.52), way)
	var n := Vector2(-way.y, way.x)
	UiHudDraw.stroke(self, PackedVector2Array([at - way * 9 + n * 8, at, at - way * 9 - n * 8]), colour, 2.5)
	if words != "":
		_label(beside_pointer(at, way, UiStyle.font(true).get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_SMALL)), size.x), words, UiStyle.SIZE_SMALL, colour, true)


## The middle of the words for a pointer: under it, or over one that points down, and never across it.
static func beside_pointer(at: Vector2, way: Vector2, words: Vector2, wide: float) -> Vector2:
	var off := 14.0 + words.y / 2.0
	var x := clampf(at.x, words.x / 2.0 + 8.0, maxf(wide - words.x / 2.0 - 8.0, words.x / 2.0 + 8.0))
	return Vector2(x, at.y + (-off if way.y > 0.3 else off))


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
	_label(at + Vector2(0, 12 + 10 * k), words, UiStyle.SIZE_SMALL, UiStyle.danger(), true)


func _guns(at: Vector2) -> void:
	var mine: Array = _s["guns"].filter(func(g: Dictionary) -> bool: return g["mine"])
	var tall := (mine.size() * 34.0 + (24.0 if _s["missiles"] > 0 else 0.0) + (24.0 if _s.get("torpedo") != null else 0.0)) * k
	var y := _clear(Rect2(at.x, at.y - 12 * k, 90 * k, maxf(tall, 24 * k))) + 12 * k
	if _s["held"]:
		_words(Vector2(at.x, y), "Guns locked near port", UiStyle.SIZE_SMALL, UiStyle.SECONDARY)
		return
	for g: Dictionary in mine:
		var out: bool = g["rounds"] != null and int(g["rounds"]) == 0
		var words := gun_words(g)
		_words(Vector2(at.x, y), words, UiStyle.SIZE_BODY, UiStyle.danger() if out or g["hot"] else UiStyle.TEXT, 1, true)
		_bar(Vector2(at.x, y + 14 * k), g["heat"], g["heat"] > 0.75)
		y += 34 * k
	if _s["missiles"] > 0:
		_words(Vector2(at.x, y), "%s  %d left" % [_s["missile"], _s["missiles"]], UiStyle.SIZE_BODY, UiStyle.TEXT)
		y += 24 * k
	if _s.get("torpedo") != null:
		var words := "%s  %d ready, %d to load" % [_s["torpedo"], _s["tubes"], _s["spares"]]
		_words(Vector2(at.x, y), words, UiStyle.SIZE_BODY, UiStyle.TEXT if _s["tubes"] > 0 else UiStyle.SECONDARY)


## "Pike Single  212 rounds". A bare number could be anything.
static func gun_words(g: Dictionary) -> String:
	if g["rounds"] != null and int(g["rounds"]) == 0:
		return "%s  empty" % g["model"]
	var words := str(g["model"])
	if g["rounds"] != null: words += "  " + UiWords.crates(int(g["rounds"]), "round")
	return words + "  too hot" if g["hot"] else words


func _ship(at: Vector2) -> void:
	var names := ["Shield front", "Shield back", "Shield left", "Shield right"]
	var now: Array = _s.get("shield_now", [])
	var rows: int = _s["shield"].size() + 1
	var y := _clear(Rect2(at.x - 170 * k, at.y - 10 * k, 170 * k, rows * 30 * k)) + 10 * k
	for i: int in _s["shield"].size():
		var v: float = _s["shield"][i]
		var down := v <= 0.01
		var doing: String = now[i] if i < now.size() else ""
		_words(Vector2(at.x, y), names[i] + (", " + doing if doing != "" else (" down" if down else "")), UiStyle.SIZE_SMALL, UiStyle.danger() if down else UiStyle.TEXT, -1)
		_bar(Vector2(at.x - 90, y + 13 * k), v, v < 0.25)
		y += 30 * k
	var hull: float = _s["hull"]
	_words(Vector2(at.x, y), "Hull %s" % UiWords.percent(hull), UiStyle.SIZE_SMALL, UiStyle.danger() if hull < 0.35 else UiStyle.TEXT, -1)
	_bar(Vector2(at.x - 90, y + 13 * k), hull, hull < 0.35)


func _bar(at: Vector2, value: float, bad: bool) -> void:
	draw_rect(Rect2(at, Vector2(90, 4)), Color(0, 0, 0, 0.5))
	draw_rect(Rect2(at, Vector2(90 * clampf(value, 0, 1), 4)), UiStyle.danger() if bad else UiStyle.FILL)

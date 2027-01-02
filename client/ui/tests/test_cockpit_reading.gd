extends UiTest
## UIX-001: can the cockpit screens be read at 1080p from the pilot's seat? Every ship's glass is
## projected as the game's camera would see it, and the capital letters drawn on it are measured.

const PICTURE := Vector2(1920, 1080)
const FOV := 75.0 ## boot.gd's, vertical
const NECK := Vector2(1.9, 1.2) ## boot.gd's: how far a pilot can turn their head, in radians
const NEAR_KINDS: Array[String] = ["main", "flight", "course"]
const NEAR_FLOOR := 10.0 ## capital height in picture pixels, for what is flown by
const REST_FLOOR := 8.0
const OWN := 2.5 ## metres: further off than this a screen is another post's, not the pilot's
## The pilot's screens whose glass is too small or too far for the floor with the smallest letters we draw.
## Only the ship's model can mend these.
const SMALL_GLASS: Array[String] = [
	"meridian/screen_load", "meridian/screen_main", "relay/screen_crew", # part under a hood, and the rest is not enough
	"drudge/screen_radar", # 2.3 m off
	"patience/screen_pilot_1", "patience/screen_pilot_2", "patience_wreck/screen_pilot_1", "patience_wreck/screen_pilot_2", # behind the desk and each other's rims
	"gannet/screen_crew", "gannet/screen_load", "gannet/screen_main", "gannet/screen_map", "gannet/screen_systems", # 0.30 m wide, up to 2.3 m off
	"meridian/screen_map", # 2.2 m off
	"stray/screen_tow", # 0.30 m wide
]
const LONG_NAME := "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW" ## 32 bytes, the most a name can be


## The height of a capital letter for each pixel of font size, from the font itself.
static func cap_height() -> float:
	var ts := TextServerManager.get_primary_interface()
	var rid: RID = UiStyle.font(true).get_rids()[0]
	var glyph := ts.font_get_glyph_index(rid, 100, "H".unicode_at(0), 0)
	var points: PackedVector3Array = ts.font_get_glyph_contours(rid, 100, glyph)["points"]
	var low := 0.0
	var high := 0.0
	for p in points:
		low = minf(low, p.y)
		high = maxf(high, p.y)
	return (high - low) / 100.0


## Where a node stands in the ship, for a ship that is not in the tree.
static func _place(node: Node3D, ship: Node) -> Transform3D:
	var t := Transform3D.IDENTITY
	var n: Node = node
	while n != ship:
		if n is Node3D:
			t = (n as Node3D).transform * t
		n = n.get_parent()
	return t


## The glass of one screen in ship axes: {"middle", "across" (u 0 to 1), "down" (v 0 to 1)}.
static func glass(ship: ShipModel, mesh: MeshInstance3D, surface: int) -> Dictionary:
	var a := mesh.mesh.surface_get_arrays(surface)
	var points: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var uvs: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
	var index: Variant = a[Mesh.ARRAY_INDEX]
	var i := PackedInt32Array([0, 1, 2]) if index == null else (index as PackedInt32Array).slice(0, 3)
	var at := _place(mesh, ship)
	var e1 := at * points[i[1]] - at * points[i[0]]
	var e2 := at * points[i[2]] - at * points[i[0]]
	var u1 := uvs[i[1]] - uvs[i[0]]
	var u2 := uvs[i[2]] - uvs[i[0]]
	var det := u1.x * u2.y - u2.x * u1.y
	var across := (e1 * u2.y - e2 * u1.y) / det
	var down := (e2 * u1.x - e1 * u2.x) / det
	var from := Vector2(0.5, 0.5) - uvs[i[0]]
	return {"middle": at * points[i[0]] + across * from.x + down * from.y, "across": across, "down": down}


## Every screen of a ship: {"name", "kind", "glass"}.
static func screens(ship: ShipModel) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for mesh: MeshInstance3D in ship.find_children("*", "MeshInstance3D", true, false):
		for surface in mesh.mesh.get_surface_count():
			var m := mesh.mesh.surface_get_material(surface)
			if m == null or m.resource_name != "screen":
				continue
			for s in ship.data.screens:
				if s.part == mesh.name:
					out.append({"name": str(s.name), "kind": UiCockpitScreens.kind_of(s.name), "glass": glass(ship, mesh, surface), "mesh": mesh})
	return out


## The solid things of a ship's rooms, as boxes and triangles in ship axes.
static func solids(ship: ShipModel) -> Array:
	var out := []
	var rooms := ship.get_node_or_null("Inside")
	for mesh: MeshInstance3D in (rooms if rooms else ship).find_children("*", "MeshInstance3D", true, false):
		out.append([_place(mesh, ship) * mesh.mesh.get_aabb(), mesh, null])
	return out


## The triangles that could stand between the eye and a glass: those inside the pyramid from the one to the other.
static func between(ship: ShipModel, things: Array, eye: Vector3, g: Dictionary) -> PackedVector3Array:
	var corners: Array[Vector3] = []
	for c: Vector2 in [Vector2(-0.5, -0.5), Vector2(0.5, -0.5), Vector2(0.5, 0.5), Vector2(-0.5, 0.5)]:
		corners.append(g["middle"] + g["across"] * c.x + g["down"] * c.y)
	var box := AABB(eye, Vector3.ZERO)
	var sides: Array[Plane] = []
	for i in 4:
		box = box.expand(corners[i])
		var side := Plane(eye, corners[i], corners[(i + 1) % 4])
		sides.append(-side if side.is_point_over(g["middle"]) else side) # facing out
	var out := PackedVector3Array()
	for thing: Array in things:
		if not (thing[0] as AABB).grow(0.001).intersects(box):
			continue
		if thing[2] == null:
			thing[2] = _place(thing[1], ship) * (thing[1] as MeshInstance3D).mesh.get_faces()
		var f: PackedVector3Array = thing[2]
		for i in range(0, f.size(), 3):
			if not sides.any(func(p: Plane) -> bool: return p.is_point_over(f[i]) and p.is_point_over(f[i + 1]) and p.is_point_over(f[i + 2])):
				out.append_array([f[i], f[i + 1], f[i + 2]])
	return out


static func blocked(near: PackedVector3Array, eye: Vector3, to: Vector3) -> bool:
	for i in range(0, near.size(), 3):
		if Geometry3D.segment_intersects_triangle(eye, to, near[i], near[i + 1], near[i + 2]) != null:
			return true
	return false


## Whether nothing of the ship stands between the eye and most of the glass.
static func clear_view(ship: ShipModel, things: Array, eye: Vector3, g: Dictionary) -> bool:
	var seen := 0
	for spot: Vector2 in [Vector2.ZERO, Vector2(-0.3, -0.3), Vector2(0.3, -0.3), Vector2(-0.3, 0.3), Vector2(0.3, 0.3)]:
		var to: Vector3 = g["middle"] + g["across"] * spot.x + g["down"] * spot.y
		to -= (to - eye).normalized() * 0.04
		var hit := false
		for thing: Array in things:
			if (thing[0] as AABB).intersects_segment(eye, to) == null:
				continue
			if thing[2] == null:
				thing[2] = _place(thing[1], ship) * (thing[1] as MeshInstance3D).mesh.get_faces()
			hit = blocked(thing[2], eye, to)
			if hit:
				break
		seen += 0 if hit else 1
	return seen >= 3


## How many pixels of the picture one pixel of the panel takes, going down the glass, looking straight
## at its middle. 0 when the pilot cannot turn that far, or sees its back.
static func pixels(eye: Transform3D, g: Dictionary) -> float:
	var to: Vector3 = g["middle"] - eye.origin
	var local := eye.basis.inverse() * to
	var half := Vector2(atan(tan(deg_to_rad(FOV) / 2.0) * PICTURE.x / PICTURE.y), deg_to_rad(FOV) / 2.0)
	if absf(atan2(local.x, -local.z)) > NECK.x + half.x or absf(asin(local.y / local.length())) > NECK.y + half.y:
		return 0.0
	var front: Vector3 = (g["across"] as Vector3).cross(g["down"]).normalized()
	if absf(front.dot(to.normalized())) < 0.15 or front.dot(to) < 0.0:
		return 0.0
	var ray := to.normalized()
	var down: Vector3 = g["down"]
	var flat := down - ray * down.dot(ray)
	var focal := PICTURE.y / 2.0 / tan(deg_to_rad(FOV) / 2.0)
	return focal * flat.length() / to.length() / UiCockpitPanel.SIZE.y


func draw_panel(kind: String, state: UiState, ground: Texture2D = null) -> UiCockpitPanel:
	var p := UiCockpitPanel.make(kind, state)
	p.below = ground
	tree.root.add_child(p)
	await frames(2)
	return p


func _demo(scene: String) -> UiState:
	var s := UiState.new()
	UiDemo.fill(s, scene)
	return s


## The longest and the most of everything a screen can be asked to show.
func _crowded() -> Array[UiState]:
	var parts := []
	for name: String in ["Main engines", "Lift engines", "Thrusters", "Long drive", "Heat panels", "Landing gear", "Fuel tanks", "Right flap"]:
		parts.append({"name": name, "state": [1.0, 0.6, 0.2, 0.0][parts.size() % 4], "note": ["", "1 of 3 fuses, patched, hot", "Torn off", "patched"][parts.size() % 4]})
	var ship := {"cargo": {"crates": 40, "room": 40, "kg": 999999.0, "balance": 1.0}, "parts": parts, "power": {"used": 99, "total": 99},
		"hull": 1.0, "mode": "Travel", "speed": 99940.0, "height": 9999.0, "climb": -99.9, "pitch": 30.0, "roll": 40.0, "gear": 0.5, "fuel": 0.1, "lift": 1.0}
	var crew := []
	var radar := []
	for i in 8:
		crew.append({"name": LONG_NAME, "doing": "In another copy of the world", "where": ""})
		radar.append({"name": ["Everything Must Go", LONG_NAME, "Good Neighbour", "Widow's Pick"][i % 4], "tone": ["", "good", "attention", "danger"][i % 4],
			"x": 150.0 * (i % 3), "y": 120.0 * (i % 2)})
	var out: Array[UiState] = []
	for i in 6:
		var s := _demo("space")
		s.ship = ship.duplicate(true)
		s.crew = crew if i < 3 else crew.slice(0, 4)
		s.radar = radar
		s.radar_range = 100000.0 if i % 2 == 0 else 2000.0
		match i:
			0:
				s.burn = {"to": "Reefwright weather post", "state": "burning", "total_s": 5999.0, "left_s": 5999.0, "distance": 9.9e9}
			1:
				s.burn = {"to": "Wreck of the Patience", "state": "align", "off_line": 179.9, "left_s": 5999.0}
				s.ship["stalling"] = true
				s.ship["hull"] = 0.1
			2:
				s.landing = {"station": "Vantry", "base": LONG_NAME, "pad": 14, "state": "open", "distance": 999999.0, "height": 999999.0, "side": 40.0}
			3:
				s.landing = {"station": "Reefwright weather post", "pad": 14, "state": "queued", "distance": 999999.0, "height": 999999.0}
			4:
				s.burn = {}
				s.wick = {"to": "Reefwright weather post", "state": "warming", "warmed": 0.4, "warm_s": 599.0, "trouble": "fight", "glass": 99999.0, "glass_max": 99999.0, "off_line": 179.9}
			5:
				s.burn = {}
				s.wick = {"to": "Wreck of the Patience", "state": "align", "trouble": "resting", "rest_s": 599.0, "glass": 99999.0, "glass_max": 99999.0, "distance": 9.9e9}
		out.append(s)
	return out


func _clean(p: UiCockpitPanel, what: String) -> void:
	var least := UiCockpitPanel.NEAR if p.kind in NEAR_KINDS else UiCockpitPanel.REST
	var flat := p.written.filter(func(w: Dictionary) -> bool: return not w["tilted"])
	for i in flat.size():
		var box: Rect2 = flat[i]["rect"]
		check(flat[i]["size"] >= least, "%s: '%s' is %d, under %d" % [what, flat[i]["text"], flat[i]["size"], least])
		check(Rect2(Vector2.ZERO, UiCockpitPanel.SIZE).grow(1.0).encloses(box), "%s: '%s' runs off the glass, %s" % [what, flat[i]["text"], box])
		for j in i:
			check(not box.grow(-1.0).intersects(flat[j]["rect"]), "%s: '%s' lies over '%s'" % [what, flat[i]["text"], flat[j]["text"]])
		for m: Dictionary in p.marked:
			check(not box.grow(-1.0).has_point(m["at"]), "%s: a mark lies on '%s'" % [what, flat[i]["text"]])


func test_nothing_is_cut_or_laid_over_at_any_text_size() -> void:
	var ground := ImageTexture.create_from_image(Image.create(64, 45, false, Image.FORMAT_RGB8))
	var states := _crowded()
	states.append_array([_demo("foot"), _demo("air"), _demo("space"), UiState.new()])
	var drawn := 0
	for scale: float in [1.0, 1.4, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		for i in states.size():
			for kind: String in UiCockpitPanel.KINDS:
				for belly: Texture2D in ([null, ground] if kind == "main" else [null]):
					var p := UiCockpitPanel.make(kind, states[i])
					p.below = belly
					tree.root.add_child(p)
					await tree.process_frame
					_clean(p, "state %d %s at %.1f" % [i, kind, scale])
					drawn += p.written.size()
					p.free()
	check(drawn > 500, "the screens wrote something: %d" % drawn)
	var sizes := []
	for scale: float in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		var p: UiCockpitPanel = await draw_panel("flight", _demo("space"))
		sizes.append(p.written.filter(func(w: Dictionary) -> bool: return not w["tilted"]).map(func(w: Dictionary) -> int: return w["size"]))
		p.free()
	check(sizes[1].size() == sizes[0].size() and range(sizes[0].size()).all(func(i: int) -> bool: return sizes[1][i] > sizes[0][i]),
		"the text size setting reaches the glass: %s then %s" % sizes)


## Every place the game can name, on the course screen, in full.
func test_no_place_name_is_cut_short() -> void:
	for place: String in ["Reefwright weather post", "Wreck of the Patience", "Harrow storm shelter", "Stackhouse pithead"]:
		var s := _demo("space")
		for state: Dictionary in [{"burn": {"to": place, "state": "ready"}, "landing": {}},
				{"burn": {}, "landing": {"station": place, "pad": 14, "state": "cleared"}}, {"burn": {}, "landing": {}, "wick": {"to": place, "state": "warming"}}]:
			s.take(state)
			var p: UiCockpitPanel = await draw_panel("course", s)
			check(p.written.any(func(w: Dictionary) -> bool: return w["text"] == place), "%s is written out: %s" % [place, p.written.map(func(w: Dictionary) -> String: return w["text"])])
			p.free()


func test_no_state_is_told_by_colour_alone() -> void:
	for colours: String in UiStyle.PALETTES:
		UiSettings.shared().set_value("colours", colours)
		var s: UiState = _crowded()[1]
		var p: UiCockpitPanel = await draw_panel("systems", s)
		var said := p.written.map(func(w: Dictionary) -> String: return w["text"])
		for word: String in ["Good", "Hot", "Torn off", "Patched"]:
			check(word in said, "%s: systems says '%s': %s" % [colours, word, said])
		# Two parts are worn, and four and the hull failing.
		same(p.marked.filter(func(m: Dictionary) -> bool: return m["tone"] == "attention").size(), 2, "%s: parts marked worn" % colours)
		same(p.marked.filter(func(m: Dictionary) -> bool: return m["tone"] == "danger").size(), 5, "%s: parts and hull marked failing" % colours)
		p.free()
		p = await draw_panel("radar", s)
		for tone: String in ["", "good", "attention", "danger"]:
			same(p.marked.filter(func(m: Dictionary) -> bool: return m["tone"] == tone).size(), 2, "%s: radar shapes for '%s'" % [colours, tone])
		p.free()
		p = await draw_panel("flight", s)
		same(p.marked.map(func(m: Dictionary) -> String: return m["tone"]), ["danger", "danger"], "%s: low fuel and the stall" % colours)
		p.free()


func test_letters_can_be_read_from_the_seat() -> void:
	var cap := cap_height()
	var small: Array[String] = []
	var seen_ships := 0
	print("%-14s %-22s %-8s %5s %6s %6s  %s" % ["ship", "screen", "shows", "cap", "wide", "off", "read from"])
	for name in ShipData.names():
		var ship := ShipModel.create(name)
		if ship == null or ship.data.seat("pilot").is_empty():
			continue
		seen_ships += 1
		var things := solids(ship)
		var pilots := ship.data.eye("pilot")
		for s: Dictionary in screens(ship):
			var size := UiCockpitPanel.NEAR if s["kind"] in NEAR_KINDS else UiCockpitPanel.REST
			var floor_px := NEAR_FLOOR if s["kind"] in NEAR_KINDS else REST_FLOOR
			var eye := pilots
			var from := "pilot"
			var ppp := pixels(eye, s["glass"])
			if ppp == 0.0 or eye.origin.distance_to(s["glass"]["middle"]) > OWN or not clear_view(ship, things, eye.origin, s["glass"]):
				# Another post's screen: the nearest seat that sees it.
				ppp = 0.0
				from = "no seat"
				for seat: Dictionary in ship.data.seats:
					var there := ship.data.eye(str(seat["name"]))
					var big := pixels(there, s["glass"])
					if big > ppp and clear_view(ship, things, there.origin, s["glass"]):
						ppp = big
						eye = there
						from = str(seat["name"])
			var tall := ppp * cap * size * UiCockpitScreens.inside(UiCockpitScreens.open_glass(ship.data, s["name"])).get_scale().y
			var off := eye.origin.distance_to(s["glass"]["middle"])
			print("%-14s %-22s %-8s %5.1f %5.2fm %5.2fm  %s%s" % [name, s["name"], s["kind"], tall, s["glass"]["across"].length(), off, from, "" if tall >= floor_px or from == "no seat" else "  SMALL"])
			if from == "pilot" and tall < floor_px:
				small.append("%s/%s" % [name, s["name"]])
		ship.free()
	check(seen_ships >= 21, "every ship with a pilot's seat was measured: %d" % seen_ships)
	_none_new(small, SMALL_GLASS, "the pilot's screens under the floor")


## What is still behind something, which only the ship's model can mend. A word is listed when more than two
## of the 27 spots on it are hidden.
const STILL_HIDDEN: Array[String] = [
	"drudge/screen_radar: Little Mercy", "drudge/screen_systems: Long drive", # a fitting in front of the screens
	"evensong/screen_helm_2: Choose a place on the map, 6.8 km, 3.2° off", # the yoke's arm, thin enough to read round
	"patience/screen_pilot_1: 1,240 m up, 4:20", "patience/screen_pilot_3: Engines, Good", # the desk and the middle screen's rim
	"patience_wreck/screen_pilot_1: 1,240 m up, 4:20", "patience_wreck/screen_pilot_3: Engines, Good",
]


## The words a kind of screen writes over a flight: {the words' box: the words}.
func _words_of(kind: String) -> Dictionary:
	var out := {}
	for scene: String in ["foot", "air", "space"]:
		var p := UiCockpitPanel.make(kind, _demo(scene))
		tree.root.add_child(p)
		await tree.process_frame
		for w: Dictionary in p.written:
			if not w["tilted"]:
				out[w["rect"]] = w["text"]
		p.free()
	return out


func test_the_ship_hides_none_of_the_pilots_words() -> void:
	var words := {}
	for kind: String in UiCockpitPanel.KINDS:
		words[kind] = await _words_of(kind)
	var hidden: Array[String] = []
	for name in ShipData.names():
		var ship := ShipModel.create(name)
		if ship == null or ship.data.seat("pilot").is_empty():
			continue
		var things := solids(ship)
		var eye := ship.data.eye("pilot").origin
		for s: Dictionary in screens(ship):
			var g: Dictionary = s["glass"]
			if pixels(ship.data.eye("pilot"), g) == 0.0 or eye.distance_to(g["middle"]) > OWN or not clear_view(ship, things, eye, g):
				continue
			var near := between(ship, things, eye, g)
			var fit_in := UiCockpitScreens.inside(UiCockpitScreens.open_glass(ship.data, s["name"]))
			var lost: Array[String] = []
			for box: Rect2 in words[s["kind"]]:
				var spots := 0
				for y: float in [0.1, 0.45, 0.8]:
					for x in 9:
						var at: Vector2 = fit_in * (box.position + box.size * Vector2(x / 8.0, y))
						var to: Vector3 = g["middle"] + g["across"] * ((at.x + 20.0) / 680.0 - 0.5) + g["down"] * (at.y / 480.0 - 0.5)
						spots += 1 if blocked(near, eye, to - (to - eye).normalized() * 0.003) else 0
				if spots > 2:
					lost.append(words[s["kind"]][box])
			if not lost.is_empty():
				hidden.append("%s/%s: %s" % [name, s["name"], ", ".join(lost)])
		ship.free()
	_none_new(hidden, STILL_HIDDEN, "words behind something of the ship")


## Only what is not listed is a fault. Ships are mended in other pull requests than this list, so what is mended is
## only named here: take it off the list, and its row out of UiCockpitScreens.OPEN if nothing hides the glass now.
func _none_new(found: Array[String], known: Array[String], what: String) -> void:
	same(found.filter(func(s: String) -> bool: return s not in known), [], what + " that are not listed")
	for s in known:
		if s not in found:
			print("mended, take it off the list: ", s)

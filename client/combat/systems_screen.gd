class_name UiSystemsScreen
extends UiScreen
## The ship from the side with its rooms, parts and people, the power blocks, and repairs at a dock.
## Anybody aboard may look. The engineer moves blocks one by one; the pilot has the presets.

const PRESETS := {"Fight": "Guns and shields first", "Run": "Engines and shields first", "Work": "Everyday flying", "Hide": "As quiet as she gets"}

var _cut: Cutaway
var _facts: VBoxContainer
var _power: VBoxContainer
var _rows := {}
var _spare: Label
var _presets := {}
var _why: Label
var _vents: HFlowContainer
var _vent_why: Label
## The room with people in it that venting was asked for once, and when, milliseconds.
var _sure := [-1, 0]
var _dock: Button
var _tow: Button


func build() -> void:
	cover = 0.55
	var h := UiKit.hbox(40)
	body.add_child(h)
	var left := UiKit.vbox(10)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 2.0
	h.add_child(left)
	left.add_child(UiKit.label("Ship systems", "Title"))
	_cut = Cutaway.new()
	_cut.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(_cut)
	_facts = UiKit.vbox(4)
	left.add_child(_facts)
	_vent_why = UiKit.wrapped("Venting shuts a room's doors and lets its air out into space. That puts the fire out.", "Quiet")
	left.add_child(_vent_why)
	_vents = HFlowContainer.new()
	_vents.add_theme_constant_override("h_separation", 8)
	_vents.add_theme_constant_override("v_separation", 8)
	left.add_child(_vents)

	var side := UiKit.vbox(8)
	side.custom_minimum_size.x = 420
	h.add_child(side)
	var right := UiKit.vbox(8)
	side.add_child(UiKit.scroll(right)) # large text needs more height than there is
	right.add_child(UiKit.label("Power", "Heading"))
	var sets := UiKit.hbox(8)
	right.add_child(sets)
	for p: String in PRESETS:
		var b := UiKit.button(p, func() -> void: _order({"type": "Preset", "value": p}))
		b.tooltip_text = PRESETS[p]
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_presets[p] = b
		sets.add_child(b)
	_power = UiKit.vbox(8)
	right.add_child(_power)
	_spare = UiKit.label("", "Strong")
	right.add_child(_spare)
	_why = UiKit.wrapped("", "Quiet")
	right.add_child(_why)
	# What costs money stays in view, under the list.
	side.add_child(UiKit.line())
	_dock = UiKit.button("", func() -> void: Game.ship_order({"type": "Repair"}))
	_dock.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	side.add_child(_dock)
	_tow = UiKit.button("Ask for a tow to Corrin, 400 credits", func() -> void: Game.ship_order({"type": "Tow"}))
	_tow.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	side.add_child(_tow)
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])
	_refresh()


func _process(_dt: float) -> void:
	_refresh()


func _refresh() -> void:
	var s := state.combat
	_cut.show_ship(s)
	if s.is_empty():
		_spare.text = "You are not aboard a ship"
		_why.text = ""
		for b: Button in _presets.values() + [_dock, _tow]:
			b.disabled = true
		_dock.visible = false
		_tow.visible = false
		_vents.visible = false
		_vent_why.visible = false
		return
	_tow.disabled = false
	_show_vents(s)
	var engineer: bool = s["role"] == "Engineer"
	for p: String in _presets:
		_presets[p].disabled = not engineer and s["role"] != "Pilot"
	for c: Dictionary in s["power"]:
		if not _rows.has(c["id"]):
			_rows[c["id"]] = Row.new(c["name"], _move.bind(null, c["id"]), _move.bind(c["id"], null))
			_power.add_child(_rows[c["id"]])
		_rows[c["id"]].put(c, engineer, int(s["spare"]))
	_spare.text = "%s of power not in use" % UiWords.crates(s["spare"], "block")
	_why.text = "" if engineer else ("Only an engineer at the fuse panel can move single blocks." if s["role"] == "Pilot" else "Stand at the fuse panel in the engine room to work the power.")
	_why.visible = _why.text != ""
	_dock.visible = s["docked"] != null
	if s["docked"] != null:
		var d: Dictionary = s["docked"]
		if d["left"] != null: _dock.text = "The dock is working, %d s" % ceili(d["left"])
		elif d["price"] == 0: _dock.text = "Nothing to mend"
		else: _dock.text = "Repair and restock, %s credits, %d s" % [UiWords.number(d["price"]), d["seconds"]]
		_dock.disabled = d["left"] != null or d["price"] == 0
	_tow.visible = s["status"] == "Disabled"
	var lines := []
	for p: Dictionary in s["parts"]:
		if p["state"] < 0.995 or p["note"] != "":
			lines.append([p["name"], "%s%s" % [UiWords.percent(p["state"]), "  " + p["note"] if p["note"] != "" else ""], "danger" if p["state"] < 0.35 else ("attention" if p["state"] < 0.8 else "")])
	lines.append(["Spares aboard", "%s, %s" % [UiWords.crates(s["stores"]["fuses"], "fuse"), UiWords.crates(s["stores"]["patches"], "patch")], ""])
	if s["runaway"] != null:
		lines.push_front(["Reactor blows in", "%d s" % ceili(s["runaway"]), "danger"])
	if _facts.get_meta("seen", []) != lines:
		_facts.set_meta("seen", lines)
		UiKit.clear(_facts)
		for l: Array in lines.slice(0, 6):
			_facts.add_child(UiKit.fact(l[0], l[1], l[2]))


## A button for each room with fire or smoke in it, or that is being vented. From the pilot's or the
## engineer's seat any room, from anywhere else the one you are in.
func _show_vents(s: Dictionary) -> void:
	var rooms: Array = s["rooms"]
	while _vents.get_child_count() < rooms.size():
		_vents.add_child(UiKit.button("", _vent.bind(_vents.get_child_count())))
	var any := false
	for i in _vents.get_child_count():
		var b: Button = _vents.get_child(i)
		b.visible = i < rooms.size() and (rooms[i]["vent"] or rooms[i]["fire"] > 0.01 or rooms[i]["smoke"] > 0.2)
		if not b.visible:
			continue
		any = true
		var r: Dictionary = rooms[i]
		b.disabled = not (s["role"] in ["Pilot", "Engineer"] or r.get("here", false))
		if r["vent"]: b.text = "Stop venting the %s" % r["name"]
		elif _asked(i): b.text = "%d in the %s. Press again to vent it" % [r["people"], r["name"]]
		else: b.text = "Vent the %s" % r["name"]
	_vents.visible = any
	_vent_why.visible = any


func _asked(room: int) -> bool:
	return _sure[0] == room and Time.get_ticks_msec() - _sure[1] < 5000


func _vent(room: int) -> void:
	var r: Dictionary = state.combat["rooms"][room]
	if not r["vent"] and r["people"] > 0 and not _asked(room):
		_sure = [room, Time.get_ticks_msec()]
		return
	_sure = [-1, 0]
	_order({"type": "Vent", "room": room, "open": not r["vent"]})


func _order(o: Dictionary) -> void:
	Game.ship_order({"type": "Order", "value": o})


func _move(from: Variant, to: Variant) -> void:
	_order({"type": "MoveBlock", "from": from, "to": to})


## "Guns  - [][][][] +"
class Row extends HBoxContainer:
	var less: Button
	var more: Button
	var blocks := Blocks.new()

	func _init(words: String, add: Callable, take: Callable) -> void:
		add_theme_constant_override("separation", 10)
		var l := UiKit.label(words, "Strong")
		l.custom_minimum_size.x = 96
		add_child(l)
		less = UiKit.button("−", take)
		more = UiKit.button("+", add)
		less.tooltip_text = "Take a block from %s" % words
		more.tooltip_text = "Give a block to %s" % words
		add_child(less)
		blocks.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		add_child(blocks)
		add_child(more)

	func put(c: Dictionary, may: bool, spare: int) -> void:
		less.disabled = not may or c["blocks"] == 0
		more.disabled = not may or spare == 0 or c["blocks"] >= c["most"]
		if blocks.now != [c["blocks"], c["normal"], c["most"]]:
			blocks.now = [c["blocks"], c["normal"], c["most"]]
			blocks.queue_redraw()


class Blocks extends Control:
	var now := [0, 0, 1]

	func _init() -> void:
		custom_minimum_size = Vector2(170, 24)
		size_flags_vertical = Control.SIZE_SHRINK_CENTER

	func _draw() -> void:
		var w := size.x / maxf(now[2], 1.0)
		for i: int in now[2]:
			var r := Rect2(i * w, 5, w - 4, 14)
			draw_rect(r, UiStyle.FILL if i < now[0] else UiStyle.TRACK)
		# A tick where full strength is.
		draw_rect(Rect2(now[1] * w - 3, 0, 2, 24), UiStyle.TEXT)


## The ship from its left side, nose to the left.
class Cutaway extends Control:
	var s := {}
	var said: Array[Rect2] = [] ## where the rooms' words were drawn
	var marks: Array[Vector2] = [] ## and the parts' marks

	func _init() -> void:
		custom_minimum_size = Vector2(500, 220)

	func show_ship(now: Dictionary) -> void:
		s = now
		queue_redraw()

	func _draw() -> void:
		said = []
		marks = []
		if s.is_empty():
			return
		var half: Vector3 = s["half"]
		var k := minf(size.x / (half.z * 2.0), size.y / (half.y * 2.6))
		var put := func(p: Vector3) -> Vector2: return size / 2.0 + Vector2(p.z, -p.y) * k
		for r: Dictionary in s["rooms"]:
			var h: Vector3 = r["half"]
			var box := Rect2(put.call(r["at"] + Vector3(0, h.y, -h.z)), Vector2(h.z, h.y) * 2.0 * k).grow(-1.5)
			var fill := Color(UiStyle.SLATE, 0.85)
			var words := ""
			if r["fire"] > 0.01:
				fill = Color(UiStyle.danger(), 0.35 + 0.4 * r["fire"])
				words = "Fire"
			elif r["breach"]:
				fill = Color(UiStyle.attention(), 0.35)
				words = "Hole"
			elif r["air"] < 0.5:
				fill = Color(UiStyle.attention(), 0.2)
				words = "No air"
			elif r["smoke"] > 0.2:
				words = "Smoke"
			draw_rect(box, fill)
			draw_rect(box, UiStyle.danger() if words == "Fire" else UiStyle.LINE, false, 1.5)
			if words != "":
				said.append(UiHudDraw.text(self, Vector2(box.get_center().x, box.position.y + 13), words, UiStyle.SIZE_SMALL, UiStyle.TEXT, 0, true))
			for i: int in r["people"]:
				var at := Vector2(box.position.x + 10 + i * 12, box.end.y - 10)
				draw_circle(at, 4, UiStyle.best(), true, -1, true)
		for p: Dictionary in s["parts"]:
			var v: float = p["state"]
			var at: Vector2 = put.call(p["at"])
			var tone := UiStyle.danger() if v < 0.35 else (UiStyle.attention() if v < 0.8 else UiStyle.good())
			# A mark that would sit on a room's word goes just past the nearer end of it.
			for word: Rect2 in said:
				if word.grow(7).has_point(at):
					at.x = word.position.x - 8 if at.x < word.get_center().x else word.end.x + 8
			marks.append(at)
			UiHudDraw.diamond(self, at, 6, tone, v < 0.8)

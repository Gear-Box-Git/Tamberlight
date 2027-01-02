class_name UiSystemsScreen
extends UiScreen
## The engineer's screen. Across the top the ship from the side, with its rooms, its parts and how warm each runs, and the
## people. Below: what to mend first, the power, the shield and the fuel. Repairs and new parts at a dock are top right.
## Anybody aboard may look. Who may do what is `fine` and `role` in the combat state; whatever is greyed out says why.

const PRESETS := {"Fight": "Guns and shields first", "Run": "Engines and shields first", "Work": "Everyday flying", "Hide": "As quiet as she gets"}
const SIDES := ["Front", "Back", "Left", "Right"]
## One press moves this share of a whole side.
const PUSH := 0.25
## A side takes no more than this, as `SIDE_LIMIT` in crates/tl-systems.
const SIDE_MOST := 1.6
const VENTING := "Venting shuts a room's doors and lets its air out into space. That puts the fire out."
## Ways to pump fuel: [words, across, along]. Forward is -Z.
const PUMPS := [["Forward", 0, -1], ["Back", 0, 1], ["Left", -1, 0], ["Right", 1, 0]]

var _cut: Cutaway
var _first: VBoxContainer
var _facts: VBoxContainer
var _bays: VBoxContainer
var _power: VBoxContainer
var _rows := {}
var _spare: Label
var _supply: Label
var _heat: Label
var _press: Label
var _presets := {}
var _why: Label
var _sides: VBoxContainer
var _side_rows: Array[SideRow] = []
var _shield_why: Label
var _pumps: Array[Button] = []
var _level: Button
var _trim: Label
var _trim_why: Label
var _vents: HFlowContainer
var _vent_why: Label
## The room with people in it that venting was asked for once, and when, milliseconds.
var _sure := [-1, 0]
var _dock: Button
var _fit: Button
var _tow: Button
var _keys := BlockKeys.new()
var _stood := [null, 0.0] ## what had the focus, and how far down its list it was


func build() -> void:
	cover = 0.8
	var v := UiKit.vbox(14)
	body.add_child(v)
	var top := HFlowContainer.new()
	top.add_theme_constant_override("h_separation", 12)
	top.add_theme_constant_override("v_separation", 6)
	v.add_child(top)
	var title := UiKit.label("Ship systems", "Title")
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(title)
	# What costs money stays in view, over everything that scrolls.
	_tow = _big(top, func() -> void: link.ship_order({"type": "Tow"}))
	_tow.text = "Ask for a tow to Corrin, 400 credits"
	_dock = _big(top, func() -> void: link.ship_order({"type": "Repair"}))
	_fit = _big(top, func() -> void: go.emit("fitting"))
	_fit.text = "Change parts and guns"
	_cut = Cutaway.new()
	var columns: Array[VBoxContainer] = []
	if _large():
		# Large text: everything in one list under the title.
		var all := UiKit.vbox(18)
		v.add_child(UiKit.scroll(all))
		_cut.custom_minimum_size.y = 300
		all.add_child(_cut)
		for i in 3:
			columns.append(UiKit.vbox(8))
			all.add_child(columns[i])
	else:
		_cut.size_flags_vertical = Control.SIZE_EXPAND_FILL
		_cut.size_flags_stretch_ratio = 0.5
		v.add_child(_cut)
		var h := UiKit.hbox(44)
		h.size_flags_vertical = Control.SIZE_EXPAND_FILL
		v.add_child(h)
		for wide: float in [1.0, 1.15, 1.0]:
			columns.append(UiKit.vbox(8))
			var s := UiKit.scroll(columns[-1])
			s.size_flags_stretch_ratio = wide
			h.add_child(s)
	_build_first(columns[0])
	_build_power(columns[1])
	_build_shield(columns[2])
	_build_fuel(columns[2])
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])
	if not UiSettings.shared().changed.is_connected(_on_setting):
		UiSettings.shared().changed.connect(_on_setting)
	_refresh()


func _large() -> bool:
	return float(UiSettings.shared().get_value("text_scale")) >= 1.35


func _on_setting(key: String) -> void:
	if key in ["text_scale", "colours"]:
		UiKit.clear(body)
		UiKit.clear(hints)
		_rows.clear()
		_presets.clear()
		_side_rows.clear()
		_pumps.clear()
		build()
		first_focus.call_deferred()


func _big(to: Container, pressed: Callable) -> Button:
	var b := UiKit.button("", pressed)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	to.add_child(b)
	return b


func _build_first(to: VBoxContainer) -> void:
	to.add_child(UiKit.label("Fix first", "Heading"))
	_first = UiKit.vbox(6)
	to.add_child(_first)
	_vent_why = UiKit.wrapped(VENTING, "Quiet")
	to.add_child(_vent_why)
	_vents = HFlowContainer.new()
	_vents.add_theme_constant_override("h_separation", 8)
	_vents.add_theme_constant_override("v_separation", 8)
	to.add_child(_vents)
	_facts = UiKit.vbox(4)
	to.add_child(_facts)
	_bays = UiKit.vbox(4)
	to.add_child(_bays)


func _build_power(to: VBoxContainer) -> void:
	to.add_child(UiKit.label("Power", "Heading"))
	var sets := UiKit.hbox(8)
	to.add_child(sets)
	for p: String in PRESETS:
		var b := UiKit.button(p, _order.bind({"type": "Preset", "value": p}))
		b.tooltip_text = PRESETS[p]
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_presets[p] = b
		sets.add_child(b)
	_spare = UiKit.wrapped("", "Strong")
	to.add_child(_spare)
	_power = UiKit.vbox(3)
	to.add_child(_power)
	_why = UiKit.wrapped("", "Quiet")
	to.add_child(_why)
	_supply = UiKit.wrapped("")
	to.add_child(_supply)
	_heat = UiKit.wrapped("")
	to.add_child(_heat)
	_press = UiKit.wrapped("Press a row's key to give it a block. Hold the key to take one away.", "Quiet")
	to.add_child(_press)


func _build_shield(to: VBoxContainer) -> void:
	to.add_child(UiKit.label("Shield", "Heading"))
	_sides = UiKit.vbox(10)
	to.add_child(_sides)
	_shield_why = UiKit.wrapped("", "Quiet")
	to.add_child(_shield_why)


func _build_fuel(to: VBoxContainer) -> void:
	to.add_child(UiKit.label("Fuel balance", "Heading"))
	_trim = UiKit.wrapped("", "Strong")
	to.add_child(_trim)
	var flow := HFlowContainer.new()
	flow.add_theme_constant_override("h_separation", 8)
	flow.add_theme_constant_override("v_separation", 8)
	to.add_child(flow)
	for p: Array in PUMPS:
		var b := UiKit.button(p[0], _pump.bind(p[1], p[2]))
		_pumps.append(b)
		flow.add_child(b)
	_level = UiKit.button("Even", func() -> void: _order({"type": "Trim", "value": [0.0, 0.0, 0.0]}))
	flow.add_child(_level)
	to.add_child(UiKit.wrapped("Pumping fuel between the tanks moves her weight. Use it when a load makes her pull to one side.", "Quiet"))
	_trim_why = UiKit.wrapped("", "Quiet")
	to.add_child(_trim_why)


func _process(_dt: float) -> void:
	if controls != null and not state.combat.is_empty():
		var asked := _keys.step(controls, state.combat)
		if asked.has("order"):
			_order(asked["order"])
		elif asked.has("why"):
			state.notice.emit(asked["why"], "attention")
	_refresh()
	_keep_in_view()


## The lists grow and shrink by themselves during a fight. Whatever has the focus stays on screen when they push it along.
func _keep_in_view() -> void:
	var f := get_viewport().gui_get_focus_owner()
	var list: Node = f.get_parent() if f != null and is_ancestor_of(f) else null
	while list != null and list != self and not list is ScrollContainer:
		list = list.get_parent()
	if not list is ScrollContainer:
		_stood = [null, 0.0]
		return
	var now := [f, f.global_position.y + list.scroll_vertical]
	if now[0] == _stood[0] and not is_equal_approx(now[1], _stood[1]):
		list.ensure_control_visible.call_deferred(f)
	_stood = now


func _refresh() -> void:
	var s := state.combat
	_cut.show_ship(s, str(link.ships.get(int(s.get("ship", -1)), {}).get("model", "")))
	var docked: Variant = s.get("docked")
	_dock.visible = docked != null
	_fit.visible = docked != null
	_tow.visible = s.get("status") == "Disabled"
	_show_vents(s)
	if s.is_empty():
		_spare.text = "You are not aboard a ship"
		_why.visible = false
		for b: Button in _presets.values() + _pumps + [_level]:
			b.disabled = true
		for l: Label in [_press, _supply, _heat, _shield_why, _trim, _trim_why]:
			l.visible = false
		_list(_first, [["Nothing to see yet", "", ""]])
		return
	if docked != null:
		if docked["left"] != null: _dock.text = "The dock is working, %d s" % ceili(docked["left"])
		elif docked["price"] == 0: _dock.text = "Nothing to mend"
		else: _dock.text = "Repair and restock, %s credits, %d s" % [UiWords.number(docked["price"]), docked["seconds"]]
		_dock.disabled = docked["left"] != null or docked["price"] == 0
	_show_first(s)
	_show_power(s)
	_show_shield(s)
	_show_fuel(s)


## Fills a list only when something in it has changed: rows of [what, how, tone]. With `numbered`, each begins with its place.
func _list(box: VBoxContainer, lines: Array, heading := "", numbered := false) -> void:
	if box.get_meta("seen", []) == [heading, lines]:
		return
	box.set_meta("seen", [heading, lines])
	UiKit.clear(box)
	box.visible = not lines.is_empty()
	if heading != "":
		box.add_child(UiKit.label(heading, "Heading"))
	for i in lines.size():
		var l: Array = lines[i]
		if not numbered:
			box.add_child(UiKit.fact(l[0], l[1], l[2]) if l[1] != "" else UiKit.wrapped(l[0]))
			continue
		var h := UiKit.hbox(12)
		var n := UiKit.label(str(i + 1), "Row", l[2])
		n.custom_minimum_size.x = UiStyle.px(14)
		h.add_child(n)
		var words := UiKit.vbox(0)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.add_child(UiKit.wrapped(l[0], "Strong"))
		words.add_child(UiKit.wrapped(l[1], "Quiet"))
		h.add_child(words)
		box.add_child(h)


func _show_first(s: Dictionary) -> void:
	var jobs := []
	for f: Dictionary in s.get("first", []):
		var at: String = str(f["room"])
		jobs.append([f["text"], "%s, %s" % [at[0].to_upper() + at.substr(1), "here" if f["here"] else "%d m" % maxi(1, roundi(f["far"]))], "danger" if f["urgent"] >= 60.0 else "attention"])
	if s["runaway"] != null:
		jobs.push_front(["The reactor blows in %d s" % ceili(s["runaway"]), "Shut it down at the reactor, or get out", "danger"])
	if jobs.is_empty():
		_list(_first, [["Nothing needs mending.", "", ""]])
	else:
		_list(_first, jobs, "", true)
	_list(_facts, [["Spares aboard", "%s, %s" % [UiWords.crates(s["stores"]["fuses"], "fuse"), UiWords.crates(s["stores"]["patches"], "patch")], ""]])
	_list(_bays, bay_lines(s), "Bays and loose parts")


## Bays that stand open or empty, and what lies about, as rows of [what, how, tone].
static func bay_lines(s: Dictionary) -> Array:
	var out := []
	for b: Dictionary in s.get("bays", []):
		if b["out"]:
			out.append([b["name"] + " bay", "Empty", "danger"])
		elif b["open"]:
			out.append([b["name"] + " bay", "Standing open", "attention"])
	for u: Dictionary in s.get("loose", []):
		var where := "in your hands" if u["mine"] else ("somebody has it" if u["held"] != null else "on the deck")
		out.append(["Loose: %s, %s" % [str(u["name"]).to_lower(), part_words(u["part"])], "%s, %s" % [UiWords.percent(u["health"]), where], "danger" if u["health"] < 0.35 else ""])
	if out.is_empty():
		out.append(["Every bay is shut, and nothing lies loose.", "", ""])
	return out


## "Dray & Sons C, size 2"
static func part_words(p: Dictionary) -> String:
	return "%s %s, size %d" % [p["by"], p["grade"], int(p["size"])]


func _show_power(s: Dictionary) -> void:
	var fine: bool = s.get("fine", s["role"] == "Engineer")
	for p: String in _presets:
		_presets[p].disabled = not fine and s["role"] != "Pilot"
		_presets[p].text = p if s["preset"] != p else "%s, now" % p
	var used := 0
	for c: Dictionary in s["power"]:
		used += int(c["blocks"])
		if not _rows.has(c["id"]):
			_rows[c["id"]] = Row.new(c["name"], BlockKeys.KEYS.get(c["id"], ""), controls, _move.bind(null, c["id"]), _move.bind(c["id"], null))
			_power.add_child(_rows[c["id"]])
		_rows[c["id"]].put(c, fine, int(s["spare"]))
	_spare.text = "%s of power not in use" % UiWords.crates(s["spare"], "block")
	_why.text = ""
	if not fine:
		_why.text = "Only an engineer at the fuse panel can move single blocks." if s["role"] == "Pilot" else "Stand at the fuse panel in the engine room to work the power."
	elif int(s["spare"]) == 0:
		_why.text = "To give something more, take a block from something else first."
	_why.visible = _why.text != ""
	_press.visible = fine and controls != null
	_supply.visible = s.has("supply")
	_heat.visible = s.has("heat")
	if s.has("supply"):
		var gives: float = s["supply"]
		var short := gives + 0.5 < used
		_supply.text = "The reactor gives %d blocks, %d are asked for." % [roundi(gives), used]
		if gives <= 0.0: _supply.text = "The reactor gives nothing. Everything is dark."
		elif short: _supply.text += " Everything runs weaker."
		_tone(_supply, "danger" if gives <= 0.0 else ("attention" if short else ""))
	if s.has("heat"):
		var heat: float = s["heat"]
		_heat.text = "The hottest part is %s of the way to blowing its fuses." % UiWords.percent(heat) if heat < 1.0 else "A part is so hot that it blows its fuses."
		if heat > 0.7: _heat.text += " Fewer blocks in use, or more for cooling, cools her."
		_tone(_heat, "danger" if heat >= 1.0 else ("attention" if heat > 0.7 else ""))


static func _tone(l: Label, tone: String) -> void:
	l.add_theme_color_override("font_color", UiStyle.tone(tone) if tone != "" else UiStyle.TITLE)


## Why nothing can be done to the shield from here, or empty.
static func shield_locked(s: Dictionary) -> String:
	if not s.get("fine", false) and s["role"] != "Pilot":
		return "Only the engineer at the fuse panel, or the pilot, can move the shield's strength."
	return "The reactor gives no power, so nothing moves." if float(s.get("supply", 1.0)) <= 0.0 else ""


## The side that a push to `to` takes from: the fullest other one.
static func giver(shield: Array, to: int) -> int:
	var best := -1
	for i in shield.size():
		if i != to and (best < 0 or shield[i] > shield[best]):
			best = i
	return best


## Why side `to` cannot be given any, or empty.
static func push_locked(s: Dictionary, to: int) -> String:
	var shield: Array = s["shield"]
	var from := giver(shield, to)
	var now: Array = s.get("shield_now", [])
	if to < now.size() and str(now[to]).begins_with("back in"):
		return "The %s has gone down and takes nothing yet, %s." % [SIDES[to].to_lower(), now[to]]
	if shield[to] >= SIDE_MOST - 0.01:
		return "The %s holds all it can." % SIDES[to].to_lower()
	if from < 0 or shield[from] <= 0.01:
		return "There is no strength on another side to give to the %s." % SIDES[to].to_lower()
	return ""


func _show_shield(s: Dictionary) -> void:
	var shield: Array = s["shield"]
	while _side_rows.size() < shield.size():
		var i := _side_rows.size()
		_side_rows.append(SideRow.new(SIDES[i], _push.bind(i), _feed.bind(i)))
		_sides.add_child(_side_rows[i])
	var locked := shield_locked(s)
	var said: Array[String] = []
	if locked != "":
		said.append(locked)
	for i in _side_rows.size():
		var r := _side_rows[i]
		r.visible = i < shield.size()
		if not r.visible:
			continue
		var no := push_locked(s, i)
		if no != "" and locked == "":
			said.append(no)
		var now: String = s["shield_now"][i] if i < s.get("shield_now", []).size() else ""
		r.put(shield[i], now, SIDES[giver(shield, i)].to_lower() if shield.size() > 1 else "", locked == "" and no == "", s.get("fine", false), s.get("focus") != null and int(s["focus"]) == i)
	if locked == "" and not s.get("fine", false):
		said.append("Feeding one side is the engineer's work.")
	elif said.is_empty():
		said.append("A side that is fed charges first, for as long as the engineer stays.")
	_shield_why.text = " ".join(said)
	_shield_why.visible = not said.is_empty()


func _push(to: int) -> void:
	var s := state.combat
	_order({"type": "ShiftShield", "from": giver(s["shield"], to), "to": to, "amount": float(s.get("shield_strength", 0.0)) * PUSH})


func _feed(side: int) -> void:
	var now: Variant = state.combat.get("focus")
	_order({"type": "FocusShield", "value": null if now != null and int(now) == side else side})


## Where pumping once more that way puts the balance, in ship axes, kept within what the tanks allow.
static func pumped(t: Dictionary, across: int, along: int) -> Vector2:
	return Vector2(clampf(t["x"] + across * t["most_x"] / 4.0, -t["most_x"], t["most_x"]), clampf(t["z"] + along * t["most_z"] / 4.0, -t["most_z"], t["most_z"]))


func _pump(across: int, along: int) -> void:
	var to := pumped(state.combat["trim"], across, along)
	_order({"type": "Trim", "value": [to.x, 0.0, to.y]})


## "30 cm forward, 10 cm left", or that it is even.
static func trim_words(t: Dictionary) -> String:
	var said: Array[String] = []
	for way: Array in [[t["z"], "back", "forward"], [t["x"], "right", "left"]]:
		var cm := roundi(absf(way[0]) * 100.0)
		if cm > 0: said.append("%d cm %s" % [cm, way[1] if way[0] > 0.0 else way[2]])
	return "Her weight is moved %s" % " and ".join(said) if not said.is_empty() else "The fuel is spread evenly"


func _show_fuel(s: Dictionary) -> void:
	var t: Dictionary = s.get("trim", {})
	var why := ""
	if not s.get("fine", false): why = "Only the engineer at the fuse panel can pump fuel." if s["role"] != "Pilot" else "Pumping fuel is the engineer's work."
	elif float(s.get("supply", 1.0)) <= 0.0: why = "The pumps have no power."
	_trim.visible = not t.is_empty()
	_trim.text = trim_words(t) if not t.is_empty() else ""
	var full: Array[String] = []
	for i in _pumps.size():
		var at_end := t.is_empty() or pumped(t, PUMPS[i][1], PUMPS[i][2]).is_equal_approx(Vector2(t["x"], t["z"]))
		_pumps[i].disabled = why != "" or at_end
		if at_end and why == "": full.append(str(PUMPS[i][0]).to_lower())
	_level.disabled = why != "" or t.is_empty() or (absf(t["x"]) < 0.001 and absf(t["z"]) < 0.001)
	if why == "" and not full.is_empty(): why = "No more fuel can go %s." % " or ".join(full)
	_trim_why.text = why
	_trim_why.visible = why != ""


## A button for each room with fire or smoke in it, or that is being vented. From the pilot's or the
## engineer's seat any room, from anywhere else the one you are in.
func _show_vents(s: Dictionary) -> void:
	var rooms: Array = s.get("rooms", [])
	while _vents.get_child_count() < rooms.size():
		_vents.add_child(UiKit.button("", _vent.bind(_vents.get_child_count())))
	var any := false
	var barred := false
	for i in _vents.get_child_count():
		var b: Button = _vents.get_child(i)
		b.visible = i < rooms.size() and (rooms[i]["vent"] or rooms[i]["fire"] > 0.01 or rooms[i]["smoke"] > 0.2)
		if not b.visible:
			continue
		any = true
		var r: Dictionary = rooms[i]
		b.disabled = not (s["role"] in ["Pilot", "Engineer"] or r.get("here", false))
		barred = barred or b.disabled
		if r["vent"]: b.text = "Stop venting the %s" % r["name"]
		elif _asked(i): b.text = "%d in the %s. Press again to vent it" % [r["people"], r["name"]]
		else: b.text = "Vent the %s" % r["name"]
	_vents.visible = any
	_vent_why.visible = any
	_vent_why.text = VENTING + (" Do it from the engineer's or the pilot's seat, or from inside the room." if barred else "")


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
	link.ship_order({"type": "Order", "value": o})


func _move(from: Variant, to: Variant) -> void:
	_order({"type": "MoveBlock", "from": from, "to": to})


## "4  Guns  - [][][][] +  4 of 6"
class Row extends HBoxContainer:
	var less: Button
	var more: Button
	var blocks := Blocks.new()
	var key: UiKeyHint
	var _name: Label
	var _count: Label

	func _init(words: String, action: String, controls: UiControls, add: Callable, take: Callable) -> void:
		add_theme_constant_override("separation", 10)
		if controls != null and action != "":
			key = UiKeyHint.make(action, "", controls)
			key.custom_minimum_size.x = UiStyle.px(30)
			add_child(key)
		_name = UiKit.label(words, "Strong")
		_name.custom_minimum_size.x = UiStyle.font(true).get_string_size("Long drive", HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x + 4.0
		add_child(_name)
		less = UiKit.button("−", take)
		more = UiKit.button("+", add)
		less.tooltip_text = "Take a block from %s" % words
		more.tooltip_text = "Give a block to %s" % words
		for b: Button in [less, more]: b.custom_minimum_size.x = UiStyle.px(34)
		add_child(less)
		blocks.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		add_child(blocks)
		add_child(more)
		_count = UiKit.label("", "Body")
		_count.custom_minimum_size.x = UiStyle.font().get_string_size("10 of 10", HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x
		_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		add_child(_count)

	func put(c: Dictionary, may: bool, spare: int) -> void:
		less.disabled = not may or c["blocks"] == 0
		more.disabled = not may or spare == 0 or c["blocks"] >= c["most"]
		if key != null: key.visible = may
		_count.text = "%d of %d" % [int(c["blocks"]), int(c["most"])]
		if blocks.now != [c["blocks"], c["normal"], c["most"]]:
			blocks.now = [c["blocks"], c["normal"], c["most"]]
			blocks.queue_redraw()


class Blocks extends Control:
	var now := [0, 0, 1]

	func _init() -> void:
		custom_minimum_size = Vector2(110, 24)
		size_flags_vertical = Control.SIZE_SHRINK_CENTER

	func _draw() -> void:
		var w := size.x / maxf(now[2], 1.0)
		for i: int in now[2]:
			var r := Rect2(i * w, 5, w - 4, 14)
			draw_rect(r, UiStyle.FILL if i < now[0] else UiStyle.TRACK)
		# A tick where full strength is.
		draw_rect(Rect2(now[1] * w - 3, 0, 2, 24), UiStyle.TEXT)


## One side of the shield: how strong, what it does now, and the two things to do about it.
class SideRow extends VBoxContainer:
	var push: Button
	var feed: Button
	var bar := UiBar.make(60)
	var said: Label

	func _init(words: String, pushed: Callable, fed: Callable) -> void:
		add_theme_constant_override("separation", 6)
		var h := UiKit.hbox(10)
		add_child(h)
		h.add_child(UiKit.label(words, "Strong"))
		said = UiKit.wrapped("")
		said.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		h.add_child(said)
		bar.mark = 1.0 / SIDE_MOST
		add_child(bar)
		var f := HFlowContainer.new()
		f.add_theme_constant_override("h_separation", 8)
		f.add_theme_constant_override("v_separation", 8)
		add_child(f)
		push = UiKit.button("", pushed)
		feed = UiKit.button("", fed)
		f.add_child(push)
		f.add_child(feed)

	func put(v: float, now: String, from: String, may_push: bool, may_feed: bool, is_fed: bool) -> void:
		bar.value = v / SIDE_MOST
		var words := UiWords.percent(v) if v > 0.01 else "Down"
		if now != "": words += ", " + now
		if is_fed: words += ", fed first"
		said.text = words
		said.add_theme_color_override("font_color", UiStyle.danger() if v <= 0.01 else (UiStyle.attention() if v < 0.35 else UiStyle.TEXT))
		push.visible = from != ""
		push.text = "Push 25% here from the " + from
		push.disabled = not may_push
		feed.text = "Stop feeding it" if is_fed else "Feed it first"
		feed.disabled = not may_feed


## The ship from its left side, nose to the left, with each part's name and heat on a line to where it is.
class Cutaway extends Control:
	const ROOM := Color(0.72, 0.72, 0.72) ## so that words and marks stand out on white walls
	const HULL := Color(0.55, 0.55, 0.55) ## her skin is darker than her rooms, which are what this is about
	var s := {}
	var said: Array[Rect2] = [] ## where the rooms' words were drawn
	var marks: Array[Vector2] = [] ## and the parts' marks
	var names: Array = [] ## the callouts, as `UiCallouts` laid them
	var side := ShipSide.new()

	func _init() -> void:
		add_child(side)
		side.drawn.connect(queue_redraw)
		custom_minimum_size = Vector2(500, 170)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func show_ship(now: Dictionary, model: String) -> void:
		s = now
		side.show_ship(model)
		queue_redraw()

	## [words, tone] of one part: its heat always, and its health once it is not whole.
	static func part_words(p: Dictionary, bay: Dictionary) -> Array:
		var v: float = p["state"]
		if bay.get("out", false):
			return ["%s: empty bay" % p["name"], "danger"]
		var said: Array[String] = []
		if v < 0.995: said.append(UiWords.percent(v))
		if bay.has("heat"): said.append(str(bay["heat"]).to_lower())
		if bay.get("open", false): said.append("open")
		var tone := "danger" if v < 0.35 or bay.get("tone") == "danger" else ("attention" if v < 0.8 or bay.get("tone") == "attention" else "")
		return ["%s: %s" % [p["name"], ", ".join(said)] if not said.is_empty() else str(p["name"]), tone]

	## What a room is or is called, near its top. Over a picture it gets a dark plate, or it would be lost in the furniture.
	func _word(box: Rect2, words: String, colour: Color, strong: bool, plate: bool) -> void:
		var at := Vector2(box.get_center().x, box.position.y + UiStyle.px(13))
		if plate:
			var wide := UiStyle.font(strong).get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_SMALL)).x + 10.0
			var tall := UiCallouts.row_height()
			draw_rect(Rect2(at - Vector2(wide, tall) / 2.0, Vector2(wide, tall)), Color(UiStyle.DARK, 0.75))
		said.append(UiHudDraw.text(self, at, words, UiStyle.SIZE_SMALL, colour, 0, strong))

	func _draw() -> void:
		said = []
		marks = []
		names = []
		if s.is_empty():
			return
		var row := UiCallouts.row_height() + 14.0
		var half: Vector3 = s["half"]
		var mid := Vector3.ZERO
		var real := side.box.has_volume()
		if real:
			half = side.box.size / 2.0
			mid = side.box.get_center()
		var k := minf(size.x / (half.z * 2.0), (size.y - row * 2.0) / (half.y * 2.0))
		var put := func(p: Vector3) -> Vector2: return size / 2.0 + Vector2(p.z - mid.z, mid.y - p.y) * k
		var fine := get_viewport().get_screen_transform().get_scale().y if is_inside_tree() else 1.0
		if real:
			side.frame(Vector2i((size * fine).ceil()), size.y / k)
			draw_texture_rect(side.whole, Rect2(Vector2.ZERO, size), false, HULL)
		# Rooms lie one behind another, so all the pictures come first, then the colours, then the words.
		var all := []
		for r: Dictionary in s["rooms"]:
			var h: Vector3 = r["half"]
			var box := Rect2(put.call(r["at"] + Vector3(0, h.y, -h.z)), Vector2(h.z, h.y) * 2.0 * k).grow(-1.5)
			all.append([r, box, ""])
			if real:
				draw_rect(box, UiStyle.SLATE)
				draw_texture_rect_region(side.cut, box, Rect2(box.position * fine, box.size * fine), ROOM)
		for a: Array in all:
			var r: Dictionary = a[0]
			var fill := Color(UiStyle.SLATE, 0.0 if real else 0.85)
			var edge := UiStyle.LINE
			if r["fire"] > 0.01:
				fill = Color(UiStyle.danger(), 0.35 + 0.4 * r["fire"])
				edge = UiStyle.danger()
				a[2] = "Fire"
			elif r["breach"]:
				fill = Color(UiStyle.attention(), 0.35)
				edge = UiStyle.attention()
				a[2] = "Hole"
			elif r["air"] < 0.5:
				fill = Color(UiStyle.attention(), 0.2)
				edge = UiStyle.attention()
				a[2] = "No air"
			elif r["smoke"] > 0.2:
				fill = Color(1, 1, 1, 0.12)
				a[2] = "Smoke"
			draw_rect(a[1], fill)
			draw_rect(a[1], edge, false, 1.5)
		for a: Array in all:
			if a[2] != "":
				_word(a[1], a[2], UiStyle.TEXT, true, real)
		for a: Array in all:
			var box: Rect2 = a[1]
			if a[2] == "" and not s["parts"].any(func(p: Dictionary) -> bool: return box.has_point(put.call(p["at"]))) \
					and UiStyle.font().get_string_size(a[0]["name"], HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_SMALL)).x < box.size.x - 8 and box.size.y > UiStyle.px(24) \
					and not said.any(func(w: Rect2) -> bool: return w.intersects(Rect2(box.position, Vector2(box.size.x, UiStyle.px(24))))): # a room behind another
				_word(box, a[0]["name"], UiStyle.TEXT if real else UiStyle.SECONDARY, false, real)
			for i: int in a[0]["people"]:
				draw_circle(Vector2(box.position.x + 10 + i * 12, box.end.y - 10), 4, UiStyle.best(), true, -1, true)
		var bays := {}
		for b: Dictionary in s.get("bays", []):
			bays[b["name"]] = b
		for p: Dictionary in s["parts"]:
			var at: Vector2 = put.call(p["at"])
			var words := part_words(p, bays.get(p["name"], {}))
			# A mark that would sit on a room's word goes just past the nearer end of it.
			for word: Rect2 in said:
				if word.grow(7).has_point(at):
					at.x = word.position.x - 8 if at.x < word.get_center().x else word.end.x + 8
			marks.append(at)
			names.append({"at": at, "words": words[0], "colour": UiStyle.tone(words[1]), "tone": words[1], "out": bays.get(p["name"], {}).get("out", false)})
		if UiCallouts.lay(names, Rect2(Vector2.ZERO, size)):
			UiCallouts.draw(self, names)
		for n: Dictionary in names:
			UiHudDraw.diamond(self, n["at"], 6, UiStyle.tone(n["tone"]) if n["tone"] != "" else UiStyle.good(), n["tone"] != "" and not n["out"])

## Your gear: you in the middle with everything you have on, your belt and backpack beside you, and whatever is in reach:
## your locker, what you put down, and what others left. Drag a thing to where it should go, or press it to choose.
## Nothing moves here by itself. Each move is asked of the server, and the screen shows what it says is so.
class_name KitScreen
extends UiScreen

const NO := {
	"NoSpace": "It does not fit",
	"Busy": "Not in the middle of a fight, or while your hands are busy",
	"NotAllowed": "That cannot be done here",
	"Gone": "It is not there any more",
	"Invalid": "It cannot go there",
	"TooFar": "It is out of reach",
}
## Seconds between looks at what is in reach.
const LOOK_EVERY := 1.0
const AMOUNTS := ["all", "half", "one"]

var stage: KitStage
var pictures: GearPictures
var chosen := {} ## the thing whose choices are shown
var _left: VBoxContainer
var _right: VBoxContainer
var _list: ScrollContainer
var _weight: Label
var _weight_bar: UiBar
var _name: Label
var _about: Label
var _ways: HFlowContainer
var _boxes := {} ## nook as text: KitBox
var _in_clothes: Variant = null ## the outfit the person in the picture has on
var _shown := 0 ## what the lists were made from
var _wait := 0.0
var _amount := "all"
var _was := {"use": true, "put_down": true, "kit": true} ## keys held when the screen came up do not count
var _at := "" ## the tile to go back to, and its place among the others
var _nth := 0
var _mouse := Vector2.ZERO
var _pulled := 0.0 ## of a pixel


func build() -> void:
	cover = 0.88
	pictures = GearPictures.new()
	add_child(pictures)
	var v := UiKit.vbox(12)
	body.add_child(v)
	var top := UiKit.hbox(20)
	v.add_child(top)
	top.add_child(UiKit.label("Your gear", "Title"))
	top.add_child(UiKit.space())
	_weight = UiKit.label("", "Body")
	top.add_child(_weight)
	_weight_bar = UiBar.make(150, true)
	top.add_child(_weight_bar)
	var columns := UiKit.hbox(26)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	_left = UiKit.vbox(8)
	var left := UiKit.scroll(_padded(_left))
	left.size_flags_stretch_ratio = 1.1
	columns.add_child(left)
	stage = KitStage.new()
	stage.size_flags_stretch_ratio = 0.9
	stage.set_drag_forwarding(Callable(), func(_p: Vector2, d: Variant) -> bool: return d is Dictionary and d.has("thing") and may_drop(d["thing"], "Worn", {}),
		func(_p: Vector2, d: Variant) -> void: drop(d["thing"], "Worn", {}))
	columns.add_child(stage)
	_right = UiKit.vbox(18)
	_list = UiKit.scroll(_padded(_right))
	_list.size_flags_stretch_ratio = 2.0
	columns.add_child(_list)
	v.add_child(UiKit.line())
	var foot := UiKit.hbox(30)
	foot.custom_minimum_size.y = UiStyle.px(66) + 36 # two rows of choices, so that nothing above moves
	v.add_child(foot)
	var words := UiKit.vbox(2)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foot.add_child(words)
	_name = UiKit.label("", "Row")
	_name.clip_text = true
	_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	words.add_child(_name)
	_about = UiKit.wrapped("")
	words.add_child(_about)
	_ways = HFlowContainer.new()
	_ways.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_ways.size_flags_stretch_ratio = 1.5
	_ways.alignment = FlowContainer.ALIGNMENT_END
	_ways.add_theme_constant_override("h_separation", 8)
	_ways.add_theme_constant_override("v_separation", 8)
	foot.add_child(_ways)
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"], ["Drag", "", "Move it, or turn yourself"], ["", "Right stick", "Turn yourself"]])
	if controls == null or controls.device != "stick": # there the same button also chooses
		hint("use", "First choice")
		hint("put_down", "Put it down")
	state.changed.connect(_on_changed)
	refresh()


static func _padded(c: Control) -> MarginContainer:
	var m := MarginContainer.new()
	m.add_theme_constant_override("margin_right", 14)
	m.add_child(c)
	return m


## Asked for as the screen opens, and again after the connection was lost.
func first_ask() -> void:
	_wait = LOOK_EVERY
	link.request({"type": "Fight", "value": {"type": "Rummage"}}, NO)


func _process(dt: float) -> void:
	if state.connected and not state.retrying:
		if state.context != "foot" or state.fight.get("down", false):
			close()
			return
		_wait -= dt
		if _wait <= 0.0:
			first_ask()
	if get_viewport().gui_is_dragging():
		_pull(dt)
	elif _clothes() != _in_clothes: # a helmet went on or off, or other clothes
		refresh()
	if controls == null:
		return
	for id: String in _was:
		var on := controls.held(id) > 0.5
		if on and not _was[id]:
			_key(id)
		_was[id] = on


func _input(e: InputEvent) -> void:
	if e is InputEventMouse:
		_mouse = e.position


## A thing held at the top or bottom edge of the list moves the list, to reach what is out of sight.
func _pull(dt: float) -> void:
	var r := _list.get_global_rect()
	var m := _mouse
	if m.x < r.position.x or m.x > r.end.x:
		return
	var way := clampf((m.y - (r.end.y - 50.0)) / 50.0, 0.0, 1.0) - clampf((r.position.y + 50.0 - m.y) / 50.0, 0.0, 1.0)
	_pulled += way * 700.0 * dt
	_list.scroll_vertical += int(_pulled)
	_pulled -= int(_pulled)


func _key(id: String) -> void:
	if id == "kit":
		close()
		return
	if chosen.is_empty() or controls.device == "stick":
		return
	var all := KitThings.ways(chosen, _here(), _many()).filter(func(w: Dictionary) -> bool: return w["why"] == "" and (id == "use" or w["to"] == "Ground"))
	if not all.is_empty():
		_move(all[0])
	elif id == "put_down":
		state.notice.emit("It lies on the ground already", "")


func _kit() -> Dictionary:
	var k: Variant = state.fight.get("kit")
	return k if k is Dictionary else {}


func _near() -> Array:
	return state.fight.get("near", [])


func _here() -> Dictionary:
	return {"kit": _kit(), "locker": _near().any(func(p: Dictionary) -> bool: return p["who"] == null)}


func _on_changed(part: String) -> void:
	if part == "fight" and not get_viewport().gui_is_dragging():
		refresh()


func _notification(what: int) -> void:
	if what == NOTIFICATION_DRAG_BEGIN and _right != null:
		var d: Variant = get_viewport().gui_get_drag_data()
		for b: KitBox in _boxes.values():
			b.light(d is Dictionary and d.has("thing") and may_drop(d["thing"], b.nook, {}))
	elif what == NOTIFICATION_DRAG_END and _right != null:
		for b: KitBox in _boxes.values():
			b.light(false)
		refresh.call_deferred()


## The everyday clothes that others see you in now, or null when it is the suit or armour. The same rule as `Entities.in_clothes`.
func _clothes() -> Variant:
	if not state.outfit.get("on", false) or state.person.get("helmet", false):
		return null
	var pieces: Array = _kit().get("worn", []).map(func(p: Dictionary) -> String: return p["id"])
	return null if PersonClothes.covered_by(pieces) else state.outfit


## Makes the lists again if anything in them is different.
func refresh() -> void:
	if _right == null or not is_inside_tree():
		return
	var now := hash([_kit(), _near(), state.fight.get("person"), _clothes(), GearStage.own_look, UiSettings.shared().get_value("text_scale")])
	if now == _shown:
		return
	_shown = now
	var focus := get_viewport().gui_get_focus_owner()
	var had := focus != null and is_ancestor_of(focus)
	var in_ways := had and _ways.is_ancestor_of(focus)
	pictures.forget_wishes()
	_fill_left()
	_fill_right()
	_totals()
	var person: String = state.fight.get("person", "body_m")
	var paint: Dictionary = _kit().get("paint", {"colours": [null, null, null], "number": null})
	stage.show_person(person if person != "" else "body_m", _kit().get("worn", []), GearLook.paint_from(paint), GearLook.number_from(paint))
	_in_clothes = _clothes()
	stage.show_outfit(person if person != "" else "body_m", _in_clothes)
	stage.show_guns(_slung())
	var tile := _find(_at)
	if tile == null or tile.thing.is_empty() or tile.get_meta("key") != _at:
		in_ways = false # a hurried second press must not fall on another thing
	if tile != null:
		_choose(tile)
	elif not chosen.is_empty():
		_choose(null)
	if in_ways:
		_first_way()
	elif had:
		first_focus.call_deferred()


func first_focus() -> void:
	if not is_inside_tree():
		return
	var t := _find(_at)
	if t == null:
		var all := _tiles()
		t = all[0] if not all.is_empty() else null
	if t != null:
		t.grab_focus()


func _slung() -> Array:
	var out := []
	var guns: Array = _kit().get("guns", [])
	for i in guns.size():
		out.append([guns[i]["id"], guns[i].get("parts", [])])
	return out


func _tiles() -> Array:
	return find_children("*", "KitTile", true, false).filter(func(t: Node) -> bool: return not t.is_queued_for_deletion())


## The tile with this key, or after a thing went away, the one that has come into its place.
func _find(key: String) -> KitTile:
	if key == "":
		return null
	var all := _tiles()
	for t: KitTile in all:
		if t.get_meta("key") == key:
			return t
	return all[mini(_nth, all.size() - 1)] if not all.is_empty() else null


func _tile(t: Dictionary, size_name := "normal", empty := "") -> KitTile:
	var b := KitTile.make(t, size_name, empty)
	b.drops = self
	b.nook = "Worn"
	if t:
		pictures.want(t, b.show_picture)
	b.focus_entered.connect(func() -> void: _choose(b))
	b.mouse_entered.connect(func() -> void:
		if not get_viewport().gui_is_dragging(): _describe(b.thing, b.place))
	b.mouse_exited.connect(func() -> void: _describe(chosen))
	b.pressed.connect(func() -> void:
		_choose(b)
		_first_way())
	b.twice.connect(func() -> void:
		_choose(b)
		_key("use"))
	return b


func _fill_left() -> void:
	UiKit.clear(_left)
	var kit := _kit()
	var worn := KitThings.worn(kit)
	var guns := KitThings.guns(kit)
	_left.add_child(UiKit.label("Guns", "Heading"))
	var list := UiKit.vbox(6)
	_left.add_child(list)
	for i in KitThings.MOST_GUNS:
		if i < guns.size():
			var t := _tile(guns[i], "wide")
			list.add_child(t)
			var key := UiKeyHint.make("gun_%d" % (i + 1), "In hand" if _in_hand() == i else "", controls)
			key.position = Vector2(12, 5)
			t.add_child(key)
		else:
			list.add_child(_tile({}, "wide", "Room for a gun" if i < 2 else "Room for a pistol"))
	_left.add_child(UiKit.label("Worn", "Heading"))
	var grid := HFlowContainer.new()
	grid.add_theme_constant_override("h_separation", 6)
	grid.add_theme_constant_override("v_separation", 6)
	_left.add_child(grid)
	for slot: String in KitThings.SLOTS:
		grid.add_child(_tile(worn.get(slot, {}), "slot", KitThings.SLOT_WORDS[slot]))
	grid.add_child(_tile(worn.get("blade", {}), "slot", "Blade"))


func _fill_right() -> void:
	UiKit.clear(_right)
	_boxes.clear()
	var kit := _kit()
	var belt := _box("Belt", "Belt", KitThings.belt(kit), "No magazines. Those on the belt are quick to load", "small")
	belt.say("%d of %d magazines" % [kit.get("belt", []).size(), kit.get("loops", 0)])
	var bag := _box("Backpack" if KitThings.worn(kit).has("pack") else "Pockets", "Bag", KitThings.bag(kit), "Empty")
	var used: float = kit.get("litres", 0.0)
	var room: float = kit.get("room", 0.0)
	bag.say("%s of %s litres" % [KitThings.litres(used), KitThings.litres(room)], used / maxf(room, 0.1), "attention" if used > room + 0.01 else "")
	if KitThings.can_repack(kit):
		var fill := UiKit.button("Fill magazines from each other", func() -> void: _ask({"type": "Repack"}), "RowButton")
		fill.set_meta("key", "repack")
		_right.add_child(fill)
	var ground := false
	for p: Dictionary in _near():
		if p["who"] == null:
			_box("Your locker", "Locker", KitThings.inside(p["inside"], "Locker", "locker:"), "Empty. What you put here can be had from any of your lockers")
			continue
		var mine: bool = p["name"] == state.fight.get("name", "")
		ground = ground or mine
		var from := {"type": "Pile", "value": p["who"]}
		var box := _box("On the ground" if mine else "What %s left" % p["name"], "Ground", KitThings.inside(p["inside"], from, "pile%d:" % p["who"]), "Empty")
		var take := UiKit.button("Take all that fits", func() -> void: _ask({"type": "Search", "who": p["who"]}), "RowButton")
		take.set_meta("key", "all:%d" % p["who"])
		box.get_child(0).add_child(take)
	if not ground:
		_box("On the ground", "Ground", [], "Nothing of yours. Drop things here to put them down")


func _box(name: String, to: Variant, things: Array, empty: String, size_name := "normal") -> KitBox:
	var b := KitBox.make(name, to, self, empty)
	_boxes["%s %d" % [to, _boxes.size()]] = b
	_right.add_child(b)
	for t: Dictionary in things:
		b.put(_tile(t, size_name))
	return b


func _in_hand() -> int:
	var i: Variant = _kit().get("in_hand")
	return int(i) if i != null else -1


func _totals() -> void:
	var kg: float = _kit().get("weight_kg", 0.0)
	var limit: float = _kit().get("limit_kg", 0.0)
	var over := kg > limit and limit > 0.0
	_weight.text = "You carry %.1f of %.0f kg%s" % [kg, limit, ". Too much: it slows you down" if over else ""]
	_weight.add_theme_color_override("font_color", UiStyle.attention() if over else UiStyle.TITLE)
	_weight_bar.value = kg / maxf(limit, 1.0)


# One thing


## Shows what can be done with the thing on this tile.
func _choose(tile: KitTile) -> void:
	var t: Dictionary = tile.thing if tile != null else {}
	if tile != null:
		_nth = _tiles().find(tile)
		_at = tile.get_meta("key")
	if chosen.get("key", "") != t.get("key", "-"):
		_amount = "all"
	chosen = t
	_describe(t, tile.place if tile != null else "")
	UiKit.clear(_ways)
	if t.is_empty():
		return
	if t["gun"] >= 0:
		var out: bool = _in_hand() == t["gun"]
		_way("Put it away" if out else "Take it in hand", "draw", "", func() -> void: _ask({"type": "Draw", "gun": null if out else t["gun"]}))
	for w: Dictionary in KitThings.ways(t, _here(), _many()):
		_way(w["label"], "to:%s:%s" % [w["to"], w["onto"]], w["why"], _move.bind(w))
	if t["gun"] >= 0:
		for part: String in t["parts"]:
			_way("Take off the %s" % str(GearBook.part(part).get("name", part)).to_lower(), "off:" + part, "", func() -> void:
				_ask({"type": "Move", "what": {"type": "Fitted", "value": {"gun": t["gun"], "part": part}}, "from": "Worn", "to": "Bag", "count": 1, "onto": null}))
	if t["n"] > 1:
		_way({"all": "All %s" % UiWords.number(t["n"]), "half": "Half, %s" % UiWords.number(t["n"] / 2), "one": "Only one"}[_amount], "amount", "", func() -> void:
			_amount = AMOUNTS[(AMOUNTS.find(_amount) + 1) % AMOUNTS.size()]
			_choose(_find(_at))
			_first_way("amount"))


func _way(label: String, key: String, why: String, pressed: Callable) -> void:
	var b := UiKit.button(label, pressed)
	b.set_meta("key", key)
	b.disabled = why != ""
	b.tooltip_text = why
	_ways.add_child(b)


func _many() -> int:
	var n: int = chosen.get("n", 1)
	return maxi(1, {"all": n, "half": n / 2, "one": 1}[_amount])


func _describe(t: Dictionary, place := "") -> void:
	if t.is_empty():
		_name.text = place
		_about.text = "Nothing here" if place != "" else ("Press a thing to choose what to do with it" if not _tiles().is_empty() else "")
		return
	_name.text = t["name"] if t["kind"] != "magazine" else "Magazine, %s" % t["name"]
	var said: Array[String] = []
	if t["about"] != "":
		said.append(t["about"])
	var each: String = " each" if t["n"] > 1 else ""
	said.append("%s, %s litres%s" % [weight(t["kg"]), KitThings.litres(t["litres"]) if t["litres"] >= 0.1 else "%.2f" % t["litres"], each])
	if t["left"] >= 0.0 and t["left"] < 0.995:
		said.append("%s left" % UiWords.percent(t["left"]))
	var why: Array = KitThings.ways(t, _here(), t["n"]).map(func(w: Dictionary) -> String: return w["why"]).filter(func(s: String) -> bool: return s != "")
	if not why.is_empty():
		said.append(why[0].trim_suffix("."))
	_about.text = ". ".join(said)


static func weight(kg: float) -> String:
	return "%.1f kg" % kg if kg >= 0.95 else "%.0f g" % (kg * 1000.0)


## The list may have been made again since this was asked for, and the button be gone.
func _focus(id: int) -> void:
	var b := instance_from_id(id) as Control
	if b != null and b.is_inside_tree():
		b.grab_focus()


func _first_way(key := "") -> void:
	for b: Button in _ways.get_children():
		if not b.disabled and (key == "" or b.get_meta("key") == key):
			_focus.call_deferred(b.get_instance_id())
			return


## From the choices back to the thing, and from there out of the screen.
func back() -> bool:
	var focus := get_viewport().gui_get_focus_owner()
	if focus == null or not _ways.is_ancestor_of(focus):
		return false
	first_focus()
	return true


# Moving it


func _move(w: Dictionary) -> void:
	_ask(w["action"])
	first_focus.call_deferred()


func _ask(action: Dictionary) -> void:
	link.request({"type": "Fight", "value": action}, NO)


## The way to put this there, for a thing that is let go over a place or over another thing.
func _way_to(t: Dictionary, nook: Variant, on: Dictionary) -> Dictionary:
	var all := KitThings.ways(t, _here(), t["n"] if t["key"] != chosen.get("key") else _many()).filter(func(w: Dictionary) -> bool: return w["to"] == nook)
	if on.get("gun", -1) >= 0:
		for w: Dictionary in all:
			if w["onto"] == on["gun"]:
				return w
	for w: Dictionary in all:
		if w["why"] == "":
			return w
	return all[0] if not all.is_empty() else {}


func may_drop(t: Dictionary, nook: Variant, on: Dictionary) -> bool:
	return _way_to(t, nook, on).get("why", "no") == ""


func drop(t: Dictionary, nook: Variant, on: Dictionary) -> void:
	var w := _way_to(t, nook, on)
	if not w.is_empty():
		_ask(w["action"])

## Everyday clothes: the kinds down the left, the pieces of one kind beside them, and the person wearing what was
## picked. At an outfitter (`at_shop`) everything it sells can be tried on. At home there is only what you own.
## Nothing is bought or changed until the button at the bottom. Clothes are for the eye only.
class_name UiClothesScreen
extends UiScreen

signal suits(there: Dictionary)

## The kinds, the words for them, how near the camera goes and how far the person is turned.
const KINDS := {"shirt": ["Shirts", 0.62, 0.3], "outerwear": ["Coats and jackets", 0.3, 0.3], "legwear": ["Trousers", 0.0, 0.3], "footwear": ["Shoes and boots", 0.0, 0.6],
	"headgear": ["Hats", 1.0, 0.4], "eyewear": ["Glasses", 1.0, 0.3], "gloves": ["Gloves", 0.35, 0.3], "belt": ["Belts", 0.5, 0.0], "patch": ["Patches", 0.72, -1.3]}
const NO_ANSWER := "No answer yet. Try again."
const WAIT_S := 8.0

var at_shop := false
var kind := "shirt"
var picked := "" ## the piece whose colours and price are on the right
var worn := {} ## what is being tried: {kind: {"id", "colour"}}
var stage: LookStage
var note: Label
var do_button: Button ## wears it, and buys what is not yours yet
var suit_button: Button

var _tabs := {}
var _rows: VBoxContainer
var _detail: VBoxContainer
var _money: Label
var _title: Label
var _style: Label
var _sends := -1 ## the number the reply will carry, or -1 while nothing is on its way
var _waited := 0.0
var _to_buy: Array[String] = []
var _then := {} ## the outfit to put on once all is bought
var _asked := false ## for the list of this shop


func first_ask() -> void:
	if at_shop and not state.counter.is_empty():
		_asked = true
		link.request({"type": "Clothes", "value": {"type": "Browse"}.merged(state.counter)})


func build() -> void:
	cover = 0.95
	worn = _whole(state.outfit.get("worn", {}))
	var v := UiKit.vbox(10)
	body.add_child(v)
	var top := UiKit.hbox(24)
	v.add_child(top)
	_title = UiKit.label("", "Title")
	top.add_child(_title)
	_style = UiKit.label("")
	_style.size_flags_vertical = Control.SIZE_SHRINK_END
	top.add_child(_style)
	_money = UiKit.label("")
	_money.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_money.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_money.size_flags_vertical = Control.SIZE_SHRINK_END
	top.add_child(_money)
	note = UiKit.wrapped("", "Strong")
	note.visible = false
	v.add_child(note)

	var columns := UiKit.hbox(24)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	var tabs := UiKit.vbox(0)
	var side := UiKit.scroll(tabs)
	side.size_flags_stretch_ratio = 0.7
	columns.add_child(side)
	var group := ButtonGroup.new()
	for k: String in KINDS:
		var b := UiKit.button(KINDS[k][0], open_kind.bind(k), "RowButton")
		b.toggle_mode = true
		b.button_group = group
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		tabs.add_child(b)
		_tabs[k] = b
	if at_shop and not state.fight.is_empty():
		tabs.add_child(UiKit.button("Suits and armour", func() -> void: suits.emit(state.counter), "RowButton"))
	_rows = UiKit.vbox(0)
	columns.add_child(UiKit.scroll(_rows))
	var middle := UiKit.vbox(8)
	middle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	middle.size_flags_stretch_ratio = 1.3
	columns.add_child(middle)
	stage = LookStage.new()
	stage.suited = true
	middle.add_child(stage)
	var under := HFlowContainer.new()
	under.alignment = FlowContainer.ALIGNMENT_CENTER
	under.add_theme_constant_override("h_separation", 6)
	middle.add_child(under)
	under.add_child(UiKit.button("‹ Turn", func() -> void: stage.turn(-PI / 8.0)))
	under.add_child(UiKit.button("Turn ›", func() -> void: stage.turn(PI / 8.0)))
	under.add_child(UiKit.button("Closer or further", func() -> void: stage.near = 0.0 if stage.near > 0.5 else 1.0))
	var right := UiKit.vbox(12)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	columns.add_child(right)
	_detail = UiKit.vbox(8)
	right.add_child(UiKit.scroll(_detail))
	do_button = UiKit.button("", wear_it)
	do_button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right.add_child(do_button)
	suit_button = UiKit.button("Wear your suit instead", wear_suit)
	suit_button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right.add_child(suit_button)

	link.replied.connect(_on_reply)
	state.changed.connect(_on_changed)
	show_hints([["Enter", "A", "Put on or take off"], ["Page Up / Down", "LB / RB", "Other kinds"], ["Esc", "B", "Back"]])
	stage.show_look(UiLookScreen.tidy(state.look))
	open_kind("shirt")


func first_focus() -> void:
	if is_inside_tree():
		(_row_of(picked) if _row_of(picked) != null else _tabs[kind]).grab_focus()


func open_kind(k: String) -> void:
	kind = k
	_tabs[k].button_pressed = true
	picked = worn.get(k, {}).get("id", "")
	stage.near = KINDS[k][1]
	stage.turn(KINDS[k][2] - stage._yaw)
	refresh()


# --- What there is ---

func _shop() -> Dictionary:
	if at_shop:
		var sold: Array = state.wardrobe.get("rows", [])
		for s: Dictionary in PersonClothes.data().get("shops", []):
			if not sold.is_empty() and sold.all(func(r: Dictionary) -> bool: return s["place"] in PersonClothes.item(r["id"]).get("shops", [])):
				return s
	return {}


func owns(id: String) -> bool:
	return id in PersonClothes.data().get("free", []) or id in state.wardrobe.get("owned", [])


func price(id: String) -> int:
	for r: Dictionary in state.wardrobe.get("rows", []):
		if r["id"] == id:
			return int(r["price"])
	return 0


## Pieces of this kind that can be tried: what the shop sells, and what is yours already.
func listed(k: String) -> Array:
	var sold: Array = state.wardrobe.get("rows", []).map(func(r: Dictionary) -> String: return r["id"]) if at_shop else []
	return PersonClothes.data().get("items", []).filter(func(i: Dictionary) -> bool: return i["kind"] == k and (owns(i["id"]) or i["id"] in sold))


## With a shirt, trousers and boots, which everybody has on at least. Numbers as the server wants them.
static func _whole(from: Dictionary) -> Dictionary:
	var out := {}
	for k: String in PersonClothes.LEAST:
		out[k] = {"id": PersonClothes.LEAST[k], "colour": 0}
	for k: String in from:
		out[k] = {"id": from[k]["id"], "colour": int(from[k]["colour"])}
	return out


func unpaid() -> Array[String]:
	var out: Array[String] = []
	for k: String in worn:
		if not owns(worn[k]["id"]):
			out.append(worn[k]["id"])
	return out


func cost() -> int:
	return unpaid().reduce(func(sum: int, id: String) -> int: return sum + price(id), 0)


# --- Trying on ---

## Puts a piece on, or takes it off when it was on. A shirt, trousers and shoes only give way to others.
func pick(id: String) -> void:
	_say("")
	picked = id
	if worn.get(kind, {}).get("id", "") != id:
		worn[kind] = {"id": id, "colour": 0}
	elif not PersonClothes.LEAST.has(kind):
		worn.erase(kind)
	refresh()


func dye(index: int) -> void:
	_say("")
	worn[kind] = {"id": picked, "colour": index}
	refresh()


func refresh() -> void:
	var held := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var key: String = held.get_meta("key", "") if held != null and is_ancestor_of(held) else ""
	_money.text = "You have %s credits" % UiWords.number(float(state.money)) if state.money != null else ""
	var shop := _shop()
	_title.text = shop.get("name", "Outfitter") if at_shop else "Your clothes"
	_style.text = shop.get("style", "")
	UiKit.clear(_rows)
	UiKit.clear(_detail)
	var all := listed(kind)
	for i: Dictionary in all:
		_row(i)
	if all.is_empty():
		_rows.add_child(UiKit.wrapped("Asking the shop." if at_shop and _asked and state.wardrobe.get("rows", []).is_empty() else "You have none yet.", "Quiet"))
	if not at_shop:
		_rows.add_child(UiKit.wrapped("There are outfitters at Corrin Ring and in Vantry.", "Quiet"))
	_about(all)
	var owed := unpaid()
	var busy := _sends >= 0
	do_button.text = "Wear these clothes" if owed.is_empty() else "Buy and wear, %s credits" % UiWords.number(cost())
	var short: bool = not owed.is_empty() and state.money != null and cost() > int(state.money)
	do_button.disabled = busy or short
	if short:
		_detail.add_child(UiKit.wrapped("You do not have enough credits for all of this.", "Strong"))
	suit_button.visible = state.outfit.get("on", false)
	suit_button.disabled = busy
	stage.wear_outfit({"on": true, "worn": worn})
	if key != "":
		for c: Control in _rows.get_children() + _detail.find_children("*", "Button", true, false):
			if c.get_meta("key", "") == key:
				c.grab_focus()
				return
		first_focus()


func _row(i: Dictionary) -> void:
	var on: bool = worn.get(kind, {}).get("id", "") == i["id"]
	var h := UiKit.hbox(12)
	var words := UiKit.vbox(2)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.wrapped(i["name"], "Row"))
	words.add_child(UiKit.wrapped(("Yours" if owns(i["id"]) else "%s credits" % UiWords.number(price(i["id"]))) + (", on" if on else ""), "Quiet"))
	h.add_child(words)
	var b := UiFillButton.make(h, pick.bind(i["id"]), "piece:" + i["id"])
	b.toggle_mode = true
	b.button_pressed = on
	_rows.add_child(b)


func _row_of(id: String) -> Control:
	for c in _rows.get_children():
		if c.get_meta("key", "") == "piece:" + id and not c.is_queued_for_deletion():
			return c
	return null


func _about(all: Array) -> void:
	var at := all.filter(func(i: Dictionary) -> bool: return i["id"] == picked)
	if at.is_empty():
		_detail.add_child(UiKit.wrapped("Pick something to try it on.", "Quiet"))
	else:
		var i: Dictionary = at[0]
		_detail.add_child(UiKit.wrapped(i["name"], "Heading"))
		_detail.add_child(UiKit.wrapped(i["line"]))
		var flow := HFlowContainer.new()
		flow.add_theme_constant_override("h_separation", 6)
		flow.add_theme_constant_override("v_separation", 6)
		_detail.add_child(flow)
		var now: int = worn[kind]["colour"] if worn.get(kind, {}).get("id", "") == picked else -1
		for c in i["colours"].size():
			var rgb := Color(i["colours"][c][1] as String)
			var s := PaintSwatch.make(i["colours"][c][0], [rgb.r8, rgb.g8, rgb.b8], c == now)
			s.set_meta("key", "dye:%d" % c)
			s.pressed.connect(dye.bind(c))
			flow.add_child(s)
		_detail.add_child(UiKit.wrapped(i["colours"][now][0] if now >= 0 else "Not on", "Quiet"))
		if not owns(picked):
			_detail.add_child(UiKit.wrapped("Every colour is yours once you buy it.", "Quiet"))
		for words: String in hidden():
			_detail.add_child(UiKit.wrapped(words, "Quiet"))
	_detail.add_child(UiKit.wrapped("Clothes show while your helmet is off. Light armour fits beneath them, and anything heavier hides them.", "Quiet"))


## Why the piece that was picked cannot be seen just now.
func hidden() -> Array[String]:
	var over: String = worn.get("outerwear", {}).get("id", "")
	if kind == "belt" and over in ["bomber", "long_coat"]:
		return ["Your jacket covers the belt."]
	if picked == "dust_goggles" and worn.has("headgear"):
		return ["Your hat is where the goggles go, so they stay in your pocket."]
	return []


# --- Buying and wearing ---

func wear_it() -> void:
	if _sends >= 0:
		return
	_to_buy = unpaid()
	_then = {"on": true, "worn": worn.duplicate(true)}
	_next()


func wear_suit() -> void:
	if _sends >= 0:
		return
	_to_buy = []
	_then = {"on": false, "worn": _whole(state.outfit.get("worn", {}))}
	_next()


## One thing at a time: each piece is paid for, and then all of it is put on.
func _next() -> void:
	var ask := {"type": "Wear", "outfit": _then}
	if not _to_buy.is_empty():
		ask = {"type": "Buy", "id": _to_buy[0]}.merged(state.counter)
	_waited = 0.0
	_sends = link.request({"type": "Clothes", "value": ask})
	if _sends < 0:
		_say("There is no connection to a game just now.", "attention")
	refresh()


func _on_reply(seq: int, refusal: String) -> void:
	if _sends < 0 or seq != _sends:
		return
	_sends = -1
	if refusal != "":
		_say({"TooFar": "Come back to the counter to buy.", "Busy": "That was a lot in one minute. Wait a moment, then try again."}.get(refusal, UiWords.refusal(refusal)), "attention")
		refresh()
	elif not _to_buy.is_empty():
		var id: String = _to_buy.pop_front()
		if not owns(id): # the news of it may be a moment behind the yes
			state.take({"wardrobe": state.wardrobe.merged({"owned": state.wardrobe.get("owned", []) + [id]}, true)})
		_next()
	else:
		state.take({"outfit": _then})
		_say("You are in your suit." if not _then["on"] else "You are wearing them.", "good")
		refresh()


func _on_changed(part: String) -> void:
	if part in ["wardrobe", "money", "outfit"]:
		refresh()


func _process(dt: float) -> void:
	if _sends >= 0:
		_waited += dt
		if _waited > WAIT_S:
			_sends = -1
			_say(NO_ANSWER, "attention")
			refresh()


func _input(event: InputEvent) -> void:
	var step := 0
	if event.is_action_pressed("ui_page_down"): step = 1
	elif event.is_action_pressed("ui_page_up"): step = -1
	elif event is InputEventJoypadButton and event.pressed:
		step = {JOY_BUTTON_RIGHT_SHOULDER: 1, JOY_BUTTON_LEFT_SHOULDER: -1}.get(event.button_index, 0)
	if step != 0:
		var all := KINDS.keys()
		open_kind(all[posmod(all.find(kind) + step, all.size())])
		_tabs[kind].grab_focus()
		get_viewport().set_input_as_handled()


func _say(text: String, tone := "") -> void:
	note.text = text
	note.visible = text != ""
	note.add_theme_color_override("font_color", UiStyle.tone(tone))

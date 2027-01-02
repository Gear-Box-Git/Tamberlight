## Parts and guns at a dock. The ship with a name on every slot, how she will fly beside her, and a column for each slot
## along the bottom. Choosing a slot opens what the dock sells for it, and the numbers show before and after for the row in
## focus. The prices and the numbers come from `Game.refit_offers` and `Game.refit_flies`, which use the server's rules;
## the server decides, and takes the money.
class_name FittingScreen
extends UiScreen

const LOOSE := "loose"
const WAIT_MS := 8000
## What each part is for, in the fewest words.
const DOES := {"Reactor": "Feeds everything", "Cooler": "Keeps her cool", "Shield": "Stops shots", "LongDrive": "Long burns", "AirPlant": "Air to breathe",
	"Scanner": "Finds ships", "Engines": "Push and turning", "Tanks": "Hold the fuel"}
const GRADES := {"A": "their best", "B": "better than most", "C": "the usual", "D": "the cheapest"}
const GUN_KINDS := {"shell": ["Shells", "need rounds, which a dock restocks"], "beam": ["Beams", "need no rounds, but run hot"], "stunner": ["Stunners", "stop a ship without wrecking her"], "blast": ["Blast", ""]}
const REFUSED := {"NotEnoughMoney": "You do not have enough credits.", "NotAllowed": "This is not your ship. Only her owner can buy and sell parts for her.", "NoSpace": "That is too big for this place.",
	"Busy": "Wait until the dock has finished its work on her.", "TooFar": "She has to be at a dock, with you aboard.", "Gone": "That cannot be done any more. Look again."}
## [name, key in what `refit_flies` gives, how to write it, whether more is better]
const LINES := [["Weight", "kg", "t", false], ["Reactor gives", "power", "blocks", true], ["Everyday work asks for", "needs", "whole", false], ["Push", "push", "g", true], ["Turning", "turning", "share", true], ["Armour", "armour", "share", true],
	["Cargo", "cargo", "t", true], ["Shield", "shield", "plain", true], ["Shield charging", "charge", "second", true], ["Cooling", "cooling", "share", true], ["Scanner reach", "scan", "km", true], ["Gun damage", "guns", "second", true]]

var offers := {}
var slot := "" ## key of the slot whose goods are open, LOOSE, or empty for the columns
var group := "" ## the maker, or the kind of gun, whose goods show
var size_on := 0
var picked := "" ## key of the row in focus
var row := {} ## and the row itself

var _title: Label
var _sub: Label
var _stage: FittingStage
var _lines: VBoxContainer
var _words: Label
var _below: Control
var _list: VBoxContainer
var _foot: VBoxContainer
var _off: VBoxContainer ## taking a gun off has a place of its own, so that it stays put as the rows change
var _before := {}
var _seen := 0 ## what the offers were asked for
var _next_look := 0
var _asked := -1 ## number of the request we wait for, and when it was sent
var _asked_at := 0
var _after := "" ## what to say once it is agreed
var _said := ""
var _said_tone := ""
var _not_mine := false
var _by_mouse := false


func build() -> void:
	cover = 0.88
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"], ["Drag", "Right stick", "Turn her"]])
	if not state.changed.is_connected(_on_changed):
		state.changed.connect(_on_changed)
		link.replied.connect(_on_replied)
		UiSettings.shared().changed.connect(_on_setting)
	_look()
	_lay_out()


func _large() -> bool:
	return float(UiSettings.shared().get_value("text_scale")) >= 1.35


func _on_setting(key: String) -> void:
	if key in ["text_scale", "colours"]:
		_lay_out()


func _on_changed(part: String) -> void:
	if part == "money":
		_redraw()


func _process(_dt: float) -> void:
	if Time.get_ticks_msec() >= _next_look:
		_next_look = Time.get_ticks_msec() + 250
		if _look():
			_lay_out()
		elif _busy_dock() != "":
			_fill_foot() # it counts down
	if _asked >= 0 and Time.get_ticks_msec() - _asked_at > WAIT_MS:
		_asked = -1
		_say("No answer yet. You can try again.", "attention")


## Asks again what there is once the ship, the dock or what lies aboard has changed. Whether it had.
func _look() -> bool:
	var c := state.combat
	var of := [link.game == null, c.get("ship"), c.get("docked") == null, _busy_dock() == ""]
	for b: Dictionary in c.get("bays", []): of.append([b["kind"], b["out"], b["part"], roundi(b["health"] * 50.0), b["patched"]])
	for u: Dictionary in c.get("loose", []): of.append([u["id"], u["held"], roundi(u["health"] * 50.0), u["worth"]])
	for g: Dictionary in c.get("guns", []): of.append([g["name"], g["model"], g["most"]])
	if hash(of) == _seen:
		return false
	_seen = hash(of)
	offers = link.game.call("refit_offers") if link.game != null and link.game.has_method("refit_offers") else {}
	_before = _flies({})
	if slot != "" and slot != LOOSE and place().is_empty():
		slot = ""
	return true


func _flies(what: Dictionary) -> Dictionary:
	return link.game.call("refit_flies", what) if link.game != null and link.game.has_method("refit_flies") else {}


## Every slot, the bays first: what the server sends, with a "key", an "is_bay" and a "title".
func places() -> Array:
	var out := []
	for b: Dictionary in offers.get("bays", []):
		out.append(b.merged({"key": "bay:" + b["kind"], "is_bay": true, "title": b["name"]}))
	for i in offers.get("mounts", []).size():
		var m: Dictionary = offers["mounts"][i]
		out.append(m.merged({"key": "mount:%d" % i, "is_bay": false, "title": _sentence(m["name"])}))
	return out


func place() -> Dictionary:
	for p: Dictionary in places():
		if p["key"] == slot: return p
	return {}


# Laying out

func _lay_out() -> void:
	var held := _focus_key()
	UiKit.clear(body)
	_stage = null
	var v := UiKit.vbox(10)
	body.add_child(v)
	_title = UiKit.label("", "Title")
	_sub = UiKit.wrapped("")
	_list = UiKit.vbox(0)
	_foot = UiKit.vbox(8)
	_off = UiKit.vbox(8)
	_lines = UiKit.vbox(4)
	_words = UiKit.wrapped("", "Strong")
	if offers.is_empty():
		_no_dock(v)
	elif slot != "" and _large():
		_open_large(v)
	else:
		_with_ship(v)
	for spare: Control in [_list, _foot, _off, _lines, _words]: # this page has no room for these
		if spare.get_parent() == null:
			spare.visible = false
			v.add_child(spare)
	_redraw(held)


func _no_dock(v: VBoxContainer) -> void:
	v.add_child(_title)
	v.add_child(_sub)
	_below = UiKit.vbox()
	v.add_child(_below)
	var b := UiKit.button("Back", close)
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	b.set_meta("key", "back")
	_below.add_child(b)


func _flying() -> VBoxContainer:
	var p := UiKit.vbox(6)
	p.add_child(UiKit.label("How it will fly", "Heading"))
	p.add_child(_words) # above the numbers, so that it never scrolls away
	p.add_child(_lines)
	return p


func _with_ship(v: VBoxContainer) -> void:
	var top := UiKit.hbox(36)
	top.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(top)
	var left := UiKit.vbox(0)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 2.3 if not _large() else 1.2
	top.add_child(left)
	left.add_child(_title)
	left.add_child(_sub)
	_stage = FittingStage.new()
	_stage.custom_minimum_size.y = 90
	left.add_child(_stage)
	_stage.show_ship(str(link.ships.get(int(state.combat.get("ship", -1)), {}).get("model", str(offers["ship"]).to_snake_case())), offers["half"])
	top.add_child(UiKit.scroll(_flying()))
	if slot == "":
		var s := ScrollContainer.new()
		s.follow_focus = true
		s.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		_below = UiKit.hbox(0)
		_below.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		s.add_child(_below)
		v.add_child(s)
		return
	var h := UiKit.hbox(36)
	h.custom_minimum_size.y = 346
	v.add_child(h)
	_below = UiKit.vbox(6)
	_below.add_child(_list)
	var s := UiKit.scroll(_below)
	s.size_flags_stretch_ratio = 2.3
	h.add_child(s)
	var right := UiKit.vbox(18)
	right.add_child(_foot)
	right.add_child(_off)
	h.add_child(UiKit.scroll(right))


## Large text: the goods on the left and what they do on the right, each in a list that scrolls, and no picture.
func _open_large(v: VBoxContainer) -> void:
	v.add_child(_title)
	v.add_child(_sub)
	var h := UiKit.hbox(36)
	h.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(h)
	_below = UiKit.vbox(6)
	_below.add_child(_list)
	h.add_child(UiKit.scroll(_below))
	var right := UiKit.vbox(14)
	right.add_child(_foot)
	right.add_child(_off)
	right.add_child(_flying())
	h.add_child(UiKit.scroll(right))


func _redraw(held := "") -> void:
	if held == "": held = _focus_key()
	var money := "" if state.money == null else " You have %s credits." % UiWords.number(float(state.money))
	if offers.is_empty():
		_title.text = "Parts and guns"
		_sub.text = "She has to be at a dock before anybody can change her parts." if not state.combat.is_empty() else "You are not aboard a ship."
		_focus.call_deferred(held)
		return
	if slot == "":
		_title.text = "Parts and guns"
		_sub.text = "%s, at the dock.%s" % [offers["ship"], money]
		_fill_columns()
	else:
		for c in _below.get_children():
			if c != _list:
				_below.remove_child(c)
				c.queue_free()
		UiKit.clear(_list)
		if slot == LOOSE:
			_title.text = "Loose parts aboard"
			_sub.text = "The dock buys a part back for less than it cost, if somebody paid for it." + money
			_fill_loose()
		else:
			var p := place()
			_title.text = p["title"]
			_sub.text = "%s%s" % [_now_line(p), money]
			_fill_goods(p)
	if _stage != null:
		var all := places()
		_stage.labels.slots = all.map(func(p: Dictionary) -> Dictionary: return {"name": p["title"], "at": p["at"], "tone": "" if p["now"] != null else "danger"})
		_stage.labels.chosen = all.find_custom(func(p: Dictionary) -> bool: return p["key"] == slot)
	_fill_lines()
	_fill_foot()
	_focus.call_deferred(held)


## What is in a slot now, in a sentence.
static func _now_line(p: Dictionary) -> String:
	if p["now"] == null:
		return "Nothing is fitted here. It takes size %d at most." % int(p["limit"])
	if p["is_bay"]:
		return "%s. Now %s%s." % [DOES[p["kind"]], UiSystemsScreen.part_words(p["now"]), ", %s left of it" % UiWords.percent(p["health"]) if p["health"] < 0.995 else ""]
	return "Now a %s, size %d of %d." % [p["now"]["model"], int(p["now"]["size"]), int(p["limit"])]


# The columns

func _fill_columns() -> void:
	UiKit.clear(_below)
	for p: Dictionary in places():
		_below.add_child(_column(p))
	var loose: Array = state.combat.get("loose", [])
	if not loose.is_empty():
		var v := UiKit.vbox(2)
		v.add_child(UiKit.wrapped("Loose parts", "Small"))
		v.add_child(UiKit.wrapped("%d aboard" % loose.size(), "Strong"))
		v.add_child(UiKit.wrapped("See what the dock pays", "Small"))
		_below.add_child(_card(v, LOOSE))


## Slot, part, what it does, weight, power, price.
func _column(p: Dictionary) -> Control:
	var v := UiKit.vbox(2)
	v.add_child(UiKit.wrapped(p["title"], "Small"))
	var now: Variant = p["now"]
	if now == null:
		v.add_child(_toned(UiKit.wrapped("Empty", "Strong"), "danger"))
		v.add_child(UiKit.wrapped(DOES[p["kind"]] if p["is_bay"] else "Takes a gun", "Small"))
		v.add_child(_pair("Takes size", str(int(p["limit"]))))
		return _card(v, p["key"])
	v.add_child(UiKit.wrapped("%s %s" % [now["by"], now["grade"]] if p["is_bay"] else str(now["model"]), "Strong"))
	v.add_child(UiKit.wrapped(DOES[p["kind"]] if p["is_bay"] else str(GUN_KINDS[now["kind"]][0]), "Small"))
	v.add_child(_pair("Weight", "%s kg" % UiWords.number(now["kg"])))
	if p["is_bay"]:
		v.add_child(_pair("Power", UiWords.percent(p["power"]), "danger" if p["power"] < 0.35 else ("attention" if p["power"] < 0.8 else "")))
	else:
		v.add_child(_pair("Damage", str(roundi(now["each_second"]))))
	v.add_child(_pair("Price", UiWords.number(now["price"]) if now["price"] != null else "Not sold"))
	return _card(v, p["key"])


func _card(inside: Control, key: String) -> Control:
	var b := UiFillButton.make(inside, _open.bind(key), key)
	b.custom_minimum_size.x = 120.0 * lerpf(1.0, float(UiSettings.shared().get_value("text_scale")), 0.8)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.focus_entered.connect(func() -> void:
		if _stage != null and slot == "":
			_stage.labels.chosen = places().find_custom(func(p: Dictionary) -> bool: return p["key"] == key))
	return b


static func _pair(name: String, value: String, tone := "") -> Control:
	var h := UiKit.hbox(4)
	h.add_child(UiKit.label(name, "Small"))
	var l := UiKit.wrapped(value, "Small")
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	l.add_theme_color_override("font_color", UiStyle.tone(tone))
	h.add_child(l)
	return h


static func _toned(l: Label, tone: String) -> Label:
	if tone != "": l.add_theme_color_override("font_color", UiStyle.tone(tone))
	return l


func _open(key: String) -> void:
	var from := slot
	slot = key
	group = ""
	size_on = 0
	picked = ""
	row = {}
	_said = ""
	if key != "" and key != LOOSE:
		var p := place()
		var now: Variant = p["now"]
		size_on = int(now["size"]) if now != null else int(p["limit"])
		group = str(now["maker"] if p["is_bay"] else now["kind"]) if now != null else ("Dray" if p["is_bay"] else "")
	UiKit.clear(body) # so that no key of the old page is taken for one of the new
	_lay_out()
	_focus.call_deferred(from if key == "" else "")


func back() -> bool:
	if slot == "":
		return false
	_open("")
	return true


# What is for sale

## The goods of the size and the maker or kind that show, the best or the dearest first.
func goods(p: Dictionary) -> Array:
	var out: Array = p["rows"].filter(func(r: Dictionary) -> bool: return int(r["size"]) == size_on and r["maker" if p["is_bay"] else "kind"] == group)
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return str(a["grade"]) < str(b["grade"]) if p["is_bay"] else float(a["each_second"]) * float(a["range"]) > float(b["each_second"]) * float(b["range"]))
	return out


func _fill_goods(p: Dictionary) -> void:
	var sizes := {}
	var groups := {}
	for r: Dictionary in p["rows"]:
		if int(r["size"]) > 0: sizes[int(r["size"])] = true
	if not sizes.has(size_on) and not sizes.is_empty(): size_on = sizes.keys().max()
	for r: Dictionary in p["rows"]:
		if int(r["size"]) == size_on: groups[r["maker"] if p["is_bay"] else r["kind"]] = r["by"] if p["is_bay"] else GUN_KINDS[r["kind"]][0]
	if not groups.has(group) and not groups.is_empty(): group = groups.keys()[0]
	var tabs := HFlowContainer.new()
	tabs.add_theme_constant_override("h_separation", 6)
	tabs.add_theme_constant_override("v_separation", 6)
	_below.add_child(tabs)
	_below.move_child(tabs, 0)
	for g: String in groups:
		tabs.add_child(_tab(groups[g], "group:" + g, g == group, func() -> void: group = g))
	if sizes.size() > 1:
		var order := sizes.keys()
		order.sort()
		order.reverse()
		for n: int in order:
			tabs.add_child(_tab("Size %d" % n, "size:%d" % n, n == size_on, func() -> void: size_on = n))
	var all := goods(p)
	var about := ""
	if p["is_bay"] and not all.is_empty():
		about = str(all[0]["manner"]) + "."
		if size_on < int(p["limit"]): about += " This is a size too small for the bay, so it does a third of the work."
	elif not all.is_empty():
		about = "%s %s." % [GUN_KINDS[group][0], GUN_KINDS[group][1]]
	var l := UiKit.wrapped(about, "Quiet")
	_below.add_child(l)
	_below.move_child(l, 1)
	var keys := all.map(func(r: Dictionary) -> String: return _key_of(p, r))
	if not picked in keys:
		picked = ""
		row = {}
	for r: Dictionary in all:
		if _key_of(p, r) == picked: row = r
		_list.add_child(_goods_row(p, r))


static func _key_of(p: Dictionary, r: Dictionary) -> String:
	return "row:%s:%d" % [str(r["grade"]) + str(r["maker"]) if p["is_bay"] else str(r["model"]), int(r["size"])]


func _tab(words: String, key: String, on: bool, pick: Callable) -> Button:
	var b := UiKit.button(words, func() -> void:
		pick.call()
		_said = ""
		_redraw(key))
	b.toggle_mode = true
	b.set_pressed_no_signal(on)
	b.set_meta("key", key)
	return b


static func is_fitted(p: Dictionary, r: Dictionary) -> bool:
	var now: Variant = p["now"]
	if now == null: return false
	var same := ["maker", "grade", "size"] if p["is_bay"] else ["model", "size"]
	return same.all(func(k: String) -> bool: return now[k] == r[k])


func _goods_row(p: Dictionary, r: Dictionary) -> Control:
	var title := "%s %s, %s" % [r["by"], r["grade"], GRADES[r["grade"]]] if p["is_bay"] else "%s, by %s" % [r["model"], r["by"]]
	if is_fitted(p, r): title += " (fitted now)"
	var facts := [["weight", "%s kg" % UiWords.number(r["kg"])]]
	if p["is_bay"]: facts.append(["power", UiWords.percent(r["power"])])
	else: facts.append(["damage a second", str(roundi(r["each_second"]))])
	facts.append(["price", price_words(r)])
	return _row(_key_of(p, r), title, effect(r) if p["is_bay"] else gun_effect(r), facts, func() -> void: row = r)


static func price_words(r: Dictionary) -> String:
	if r["price"] == null: return "None"
	return UiWords.number(r["price"]) if r["price"] >= 0 else "Pays %s" % UiWords.number(-r["price"])


## What sets a part apart from a plain one, in one line. Its power has a column of its own.
static func effect(r: Dictionary) -> String:
	var said: Array[String] = []
	for k: Array in [["tough", "%d%% tougher", "%d%% easier to wreck"], ["heat", "runs %d%% hotter", "runs %d%% cooler"], ["noise", "%d%% easier to see", "%d%% harder to see"]]:
		var by := roundi((float(r[k[0]]) - 1.0) * 100.0)
		if absi(by) >= 5: said.append((k[1] if by > 0 else k[2]) % absi(by))
	if said.is_empty(): return "Neither better nor worse than it should be"
	return _sentence(", ".join(said))


static func _sentence(words: String) -> String:
	return words.left(1).to_upper() + words.substr(1)


static func gun_effect(r: Dictionary) -> String:
	return "Reaches %.1f km%s" % [float(r["range"]) / 1000.0, ", %s aboard" % UiWords.crates(int(r["rounds"]), "round") if int(r["rounds"]) > 0 else ", no rounds to run out of"]


## One line of a list. Going to it shows what it would do, and pressing it goes on to the buttons.
func _row(key: String, title: String, line: String, facts: Array, pick: Callable) -> Control:
	var h := UiKit.hbox(12)
	var words := UiKit.vbox(0)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.wrapped(title, "Row"))
	words.add_child(UiKit.wrapped(line, "Quiet"))
	h.add_child(words)
	if _large(): # no room for columns beside the words
		words.add_child(UiKit.wrapped(_sentence(", ".join(facts.map(func(f: Array) -> String: return "%s %s" % [f[0], f[1]])))))
		facts = []
	for f: Array in facts:
		var c := UiKit.vbox(0)
		c.custom_minimum_size.x = UiStyle.px(84)
		for l: Label in [UiKit.label(f[1], "Row"), UiKit.label(f[0], "Small")]:
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			c.add_child(l)
		h.add_child(c)
	var choose := func() -> void:
		if picked == key: return
		picked = key
		_said = ""
		pick.call()
		for b: Node in _list.get_children():
			if b is UiFillButton: b.set_pressed_no_signal(b.get_meta("key") == key)
		_fill_lines()
		_fill_foot()
	var b := UiFillButton.make(h, func() -> void: pass, key)
	b.toggle_mode = true
	b.set_pressed_no_signal(picked == key)
	b.focus_entered.connect(choose)
	b.gui_input.connect(func(e: InputEvent) -> void: _by_mouse = e is InputEventMouse)
	b.pressed.connect(func() -> void:
		choose.call()
		b.set_pressed_no_signal(true)
		if not _by_mouse: _to_foot())
	return b


# Loose parts

func _fill_loose() -> void:
	var loose: Array = state.combat.get("loose", [])
	if loose.is_empty():
		_list.add_child(UiKit.wrapped("Nothing lies loose aboard."))
	if not loose.any(func(u: Dictionary) -> bool: return "unit:%d" % u["id"] == picked):
		picked = ""
		row = {}
	for u: Dictionary in loose:
		var key := "unit:%d" % u["id"]
		if key == picked: row = u
		var line := ("As new" if u["health"] > 0.995 else "%s left of it" % UiWords.percent(u["health"])) + (", patched" if u["patched"] else "") + ("" if int(u["worth"]) > 0 else ". Nobody paid for it, so the dock gives nothing")
		_list.add_child(_row(key, "%s, %s" % [u["name"], UiSystemsScreen.part_words(u["part"])], line, [["weight", "%s kg" % UiWords.number(u["part"]["kg"])], ["the dock pays", UiWords.number(u["worth"])]], func() -> void: row = u))


# How it will fly

func _fill_lines() -> void:
	UiKit.clear(_lines)
	var after := _before
	var what: Variant = row.get("what") if slot != LOOSE else null
	if what != null:
		after = _flies(what)
	var can := not after.is_empty()
	if not can: after = _before
	for l: Array in LINES:
		if not _before.has(l[1]): continue
		_lines.add_child(_line(l[0], l[2], float(_before[l[1]]), float(after[l[1]]), l[3]))
	_words.text = str(after.get("words", "")) if can else "That cannot be done now."


## "Push    Better, +0.04 g    0.91 g", with a bar that has a tick at what it was.
static func _line(name: String, how: String, before: float, after: float, more_is_better: bool) -> Control:
	var h := UiKit.hbox(10)
	h.add_child(UiKit.label(name))
	h.add_child(UiKit.space())
	var change := written(how, after - before, true)
	if change != "":
		var good := (after > before) == more_is_better
		h.add_child(UiKit.label(("Better, " if good else "Worse, ") + change, "Body", "good" if good else "danger"))
	h.add_child(UiKit.label(written(how, after), "Strong"))
	return h


## A number as people say it. A `change` has its sign, and is empty when it is too small to show.
static func written(how: String, n: float, change := false) -> String:
	var form := {"t": [0.001, 2, " t"], "share": [100.0, 0, "%"], "g": [1.0 / 9.80665, 2, " g"], "km": [0.001, 1, " km"], "blocks": [1.0, 1, " blocks"], "whole": [1.0, 0, " blocks"], "second": [1.0, 0, " a second"]}.get(how, [1.0, 0, ""]) as Array
	var tens := pow(10.0, form[1])
	var v := roundf(absf(n * form[0]) * tens) / tens
	if change and v == 0.0: return ""
	var body := UiWords.number(v) if form[1] == 0 else ("%.*f" % [form[1], v])
	return ("" if not change and n >= 0.0 else ("+" if n > 0.0 else "−")) + body + form[2]


# Buying and selling

## Why the dock does nothing for now, or empty.
func _busy_dock() -> String:
	var d: Variant = state.combat.get("docked")
	return "The dock is working on her. Wait %d s." % ceili(d["left"]) if d != null and d["left"] != null else ""


## Why this cannot be had, or empty. `price` is null when the rules say no.
func cannot(price: Variant, no := "That cannot be done now.") -> String:
	if _not_mine: return REFUSED["NotAllowed"]
	if _busy_dock() != "": return _busy_dock()
	if price == null: return no
	if state.money != null and float(price) > float(state.money):
		return "You need %s more credits." % UiWords.number(float(price) - float(state.money))
	return ""


func _fill_foot() -> void:
	if slot == "" or offers.is_empty():
		return
	var held := _focus_key()
	UiKit.clear(_foot)
	UiKit.clear(_off)
	if row.is_empty():
		_foot.add_child(UiKit.wrapped("Choose one to see what it changes." if slot != LOOSE else "Choose one to sell it."))
	elif slot == LOOSE:
		_sell_foot()
	else:
		_buy_foot(place())
	if slot != LOOSE and not place().get("is_bay", true) and place()["now"] != null:
		var p := place()
		var back_pay: Variant = p["off_price"]
		_button("off", "Take the %s off, %s" % [p["now"]["model"], "you get %s credits" % UiWords.number(-back_pay) if back_pay != null and back_pay < 0 else "nobody paid for it"], cannot(back_pay),
			_ask.bind(p["off"], "The %s is off." % p["now"]["model"]), "", _off)
	if _asked >= 0:
		_foot.add_child(UiKit.wrapped("Asking the dock."))
	elif _said != "":
		_foot.add_child(_toned(UiKit.wrapped(_said, "Strong"), _said_tone))
	if held in ["buy", "spare", "off", "sell"]:
		_focus(held)


func _buy_foot(p: Dictionary) -> void:
	var price: Variant = row["price"]
	var title := "%s %s" % [row["by"], row["grade"]] if p["is_bay"] else str(row["model"])
	_foot.add_child(UiKit.wrapped("%s, size %d" % [title, int(row["size"])], "Heading"))
	var full := "There is no room on the deck for another loose part. Sell one first."
	var no := cannot(price, full if p["is_bay"] else "That is what she has now.")
	if p["is_bay"] and is_fitted(p, row) and p["health"] > 0.995 and no == "": no = "That is what she has now."
	var words := "Buy and fit"
	if price != null: words += ", %s credits" % UiWords.number(price) if price > 0 else (". The dock pays you %s" % UiWords.number(-price) if price < 0 else ", nothing to pay")
	var old := ""
	if p["now"] != null: old = "The old part goes on the deck beside you." if p["is_bay"] else "The old gun stays with the dock" + (", which takes what it gives for it off the price." if p["off_price"] != null and p["off_price"] < 0 else ".")
	_button("buy", words, no, _ask.bind(row["what"], "Fitted. " + (old if p["is_bay"] else "")))
	if old != "": _foot.add_child(UiKit.wrapped(old, "Quiet"))
	if p["is_bay"]:
		_button("spare", "Buy as a spare, %s credits" % UiWords.number(price) if price != null else "Buy as a spare", cannot(price, full), _ask.bind(row["spare"], "Your spare is on the deck beside you."), no)


func _sell_foot() -> void:
	var name := str(row["name"]).to_lower()
	_foot.add_child(UiKit.wrapped("%s, %s" % [row["name"], UiSystemsScreen.part_words(row["part"])], "Heading"))
	var worth := int(row["worth"])
	_button("sell", "Sell, %s credits" % UiWords.number(worth) if worth > 0 else "Leave it with the dock, for nothing", cannot(-worth) if row["held"] == null else "Put it down first." if row["mine"] else "Somebody is carrying it.",
		_ask.bind({"type": "Sell", "unit": row["id"]}, "The %s is sold." % name if worth > 0 else "The %s is gone." % name))
	if worth <= 0:
		_foot.add_child(UiKit.wrapped("Only parts that somebody paid for are worth anything.", "Quiet"))


## A button, and under it why it is grey. `told` is a reason that stands there already.
func _button(key: String, words: String, no: String, pressed: Callable, told := "", to := _foot) -> void:
	var b := UiKit.button(words, pressed)
	b.set_meta("key", key)
	b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	b.disabled = no != "" or _asked >= 0
	to.add_child(b)
	if no != "" and no != told:
		to.add_child(_toned(UiKit.wrapped(no), "attention"))


func _ask(what: Dictionary, after: String) -> void:
	if _asked >= 0:
		return
	_said = ""
	_after = after
	_asked = link.ship_order({"type": "Refit", "value": what}, REFUSED)
	_asked_at = Time.get_ticks_msec()
	_fill_foot()


func _on_replied(seq: int, refusal: String) -> void:
	if seq != _asked or seq < 0:
		return
	_asked = -1
	if refusal == "":
		_say(_after.strip_edges(), "good")
		return
	if refusal == "NotAllowed":
		_not_mine = true
	_say(REFUSED.get(refusal, UiWords.refusal(refusal)) if refusal != "NotAllowed" else "", "attention")


func _say(words: String, tone: String) -> void:
	_said = words
	_said_tone = tone
	_fill_foot()


# Where the focus is

func _focus_key() -> String:
	var f := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	return str(f.get_meta("key", "")) if f != null and is_ancestor_of(f) else ""


func _to_foot() -> void:
	for b in _foot.get_children():
		if b is Button and not b.disabled:
			b.grab_focus()
			return


func first_focus() -> void:
	_focus("")


## The button with this key, or else the row that is chosen, the slot's own tab, or the first there is.
func _focus(key: String) -> void:
	if not is_inside_tree():
		return
	var all := body.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return not b.disabled and not b.is_queued_for_deletion())
	for want: String in [key, picked, "group:" + group]:
		for b: Button in all:
			if want != "" and str(b.get_meta("key", "")) == want:
				if get_viewport().gui_get_focus_owner() != b: b.grab_focus()
				return
	if not all.is_empty():
		all[0].grab_focus()

## What the suit locker and the workbench share: a list of places, the choices for one place, a picture that
## shows the choice in focus, and the numbers before and after. Nothing changes until a choice is pressed.
class_name GearScreen
extends UiScreen

## One thing the player wants done, in the words of FightAction.
signal asked(action: Dictionary)

var slot := "" ## the place whose choices are open, or empty for the list of places
var home := ""
var money: Variant = null
var nothing := {} ## what "no change" looks like
var trying := {} ## the change the picture and the numbers show
var stage: GearStage
var lines: GearLines
var list: VBoxContainer
var note: Label
var top: HBoxContainer ## the title and the purse, which a subclass may put elsewhere
var _title: Label
var _purse: Label


func build() -> void:
	cover = 0.9
	var v := UiKit.vbox(14)
	body.add_child(v)
	top = UiKit.hbox()
	v.add_child(top)
	_title = UiKit.label("", "Title")
	top.add_child(_title)
	top.add_child(UiKit.space())
	_purse = UiKit.label("")
	top.add_child(_purse)
	list = UiKit.vbox(0)
	stage = GearStage.new()
	lines = GearLines.new()
	note = UiKit.wrapped("", "Quiet")
	arrange(v)
	trying = nothing
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"], ["Drag", "Right stick", "Turn"]])
	asked.connect(_ask)
	state.changed.connect(_on_changed)
	refresh()
	_on_changed("shelf")


## Subclasses put `list`, `stage`, `lines` and `note` where they belong, and set `home` and `nothing`.
func arrange(_v: VBoxContainer) -> void:
	pass


func fill_slots() -> void:
	pass


func fill_choices() -> void:
	pass


func slot_name(_which: String) -> String:
	return ""


## Takes what the server last said from `state.fight["kit"]` and `state.shelf`.
func read_state() -> void:
	pass


## Shows `trying` in the picture and the numbers.
func preview() -> void:
	pass


func back() -> bool:
	if slot == "":
		return false
	open_slot("")
	return true


func open_slot(which: String) -> void:
	var from := slot
	slot = which
	trying = nothing
	refresh()
	_focus.call_deferred("slot:" + from if which == "" else "")


func refresh() -> void:
	if list == null:
		return
	var focus := get_viewport().gui_get_focus_owner() if is_inside_tree() else null
	var key := str(focus.get_meta("key", "")) if focus != null and is_ancestor_of(focus) else ""
	UiKit.clear(list)
	_purse.text = "You have %s credits" % UiWords.number(float(money)) if money != null else ""
	_title.text = home if slot == "" else slot_name(slot)
	if slot == "":
		fill_slots()
	else:
		fill_choices()
	preview()
	if is_inside_tree():
		_focus.call_deferred(key)


func say(said: Array[String]) -> void:
	note.text = " ".join(said)
	note.visible = said.size() > 0


func row(name: String, small: String, price: String, key: String, can: bool, would: Dictionary, pressed: Callable) -> Control:
	var h := UiKit.hbox(12)
	var words := UiKit.vbox(2)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.label(name, "Row", "" if can else "quiet"))
	words.add_child(UiKit.wrapped(small))
	h.add_child(words)
	if price != "":
		h.add_child(UiKit.label(price, "Row", "" if can else "quiet"))
	var look := func() -> void:
		if would != trying:
			trying = would
			preview()
	var b := UiFillButton.make(h, func() -> void:
		look.call()
		pressed.call(), key)
	b.focus_entered.connect(look)
	b.mouse_entered.connect(b.grab_focus)
	return b


## Why this cannot be bought now, or empty. `goods` is a line of the shop's list.
func cannot_buy(goods: Dictionary) -> String:
	if goods.get("left") != null and int(goods["left"]) <= 0:
		return "Sold out"
	return "You cannot afford it" if money != null and float(money) < goods["price"] else ""


func _on_changed(part: String) -> void:
	if part in ["shelf", "fight", "money"] and state.fight.get("kit", {}) and state.shelf:
		read_state()


## "Made by Ann, excellent" for something a player made, or empty. `thing` is one the server lists.
static func made_by(thing: Dictionary) -> String:
	var m: Variant = thing.get("made")
	return "Made by %s, %s" % [m["by"], BaseBook.quality_word(m["quality"]).to_lower()] if m != null else ""


static func quality_of(thing: Dictionary) -> int:
	return thing["made"]["quality"] if thing.get("made") != null else 500


## What to ask for to put on or carry something from the locker, by its place in the server's list.
static func take(thing: Dictionary, place: int) -> Dictionary:
	return {"type": "TakeMade", "item": thing["made"]["item"]} if thing.get("made") != null else {"type": "Take", "stored": place}


## The spares of one kind, each with its place in the server's list.
func spares() -> Array:
	var out := []
	for i in state.shelf.get("stored", []).size():
		out.append({"index": i}.merged(state.shelf["stored"][i]))
	return out


func _ask(action: Dictionary) -> void:
	if not state.shelf.has("target"):
		return
	var where := {"target": state.shelf["target"], "point": state.shelf["point"]}
	if action["type"] in ["Buy", "Build"]:
		action = action.merged(where)
	link.request({"type": "Fight", "value": action})
	# The answer to this carries the new lists.
	link.request({"type": "Fight", "value": {"type": "Browse"}.merged(where)})


## " (3 left)", or nothing for goods that do not run out.
func how_many(goods: Dictionary) -> String:
	return " (%d left)" % goods["left"] if goods.get("left") else ""


func _focus(key: String) -> void:
	if not is_inside_tree():
		return
	for b: Button in list.find_children("*", "Button", true, false):
		if key != "" and str(b.get_meta("key", "")) == key and not b.disabled:
			b.grab_focus()
			return
	# What was in focus has gone, so the nearest thing to it is the top of the list.
	for b: Button in list.find_children("*", "Button", true, false):
		if not b.disabled:
			b.grab_focus()
			# The player has not looked at this one yet, so things still show as they are.
			trying = nothing
			preview()
			return
	first_focus()

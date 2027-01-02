class_name TestScreen
extends UiScreen
## The menu of the test world: places to go, ships, repairs, supplies and the time of day.
## Only opened there. The server refuses all of this anywhere else.

signal done ## chosen: back into the game

const FIRST := "Try this"
const LAST: Array[String] = ["Jobs", "Ships", "Your look", "Repairs and supplies", "Time of day"]
const REFUSED := "Not in this version yet"

## The page last used, so that going from place to place is quick.
static var page := FIRST
## The server keeps this too, but does not say it. It starts anew with each world.
static var safe := false

var _places: Array = []
var _list: VBoxContainer
var _buttons := {}
var _shown := ""


func _init() -> void:
	cover = 0.75


func build() -> void:
	if link.game != null and link.game.has_method("test_places"):
		_places = link.game.call("test_places")
	var v := UiKit.vbox(14)
	body.add_child(v)
	v.add_child(UiKit.label("Test menu", "Title"))
	var where := state.place if state.place != "" else "open space"
	v.add_child(UiKit.label("You are at %s. Nothing here touches your own worlds." % where, "Quiet"))
	var cols := UiKit.hbox(42)
	cols.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(cols)
	var names := UiKit.vbox(0)
	var side := UiKit.scroll(names)
	side.size_flags_stretch_ratio = 0.32
	cols.add_child(side)
	var group := ButtonGroup.new()
	for p in pages():
		var b := UiKit.button(p, open_page.bind(p), "RowButton")
		b.toggle_mode = true
		b.button_group = group
		b.focus_entered.connect(open_page.bind(p))
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		names.add_child(b)
		_buttons[p] = b
	_list = UiKit.vbox(6)
	cols.add_child(UiKit.scroll(_list))
	UiPauseScreen.menu_hints(self, [["Enter", "A", "Choose"], ["Esc", "B", "Back to game"]])
	open_page(page if _buttons.has(page) else FIRST)


func first_focus() -> void:
	if is_inside_tree():
		_buttons[_shown].grab_focus()


func pages() -> Array[String]:
	var out: Array[String] = [FIRST]
	for p: Dictionary in _places:
		if not p["group"] in out:
			out.append(p["group"])
	return out + LAST


func open_page(p: String) -> void:
	if p == _shown:
		return
	_shown = p
	page = p
	_buttons[p].button_pressed = true
	UiKit.clear(_list)
	(_list.get_parent() as ScrollContainer).scroll_vertical = 0
	match p:
		FIRST: _try()
		"Jobs": _jobs()
		"Ships": _ships()
		"Your look": _looks()
		"Repairs and supplies": _supplies()
		"Time of day": _hours()
		_: _go_to(p)


func _try() -> void:
	var tale := state.tale()
	if not tale.is_empty():
		_row("Next step: " + tale["title"], "Takes you to wherever your story goes on.", [["Take me there", _do.bind([["foot", "story"]])]])
	for row in TryList.ALL:
		var ready := TryList.ready(row, _has)
		_row(row["title"], row["about"] if ready else REFUSED, [["Start", _start.bind(row)]] if ready else [])


func _has(preview: String) -> bool:
	return link.game != null and link.game.has_method("has_preview") and link.game.call("has_preview", preview)


func _start(row: Dictionary) -> void:
	_do(row["asks"])
	state.task = {"title": row["title"], "text": row["then"], "since": Time.get_ticks_msec()}
	state.said.emit({"who": row["title"], "text": row["then"], "channel": "Radio", "kind": "speech"})


func _go_to(group: String) -> void:
	for p: Dictionary in _places:
		if p["group"] == group:
			var ways := []
			if p["foot"]:
				ways.append(["On foot", _do.bind([["foot", p["id"]]])])
			if p["ship"]:
				ways.append(["In your ship", _do.bind([["ship", p["id"]]])])
			_row(p["name"], "", ways)


func _jobs() -> void:
	if not _has("trade"):
		_row("Jobs", REFUSED, [])
		return
	_list.add_child(UiKit.wrapped("Starting a job gives up the one you have. Skipping leaves out the step you are on, such as a long flight, and moves your ship if the step does. Crates still have to be loaded and handed over.", "Quiet"))
	_row("Skip this step", state.jobs[0]["now"] if not state.jobs.is_empty() else "You have no job.", [["Skip it", _do.bind([["skip"]])]] if not state.jobs.is_empty() else [])
	for j: Dictionary in link.game.call("test_jobs"):
		if j["fights"] and not _has("combat"):
			_row(j["title"], REFUSED, [])
		else:
			_row(j["title"], "%s. %s" % [j["line"], j["about"]], [["Start", _do.bind(TryList.job(j))]])


func _ships() -> void:
	_list.add_child(UiKit.wrapped("Your ship becomes the one you choose, where it stands, and you sit at its controls. Empty the hold first.", "Quiet"))
	for s: Dictionary in link.game.call("test_ships") if link.game != null and link.game.has_method("test_ships") else []:
		if ResourceLoader.exists("%s/%s/%s_out_lod0.glb" % [ShipData.FOLDER, s["model"], s["model"]]):
			_row(s["name"], s["maker"], [["Fly it", _do.bind([["model", s["model"]]])]])


func _looks() -> void:
	_row("Change everything", "The whole creator, free and from anywhere. Only a test world lets you do this after your first look.", [["Open the creator", func() -> void: go.emit("look")]])
	_row("Go to the nearest stylist", "Hair, beard, glasses and make-up, the way it works in the real game. Comes with 1,000 credits.",
		[["Take me there", _start.bind(TryList.named("Stylist at Vantry" if state.here == "oru" else "Stylist at Corrin Ring"))]])
	_row("Go to the clinic", "Face, body, eyes, skin and scars, the way it works in the real game. Comes with 1,000 credits.",
		[["Take me there", _start.bind(TryList.named("Clinic at Vantry"))]])


func _supplies() -> void:
	_row("Repair and refuel", "Hull, faults and fuel as new.", [["Repair", _do.bind([["mend"]])]])
	_row("Heal and forgive", "Makes you well, lets you out of prison and forgets your crimes. Your ship is repaired too.", [["Heal me", _do.bind([["mend"]])]])
	_row("Free a stuck ship", "Stands it on its legs where it lies, whole and fuelled.", [["Free it", _do.bind([["mend"], ["upright"]])]])
	_row("Bring your ship to a home hangar", "And you with it.", [["Bring it", _do.bind([["mend"], ["ship", "pad/5/0"]])]])
	_row("No damage", "Ships take no damage and burn no fuel. This is %s." % ("on" if safe else "off"), [["Turn off" if safe else "Turn on", _set_safe.bind(not safe)]])
	_row("Money", "", [["10,000 credits", _do.bind([["money", 10000]])], ["1,000,000 credits", _do.bind([["money", 1000000]])]])
	_row("Crates of tea and coffee", "Into your ship's hold.", [["1 crate", _do.bind([["crates", "tea_and_coffee", 1]])], ["6 crates", _do.bind([["crates", "tea_and_coffee", 6]])]])
	_row("Crates of cold medicine", "Into your ship's hold.", [["1 crate", _do.bind([["crates", "cold_medicine", 1]])], ["6 crates", _do.bind([["crates", "cold_medicine", 6]])]])
	_row("Empty the hold", "Destroys every crate aboard your ship.", [["Empty it", _do.bind([["empty"]])]])


func _hours() -> void:
	_list.add_child(UiKit.wrapped("Skips ahead to the next time the sun stands so where you are. The game connects again, which takes a second or two.", "Quiet"))
	for h: String in ["Morning", "Noon", "Evening", "Night"]:
		_row(h, "", [["Skip to it", _do.bind([["hour", h]])]])


func _set_safe(on: bool) -> void:
	safe = on
	_do([["safe", on]])


func _do(asks: Array) -> void:
	for a: Array in asks:
		link.request(TryList.ask(a))
	done.emit()


## A name with a line about it on the left, and what can be done on the right.
func _row(title: String, about: String, ways: Array) -> void:
	var h := UiKit.hbox(12)
	var words := UiKit.vbox(0)
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(UiKit.wrapped(title, "Strong"))
	if about != "":
		words.add_child(UiKit.wrapped(about, "Quiet"))
	h.add_child(words)
	for w: Array in ways:
		var b := UiKit.button(w[0], w[1])
		b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		h.add_child(b)
	_list.add_child(h)
	_list.add_child(UiKit.line())

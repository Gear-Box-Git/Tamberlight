extends UiTest
## Every hint and sentence that names a key is right for the device in hand, and for changed keys.

const Everywhere := preload("res://ui/tests/test_everywhere.gd")
const Bases := preload("res://bases/tests/demo.gd")
const Shot := preload("res://gear/dev/locker_shot.gd")

## Words that only mean something with a keyboard or a mouse.
const KEYBOARD := "\\b(Enter|Esc|Escape|Delete|Backspace|Shift|Ctrl|F[0-9]+|Page (Up|Down)|WASD|Drag|[Cc]lick)\\b"
## Everything a key cap may say for a controller, and for a flight stick.
const CAPS := {
	"pad": "^((A|B|X|Y|LB|RB|LT|RT|View|Menu|Home|D-pad( (up|down|left|right))?|(Left|Right) stick( (up|down|left|right|press))?|LB / RB)( \\+ )?)+$",
	"stick": "^((Button [0-9]+|Hat( (up|down|left|right))?|Axis [0-9]+( [+-])?|Twist)( \\+ )?)+$",
}


## What a player would read that belongs to another device.
func _wrong(under: Node, device: String) -> Array[String]:
	var out: Array[String] = []
	var words := RegEx.create_from_string(KEYBOARD)
	var cap := RegEx.create_from_string(CAPS[device])
	for c: Control in under.find_children("*", "Control", true, false):
		if not c.is_visible_in_tree():
			continue
		if c is UiKeyHint:
			if cap.search(c._cap.text) == null:
				out.append("the cap '%s' for '%s'" % [c._cap.text, c._text.text])
			continue
		var said := ""
		if c is LineEdit: said = c.placeholder_text
		elif c is Label or c is Button: said = c.text
		if words.search(said) != null:
			out.append("'%s'" % said)
	return out


func _facts() -> UiState:
	var s := UiState.new()
	UiDemo.fill(s)
	s.testing = true
	s.combat = Everywhere.Fight.fight()
	s.take({"deals": UiDemo.deals().merged({"works": UiDemo.works(), "swap": UiDemo.swap()}), "social": UiDemo.social(),
		"story": UiDemo.stories(), "making": Everywhere.making("Dust")})
	return s


func _open(name: String, device: String) -> UiScreen:
	UiServersScreen.path = "user://test_servers.cfg"
	tree.root.size = Vector2i(UiStyle.REF)
	var s := _facts()
	if name == "shelf":
		s.take({"shelf": Everywhere.shelf("Rifle", 10), "fight": {"kit": Everywhere.kit("Rifle")}})
	var link := UiGameLink.new(s)
	link.game = Everywhere.TestGame.new()
	var c := UiControls.new()
	tree.root.add_child(c)
	c.set_process(false)
	c._use_device(device)
	var screen: UiScreen = (UiRoot.SCREENS[name] as GDScript).new()
	if name == "base_stores": screen.at_base = true
	screen.setup(s, link, c)
	tree.root.add_child(screen)
	await frames(3)
	return screen


func _shut(screen: UiScreen) -> void:
	var link := screen.link
	var c := screen.controls
	screen.free()
	link.free()
	c.free()


## The pages of a screen that has more than one, each as something to call.
func _pages(name: String, screen: UiScreen) -> Array:
	match name:
		"settings": return UiSettingsScreen.page_names().map(func(p: String) -> Callable: return screen.open_page.bind(p))
		"wrist": return UiWristApps.APPS.map(func(a: String) -> Callable: return screen.open_app.bind(a))
		"map": return [func() -> void: screen.view.select("oru")]
		"base": return [func() -> void:
			screen.base = Bases.base()
			screen.open("build")
			screen.plan.placing = "tent"
			screen._judge()]
		"suit_locker", "workbench": return [func() -> void:
			Shot.fill(screen)
			screen.open_slot("")]
	return [func() -> void: pass]


func _every_screen(device: String) -> void:
	RangeScreen.trying = {"id": "ostrell_p9", "parts": [], "seed": 3}
	for name: String in UiRoot.SCREENS:
		var screen := await _open(name, device)
		var told := {}
		for page: Callable in _pages(name, screen):
			page.call()
			await frames(14) # "Read on" is looked for every twelfth
			for why in _wrong(screen, device):
				told[why] = true
		for why: String in told:
			check(false, "%s with %s shows %s" % [name, device, why])
		_shut(screen)
	RangeScreen.trying = {}


func test_every_screen_with_a_controller() -> void:
	await _every_screen("pad")


func test_every_screen_with_a_flight_stick() -> void:
	await _every_screen("stick")


func _caps(screen: UiScreen) -> Dictionary:
	var out := {}
	for k in screen.hints.get_children():
		if k is UiKeyHint and k.visible:
			out[k._text.text] = k._cap.text
	return out


func test_hints_change_with_the_device_in_an_open_screen() -> void:
	for name: String in ["jobs", "trade", "talk", "bench", "shelf", "base", "suit_locker", "range", "servers"]:
		var screen := await _open(name, "keys")
		var before := _caps(screen)
		screen.controls._use_device("pad")
		await frames(1)
		var back := "Leave" if name == "talk" else "Back"
		same([before.get(back), _caps(screen).get(back)], ["Esc", "B"], "%s says how to leave" % name)
		same(_wrong(screen, "pad"), [] as Array[String], name)
		_shut(screen)


func test_map_offers_what_a_controller_has() -> void:
	var s := await _open("map", "pad")
	var caps := _caps(s)
	same([caps.get("Set course"), caps.get("Show jobs"), caps.get("Show crew")], ["A", "X", "Y"], "from the first frame")
	var went := []
	s.go.connect(func(to: String) -> void: went.append(to))
	for b: JoyButton in [JOY_BUTTON_X, JOY_BUTTON_Y]:
		s._unhandled_input(pad_button(b))
	same(went, ["jobs", "crew"], "and they work")
	_shut(s)


func test_changed_keys_show() -> void:
	var b := UiBindings.shared()
	b.bind("menu", "keys", "key:F1")
	b.bind("wrist", "keys", "key:U")
	var s := await _open("wrist", "keys")
	same(_caps(s).get("Put away"), "U", "the new wrist key")
	b.bind("wrist", "keys", "key:I")
	same(_caps(s).get("Put away"), "I", "changed while it is open")
	_shut(s)
	s = await _open("range", "keys")
	same(_caps(s).get("Back"), "Esc", "Esc leaves whatever the menu key is")
	_shut(s)
	# Tips call the sticks by what is bound, not by what usually is.
	var c := UiControls.new()
	var tips := UiTips.make(c)
	c.device = "pad"
	check("look with the right stick" in tips.words("walk"), tips.words("walk"))
	for pair: Array in [["look_up", "pad:ly-"], ["look_down", "pad:ly+"], ["look_left", "pad:lx-"], ["look_right", "pad:lx+"]]:
		b.bind(pair[0], "pad", pair[1])
	check("look with the left stick" in tips.words("walk"), tips.words("walk"))
	tips.free()
	c.free()


func test_the_line_about_placing_names_the_device() -> void:
	var s := await _open("base", "keys")
	_pages("base", s)[0].call()
	for c: Array in BaseBook.all().modules["tent"].levels[0].cost:
		s.base.stock[c[0]] = {"kg": c[1]}
	s.base.modules.clear()
	var said := func() -> String: return s._say.text
	s._judge()
	if "It fits" in said.call():
		check("Press Enter" in said.call(), said.call())
		s.controls._use_device("pad")
		check("Press A " in said.call(), said.call())
	else:
		check(false, "the tent does not fit to start with: " + said.call())
	_shut(s)


func test_chat_says_how_a_controller_types() -> void:
	var l := UiGameLink.new(UiState.new())
	var c := UiControls.new()
	var box := UiChatBox.make(l, c)
	tree.root.add_child(box)
	box.fit(900.0)
	check(box.edit.placeholder_text.begins_with("Type, then Enter"), box.edit.placeholder_text)
	c._use_device("pad")
	same(box.edit.placeholder_text, "A brings up the keys, B closes", "controller")
	c._use_device("stick")
	same(box.edit.placeholder_text, "Button 1 brings up the keys, Button 2 closes", "flight stick")
	box.free()
	c.free()
	l.free()


func test_settings_say_how_with_what_is_held() -> void:
	var s: UiSettingsScreen = await _open("settings", "keys")
	s.open_page(UiSettingsScreen.KEYS_PAGE)
	check("Delete clears it" in s._about.text, s._about.text)
	s.listen("gear")
	check("Esc cancels" in s._note.text, s._note.text)
	s._stop_listening("")
	s.controls._use_device("pad")
	check("X clears it" in s._about.text, s._about.text)
	s._pick_device("pad")
	s.listen("gear")
	check(not "Esc" in s._note.text, s._note.text)
	s._stop_listening("")
	s.controls._use_device("stick")
	check("Button 3 clears it" in s._about.text, s._about.text)
	_shut(s)


func test_speed_test_from_a_controller() -> void:
	var y := pad_button(JOY_BUTTON_Y)
	check(SpeedTest.asked(y, "title"), "Y on the title")
	check(not SpeedTest.asked(y, "settings"), "and nowhere else")
	check(SpeedTest.asked(key(KEY_F5), "settings"), "F5 as before")
	var s := await _open("title", "pad")
	same(_caps(s).get("Speed test"), "Y", "title hint")
	s.controls._use_device("stick")
	check(not _caps(s).has("Speed test"), "a stick has no way, so none is offered")
	_shut(s)
	SpeedTest.pad = true
	same(SpeedTest.stops_with(), "B", "and it is stopped with B")
	SpeedTest.pad = false


func test_any_controller_turns_the_figure() -> void:
	var s := await _open("suit_locker", "pad")
	var e := axis(JOY_AXIS_RIGHT_X, 0.9)
	tree.root.push_input(e)
	var stage: GearStage = s.stage
	same(stage.push, 0.9, "the second or third pad counts too")
	_shut(s)


## What the step in hand is done with, and the button for it, whatever is held and however it is set.
func test_a_step_says_where_its_tool_is_and_which_button_it_wants() -> void:
	var me := {"context": "foot", "person": {"carrying": null}, "marks": [], "jobs": [{"goal": "Seam", "wants": ["Sample", "lampstone", 1], "tool": "Drill"}]}
	same(UiHow.said(UiHow.of(me), "keys"), "You carry the drill already: it is a head of your hand tool. T takes it out, and holding Left mouse works it.", "the drill")
	var pad := UiHow.said(UiHow.of(me), "pad")
	check(UiBindings.shared().glyph("tool_head", "pad") in pad and not "T takes" in pad, "on a controller: %s" % pad)
	var was := UiBindings.shared().get_binding("tool_head", "keys")
	UiBindings.shared().bind("tool_head", "keys", "key:Y")
	check("Y takes it out" in UiHow.said(UiHow.of(me), "keys"), "set by the player: %s" % UiHow.said(UiHow.of(me), "keys"))
	UiBindings.shared().bind("tool_head", "keys", was)
	me["person"]["carrying"] = 7
	check(UiHow.of(me).begins_with("Your hands are full."), "why it does not come out")
	me["person"]["carrying"] = null
	me["jobs"][0]["wants"][0] = "Crack"
	check("both already" in UiHow.of(me), "warmed with one and cracked with the other")
	# A point of a job or story says which head. A story comes before the job in hand.
	me["marks"] = [{"next": true, "tool": "Patch"}]
	check("the sealer" in UiHow.of(me), "the sealer")
	me["marks"] = []
	me["errand"] = {"aboard": false}
	same(UiHow.of(me), "", "the job can wait")
	same(UiHow.of({"context": "pilot", "jobs": [{"goal": "Clearance"}]}), "{tower} calls the tower.", "from the seat")
	same(UiHow.of({"context": "pilot", "jobs": []}), "", "no job")


## Words in a hint stand for buttons as {action}, so that they are right on a controller too.
func test_hints_name_buttons_by_what_they_do() -> void:
	var said := RegEx.create_from_string("(?:hint|way|text): \"([^\"]*)\"")
	var slot := RegEx.create_from_string("\\{(\\w+)\\}")
	var bare := RegEx.create_from_string("([Pp]ress|[Hh]old|with|,) (Ctrl|Shift|Space|Tab|[B-HJ-Z])\\b(?! ?\\w+ (is|has))")
	var seen := 0
	for folder in ["jobs/board", "jobs/work", "stories", "stories/stage"]:
		var at := ProjectSettings.globalize_path("res://").path_join("../data").path_join(folder)
		for file in DirAccess.get_files_at(at):
			for m in said.search_all(FileAccess.get_file_as_string(at.path_join(file))):
				var words := m.get_string(1)
				seen += 1
				for s in slot.search_all(words):
					check(UiActions.ALL.has(s.get_string(1)), "%s: no such button in: %s" % [file, words])
				check(bare.search(words) == null, "%s: a key that the player may have changed: %s" % [file, words])
	check(seen > 300, "found the hints: %d" % seen)

extends UiTest


class FakeGame:
	extends RefCounted
	signal event(e: Dictionary)
	var sent: Array = []
	func request(a: Dictionary) -> int:
		sent.append(a)
		return sent.size()


var state: UiState
var game: FakeGame
var link: UiGameLink
var made: Array[Node] = []


func _show(n: Node) -> Node:
	state = UiState.new()
	UiDemo.fill(state)
	game = FakeGame.new()
	link = UiGameLink.new(state)
	link.attach(game)
	var c := UiControls.new()
	tree.root.size = Vector2i(1440, 810)
	for x: Node in [link, c]:
		tree.root.add_child(x)
		made.append(x)
	if n is UiScreen:
		(n as UiScreen).setup(state, link, c)
	elif n is UiWristApps:
		n.state = state
		n.link = link
	elif n is UiWristSlate:
		n.apps = UiWristApps.make(state, link)
	tree.root.add_child(n)
	made.append(n)
	return n


func test_with_no_job_the_slate_says_what_next_and_where_your_ship_is() -> void:
	var a: UiWristApps = _show(UiWristApps.new())
	state.take({"jobs": [], "ship": {}, "context": "foot", "mine": {"id": 8, "model": "tern", "name": "Tern", "where": "Corrin Ring, hangar 1", "distance": 40.0},
		"markers": [{"name": "Job board", "distance": 34.0, "idle": true, "goal": true}]})
	a.open_app("Jobs")
	await frames(2)
	for words in ["You have no job yet", "Nearest job board", "34 m", "Your ship, Tern", "Corrin Ring, hangar 1"]:
		check(_says(a, words), "the Jobs page says %s" % words)
	a.open_app("Ship")
	await frames(2)
	for words in ["Tern", "Corrin Ring, hangar 1", "40 m"]:
		check(_says(a, words), "the Ship page says %s" % words)
	state.take({"markers": []})
	a.open_app("Jobs")
	await frames(2)
	check(_button(a, "Open the map") != null, "far from any board, the map")
	_done()


func _done() -> void:
	for n in made:
		n.free()
	made.clear()


func _focus() -> Control:
	return tree.root.gui_get_focus_owner()


func _button(under: Node, words: String) -> Button:
	for b in under.find_children("*", "Button", true, false):
		if b.text == words:
			return b
	return null


func _says(under: Node, words: String) -> bool:
	return under.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return words in l.text)


func test_every_place_reachable_by_direction() -> void:
	var v := UiMapView.new()
	var seen := ["corrin"]
	var i := 0
	while i < seen.size():
		for d in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
			var n := v.toward(seen[i], d)
			if n != "" and n not in seen:
				seen.append(n)
		i += 1
	same(seen.size(), UiMapView.PLACES.size(), "reachable from Corrin Ring: %s" % [seen])
	v.free()


const VANTRY := {"body": 7, "name": "Vantry", "at": "oru"}
const SITES := [VANTRY, {"body": 11, "name": "Last Light", "at": "sill"}, {"body": 51, "name": "Old Four", "at": "old_four"}]


func test_towns_and_outposts_can_be_chosen() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	state.take({"sites": SITES, "here": "oru", "place": "Oru", "route": "", "burn": {}, "destination": {}, "job_to": VANTRY})
	var asked: Array[String] = []
	m.course_chosen.connect(func(to: String) -> void: asked.append(to))
	m.view.select("vantry")
	check(_says(m, "Your job goes here") and not _button(m, "Set course").disabled, "the city, from above its moon")
	m._choose()
	m.view.select("sill")
	check(_says(m, "Your job goes to Vantry, not here"), "says when it is the wrong way")
	for b in m.find_children("*", "UiFillButton", true, false):
		if str(b.get_meta("key")) == "town:11": b.pressed.emit()
	check(_says(m, "An outpost on Sill"), "an outpost")
	m._choose()
	m.view.select("ondra")
	check(_says(m, "Old Four") and not _says(m, "Last Light"), "stations with no mark of their own")
	same(asked, ["vantry", "11"] as Array[String], "asks for them")
	state.take({"route": "sill", "burn": {"to": "Last Light"}, "destination": SITES[1]})
	m.view.select("sill")
	check(not _button(m, "Set course").disabled, "a course to an outpost is not one to its moon")
	state.take({"here": "corrin", "route": "vantry", "burn": {"to": "Vantry"}, "destination": VANTRY})
	m.view.select("oru")
	check(_button(m, "Course is set") != null, "Oru has one port")
	_done()


## False Bottom is the port of the belt, as Vantry is of Oru, and the wreck is a place of its own.
func test_a_course_can_be_set_to_the_belt_and_the_wreck() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	var asked: Array[String] = []
	m.course_chosen.connect(func(to: String) -> void: asked.append(to))
	var port := {"body": 58, "name": "False Bottom", "at": "grindstone"}
	state.take({"sites": SITES + [port, {"body": 65, "name": "Wreck of the Patience", "at": "patience"}], "here": "oru", "place": "Oru", "route": "", "burn": {}, "destination": {}, "job_to": {}})
	for id: String in ["grindstone", "patience"]:
		m.view.select(id)
		check(not _button(m, "Set course").disabled and not _says(m, "Nobody can go there yet"), id)
		check(m.view.line_for(id)[0] != "Not open yet", "on the chart")
		m._choose()
	same(asked, ["grindstone", "patience"] as Array[String], "a course to each")
	state.take({"route": "grindstone", "burn": {"to": "False Bottom"}, "destination": port})
	m.view.select("grindstone")
	check(_button(m, "Course is set") != null, "the belt's course is the one to its port")
	_done()


## The world may not have every place that the chart names. Nobody is sent to those.
func test_places_that_are_not_built_say_so() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	var asked: Array[String] = []
	m.course_chosen.connect(func(to: String) -> void: asked.append(to))
	state.take({"sites": SITES + [{"body": 49, "name": "Harrow refinery", "at": "harrow"}], "here": "oru", "place": "Oru", "route": "", "burn": {}, "destination": {}, "job_to": {}})
	for id: String in ["grindstone", "patience"]:
		m.view.select(id)
		check(_button(m, "Set course").disabled and _says(m, "Nobody can go there yet. It comes in a later version."), id)
		same(m.view.line_for(id)[0], "Not open yet", "on the chart")
		m._choose()
	same(asked, [] as Array[String], "no course")
	m.view.select("harrow")
	check(not _button(m, "Set course").disabled, "one that is built")
	same(m.view.line_for("ondra")[0], "Gas giant, with 1 small station near it", "where the others are")
	_done()
	var a := _show(UiWristApps.new()) as UiWristApps
	state.take({"sites": SITES, "here": "oru", "place": "Oru"})
	a.open_app("Map")
	var view: UiMapView = a.find_children("*", "UiMapView", true, false)[0]
	view.select("patience")
	check(_button(a, "Set course").disabled and _says(a, "Not open yet"), "on the slate")
	_done()


func test_the_course_for_the_job_from_the_jobs_page() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	state.take({"job_to": VANTRY, "destination": {}})
	a.open_app("Jobs")
	var asked: Array[String] = []
	a.course_chosen.connect(func(to: String) -> void: asked.append(to))
	_button(a, "Set course for Vantry").pressed.emit()
	same(asked, ["7"] as Array[String], "one press")
	state.take({"destination": VANTRY})
	a.refresh()
	same(_button(a, "Set course for Vantry"), null, "already going there")
	_done()


func test_the_map_on_the_wrist_asks_for_the_trips() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	var trips := GDScript.new()
	trips.source_code = "extends RefCounted\nfunc trips() -> Dictionary: return {\"oru\": {\"trip_min\": 3.0, \"fuel\": 0.2}}"
	trips.reload()
	link.game = trips.new()
	state.take({"places": {}, "route": "oru", "here": "corrin"})
	a.open_app("Map")
	a.refresh()
	check(not _says(a, "Trip not known") and _says(a, "20% fuel"), "says how long and how much")
	_done()


func test_news_on_the_wrist() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	a.open_app("News")
	check(_says(a, "not switched on"), "says so where there is none")
	state.take({"news": {"open": true, "events": []}})
	a.refresh()
	check(_says(a, "Nothing out of the ordinary"), "a quiet day")
	state.take({"news": UiDemo.news(), "time": 600.0})
	a.refresh()
	for words in ["Cold medicine for Vantry", "2.5 of 4 tonnes", "40 min left", "Raiders hold the Patience", "Still going on", "ended well", "ended badly"]:
		check(_says(a, words), words)
	var told := []
	state.notice.connect(func(text: String, _tone: String) -> void: told.append(text))
	link.on_event({"type": "Counted", "title": "Food for Vantry", "so_far": "3 of 4 tonnes"})
	link.on_event({"type": "EventsBegun", "titles": ["Food for Vantry"]})
	same(told.size(), 2, "both are told")
	_done()


func test_map_labels_never_overlap() -> void:
	for scale in [0.8, 1.0, 1.5, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		var m := _show(UiMapScreen.new()) as UiMapScreen
		await frames(4)
		var l := m.view.labels()
		check(l.any(func(x: Dictionary) -> bool: return x["id"] == m.view.current), "chosen place is named at %s" % scale)
		check(scale > 1.0 or l.size() == UiMapView.PLACES.size(), "all named at %s" % scale)
		for a in l.size():
			for b in a:
				check(not l[a]["box"].intersects(l[b]["box"]), "%s over %s at %s" % [l[a]["id"], l[b]["id"], scale])
		_done()


func test_map_course_and_unknown_facts() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	await frames()
	var set_to := []
	m.course_chosen.connect(func(id: String) -> void: set_to.append(id))
	same(_focus(), m.view as Control, "the chart has focus")
	m.view.select("sill")
	m.view.accepted.emit("sill")
	m.view.select("corrin")
	m.view.accepted.emit("corrin")
	same(set_to, ["sill"], "a course to where you are is refused")
	m.view.select("patience")
	same(m.facts("patience"), [], "nothing is made up, and no row says that it is not known")
	state.ship["fuel"] = 0.05
	same(m.facts("sill")[1][2], "danger", "short of fuel is marked")
	check("you have 5%" in m.facts("sill")[1][1], "and said in words")
	_done()


## As `map.rs` in tl-client sends it.
func test_the_map_says_who_is_there_and_how_the_law_is() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	await frames()
	state.take({"here": "corrin", "sites": [{"body": 12, "name": "Cold Battery", "at": "oru"}, {"body": 53, "name": "The High Table", "at": "the"}], "places": {
		"oru": {"trip_min": 4.0, "weather": "A dust storm", "weather_tone": "", "crew": ["Moss", "Juno"], "friends": [], "people": 15, "threat": "Crackdown"},
		"vantry": {"weather": "Clear, light wind", "weather_tone": "", "crew": ["Juno"], "friends": ["Ari"], "people": 0, "threat": "Calm"},
		"grindstone": {"crew": [], "friends": [], "people": 0, "threat": null},
		"12": {"weather": "In a dust storm", "weather_tone": "danger", "crew": ["Moss"], "friends": [], "people": 0},
		"53": {"trip_min": 2.0, "crew": [], "friends": [], "people": 0, "threat": null}}})
	m.town = {}
	same(m.facts("oru"), [["Trip from here", "4 min", ""], ["Weather", "A dust storm", ""], ["Law", "Crackdown", "attention"], ["Your crew there", "Moss, Juno", ""], ["Players there", "15 or more", ""]], "a moon")
	same(m.facts("vantry"), [["Trip from here", "4 min", ""], ["Weather", "Clear, light wind", ""], ["Law", "Calm", ""], ["Your crew there", "Juno", ""], ["Friends there", "Ari", ""]], "the city has its own, and the trip of its moon")
	same(m.facts("grindstone"), [["Law", "None here", ""], ["Your crew there", "Nobody", ""]], "the belt")
	m.town = state.sites[0]
	same(m.facts("oru").slice(1, 2) + m.facts("oru").slice(3, 4), [["Weather", "In a dust storm", "danger"], ["Your crew there", "Moss", ""]], "an outpost has the weather over its own roof")
	m.town = state.sites[1]
	same(m.facts("ondra")[0], ["Trip from here", "2 min", ""], "and a station with no mark its own trip")
	_done()


func test_map_crossing() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	await frames()
	var set_to := []
	m.crossing_chosen.connect(func(id: String) -> void: set_to.append(id))
	m.view.select("hale")
	check(m._cross == null and not m._hint_cross.visible, "no drive, no button")
	state.take({"route": "", "wick": {"glass": 10.0, "warm_s": 60.0}, "places": {
		"hale": {"trip_min": 3.0, "wick": {"cost": 28.0, "trouble": "no_glass"}}, "oru": {"wick": {"cost": 9.0, "trouble": ""}}, "sill": {"wick": {"trouble": "blocked"}}}})
	check(m._cross.disabled, "not without the glass")
	same(m.facts("hale")[2], ["Lampglass needed", "28 kg, you have 10 kg", "danger"], "which is said")
	same(m.facts("sill")[0][1], "Something is in the way", "blocked")
	m.view.select("oru")
	m._cross.pressed.emit()
	state.take({"route": "oru", "wick": {"to": "Oru", "state": "align"}})
	await frames(2)
	same(m._cross.text, "Give up the crossing", "plotted")
	check(not m._go.disabled, "a burn there may replace it")
	m._cross.pressed.emit()
	same(set_to, ["oru", ""], "plotted and given up")
	_done()


func test_map_mouse() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	await frames()
	same(m.view.under(m.view.at(UiMapView.PLACES["hale"][2])), "hale", "finds what is under the pointer")
	same(m.view.under(m.view.at(Vector2(700, 60))), "", "empty space is nothing")
	_done()


func test_job_filters_counts_and_order() -> void:
	var j := _show(UiJobsScreen.new()) as UiJobsScreen
	await frames()
	same(j.listed().map(func(o: Dictionary) -> int: return o["pay"]), [17250, 14000, 11500, 9800, 6200, 5900, 3400], "best paid first")
	var least: Dictionary = state.offers.filter(func(o: Dictionary) -> bool: return o["pay"] == 3400)[0]
	least["guide"] = true
	same(j.listed()[0]["pay"], 3400, "a new player's first job leads")
	least.erase("guide")
	j.only_mine = true
	same(j.listed().size(), 5, "only takeable")
	j.only_mine = false
	j.by_players = false
	same(j.listed().size(), 6, "without player jobs")
	j.by_players = true
	j.group = "Cut and fix"
	j.sort_by = "danger"
	j.sort_down = false
	same(j.listed().map(func(o: Dictionary) -> int: return o["id"]), [10, 12], "group, safest first")
	state.offers[0]["off_record"] = true
	same(j.listed().size(), 1, "off the record is hidden until asked for")
	state.take({"offers": []})
	await frames()
	check(_says(j, "There are no jobs here right now"), "says so when empty")
	_done()


func test_take_job_waits_and_hears_no() -> void:
	var j := _show(UiJobsScreen.new()) as UiJobsScreen
	j.chosen = 11
	j.refresh()
	await frames()
	j.take()
	j.take()
	same(game.sent, [{"type": "AcceptJob", "offer": 11}], "asks once")
	check(_button(j, "Asking for the job") != null, "shows it is waiting")
	game.event.emit({"type": "Reply", "seq": 1, "result": {"Err": "NoSpace"}})
	check(_says(j, UiWords.REFUSALS["NoSpace"]), "refusal in words")
	j.take()
	same(game.sent.size(), 2, "can ask again")
	link._on_reply(2, "Busy")
	check(_says(j, UiWords.JOB_ASKS["Busy"]), "with room for more jobs, it asked too often")
	state.take({"jobs": [1, 2, 3].map(func(i: int) -> Dictionary: return {"id": i, "offer": i + 500, "title": "Job"})})
	j.take()
	link._on_reply(3, "Busy")
	check(_says(j, UiWords.JOB["Busy"]), "says that three jobs are the most")
	j.take()
	state.take({"jobs": [{"id": 90, "offer": 11, "title": "Cold cargo to Vantry"}]})
	same(j.waiting, null, "finished waiting")
	check(_button(j, "You have this job") != null, "shows it is yours")
	j._choose(13)
	j.take()
	same(game.sent.size(), 4, "a job you cannot take is never asked for")
	check(_says(j, "They trust you 1 of 5"), "and says why")
	_done()


func test_job_wait_ends_by_itself() -> void:
	var j := _show(UiJobsScreen.new()) as UiJobsScreen
	await frames()
	j.chosen = 11
	j.take()
	j._process(UiJobsScreen.WAIT_S + 1.0)
	same(j.waiting, null, "gives up")
	check(_says(j, "No answer yet"), "and says so")
	_done()


func test_job_focus_survives_new_offers() -> void:
	var j := _show(UiJobsScreen.new()) as UiJobsScreen
	await frames()
	j._choose(14)
	j.first_focus()
	var more: Array = state.offers.duplicate()
	more.append({"id": 99, "title": "New one", "pay": 99999, "danger": "Low"})
	state.take({"offers": more})
	await frames()
	same(j.chosen, 14, "choice kept")
	check(_focus() != null and str(_focus().get_meta("key", "")) == "14", "focus kept")
	_done()


func test_every_wrist_app() -> void:
	for scale in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		var a := _show(UiWristApps.new()) as UiWristApps
		for name in UiWristApps.APPS:
			a.open_app(name)
			await frames()
			same(a.app, name, "opens")
			check(_focus() != null and a.is_ancestor_of(_focus()), "%s has focus" % name)
			check(a._page.get_child_count() > 0, "%s shows something" % name)
			check(a.get_combined_minimum_size().x <= UiWristApps.SIZE.x, "%s fits at %s: %s" % [name, scale, a.get_combined_minimum_size()])
			for c in a._page.get_children():
				check(c.get_combined_minimum_size().x <= a._page.size.x + 1, "%s page fits at %s" % [name, scale])
		_done()


func test_the_money_page_leads_to_the_shops() -> void:
	for scale in [1.0, 2.0]:
		UiSettings.shared().set_value("text_scale", scale)
		var a := _show(UiWristApps.new()) as UiWristApps
		var went: Array[String] = []
		a.go.connect(func(to: String) -> void: went.append(to))
		a.open_app("Money")
		var ways := func() -> Array: return a._page.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.get_meta("key", "") in ["contract", "trade"])
		same(ways.call().size(), 0, "nothing while trade is off")
		state.take({"deals": {"open": true}})
		a.refresh()
		await frames()
		for b: Button in ways.call():
			b.pressed.emit()
		same(went, ["contract", "trade"], "both ways")
		check(a.get_combined_minimum_size().x <= UiWristApps.SIZE.x, "fits at %s" % scale)
		state.take({"deals": {}})
		_done()


func test_wrist_with_nothing_known() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	a.state = UiState.new()
	for name in UiWristApps.APPS:
		a.open_app(name)
		a.refresh()
		check(not _says(a, "null") and not _says(a, "nan"), "%s stays in words" % name)
	_done()


## "Ship: None", "Hull: Not known" and a page that only says it is not switched on told nobody anything.
func test_no_page_says_that_it_does_not_know() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	a.state = UiState.new()
	a.state.take({"connected": true, "context": "foot", "place": "Corrin Ring", "here": "corrin", "ship": {"name": "Tern", "docked": "Corrin Ring, hangar 1", "mode": "Work"},
		"player_name": "Sam", "playing": [{"name": "Sam", "hangar": 0}, {"name": "Ari", "hangar": 2}]})
	same(a.pages(), ["Jobs", "Map", "Money", "Crew", "Health", "Ship"] as Array[String], "only pages with something on them")
	for name in a.pages():
		a.open_app(name)
		a.refresh()
		for l: Label in a._page.find_children("*", "Label", true, false):
			check(not l.is_visible_in_tree() or not l.text in ["None", "Not known", "0 online"], "%s says %s" % [name, l.text])
	check(_says(a, "Corrin Ring, hangar 1") and _says(a, "from the pilot's seat"), "aboard a parked ship: where she is, and where the rest shows")
	check(not a._tabs["News"].visible and a._tabs["Ship"].visible, "no way to an empty page")
	a.open_app("Crew")
	check(_says(a, "Ari") and _says(a, "Hangar 3 at Corrin Ring"), "who else is playing")
	a.state.take({"fight": {"kit": {}}, "social": {"open": true}})
	a.state.take({"news": {"open": true, "events": []}})
	check("Friends" in a.pages() and "Law" in a.pages() and "Gear" in a.pages() and "News" in a.pages(), "once they are on, they are there")
	_done()


func test_the_city_has_weather_of_its_own() -> void:
	var m := _show(UiMapScreen.new()) as UiMapScreen
	state.take({"here": "corrin", "places": {"oru": {"trip_min": 3.0, "fuel": 0.2, "weather": "2 dust storms"}, "vantry": {"weather": "Clear", "weather_tone": ""}}})
	same(m.facts("vantry"), [["Trip from here", UiWords.minutes(3.0), ""], ["Fuel needed", "20%", ""], ["Weather", "Clear", ""]], "the trip is the moon's")
	same(m.facts("oru")[2][1], "2 dust storms", "the moon's own")
	_done()


func test_the_money_page_says_what_for() -> void:
	_show(UiWristApps.new())
	state.take({"money_log": [], "context": "foot", "place": "Vantry", "here": "oru"})
	var paid := func(amount: int) -> String:
		game.event.emit({"type": "Paid", "amount": amount, "balance": 100})
		return state.money_log[0]["text"]
	same(paid.call(-10), "Cost", "no idea")
	link.request({"type": "Interact", "target": 3, "point": "term_fuel_1"})
	same(paid.call(-310), "Fuel, Vantry", "what was asked for")
	game.event.emit({"type": "JobChanged", "job": state.jobs[0]["id"], "stage": 9, "done": true})
	same(paid.call(1400), str(state.jobs[0]["title"]), "the job")
	state.take({"context": "pilot"})
	same(paid.call(-UiGameLink.LANDING_FINE), "Fine for landing without asking", "the tower")
	_done()


func test_wrist_keys() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	await frames()
	tree.root.push_input(key(KEY_E))
	same(a.app, "Map", "E goes on")
	tree.root.push_input(key(KEY_Q))
	tree.root.push_input(key(KEY_Q))
	same(a.app, "Law", "Q goes back and round, past the pages that are not switched on")
	tree.root.push_input(key(KEY_4))
	same(a.app, "Crew", "numbers jump")
	var b := pad_button(JOY_BUTTON_RIGHT_SHOULDER)
	tree.root.push_input(b)
	same(a.app, "Health", "RB goes on")
	_done()


func test_dropping_a_job_needs_two_steps() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	await frames()
	_button(a, "Drop job").pressed.emit()
	same(game.sent, [], "nothing sent yet")
	same(_focus(), _button(a, "Keep it") as Control, "the safe answer has focus")
	check(a.back(), "back leaves the question")
	check(_button(a, "Drop it") == null, "and it is gone")
	_button(a, "Drop job").pressed.emit()
	_button(a, "Drop it").pressed.emit()
	same(game.sent, [{"type": "AbandonJob", "job": 1}], "sent once confirmed")
	_done()


func test_wrist_numbers_follow_the_game() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	await frames()
	state.take({"money": 12345})
	a.refresh()
	check(_says(a, "12,345"), "money")
	state.take({"jobs": [{"id": 91, "title": "The missing lamps", "stage": "Name who did it", "notes": ["Boot prints in the dust: small boots.", "It was not Orla Fenn."]}]})
	a.refresh()
	check(_says(a, "small boots") and _says(a, "It was not Orla Fenn"), "what was found out")
	state.take({"jobs": []})
	a.refresh()
	check(_says(a, "You have no job yet"), "jobs")
	_done()


func test_slate_opens_forward_and_closes() -> void:
	var s := _show(UiWristSlate.new()) as UiWristSlate
	s.set_process(false)
	same(s.fold, 0.0, "starts folded")
	check(not s._glass.visible, "and dark")
	# Folded, the glass faces the arm; open, it faces the wearer.
	check(s._glass.global_basis.z.y < -0.9, "glass down when folded: %s" % s._glass.global_basis.z)
	var events := []
	s.opened.connect(func() -> void: events.append("opened"))
	s.folded.connect(func() -> void: events.append("folded"))
	s.open()
	var last := 0.0
	for i in 60:
		s.advance(1.0 / 60.0)
		check(s.fold >= last, "opening never goes back")
		check(s.fold - last < 0.2, "or jumps: %s" % (s.fold - last))
		last = s.fold
	same(events, ["opened"], "ends open")
	check(s._glass.global_basis.z.z > 0.9, "facing the wearer")
	s.close()
	for i in 8:
		s.advance(1.0 / 60.0)
	var mid := s.fold
	check(mid > 0.0 and mid < 1.0, "part way")
	s.open()
	same(s.fold, mid, "turning round does not jump")
	s.advance(1.0 / 60.0)
	check(s.fold > mid, "and opens from there")
	s.advance(1.0)
	s.close()
	s.advance(1.0)
	same(events, ["opened", "opened", "folded"], "each end reached once")
	same(s.fold, 0.0, "folded")
	_done()


func test_slate_pointer() -> void:
	var s := _show(UiWristSlate.new()) as UiWristSlate
	s.position = Vector3(3, 1, -2)
	s.rotation = Vector3(0.2, 0.7, 0.1)
	s.fold = 1.0
	await frames()
	var g := s._glass.global_transform
	for want in [Vector2(480, 300), Vector2(48, 30), Vector2(900, 590)]:
		var local := Vector3((want.x / 960.0 - 0.5) * UiWristSlate.SCREEN.x, (0.5 - want.y / 600.0) * UiWristSlate.SCREEN.y, 0)
		var eye := g * Vector3(0.02, 0.05, 0.4)
		var got := s.pixel(eye, (g * local - eye).normalized())
		check(got.distance_to(want) < 0.5, "pixel %s, got %s" % [want, got])
	same(s.pixel(g * Vector3(0, 0, -0.4), g.basis.z), UiWristSlate.NOWHERE, "not through the back")
	same(s.pixel(g * Vector3(0.5, 0, 0.4), -g.basis.z), UiWristSlate.NOWHERE, "not beside it")
	check(s.send_event(key(KEY_E)), "keys go to the screen")
	same(s.apps.app, "Map", "and work there")
	s.fold = 0.0
	check(not s.send_event(key(KEY_E)), "but not when folded")
	_done()


func test_slate_seen_by_others() -> void:
	var s := UiWristSlate.new().screen_only()
	tree.root.add_child(s)
	s.fold = 1.0
	check(s.viewport == null and s.apps == null, "no viewport to pay for")
	check(s._glass.visible, "but still lit")
	s.free()


func test_at_large_text_the_columns_go_under_each_other() -> void:
	UiSettings.shared().set_value("text_scale", 2.0)
	var a := _show(UiWristApps.new()) as UiWristApps
	a.open_app("Jobs")
	await frames(3)
	var title: Label = a._page.find_children("*", "Label", true, false).filter(func(l: Label) -> bool: return l.text == "First delivery")[0]
	check(title.size.x > 300.0, "the job's name has room: %s" % title.size.x)
	# A controller reads on past the last button, instead of leaving for the tabs.
	var drop := _button(a, "Drop job")
	drop.grab_focus()
	await frames(4)
	var list := a._page.get_child(0) as ScrollContainer
	var before := list.scroll_vertical
	var down := InputEventAction.new()
	down.action = "ui_down"
	down.pressed = true
	tree.root.push_input(down)
	await frames(2)
	check(list.scroll_vertical > before and _focus() == drop, "down moves the page: %d to %d" % [before, list.scroll_vertical])
	for name in ["Ship", "Health"]:
		a.open_app(name)
		await frames(3)
		for l: Label in a._page.find_children("*", "Label", true, false):
			check(not l.is_visible_in_tree() or l.get_global_rect().end.x <= a._page.get_global_rect().end.x + 1, "%s: %s is not cut" % [name, l.text])
	_done()


func test_the_tabs_say_there_are_more_and_show_the_open_one_whole() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	await frames(3)
	check(not a._less.visible and not a._more.visible, "all fit: no arrows")
	UiSettings.shared().set_value("text_scale", 2.0)
	for name in ["Ship", "Jobs", "Health"]:
		a.open_app(name)
		await frames(5)
		var strip := a._strip.get_global_rect()
		var tab: Rect2 = a._tabs[name].get_global_rect()
		check(tab.position.x >= strip.position.x - 1 and tab.end.x <= strip.end.x + 1, "%s is whole: %s in %s" % [name, tab, strip])
		check(a._less.visible and a._more.visible, "arrows at %s" % name)
		same(a._less.modulate.a, 1.0 if a._strip.scroll_horizontal > 1 else 0.0, "the left arrow at %s" % name)
		check(name != "Ship" or a._strip.scroll_horizontal > 1, "scrolled to reach the far tab")
	_done()


func test_the_slate_names_its_money_and_where_the_shops_are() -> void:
	var a := _show(UiWristApps.new()) as UiWristApps
	state.take({"money": 8450, "deals": {"open": true}})
	a.open_app("Jobs")
	await frames(2)
	check(_says(a, "8,450 credits"), "money has its unit")
	a.open_app("Money")
	await frames(2)
	check(_says(a, "Corrin Ring or Vantry"), "where buying works")
	_done()

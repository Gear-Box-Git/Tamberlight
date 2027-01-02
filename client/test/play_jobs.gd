class_name PlayJobs
extends RefCounted
## Plays jobs in a new test world with real key presses, for `--play-jobs` and `--play-jobs=WORDS`, which
## keeps to jobs whose key or kind has one of the words. It walks to every point, works every tool, carries
## crates, presses the shop's buttons, flies through gates and fires guns. Long flights are left out with
## the test menu's own "Skip this step", and the report says how many steps were. Points far off, as at the outposts,
## are gone to with its "Go to the next point".

## Steps that are only a flight or a call to the tower.
const TRAVEL := ["Clearance", "Leave", "Burn", "Air", "Land", "Enter", "Sit"]
const CELL := 0.8
## A walk longer than this is left out, metres.
const FAR := 120.0
## Longest that one step may take, seconds.
const PATIENCE := 240.0 # the walk from the far pad to the clinic is 170 m

var boot: Node
var refused: Array[String] = []
var down := {} # keys held now
var fault := ""
var _was_at := Vector3.ZERO
var _still := 0.0
var _path := []
var _round := [] # ships to keep clear of, as [their axes, half width, half length]
var _firing := false
var _jumped := false # this job has been to a place that is no port
var _laden := false # a crate in both hands needs more room
var _cell := CELL
var _door := {} # a shut door to open first: {"place", "name", "at", "near", "until"}
var _tried_doors := 0 # when, in ms, or 0 for not yet
var _whole := true # the way last found goes all the way
var _short := 0.0 # how far from there a way that is not whole ends
var _within := [] # the ship whose hold the way must not leave, and half its width
var _fights := false # this job is one of those
var _asked := 0 # people named so far who had nothing to do with it
var _path_to := Vector3.INF
var _seen := Vector3.ZERO # where the last thing steered for was, when, and how fast it came nearer
var _seen_at := 0.0
var _closing := 0.0
var _run_up := false # backing off from a point that wants speed


func run(from: Node, words: PackedStringArray) -> bool:
	if not await _open_world(from):
		return false
	var bad: Array[String] = []
	var n := 0
	for j: Dictionary in Game.test_jobs():
		if not words.is_empty() and not Array(words).any(func(w: String) -> bool: return w in j["key"]):
			continue
		if j["key"] in ELSEWHERE: # crates/tl-server/tests/docks.rs delivers it
			continue
		if j["fights"] and not Game.has_preview("combat"):
			continue
		n += 1
		var began := Time.get_ticks_msec()
		var said := await _play(j)
		_let_go()
		if fault != "":
			bad.append(j["key"])
		print("%s %s: %s, %d s" % ["FAIL " if fault != "" else "ok   ", j["key"], fault + ". " + said if fault != "" else said, (Time.get_ticks_msec() - began) / 1000])
	print("%d jobs played, %d failed %s" % [n, bad.size(), bad])
	Game.leave()
	await _wait(0.5)
	return bad.is_empty() and n > 0


func _open_world(from: Node) -> bool:
	boot = from
	if DirAccess.dir_exists_absolute("user://test"):
		print("PLAY JOBS: this player already has a test world, which would be lost. Use an empty XDG_DATA_HOME or APPDATA.")
		return false
	if OS.has_environment("PLAY_JOBS_TALK"):
		boot.ui.state.notice.connect(func(text: String, _tone: String) -> void: print("        notice: %s. Hull %s, %s" % [text, boot.ui.state.ship.get("hull"), boot.ui.state.combat.get("status")]))
		Game.combat.connect(func(e: Dictionary) -> void:
			if e["type"] == "Happened":
				print("        combat: ", e["text"]))
	Game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "":
			refused.append(why))
	Game.play_test("Tester", true)
	if not await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 30.0):
		print("PLAY JOBS: the test world did not open")
		return false
	await _wait(1.0)
	return true


## A new player's way to a ship of their own, for `--play-money`: jobs from the board on the money they
## bring in, best pay first. Freight by the tonne is taken again and again, and anything else once, when
## there is no freight. Then to the seller, to buy a ship, bring it out and
## take its seat. Flights are skipped and counted. PLAY_MONEY_RICH=1 goes straight to the seller.
func first_ship(from: Node) -> bool:
	if not await _open_world(from):
		return false
	if OS.has_environment("PLAY_MONEY_RICH"): # only the seller, to try that alone
		await _ask(["money", 30000])
	await _ask(["safe", true]) # flying without scratches is not what this is about
	var played: Array[String] = []
	var flights := 0
	var began := Time.get_ticks_msec()
	while fault == "":
		if _job().is_empty():
			var price: int = await _cheapest()
			if fault != "" or boot.ui.state.money >= price:
				break
			if not await _take_best(played):
				# Nothing new at this port, so over to the other one.
				boot.ui.close_all()
				await _ask(["ship", "pad/5/0" if Game.local_state().get("here", "") == "oru" else "pad/7/0"])
				await _wait(3.0)
				flights += 1
				if not await _take_best(played):
					fault = "no job left to take at either port, from %d" % boot.ui.state.offers.size()
			if fault != "":
				break
		var title: String = _job()["title"]
		var ring: bool = Game.local_state().get("here", "") != "oru"
		var had: int = boot.ui.state.money
		played.append(title)
		refused.clear()
		_path = []
		var said := await _through(title)
		boot.ui.close_all()
		_let_go()
		if ring != (Game.local_state().get("here", "") != "oru"):
			flights += 1
		print("MONEY %d s, %s: %d to %d credits, %d flights so far. %s" % [(Time.get_ticks_msec() - began) / 1000, title, had, boot.ui.state.money, flights, said if fault == "" else fault])
	if fault == "":
		await _buy_first()
	print("PLAY MONEY: %d jobs, %d flights, %d s of work on the ground. %s" % [played.size(), flights, (Time.get_ticks_msec() - began) / 1000, "Bought a ship and sat in it" if fault == "" else fault])
	_let_go()
	Game.leave()
	await _wait(0.5)
	return fault == ""


## The seller's lowest price, read from the screen. Asked at Corrin, where the ship goes first if it must.
func _cheapest() -> int:
	if Game.local_state().get("here", "") == "oru":
		return 1 << 40 # only Corrin sells ships, so work on
	if not await _stand():
		return 0
	boot.ui.open("yard")
	if not await _until(func() -> bool: return boot.ui.screen_name == "yard" and not boot.ui.screen.ships().get("for_sale", []).is_empty(), 5.0):
		fault = "the seller shows nothing: %s" % [refused]
		return 0
	var least: int = boot.ui.screen.ships()["for_sale"].map(func(s: Dictionary) -> int: return s["price"]).min()
	boot.ui.close_all()
	return least


## Work that ends at neither port, which is all this round flies between.
const ELSEWHERE := ["courier_post_for_the_picket"]

## False if there is nothing new at this port.
func _take_best(played: Array[String]) -> bool:
	boot.ui.open("jobs")
	await _wait(1.0)
	var known := Game.test_jobs()
	var ring: bool = Game.local_state().get("here", "") != "oru"
	var freight := func(o: Dictionary) -> bool:
		return known.any(func(j: Dictionary) -> bool: return j["title"] == o["title"] and j["key"].get_slice("_", 0) in ["hauling", "trading"])
	var fits := func(o: Dictionary) -> bool:
		return o["can_take"] and (freight.call(o) or o["title"] not in played) and (o["guide"] and ring or known.any(func(j: Dictionary) -> bool: return j["title"] == o["title"] and not j["fights"] and not j["seated"] and j["key"] not in ELSEWHERE and (j["station"] == "corrin") == ring))
	var best: Array = boot.ui.state.offers.filter(fits)
	if best.is_empty():
		return false
	var worth := func(o: Dictionary) -> int: return o["pay"] + (100_000 if o["guide"] or freight.call(o) else 0)
	best.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return worth.call(a) > worth.call(b))
	boot.ui.screen._choose(best[0]["id"])
	boot.ui.screen.take()
	if not await _until(func() -> bool: return _job().get("title", "") == best[0]["title"], 5.0):
		fault = "could not take %s: %s" % [best[0]["title"], boot.ui.screen.answer]
	boot.ui.close_all()
	return true


func _buy_first() -> void:
	await _to_seller()
	if fault != "":
		return
	var s: UiScreen = boot.ui.screen
	var mine := func() -> Array: return s.ships().get("mine", [])
	await _wait(0.5) # the screen asks once it is open
	await _until(func() -> bool: return not s.waiting and not mine.call().is_empty(), 5.0)
	var row: Array = s.listed(s.SALE).filter(func(r: Array) -> bool: return r[1]["price"] <= boot.ui.state.money)
	s._pick(row[0][0])
	s.refresh()
	await _wait(0.3)
	_press_foot(s, "Buy for")
	if fault != "":
		return
	if not await _until(func() -> bool: return mine.call().size() == 2, 5.0):
		fault = "did not get the ship: %s" % s.answer
		return
	s._pick_group(s.YOURS)
	var new: Dictionary = mine.call().filter(func(o: Dictionary) -> bool: return o["in_store"])[0]
	s._pick(new["ship"])
	s.refresh()
	await _wait(0.3)
	await _until(func() -> bool: return not s.waiting, 5.0)
	_press_foot(s, "Bring it")
	if fault != "":
		return
	if not await _until(func() -> bool: return mine.call().any(func(o: Dictionary) -> bool: return o["ship"] == new["ship"] and not o["in_store"]), 5.0):
		fault = "the ship did not come out: %s" % s.answer
		return
	boot.ui.close_all()
	await _wait(3.0)
	print("MONEY bought %s and brought it out. %d credits left" % [new["name"], boot.ui.state.money])
	await _ask(["ship", "pad/5/0"])
	if not await _until(func() -> bool: return boot.ui.state.context != "foot", 5.0):
		fault = "could not sit in the new ship: %s" % [refused]
	elif boot.entities.ships.values().filter(func(m: ShipModel) -> bool: return m.data.raw.get("name", "") != "Tern").is_empty():
		fault = "still in the old ship"


## On foot from the job boards at Corrin to the ship seller's counter, and a press of the use key there.
func _to_seller() -> void:
	boot.ui.close_all()
	await _ask(["foot", "corrin_hall/term_jobs_1"])
	await _wait(2.0)
	var hall: Array = boot.entities.places.values().filter(func(p: Node3D) -> bool: return p.points().any(func(q: Dictionary) -> bool: return q["name"] == "term_ships"))
	if hall.is_empty():
		fault = "no counter of a ship seller near: %s" % _where()
		return
	var desk: Dictionary = hall[0].points().filter(func(q: Dictionary) -> bool: return q["name"] == "term_ships")[0]
	var at := Vector3(desk["at"][0], desk["at"][1], desk["at"][2])
	_path = []
	if not await _to(hall[0], at, desk["radius"] * 0.8):
		return
	_look_at(hall[0].global_transform * at)
	await _wait(0.3)
	var offer: String = boot.hands.use.get("text", "")
	await _tap(KEY_F)
	if not await _until(func() -> bool: return boot.ui.screen_name == "yard", 3.0):
		fault = "the counter did not open. It offered \"%s\": %s" % [offer, _where()]
	else:
		print("MONEY walked to the counter and pressed \"%s\"" % offer)


func _press_foot(s: UiScreen, words: String) -> void:
	for c: Node in s._foot.get_children():
		if c is Button and c.text.begins_with(words) and not c.disabled:
			c.pressed.emit()
			return
	fault = "no button \"%s\" to press, only %s. %s" % [words, s._foot.get_children().map(func(c: Node) -> String: return "%s %s" % [c.get("text"), c.get("disabled")]), "%s, waiting %s, %s credits" % [s.answer, s.waiting, boot.ui.state.money]]


## Plays one through to its pay. What was done, in words; `fault` says what went wrong.
func _play(j: Dictionary) -> String:
	fault = ""
	_path = []
	_door = {}
	_tried_doors = 0
	_fights = j["fights"]
	_jumped = false
	refused.clear()
	boot.ui.close_all()
	for a: Array in TryList.job(j) + [["safe", not OS.has_environment("PLAY_JOBS_HURT")]]:
		await _ask(a)
	if not await _until(func() -> bool: return _job().get("title", "") == j["title"], 5.0):
		fault = "did not start: %s" % [refused]
		return ""
	return await _through(j["title"])


## The job in hand, from where it stands to its pay.
func _through(title: String) -> String:
	var paid_from: int = boot.ui.state.money
	var skipped := 0
	var played: Array[String] = []
	while fault == "" and not _job().is_empty() and _job()["title"] == title:
		var step: String = _job()["stage"]
		var goal: String = _job()["goal"]
		if goal in TRAVEL:
			await _ask(["skip"])
			if not await _until(func() -> bool: return _job().get("stage", "") != step, 5.0):
				fault = "could not skip \"%s\": %s" % [step, refused]
			skipped += 1
			print("      %s, skipped. Next: %s" % [step, _job().get("stage", "the end")])
			await _wait(1.5) # until this end knows that the ship is somewhere else
			continue
		await _step(goal, step)
		print("      %s, %s" % [step, "done" if fault == "" else fault])
		played.append(step)
	await _wait(0.5)
	return "%s; %d travel steps skipped; %+d credits" % [", ".join(played), skipped, boot.ui.state.money - paid_from]


func _step(goal: String, step: String) -> void:
	var end := Time.get_ticks_msec() + PATIENCE * 1000.0
	var here := func() -> bool: return _job().get("stage", "") == step and fault == ""
	var said := 0.0
	var so_far := ""
	var latest := Time.get_ticks_msec() + 1800000 # picked up and put down for ever is not getting on
	var nearest := INF
	while here.call():
		# So does coming nearer, where the walk is long.
		var far: float = _lead().get("distance", INF)
		if far < nearest - 5.0:
			nearest = far
			end = maxf(end, Time.get_ticks_msec() + 60000.0)
		# A crate picked up or put down counts as getting on, since loading is one step however many there are.
		var now_at := "%s %s" % [_job()["now"], Game.local_state()["person"]["carrying"]]
		if now_at != so_far:
			so_far = now_at
			nearest = INF
			# Convoys take their time, and so do heavy crates.
			end = Time.get_ticks_msec() + PATIENCE * 1000.0 * (7.0 if _fights else 1.0 if Game.local_state()["person"]["carrying"] == null else 2.5)
		if OS.has_environment("PLAY_JOBS_TALK") and Time.get_ticks_msec() > said:
			said = Time.get_ticks_msec() + 5000.0
			print("        %s: %s" % [_job()["now"], _where()])
			if _fights:
				print("        about: %s" % [boot.ui.state.combat.get("contacts", []).map(func(c: Dictionary) -> String: return "%s %d %s %.0f m%s" % [c["name"], c["id"], c["status"], c["far"], ", running" if c.get("running") else ""])])
				print("        pilot: %s" % [boot.ui.state.person])
				print("        aboard: power for %s, %s" % [boot.ui.state.combat.get("preset"), boot.ui.state.combat.get("parts", []).filter(func(p: Dictionary) -> bool: return p["state"] < 1.0 or p["note"] != "").map(func(p: Dictionary) -> String: return "%s %.2f %s" % [p["name"], p["state"], p["note"]])])
		if Time.get_ticks_msec() > mini(int(end), latest):
			fault = "stuck at \"%s\": %s. Refused: %s" % [_job()["now"], _where(), refused.slice(-3)]
			return
		var by_hand := not str(_job()["good"]).ends_with("_tonne")
		var me := Game.local_state()
		var marks: Array = me.get("marks", [])
		var ship_point: bool = marks.any(func(m: Dictionary) -> bool: return m["next"] and (m["ship"] or m["hold"])) or _fights and goal == "Do"
		if ship_point:
			await _fly(here)
		elif goal in ["Load", "Deliver"] and by_hand:
			await _carry(goal, here)
		elif goal in ["Load", "Deliver", "Shop"]:
			await _shop(here)
		elif goal == "Seam":
			if _elsewhere() or boot.ui.state.context != "foot":
				await _jump()
			await _dig(here)
		else:
			await _on_foot(here)


## Is the next thing to do at some other place? The card says so.
func _elsewhere() -> bool:
	return str(_job().get("now", "")).begins_with("Fly to ")


func _jump() -> void:
	var before := refused.size()
	_jumped = true
	_let_go()
	_path = []
	await _ask(["foot", "job"])
	await _wait(2.5) # until this end has the place and its people
	if refused.size() > before:
		fault = "could not go to the next point of \"%s\": %s" % [_job().get("now", ""), refused.slice(before)]


# On foot

## To the next point, and does there what it wants.
func _on_foot(here: Callable) -> void:
	var points: Array = Game.local_state().get("marks", []).filter(func(m: Dictionary) -> bool: return m["next"])
	if _elsewhere() or points.is_empty() and not _fights and not str(_lead().get("name", "")).begins_with("Look around") or not points.is_empty() and _flat(points[0]["aim"]).length() > FAR:
		await _jump()
		return
	if _lead().get("distance", 0.0) > 1.0e5: # at the other port, and no step for the flight there
		await _ask(["ship", "pad/5/0" if Game.local_state().get("here", "") == "oru" else "pad/7/0"])
		await _wait(6.0)
		if here.call() and _lead().get("distance", 0.0) > 1.0e5:
			fault = "landed at the other port and nothing came of it: %s" % _where()
		return
	if not await _stand():
		return
	var me := Game.local_state()
	var next: Array = me["marks"].filter(func(m: Dictionary) -> bool: return m["next"])
	if next.is_empty():
		var to := _lead()
		if to.is_empty():
			await _wait(0.2)
			if _lead().is_empty() and here.call():
				fault = "nothing leads on from here: %s" % _where()
			return
		_walk(to["position"], 0.1)
		await _wait(0.05)
		return
	var m: Dictionary = next[mini(_asked, next.size() - 1)]
	var before: String = _job()["now"]
	var spot: Vector3 = m["aim"]
	var reach: float = minf(m["radius"] * 0.75, 3.0) if m["tool"] != null else 0.6
	if _flat(spot).length() > reach:
		# A long way goes from corner to corner, as the marker leads.
		var led: Vector3 = _lead().get("position", spot)
		if _flat(spot).length() > 30.0 and _flat(led).length() > 0.6:
			_walk(led, 0.6)
		else:
			_walk(spot, reach)
		await _wait(0.05)
		return
	_hold(KEY_W, false)
	if m["tool"] == null:
		await _until(func() -> bool: return _job().get("now", "") != before, 5.0)
		return
	for i in 6:
		if boot.tools.head == m["tool"]:
			break
		await _tap(KEY_T)
	if boot.tools.head != m["tool"]:
		fault = "cannot take out the %s" % m["tool"]
		return
	_look_at(spot)
	await _wait(0.2)
	_button(MOUSE_BUTTON_LEFT, true)
	var done := func() -> bool:
		_look_at(spot)
		return _job().get("now", "") != before
	var naming: bool = next.size() > 1
	await _until(done, 7.0 if naming else 20.0)
	_button(MOUSE_BUTTON_LEFT, false)
	_asked = _asked + 1 if naming and not done.call() else 0


## Crates one by one: to the crate, up, to where the marker leads, and down.
func _carry(goal: String, here: Callable) -> void:
	if _elsewhere():
		await _jump()
		return
	if not await _stand():
		return
	var carrying: bool = Game.local_state()["person"]["carrying"] != null
	var inside: bool = Game.ship_of(Game.local_state()["id"]) >= 0
	if goal == "Load" and carrying:
		if not inside:
			await _board()
		else:
			await _further_in()
			await _tap(KEY_R, 0.6)
			print("        strapped: %s %s" % [Game.local_state()["person"]["carrying"] == null, refused.slice(-1)])
			if Game.local_state()["person"]["carrying"] == null:
				await _off()
		return
	var to := _lead()
	if to.is_empty():
		await _wait(0.3)
		if _lead().is_empty() and here.call():
			fault = "nothing leads on from here: %s" % _where()
		return
	if boot.hands.use.get("text", "") == "Pick up the crate" and not carrying and _flat(to["position"]).length() < 2.0:
		await _tap(KEY_F, 0.6)
		return
	# The marker can stand at the next corner of the way, so how far is left decides, not how near the marker is.
	var there: bool = to["distance"] < _flat(to["position"]).length() + 3.0
	if carrying and there and goal != "Load" and _flat(to["position"]).length() < ((0.8 if _whole else 2.0) if to["name"] != "Landing pad" else 3.0 if goal == "Shop" else 6.0): # a pad has room, and crates in the middle. Beside the crate that already lies there, if that is in the way. Goods for the shop must not lie over its edge
		await _tap(KEY_G, 0.6)
		if Game.local_state()["person"]["carrying"] != null: # no room there, so a little to one side
			boot.ui.controls.yaw += randf_range(-1.5, 1.5)
			_hold(KEY_W, true)
			await _wait(1.2)
			_hold(KEY_W, false)
		return
	if goal == "Deliver" and carrying and to["name"] == "Lift": # the halls have their own walk in --walkabout
		await _jump()
		return
	if goal == "Deliver" and not carrying and not inside:
		await _board()
		return
	if goal == "Deliver" and carrying and inside:
		await _off()
		return
	if boot.hands.use.get("text", "") == "Open the door":
		_hold(KEY_W, false)
		await _tap(KEY_F, 2.5)
		return
	# A crate in a pile has others round it, so look at it from beside it before stepping closer.
	var beside: bool = not carrying and _flat(to["position"]).length() < 1.3
	if beside:
		_hold(KEY_W, false)
		_look_at(to["position"])
		await _wait(0.15)
		if boot.hands.use.get("text", "") == "Pick up the crate":
			return
	_walk(to["position"], 0.3 if carrying or beside else 1.2)
	await _wait(0.05)


## Your ship, and where its cargo door is: in its own axes, with the way out along x.
func _hold_door() -> Array:
	for ship: ShipModel in boot.entities.ships.values():
		for d: Dictionary in ship.data.doors:
			if d["name"] == "door_cargo" and ship.global_position.distance_to(_feet()) < 120.0:
				return [ship, d["pos"], signf(d["pos"].x)]
	return []


## Round to the cargo door, opens it and walks up the ramp.
func _board() -> void:
	var at := _hold_door()
	if at.is_empty():
		fault = "no ship to board: %s" % _where()
		return
	var inside := func() -> bool: return Game.ship_of(Game.local_state()["id"]) >= 0
	var ramp: Vector3 = at[1] + Vector3(at[2] * 6.8, 0, 0)
	if not await _to(at[0], ramp, 0.15): # hands reach it from 7 m
		return
	if at[0].group_value("door_cargo") < 0.5:
		_look_at(at[0].global_transform * at[1])
		await _wait(0.2)
		await _open(at[0], "door_cargo")
	if not await _straight(at[0], at[1] - Vector3(at[2] * 2.0, 0, 0)) and not inside.call(): # the ramp came down on them and pushed them off its side
		fault = ""
		if not await _to(at[0], ramp, 0.15):
			return
		await _straight(at[0], at[1] - Vector3(at[2] * 2.0, 0, 0))
	if fault == "" and not inside.call():
		fault = "walked through the cargo door but is not aboard: %s" % _where()


func _open(ship: ShipModel, door: String) -> void:
	for i in 48:
		if boot.hands.use.get("text", "") == "Open the door":
			break
		boot.ui.controls.yaw += TAU / 16.0
		boot.ui.controls.pitch = [0.0, -0.5, 0.5][i / 16]
		await _wait(0.08)
	if boot.hands.use.get("text", "") != "Open the door":
		fault = "never offered to open %s: %s" % [door, _where()]
		return
	await _tap(KEY_F)
	if not await _until(func() -> bool: return ship.group_value(door) > 0.98, 9.0):
		fault = "%s did not open: %.2f, refused %s, %s" % [door, ship.group_value(door), refused.slice(-1), _where()]


func _off() -> void:
	var at := _hold_door()
	if await _straight(at[0], at[1] - Vector3(at[2] * 1.5, 0, 0)):
		if at[0].group_value("door_cargo") < 0.5:
			await _open(at[0], "door_cargo")
		await _straight(at[0], at[1] + Vector3(at[2] * 7.0, 0, 0))


func _further_in() -> void:
	var at := _hold_door()
	var ship: ShipModel = at[0]
	await _straight(ship, at[1] - Vector3(at[2] * 2.6, 0, 0))
	# To the nearest free place for a crate, from the middle of the hold.
	var taken := func(p: Vector3) -> bool: return boot.entities.crates.keys().any(func(id: int) -> bool: return Game.ship_of(id) >= 0 and (ship.global_transform * p).distance_to(boot.entities.nodes[id].global_position) < 0.8 and id != Game.local_state()["person"]["carrying"])
	var bays: Array = ship.data.raw["crates"].map(func(b: Dictionary) -> Vector3: return Vector3(b["pos"][0], b["pos"][1], b["pos"][2])).filter(func(p: Vector3) -> bool: return p.y < -2.0 and not taken.call(p))
	if bays.is_empty():
		fault = "no free place in the hold"
		return
	bays.sort_custom(func(a: Vector3, b: Vector3) -> bool: return absf(a.z - at[1].z) < absf(b.z - at[1].z))
	await _straight(ship, Vector3(0.0, 0, clampf(bays[0].z, -9.0, 99.0)))
	_look_at(ship.global_transform * bays[0])
	await _wait(0.3)


## Walks round things to a point in a ship's axes.
func _to(ship: Node3D, at: Vector3, near: float) -> bool:
	var end := Time.get_ticks_msec() + 200000
	var said := 0
	while _flat(ship.global_transform * at).length() > near and fault == "":
		if Time.get_ticks_msec() > end:
			fault = "could not get to %s of the ship: %s" % [at, _where()]
		if OS.has_environment("PLAY_JOBS_TALK") and Time.get_ticks_msec() > said:
			said = Time.get_ticks_msec() + 5000
			if _still > 0.4:
				print("        beside: %s" % [boot.entities.crates.keys().map(func(id: int) -> Vector3: return (_anchor().affine_inverse() * boot.entities.nodes[id].global_position).snappedf(0.1)).filter(func(v: Vector3) -> bool: return v.distance_to(_anchor().affine_inverse() * _feet()) < 4.0)])
			print("        on the way: %s, next %s" % [_where(), _flat(_anchor() * _path[0]) if not _path.is_empty() else Vector3.ZERO])
		_walk(ship.global_transform * at, near)
		await _wait(0.05)
	_hold(KEY_W, false)
	return fault == ""


## The same without looking for a way round, as for a ramp.
func _straight(ship: Node3D, at: Vector3) -> bool:
	var end := Time.get_ticks_msec() + 25000
	while _flat(ship.global_transform * at).length() > 0.4:
		if Time.get_ticks_msec() > end:
			fault = "could not walk straight to %s of the ship: %s, there %s" % [at, _where(), ship.global_transform.affine_inverse() * _feet()]
			break
		_look_at(boot.camera.global_position + _flat(ship.global_transform * at))
		_hold(KEY_W, true)
		await _wait(0.05)
	_hold(KEY_W, false)
	return fault == ""


## Out of the seat, by the test menu's way to the port, because the walk through the ship is tried by --walkabout.
func _stand() -> bool:
	if boot.ui.state.context == "foot":
		return true
	if _jumped: # no walk from a port leads there
		await _jump()
		return fault == ""
	var town: bool = Game.local_state().get("here", "") == "oru"
	await _ask(["foot", "vantry/arrive_1" if town else "corrin_hangar/term_jobs"])
	if not await _until(func() -> bool: return boot.ui.state.context == "foot", 4.0):
		fault = "could not leave the seat"
	await _wait(0.5)
	return fault == ""


## At the counter: opens the shop from a job board and presses the buttons for what the step asks.
func _shop(here: Callable) -> void:
	if not await _stand():
		return
	if _lead().get("name", "Job board") not in ["Job board", "Shop"]: # to be brought there first
		await _carry("Shop", here)
		return
	var name: String = boot.ui.screen_name
	if name == "":
		if boot.hands.use.get("text", "") == ("Buy and sell" if _lead().get("name", "") == "Shop" else "Look at the job board"):
			await _tap(KEY_F, 0.5)
		elif _lead().is_empty():
			if not await _until(func() -> bool: return not _lead().is_empty(), 3.0):
				fault = "nothing leads to the shop: %s" % _where()
		else:
			_walk(_lead()["position"], 0.6)
			await _wait(0.05)
		return
	if name == "jobs":
		_click("go:trade")
		await _wait(0.5)
		return
	if name not in ["trade", "works"]: # somebody walked past as the key went down, and talks now
		boot.ui.close_all()
		await _wait(0.3)
		return
	var s: UiScreen = boot.ui.screen
	if s.waiting:
		await _wait(0.1)
		return
	var now: String = _job()["now"]
	var wants: Variant = _job()["wants"]
	var key := ""
	if wants == null:
		if s.listed(s.CARGO).is_empty():
			fault = "the shop has no job cargo"
			return
		_click("group:" + s.CARGO)
		var rest: Array = s.listed(s.CARGO).filter(func(r: Array) -> bool: return r[1].get("aboard", false) == (_job()["goal"] == "Deliver"))
		if rest.is_empty():
			fault = "all %d crates are where they should be, and the step goes on" % s.listed(s.CARGO).size()
			return
		s.chosen = rest[0][0]
		s.refresh()
	elif wants[0] == "Refine":
		if name != "works":
			_click("group:Furnace")
			await _wait(0.5)
			return
		var row: Array = s.works().get("melts", []).filter(func(m: Dictionary) -> bool: return m["good"] == wants[1] and not m["fee"].is_empty())
		if row.is_empty():
			fault = "nothing to melt: %s, crates about %s" % [s.works(), boot.entities.crates.keys().map(func(id: int) -> Array: return [boot.entities.goods.get(id), Game.ship_of(id), (_anchor().affine_inverse() * boot.entities.nodes[id].global_position).snappedf(0.1)])]
			return
		s.chosen = row[0]["key"]
		s.refresh()
	else:
		_click("group:" + (s.ALL if wants[0] == "Buy" else s.MINE))
		s.chosen = wants[1]
		s.refresh()
		if s.chosen != wants[1] and await _until(func() -> bool: return _job().get("now", "") != now, 3.0):
			return # sold, and the news of the job came after
		# The row that had the keyboard keeps it, and is chosen again with it. So press the other one.
		if s.chosen != wants[1] and s.listed(s.group).any(func(r: Array) -> bool: return r[0] == wants[1]):
			_click(wants[1])
		if s.chosen != wants[1]:
			print("        wanted %s of %s" % [wants, _job()])
			fault = "%s is not among %s" % [wants[1], s.listed(s.group).map(func(r: Array) -> String: return r[0])]
			return
	for c: Node in s._foot.get_children():
		if c is UiAmount:
			c.set_to(_how_many(s, wants, c.most))
	var pressed := ""
	for c: Node in s._foot.get_children():
		if c is Button and not c.disabled and not c.text.begins_with("Deliver to") and not c.text.begins_with("Ask players"):
			pressed = c.text
			c.pressed.emit()
			break
	if pressed == "":
		fault = "no button to press in the shop: %s. %s" % [s._foot.get_children().map(func(c: Node) -> String: return c.text if "text" in c else c.get_class()), "%s, waiting %s, %s credits" % [s.answer, s.waiting, boot.ui.state.money]]
		return
	await _until(func() -> bool: return not is_instance_valid(s) or not s.waiting, 5.0)
	await _wait(0.4)
	if _job().get("now", "") != now or _job().get("wants") != wants:
		if _job().get("goal", "") not in ["Shop", "Load", "Deliver"] or _job().get("wants") == null:
			boot.ui.close_all()
	elif is_instance_valid(s) and s.answer != "":
		print("        pressed \"%s\" for %s: %s, now %s" % [pressed, s.chosen, s.answer, _where()])


## As many crates as the step asks for.
func _how_many(s: UiScreen, wants: Variant, most: int) -> int:
	if wants == null or wants[0] == "Refine":
		return most
	for shelf: Dictionary in s.shop().get("shelves", []):
		if shelf["good"] == wants[1]:
			return clampi(ceili(wants[2] / float(shelf["crate_kg"])), 1, most)
	return most


func _click(key: String) -> void:
	for b: Node in boot.ui.screen.find_children("*", "Button", true, false):
		if b.get_meta("key", "") == key:
			b.pressed.emit()
			return
	fault = "no button %s on the screen %s" % [key, boot.ui.screen_name]


## Tests, warms and cracks the nearest seam that is left.
func _dig(here: Callable) -> void:
	if not await _stand():
		return
	var test: bool = _job()["wants"][0] == "Sample"
	var best: SeamRock = null
	if not await _until(func() -> bool: return not boot.entities.seams.is_empty() or not here.call(), 10.0):
		fault = "no seams here at all: %s" % _where()
		return
	for s: SeamRock in boot.entities.seams.values():
		if not s.state["gone"] and (not test or s.state["tested"] == null) and (best == null or _flat(s.global_position).length() < _flat(best.global_position).length()):
			best = s
	if not here.call():
		return
	if best == null:
		fault = "no seam is left of %s: %s" % [boot.entities.seams.values().map(func(s: SeamRock) -> Dictionary: return s.state), _where()]
		return
	if _flat(best.global_position).length() > 1.7:
		_walk(best.global_position, 1.6)
		await _wait(0.05)
		return
	_hold(KEY_W, false)
	var end := Time.get_ticks_msec() + 60000
	while here.call() and is_instance_valid(best) and not best.state["gone"] and Time.get_ticks_msec() < end and not (test and best.state["tested"] != null):
		var head := "Drill" if best.state["tested"] == null or best.state["ready"] else "Cutter"
		if boot.tools.head != head:
			_button(MOUSE_BUTTON_LEFT, false)
			await _tap(KEY_T, 0.1)
			continue
		_look_at(best.global_position)
		await _wait(0.05)
		_button(MOUSE_BUTTON_LEFT, true)
		if OS.has_environment("PLAY_JOBS_TALK") and randf() < 0.08:
			print("        %s on %s, %s" % [head, best.state, boot.tools.prompts(Game.local_state(), boot.entities.seams.values(), boot.camera.global_transform).map(func(q: Dictionary) -> String: return q["text"] + q.get("off", ""))])
	_button(MOUSE_BUTTON_LEFT, false)


## One step of the walk there. Called over and over; it opens the doors on the way.
func _walk(to: Vector3, near: float) -> void:
	if not _door.is_empty():
		var at: Vector3 = _door["place"].global_transform * _door["at"]
		if _door["place"].point_open(_door["name"]) > 0.9 or Time.get_ticks_msec() > _door["until"] or Game.ship_of(Game.local_state()["id"]) >= 0:
			_hold(KEY_F, false)
			_door = {}
			_path = []
			_tried_doors = 0
			return
		if _flat(at).length() > _door["near"]:
			_stroll(at, _door["near"])
			return
		_hold(KEY_W, false)
		_look_at(at)
		var again: bool = Time.get_ticks_msec() > _door.get("again", 0)
		_hold(KEY_F, again and boot.hands.use.get("text", "") == "Open the door")
		if down.get(KEY_F, false):
			_door["again"] = Time.get_ticks_msec() + 4000
		return
	_stroll(to, near)
	if not _whole and not _path.is_empty() and (_tried_doors == 0 or Time.get_ticks_msec() > _tried_doors + 15000) and Game.ship_of(Game.local_state()["id"]) < 0:
		_tried_doors = Time.get_ticks_msec()
		_door = _shut_door(to)
		if not _door.is_empty():
			_path = []
	elif _whole:
		_tried_doors = 0


## The shut door that we can walk to and that brings us nearest. Empty if there is none.
func _shut_door(to: Vector3) -> Dictionary:
	var all := []
	for place: Node3D in boot.entities.places.values():
		for p: Dictionary in place.points():
			if p["kind"] != "door" or p["name"].begins_with("door_main") or place.point_open(p["name"]) > 0.5:
				continue
			var at := Vector3(p["at"][0], p["at"][1], p["at"][2])
			var there: Vector3 = place.global_transform * at
			if _flat(there).length() < 40.0:
				all.append({"place": place, "name": p["name"], "at": at, "near": p["radius"] * 0.7, "until": Time.get_ticks_msec() + 40000, "far": _flat(there).length() + there.distance_to(to)})
	all.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["far"] < b["far"])
	if OS.has_environment("PLAY_JOBS_TALK"):
		print("        doors: %s" % [all.map(func(d: Dictionary) -> Array: return [d["name"], snappedf(d["far"], 0.1), d["place"].name])])
	for d: Dictionary in all.slice(0, 5):
		_find(d["place"].global_transform * d["at"], d["near"])
		if _whole:
			return d
	return {}


func _stroll(to: Vector3, near: float) -> void:
	if _flat(to).length() <= near:
		_hold(KEY_W, false)
		return
	var feet := _feet()
	_still = 0.0 if feet.distance_to(_was_at) > 0.015 else _still + 0.05
	_was_at = feet
	# The drawn world moves with the player, so the way is kept in the axes of the nearest building.
	var by := _anchor()
	if _path.is_empty() or _path_to.distance_to(by.affine_inverse() * to) > 1.0 or _still > 1.0:
		_hold(KEY_W, false)
		_path = _find(to, near)
		_path_to = by.affine_inverse() * to
		if _still > 1.0: # caught on something too low to have been seen
			_path.push_front(_path_point(feet, randf() * TAU, 1.5))
			_still = 0.0
		if OS.has_environment("PLAY_JOBS_TALK") and Game.ship_of(Game.local_state()["id"]) >= 0:
			var hold: Transform3D = _hold_door()[0].global_transform.affine_inverse()
			print("        in the ship at %s to %s by %s, crates %s" % [(hold * feet).snappedf(0.1), (hold * (boot.camera.global_position + _flat(to))).snappedf(0.1), _path.map(func(p: Vector3) -> Vector3: return (hold * p).snappedf(0.1)), boot.entities.crates.keys().map(func(id: int) -> Vector3: return (hold * boot.entities.nodes[id].global_position).snappedf(0.1))])
		_path = _path.map(func(p: Vector3) -> Vector3: return by.affine_inverse() * p)
	while not _path.is_empty() and _flat(by * _path[0]).length() < (0.35 if _path.size() > 1 else minf(near, 0.35)):
		_path.pop_front()
	if _path.is_empty(): # half way, and time to look again
		return
	_look_at(boot.camera.global_position + _flat(by * _path[0]))
	_hold(KEY_W, true)
	_hold(KEY_SHIFT, true)


func _anchor() -> Transform3D:
	var best := Transform3D()
	var least := INF
	for place: Node3D in boot.entities.places.values():
		var far := place.global_position.distance_to(_feet())
		if far < least:
			least = far
			best = place.global_transform
	return best


func _path_point(from: Vector3, turn: float, far: float) -> Vector3:
	return from + (Game.transform_of(Game.local_state()["id"]).basis.x.normalized() * far).rotated(_up(), turn)


## A way round the walls, metre by metre, as someone who can see would choose. Straight there if none is found.
func _find(to: Vector3, near: float) -> Array:
	_laden = Game.local_state()["person"]["carrying"] != null
	var way := _look_for(to, near)
	if _laden and not _whole: # through a doorway, then
		_laden = false
		way = _look_for(to, near)
	if not _whole: # a narrow door can lie between two steps
		var short := _short
		_cell = CELL / 2.0
		var finer := _look_for(to, near)
		_cell = CELL
		if _whole or _short < short:
			way = finer
	return way


func _look_for(to: Vector3, near: float) -> Array:
	_whole = true
	var up := _up()
	var right := up.cross(Vector3.FORWARD if absf(up.dot(Vector3.FORWARD)) < 0.9 else Vector3.RIGHT).normalized()
	var ahead := up.cross(right)
	var feet := _feet()
	var at := func(c: Vector2i) -> Vector3: return feet + right * c.x * _cell + ahead * c.y * _cell
	var goal := Vector2(_flat(to).dot(right), _flat(to).dot(ahead)) / _cell
	var open := {0: [Vector2i.ZERO]} # by how promising, so the best is found at once
	var least := 0
	var best := Vector2i.ZERO # as near as we know how to come
	var cost := {Vector2i.ZERO: 0.0}
	var from := {}
	_round = _ships_between(to)
	_within = [] # to something in the hold, the way stays in it
	var ship: int = Game.ship_of(Game.local_state()["id"])
	if boot.entities.ships.has(ship):
		var inwards: Transform3D = boot.entities.ships[ship].global_transform.affine_inverse()
		if absf((inwards * (boot.camera.global_position + _flat(to))).x) < 2.4:
			_within = [inwards, 2.4]
	var began := Time.get_ticks_msec()
	while not open.is_empty() and Time.get_ticks_msec() - began < 5000:
		if not open.has(least): # not by counting up to it, which never ends when the way is to another moon
			least = open.keys().min()
		var c: Vector2i = open[least].pop_back()
		if open[least].is_empty():
			open.erase(least)
		if Vector2(c).distance_to(goal) < maxf(near / _cell, 0.8):
			return _steps(c, from, at) + [to]
		if Vector2(c).distance_to(goal) < Vector2(best).distance_to(goal):
			best = c
		for dx in [-1, 0, 1]:
			for dy in [-1, 0, 1]:
				var n := c + Vector2i(dx, dy)
				var g: float = cost[c] + Vector2(dx, dy).length()
				if n == c or cost.get(n, INF) <= g or not _clear(at.call(c), at.call(n), up):
					continue
				cost[n] = g
				from[n] = c
				var f := maxi(int((g + Vector2(n).distance_to(goal) * 1.3 - goal.length()) * 2.0), 0)
				least = mini(least, f)
				open.get_or_add(f, []).append(n)
	_whole = false
	_short = Vector2(best).distance_to(goal) * _cell
	if OS.has_environment("PLAY_JOBS_TALK"):
		print("        no whole way found over %d spots, going %s of %s" % [cost.size(), best, goal])
	return _steps(best, from, at) if best != Vector2i.ZERO else [to]


func _steps(c: Vector2i, from: Dictionary, at: Callable) -> Array:
	var out := []
	while c != Vector2i.ZERO:
		out.push_front(at.call(c))
		c = from[c]
	return out


## Knees, chest and head all get through. A ship is walked round, unless the way begins or ends under it.
func _clear(a: Vector3, b: Vector3, up: Vector3) -> bool:
	if not _within.is_empty() and absf((_within[0] * b).x) > _within[1]:
		return false
	if Game.clear_way(b + up * 0.5, up * -1.7, 0.1) >= 1.0: # over the edge
		return false
	for box: Array in _round:
		var p: Vector3 = box[0] * b
		if absf(p.x) < box[1] and absf(p.z) < box[2]:
			return false
	return Game.clear_way(a + up * 0.5, b - a, 0.25) >= 1.0 and Game.clear_way(a + up * 1.3, b - a, 0.5 if _laden else 0.32) >= 1.0 and Game.clear_way(a + up * 1.55, b - a, 0.27) >= 1.0


func _ships_between(to: Vector3) -> Array:
	var out := []
	for ship: ShipModel in boot.entities.ships.values():
		var b := ship.global_transform.affine_inverse()
		var half: Array = [b, 6.5, ship.data.length / 2.0 + 1.0]
		var under := func(at: Vector3) -> bool: return absf((b * at).x) < half[1] and absf((b * at).z) < half[2]
		if not under.call(to) and not under.call(_feet()):
			out.append(half)
	return out


# Flying

func _fly(here: Callable) -> void:
	# On a pad the nose cannot come round to where the gates are, so it begins in the air.
	var hers: Variant = Game.local_state().get("ship")
	var on_pad: bool = hers is Dictionary and hers.get("speed", 1.0) < 0.5 and _lead().get("distance", 0.0) > 1000.0 and not _fights
	if not Game.local_state().get("marks", []).is_empty() and not _fights:
		if boot.ui.state.context != "pilot" or _elsewhere():
			await _jump()
	elif boot.ui.state.context != "pilot" or on_pad:
		await _ask(["ship", "flight/vantry" if Game.local_state().get("here", "") == "oru" else "flight/near"])
		await _until(func() -> bool: return boot.ui.state.context == "pilot", 4.0)
	while boot.ui.controls.flight_mode != "Work":
		await _tap(KEY_M, 0.1)
	if boot.ui.controls.throttle > 0.0:
		await _tap(KEY_X)
	var end := Time.get_ticks_msec() + 2000
	while here.call() and Time.get_ticks_msec() < end:
		var ours: Dictionary = boot.ui.state.combat
		if _fights and ours.get("status", "Working") != "Working":
			_trigger(false)
			_let_go()
			fault = "lost the fight: %s, hull %.0f%%" % [ours["status"], ours["hull"] * 100.0]
			return
		# The key for the power, when the game says so.
		if UiFlightHints.of(boot.ui.state, boot.ui.controls).any(func(p: Dictionary) -> bool: return p["action"] == "fight_power"):
			await _tap(KEY_4, 0.4)
			print("        power is now for %s" % boot.ui.state.combat.get("preset"))
		var me := Game.local_state()
		var ship: Transform3D = Game.transform_of(Game.ship_of(me["id"]))
		var next: Array = me["marks"].filter(func(m: Dictionary) -> bool: return m["next"])
		var to: Vector3
		var foe := _foe() if next.is_empty() else {}
		if not foe.is_empty():
			await _shoot(ship, foe)
			continue
		_trigger(false)
		if not next.is_empty():
			to = next[0]["position"]
		elif not me["markers"].is_empty():
			to = me["markers"][0]["position"]
			# The marker of a ship moves once a second. The sights show where she is now.
			for c: Dictionary in boot.ui.state.combat.get("contacts", []):
				if c["name"] == me["markers"][0]["name"]:
					to = c["position"]
		else:
			return
		# Over the hills, and down once it is near.
		var far := ship.origin.distance_to(to)
		if far > 700.0 and me.get("here", "") == "oru":
			to += _anchor().basis.y.normalized() * minf(far * 0.4, 700.0)
		_steer(ship, to, next.is_empty() or next[0]["hold"], {} if next.is_empty() else next[0])
		await _wait(0.03)
	if not here.call():
		_trigger(false)
		_let_go()


func _steer(ship: Transform3D, to: Vector3, stay: bool, point := {}) -> void:
	var way := ship.affine_inverse() * to
	var d := way.length()
	way = way.normalized()
	_hold(KEY_O, way.x > 0.04 or way.z > 0.0 and way.x >= 0.0)
	_hold(KEY_J, way.x < -0.04 or way.z > 0.0 and way.x < 0.0)
	_hold(KEY_K, way.y > 0.04)
	_hold(KEY_I, way.y < -0.04)
	# How fast it comes nearer along the nose. Both may move, so the speedometer alone does not tell.
	var closing := _coming(ship, to)
	var ahead: bool = way.z < -0.95
	var least: float = point.get("least", 0.0)
	var fastest: float = point.get("most", 1.0e9)
	# Some points want speed, which takes room: back off for a run at it.
	if least > 0.0:
		_run_up = ahead and closing < least and d < (400.0 if _run_up else 200.0)
		var want := -60.0 if _run_up else (least + minf(fastest, least * 1.5)) / 2.0
		_hold(KEY_W, ahead and closing < want - 2.0)
		_hold(KEY_S, ahead and closing > want + 2.0 or not ahead and boot.ui.controls.throttle > 0.0)
		return
	if not stay:
		# Walls hurt. Slow enough at the gate to turn for the next one, and no speed while the nose comes round.
		var most := minf(clampf(d * 0.12, 15.0, 120.0), fastest * 0.8)
		_hold(KEY_W, ahead and closing < most)
		_hold(KEY_S, ahead and closing > most * 1.2 or not ahead and boot.ui.controls.throttle > 0.0)
		return
	var gap := d - (90.0 if _fights else 20.0)
	var want := clampf(sqrt(maxf(gap, 0.0) * 8.0), 0.0, 300.0)
	if d < 150.0: # near enough to back off a little rather than turn round
		for key: Key in [KEY_O, KEY_J, KEY_K, KEY_I]:
			_hold(key, false)
		want *= -way.z
		ahead = true
	want = minf(want, maxf(fastest * 0.8, 20.0) if d > 150.0 else fastest * 0.8)
	_hold(KEY_W, ahead and closing < want - minf(2.0, fastest * 0.2))
	_hold(KEY_S, ahead and closing > want + minf(2.0, fastest * 0.1))


## Metres a second towards something, along the nose.
func _coming(ship: Transform3D, to: Vector3) -> float:
	var now := Time.get_ticks_usec() / 1.0e6
	var there := to - ship.origin
	if _seen_at == 0.0 or now - _seen_at > 1.0 or there.distance_to(_seen) > 400.0: # looked at something else before
		_seen_at = now
		_seen = there
		_closing = Game.local_state()["ship"].get("speed", 0.0)
	elif now - _seen_at > 0.12:
		_closing = (_seen - there).dot(-ship.basis.z.normalized()) / (now - _seen_at)
		_seen_at = now
		_seen = there
	return _closing


## The ship that this step is against, if it is near and can still fight. {} in every job but the fighting ones.
func _foe() -> Dictionary:
	if not _fights or not boot.ui.state.combat.has("contacts"):
		return {}
	var wants: Variant = _job().get("wants")
	var trader: bool = wants != null and wants[0] == "Disable" and wants[1] == "freighter"
	for c: Dictionary in boot.ui.state.combat["contacts"]:
		if c["status"] == "Working" and c["trader" if trader else "raider"] and c["far"] < 9000.0:
			return c
	return {}


## Marks it, turns the nose to the lead, and holds the trigger once it is in range.
func _shoot(ship: Transform3D, foe: Dictionary) -> void:
	if boot.ui.state.combat["target"] != foe["id"]:
		_trigger(false)
		await _tap(KEY_3, 0.25)
		return
	var at: Vector3 = foe["lead"] if foe["lead"] != null else foe["position"]
	var way := (ship.affine_inverse() * at).normalized()
	var behind := way.z > 0.0
	_hold(KEY_O, way.x > 0.012 or behind and way.x >= 0.0)
	_hold(KEY_J, way.x < -0.012 or behind and way.x < 0.0)
	_hold(KEY_K, way.y > 0.012)
	_hold(KEY_I, way.y < -0.012)
	if OS.has_environment("PLAY_JOBS_TALK") and randf() < 0.02:
		var s: Dictionary = boot.ui.state.combat
		print("        hull %.0f%%, shield %s. %s %s at %.0f m, in range %s, way %s, firing %s, target %s, held %s, guns %s" % [s["hull"] * 100.0, s["shield"], foe["name"], foe["status"], foe["far"], foe["in_range"], way, _firing, s["target"] == foe["id"], s["held"], s["guns"].map(func(g: Dictionary) -> Array: return [g["name"], g["rounds"], g["mine"], g["hot"]])])
	var closing := _coming(ship, foe["position"])
	var want := clampf((foe["far"] - 550.0) * 0.12, -30.0, 200.0)
	_hold(KEY_W, way.z < -0.9 and closing < want - 5.0)
	_hold(KEY_S, way.z < -0.9 and closing > want + 5.0)
	_trigger(foe["in_range"] and foe["lead"] != null and way.z < -0.997)
	await _wait(0.03)


func _trigger(on: bool) -> void:
	if on != _firing:
		_firing = on
		_button(MOUSE_BUTTON_LEFT, on)


# Small things

func _job() -> Dictionary:
	return boot.ui.state.jobs[0] if not boot.ui.state.jobs.is_empty() else {}


func _lead() -> Dictionary:
	return boot.ui.state.markers[0] if not boot.ui.state.markers.is_empty() else {}


func _feet() -> Vector3:
	return Game.transform_of(Game.local_state()["id"]).origin


func _up() -> Vector3:
	return Game.transform_of(Game.local_state()["id"]).basis.y.normalized()


func _flat(to: Vector3) -> Vector3:
	return (to - _feet()).slide(_up())


## Turns the head there, as the mouse would.
func _look_at(to: Vector3) -> void:
	var b: Basis = boot.camera.global_basis
	var up := _up()
	var way: Vector3 = to - boot.camera.global_position
	if way.slide(up).length() < 0.05:
		return
	boot.ui.controls.yaw += (-b.z).slide(up).signed_angle_to(way.slide(up), up)
	boot.ui.controls.pitch = clampf(atan2(way.dot(up), way.slide(up).length()), -1.4, 1.4)


func _where() -> String:
	var s: Dictionary = Game.local_state()
	return ("" if _door.is_empty() else "door %s " % _door["name"]) + "%s at %s, marker %s, offered %s, holds %s, %d to go by, still %.1f, speed %.0f" % [boot.ui.state.context, Game.true_place(boot.camera.global_position), _lead().get("name", "none") + " %.1f m" % _lead().get("distance", 0.0), boot.hands.use.get("text", "nothing"), s["person"].get("carrying") if s["person"] is Dictionary else null, _path.size(), _still, s.get("ship", {}).get("speed", 0.0) if s.get("ship") is Dictionary else 0.0]


func _ask(a: Array) -> void:
	Game.request(TryList.ask(a))
	await _wait(0.4)


func _hold(key: Key, on: bool) -> void:
	if down.get(key, false) != on:
		down[key] = on
		boot._press(key, on)


func _tap(key: Key, after := 0.2) -> void:
	_hold(KEY_W, false)
	boot._press(key, true)
	await _wait(0.12)
	boot._press(key, false)
	await _wait(after)


func _button(which: MouseButton, on: bool) -> void:
	var e := InputEventMouseButton.new()
	e.button_index = which
	e.pressed = on
	Input.parse_input_event(e)


func _let_go() -> void:
	for key: Key in down:
		_hold(key, false)
	_button(MOUSE_BUTTON_LEFT, false)


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await boot.get_tree().process_frame
	return done.call()


func _wait(seconds: float) -> void:
	await boot.get_tree().create_timer(seconds).timeout

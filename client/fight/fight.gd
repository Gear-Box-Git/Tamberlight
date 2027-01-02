class_name Fight
extends Node
## Fighting on foot, injuries and the law, as this player sees them. Does nothing until the server
## says something about fighting, which it only does when that is switched on.
##
## The server decides every shot and wound. The one thing guessed here is the player's own gun going
## off, so that it answers the trigger at once; the shot itself is still the server's.

const REACH := 2.2
## A string of shots ends after this long without one, seconds.
const STRING := 0.35
## What is left of the kick of a gun that lies on something, as on the server.
const RESTED_KICK := 0.6
## Most degrees that being hit throws the view.
const FLINCH := 2.2
## Longest wait for the server to confirm a shot that was shown early, seconds.
const OWED_FOR := 0.6
const LET_GO_HOLD := 1.5
## Screens that show a counter or a locker, and are kept up to date from the server.
const COUNTERS := ["shelf", "suit_locker", "workbench"]
const HELPLESS := ["Down", "Pressing", "Still"]
const NO_HANDS := {"raised": 0.0, "aimed": 0.0, "sway": 0.0, "cone": 0.0, "heat": 0.0, "loaded": 0, "spare": 0, "jammed": false, "reloading": false, "winded": 0.0, "rested": false}

var _me := -1
var on := false
var kit := {"guns": [], "in_hand": null, "worn": [], "blade": null, "thrown": [], "dressings": 0, "supplies": 0, "weight_kg": 0.0, "limit_kg": 0.0}
## What is in reach besides, as the server last said: see `PileCard`.
var near: Array = []
var hands := NO_HANDS.duplicate()
var hurt := {"bleeding": [false, false, false, false, false, false], "blood": 1.0, "blur": 0.0, "can_run": true, "left": null}
var record := {}
var area := {}
## {"left": seconds, "block", "dug": []} in the Hale mine.
var watch: MineWatch
var prison := {}
var wrongs: Array = []
## While stopped: {"ship": name of the patrol ship that did it, "" for somebody on foot, "by", "why", "seconds", "fine", "left", "sent": seconds until it may be answered again}.
var stopped := {}
## For a marshal on shift: id of someone near to why they may be stopped.
var suspects := {}
## For a marshal on shift: call id to {"crime", "by", "area", "left"}.
var calls := {}
## Who the server last said is wanted, and when, in seconds since the game started.
var wanted: Array = []
var wanted_at := 0.0
## {"work", "seconds", "gone"} while something takes time.
var doing := {}
## Seconds until waking, or -1.
var wakes_in := -1.0
## Which round to load next, and which thing to throw.
var round_kind := "Standard"
var throw_kind := ""
## 0 to 1, for the view.
var aimed := 0.0
var scoped := 0.0 ## the same, once the eye is at the glass of a scope. Never from over the shoulder.
var letting_go := 0.0

var ui: UiRoot
var people: FightPeople
var fx: FightFx
var hud: FightHud
var lane: FiringRange
var _camera: Camera3D
var _entities: Node3D
var _spec := {}
var _spec_of := ""
var _held := false
var _since := INF
var _burst := 0
var _owed: Array[float] = []
var _push := Vector2.ZERO
var _settle := 0.0
var _string := 0 ## shots one after another
var _last_shot := 0.0
var _pressing := false
var _shelf := {}
var _scars: Variant = null
var _tried_at := {} ## the counter that a gun was taken to the range from
var _from_bench := false ## and it was on the workbench there
var _let_go_first := false ## the trigger was pressed while stopped, and does nothing until let go


func _init(root: UiRoot, entities: Node3D, camera: Camera3D) -> void:
	ui = root
	if ui != null: # there is none in some tests
		ui.suits_asked.connect(func(there: Dictionary) -> void:
			var browse := {"type": "Fight", "value": {"type": "Browse"}.merged(there)}
			sent(browse)
			ui.link.request(browse))
	_entities = entities
	_camera = camera
	process_priority = -50 # after Game has moved everyone, before the rigs are posed
	people = FightPeople.new(entities)
	fx = FightFx.new(entities, people)
	hud = FightHud.new(self)
	watch = MineWatch.new(self, entities)
	lane = FiringRange.new(entities)
	lane.arrived.connect(_face)


func _ready() -> void:
	add_child(people)
	add_child(fx)
	add_child(hud)
	add_child(watch)
	add_child(lane)
	Game.event.connect(_on_event)
	Game.despawned.connect(func(id: int) -> void:
		people.forget(id)
		suspects.erase(id))
	Game.connection_lost.connect(func() -> void: stopped = {})
	Game.connected.connect(func(you: int) -> void:
		_forget()
		_me = you)
	Game.disconnected.connect(func(_why: String) -> void:
		_forget()
		_me = -1)


## What the server says again on joining must not be left over from before.
func _forget() -> void:
	on = false
	hands = NO_HANDS.duplicate()
	hurt = {"bleeding": [false, false, false, false, false, false], "blood": 1.0, "blur": 0.0, "can_run": true, "left": null}
	ui.state.take({"needs": {}})
	record = {}
	area = {}
	prison = {}
	watch.forget()
	wrongs = []
	stopped = {}
	suspects = {}
	calls = {}
	wanted = []
	near = []
	doing = {}
	wakes_in = -1.0
	_owed.clear()
	_pressing = false
	people.forget_all()
	fx.clear()
	lane.leave()
	_show()


## Asked many times a frame, so it is kept.
func me() -> int:
	return _me


func is_down() -> bool:
	return wakes_in >= 0.0 or people.how(me()) in HELPLESS


## Somebody of the law is waiting for an answer.
func is_stopped() -> bool:
	return not stopped.is_empty()


## A guard is answered standing up, and a patrol ship over the radio from any seat.
func can_answer() -> bool:
	return is_stopped() and (ui.state.context == "foot" or stopped["ship"] != "")


## What the player does about it. "GiveUp" is for someone wanted, and is the same as giving up at any time.
func answer(how: String) -> void:
	if not is_stopped() or stopped["sent"] > 0.0 or how not in answers().map(func(a: Dictionary) -> String: return a["how"] if a["off"] == "" else ""):
		return
	stopped["sent"] = 1.0
	if how != "GiveUp":
		ask({"type": "Answer", "how": how})
	elif people.how(me()) != "GivenUp":
		ask({"type": "GiveUp"})


func stopper() -> String:
	return FightWords.stopped_by(stopped["ship"] if stopped["ship"] != "" else ui.link.names.get(stopped["by"], ""))


## The ways to answer: [{"how", "action", "text", "off": why not, or ""}].
func answers() -> Array:
	if not is_stopped():
		return []
	var out := []
	var fine := int(stopped["fine"])
	var short: bool = ui.state.money != null and float(ui.state.money) < fine
	var add := func(how: String, action: String, off := "") -> void:
		var words: String = FightWords.ANSWERS[how]
		out.append({"how": how, "action": action, "text": words % UiWords.number(fine) if "%s" in words else words, "off": off})
	if stopped["why"] in ["Wanted", "Report"]:
		var broke_out: bool = record.get("crimes", []).any(func(c: Dictionary) -> bool: return c["crime"] == "PrisonBreak")
		add.call("PayOwed", "stop_pay", "you broke out" if broke_out else "nothing to pay" if fine <= 0 else "not enough money" if short else "")
		out[-1]["how"] = "Pay"
		add.call("GiveUp", "stop_talk")
	else:
		add.call("Pay" if fine > 0 else "Show", "stop_pay", "not enough money" if short else "")
		out[-1]["how"] = "Pay"
		add.call("Talk", "stop_talk")
		add.call("Hide", "stop_hide")
	add.call("Run", "stop_run")
	return out


## Where the open calls are, for the HUD. `feet` and `view` are the player's, `places` is `Game.thrown()`.
func calls_marked(feet: Vector3, view: Basis, places: Array) -> Array:
	if not on or calls.is_empty():
		return []
	var out := []
	var up := Game.transform_of(me()).basis.y
	for t: Dictionary in places:
		if t["kind"] != "call" or t["place"] == null or not calls.has(t["id"]):
			continue
		var to: Vector3 = t["place"] - feet
		var turn := rad_to_deg((-view.z).slide(up).signed_angle_to(to.slide(up), up))
		var mark: Dictionary = calls[t["id"]]
		var words: String = "%s's flare" % mark["flare"] if mark.has("flare") else FightWords.called(mark["crime"])
		out.append({"name": words, "position": t["place"], "distance": to.length(),
			"bearing": wrapf(ui.state.heading - turn, 0.0, 360.0), "tone": "attention", "goal": true})
	return out


func gun() -> Dictionary:
	var i: Variant = kit["in_hand"]
	return kit["guns"][i] if i != null and i < kit["guns"].size() else {}


func spec() -> Dictionary:
	var id: String = gun().get("id", "")
	var with := id + str(gun().get("parts", ""))
	if with != _spec_of:
		_spec_of = with
		_spec = Game.gun(id, PackedStringArray(gun()["parts"])) if id != "" else {}
	return _spec


## Rounds left as far as the player knows, counting shots the server has not yet heard of.
func loaded() -> int:
	return maxi(0, int(hands["loaded"]) - _owed.size())


func ask(action: Dictionary) -> void:
	ui.link.request({"type": "Fight", "value": action})


# Each frame


## Adds the gun to the player's input, and takes away what their body cannot do.
func foot(input: Dictionary, dt: float) -> Dictionary:
	if not on:
		return input
	_recoil(dt)
	if is_down():
		input.merge({"move_dir": Vector3.ZERO, "run": false, "jump": false, "gun": "Lowered", "trigger": false, "breath": false}, true)
		return input
	var trigger := ui.controls.strength("tool_use") > 0.5
	# No shot while stopped, and none from a button that was held as the stop ended.
	_let_go_first = trigger and (_let_go_first or is_stopped())
	trigger = trigger and not _let_go_first
	var aim := ui.controls.strength("tool_aim") > 0.5
	var armed := not gun().is_empty()
	var running: bool = input["run"] and (input["move_dir"] as Vector3).length() > 0.1 and not aim and not trigger
	var hold := "Lowered" if not armed or running else ("Aiming" if aim else "Ready")
	input["gun"] = hold
	input["trigger"] = trigger
	input["breath"] = hold == "Aiming" and ui.controls.strength("foot_run") > 0.5
	# The server says no to running too. Asking for it anyway would make the picture jerk back.
	if hold == "Aiming" or trigger and armed or not hurt["can_run"]:
		input["run"] = false
	people.mine(hold, hands.merged({"loaded": loaded()}, true), spec())
	_try_shot(trigger, hold, dt)
	return input


func _process(dt: float) -> void:
	if not on:
		# Looks earned by teaching are worn without any fighting too.
		people.step(dt, -1, [], _camera)
		return
	var state := Game.local_state()
	if not state.has("id"):
		return
	if wakes_in > 0.0:
		wakes_in = maxf(0.0, wakes_in - dt)
	if hurt["left"] != null:
		hurt["left"] = maxf(0.0, hurt["left"] - dt)
	if prison.get("left") != null:
		prison["left"] = maxf(0.0, prison["left"] - dt)
	if not doing.is_empty():
		doing["gone"] += dt
	_count_down(dt)
	if state["context"] == "foot" or is_down():
		_keys(state, dt)
	elif can_answer() and not ui.controls.blocked:
		_stop_keys()
	var limbs: Array = (state["own_person"] if state.get("own_person") is Dictionary else {}).get("limbs", [1, 1, 1, 1, 1, 1])
	people.step(dt, me(), limbs, _camera)
	aimed = people.aimed_of(me()) if state["context"] == "foot" else 0.0
	scoped = ScopeView.closeness_for(spec().get("zoom", 1.0), aimed) if people.from_the_eyes(me(), _camera) else 0.0
	people.scoped(me(), scoped > 0.0)
	_zoom()


func _count_down(dt: float) -> void:
	if is_stopped():
		stopped["left"] = maxf(0.0, stopped["left"] - dt)
		stopped["sent"] = maxf(0.0, stopped["sent"] - dt)
	for id: int in calls.keys():
		calls[id]["left"] -= dt
		if calls[id]["left"] <= 0.0:
			calls.erase(id)


func _stop_keys() -> void:
	if Input.is_action_just_pressed("stop_pay"):
		answer("Pay")
	elif Input.is_action_just_pressed("stop_talk"):
		answer("GiveUp" if stopped["why"] in ["Wanted", "Report"] else "Talk")
	elif Input.is_action_just_pressed("stop_hide"):
		answer("Hide")
	elif Input.is_action_just_pressed("stop_run"):
		answer("Run")


func _keys(state: Dictionary, dt: float) -> void:
	if is_down():
		var press := Input.is_action_pressed("mend") and wakes_in < 0.0
		if press != _pressing:
			_pressing = press
			ask({"type": "Press", "on": press})
		if wakes_in < 0.0 and Input.is_action_just_pressed("put_down"):
			ask({"type": "Flare"})
		letting_go = letting_go + dt if Input.is_action_pressed("use") and hurt["left"] != null else 0.0
		if letting_go > LET_GO_HOLD:
			letting_go = -INF
			ask({"type": "LetGo"})
		return
	_pressing = false
	letting_go = 0.0
	if is_stopped():
		# Before the crate is thought of: whoever carries one can answer too.
		_stop_keys()
	if state["person"].get("carrying") != null:
		return
	if Input.is_action_just_pressed("mend"):
		_mend(state)
	if is_stopped():
		return # no shot, throw, blow or change of gun while the law waits
	if Input.is_action_just_pressed("strap") and not gun().is_empty():
		ask({"type": "Clear"} if hands["jammed"] else {"type": "Reload", "round": round_kind})
	for i in kit["guns"].size():
		if [Input.is_action_just_pressed("gun_1"), Input.is_action_just_pressed("gun_2"), Input.is_action_just_pressed("gun_3")][i]:
			draw(-1 if in_hand() == i else i)
	if Input.is_action_just_pressed("gun_mode") and spec().get("modes", []).size() > 1:
		ask({"type": "NextMode"})
	if Input.is_action_just_pressed("put_down"):
		throw_it()
	if Input.is_action_just_pressed("strike"):
		var quiet: bool = kit["blade"] == null or Input.is_action_pressed("foot_down")
		ask({"type": "Strike", "alive": quiet})


func _mend(state: Dictionary) -> void:
	var leaking: bool = state.get("own_person") is Dictionary and state["own_person"].get("suit_leak", false)
	var bleeds: bool = hurt["bleeding"].has(true)
	if bleeds and kit["dressings"] == 0:
		ui.state.notice.emit("You have no dressings", "attention")
	elif bleeds:
		ask({"type": "Treat", "who": me()})
	elif leaking:
		ask({"type": "PatchSuit", "who": me()})


## What `ToolChoice` may take out besides tools.
func guns() -> Array:
	return kit["guns"] if on else []


## The place in `guns` of the one in hand, or -1.
func in_hand() -> int:
	return kit["in_hand"] if on and kit["in_hand"] != null else -1


## -1 puts it away.
func draw(which: int) -> void:
	ask({"type": "Draw", "gun": which if which >= 0 else null})


func throw_it() -> void:
	var has: Array = kit["thrown"].filter(func(t: Array) -> bool: return t[1] > 0)
	if has.is_empty():
		return
	if not has.any(func(t: Array) -> bool: return t[0] == throw_kind):
		throw_kind = has[0][0]
	# In the axes of what the player stands on, a little above where they look.
	var way := -_camera.global_basis.z + _camera.global_basis.y * 0.12
	ask({"type": "Throw", "kind": throw_kind, "dir": Game.way_from(me(), way)})


# The gun


func _try_shot(trigger: bool, hold: String, dt: float) -> void:
	_since += dt
	var now := Time.get_ticks_msec() / 1000.0
	while not _owed.is_empty() and now - _owed[0] > OWED_FOR:
		_owed.pop_front()
	var fresh := trigger and not _held
	_held = trigger
	var s := spec()
	if s.is_empty() or hold == "Lowered" or hands["raised"] < 0.9 or hands["jammed"] or hands["reloading"] or loaded() == 0 or hands["heat"] >= 0.95:
		_burst = 0
		return
	var mode: String = s["modes"][mini(gun()["mode"], s["modes"].size() - 1)]
	if fresh and mode == "Burst":
		_burst = s["burst"]
	var wants := fresh or (trigger and mode in ["Auto", "Hold"]) or _burst > 0
	if not wants or mode == "Charge" or _since < s["gap"]:
		return
	_since = 0.0
	_burst = maxi(0, _burst - 1)
	_owed.append(now)
	fx.fire(me(), s)
	_kick(s["kick"] * (RESTED_KICK if hands["rested"] else 1.0))


func _kick(degrees: float) -> void:
	var s := spec()
	var now := Time.get_ticks_msec() / 1000.0
	_string = _string + 1 if now - _last_shot < STRING else 0
	_last_shot = now
	# A long string climbs less and less, and walks from side to side instead.
	var on := clampf((_string - 4) / 8.0, 0.0, 1.0)
	var up := deg_to_rad(degrees) * lerpf(0.8, 0.55, aimed)
	var side: float = s.get("loose", 0.3) * (sin(_string * 0.8 + 0.5) * (0.35 + 0.65 * on) + randf_range(-0.35, 0.35))
	_push += Vector2(side * up, up * lerpf(1.0, 0.45, on))
	people.jolt(me(), degrees)


## Moves the view up at once and part of the way back down.
func _recoil(dt: float) -> void:
	if _push == Vector2.ZERO and _settle == 0.0:
		return
	var go := _push * (1.0 - exp(-dt / 0.03))
	_push -= go
	_settle += go.y * float(spec().get("back", 0.55))
	var back := _settle * (1.0 - exp(-dt / float(spec().get("settle_s", 0.22))))
	_settle -= back
	if absf(_settle) + _push.length() < 0.0001:
		_settle = 0.0
		_push = Vector2.ZERO
	ui.controls.yaw = wrapf(ui.controls.yaw + go.x, -PI, PI)
	ui.controls.pitch = clampf(ui.controls.pitch + go.y - back, -UiControls.LOOK_LIMIT, UiControls.LOOK_LIMIT)


func _zoom() -> void:
	var fov: float = UiSettings.shared().get_value("fov")
	var power: float = maxf(1.25, spec().get("zoom", 1.0))
	_camera.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(fov) / 2.0) / lerpf(1.0, power, aimed)))


# What is here to do


## Things to offer on `use`, in the shape `Hands` keeps them.
func things(feet: Vector3) -> Array:
	var out := []
	if not on:
		return out
	var mine := me()
	var say := func(at: Vector3, reach: float, text: String, action: Dictionary) -> void:
		out.append({"at": at, "reach": reach, "text": text, "action": {"type": "Fight", "value": action}})
	for id: int in _entities.people:
		if id == mine:
			continue
		var at: Vector3 = Game.transform_of(id).origin
		if at.distance_to(feet) > 15.0:
			continue
		var them := people.how(id)
		var name: String = ui.link.names.get(id, "them")
		var sought: bool = people.is_wanted(id) or suspects.has(id)
		if them in HELPLESS or them == "GivenUp":
			# Goods are searched for, not arrested for.
			if people.is_wanted(id) or suspects.get(id, "") in ["Wanted", "Report"]:
				say.call(at, REACH, "Bring in %s" % name, {"type": "Arrest", "who": id})
			elif them != "GivenUp":
				say.call(at, REACH, "Help %s" % name, {"type": "Treat", "who": id})
		elif not prison.is_empty() and prison.get("left") != null and ui.link.names.has(id) and not ui.link.names[id].begins_with("Warder "):
			say.call(at, REACH, "Give %s a minute of the time you worked off" % name, {"type": "Favour", "to": id, "seconds": 60})
		elif record.get("on_shift", false) and sought:
			say.call(at, 6.0, "Stop %s" % name, {"type": "Stop", "who": id})
	for id: int in _entities.packs:
		say.call(Game.transform_of(id).origin, REACH, "Take what %s left" % _entities.packs[id], {"type": "Search", "who": id})
	lane.door = {}
	for id: int in _entities.places:
		var place: Place = _entities.places[id]
		for p: Dictionary in place.points():
			var where: Vector3 = place.global_transform * Vector3(p["at"][0], p["at"][1], p["at"][2])
			if place.place == FiringRange.PLACE and p["name"].begins_with("term_lane_") and lane.lane in [-1, int(p["name"]) - 1]:
				if lane.lane < 0 and where.distance_to(feet) < p["radius"]:
					lane.door = {"target": id, "point": p["name"]}
				out.append({"at": where, "reach": p["radius"], "text": "Target and guns" if lane.lane >= 0 else FightWords.RANGE["term_lane"], "screen": "range"})
			var what := _point(place, id, p)
			if not what.is_empty():
				say.call(where, p["radius"], what[0], what[1])
	var ship := Game.ship_of(mine)
	if _entities.ships.has(ship):
		for t: Dictionary in _entities.ships[ship].data.raw.get("terms", []):
			if t["name"].begins_with("term_med"):
				var text := "Stock the sick bay and lie down" if kit["supplies"] > 0 else "Lie down and mend"
				say.call(Game.transform_of(ship) * (t["pos"] + t["faces"] * 1.1 - Vector3.UP), t["reach"] + 0.3, text, {"type": "Rest", "target": ship, "point": t["name"]})
		if ui.state.needs.get("on", false):
			_offer_meal(ship, say)
	return out


func _offer_meal(ship: int, say: Callable) -> void:
	var raw: Dictionary = _entities.ships[ship].data.raw
	var at: Transform3D = Game.transform_of(ship)
	var stoves: Array = raw.get("terms", []).filter(func(t: Dictionary) -> bool: return t["name"] in FightWords.STOVES)
	for t: Dictionary in stoves:
		say.call(at * (t["pos"] + t["faces"] * 0.6 - Vector3.UP), t["reach"] + 0.3, "Cook and eat", {"type": "Eat", "target": ship, "point": t["name"]})
	if not stoves.is_empty():
		return
	for name: String in FightWords.TABLES:
		for r: Dictionary in raw.get("rooms", []):
			if r["name"] == name:
				var middle: Vector3 = (r["min"] + r["max"]) / 2.0
				say.call(at * Vector3(middle.x, r["min"].y, middle.z), 1.8, "Eat a hot meal", {"type": "Eat", "target": ship, "point": name})
				return


func _point(place: Place, id: int, p: Dictionary) -> Array:
	var name: String = p["name"]
	var there := {"target": id, "point": name}
	if FightWords.SHELVES.has(name) and name != "term_outfitter": # that one opens with the clothes, which lead to the suits
		return [FightWords.SHELVES[name][0], {"type": "Browse"}.merged(there)]
	if name == "way_range":
		return [FightWords.RANGE[name], {"type": "Range", "gun": null}.merged(there)]
	if name == "way_shop":
		return [FightWords.RANGE[name], {"type": "LeaveRange"}]
	if name in FightWords.STOVES and ui.state.needs.get("on", false):
		return ["Eat a hot meal, %d credits" % FightWords.MEAL_PRICE, {"type": "Eat"}.merged(there)]
	if name.begins_with("bed_"):
		return ["Lie down and mend", {"type": "Rest"}.merged(there)]
	if place.place == "hale_prison" and not prison.is_empty():
		var words: String = FightWords.LABOUR.get(name.get_slice("_", 0), "")
		if words != "":
			return [words, {"type": "Labour"}.merged(there)]
	return []


## `Hands` was asked to send this. Remembers which counter it was, for the screen that follows.
func sent(action: Dictionary) -> void:
	var a: Variant = action.get("value")
	if action.get("type") == "Fight" and a is Dictionary and a["type"] == "Browse":
		_shelf = {"target": a["target"], "point": a["point"]}


## What the buttons do now, put before what `Hands` offers.
func prompts(rest: Array) -> Array:
	if not on or ui.state.context != "foot" and not (is_down() and ui.state.context in ["pilot", "gunner"]):
		return rest
	if wakes_in >= 0.0:
		return []
	if is_down():
		if hurt["left"] == null:
			return []
		return [{"action": "mend", "text": "Press the wound", "hold": true}, {"action": "put_down", "text": "Light a flare"},
			{"action": "talk", "text": "Talk", "hold": true}, {"action": "use", "text": "Let go", "hold": true}]
	var out := rest.duplicate()
	if hurt["bleeding"].has(true):
		out.append({"action": "mend", "text": "Dress the wound", "off": "" if kit["dressings"] > 0 else "no dressings"})
	elif ui.state.person.get("suit_leak", false):
		out.append({"action": "mend", "text": "Patch the suit"})
	if not gun().is_empty():
		if hands["jammed"]:
			out.append({"action": "strap", "text": "Clear the jam"})
		elif loaded() == 0 and hands["spare"] > 0:
			out.append({"action": "strap", "text": "Reload"})
	if is_stopped():
		return out.filter(func(p: Dictionary) -> bool: return p.get("action") not in ["put_down", "strap", "tool_use", "tool_head", "gun_mode", "strike"])
	return out


# What the server says


func _on_event(event: Dictionary) -> void:
	# Looks earned by teaching come from the social side, with or without fighting on foot.
	if event["type"] == "Wears":
		people.show_looks(event["who"], event["looks"])
	if event["type"] != "Fight":
		return
	on = true
	var e: Dictionary = event["value"]
	var mine := me()
	match e["type"]:
		"Kit":
			kit = e
			if gun().is_empty():
				_owed.clear()
			elif lane.lane >= 0:
				lane.holds(gun()["name"])
			if ui.screen_name in COUNTERS and not _shelf.is_empty():
				ask({"type": "Browse"}.merged(_shelf))
		"Near":
			near = e["piles"]
		"Hands":
			hands = e
		"Hurt":
			hurt = e
		"Needs":
			ui.state.take({"needs": e})
		"Doing":
			doing = {} if e["work"] == null else {"work": e["work"], "seconds": e["seconds"], "gone": 0.0}
		"Died":
			wakes_in = e["wakes_in"]
			stopped = {}
			ui.close_all()
		"Bed":
			var left: Variant = e["left"]
			if left != null:
				ui.state.notice.emit("Supplies here for %d more to wake, of %d" % [left[0], left[1]] if left[0] > 0 else "No medical supplies here. Nobody can wake in this bed", "" if left[0] > 0 else "attention")
		"Woke":
			wakes_in = -1.0
			ui.state.notice.emit("You wake in %s" % e["place"], "")
		"Shelf":
			ui.state.take({"shelf": {"rows": e["rows"], "stored": e["stored"]}.merged(_shelf)})
			if not ui.screen_name in COUNTERS:
				var suits: bool = _shelf.get("point") in FightWords.SUITS or e["rows"].any(func(r: Dictionary) -> bool: return r["kind"] == "armour")
				ui.open("suit_locker" if suits else "shelf")
				if _from_bench:
					_from_bench = false
					ui.open("workbench")
		"Range":
			_to_range(-1 if e["lane"] == null else int(e["lane"]))
		"Record":
			var news := FightWords.record_news(record, e)
			if news[0] != "":
				ui.state.notice.emit(news[0], news[1])
			record = e
			if not e["on_shift"]:
				# Nothing more is said of these to someone off duty.
				suspects = {}
				for k: int in calls.keys():
					if not calls[k].has("flare"):
						calls.erase(k)
		"Lent":
			ui.state.notice.emit("Your %s stands ready on pad %d" % [e["model"], int(e["pad"]) + 1], "good")
		"Favour":
			ui.state.notice.emit("%s gave you %s of their time" % [ui.link.names.get(e["by"], "Another inmate"), FightWords.minutes(e["seconds"])], "good")
		"Warning":
			ui.state.notice.emit("Careful. Hurting people here is a crime", "attention")
		"Stopped":
			var ship: Array = ui.state.combat.get("contacts", []).filter(func(c: Dictionary) -> bool: return c["id"] == e["by"])
			stopped = {"ship": "" if ship.is_empty() else ship[0]["name"], "by": e["by"], "why": e["why"], "seconds": float(e["seconds"]), "fine": e["fine"], "left": float(e["seconds"]), "sent": 0.6} # the keys are those of the guns: whoever was just drawing one has not answered
			# The panel is not seen from a seat or behind a screen.
			if not can_answer() or ui.screen != null or (ui.slate != null and ui.slate.raised()):
				ui.state.notice.emit(stopper(), "danger")
		"StopOver":
			var why: String = stopped.get("why", "")
			stopped = {}
			var line := FightWords.stop_end(e["how"], why, people.how(mine) == "GivenUp")
			ui.state.notice.emit(line, "good" if e["how"] == "Waved" else "danger" if e["how"] in ["Caught", "Ran"] else "")
		"Suspect":
			if e["why"] == null:
				suspects.erase(e["who"])
			else:
				suspects[e["who"]] = e["why"]
		"Call":
			if not calls.has(e["id"]):
				ui.state.notice.emit(FightWords.call_in(e["crime"], e["by"], e["area"]), "attention")
			calls[e["id"]] = {"crime": e["crime"], "by": e["by"], "area": e["area"], "left": float(e["seconds"])}
		"Flare":
			calls[e["id"]] = {"flare": e["by"], "left": float(e["seconds"])}
			ui.state.notice.emit("%s lit a flare" % e["by"], "attention")
		"Answered":
			calls.erase(e["id"])
			ui.state.notice.emit("You got there. The call is answered", "good")
		"CalledUp":
			ui.state.notice.emit("%s is in lockdown. Marshal shifts there pay double" % e["area"], "attention")
		"WantedList":
			wanted = e["value"]
			wanted_at = Time.get_ticks_msec() / 1000.0
		"Freed":
			ui.state.notice.emit("Time served. You are back in %s, and your record is clean." % e["place"], "good")
		"Wronged":
			wrongs.append({"by": e["by"], "crime": e["crime"]})
			ui.state.notice.emit("%s hurt you. You can forgive it under Law" % e["by"], "attention")
		"Area":
			var before := area
			area = e
			if before.get("name") != e["name"] or before.get("threat") != e["threat"]:
				ui.state.notice.emit(FightWords.area(e), "attention" if e["threat"] in ["Crackdown", "Lockdown"] else "")
		"Prison":
			if e["left"] == null and not prison.is_empty():
				# Whoever broke out is wanted, which is told at about the same time. Time served says `Freed`.
				get_tree().create_timer(0.5).timeout.connect(func() -> void:
					if record.get("wanted", false):
						ui.state.notice.emit("You are out. They are looking for you", "attention"))
			prison = {} if e["left"] == null else {"left": float(e["left"]), "block": e["block"], "dug": e["dug"], "ore": float(e["ore"])}
			if prison.is_empty():
				watch.forget()
			else:
				stopped = {}
		"Watched", "Caught", "Draught", "Fast", "Lamps":
			watch.hear(e)
		"Gun":
			_gun_did(e["who"], e["what"], mine)
		"Shots":
			_shots(e, mine)
		"Struck":
			fx.struck(e["who"], e["limb"], e["plate"])
			if e["who"] == mine:
				hud.stung()
		"Hit":
			hud.landed(e["plate"], e["fell"])
			fx.found(e["plate"], e["fell"])
		"Stung":
			if e.get("place") != null:
				hud.stung_from(e["place"], e["hard"])
			var throw := deg_to_rad(FLINCH) * float(e["hard"])
			_push += Vector2(randf_range(-0.6, 0.6), randf_range(0.4, 1.0)) * throw
			people.jolt(mine, FLINCH * 2.0 * float(e["hard"]))
		"Shout":
			ui.state.said.emit({"who": ui.link.names.get(e["who"], ""), "text": FightWords.shout(e["what"], people.is_wanted(e["who"])), "kind": "speech"})
		"Swung":
			fx.swung(e["who"])
			people.jolt(e["who"], 6.0)
		"Thrown":
			fx.thrown(e)
		"Went":
			fx.went(e)
		"Holding":
			people.hold(e["who"], e["gun"], e["hold"])
		"Wearing":
			people.wear(e["who"], e["pieces"], GearLook.paint_from(e["paint"]), GearLook.number_from(e["paint"]))
			_scarred(e["who"], e["scars"], e["who"] == mine)
		"Slung":
			people.sling(e["who"], e["guns"])
		"Chest":
			people.chest(e["who"], e["loops"])
		"Fettle":
			if people.how(e["who"]) == "Up" and e["how"] in HELPLESS:
				fx.fell(e["who"])
			people.set_how(e["who"], e["how"])
			if e["who"] == mine and e["how"] in HELPLESS:
				doing = {} # the server says nothing more of work that a fall ended
		"Wanted":
			people.set_wanted(e["who"], e["wanted"])
	_show()


## Shots told of together are played as far apart as they were fired.
func _shots(e: Dictionary, mine: int) -> void:
	var who: int = e["who"]
	var burst: Dictionary = e["burst"]
	var gone := 0
	for s: Dictionary in burst["shots"]:
		if s["after"] > gone:
			await get_tree().create_timer((s["after"] - gone) / 30.0).timeout
			gone = s["after"]
		if who == mine and not _owed.is_empty():
			_owed.pop_front()
		else:
			fx.fire(who, people.spec_of(who))
			if who == mine:
				_kick(burst["kick"])
			else:
				people.jolt(who, burst["kick"])
		fx.paths(who, s.get("paths", []), people.spec_of(who))
		if who == mine:
			lane.shot(s.get("paths", []), people.spec_of(who).get("speed", 0.0))


func _face(way: Vector3) -> void:
	var up := Game.transform_of(me()).basis.y
	ui.controls.yaw = wrapf(ui.controls.yaw + (-_camera.global_basis.z).slide(up).signed_angle_to(way.slide(up), up), -PI, PI)
	ui.controls.pitch = 0.0


## Off to a lane, or with -1 back again, to the counter they left if there was one.
func _to_range(which: int) -> void:
	var was := lane.lane
	lane.take(which)
	if which >= 0:
		if was < 0:
			_tried_at = _shelf if ui.screen_name == "range" else {}
			_from_bench = ui.screen_name == "range" and "workbench" in ui._trail
			ui.state.notice.emit("This gun is only lent, and its rounds never run out", "")
		RangeScreen.trying = {}
		ui.close_all()
		if not gun().is_empty():
			lane.holds(gun()["name"])
		return
	if was >= 0 and not _tried_at.is_empty():
		_shelf = _tried_at
		_tried_at = {}
		await get_tree().create_timer(0.4).timeout # the server has them back at the counter by then
		ask({"type": "Browse"}.merged(_shelf))


## `_scars` is null until the server has told of the player's own, which is no news.
func _scarred(who: int, now: Array, me: bool) -> void:
	people.scar(who, now)
	if not me:
		return
	if _scars != null:
		if now.count(0) < _scars.count(0):
			ui.state.notice.emit("That wound leaves a scar. A clinic can remove it", "attention")
		elif now.count(0) > _scars.count(0):
			ui.state.notice.emit("Your scars are gone", "good")
	_scars = now


func _gun_did(who: int, what: Variant, mine: int) -> void:
	var name: String = what if what is String else what["type"]
	if who == mine and name == "LeverMoving" and not gun().is_empty():
		gun()["mode"] = int(what["value"])
		ui.state.notice.emit(FightWords.MODES.get(spec()["modes"][gun()["mode"]], ""), "")
	if who == mine and name == "Jammed":
		ui.state.notice.emit("Jammed", "danger")
	if who == mine and name == "NothingToLoad":
		if loaded() >= int(gun().get("capacity", 1)):
			ui.state.notice.emit("It is fully loaded", "")
		else:
			ui.state.notice.emit("No more rounds for this gun", "attention")
	people.gun_event(who, name, int(what["value"]) if what is Dictionary and what.get("value") is int else 0,
		what is Dictionary and what.get("from_pack", false), what is Dictionary and what.get("empty", false))
	fx.gun_sound(who, name)


## The wrist device reads all of this from the interface's own state.
func _show() -> void:
	ui.state.take({"fight": {} if not on else {
		"kit": kit, "near": near, "name": ui.link.names.get(me(), ""), "down": is_down(), "record": record, "wrongs": wrongs, "area": area, "wanted": wanted, "wanted_at": wanted_at, "stopped": is_stopped(), "round": round_kind, "throw": throw_kind, "person": _entities.body_of(me()),
		"given_up": people.how(me()) == "GivenUp", "bleeding": hurt["bleeding"].count(true), "blood": hurt["blood"], "act": act},
		"law": FightWords.law(record) if on else ""})


## Buttons on the wrist device come here. Most are requests; a few only change a choice.
func act(what: String, value: Variant = null) -> void:
	match what:
		"round": round_kind = value
		"throw": throw_kind = value
		"draw": ask({"type": "Draw", "gun": value})
		"forgive":
			ask({"type": "Forgive", "crime": value})
			wrongs = wrongs.filter(func(w: Dictionary) -> bool: return w["crime"] != value)
		"borrow": ask({"type": "Borrow", "model": value})
		"shift": ask({"type": "Shift", "on": value})
		_: ask({"type": what})
	_show()

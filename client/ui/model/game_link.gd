class_name UiGameLink
extends Node
## The only file that knows the shape of the Game node. Reads it into UiState and sends requests.
## `game` may be any object with the same methods, so tests use a fake.

var state: UiState
var game: Object
var names := {} ## EntityId -> person's name
var callsigns := {} ## the same for those who are heard by radio, and may never have been seen
var others := {} ## ids of people who are not players
var heard := {} ## id -> name of everyone heard on voice, until the game ends
## name -> ids the game was told to mute. By name, so that it holds when they come back under a new number.
var muted := {}
## Money sent and not answered yet: {"seq", "name", "amount", "since": ms}. Kept here, so that closing a
## screen cannot lead to paying twice: the server answers each request exactly once, even after a lost connection.
var paying := {}
var you := -1 ## our own body's EntityId
var me := -1 ## our own body
var ships := {} ## EntityId -> {"model", "state": the latest state_changed}
## Why the game last ended, as a plain sentence. Empty when the player chose to leave.
var last_reason := ""
var _why := {} ## by request number
var _paid: Array[int] = [0, 0] # in and out, not told of yet
var _paid_in := 0.0 # seconds until they are told
var _back := false # the server let us in again, but our body has not arrived yet

## Nearer than this to a body's middle, it is no moon but a station or a settlement.
const NOT_A_MOON := 50000.0
## Settlements in data/world/system.ron. Their own axes are +Y up and +Z north.
const SITES := [7]

## The numbers of data/world/system.ron.
const BODIES := {0: "a place in open space", 1: "Ondra", 2: "Oru", 3: "Sill", 4: "Hale", 5: "Corrin Ring", 6: "Corrin Ring", 7: "Vantry"}

## Steps done on foot, and the speed of a ship that is not going anywhere.
const ON_FOOT := ["Load", "Deliver", "Shop", "Seam", "Enter"]
const LEAVE_SEAT := "Leave your seat, then follow the marker."
const STANDING := 0.5
const TASK_BEGINS := 3000 ## ms
const LANDING_FINE := 250 ## as in data/jobs/new_player.ron, which a test compares
## Cleared this close to the pad, you are on it and leaving, not landing.
const ON_PAD := 300.0
## Seconds the hangar door takes, for towers that have one. The same as in corrin_hangar.
const DOOR_SECONDS := {"Corrin Ring": 14.0}
## Metres from the pad after which a ship that is leaving has left.
const LEFT := 3000.0
## Money that comes or goes this soon after a job ends, or after we asked for something, is for that. ms
const SAME_THING := 3000
const SPENT_ON := {"HailTower": "Tow and repair", "BringBack": "Fetched home", "Deal": "Trade", "Make": "Workshop", "Fight": "Shop", "Social": "Company", "Story": "Story",
	"Refit": "Parts for the ship", "Repair": "Dock repair", "Tow": "Tow"}
const LIMBS: Array[String] = ["head", "chest", "left_arm", "right_arm", "left_leg", "right_leg"]

signal ended(reason: String)
signal company_changed() ## what we know of our company is out of date
signal told(news: Dictionary) ## a story's people speak, or it ends. Whoever hears it calls `pass_on` if it has no better use for it
signal answered(refusal: String) ## to any request; empty when the server agreed
signal replied(seq: int, refusal: String) ## the same, with the number that `request` gave
signal money_answered(name: String, amount: int, refusal: String) ## to `send_money`

var _leaving: Variant = null # whether the clearance we hold is to leave, once we know
var _opening := 0 # when the hangar door began to open for us, in ms, or 0
var spot := Vector3.INF ## where our body is, in whatever it stands in
var _knocked := {} ## crates damaged in the last second: id to what is left
var _knocked_for := 0.0
var _lines: Array = [] # what people in a story still have to say, one after another
var _line_left := 0.0 # seconds until the next of them
var _held := -1 ## the ship our damper had hold of last
var _courses := {} ## courses asked for and not answered yet: request number to how
var _spoke := [[], 0] ## who was last written down and what they said, and when
var _spent_on := ["", 0] ## what we asked for last that costs money, and when, in ms
var _job_done := ["", 0] ## the job that ended last, and when
var _ended_jobs := {} ## jobs that were paid or given up, so their going needs no words
var _trips_due := 0 # when to ask again how far every place is, in ms


func _init(s: UiState = null) -> void:
	state = s


func attach(g: Object) -> void:
	game = g
	for pair in [["event", on_event], ["spawned", _on_spawned], ["despawned", _on_despawned],
			["state_changed", _on_state], ["replied", _on_reply], ["disconnected", _on_ended],
			["connection_lost", _on_lost], ["connected", _on_connected]]:
		if g.has_signal(pair[0]):
			g.connect(pair[0], pair[1])


func _process(dt: float) -> void:
	_tell_sums(dt)
	pull()
	_speak(dt)
	_tell_of_crates(dt)


## A crash hurts a whole hold in a moment, so its crates are counted and told of together.
func _tell_of_crates(dt: float) -> void:
	_knocked_for += dt
	if _knocked.is_empty() or _knocked_for < 1.0:
		return
	var worst: float = _knocked.values().min()
	var left := UiWords.percent(worst)
	state.notice.emit("A crate is damaged, %s left" % left if _knocked.size() == 1 else "%d crates are damaged, the worst has %s left" % [_knocked.size(), left],
		"danger" if worst < 0.5 else "attention")
	_knocked.clear()


func pull() -> void:
	if game != null and game.has_method("local_state"):
		var d: Variant = game.call("local_state")
		if d is Dictionary:
			if state.retrying:
				# Until our body is back, Game has nothing new, and says so with connected = false.
				if not _back or not d.get("connected", false):
					return
				state.take({"retrying": false})
				state.notice.emit("Connected again", "good")
			var now := translate(d)
			if now.get("context") in ["foot", "drive"]:
				now.erase("markers") # boot.gd adds its own to these
			state.take(now)


## How long and how much fuel to every place. Working it out takes a moment, so only for a map on screen.
func look_up_trips() -> void:
	if game == null or not game.has_method("trips") or Time.get_ticks_msec() < _trips_due:
		return
	_trips_due = Time.get_ticks_msec() + 2000
	if game.has_method("places"):
		state.take({"sites": game.call("places")})
	var found: Dictionary = game.call("trips")
	for id in found:
		if found[id].get("blocked", false):
			found[id].merge({"note": "Something is in the way from here. Fly round it first.", "note_tone": "attention"}, true)
	state.take({"places": found})


## One line at a time, each left long enough to read.
func _speak(dt: float) -> void:
	_line_left -= dt
	if _lines.is_empty() or _line_left > 0.0:
		return
	var l: Dictionary = _lines.pop_front()
	_line_left = UiSpeech.reading_time(l["text"]) * 0.8
	state.said.emit({"who": l["who"], "text": l["text"], "channel": "Radio", "kind": "speech"})


## Everything not said yet, for a conversation that takes it over.
func take_lines() -> Array:
	var left := _lines
	_lines = []
	return left


## Story news as subtitles and notices.
func pass_on(news: Dictionary) -> void:
	match news["type"]:
		"StoryTalk", "StoryHeard":
			_lines.append_array(news["lines"])
		"StoryFound":
			state.notice.emit(news["text"], "good")
		"StoryAgain":
			state.notice.emit(news["text"], "attention")
		"StoryEnded":
			state.notice.emit("%s is over. Read how it ended under Stories in the menu" % news["title"], "good")


func _on_lost() -> void:
	_back = false
	state.take({"retrying": true, "ping_ms": 0})


func _on_connected(id: int) -> void:
	_back = true
	you = id
	me = id
	state.take({"making": {}}) # the server says again what is open


func _on_spawned(id: int, info: Dictionary) -> void:
	var k := variant(info.get("kind"))
	if k[0] == "Person":
		names[id] = k[1]["name"]
		if not k[1].get("player", true):
			others[id] = true
		if muted.has(names[id]):
			_hush(id, names[id])
		if id == you:
			var own: Variant = k[1].get("look")
			state.take({"look": own if own is Dictionary else {}, "look_known": true})
			var on: Variant = k[1].get("outfit")
			state.take({"outfit": on if on is Dictionary else {}})
	elif k[0] == "Ship":
		ships[id] = {"model": k[1]["model"], "state": {}}


func _on_despawned(id: int) -> void:
	names.erase(id)
	others.erase(id)
	ships.erase(id)


func _on_state(id: int, now: Dictionary) -> void:
	if ships.has(id):
		ships[id]["state"] = now


func _on_reply(seq: int, refusal: String) -> void:
	answered.emit(refusal)
	replied.emit(seq, refusal)
	if not paying.is_empty() and seq == paying["seq"]:
		var sent := paying
		paying = {}
		money_answered.emit(sent["name"], sent["amount"], refusal)
	var why: Dictionary = _why.get(seq, {})
	_why.erase(seq)
	var how: String = _courses.get(seq, "")
	_courses.erase(seq)
	if refusal == "":
		return
	var words: String = why.get(refusal, UiWords.refusal(refusal))
	if how != "":
		words = "Only the pilot can set a course, from the pilot's seat" if state.context != "pilot" else UiWords.COURSE[how].get(refusal, words)
	elif refusal == "NoSpace" and state.prompts.any(func(p: Dictionary) -> bool: return str(p.get("text", "")).begins_with("Fill the ship's tank")):
		words = "The tank is full already"
	state.notice.emit(words, "attention")


func _on_ended(reason: String) -> void:
	last_reason = reason
	state.take({"retrying": false, "playing": [], "look": {}, "look_known": false, "outfit": {}, "wardrobe": {}, "counter": {}})
	_why.clear()
	names.clear()
	callsigns.clear()
	others.clear()
	heard.clear()
	muted.clear()
	paying = {}
	state.take({"muted": []})
	ships.clear()
	_lines.clear()
	ended.emit(reason)


## Turns what Game.local_state() gives into UiState fields. Anything Game states in our own
## keys wins; the rest is worked out from tl-core values and poses when they are there.
func translate(d: Dictionary) -> Dictionary:
	var out := d.duplicate()
	spot = _vector(d["pose"].get("pos")) if d.get("pose") is Dictionary else Vector3.INF
	# The step's hint tells a new player how, so it goes on the HUD under the step.
	if d.get("jobs") is Array and not d["jobs"].is_empty() and d.get("objective") is Dictionary \
			and d["objective"].get("title") == d["jobs"][0].get("title") and d["jobs"][0].get("hint", "") != "":
		out["objective"] = d["objective"].duplicate()
		out["objective"]["hint"] = d["jobs"][0]["hint"]
	# Down at the place, what comes next is on foot, and markers on foot do not show from the seat.
	if out.get("objective") is Dictionary and not out["objective"].is_empty() and state.context == "pilot" and d.get("jobs") is Array and not d["jobs"].is_empty() \
			and d["jobs"][0].get("goal", "") in ON_FOOT and not d.get("job_far", false) and float(state.ship.get("speed", 1.0)) < STANDING:
		out["objective"] = out["objective"].merged({"hint": LEAVE_SEAT}, true)
	# With nothing on, say what the test menu asked, or where work is. Boards are in Corrin's hall and its lodgings.
	var idle: bool = d.get("jobs") is Array and d["jobs"].is_empty() and d.get("objective", {}).is_empty()
	if not idle: # the one you had goes a moment after the task begins
		if Time.get_ticks_msec() - int(state.task.get("since", 0)) > TASK_BEGINS:
			state.task = {}
	elif not state.task.is_empty():
		out["objective"] = {"title": state.task["title"], "steps": [{"text": state.task["text"], "done": false}]}
	elif d.get("here", "corrin") == "corrin" and d.get("offers") is Array and d["offers"].any(func(o: Dictionary) -> bool: return o.get("guide", false)):
		out["objective"] = {"title": "Find work", "steps": [{"text": "Take a job from the job board", "done": false}],
			"hint": "There is one in Corrin's arrivals hall, and one up in the lodgings."}
	elif d.get("context") == "foot" and state.markers.any(func(m: Dictionary) -> bool: return m.get("idle", false)):
		out["objective"] = {"title": "", "steps": [{"text": "Find work at the job board", "done": false}]}
	if d.get("landing") is Dictionary:
		out["landing"] = _landing(d["landing"])
	if d.get("burn") is Dictionary and not d.has("route"):
		var to := str(d["burn"].get("to", d["wick"].get("to", "") if d.get("wick") is Dictionary else ""))
		out["route"] = UiMapView.id_of(to)
		if out["route"] == "" and to != "" and d.get("destination") is Dictionary:
			out["route"] = str(d["destination"].get("at", ""))
	if not d.get("wick") is Dictionary:
		out["wick"] = {} # this ship has no such drive
	if not d.get("damper") is Dictionary:
		out["damper"] = {}
	var raw: bool = d.has("pose") or d.get("ship_visible") is Dictionary or d.get("own_ship") is Dictionary
	if not d.has("context") and not d.has("pose"):
		out["context"] = "menu" # connected, but our body has not arrived yet
	if not raw:
		return out
	var given: Dictionary = d["ship"] if d.get("ship") is Dictionary else {}
	var body: Variant = d.get("person")
	if not d.has("context"):
		out["context"] = "pilot" if body is Dictionary and body.get("stance") == "Seated" else "foot"
	if body is Dictionary:
		var person: Dictionary = body.duplicate()
		if body.has("helmet_on"):
			person["helmet"] = body["helmet_on"]
		person.erase("carrying") # an EntityId, not a name
		if d.get("own_person") is Dictionary:
			person.merge(_own_body(d["own_person"]), true)
		out["person"] = person
	var aboard: int = game.call("ship_of", d["id"]) if game != null and game.has_method("ship_of") and d.has("id") else -1
	var view: Variant = d.get("pose")
	if ships.has(aboard):
		var now: Dictionary = ships[aboard]["state"]
		out["ship"] = _ship(ships[aboard]["model"], now, d.get("ship_visible"), d.get("own_ship"))
		out["ship"].merge(given, true)
		if out["context"] == "pilot" and now.has("pose"):
			view = now["pose"]
	elif d.get("ship_visible") is Dictionary or d.get("own_ship") is Dictionary:
		out["ship"] = _ship(str(given.get("model", "ship")), {}, d.get("ship_visible"), d.get("own_ship"))
		out["ship"].merge(given, true)
	else:
		out["ship"] = {}
	if view == null:
		return out
	var turn: Variant = attitude(view)
	if not d.has("heading_known"):
		out["heading_known"] = turn != null or d.has("heading")
	if turn != null and not d.has("heading"):
		out["heading"] = turn["heading"]
	return out


## Towers clear you to leave and to land in the same words, so tell them apart by where you were.
## Pads count from 0 in the game and from 1 on their signs.
func _landing(l: Dictionary) -> Dictionary:
	var out := l.duplicate()
	if l.get("pad") != null:
		out["pad"] = int(l["pad"]) + 1
	if l.get("state", "") == "leaving": # the game has told them apart itself
		out["state"] = "cleared"
		_leaving = true
	elif l.get("state", "") != "cleared" or l.get("distance") == null:
		_leaving = null
		return out
	if l.has("leaving"): # at a dock it can tell
		_leaving = l["leaving"]
	if _leaving == null:
		_leaving = l["distance"] < ON_PAD
	if _leaving and l.get("distance", 0.0) > LEFT:
		return {}
	out["leaving"] = _leaving
	# The tower clears a ship to leave only once the door is fully open.
	if _leaving and DOOR_SECONDS.has(l.get("station")):
		out["door_s"] = 0.0
		if l.get("opening", false):
			if _opening == 0:
				_opening = Time.get_ticks_msec()
			out["door_s"] = maxf(1.0, DOOR_SECONDS[l["station"]] - (Time.get_ticks_msec() - _opening) / 1000.0)
	return out


## tl_core::PersonOwn in our words. Health is the worse of head and chest, the two you cannot do without.
static func _own_body(own: Dictionary) -> Dictionary:
	var limbs := {}
	for i in LIMBS.size():
		limbs[LIMBS[i]] = own["limbs"][i]
	return {"limbs": limbs, "health": minf(limbs["head"], limbs["chest"]), "air": own["air"],
		"outside": str(own["outside"]).to_lower(), "suit_leak": own["suit_leak"], "temperature": own["temperature"]}


static func _ship(model: String, now: Dictionary, seen: Variant, own: Variant) -> Dictionary:
	var ship := {"model": model, "name": model.capitalize()}
	var vis: Variant = seen if seen is Dictionary else now.get("ship")
	if vis is Dictionary:
		for k in ["mode", "throttle", "lift", "gear", "panels", "flaps", "skin_temp"]:
			if vis.has(k): ship[k] = vis[k]
	if now.has("speed"):
		ship["speed"] = now["speed"]
	# Game sends 0 for both until the world is joined up, so 0 of each means "not known".
	if float(now.get("height", 0.0)) != 0.0 or float(now.get("air_density", 0.0)) != 0.0:
		ship["height"] = now["height"]
	if now.has("pose"):
		var turn: Variant = attitude(now["pose"])
		if turn != null:
			ship["pitch"] = turn["pitch"]
			ship["roll"] = turn["roll"]
		var v := _vector(now.get("vel", {}).get("linear"))
		if v.length() > 1.0:
			var local := _turn(now["pose"]).inverse() * v
			ship["path"] = Vector2(rad_to_deg(atan2(local.x, -local.z)), rad_to_deg(atan2(local.y, Vector2(local.x, local.z).length())))
			if turn != null:
				ship["climb"] = v.dot(turn["up"])
	if own is Dictionary:
		var most := float(own.get("fuel_max", 0.0))
		if most > 0.0:
			ship["fuel"] = clampf(float(own.get("fuel", 0.0)) / most, 0, 1)
		ship["fuel_kg"] = own.get("fuel", 0.0)
		ship["reserve_kg"] = own.get("reserve", 0.0)
		ship["heat"] = own.get("heat", 0.0)
		ship["stalling"] = own.get("stalling", false)
	return ship


## Heading, pitch and roll in degrees of a pose measured from a body, whose north is +Y.
## Null in open space and at stations, where there is no up.
static func attitude(pose: Variant) -> Variant:
	if not (pose is Dictionary) or variant(pose.get("frame"))[0] != "Body":
		return null
	var up := _vector(pose.get("pos"))
	var pole := Vector3.UP
	if up.length() < NOT_A_MOON:
		var on: Variant = variant(pose["frame"])[1]
		if not int(on.get("value", -1) if on is Dictionary else on) in SITES:
			return null
		up = Vector3.UP
		pole = Vector3.BACK
	up = up.normalized()
	var north := pole - up * up.dot(pole)
	if north.length() < 0.001:
		return null
	north = north.normalized()
	var east := north.cross(up)
	var q := _turn(pose)
	var nose := q * Vector3.FORWARD
	var right := q * Vector3.RIGHT
	return {
		"up": up,
		"heading": fposmod(rad_to_deg(atan2(nose.dot(east), nose.dot(north))), 360.0),
		"pitch": rad_to_deg(asin(clampf(nose.dot(up), -1, 1))),
		"roll": rad_to_deg(atan2(right.dot(up), (q * Vector3.UP).dot(up))),
	}


static func _vector(v: Variant) -> Vector3:
	if v is Vector3: return v
	return Vector3(v[0], v[1], v[2]) if v is Array and v.size() == 3 else Vector3.ZERO


static func _turn(pose: Dictionary) -> Quaternion:
	var r: Variant = pose.get("rot")
	if r is Quaternion: return r
	return Quaternion(r[0], r[1], r[2], r[3]).normalized() if r is Array and r.size() == 4 else Quaternion.IDENTITY


## Plots a burn ("set_course") or a crossing ("set_crossing"); an empty place gives it up. False when
## the game cannot do it.
func set_course(place: String, how: String) -> bool:
	if game == null or not game.has_method(how):
		return false
	var seq: Variant = game.call(how, place)
	if seq is int and seq >= 0:
		_courses[seq] = how
	return true


## Turns the damper of the ship we fly on or off. A refusal comes back as a notice.
func set_damper(on: bool) -> void:
	if game != null and game.has_method("set_damper"):
		var seq := int(game.call("set_damper", on))
		if seq >= 0:
			_why[seq] = UiWords.DAMPER


## Marks a place without a course to it, for when none can be plotted yet.
func head_for(place: String) -> bool:
	return game != null and game.has_method("head_for") and game.call("head_for", place)


## `action` is a tl_core::msg::Action with its name under "type": {"type": "AcceptJob", "offer": 3}.
## `why` has better words than the usual ones for some refusals: {"NotAllowed": "Land first."}.
## The number the reply will carry, or -1 if it was not sent.
func request(action: Dictionary, why := {}) -> int:
	if state.retrying:
		state.notice.emit("Wait until the connection is back.", "attention")
	elif game != null and game.has_method("request"):
		if action.get("type") == "AbandonJob":
			_ended_jobs[action["job"]] = true
		_note_cost(action)
		var seq: Variant = game.call("request", action)
		if why.is_empty() and action.get("type") == "HailTower":
			why = {"NoSpace": UiWords.TOO_BIG[UiWords.TOWER_OF.get(action["station"], "port")]}
		elif why.is_empty() and action.get("type") in ["AcceptJob", "AbandonJob"]:
			why = UiWords.JOB_ASKS
		if not why.is_empty():
			_why[seq] = why
		return int(seq) if seq != null else 0
	else:
		state.notice.emit("You are not connected to a game.", "attention")
	return -1


## The same for the guns and systems of the ship we are in: an `Ask` from crates/tl-combat.
func ship_order(ask: Dictionary, why := {}) -> int:
	if state.retrying:
		state.notice.emit("Wait until the connection is back.", "attention")
	elif game != null and game.has_method("ship_order"):
		_note_cost(ask)
		var seq := int(game.call("ship_order", ask))
		if seq >= 0 and not why.is_empty():
			_why[seq] = why
		return seq
	else:
		state.notice.emit("You are not connected to a game.", "attention")
	return -1


func _note_cost(action: Dictionary) -> void:
	var what: String = SPENT_ON.get(action.get("type"), "")
	if str(action.get("point", "")).begins_with("term_fuel"):
		what = "Fuel"
	elif action.get("type") == "Say" and str(action.get("text", "")).begins_with("/tow"):
		what = "Tow"
	if what != "":
		_spent_on = [what, Time.get_ticks_msec()]


## What a payment was for, as near as we can tell, for the list of them.
func _paid_for(amount: int) -> String:
	var fits := func(what: Array) -> bool: return what[0] != "" and Time.get_ticks_msec() - what[1] < SAME_THING
	if amount == -LANDING_FINE and state.context == "pilot":
		return "Fine for landing without asking"
	if amount >= 0 and fits.call(_job_done):
		return _job_done[0]
	if fits.call(_spent_on):
		return _spent_on[0] if state.here == "" or state.place == "" else "%s, %s" % [_spent_on[0], state.place]
	return "Payment" if amount >= 0 else "Cost"


## Stops or lets through one person's voice, until you leave the game.
func mute(name: String, on: bool) -> void:
	if on:
		muted.get_or_add(name, [])
		for known: Dictionary in [names, heard, callsigns]:
			for id: int in known:
				if known[id] == name and id != me:
					_hush(id, name)
	else:
		for id: int in muted.get(name, []):
			_tell_mute(id, false)
		muted.erase(name)
	state.take({"muted": muted.keys()})


func _hush(id: int, name: String) -> void:
	if not id in muted[name]:
		muted[name].append(id)
	_tell_mute(id, true) # every time: the game forgets on a new connection


func _tell_mute(id: int, on: bool) -> void:
	if game != null and game.has_method("mute_person"):
		game.call("mute_person", id, on)


## Gives money to somebody close by. False while one payment still waits for its answer.
func send_money(to: int, amount: int) -> bool:
	if not paying.is_empty():
		return false
	var name: String = names.get(to, "Someone")
	var seq := request({"type": "Deal", "value": {"type": "Pay", "to": to, "amount": amount}}, UiWords.PAY)
	if seq < 0:
		return false
	_spent_on = ["Sent to %s" % name, Time.get_ticks_msec()]
	paying = {"seq": seq, "name": name, "amount": amount, "since": Time.get_ticks_msec()}
	return true


## Marks for the party where we stand. False when there is nothing to mark.
func mark_here() -> bool:
	return game != null and game.has_method("mark_here") and int(game.call("mark_here", "")) >= 0


func say(text: String, channel: Variant = "Nearby") -> void:
	var clean := text.strip_edges().left(240)
	if clean != "":
		request({"type": "Say", "channel": channel, "text": clean}, {"Busy": "Not so fast. Wait a moment before you write on the radio again.", "NotAllowed": "You are not on that channel."})


## What to call somebody we hear or read.
func name_of(body: int) -> String:
	return names.get(body, callsigns.get(body, _mate(body)))


## Six crates sold at once are six payments but one piece of news, so those that come together are added up.
func _tell_paid(amount: int) -> void:
	_paid[0 if amount >= 0 else 1] += absi(amount)
	_paid_in = 0.3


func _tell_sums(dt: float) -> void:
	_paid_in -= dt
	if _paid_in > 0.0:
		return
	if _paid[0] > 0:
		state.notice.emit("%s paid to you" % UiWords.credits(_paid[0]), "good")
	if _paid[1] > 0:
		state.notice.emit("%s taken" % UiWords.credits(_paid[1]), "")
	_paid = [0, 0]


## Someone in our party who is too far away to see.
func _mate(body: int) -> String:
	for p: Dictionary in state.social.get("parties", []):
		for m: Dictionary in p["members"]:
			if m.get("body") != null and int(m["body"]) == body:
				return m["name"]
	return "Someone"


## Reads a Rust enum value in either form: {"type": "Paid", ...} or {"Paid": {...}} or "Landed".
## Returns [name, fields].
static func variant(v: Variant) -> Array:
	if v is Dictionary and not v.is_empty():
		if v.has("type"):
			return [str(v["type"]), v]
		var k: Variant = v.keys()[0]
		return [str(k), v[k]]
	return [str(v), {}]


## A job that ran out or lost its cargo is just missing from the next list, so say that it is gone.
func _miss_jobs(active: Array) -> void:
	var held := active.map(func(c: Dictionary) -> int: return int(c["id"]))
	for j in state.jobs:
		if not int(j["id"]) in held and not _ended_jobs.has(j["id"]) and state.connected:
			_ended_jobs[j["id"]] = true
			state.notice.emit("Job over without pay: %s" % j.get("title", ""), "danger")


## A tl_core::msg::ToClient or GameEvent as a dictionary.
func on_event(e: Variant) -> void:
	if not (e is Dictionary) or e.is_empty():
		return
	var read := variant(e)
	var b: Variant = read[1]
	match read[0]:
		"Event":
			on_event(b.get("event", b) if b is Dictionary and str(b.get("type", "")) == "Event" else b)
		"Reply":
			var r := variant(b.get("result"))
			if r[0] == "Err":
				var why: Variant = r[1]
				if why is Dictionary:
					why = why.get("error", why.get("value", ""))
				state.notice.emit(UiWords.refusal(str(why)), "attention")
		"Spawn":
			var k := variant(b.get("kind"))
			if k[0] == "Person":
				names[b["id"]] = k[1]["name"]
		"Said":
			var line := {"who": name_of(int(b["who"])), "text": str(b["text"]), "channel": b["channel"], "kind": "speech" if b.get("spoken", false) else "chat"}
			# Someone who talked aloud and by radio at once is written down for both.
			var same: bool = line["kind"] == "speech" and _spoke[0] == [line["who"], line["text"]] and Time.get_ticks_msec() - _spoke[1] < 2000
			_spoke = [[line["who"], line["text"]], Time.get_ticks_msec()]
			if not same:
				state.said.emit(line)
		"OnAir":
			callsigns[int(b["who"])] = str(b["name"])
			if muted.has(str(b["name"])):
				_hush(int(b["who"]), str(b["name"]))
		"Speech": # a guide or character line, already looked up
			state.said.emit({"who": str(b.get("who", "")), "text": str(b.get("text", "")), "channel": "Radio", "kind": "speech"})
		"EventsBegun":
			for title: String in b["titles"]:
				state.notice.emit("%s. Read about it under News on your wrist device" % title, "")
		"Counted":
			state.notice.emit("%s: %s" % [b["title"], b["so_far"]], "good")
		"Jobs":
			_miss_jobs(b.get("active", []))
			if b.has("balance"):
				state.take({"money": b["balance"]})
		"Here":
			state.take({"playing": b["players"]})
			if int(b["about"]) == you:
				state.take({"player_name": str(b["name"])})
			else:
				state.notice.emit(UiWords.came(b), "")
		"Back":
			var news := UiWords.back(variant(b["value"]))
			state.notice.emit(news[0], news[1])
		"Ships":
			var v := variant(b["value"])
			if v[0] == "Yours":
				state.take({"fleet": v[1]})
			var news := UiShipsScreen.news(v)
			if not news.is_empty():
				state.notice.emit(news[0], news[1])
		"Tower":
			var at := int(b.get("station", 5))
			_leaving = null
			_opening = 0
			state.said.emit({"who": UiWords.tower_name(at), "text": UiWords.tower(at, b["line"]), "channel": "Radio", "kind": "speech"})
		"Make":
			state.take({"making": Making.heard(state.making, b["value"])})
			var words := Making.notice(b["value"])
			if not words.is_empty():
				state.notice.emit(words[0], words[1])
		"StoryTalk", "StoryHeard", "StoryFound", "StoryAgain", "StoryEnded":
			if told.has_connections():
				told.emit(b)
			else:
				pass_on(b)
		"Asked":
			state.notice.emit("%s %s. See Friends and party in the menu." % [b["by"], UiWords.ASKED.get(b["what"], "asks you something")], "")
		"Lesson":
			var words := UiWords.lesson(b["value"])
			state.notice.emit(words[0], words[1])
		"Loan":
			var words := UiWords.loan(b["value"])
			state.notice.emit(words[0], words[1])
		"War": # {"type": "Told", ...}
			var words := UiWarWords.told(b["value"])
			state.notice.emit(words[0], words[1])
		"Look":
			if int(b.get("who", -2)) == you and b.get("look") is Dictionary:
				state.take({"look": b["look"], "look_known": true})
		"Clothes":
			if int(b.get("who", -2)) == you and b.get("outfit") is Dictionary:
				state.take({"outfit": b["outfit"]})
		"Wardrobe":
			state.take({"wardrobe": {"owned": b["owned"], "rows": b["rows"]}})
		"CrewSaid": # from another copy of the world, so there is no body to know them by
			state.said.emit({"who": str(b["by"]), "text": str(b["text"]), "channel": "Party", "kind": "chat"})
		"FirmSaid":
			state.said.emit({"who": str(b["by"]), "text": str(b["text"]), "channel": "Company", "kind": "chat"})
		"Called":
			var words := UiWords.called(b["waiting"])
			state.notice.emit(words[0], words[1])
		"CompanyChanged":
			company_changed.emit()
		"Suit":
			var news: Array = UiWords.SUIT.get(variant(b.get("news", b.get("value")))[0], [])
			if not news.is_empty():
				state.notice.emit(news[0], news[1])
		"Wick":
			if int(b["ship"]) == _held and UiWords.DAMPED.has(b["news"]):
				state.notice.emit(UiWords.DAMPED[b["news"]][0], UiWords.DAMPED[b["news"]][1])
				_held = -1
		"Damping":
			if b["on"] != null:
				_held = int(b["on"]) # kept when our nose slips off her: her news is ours still
		"EmberRead":
			state.notice.emit("This ember leads to %s" % BODIES.get(int(b["to"]), "a place not on your map"), "")
		"SwapAsked":
			state.notice.emit("%s would like to trade. Walk up to them to answer." % names.get(int(b["by"]), "Someone"), "")
		"SwapOver":
			state.notice.emit("The trade is done" if b["done"] else "The trade was called off", "good" if b["done"] else "")
		"Paid":
			state.take({"money": b["balance"]})
			var log: Array = state.money_log.duplicate()
			log.push_front({"text": _paid_for(b["amount"]), "amount": b["amount"], "when": state.clock})
			state.take({"money_log": log.slice(0, 50)})
			if b["amount"] == -LANDING_FINE and state.context == "pilot":
				state.notice.emit("250 credits taken. That is the tower's fine for landing without asking", "attention")
				return
			_tell_paid(b["amount"])
		"JobChanged":
			if b["done"]:
				_ended_jobs[b["job"]] = true
				for j: Dictionary in state.jobs:
					if int(j["id"]) == int(b["job"]):
						_job_done = [str(j.get("title", "")), Time.get_ticks_msec()]
				state.notice.emit("Job finished", "good")
			# A job just taken comes with nothing but its number, and a finished one opens others.
			if b["done"] or not state.jobs.any(func(j: Dictionary) -> bool: return j["id"] == b["job"]):
				request({"type": "ListJobs"})
		"JobLost":
			if b["why"] != "GivenUp" and not _ended_jobs.has(b["job"]):
				for j: Dictionary in state.jobs:
					if int(j["id"]) == int(b["job"]):
						state.notice.emit("%s is over. %s" % [j.get("title", ""), UiWords.JOB_LOST.get(b["why"], "")], "danger")
			_ended_jobs[b["job"]] = true
		"CrateDamaged":
			if _knocked.is_empty():
				_knocked_for = 0.0
			_knocked[b["id"]] = float(b["condition"])

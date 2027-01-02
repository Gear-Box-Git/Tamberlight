class_name ToolChoice
extends RefCounted
## What the player has out, a head of the hand tool or a gun, and what to do with the tool on what is
## in front of them. One button goes through what is of use here, and a second turns the tool to any of
## its heads. The server decides what the tool does.

## Those that come with trade, in the order the button goes through them.
const HEADS := ["Cutter", "Drill"]
## All of them, in the order round the drum. The last three open with trade.
const DRUM := ["Beam", "Patch", "Scan", "Cutter", "Drill", "Med"]
const FREE := 3
const NAMES := {"Beam": "beam", "Cutter": "cutter", "Drill": "drill", "Scan": "scanner", "Patch": "sealer", "Med": "medical head"}
## What each does at a point of a job.
const DEEDS := {"Beam": "Lift it", "Cutter": "Cut it", "Drill": "Take a sample", "Scan": "Scan it", "Patch": "Seal it", "Med": "Treat them"}
## As in crates/tl-server/src/mining.rs.
const REACH := 2.6
const ACROSS := 0.7

## "" with the tool put away.
var head := ""
## The `Fight`, or null. Not typed, because the tests load this before there is a Game.
var guns: Node
## There are animals in sight, which the scanner reads.
var wild := false
## The head that suits what the player looks at, or "". See `ToolRoot.suits`.
var front := ""
## The `ToolRoot`, or null. Not typed, for the same reason.
var news: Node
## There is work for a tool here, so tools come before guns.
var _work_here := false


## `tool` and `trigger` of `FootInput`. Call once a frame.
func input(me: Dictionary, pressed := Input.is_action_just_pressed, held := Input.is_action_pressed) -> Dictionary:
	if pressed.call("tool_head") and _free(me) and not (guns != null and (guns.is_down() or guns.is_stopped())):
		_take_out(_next(me))
	elif head != "" and _can_hold(me) and pressed.call("gun_mode"):
		head = _turned(me)
	if not _can_hold(me) or _gun() >= 0:
		return {"tool": null, "trigger": false}
	var stopped: bool = guns != null and guns.is_stopped()
	return {"tool": head if head != "" else null, "trigger": head != "" and not stopped and held.call("tool_use")}


func prompts(me: Dictionary, seams: Array, camera: Transform3D) -> Array:
	_work_here = false
	_show(null, "")
	if not _can_hold(me):
		return []
	var rock := _aimed_at(seams, camera)
	var out := []
	var wanted := _wanted_at(me, camera)
	_show(rock, wanted)
	_work_here = rock != null or wanted != "" or front != ""
	if wanted != "" and head == wanted:
		out = [_use(DEEDS[head])]
	elif rock != null and head in HEADS:
		out = _work(rock)
	elif wild and head == "Scan" and _aim().get("on") == null:
		out = [_use("Scan an animal")]
	elif head in ToolWords.NOTHING:
		out = [_general(me)]
	if _work_here or head != "":
		var after := _next(me)
		out.append({"action": "tool_head", "text": _name(after)})
		if head != "" and rock == null and wanted == "" and not _beaming(me) and _turned(me) != after:
			out.append({"action": "gun_mode", "text": "Turn to the " + NAMES[_turned(me)]})
	return out


## With a crate in the beam, letting go is what there is to do.
func _general(me: Dictionary) -> Dictionary:
	if _beaming(me):
		return {"action": "tool_use", "text": "Let go to set it down", "off": ""}
	var deed := ToolWords.deed(head, _aim(), me.get("id", -1))
	return _use(deed[0], deed[1])


## For the gauge round the point that the tool is on.
func _show(rock: SeamRock, wanted: String) -> void:
	if news != null:
		news.rock = rock
		news.wanted = wanted


func _aim() -> Dictionary:
	return news.aim if news != null else {}


func _beaming(me: Dictionary) -> bool:
	return news != null and news.beams.has(me.get("id", -1))


## The next head round the drum, whatever is in front.
func _turned(me: Dictionary) -> String:
	var open: bool = me.get("deals", {}).get("open", false)
	var all := DRUM.filter(func(h: String) -> bool: return open or DRUM.find(h) < FREE or h in _heads(me))
	return all[(all.find(head) + 1) % all.size()]


func _work(rock: SeamRock) -> Array:
	var state := rock.state
	if state["gone"]:
		return [_use("Work the rock", "nothing left in it for %d min, try another" % rock.minutes_left())]
	var ore := rock.lode
	# Once it is tested, one knows what it is and what heat it wants.
	var known: bool = state["tested"] != null
	var what: String = "the " + (ore["name"] if known else "rock")
	# Rock that is not ready is too hot rather than too cold above the middle of what it wants.
	var hot: bool = state["heat"] >= (ore["low"] + ore["high"]) / 2.0 and not state["ready"]
	if head == "Cutter":
		# It cools while you change tools and drill, so hot enough is a little more than it takes to crack.
		if hot:
			return [_use("Warm " + what, "too hot, let it cool")]
		if state["ready"] and state["heat"] >= ore["enough"]:
			if not known or state.get("scorched", false) or state.get("held", false):
				return [_use("Warm " + what, "hot enough to crack")]
			return [_use("Warm it more for a clean break")]
		return [_use("Warm " + what)]
	if not known:
		return [_use("Test the rock")]
	if state["ready"]:
		return [_use("Crack " + what)]
	return [_use("Crack " + what, "too hot, let it cool" if hot else ore["asks"])]


static func _use(text: String, off := "") -> Dictionary:
	return {"action": "tool_use", "text": text, "hold": true, "off": off}


func _gun() -> int:
	return guns.in_hand() if guns != null else -1


func _name(what: String) -> String:
	if what == "":
		return "Put the tool away" if _gun() < 0 else "Put the gun away"
	if what.begins_with("gun:"):
		return "Take out the " + guns.guns()[int(what.trim_prefix("gun:"))]["name"]
	return "Take out the " + NAMES[what]


func _take_out(what: String) -> void:
	var empty := head == "" and _gun() < 0
	var gun := int(what.trim_prefix("gun:")) if what.begins_with("gun:") else -1
	head = what if gun < 0 else ""
	if gun != _gun():
		guns.draw(gun)
	elif what == "" and empty and guns != null and guns.on:
		guns.ui.state.notice.emit("You are carrying no gun", "attention")


## What comes after what is out now. "" is empty hands, and guns are `gun:0` and so on.
func _next(me: Dictionary) -> String:
	var tools := _heads(me) if _can_hold(me) else []
	var armed := range(guns.guns().size() if guns != null else 0).map(func(i: int) -> String: return "gun:%d" % i)
	var all: Array = tools + armed if _work_here else armed + tools
	var i := all.find("gun:%d" % _gun() if _gun() >= 0 else head) + 1
	if i == 0 and head != "": # one that only the second button gives
		return front
	return all[i] if i < all.size() else ""


## The head that a job asks for comes first, then the one that suits what is in front. Others that are of no
## use are left out, but one there is always.
func _heads(me: Dictionary) -> Array:
	var heads: Array = HEADS.duplicate() if me.get("deals", {}).get("open", false) else []
	if front != "":
		heads.erase(front)
		heads.push_front(front)
	for m: Dictionary in me.get("marks", []):
		if m["next"] and m["tool"] != null:
			heads.erase(m["tool"])
			heads.push_front(m["tool"])
	if wild and "Scan" not in heads:
		heads.append("Scan")
	return heads if not heads.is_empty() else ["Scan"]


## The tool for the next point of a job, if that is in front of the camera and near enough. As in
## marks.rs on the server.
static func _wanted_at(me: Dictionary, camera: Transform3D) -> String:
	for m: Dictionary in me.get("marks", []):
		var to: Vector3 = m["aim"] - camera.origin
		if m["next"] and m["tool"] != null and to.length() < m["radius"] and to.normalized().dot(-camera.basis.z) > 0.9:
			return m["tool"]
	return ""


## On foot with nothing in their arms.
static func _free(me: Dictionary) -> bool:
	var body: Variant = me.get("person")
	return me.get("context") == "foot" and body is Dictionary and body.get("carrying") == null and body.get("stance") != "Seated"


## Everybody has the tool from the first day. Both hands must be free.
func _can_hold(me: Dictionary) -> bool:
	return _free(me)


## The seam in front of the camera, worked out or not.
static func _aimed_at(seams: Array, camera: Transform3D) -> SeamRock:
	var best := 2.0 * ACROSS
	var out: SeamRock = null
	for s: SeamRock in seams:
		var to := s.global_position - camera.origin
		var along := to.dot(-camera.basis.z)
		var miss := (to + camera.basis.z * along).length()
		if along <= 0.0 or to.length() >= REACH or miss >= ACROSS:
			continue
		# One that still has something in it comes first.
		miss += ACROSS if s.state["gone"] else 0.0
		if miss < best:
			best = miss
			out = s
	return out

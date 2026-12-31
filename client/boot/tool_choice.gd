class_name ToolChoice
extends RefCounted
## Which head of the hand tool the player has out, and what to do with it on the rock in front of
## them. The server decides what the tool does.

## Those that do something so far, in the order the button goes through them.
const HEADS := ["Cutter", "Drill"]
const NAMES := {"Cutter": "cutter", "Drill": "drill", "Scan": "scanner", "Patch": "sealer", "Med": "medical head"}
## What each does at a point of a job.
const DEEDS := {"Cutter": "Cut it", "Drill": "Take a sample", "Scan": "Scan it", "Patch": "Seal it", "Med": "Treat them"}
## As in crates/tl-server/src/mining.rs.
const REACH := 2.6
const ACROSS := 0.7
## Above this, rock that is not ready is too hot rather than too cold.
const HOT := 0.75

## "" with the tool put away.
var head := ""


## `tool` and `trigger` of `FootInput`. Call once a frame.
func input(me: Dictionary, pressed := Input.is_action_just_pressed, held := Input.is_action_pressed) -> Dictionary:
	if not _can_hold(me):
		return {"tool": null, "trigger": false}
	if pressed.call("tool_head"):
		head = _next(me)
	return {"tool": head if head != "" else null, "trigger": head != "" and held.call("tool_use")}


func prompts(me: Dictionary, seams: Array, camera: Transform3D) -> Array:
	if not _can_hold(me):
		return []
	var rock := _aimed_at(seams, camera)
	var out := []
	var wanted := _wanted_at(me, camera)
	if wanted != "" and head == wanted:
		out = [_use(DEEDS[head])]
	elif rock != null and head in HEADS:
		out = _work(rock.state)
	if rock != null or wanted != "" or head != "":
		var after := _next(me)
		out.append({"action": "tool_head", "text": "Put the tool away" if after == "" else "Take out the " + NAMES[after]})
	return out


func _work(state: Dictionary) -> Array:
	var hot: bool = state["heat"] >= HOT and not state["ready"]
	if head == "Cutter":
		if hot or state["ready"]:
			return [_use("Warm the rock", "too hot, let it cool" if hot else "hot enough to crack")]
		return [_use("Warm the rock")]
	if state["tested"] == null:
		return [_use("Test the rock")]
	if state["ready"]:
		return [_use("Crack the rock")]
	return [_use("Crack the rock", "too hot, let it cool" if hot else "warm it with the cutter first")]


static func _use(text: String, off := "") -> Dictionary:
	return {"action": "tool_use", "text": text, "hold": true, "off": off}


## The head that a job asks for comes first. The others that are of no use are left out.
func _next(me: Dictionary) -> String:
	var heads: Array = HEADS.duplicate() if me.get("deals", {}).get("open", false) else []
	for m: Dictionary in me.get("marks", []):
		if m["next"] and m["tool"] != null:
			heads.erase(m["tool"])
			heads.push_front(m["tool"])
	var i := heads.find(head) + 1
	return heads[i] if i < heads.size() else ""


## The tool for the next point of a job, if that is in front of the camera and near enough. As in
## marks.rs on the server.
static func _wanted_at(me: Dictionary, camera: Transform3D) -> String:
	for m: Dictionary in me.get("marks", []):
		var to: Vector3 = m["position"] - camera.origin
		if m["next"] and m["tool"] != null and to.length() < m["radius"] and to.normalized().dot(-camera.basis.z) > 0.9:
			return m["tool"]
	return ""


## Seams come with shops and trade, and jobs and stories bring their own work. Both hands must be free.
static func _can_hold(me: Dictionary) -> bool:
	var body: Variant = me.get("person")
	var work: bool = me.get("deals", {}).get("open", false) or me.get("marks", []).any(func(m: Dictionary) -> bool: return m["next"] and m["tool"] != null)
	return me.get("context") == "foot" and work and body is Dictionary \
		and body.get("carrying") == null and body.get("stance") != "Seated"


static func _aimed_at(seams: Array, camera: Transform3D) -> SeamRock:
	var best := ACROSS
	var out: SeamRock = null
	for s: SeamRock in seams:
		var to := s.global_position - camera.origin
		var along := to.dot(-camera.basis.z)
		var miss := (to + camera.basis.z * along).length()
		if not s.state["gone"] and along > 0.0 and to.length() < REACH and miss < best:
			best = miss
			out = s
	return out

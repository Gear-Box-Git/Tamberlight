class_name ToolChoice
extends RefCounted
## Which head of the hand tool the player has out, and what to do with it on the rock in front of
## them. The server decides what the tool does.

## Those that do something so far, in the order the button goes through them.
const HEADS := ["Cutter", "Drill"]
const NAMES := {"Cutter": "cutter", "Drill": "drill", "Scan": "scanner"}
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
	var scan := _scan_at(me, camera)
	if scan and head == "Scan":
		out = [_use("Scan it")]
	elif rock != null and head in HEADS:
		out = _work(rock.state)
	if rock != null or scan or head != "":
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


## The scanner comes first while a job asks for it, and is left out otherwise.
func _next(me: Dictionary) -> String:
	var heads := (["Scan"] if me.get("marks", []).any(func(m: Dictionary) -> bool: return m["scan"]) else []) + HEADS
	var i := heads.find(head) + 1
	return heads[i] if i < heads.size() else ""


## Whether the next thing to scan is in front of the camera and near enough. As in marks.rs on the server.
static func _scan_at(me: Dictionary, camera: Transform3D) -> bool:
	return me.get("marks", []).any(func(m: Dictionary) -> bool:
		var to: Vector3 = m["position"] - camera.origin
		return m["next"] and m["scan"] and to.length() < m["radius"] and to.normalized().dot(-camera.basis.z) > 0.9)


## Seams come with shops and trade, and both hands must be free.
static func _can_hold(me: Dictionary) -> bool:
	var body: Variant = me.get("person")
	return me.get("context") == "foot" and me.get("deals", {}).get("open", false) and body is Dictionary \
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

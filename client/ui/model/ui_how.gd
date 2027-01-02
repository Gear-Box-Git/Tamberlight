class_name UiHow
extends RefCounted
## With which button the step in hand is done, and where the tool for it is. A job's own hint says what to
## do and where; this comes under it, and is worked out, so that no job can leave it out.

## Heads of the hand tool, as in tl-core, and what players call them.
const TOOLS := {"Cutter": "cutter", "Drill": "drill", "Scan": "scanner", "Patch": "sealer", "Med": "medical head"}
## {action} becomes the player's own button for it.
const ONE := "You carry the %s already: it is a head of your hand tool. {tool_head} takes it out, and holding {tool_use} works it."
const BOTH := "You carry both already: they are heads of your hand tool. {tool_head} changes from one to the other, and holding {tool_use} works it."
const FULL := "Your hands are full. {put_down} puts down what you carry. Then {tool_head} takes out the %s."
const SEATED := "{leave_seat} leaves the seat."
## By what the step wants, as `goal` of a job says.
const SITTING := {
	"Clearance": "{tower} calls the tower.",
	"Leave": "{tower} calls the tower.",
	"Burn": "{wrist} opens the map, and {panels} opens the heat panels.",
	"Air": "{panels} opens and shuts the heat panels.",
	"Land": "{tower} calls the tower, {gear} puts the gear down, and {autoland} lands for you.",
}
const STANDING := {
	"Load": "{use} picks a crate up, {put_down} puts it down, and {strap} straps it down aboard.",
	"Deliver": "{use} picks a crate up, and {put_down} puts it down.",
	"Shop": "{use} opens the job board, where Buy and sell is, or a shop's counter. {put_down} puts down a crate you carry.",
}


## The head of the hand tool that the next step wants, or "". `me` is `Game.local_state()`.
static func tool(me: Dictionary) -> String:
	for m: Dictionary in me.get("marks", []):
		if m.get("next", false) and m.get("tool") != null:
			return m["tool"]
	# A story you follow comes before a job.
	if not me.get("errand", {}).is_empty() or me.get("jobs", []).is_empty() or me.get("job_far", false):
		return ""
	var head: Variant = me["jobs"][0].get("tool")
	return head if head != null else ""


## For the step on the HUD, with the actions still in brackets. "" where there is nothing to add.
static func of(me: Dictionary) -> String:
	var head := tool(me)
	var context: String = me.get("context", "")
	if head != "":
		if context == "pilot":
			return ""
		var body: Variant = me.get("person")
		if body is Dictionary and body.get("carrying") != null:
			return FULL % TOOLS[head]
		return BOTH if head in ["Cutter", "Drill"] and _cracks(me) else ONE % TOOLS[head]
	if not me.get("errand", {}).is_empty() or me.get("jobs", []).is_empty():
		return ""
	var words: Dictionary = SITTING if context == "pilot" else STANDING if context == "foot" else {}
	return words.get(me["jobs"][0].get("goal", ""), "")


## Rock is warmed with one head and cracked with the other.
static func _cracks(me: Dictionary) -> bool:
	if me.get("jobs", []).is_empty() or me["jobs"][0].get("goal", "") != "Seam":
		return false
	var wants: Variant = me["jobs"][0].get("wants")
	return wants is Array and wants[0] == "Crack"


## The buttons as they are set on what the player holds.
static func said(words: String, device: String) -> String:
	var keys := {}
	for part: String in words.split("{").slice(1):
		var action := part.get_slice("}", 0)
		keys[action] = UiBindings.shared().glyph(action, device)
	return words.format(keys)

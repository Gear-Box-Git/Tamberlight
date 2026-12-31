class_name UiWords
extends RefCounted
## Plain words and number formats. All player-facing wording that is not on a fixed label.

const REFUSALS := {
	"TooFar": "You are too far away.",
	"Busy": "Someone else is using that.",
	"NotAllowed": "You are not allowed to do that.",
	"NotEnoughMoney": "You do not have enough credits.",
	"NoSpace": "There is no room there.",
	"Gone": "That is no longer here.",
	"Invalid": "That did not work.",
}
const OUTSIDE := {
	"safe": ["Outside air is safe", ""], "thin": ["Outside air is thin", "attention"],
	"none": ["No air outside", "attention"], "bad": ["Outside air is poisonous", "danger"],
}
const MODES := {"Work": "Space", "Travel": "Travel", "Air": "Air"}


static func refusal(why: String) -> String:
	return REFUSALS.get(why, REFUSALS["Invalid"])


## `line` is a tl_core TowerLine, such as "Landed" or {"type": "Cleared", "pad": 14}.
static func tower(line: Variant) -> String:
	var v := UiGameLink.variant(line)
	match v[0]:
		"Cleared": return "You are cleared to land on pad %d. Follow the lights." % int(v[1]["pad"])
		"Queue":
			var n := int(v[1]["place"])
			return "Please hold. You are next." if n <= 1 else "Please hold. You are number %d in the queue." % n
		"TooFast": return "You are too fast. Slow down."
		"Landed": return "Good landing. Welcome in."
	return ""


static func number(n: float) -> String:
	var s := str(absi(roundi(n)))
	var out := ""
	while s.length() > 3:
		out = "," + s.right(3) + out
		s = s.left(-3)
	return ("-" if roundi(n) < 0 else "") + s + out


static func distance(m: float) -> String:
	if m < 1000.0: return "%d m" % roundi(m)
	if m < 9950.0: return "%.1f km" % (m / 1000.0)
	return "%s km" % number(m / 1000.0)


## [number, unit]
static func speed(mps: float) -> Array:
	if absf(mps) < 9999.5: return [number(mps), "m/s"]
	return ["%.1f" % (mps / 1000.0) if absf(mps) < 99950.0 else number(mps / 1000.0), "km/s"]


static func height(m: float) -> Array:
	if m < 9999.5: return [number(m), "m above ground"]
	return [number(m / 1000.0), "km above ground"]


static func percent(v: float) -> String:
	return "%d%%" % roundi(v * 100.0)


static func time_left(seconds: float) -> String:
	var s := maxi(0, ceili(seconds))
	return "%d s" % s if s < 60 else "%d:%02d" % [s / 60, s % 60]


static func minutes(m: float) -> String:
	return "%d min" % roundi(m) if m < 90.0 else "%.1f h" % (m / 60.0)


static func compass(deg: int) -> String:
	return {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}.get(posmod(deg, 360), str(posmod(deg, 360)))

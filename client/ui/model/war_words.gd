class_name UiWarWords
## What a war between companies means, in words for someone who has never seen one.


## [words, tone] for news of a war. `news` has `war`, `them` and `what`.
static func told(news: Dictionary) -> Array:
	var what: Variant = news["what"]
	var kind: String = what["type"] if what is Dictionary else str(what)
	var them: String = news["them"]
	match kind:
		"Offered": return ["%s challenge your company to a war. Read the terms under Company wars" % them, ""]
		"Changed": return ["%s want other terms for the war. Read them under Company wars" % them, ""]
		"Refused": return ["There will be no war with %s. They said no, or took their offer back" % them, ""]
		"Signed": return ["War with %s is agreed. Nobody may fire for another %s" % [them, span(what["starts_in"])], ""]
		"StartsIn": return ["The war with %s starts in %s" % [them, span(what["seconds"])], ""]
		"Begun": return ["The war with %s has begun. You and they may fire on each other now" % them, "attention"]
		"EndsIn": return ["The war with %s ends in %s" % [them, span(what["seconds"])], ""]
		"Joined": return ["%s fights for %s now" % [what["who"], "your side" if what["yours"] else them], "" if what["yours"] else "attention"]
		"Runs": return ["You are at war with %s. You and they may fire on each other" % them, "attention"]
		"Won": return ["Your side won the war with %s. The stakes are in the company's bank and store" % them, "good"]
		"Lost": return ["Your side lost the war with %s. What you staked is theirs" % them, "attention"]
		"Draw": return ["The war with %s ended in a draw. Each side has its stake back" % them, ""]
	return ["", ""]


static func kind(goal: Variant) -> String:
	return goal["type"] if goal is Dictionary else str(goal)


static func goal_name(goal: Variant) -> String:
	return {"HoldPlace": "Hold a place", "SinkCargo": "Destroy cargo", "TakeStation": "Take a place"}.get(kind(goal), "")


## `place` is its name.
static func goal_about(goal: Variant, place: String) -> String:
	match kind(goal):
		"HoldPlace": return "Be at %s while nobody from the other side is there. Each full minute is a point, and the side with more points at the end wins." % place
		"TakeStation": return "Keep %s for %s without a break. Somebody of your side has to be there all that time, and nobody of theirs. The first to do it wins at once." % [place, UiWords.crates(int(goal["hours"]), "hour")]
	return "Destroy their ships while there is cargo aboard. Each kilogram is a point, and the side with more points at the end wins."


## "3 h", "25 min"
static func span(seconds: float) -> String:
	if seconds < 60.0: return "a minute"
	if seconds < 5400.0: return UiWords.crates(ceili(seconds / 60.0), "minute")
	return UiWords.crates(roundi(seconds / 3600.0), "hour") if seconds < 172800.0 else UiWords.crates(roundi(seconds / 86400.0), "day")


static func phase(card: Dictionary) -> String:
	var p: Dictionary = card["phase"]
	match p["type"]:
		"Offered": return "Waits for %s answer, for another %s" % ["your" if p["yours"] else "their", span(p["lapses_in"])]
		"Notice": return "Starts in %s" % span(p["starts_in"])
	return "Going on, ends in %s" % span(p["ends_in"])


## What one side puts up.
static func stake(s: Dictionary, ships: Array) -> String:
	var parts: Array = []
	if int(s["credits"]) > 0:
		parts.append("%s credits" % UiWords.number(int(s["credits"])))
	for id: Variant in s["ships"]:
		parts.append("a " + model(ships, id))
	return UiWords.list(parts) if not parts.is_empty() else "Nothing"


static func model(ships: Array, id: Variant) -> String:
	for s: Dictionary in ships:
		if str(s["ship"]) == str(id):
			return UiShipsScreen.title_of(s["model"])
	return "ship"

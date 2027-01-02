class_name UiShipsScreen
extends UiDealScreen
## Your ships: where each one is, what becomes of one that was destroyed, and having one brought to the port you are at. The server flies it
## in and sets the price; this only shows and asks.

const LOOK_S := 4.0 ## how often to ask again while one is on its way
const WHY_NOT := {
	"Here": "It stands at this port. If it is in a hangar, take any lift.",
	"NoPort": "A ship can be brought to Corrin Ring or Vantry. Go to one of them first.",
	"TooLarge": "Nothing here is big enough for it.",
	"Aboard": "Someone is aboard. It can come once they are out.",
	"Full": "There is no hangar or pad free here. Try again in a little while.",
}
const TITLES := {"stoat_crew": "Crew Stoat", "tern_cargo": "Cargo Tern", "tern_medical": "Medical Tern", "tern_escort": "Escort Tern"}

var chosen := "" ## item id of the ship
var pump := {} ## the request that fills its tank, when opened at a ship desk

var sure := false ## the next press gives up what is not insured

var _since := 0.0


func _init() -> void:
	verb = "Ships"
	part_shown = "fleet"


func first_ask() -> void:
	ask("List")


func ships() -> Array:
	return state.fleet.get("ships", [])


## A ship by its model, as signs and papers write it.
static func title_of(model: String) -> String:
	return TITLES.get(model, model.capitalize())


## A tl_core ShipAt, after "It is". `port` is the station you are at, or null.
static func where(at: Variant, port: Variant = null) -> String:
	var v := UiGameLink.variant(at)
	if v[0] == "Store":
		var station := int(v[1]["station"])
		return "In the store here" if port != null and int(port) == station else "In the store at " + UiGameLink.BODIES.get(station, "an outpost")
	if v[0] == "Pad":
		return "At " + UiGameLink.BODIES.get(int(v[1]["station"]), "an outpost")
	var near: String = UiGameLink.BODIES.get(int(v[1].get("body", 0)), "an outpost")
	return ("On %s" if v[0] == "Near" and int(v[1]["body"]) in [2, 3, 4] else "Near %s" if v[0] == "Near" else "In space near %s") % near


func explain(words: String) -> String:
	match UiWords.REFUSALS.find_key(words):
		"TooFar": return WHY_NOT["NoPort"]
		"NoSpace": return WHY_NOT["Full"]
		"Busy" when _chosen_lost(): return "It is not ready yet. Look again in a moment."
		"Busy": return "It cannot be done now. Look again."
		"Gone": return "That ship is not yours any more."
	return words


func _process(dt: float) -> void:
	super(dt)
	_since += dt
	if _since > LOOK_S:
		_since = 0.0
		if not waiting and ships().any(func(s: Dictionary) -> bool: return UiGameLink.variant(s["call"])[0] in ["Waiting", "Queued", "Landing", "Lost"]):
			link.request({"type": "Ships", "value": "List"})


func fill_lists() -> void:
	_title.text = "Your ships"
	var port: Variant = state.fleet.get("port")
	_sub.text = "You are at %s" % UiGameLink.BODIES.get(int(port), "a port") if port != null else "You are not at a port"
	group_row("Ships", ships().size(), true, func() -> void: pass)
	group_row("Map", -1, false, func() -> void: go.emit("map"))
	if ships().is_empty():
		_rows.add_child(UiKit.wrapped("Looking for your ships." if waiting else (answer if answer != "" else "You have no ship."), "Quiet"))
	elif not ships().any(func(s: Dictionary) -> bool: return str(s["ship"]) == chosen):
		chosen = str(ships()[0]["ship"])
	for s: Dictionary in ships():
		var key := str(s["ship"])
		var lost: bool = UiGameLink.variant(s["call"])[0] == "Lost"
		list_row(key, title_of(s["model"]), line_of(s, state.fleet.get("port")), [] if lost else [["hull", UiWords.percent(s["hull"])], ["fuel", UiWords.percent(s["fuel"])]], key == chosen,
			func() -> void:
				chosen = key
				sure = false)


## One line on where a ship is or what it is doing, from a tl_core ShipCard.
static func line_of(s: Dictionary, port: Variant) -> String:
	var call := UiGameLink.variant(s["call"])
	match call[0]:
		"Waiting": return "On its way to you"
		"Queued": return "%s in line for a hangar" % UiWords.ordinal(int(call[1]["place"]))
		"Landing": return "Coming in to land"
		"Lost": return "Destroyed. Ready for you" if int(call[1]["seconds"]) <= 0 else "Destroyed. Another in %s" % UiWords.time_left(call[1]["seconds"])
	return where(s["at"], port)


func fill_detail() -> void:
	for s: Dictionary in ships():
		if str(s["ship"]) == chosen:
			_ship(s)


func _ship(s: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(title_of(s["model"]), "Heading"))
	var port: Variant = state.fleet.get("port")
	var call := UiGameLink.variant(s["call"])
	if call[0] == "Lost":
		_lost(s, call[1])
		return
	var at := where(s["at"], port)
	_detail.add_child(UiKit.fact("Where", at))
	_detail.add_child(UiKit.fact("Crates aboard", str(int(s["crates"]))))
	_detail.add_child(UiKit.fact("Insured", UiYardScreen.COVER[s["cover"]][0]))
	_detail.add_child(UiKit.fact("Wait if destroyed", UiWords.wait(s["wait"])))
	var it: Variant = call[1]
	match call[0]:
		"Can":
			var fee := int(it["fee"])
			var below: bool = at == "In the store here"
			var cargo: String = ", and its cargo" if int(s["crates"]) > 0 and not it["unload"] else ""
			if it["mend"]:
				_detail.add_child(UiKit.wrapped("It cannot fly as it is. It is repaired and fuelled first, and then %s." % ("brought up into a hangar" if below else "flown here"), "Body"))
			elif below:
				_detail.add_child(UiKit.wrapped("It can be brought up into a hangar for you, with its fuel as it is%s." % cargo, "Body"))
			else:
				_detail.add_child(UiKit.wrapped("It can be flown here for you, with its fuel as it is%s." % cargo, "Body"))
			if it["unload"]:
				_detail.add_child(UiKit.wrapped("You cannot pay for the crates to come too. They are put down at %s, and are still yours." % where(s["at"]).trim_prefix("At ").trim_prefix("In the store at "), "Body"))
			if fee == 0:
				_detail.add_child(UiKit.fact("Costs", "Free"))
			_detail.add_child(UiKit.fact("Ready in about" if below else "In sight in about", "%d seconds" % int(it["seconds"])))
			var does := "Call it up" if below else "Bring it here"
			foot_button("%s for %s" % [does, UiWords.credits(fee)] if fee > 0 else does + ". Free",
				func() -> void: ask({"type": "Call", "ship": s["ship"], "at_most": fee}))
		"Waiting":
			var left := int(it["seconds"])
			if at == "In the store here":
				_detail.add_child(UiKit.wrapped("It is coming up into a hangar, in about %d seconds." % left if left > 0 else "It is waiting for a free hangar.", "Body"))
			else:
				_detail.add_child(UiKit.wrapped("It is on its way, and in sight in about %d seconds. You pay when it gets here." % left if left > 0 else "It is waiting for a free hangar.", "Body"))
			foot_button("Call it off", func() -> void: ask({"type": "CallOff", "ship": s["ship"]}))
		"Queued":
			_detail.add_child(UiKit.wrapped("Every hangar that would take it is taken. You are %s in line, and you pay nothing until it has one." % UiWords.ordinal(int(it["place"])), "Body"))
			foot_button("Call it off", func() -> void: ask({"type": "CallOff", "ship": s["ship"]}))
		"Landing":
			_detail.add_child(UiKit.wrapped("It is coming in to land now. Keep clear of the pad.", "Body"))
		"Not":
			var why := str(it["value"] if it is Dictionary else it)
			_detail.add_child(UiKit.wrapped(WHY_NOT.get(why, ""), "Body"))
			if why == "Here" and not pump.is_empty() and float(s["fuel"]) < 0.995:
				foot_button("Fill its tank, up to 200 credits", _fill)


func _chosen_lost() -> bool:
	return ships().any(func(s: Dictionary) -> bool: return str(s["ship"]) == chosen and UiGameLink.variant(s["call"])[0] == "Lost")


## What is gone for good if only the insured part comes back, from a tl_core Claim.
static func gone_for_good(c: Dictionary) -> Array:
	var out := []
	if c["fit"]:
		out.append("what the yard fitted")
	if c["shells"]:
		out.append("its shells and missiles")
	if int(c["crates"]) > 0:
		out.append("your " + UiWords.crates(int(c["crates"])))
	return out


## It was destroyed: everything at once for money, or what is insured after the wait.
func _lost(s: Dictionary, c: Dictionary) -> void:
	var left := int(c["seconds"])
	var whole := int(c["whole"])
	var fee := int(c["fee"])
	var gone := gone_for_good(c)
	_detail.add_child(UiKit.wrapped("It was destroyed. You have two ways to have it back, at Corrin Ring.", "Body"))
	_detail.add_child(UiKit.fact("Insured", UiYardScreen.COVER[c["cover"]][0]))
	_detail.add_child(UiKit.fact("Wait", UiWords.time_left(left) if left > 0 else "Over"))
	_detail.add_child(UiKit.wrapped("Pay, and it is back at once with everything that was in it. Your insurance stays.", "Body"))
	var then := "The wait is over, and you can have" if left <= 0 else "Or wait for"
	_detail.add_child(UiKit.wrapped("%s what is insured%s. %s" % [then, ", for the repairs it needed before: " + UiWords.credits(fee) if fee > 0 else ", for nothing",
		"Everything that was in it comes back." if gone.is_empty() else "Gone for good then: %s." % UiWords.list(gone)], "Body"))
	if c["cover"] != "Hull":
		_detail.add_child(UiKit.wrapped("That uses up your insurance. The hull is always insured.", "Body"))
	if left > 0:
		_detail.add_child(UiKit.wrapped("The wait goes on while you are away. You can take work on foot, go with somebody else, or bring out another ship of yours at the yard.", "Quiet"))
	var short: bool = state.money != null and whole > state.money
	foot_button("Have everything back now for %s" % UiWords.credits(whole), func() -> void:
		ask({"type": "Settle", "ship": s["ship"], "whole": true, "at_most": whole}), short)
	if short:
		_foot.add_child(UiKit.wrapped("You need %s more credits." % UiWords.number(whole - state.money), "Quiet"))
	var words := "Take what is insured%s" % (" for " + UiWords.credits(fee) if fee > 0 else ". Free")
	if sure and not gone.is_empty():
		words = "Press again to give up " + UiWords.list(gone)
	foot_button(words, func() -> void:
		if sure or gone.is_empty():
			ask({"type": "Settle", "ship": s["ship"], "whole": false, "at_most": fee})
			sure = false
		else:
			sure = true
			_redraw(), left > 0)


func _fill() -> void:
	link.request(pump, {"TooFar": "Your ship is not in this hangar.", "NoSpace": "Its tank is full."})
	link.request({"type": "Ships", "value": "List"})


## [words, tone] for a tl_core ShipNews, or [] for what only the screen shows.
static func news(v: Array) -> Array:
	var b: Dictionary = v[1]
	match v[0]:
		"Incoming": return ["Your %s is coming in to land at %s" % [title_of(b["model"]), UiGameLink.BODIES.get(int(b["station"]), "the port")], ""]
		"Here" when b.get("hangar") != null: return ["Your %s is in Hangar %d. Take any lift." % [title_of(b["model"]), int(b["hangar"])], "good"]
		"Here": return ["Your %s is down on pad %d" % [title_of(b["model"]), int(b["pad"]) + 1], "good"]
		"Stored": return ["Your %s is in the store at %s. Call it at a ship desk for nothing." % [title_of(b["model"]), UiGameLink.BODIES.get(int(b["station"]), "the port")], ""]
		"Off": return ["Your %s is not coming. %s" % [title_of(b["model"]), WHY_NOT.get(b["why"], "")], "attention"]
		"Saved": return ["The %s you were in was destroyed. You were brought to Corrin Ring." % title_of(b["model"]), "attention"]
		"Rebuilt": return ["Your %s is ready at Corrin Ring. Open Your ships in the menu to have it back." % title_of(b["model"]), "good"]
		"Yours" when b["told"] and not b["ships"].is_empty():
			var s: Dictionary = b["ships"][0]
			var call := UiGameLink.variant(s["call"])
			if call[0] == "Lost":
				var left := int(call[1]["seconds"])
				return ["Your %s was destroyed. %s Open Your ships in the menu to choose how to have it back." % [title_of(s["model"]),
					"Another is ready." if left <= 0 else "Another is ready in %s, or at once for %s." % [UiWords.wait(left), UiWords.credits(int(call[1]["whole"]))]], "attention"]
			var more: String = "Open Your ships in the menu to have it flown to you" if b["port"] != null else "At a port you can have it flown to you, under Your ships in the menu"
			var at := where(s["at"])
			return ["Your %s is %s. %s" % [title_of(s["model"]), at[0].to_lower() + at.substr(1), more], ""]
	return []

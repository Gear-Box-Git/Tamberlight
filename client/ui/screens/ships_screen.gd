class_name UiShipsScreen
extends UiDealScreen
## Your ships: where each one is, and having one brought to the port you are at. The server flies it
## in and sets the price; this only shows and asks.

const LOOK_S := 4.0 ## how often to ask again while one is on its way
const WHY_NOT := {
	"Here": "It stands at this port.",
	"NoPort": "A ship can be brought to Corrin Ring or Vantry. Go to one of them first.",
	"TooLarge": "The pads here are too small for it.",
	"Aboard": "Someone is aboard. It can come once they are out.",
	"Full": "Every pad here is taken. Try again in a little while.",
}
const TITLES := {"stoat_crew": "Crew Stoat"}

var chosen := "" ## item id of the ship
var pump := {} ## the request that fills its tank, when opened at a ship desk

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


## A tl_core ShipAt, after "It is".
static func where(at: Variant) -> String:
	var v := UiGameLink.variant(at)
	if v[0] == "Pad":
		return "At " + UiGameLink.BODIES.get(int(v[1]["station"]), "an outpost")
	var near: String = UiGameLink.BODIES.get(int(v[1].get("body", 0)), "an outpost")
	return ("On %s" if v[0] == "Near" and int(v[1]["body"]) in [2, 3, 4] else "Near %s" if v[0] == "Near" else "In space near %s") % near


func explain(words: String) -> String:
	match UiWords.REFUSALS.find_key(words):
		"TooFar": return WHY_NOT["NoPort"]
		"NoSpace": return WHY_NOT["Full"]
		"Busy": return "It cannot be done now. Look again."
		"Gone": return "That ship is not yours any more."
	return words


func _process(dt: float) -> void:
	super(dt)
	_since += dt
	if _since > LOOK_S:
		_since = 0.0
		if not waiting and ships().any(func(s: Dictionary) -> bool: return UiGameLink.variant(s["call"])[0] in ["Waiting", "Landing"]):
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
		list_row(key, title_of(s["model"]), _line(s), [["hull", UiWords.percent(s["hull"])], ["fuel", UiWords.percent(s["fuel"])]], key == chosen,
			func() -> void: chosen = key)


func _line(s: Dictionary) -> String:
	match UiGameLink.variant(s["call"])[0]:
		"Waiting": return "On its way to you"
		"Landing": return "Coming in to land"
	return where(s["at"])


func fill_detail() -> void:
	for s: Dictionary in ships():
		if str(s["ship"]) == chosen:
			_ship(s)


func _ship(s: Dictionary) -> void:
	_detail.add_child(UiKit.wrapped(title_of(s["model"]), "Heading"))
	_detail.add_child(UiKit.fact("Where", where(s["at"])))
	_detail.add_child(UiKit.fact("Crates aboard", str(int(s["crates"]))))
	var call := UiGameLink.variant(s["call"])
	var it: Variant = call[1]
	match call[0]:
		"Can":
			var fee := int(it["fee"])
			if it["mend"]:
				_detail.add_child(UiKit.wrapped("It cannot fly as it is. It is repaired and fuelled first, and then flown here.", "Body"))
			else:
				_detail.add_child(UiKit.wrapped("It can be flown here for you, with its fuel as it is%s." % (", and its cargo" if int(s["crates"]) > 0 and not it["unload"] else ""), "Body"))
			if it["unload"]:
				_detail.add_child(UiKit.wrapped("You cannot pay for the crates to come too. They are put down at %s, and are still yours." % where(s["at"]).trim_prefix("At "), "Body"))
			_detail.add_child(UiKit.fact("In sight in about", "%d seconds" % int(it["seconds"])))
			foot_button("Bring it here for %s" % UiWords.credits(fee) if fee > 0 else "Bring it here for nothing",
				func() -> void: ask({"type": "Call", "ship": s["ship"], "at_most": fee}))
		"Waiting":
			var left := int(it["seconds"])
			_detail.add_child(UiKit.wrapped("It is on its way, and in sight in about %d seconds. You pay when it gets here." % left if left > 0 else "It is waiting for a free pad.", "Body"))
			foot_button("Call it off", func() -> void: ask({"type": "CallOff", "ship": s["ship"]}))
		"Landing":
			_detail.add_child(UiKit.wrapped("It is coming in to land now. Keep clear of the pad.", "Body"))
		"Not":
			var why := str(it["value"] if it is Dictionary else it)
			_detail.add_child(UiKit.wrapped(WHY_NOT.get(why, ""), "Body"))
			if why == "Here" and not pump.is_empty() and float(s["fuel"]) < 0.995:
				foot_button("Fill its tank, up to 200 credits", _fill)


func _fill() -> void:
	link.request(pump, {"TooFar": "Your ship is not in this hangar.", "NoSpace": "Its tank is full."})
	link.request({"type": "Ships", "value": "List"})


## [words, tone] for a tl_core ShipNews, or [] for what only the screen shows.
static func news(v: Array) -> Array:
	var b: Dictionary = v[1]
	match v[0]:
		"Incoming": return ["Your %s is coming in to land at %s" % [title_of(b["model"]), UiGameLink.BODIES.get(int(b["station"]), "the port")], ""]
		"Here": return ["Your %s is down %s %d" % [title_of(b["model"]), "in hangar" if int(b["station"]) == 5 else "on pad", int(b["pad"]) + 1], "good"]
		"Off": return ["Your %s is not coming. %s" % [title_of(b["model"]), WHY_NOT.get(b["why"], "")], "attention"]
		"Yours" when b["told"] and not b["ships"].is_empty():
			var s: Dictionary = b["ships"][0]
			var more: String = "Open Your ships in the menu to have it flown to you" if b["port"] != null else "At a port you can have it flown to you, under Your ships in the menu"
			var at := where(s["at"])
			return ["Your %s is %s. %s" % [title_of(s["model"]), at[0].to_lower() + at.substr(1), more], ""]
	return []

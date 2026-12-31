class_name MakeSupply
extends Node
## Gets the goods for something in one press: buys crates at the port's shop into the player's ship and, at a
## bench, empties them into the store there. The shop's own rules and prices hold for every crate.

signal changed ## something new to show
signal failed(why: String)

const WAIT_S := 8.0
const PORTS: Array[String] = ["Corrin Ring", "Vantry"] ## with a shop, by `UiState.place`

var state: UiState
var link: UiGameLink
var desk: MakeDesk
var busy := false
var at_bench := true ## Else the goods are for somewhere else, and stay in the ship.
var _takes: Array = []
var _bought := {} # goods asked for already, so that a slow answer never buys twice
var _asked := "" # the good that is being bought
var _waited := 0.0
var _looked := false # asked what the shop here has


static func join(screen: UiScreen, desk_: MakeDesk) -> MakeSupply:
	var s := MakeSupply.new()
	s.state = screen.state
	s.link = screen.link
	s.desk = desk_
	screen.add_child(s)
	s.state.changed.connect(s._on_changed)
	s.state.notice.connect(s._on_notice)
	return s


func at_port() -> bool:
	return str(state.making.get("bench", {}).get("bench", "")).begins_with("works.") if at_bench else state.place in PORTS


## Asks what the shop here has, and what of the player's is within its reach.
func look() -> void:
	if not _looked and at_port() and state.deals.get("open", false):
		_looked = true
		link.request({"type": "Deal", "value": "Shop"})


## Whether the shop here has answered. What another port said is of no use.
func ready_here() -> bool:
	return at_port() and state.deals.get("shop", {}).get("place", "") == state.place


## What would have to be done for `takes`, a list of [good, kg]:
## {bring: [crates], bring_kg: [the same with their goods], buy: [[good, crates, kg, credits]], cost, lacks: [goods that neither the player nor the shop has]}
func plan(takes: Array) -> Dictionary:
	var out := {"bring": [], "bring_kg": [], "buy": [], "cost": 0, "lacks": []}
	var bench: Dictionary = state.making.get("bench", {}) if at_bench else {"crates": _in_ship()}
	var stock := Making.stock(bench.get("goods", []))
	var shelves: Array = state.deals.get("shop", {}).get("shelves", []) if at_port() else []
	for t: Array in takes:
		var short: float = t[1] - stock.get(t[0], {}).get("kg", 0)
		for c: Dictionary in bench.get("crates", []):
			if short > 0 and c["good"] == t[0]:
				out.bring.append(c["item"])
				out.bring_kg.append(c)
				short -= c["kg"]
		if short <= 0:
			continue
		var found := false
		for s: Dictionary in shelves:
			var n := ceili(short / float(s["crate_kg"]))
			if s["good"] == t[0] and n <= s["buy"].size():
				out.buy.append([t[0], n, n * int(s["crate_kg"]), int(s["buy"][n - 1])])
				out.cost += int(s["buy"][n - 1])
				found = true
		if not found:
			out.lacks.append(t[0])
	return out


## The crates in the player's ship here, as `BenchView::crates` has them.
func _in_ship() -> Array:
	var mine: Array = state.deals.get("shop", {}).get("crates", []).filter(func(c: Dictionary) -> bool: return c["aboard"])
	return mine.map(func(c: Dictionary) -> Dictionary: return {"item": c["item"], "good": c["good"], "kg": BaseBook.crate_kg(c["kind"])})


func fetch(takes: Array) -> void:
	if busy or desk.waiting:
		return
	busy = true
	_takes = takes
	_bought.clear()
	_asked = ""
	_next()


func _next() -> void:
	_waited = 0.0
	var p := plan(_takes)
	for b: Array in p.buy:
		if not _bought.has(b[0]):
			_bought[b[0]] = true
			_asked = b[0]
			# The price moves a little as others buy, but nobody pays much more than they were told.
			link.request({"type": "Deal", "value": {"type": "Buy", "good": b[0], "crates": b[1], "at_most": ceili(b[3] * 1.05), "aboard": true}})
			changed.emit()
			return
	if not p.buy.is_empty() and at_bench:
		desk.look() # bought, but the bench has not told of the crates yet
		return
	busy = false
	if at_bench and not p.bring.is_empty():
		desk.ask({"type": "Bring", "items": p.bring})
	changed.emit()


func _on_changed(part: String) -> void:
	if part == "deals":
		if busy and _asked != "":
			_asked = ""
			if at_bench:
				desk.look()
			else:
				_next()
		changed.emit()
	elif part == "making":
		if at_bench:
			look()
		if busy and _asked == "":
			_next()


func _on_notice(text: String, _tone: String) -> void:
	if busy and UiWords.is_refusal(text):
		_stop({"There is no room there.": "Your ship has no room for the crates. Clear some, or bring it to this port.",
			"You are too far away.": "Your ship has to be at this port, to carry the crates."}.get(text, text))


func _stop(why: String) -> void:
	busy = false
	_asked = ""
	failed.emit(why)


func _process(dt: float) -> void:
	if busy:
		_waited += dt
		if _waited > WAIT_S:
			_stop("No answer yet. You can try again.")

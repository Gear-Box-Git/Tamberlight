class_name UiGameLink
extends Node
## The only file that knows the shape of the Game node. Reads it into UiState and sends requests.
## `game` may be any object with the same methods, so tests use a fake.

var state: UiState
var game: Object
var names := {} ## EntityId -> person or station name


func _init(s: UiState = null) -> void:
	state = s


func attach(g: Object) -> void:
	game = g
	if g.has_signal("event"):
		g.connect("event", on_event)


func _process(_dt: float) -> void:
	pull()


func pull() -> void:
	if game != null and game.has_method("local_state"):
		var d: Variant = game.call("local_state")
		if d is Dictionary:
			state.take(translate(d))


## Adds what we can work out from tl-core's ShipVisible and ShipOwn.
static func translate(d: Dictionary) -> Dictionary:
	if not (d.get("ship_visible") is Dictionary or d.get("own_ship") is Dictionary):
		return d
	var out := d.duplicate()
	var ship: Dictionary = (d.get("ship", {}) as Dictionary).duplicate()
	var vis: Variant = d.get("ship_visible")
	if vis is Dictionary:
		for k in ["mode", "throttle", "lift", "gear", "panels", "flaps", "skin_temp"]:
			if vis.has(k): ship[k] = vis[k]
	var own: Variant = d.get("own_ship")
	if own is Dictionary:
		var most := float(own.get("fuel_max", 0.0))
		if most > 0.0:
			ship["fuel"] = clampf(float(own.get("fuel", 0.0)) / most, 0, 1)
		ship["fuel_kg"] = own.get("fuel", 0.0)
		ship["reserve_kg"] = own.get("reserve", 0.0)
		ship["heat"] = own.get("heat", 0.0)
		ship["stalling"] = own.get("stalling", false)
	out["ship"] = ship
	return out


## `action` is a tl_core::msg::Action with its name under "type": {"type": "AcceptJob", "offer": 3}.
func request(action: Dictionary) -> void:
	if game != null and game.has_method("request"):
		game.call("request", action)
	else:
		state.notice.emit("You are not connected to a game.", "attention")


func say(text: String, channel: Variant = "Nearby") -> void:
	var clean := text.strip_edges().left(240)
	if clean != "":
		request({"type": "Say", "channel": channel, "text": clean})


## Reads a Rust enum value in either form: {"type": "Paid", ...} or {"Paid": {...}} or "Landed".
## Returns [name, fields].
static func variant(v: Variant) -> Array:
	if v is Dictionary and not v.is_empty():
		if v.has("type"):
			return [str(v["type"]), v]
		var k: Variant = v.keys()[0]
		return [str(k), v[k]]
	return [str(v), {}]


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
			state.said.emit({"who": names.get(b["who"], "Someone"), "text": str(b["text"]), "channel": b["channel"], "kind": "chat"})
		"Speech": # a guide or character line, already looked up
			state.said.emit({"who": str(b.get("who", "")), "text": str(b.get("text", "")), "channel": "Radio", "kind": "speech"})
		"Jobs":
			if b.has("balance"):
				state.take({"money": b["balance"]})
		"Tower":
			var at := int(b.get("station", 5))
			state.said.emit({"who": UiWords.tower_name(at), "text": UiWords.tower(at, b["line"]), "channel": "Radio", "kind": "speech"})
		"Paid":
			state.take({"money": b["balance"]})
			var log: Array = state.money_log.duplicate()
			log.push_front({"text": "Payment" if b["amount"] >= 0 else "Cost", "amount": b["amount"], "when": state.clock})
			state.take({"money_log": log.slice(0, 50)})
			state.notice.emit("%s credits %s" % [UiWords.number(abs(b["amount"])), "paid to you" if b["amount"] >= 0 else "taken"], "good" if b["amount"] >= 0 else "attention")
		"JobChanged":
			if b["done"]:
				state.notice.emit("Job finished", "good")
		"CrateDamaged":
			state.notice.emit("A crate is damaged, %s left" % UiWords.percent(b["condition"]), "danger" if b["condition"] < 0.5 else "attention")

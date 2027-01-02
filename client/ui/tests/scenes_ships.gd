extends RefCounted
## Capture scenes for the ships screen.

const Menus := preload("res://ui/tests/scenes_menus.gd")


static func _open(root: Node, id: String) -> void:
	var s := UiShipsScreen.new()
	Menus._put(root, s)
	s.state.take({"fleet": UiDemo.fleet(), "money": 1500})
	s.chosen = id
	s.refresh()


static func ships_call(root: Node) -> void:
	_open(root, "1")


static func ships_wreck(root: Node) -> void:
	_open(root, "2")


static func ships_coming(root: Node) -> void:
	_open(root, "3")


## Ships in the store under two ports, one waiting for a hangar and one already up in one.
static func _below(root: Node, id: String) -> void:
	var s := UiShipsScreen.new()
	Menus._put(root, s)
	var ship := func(key: String, model: String, at: Dictionary, call: Variant) -> Dictionary:
		return {"ship": key, "model": model, "at": at, "hull": 1.0, "fuel": 0.8, "crates": 0, "cover": "Parts", "wait": 220, "call": call}
	s.state.take({"money": 1500, "fleet": {"type": "Yours", "port": 5, "told": false, "ships": [
		ship.call("1", "tern", {"type": "Store", "station": 5}, {"type": "Can", "fee": 0, "seconds": 4, "mend": false, "unload": false}),
		ship.call("2", "magpie", {"type": "Store", "station": 7}, {"type": "Can", "fee": 120, "seconds": 40, "mend": false, "unload": false}),
		ship.call("3", "meridian", {"type": "Store", "station": 5}, {"type": "Queued", "place": 3}),
		ship.call("4", "wren", {"type": "Pad", "station": 5}, {"type": "Not", "value": "Here"})]}})
	s.chosen = id
	s.refresh()


static func ships_store(root: Node) -> void:
	_below(root, "1")


static func ships_queued(root: Node) -> void:
	_below(root, "3")


static func ships_here(root: Node) -> void:
	_below(root, "4")


static func _lost(root: Node, more: Dictionary) -> UiShipsScreen:
	var s := UiShipsScreen.new()
	Menus._put(root, s)
	s.state.take({"fleet": UiDemo.lost(more), "money": 1500})
	s.chosen = "9"
	s.refresh()
	return s


static func ships_lost(root: Node) -> void:
	_lost(root, {})


static func ships_lost_ready(root: Node) -> void:
	var s := _lost(root, {"seconds": 0, "fee": 90})
	s.sure = true
	s.refresh()


static func ships_lost_insured(root: Node) -> void:
	_lost(root, {"cover": "Cargo", "seconds": 0, "fit": false, "shells": false, "crates": 0})

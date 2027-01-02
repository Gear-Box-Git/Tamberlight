extends RefCounted
## Demo HUD scenes for capture.gd.


static func hud_foot(root: Node) -> UiHud:
	return _make(root, "foot", ["Ari", "I will watch the ramp."])


static func hud_air(root: Node) -> UiHud:
	return _make(root, "air", ["Juno", "Wind is picking up. Keep it under the rim."])


static func hud_space(root: Node) -> UiHud:
	return _make(root, "space", ["Moss", "Bring her round slowly."])


## Everything at once, to look for overlap.
static func hud_wreck(root: Node) -> UiHud:
	var h := _make(root, "space", ["Corrin tower", "Tern, are you all right in there?"])
	h.state.take({"here": "corrin", "place": "Corrin Ring", "burn": {}, "objective": {}, "prompts": [{"action": "leave_seat", "text": "Leave the seat"}]})
	h.state.ship.merge({"hull": 0.0, "speed": 0.0}, true)
	return h


static func hud_wick(root: Node) -> UiHud:
	var h := _make(root, "space", ["Moss", "Lamps are going out. Hold her still."])
	h.state.take({"burn": {}, "prompts": [], "wick": UiDemo.wick(0.45),
		"objective": {"title": "First delivery", "steps": [{"text": "Cross to Oru", "done": false}]}})
	h.controls.flight_mode = "Travel"
	h.controls.throttle = 1.0
	return h


## Tending the flame, which has a ring of its own beside the words.
static func hud_flame(root: Node) -> UiHud:
	var h := hud_wick(root)
	h.state.take({"wick": UiDemo.flame()})
	return h


## The same with a damper on the ship, and losing.
static func hud_damped(root: Node) -> UiHud:
	var h := hud_wick(root)
	h.state.take({"wick": UiDemo.flame(Vector2(-0.5, 0.35), "Breathes", 0.42)})
	h.state.notice.emit("A damper is on you. Steer to hold the flame in the ring", "danger")
	return h


## The other side of it.
static func hud_damper(root: Node) -> UiHud:
	var h := hud_wick(root)
	h.state.take({"wick": {"glass": 30.0, "trouble": ""}, "damper": UiDemo.damper(4.0, 0.62)})
	return h


static func hud_busy(root: Node) -> UiHud:
	var h := _make(root, "air", ["Juno", "Wind is picking up. Keep it under the rim."])
	h.state.said.emit({"who": "Tower", "text": "You are cleared to land on pad 14. Follow the lights.", "channel": "Radio", "kind": "speech"})
	h.state.said.emit({"who": "Ari", "text": "I can see the pad.", "channel": "Party", "kind": "speech"})
	h.state.ship.merge({"fuel": 0.04, "height": 60.0, "climb": -14.0, "gear": 0.0, "stalling": true}, true)
	h.state.mic_live = true
	h.state.notice.emit("A crate is damaged, 80% left", "attention")
	h.chat.open()
	return h


## Setting the radio while others talk on it.
static func hud_radio(root: Node) -> UiHud:
	var h := _make(root, "foot", ["Ari", "I will watch the ramp."])
	h.state.said.emit({"who": "Far Away", "text": "Anyone hauling to Oru?", "channel": {"type": "Radio", "value": 4}, "kind": "chat"})
	h.state.talking = ["Far Away", "Ari", "You"]
	h.state.talking_on = {"Far Away": "channel 4", "You": "company"}
	h.radio.open()
	return h


## At the wheel of a rover.
static func hud_drive(root: Node) -> UiHud:
	var h := _make(root, "foot", ["Ari", "Mind the edge."])
	h.state.take({"context": "drive", "rover": {"id": 7, "model": "cob", "seat": "seat_driver", "speed": 11.6, "charge": 64.0, "lamps": 1}, "prompts": []})
	return h


static func _make(root: Node, scene: String, line: Array) -> UiHud:
	var s := UiState.new()
	UiDemo.fill(s, scene)
	var l := UiGameLink.new(s)
	root.add_child(l)
	var c := UiControls.new()
	root.add_child(c)
	var h := UiHud.new().setup(s, l, c)
	root.add_child(h)
	s.said.emit({"who": line[0], "text": line[1], "channel": "Nearby", "kind": "speech"})
	return h


## Everything too long at once.
static func hud_crowd(root: Node) -> UiHud:
	var h := _make(root, "air", ["Juno", "Hold on."])
	for at: Array in preload("res://ui/tests/test_everywhere.gd")._situations():
		if at[0] == "crowded air":
			(at[2] as Callable).call(h)
	return h


## The longest tip of each kind, as a new player meets it.
static func hud_tip(root: Node) -> UiHud:
	return _tip(_make(root, "foot", ["Juno", "Hold on."]), "around_foot")


static func hud_tip_ship(root: Node) -> UiHud:
	return _tip(_make(root, "space", ["Juno", "Hold on."]), "around_ship")


static func _tip(h: UiHud, id: String) -> UiHud:
	UiSettings.shared().tips_seen.clear()
	h.tips._looked = true
	h.tips.showing = id
	h.tips._left = 1.0e6
	h.tips._ripe[id] = 1.0
	return h

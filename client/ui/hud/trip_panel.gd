class_name UiTripPanel
extends PanelContainer
## Bottom centre while flying: the long burn, the crossing and its flame, a ship you could damp, or the
## landing you are cleared for.

const LANDING := {"asked": "Waiting for the tower", "queued": "In the queue", "cleared": "Cleared to land", "landed": "Landed"}

var _shown: Array = []
var _rows: VBoxContainer
var flame: UiFlameGauge


static func make() -> UiTripPanel:
	var p := UiTripPanel.new()
	p.theme_type_variation = "Plate"
	p._rows = UiKit.vbox(5)
	p._rows.name = "rows"
	p._rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	p._rows.alignment = BoxContainer.ALIGNMENT_CENTER
	p.flame = UiFlameGauge.new()
	p.flame.visible = false
	var across := UiKit.hbox(18)
	across.mouse_filter = Control.MOUSE_FILTER_IGNORE
	across.add_child(p.flame)
	across.add_child(p._rows)
	p.add_child(across)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p


## {"title", "right", "bar" 0..1 or null, "side" metres or null, "rows": [[kind, text, tone]]}
## Kinds: "done", "todo", "text".
static func content(s: UiState) -> Dictionary:
	if s.context != "pilot":
		return {}
	if s.ship.get("hull") != null and s.ship["hull"] <= 0.0:
		return {"title": "Ship wrecked", "right": "", "bar": null, "side": null, "rows": [
			["text", "The hull has failed and the engines are dead", "danger"],
			["text", "Call for a tow: 150 credits, or what you have", ""]]}
	if float(s.wick.get("dark_s", 0.0)) > 0.0:
		return {"title": "Everything is dark", "right": "", "bar": null, "side": null,
			"rows": [["text", "Engines back in %s" % UiWords.time_left(s.wick["dark_s"]), "attention"]]}
	if str(s.wick.get("to", "")) != "" and s.ship.get("mode", "") != "Air":
		return _crossing(s)
	if s.damper.get("on", false):
		return _damping(s)
	var b := s.burn
	if str(b.get("to", "")) != "" and s.ship.get("mode", "") != "Air":
		var out := {"title": "Burn to %s" % b["to"], "right": "", "bar": null, "side": null, "rows": []}
		var round_it: Array = [] if b.get("round") == null else [["text", "First round %s, then on by itself" % b["round"], ""]]
		var job := str(s.job_to.get("name", ""))
		if job != "" and job != str(b["to"]) and not (job == "Vantry" and b["to"] == "Oru"):
			out["rows"].append(["todo", "Your job goes to %s" % job, "attention"])
		var with := _together(s)
		if with != "":
			round_it.append(["text", with, ""])
		if b.get("state") == "burning":
			if b.get("left_s") != null:
				out["right"] = "%s left" % UiWords.time_left(b["left_s"])
				if float(b.get("total_s", 0.0)) > 0.0:
					out["bar"] = 1.0 - clampf(b["left_s"] / float(b["total_s"]), 0, 1)
			out["rows"] = round_it + out["rows"]
			return out
		if b.get("total_s") != null:
			out["right"] = UiWords.time_left(b["total_s"])
		if b.get("no_room", false):
			out["rows"].append(["todo", "No room to turn here, fly clear first", "attention"])
		if b.get("off_line") != null:
			var ok: bool = b["off_line"] <= 1.0
			out["rows"].append(["done", "Lined up", ""] if ok else ["todo", "Line up, %.1f° off" % b["off_line"], "attention"])
		if s.ship.get("panels") != null:
			var p: float = s.ship["panels"]
			out["rows"].append(["done", "Heat panels open", ""] if p > 0.99 else ["todo", "Heat panels opening" if p > 0.01 else "Open the heat panels", "attention"])
		if b.get("fuel") != null:
			var short: bool = s.ship.get("fuel") != null and s.ship["fuel"] < b["fuel"]
			out["rows"].append(["todo", "Not enough fuel, needs %s" % UiWords.percent(b["fuel"]), "danger"] if short else ["done", "Fuel for the trip, %s" % UiWords.percent(b["fuel"]), ""])
		if b.get("state") == "ready":
			out["rows"] = out["rows"].filter(func(r: Array) -> bool: return r[1].begins_with("Your job")) + [["done", _ready_words(s), "good"]]
		out["rows"] = round_it + out["rows"]
		if not b.get("enough_to_land", true): # said even when ready: there is no way back
			out["rows"].append(_too_little(b))
		return out
	var l := s.landing
	if l.get("state", "") == "open" and l.get("distance") != null:
		return {"title": l.get("base", "Open ground"), "right": UiWords.distance(l["distance"]), "bar": null, "side": null,
			"rows": [["text", "Landing by itself", "good"], ["text", "%s m above the ground there" % UiWords.number(l["height"]), ""]]}
	if LANDING.has(l.get("state", "")):
		var name := str(l.get("station", ""))
		if l.get("pad") != null:
			var spot := ("hangar %d" if l.get("hangar", false) else "pad %d") % l["pad"]
			name = "%s, %s" % [name, spot] if name != "" else spot.capitalize()
		var dock: bool = l.get("dock", false)
		if dock:
			name = str(l.get("station", ""))
		if name == "":
			name = "Landing" # an empty heading leaves a blank band
		var word: String = LANDING[l["state"]]
		if dock:
			word = {"cleared": "Cleared to dock", "landed": "Docked"}.get(l["state"], word)
		if l["state"] == "queued" and l.get("queue") != null:
			word = "Number %d in the queue" % l["queue"]
		if l.get("leaving", false):
			return _leaving(l)
		var out := {"title": name, "right": UiWords.distance(l["distance"]) if l.get("distance") != null else "", "bar": null, "side": null,
			"rows": [["text", word, "good" if l["state"] in ["cleared", "landed"] else "attention"]]}
		if l["state"] == "cleared":
			var facts: Array[String] = []
			if l.get("height") != null:
				facts.append(("%s m above the port" if dock else "%s m above the pad") % UiWords.number(l["height"]))
			if l.get("off_line") != null: # far out the line down leads, not the middle of the pad
				out["rows"].append(["text", line_words(l["off_line"]), ""])
			elif l.get("side") != null:
				out["side"] = l["side"]
				facts.append(side_words(l["side"]))
			if not facts.is_empty():
				out["rows"].append(["text", ", ".join(facts), ""])
		return out
	var damping := _damping(s)
	return damping if not damping.is_empty() else _offer(s)


## How the ship lies to the line down to its pad.
static func line_words(off: float) -> String:
	if absf(off) < 100.0:
		return "On the line down"
	return "%s %s the line down" % [UiWords.distance(absf(off)), "above" if off > 0.0 else "below"]


## Who shares the burn.
static func _together(s: UiState) -> String:
	var names: Array = s.shell.get("with", [])
	if names.is_empty():
		return ""
	return ("Flying with you: %s" if s.shell.get("leads", false) else "Flying along with %s") % ", ".join(PackedStringArray(names))


static func _ready_words(s: UiState) -> String:
	if not s.burn.get("waits", false):
		return "Ready to burn"
	var names: Array = s.shell.get("with", [])
	return "Ready. You go when %s goes" % (names[0] if not names.is_empty() else "the other ship")


## A friend near by is about to leave, and we could go along.
static func _offer(s: UiState) -> Dictionary:
	var offers: Array = s.shell.get("offers", [])
	if offers.is_empty() or s.ship.get("mode", "") == "Air":
		return {}
	return {"title": "%s is leaving for %s" % [offers[0]["name"], offers[0]["to"]], "right": "", "bar": null, "side": null,
		"rows": [["text", "To fly along, choose it on the full map", ""]]}


## There is no way back from a moon without fuel.
static func _too_little(trip: Dictionary) -> Array:
	return ["todo", "Only %s left on arrival, too little to land. Fill the tank first" % UiWords.percent(trip.get("fuel_after", 0.0)), "danger"]


## The minute before a crossing. Whatever stops the wick comes first, because it costs the glass burned.
static func _crossing(s: UiState) -> Dictionary:
	var w := s.wick
	var warmed := float(w.get("warmed", 0.0))
	var out := {"title": "Crossing to %s" % w["to"], "right": "", "bar": null, "side": null, "rows": []}
	if w.get("warm_s") != null:
		out["right"] = UiWords.time_left(w["warm_s"] * (1.0 - warmed))
	if w.get("state") == "warming":
		out["bar"] = warmed
	if w.get("trouble") == "too_fast" and s.ship.get("mode", "") == "Travel":
		out["rows"].append(["todo", "Slowing down to light the Wick", ""]) # the ship brakes by itself
	elif str(w.get("trouble", "")) != "":
		out["rows"].append(["todo", UiWords.wick_trouble(w), "danger" if w.get("state") == "warming" else "attention"])
	if w.get("off_line") != null:
		if w["off_line"] > 1.0:
			out["rows"].append(["todo", "Line up, %.1f° off" % w["off_line"], "attention"])
		elif not w.get("flame") is Dictionary: # which burns only once the ship is
			out["rows"].append(["done", "Lined up", ""])
	if s.ship.get("panels") != null and s.ship["panels"] <= 0.99:
		out["rows"].append(["todo", "Heat panels opening" if s.ship["panels"] > 0.01 else "Open the heat panels", "attention"])
	if not w.get("enough_to_land", true):
		out["rows"].append(_too_little(w))
	if w.get("state") == "warming":
		out["rows"].append_array(_flame(w))
	elif w.get("cost") != null and w.get("glass") != null and w.get("trouble") != "no_glass":
		out["rows"].append(["done", "Lampglass for the crossing, %s of %s" % [UiWords.glass(w["cost"]), UiWords.glass(w["glass"])], ""])
	return out


## What the pilot does for the flame, and what comes of it.
static func _flame(w: Dictionary) -> Array:
	if not w.get("flame") is Dictionary:
		return [["text", "Keep the engine lever open", ""]]
	var f: Dictionary = w["flame"]
	var nature: String = UiWords.TEMPER.get(w.get("temper", ""), "")
	var out := []
	if w.get("damped") is Dictionary:
		if f.get("inside", true):
			out.append(["text", "Steer to hold it in the ring", ""])
		else:
			out.append(["text", "It is slipping, steer it back", "danger"])
		out.append(["text", "A damper is pulling at the flame", "attention"])
		out.append(["text", "Hold on the crossing %s" % UiWords.percent(f.get("grip", 1.0)), "danger" if float(f.get("grip", 1.0)) < 0.5 else ""])
		return out
	if f.get("in_hand", false):
		var saves := float(f.get("skill", 0.0)) * UiWords.TENDED_SAVES
		out.append(["text", nature, ""])
		out.append(["text", "Tending it saves %s of the glass" % UiWords.percent(saves) if saves >= 0.005 else "Steer to keep it in the ring", "good" if saves >= 0.005 else ""])
		return out
	return [["text", "The drive is keeping the flame", ""], ["text", "Steer to tend it and save glass", ""]]


## Another ship is lighting a Wick and ours could stop it, or is doing so.
static func _damping(s: UiState) -> Dictionary:
	var d := s.damper
	var on: bool = d.get("on", false)
	var out := {"title": "", "right": "", "bar": null, "side": null, "rows": []}
	if on and d.get("holds") != null:
		out["title"] = "Damping %s" % UiWords.ship_named(s, d["holds"])
		out["right"] = UiWords.distance(d["far"])
		out["bar"] = clampf(d.get("grip", 1.0), 0.0, 1.0)
		out["rows"] = [["text", "Hold she has left on the crossing, %s" % UiWords.percent(d.get("grip", 1.0)), "good" if float(d.get("grip", 1.0)) < 0.5 else ""],
			["text", "Keep your nose on her", ""]]
		return out
	var prey: Dictionary = d["prey"] if d.get("prey") is Dictionary else {}
	if prey.is_empty():
		if on:
			out["title"] = "Damper on"
			out["rows"] = [["text", "No ship near here is lighting a Wick", "attention"]]
			return out
		return {}
	out["title"] = "%s is lighting a Wick" % UiWords.ship_named(s, prey["id"], true)
	out["right"] = UiWords.distance(prey["far"])
	var near: bool = float(prey["far"]) <= float(d["range"])
	out["rows"].append(["done", "Within reach of your damper", ""] if near else ["todo", "Your damper reaches %s" % UiWords.distance(d["range"]), "attention"])
	out["rows"].append(["done", "Nose on her", ""] if float(prey["off"]) <= UiWords.DAMPER_CONE else ["todo", "Nose on her, %d° off" % roundi(prey["off"]), "attention"])
	return out


## The way out. The hangar door takes a while, and its frame is what ships hit.
static func _leaving(l: Dictionary) -> Dictionary:
	var out := {"title": "Leaving %s" % l.get("station", ""), "right": "", "bar": null, "side": null, "rows": [["text", "Cleared to leave", "good"]]}
	if float(l.get("door_s", 0.0)) > 0.0:
		out["rows"] = [["todo", "Wait for the door, %d s" % ceili(l["door_s"]), "attention"]]
	elif l.get("door_s") != null:
		out["rows"] = [["done", "The door is open", "good"]]
	if l.get("side") != null and float(l.get("distance", 0.0)) < UiGameLink.ON_PAD:
		out["side"] = l["side"]
		out["rows"].append(["text", "Keep to the middle, %s" % side_words(l["side"]) if absf(l["side"]) >= 2.0 else "Straight ahead and slowly", ""])
	return out


static func side_words(m: float) -> String:
	if absf(m) < 2.0: return "on the centre line"
	return "%s m %s of centre" % [UiWords.number(absf(m)), "right" if m > 0 else "left"]


func show_state(s: UiState) -> void:
	var c := content(s)
	visible = not c.is_empty()
	flame.put(s.wick if str(c.get("title", "")).begins_with("Crossing") else {})
	if c.is_empty():
		_shown = []
		return
	# Rebuild only when the rows change shape; otherwise just change the words.
	var shape := [c["bar"] != null, c["side"] != null, c["rows"].map(func(r: Array) -> Array: return [r[0], r[2]])]
	if shape != _shown:
		_shown = shape
		_build(c)
	(_rows.get_node("head/title") as Label).text = c["title"]
	(_rows.get_node("head/right") as Label).text = c["right"]
	if c["bar"] != null: (_rows.get_node("bar") as UiBar).value = c["bar"]
	if c["side"] != null: (_rows.get_node("side") as UiSideGauge).put(c["side"])
	for i in c["rows"].size():
		(_rows.get_node("row%d/text" % i) as Label).text = c["rows"][i][1]


func _build(c: Dictionary) -> void:
	UiKit.clear(_rows)
	var head := _named(UiKit.hbox(20), "head") as HBoxContainer
	head.add_child(_named(UiKit.label("", "HudRow"), "title"))
	head.add_child(UiKit.space())
	head.add_child(_named(UiKit.label("", "HudRow"), "right"))
	_rows.add_child(head)
	_rows.add_child(UiKit.line())
	if c["bar"] != null:
		var b := UiBar.make(100, true)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_rows.add_child(_named(b, "bar"))
	if c["side"] != null:
		_rows.add_child(_named(UiSideGauge.new(), "side"))
	for i in c["rows"].size():
		var r: Array = c["rows"][i]
		var h := _named(UiKit.hbox(8), "row%d" % i)
		if r[0] != "text":
			h.add_child(UiCheckMark.make(r[0] == "done"))
		h.add_child(_named(UiKit.label("", "HudBody", r[2]), "text"))
		_rows.add_child(h)


static func _named(n: Node, id: String) -> Node:
	n.name = id
	return n


## Rows wider than this take more lines.
func fit(width: float) -> void:
	if flame.visible:
		width -= UiFlameGauge.SIDE + 18.0
		# Large letters leave room for what matters most only. The ring shows the rest.
		var tight := width < 230.0 * float(UiSettings.shared().get_value("text_scale"))
		for i in range(1, _shown[2].size()):
			_rows.get_node("row%d" % i).visible = not tight
		# Narrower still and a title takes three lines. The time left stays.
		_rows.get_node("head/title").visible = width >= 130.0 * float(UiSettings.shared().get_value("text_scale"))
	for l: Label in _rows.find_children("text", "Label", true, false):
		UiHudDraw.fold(l, width - 40.0, UiStyle.SIZE_BODY)
	var title := _rows.get_node_or_null("head/title") as Label
	if title != null:
		var right := _rows.get_node("head/right") as Label
		UiHudDraw.fold(title, width - 60.0 - right.get_combined_minimum_size().x, UiStyle.SIZE_ROW, true)


func words() -> PackedStringArray:
	var out := PackedStringArray()
	if visible:
		for l in find_children("*", "Label", true, false):
			if l.text != "": out.append(l.text)
	return out

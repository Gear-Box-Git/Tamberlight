class_name UiWarnings
extends VBoxContainer
## Things that need doing now, and short notices, under the compass. Always words plus a shape.

const NOTICE_TIME := 5.0

var _now: Array = []
var _warn: VBoxContainer
var _notes: VBoxContainer


static func make(s: UiState) -> UiWarnings:
	var w := UiWarnings.new()
	w.mouse_filter = Control.MOUSE_FILTER_IGNORE
	w.add_theme_constant_override("separation", 4)
	w._warn = UiKit.vbox(4)
	w._notes = UiKit.vbox(4)
	w.add_child(w._warn)
	w.add_child(w._notes)
	s.notice.connect(w.add_notice)
	return w


## [{"text", "tone"}], worst first. Only from facts we were given.
static func of(s: UiState) -> Array:
	var bad: Array = []
	var mild: Array = []
	if s.context == "pilot":
		var v := s.ship
		var air: bool = v.get("mode", "") == "Air"
		if v.get("stalling", false): bad.append("Stalling. Put the nose down")
		elif air and float(v.get("stall_near", 0.0)) > 0.75: mild.append("Close to stalling")
		if v.get("hull") != null:
			if v["hull"] <= 0.0: bad.push_front("Ship wrecked. Engines dead")
			elif v["hull"] < 0.25: bad.append("Hull nearly gone, %s. Slow down" % UiWords.percent(v["hull"]))
			elif v["hull"] < 0.5: mild.append("Hull badly damaged, %s" % UiWords.percent(v["hull"]))
		var height: Variant = v.get("height")
		var climb := float(v.get("climb", 0.0)) if v.get("climb") != null else 0.0
		var soon := 2.0 if s.landing_itself else 6.0
		if air and height != null and climb < -8.0 and float(height) / -climb < soon:
			bad.append("Pull up")
		elif s.landing_itself: pass
		elif v.get("sinking_fast", false) and not s.landing.get("leaving", false): # a door frame counts as ground too
			bad.append("Coming down too fast")
		if v.get("too_fast_for_gear", false): bad.append("Too fast for the landing gear")
		if v.get("heat") != null:
			if v["heat"] > 0.9: bad.append("Overheating. Cut engine power")
			elif v["heat"] > 0.85: mild.append("Running hot, %s" % UiWords.percent(v["heat"]))
		if v.get("too_hot", false): bad.append("Hull too hot. Slow down or climb")
		elif v.get("skin_temp") != null and v["skin_temp"] > 900.0:
			mild.append("Hull skin %s°C" % UiWords.number(v["skin_temp"] - 273.15))
		if air and float(v.get("panels", 0.0)) > 0.05:
			bad.append("Shut the heat panels")
		if v.get("fuel") != null:
			if v["fuel"] <= 0.0:
				bad.append("No fuel. %s kg in reserve" % UiWords.number(v["reserve_kg"]) if v.get("reserve_kg") else "No fuel. Type /tow in chat for a tow")
			elif v["fuel"] < 0.05: bad.append("Fuel nearly gone, %s" % UiWords.percent(v["fuel"]))
			elif v["fuel"] < 0.15: mild.append("Fuel low, %s" % UiWords.percent(v["fuel"]))
		if v.get("gear_lost", false): mild.append("Landing gear torn off. Near a port, type /tow in chat")
		elif v.get("gear") != null:
			if v["gear"] > 0.01 and v["gear"] < 0.99: mild.append("Gear moving")
			elif v["gear"] <= 0.01 and s.landing.get("state", "") == "cleared" and not s.landing.get("leaving", false) and height != null and height < 300.0:
				bad.append("Gear is up")
		if v.get("panels_lost", false): mild.append("Heat panels torn off. No long burns")
		if v.get("flap_jammed", false): mild.append("A flap is jammed. Steer gently")
		if float(v.get("g", 1.0)) > 5.0: mild.append("Turning at %.1f g" % v["g"])
	elif s.in_the_open():
		var p := s.person
		var outside: String = p.get("outside", "")
		if outside in ["none", "bad"] and p.has("helmet") and not p["helmet"]: bad.append("Put your helmet on")
		if p.get("air") != null and outside != "safe":
			if p["air"] < 0.1: bad.append("Air nearly gone, %s" % UiWords.percent(p["air"]))
			elif p["air"] < 0.25: mild.append("Air low, %s" % UiWords.percent(p["air"]))
		if p.get("health") != null and p["health"] < 0.25: bad.append("Badly hurt. Find a medical bed")
		_needs(s.needs, bad, mild)
	if s.context in ["pilot", "gunner"]:
		_seated(s, bad)
	_combat(s.combat, bad, mild)
	if not s.dampeners and not UiFlightHints.dampeners(s).is_empty(): mild.append("Inertial dampeners off")
	if s.connected and s.ping_ms > 250: mild.append("Slow connection, %d ms" % s.ping_ms)
	var out := []
	for t in bad: out.append({"text": t, "tone": "danger"})
	for t in mild: out.append({"text": t, "tone": "attention"})
	return out


static func _needs(n: Dictionary, bad: Array, mild: Array) -> void:
	if n.is_empty():
		return
	if n["cell"] != null:
		if n["cell"] <= 0: bad.append("Suit out of charge. It charges where the air is good")
		elif n["cell"] < 15: mild.append("Suit charge low, %d%%" % n["cell"])
	if not n["on"]:
		return
	if n["core"] <= -50: bad.append("Freezing. Get indoors")
	elif n["core"] >= 50: bad.append("Overheating. Get indoors or into shade")
	elif n["felt"] != null and n["felt"] < n["coldest"]: mild.append("Too cold for this suit, %d°C" % n["felt"])
	elif n["felt"] != null and n["felt"] > n["hottest"]: mild.append("Too hot for this suit, %d°C" % n["felt"])
	if n["dose"] >= 90: bad.append("Radiation dose %d%%. Get inside and find a medical bed" % n["dose"])
	elif n["dose"] >= 50 and n["dosing"]: mild.append("Radiation dose %d%%" % n["dose"])
	if n["breath"] < 25: mild.append("Out of breath")
	if n["water"] <= 10: mild.append("Thirsty. Find a galley or a food counter")
	elif n["food"] <= 10: mild.append("Hungry. Find a galley or a food counter")


## Nobody can dress a wound or reach for a helmet in a seat, and the body is not drawn there. Said first: a
## wound from a splinter kills in a few minutes.
static func _seated(s: UiState, bad: Array) -> void:
	var p := s.person
	if p.get("health") != null and p["health"] < 0.25: bad.push_front("Badly hurt. Find a medical bed")
	if int(s.fight.get("bleeding", 0)) > 0: bad.push_front("You are bleeding. Leave the seat and dress the wound")
	if p.get("outside", "safe") in ["none", "thin", "bad"]:
		if not p.get("helmet", true): bad.push_front("No good air here. Leave the seat and put your helmet on")
		elif p.get("air") != null and p["air"] < 0.25: bad.push_front("Air nearly gone, %s" % UiWords.percent(p["air"]))


static func _combat(c: Dictionary, bad: Array, mild: Array) -> void:
	if c.is_empty():
		return
	if c["runaway"] != null: bad.push_front("Reactor blows in %d s. Shut it down" % ceili(c["runaway"]))
	if not c["incoming"].is_empty():
		var near: Dictionary = c["incoming"].reduce(func(a: Dictionary, b: Dictionary) -> Dictionary: return a if a["far"] < b["far"] else b)
		bad.push_front("Missile coming, %s" % UiWords.distance(near["far"]))
	if c["status"] == "Disabled": bad.append("Dead in space")
	for r: Dictionary in c["rooms"]:
		if r["fire"] > 0.01: bad.append("Fire in the %s" % r["name"])
		elif r["breach"]: mild.append("Hole in the %s" % r["name"])


func show_state(s: UiState, quiet := false) -> void:
	var next := of(s)
	if s.retrying:
		next.push_front({"text": "Connection lost. Trying again", "tone": "danger"})
	if quiet:
		next = next.filter(func(w: Dictionary) -> bool: return w["tone"] == "danger")
	next = next.slice(0, 3)
	if next != _now:
		_now = next
		UiKit.clear(_warn)
		for w in next:
			_warn.add_child(_plate(w["text"], w["tone"]))


func add_notice(text: String, tone: String) -> void:
	if _notes.get_child_count() > 0 and _notes.get_child(-1).get_meta("text") == text:
		_notes.get_child(-1).set_meta("left", NOTICE_TIME)
		return
	var p := _plate(text, tone)
	p.set_meta("left", NOTICE_TIME)
	p.set_meta("text", text)
	_notes.add_child(p)
	if _notes.get_child_count() > 3:
		_notes.get_child(0).free()


## Long words take more lines. What does not fit goes: old notices first, then the mildest warnings,
## but never the worst one.
func fit(width: float, height: float) -> void:
	var all := _warn.get_children() + _notes.get_children()
	for p: Control in all:
		p.visible = true
		UiHudDraw.fold(p.get_meta("label"), width - 48.0, UiStyle.SIZE_BODY, true)
	var order := _notes.get_children()
	var warned := _warn.get_children()
	warned.reverse()
	order.append_array(warned)
	for p: Control in order.slice(0, -1):
		if get_combined_minimum_size().y <= height:
			return
		p.visible = false


func notices() -> Array:
	return _notes.get_children().map(func(c: Node) -> String: return c.get_meta("text"))


func tick(dt: float) -> void:
	for c in _notes.get_children():
		c.set_meta("left", c.get_meta("left") - dt)
		c.modulate.a = clampf(c.get_meta("left") * 3.0, 0, 1)
		if c.get_meta("left") <= 0.0:
			c.free()


func _plate(text: String, tone: String) -> PanelContainer:
	var p := PanelContainer.new()
	p.theme_type_variation = "Plate"
	p.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var h := UiKit.hbox(9)
	h.add_child(UiToneMark.make(tone))
	var l := UiKit.label(text, "Strong", tone if tone in ["danger", "attention"] else "")
	h.add_child(l)
	p.set_meta("label", l)
	p.add_child(h)
	return p

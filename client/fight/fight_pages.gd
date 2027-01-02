class_name FightPages
extends RefCounted
## The Law and Gear pages of the wrist device. `apps` is the device; `state.fight` is kept by Fight.

## Names shown on the wanted list.
const LISTED := 6


static func shape(app: String, f: Dictionary) -> int:
	if app == "Law":
		return hash([f.get("record"), f.get("wrongs"), f.get("area"), f.get("given_up"), f.get("wanted")])
	return hash([f.get("kit"), f.get("round"), f.get("throw")])


static func law(apps: UiWristApps) -> void:
	var f := apps.state.fight
	var act: Callable = f["act"]
	var r: Dictionary = f["record"]
	var left := UiKit.vbox(8)
	left.add_child(apps._heading("Your record"))
	left.add_child(UiKit.wrapped(FightWords.area(f["area"]) if not f["area"].is_empty() else ""))
	if FightWords.means(f["area"]) != "":
		left.add_child(UiKit.wrapped(FightWords.means(f["area"]), "Quiet"))
	if r.is_empty() or (r["crimes"].is_empty() and r["fines"] == 0):
		left.add_child(UiKit.wrapped("Clean. Nobody has anything against you."))
	else:
		for c: Dictionary in r["crimes"]:
			var fine := "no fine" if c["fine"] <= 0 else "fine %s" % UiWords.number(c["fine"])
			left.add_child(UiKit.fact("%s, %s" % [FightWords.crime(c["crime"]), c["area"]], fine))
		if r["fines"] > 0:
			left.add_child(UiKit.fact("Fines", UiWords.number(r["fines"]), "attention"))
		if r["wanted"]:
			left.add_child(UiKit.fact("Reward for bringing you in", UiWords.number(r["bounty"]), "danger"))
		if r["sentence"] > 0:
			left.add_child(UiKit.fact("In the Hale mine if caught", FightWords.minutes(r["sentence"]), "danger"))
		if r["fines"] > 0:
			left.add_child(apps._small("Pay the fines", func() -> void: act.call("PayFines"), "pay"))
	for w: Dictionary in f["wrongs"]:
		left.add_child(UiKit.wrapped("%s hurt you, and it was reported." % w["by"]))
		left.add_child(apps._small("Forgive %s" % w["by"], func() -> void: act.call("forgive", w["crime"]), "forgive:%s" % w["crime"]))
	left.add_child(apps._heading("What you can do"))
	if f["given_up"] or r.get("sentence", 0) > 0:
		left.add_child(apps._small("Put your hands down" if f["given_up"] else "Give yourself up", func() -> void: act.call("GiveUp"), "give_up"))
	if r.get("rank") == null:
		left.add_child(UiKit.wrapped("Marshals are paid to keep the peace and bring people in. Ask beside a guard.", "Quiet"))
		left.add_child(apps._small("Join the marshals", func() -> void: act.call("JoinMarshals"), "join"))
	else:
		left.add_child(UiKit.fact("Marshals", str(r["rank"])))
		left.add_child(apps._small("End your shift" if r["on_shift"] else "Start a shift", func() -> void: act.call("shift", not r["on_shift"]), "shift"))
		for model: String in r.get("ships", []) if r["on_shift"] else []:
			left.add_child(apps._small("Borrow a %s" % FightWords.PATROL_SHIPS.get(model, model), func() -> void: act.call("borrow", model), "borrow:" + model))
		if r["on_shift"]:
			left.add_child(UiKit.wrapped("At a port. It goes back when your shift ends.", "Quiet"))
	var right := _wanted(apps, f.get("wanted", []), f.get("wanted_at", 0.0))
	var both := UiKit.hbox(28)
	apps._page.add_child(both)
	both.add_child(UiKit.scroll(left))
	# Nothing to press on this side, so it scrolls by itself with keys and the controller.
	both.add_child(apps._focus_scroll(right))


## The dearest names; the rest are only counted, as the screen is small.
static func _wanted(apps: UiWristApps, rows: Array, at: float) -> VBoxContainer:
	var v := UiKit.vbox(8)
	v.add_child(apps._heading("Wanted"))
	if rows.is_empty():
		v.add_child(UiKit.wrapped("Nobody is wanted just now."))
		return v
	var dearest := rows.duplicate()
	dearest.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["bounty"] > b["bounty"])
	if dearest.size() > LISTED:
		# Above the names, so that it is read without scrolling.
		v.add_child(UiKit.wrapped("The %d dearest. And %d more, for smaller rewards." % [LISTED, dearest.size() - LISTED], "Quiet"))
	for r: Dictionary in dearest.slice(0, LISTED):
		var one := UiKit.vbox(0)
		var head := UiKit.hbox(12)
		var name := UiKit.wrapped(r["name"], "Strong")
		head.add_child(name)
		head.add_child(UiKit.label(UiWords.number(r["bounty"]), "Strong"))
		one.add_child(head)
		var about := UiKit.wrapped("", "Quiet")
		var say := func() -> void:
			var old := int(r["minutes"]) + int((Time.get_ticks_msec() / 1000.0 - at) / 60.0)
			about.text = "%s, %s, %s" % [FightWords.crime(r["crime"]), r["area"], FightWords.ago(old)]
		apps._live.append(say)
		one.add_child(about)
		one.add_child(UiKit.line())
		v.add_child(one)
	return v


static func gear(apps: UiWristApps) -> void:
	var f := apps.state.fight
	var act: Callable = f["act"]
	var kit: Dictionary = f["kit"]
	var left := UiKit.vbox(8)
	if apps.state.context == "foot" and not f.get("down", false):
		left.add_child(apps._small("Everything you carry", func() -> void: apps.go.emit("kit"), "kit"))
	left.add_child(apps._heading("Guns"))
	if kit["guns"].is_empty():
		left.add_child(UiKit.wrapped("You carry no gun. There is a gun wall in the lodgings over Corrin's hall."))
	for i in kit["guns"].size():
		var g: Dictionary = kit["guns"][i]
		var drawn: bool = kit["in_hand"] != null and int(kit["in_hand"]) == i
		left.add_child(UiKit.fact(g["name"], "%d of %d, %d more" % [g["loaded"], g["capacity"], g["spare"]], "attention" if g["loaded"] + g["spare"] == 0 else ""))
		left.add_child(UiKit.fact("Condition", UiWords.percent(g["condition"]), "danger" if g["condition"] < 0.35 else ""))
		left.add_child(apps._small("Put it away" if drawn else "Take it in hand", func() -> void: act.call("draw", null if drawn else i), "draw:%d" % i))
	left.add_child(apps._heading("Load next"))
	for r: String in FightWords.ROUNDS:
		left.add_child(apps._small(FightWords.ROUNDS[r] + (" (chosen)" if f["round"] == r else ""), func() -> void: act.call("round", r), "round:" + r))
	var right := UiKit.vbox(8)
	right.add_child(apps._heading("Carried"))
	right.add_child(UiKit.fact("Weight", "%.1f of %.0f kg" % [kit["weight_kg"], kit["limit_kg"]], "attention" if kit["weight_kg"] > kit["limit_kg"] else ""))
	if kit["weight_kg"] > kit["limit_kg"]:
		right.add_child(UiKit.wrapped("Over the limit. The more you carry, the slower you run.", "Quiet"))
	right.add_child(UiKit.fact("Dressings", str(kit["dressings"])))
	if kit["supplies"] > 0:
		right.add_child(UiKit.fact("Medical supplies", str(kit["supplies"])))
	for t: Array in kit["thrown"]:
		var chosen: bool = f["throw"] == t[0]
		right.add_child(apps._small("%s, %d%s" % [FightWords.thing(t[0]), t[1], " (chosen)" if chosen else ""], func() -> void: act.call("throw", t[0]), "throw:" + t[0]))
	right.add_child(apps._heading("Worn"))
	if kit["worn"].is_empty():
		right.add_child(UiKit.wrapped("No armour. The wardrobe in the lodgings over Corrin's hall sells some."))
	for p: Dictionary in kit["worn"]:
		var worst: float = p["sides"].min()
		right.add_child(UiKit.fact(p["name"], UiWords.percent(worst), "danger" if worst < 0.35 else ""))
	apps._two(left, right, 1.0)

class_name UiStatusBlock
extends HBoxContainer
## Bottom left: the body with health and air on foot, or the ship with hull, shield and fuel.

const LIMBS := {"head": "Head", "chest": "Chest", "left_arm": "Left arm", "right_arm": "Right arm", "left_leg": "Left leg", "right_leg": "Right leg"}

var _figure: UiFigure
var _rows: VBoxContainer
var _bars := {}
var _notes: Array[Label] = []


static func make() -> UiStatusBlock:
	var b := UiStatusBlock.new()
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b._figure = UiFigure.new()
	b._figure.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b._figure.size_flags_vertical = Control.SIZE_SHRINK_END
	b.add_child(b._figure)
	b._rows = UiKit.vbox(7)
	b._rows.alignment = BoxContainer.ALIGNMENT_END
	b.add_child(b._rows)
	# Notes above the bars, so the bars never move.
	for i in 2:
		b._notes.append(b._note())
	for id in ["health", "hull", "shield", "fuel", "air"]:
		var h := UiKit.hbox(10)
		var l := UiKit.label(id.capitalize(), "HudBody")
		h.add_child(l)
		h.add_child(UiBar.make(128))
		b._rows.add_child(h)
		b._bars[id] = h
	b._notes.append(b._note())
	return b


func _note() -> Label:
	var l := UiKit.label("", "HudBody")
	_rows.add_child(l)
	return l


func show_state(s: UiState) -> void:
	var foot := s.context == "foot"
	var from := s.person if foot else s.ship
	var ids := ["health", "air"] if foot else ["hull", "shield", "fuel"]
	var any := false
	# Wide enough for the longest label, so the bars line up.
	var wide := 0.0
	for id in ids:
		wide = maxf(wide, UiStyle.font().get_string_size(id.capitalize(), HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x)
	for id in _bars:
		var row: Control = _bars[id]
		var v: Variant = from.get(id) if id in ids else null
		row.visible = v != null
		if v != null:
			any = true
			(row.get_child(0) as Control).custom_minimum_size.x = wide + 1
			(row.get_child(1) as UiBar).value = v
	var notes := person_notes(s.person) if foot else ship_notes(s.ship)
	for i in 3:
		_notes[i].text = notes[i][0]
		_notes[i].visible = notes[i][0] != ""
		_notes[i].add_theme_color_override("font_color", UiStyle.tone(notes[i][1]) if notes[i][1] != "" else UiStyle.TITLE)
		any = any or _notes[i].visible
	visible = any
	add_theme_constant_override("separation", 19)
	_figure.show_state(s)


## Three [text, tone] lines: two above the bars and the air line below them.
static func person_notes(p: Dictionary) -> Array:
	var hurt: Array[String] = []
	var worst := 1.0
	var limbs: Dictionary = p.get("limbs", {})
	for k in LIMBS:
		var v := float(limbs.get(k, 1.0))
		if v < 0.95:
			hurt.append(LIMBS[k])
			worst = minf(worst, v)
	var a := ["", ""]
	if hurt.size() == 1: a = [hurt[0] + (" badly hurt" if worst < 0.35 else " hurt"), ""]
	elif hurt.size() == 2: a = ["%s and %s hurt" % [hurt[0], hurt[1].to_lower()], ""]
	elif hurt.size() > 2: a = ["Hurt in %d places" % hurt.size(), ""]
	if a[0] != "": a[1] = "danger" if worst < 0.35 else "attention"
	var b := ["", ""]
	if p.get("suit_leak", false):
		b = ["Suit is leaking", "danger"]
		if float(p.get("patching", 0.0)) > 0.0:
			b = ["Patching the suit, %s" % UiWords.percent(p["patching"]), "attention"]
	var c: Array = UiWords.OUTSIDE.get(p.get("outside", ""), ["", ""])
	return [a, b, c]


static func ship_notes(s: Dictionary) -> Array:
	var worst := {}
	for p in s.get("parts", []):
		if not p.get("plain", false) and float(p.get("state", 1.0)) < 0.6 and float(p["state"]) < float(worst.get("state", 1.0)):
			worst = p
	var a := ["", ""]
	if not worst.is_empty():
		a = ["%s %s, %s" % [worst.get("name", "Part"), UiWords.percent(worst["state"]), UiCockpitPanel.part_word(worst).to_lower()], "danger" if worst["state"] < 0.3 else "attention"]
	var b := ["", ""]
	if s.get("hull") != null and s["hull"] < 0.5:
		b = ["Hull %s" % UiWords.percent(s["hull"]) if s["hull"] > 0.0 else "Wrecked", "danger" if s["hull"] < 0.25 else "attention"]
	# Under the bars: what the shield is doing, or why it does not come back.
	var shield: Dictionary = s["shield_note"] if s.get("shield_note") != null else {"text": "", "tone": ""}
	return [a, b, [shield["text"], shield["tone"]]]

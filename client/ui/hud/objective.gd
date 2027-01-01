class_name UiObjective
extends VBoxContainer
## What you are doing, top right, under a hairline.

var _seen := {}


static func make() -> UiObjective:
	var o := UiObjective.new()
	o.add_theme_constant_override("separation", 3)
	o.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return o


func show_state(s: UiState) -> void:
	# Before the first job is chosen, choosing it is the only thing to do.
	var now: Dictionary = s.objective if s.begin.is_empty() else {"title": "Choose your first job", "hint": "Open the job board to see the choices."}
	if now == _seen:
		return
	_seen = now.duplicate(true)
	_build()


## Leaves out finished steps, then later ones, until it fits.
func fit(height: float) -> void:
	if get_child_count() < 3:
		return
	var steps := get_children().slice(3)
	var tall := {}
	var total := 9.0 + UiHudDraw.wrapped_height(str(_seen["title"]), size.x, UiStyle.SIZE_ROW, true)
	for c in steps:
		tall[c] = 3.0 + UiHudDraw.wrapped_height(c.get_meta("text"), size.x - 17.0, UiStyle.SIZE_BODY)
		total += tall[c]
	for c in steps:
		c.visible = true
	var order := steps.filter(func(c: Node) -> bool: return c.get_meta("done"))
	var open := steps.filter(func(c: Node) -> bool: return not c.get_meta("done"))
	open.reverse()
	order.append_array(open.slice(0, -1))
	for c in order:
		if total <= height:
			return
		c.visible = false
		total -= tall[c]


func _build() -> void:
	UiKit.clear(self)
	visible = str(_seen.get("title", "")) != ""
	if not visible:
		return
	var rule := UiKit.line()
	add_child(rule)
	var gap := Control.new()
	gap.custom_minimum_size.y = 3
	add_child(gap)
	var head := UiKit.wrapped(str(_seen["title"]), "HudRow")
	add_child(head)
	for step in _seen.get("steps", []):
		var row := UiKit.hbox(8)
		var done: bool = step.get("done", false)
		row.set_meta("done", done)
		row.set_meta("text", str(step.get("text", "")))
		row.add_child(UiCheckMark.make(done))
		var l := UiKit.wrapped(str(step.get("text", "")), "HudQuiet" if done else "HudBody")
		row.add_child(l)
		add_child(row)
	if str(_seen.get("hint", "")) != "":
		var hint := UiKit.wrapped(_seen["hint"], "HudQuiet")
		hint.set_meta("done", true) # the first to go when room is short
		hint.set_meta("text", _seen["hint"])
		add_child(hint)

class_name UiObjective
extends VBoxContainer
## Your mission, top right: its name, what to do now, and the key that opens the rest.

const FLASH_S := 6.0
## What stays when room is short: the heading, a gap, the mission's name and its clock.
const FIXED := 4

var controls: UiControls
var _seen := {"title": null}
var _flash := 0.0
var _head: UiMissionHead
var _time: Label


static func make(c: UiControls = null) -> UiObjective:
	var o := UiObjective.new()
	o.controls = c
	o.add_theme_constant_override("separation", 3)
	o.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return o


func show_state(s: UiState) -> void:
	# Before the first job is chosen, choosing it is the only thing to do.
	var now: Dictionary = s.objective.duplicate() if s.begin.is_empty() else {"title": "Choose your first job", "hint": "Open the job board to see the choices."}
	visible = s.connected or str(now.get("title", "")) != ""
	# The clock runs on without lighting the step up again.
	var time := str(now["time"]) if now.get("time") else ""
	now.erase("time")
	now.get_or_add("title", "")
	for part in ["hint", "how"]:
		if str(now.get(part, "")) != "":
			now[part] = UiHow.said(str(now[part]), controls.device if controls else "keys")
	if now == _seen:
		_tell_time(time)
		return
	# A new mission, or the next step of one, lights up for a moment.
	_flash = FLASH_S if _seen["title"] != null and s.context != "menu" and str(now["title"]) != "" else 0.0
	_seen = now.duplicate(true)
	_build()
	_tell_time(time)


func _tell_time(words: String) -> void:
	if is_instance_valid(_time):
		_time.text = words
		_time.visible = words != ""


func _process(dt: float) -> void:
	if _flash > 0.0:
		_flash -= dt
		_head.lit = clampf(_flash, 0.0, 1.0) * (0.75 + 0.25 * cos(_flash * TAU))
		_head.queue_redraw()


## Leaves out finished steps, then later ones, until it fits.
func fit(height: float) -> void:
	if get_child_count() <= FIXED:
		return
	var steps := get_children().slice(FIXED)
	var tall := {}
	var total := _head.get_combined_minimum_size().y + 9.0 + UiHudDraw.wrapped_height(str(_seen["title"]), size.x, UiStyle.SIZE_ROW, true)
	if _time.visible:
		total += 3.0 + UiHudDraw.wrapped_height(_time.text, size.x, UiStyle.SIZE_BODY, true)
	for c in steps:
		tall[c] = 3.0 + UiHudDraw.wrapped_height(c.get_meta("text"), size.x - 17.0, UiStyle.SIZE_BODY, c.get_meta("now", false))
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
	var title := str(_seen["title"])
	_head = UiMissionHead.new()
	_head.add_theme_constant_override("separation", 8)
	_head.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var gap := UiKit.space()
	gap.custom_minimum_size.x = 18 # the mark is drawn here
	gap.size_flags_horizontal = Control.SIZE_FILL
	_head.add_child(gap)
	_head.known = title != ""
	_head.add_child(UiKit.label("Your mission" if title != "" else "No mission yet", "HudBody" if title != "" else "HudQuiet"))
	_head.add_child(UiKit.space())
	_head.add_child(UiKeyHint.make("wrist", "", controls, true))
	add_child(_head)
	var under := Control.new()
	under.custom_minimum_size.y = 3
	under.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(under)
	if title == "" and _seen.get("steps", []).is_empty():
		return
	add_child(UiKit.wrapped(title, "HudRow"))
	get_child(-1).visible = title != ""
	_time = UiKit.wrapped("", "HudBody")
	_time.visible = false
	add_child(_time)
	var now := true # the first step that is not done
	for step in _seen.get("steps", []):
		var row := UiKit.hbox(8)
		var done: bool = step.get("done", false)
		row.set_meta("done", done)
		row.set_meta("text", str(step.get("text", "")))
		row.set_meta("now", now and not done)
		row.add_child(UiCheckMark.make(done))
		var l := UiKit.wrapped(str(step.get("text", "")), "HudQuiet" if done else "HudBody")
		if now and not done:
			l.add_theme_font_override("font", UiStyle.font(true))
			now = false
		row.add_child(l)
		add_child(row)
	if str(_seen.get("hint", "")) != "":
		var hint := UiKit.wrapped(_seen["hint"], "HudQuiet")
		hint.set_meta("done", true) # the first to go when room is short
		hint.set_meta("text", _seen["hint"])
		add_child(hint)
	if str(_seen.get("how", "")) != "":
		var how := UiKit.wrapped(_seen["how"], "HudBody")
		how.set_meta("done", false) # stays longer than the hint
		how.set_meta("text", _seen["how"])
		add_child(how)


## The heading, with the same mark as leads there, over a hairline.
class UiMissionHead:
	extends HBoxContainer
	var known := true
	var lit := 0.0

	func _draw() -> void:
		if lit > 0.0:
			draw_rect(Rect2(Vector2(-8, -4), size + Vector2(16, 8)), Color(UiStyle.good(), 0.35 * lit))
		draw_line(Vector2(0, size.y + 1), Vector2(size.x, size.y + 1), Color(UiStyle.LINE, 0.8))
		if known:
			UiHudDraw.goal(self, Vector2(8, size.y * 0.5), 4.5, UiStyle.good())

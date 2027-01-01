class_name UiHintList
extends VBoxContainer
## What you can do right now, bottom right, key cap last.

var controls: UiControls
var _seen: Array = []
var _tool: Label


static func make(c: UiControls) -> UiHintList:
	var h := UiHintList.new()
	h.controls = c
	h.add_theme_constant_override("separation", 9)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return h


static func words(p: Dictionary) -> String:
	var t := str(p.get("text", ""))
	if str(p.get("off", "")) != "": return "%s: %s" % [t, p["off"]]
	return t + " (hold)" if p.get("hold", false) else t


func show_state(s: UiState) -> void:
	var tool := ""
	if s.context == "foot":
		# Both are null with empty hands.
		if s.person.get("carrying"): tool = "Carrying %s" % s.person["carrying"]
		elif s.person.get("tool"): tool = str(s.person["tool"])
	var next_keys := UiFlightHints.of(s, controls) + UiFlightHints.floating(s)
	var said := next_keys.map(func(p: Dictionary) -> String: return p["action"])
	var prompts := next_keys + s.prompts.filter(func(p: Dictionary) -> bool: return not p.get("action", "") in said) + UiFlightHints.dampeners(s)
	var unset := _unset(prompts)
	var next := [tool, prompts, unset]
	if next == _seen:
		return
	_seen = [tool, prompts.duplicate(true), unset]
	UiKit.clear(self)
	if tool != "":
		_tool = UiKit.label(tool, "HudSmall")
		_tool.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		add_child(_tool)
	for p in prompts:
		if not UiActions.ALL.has(p.get("action", "")):
			continue
		# A key that is needed and not set still shows, with where to set it, said once.
		var k := UiKeyHint.make(p["action"], words(p) + (" (set it in Settings)" if p["action"] == unset else ""), controls, true)
		if str(p.get("off", "")) != "":
			k.modulate.a = 0.6
		add_child(k)


## The first of these with no key on what is held, or "".
func _unset(prompts: Array) -> String:
	var device := controls.device if controls else "keys"
	for p in prompts:
		var id: String = p.get("action", "")
		if UiActions.ALL.has(id) and UiBindings.parse(UiBindings.shared().get_binding(id, device)).is_empty():
			return id
	return ""


## The first prompts matter most, so the last are cut first.
func fit(height: float, width: float) -> void:
	for c in get_children():
		c.visible = true
		if c is UiKeyHint:
			c.fold(width)
	for i in range(get_child_count() - 1, 0, -1):
		if get_combined_minimum_size().y <= height:
			return
		get_child(i).visible = false

class_name UiPartyList
extends VBoxContainer
## Who is with you and who is talking, above the status block.

var _seen: Array = []


static func make() -> UiPartyList:
	var p := UiPartyList.new()
	p.add_theme_constant_override("separation", 2)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p


## [[name, talking, note]]. Talkers come first, so they are the last to be cut.
static func rows(s: UiState, everyone := true) -> Array:
	var out: Array = []
	if s.mic_live:
		out.append(["You", true, "Talking"])
	var named: Array = []
	for c in s.crew:
		if c.get("you", false) or not c.get("online", false):
			continue
		var on: bool = c.get("talking", false) or c.get("name") in s.talking
		named.append(c.get("name"))
		if on: out.append([c["name"], true, ""])
	for n in s.talking:
		if n not in named: out.append([n, true, ""])
	if everyone:
		for c in s.crew:
			if c.get("name") in named and not out.any(func(r: Array) -> bool: return r[0] == c["name"]):
				out.append([c["name"], false, ""])
	return out


func show_state(s: UiState, everyone := true) -> void:
	var next := rows(s, everyone)
	if next == _seen:
		return
	_seen = next
	UiKit.clear(self)
	for r in next:
		var h := UiKit.hbox(8)
		h.add_child(UiTalkMark.make(r[1]))
		h.add_child(UiKit.label(r[0], "HudStrong" if r[1] else "HudQuiet"))
		if r[2] != "":
			h.add_child(UiKit.label(r[2], "HudQuiet"))
		add_child(h)


func fit(height: float) -> void:
	for c in get_children():
		c.visible = true
	for i in range(get_child_count() - 1, -1, -1):
		if get_combined_minimum_size().y <= height:
			return
		get_child(i).visible = false

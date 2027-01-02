class_name UiPartyList
extends VBoxContainer
## Who is with you and who is talking, above the status block.

const WIDEST := 230.0

var _seen: Array = []


static func make() -> UiPartyList:
	var p := UiPartyList.new()
	p.add_theme_constant_override("separation", 2)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p


## [[name, talking, note]]. The note says on which radio channel. Talkers come first, so they are the last to be cut.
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
		if on: out.append([c["name"], true, s.talking_on.get(c["name"], "")])
	for n in s.talking:
		if n not in named: out.append([n, true, s.talking_on.get(n, "")])
	if everyone:
		for c in s.crew:
			if c.get("name") in named and not out.any(func(r: Array) -> bool: return r[0] == c["name"]):
				out.append([c["name"], false, "Muted" if c["name"] in s.muted else ""])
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
		var l := UiKit.label(r[0], "HudStrong" if r[1] else "HudQuiet")
		# Names can be long, and there is a picture to look at.
		if UiStyle.font(r[1]).get_string_size(l.text, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x > WIDEST:
			l.custom_minimum_size.x = WIDEST
			l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		h.add_child(l)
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

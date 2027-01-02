class_name UiSpeech
extends VBoxContainer
## Subtitles, typed messages and sound descriptions, top left, name in bold.

const MOST := 5
## Described sounds shown at once, and the least seconds each stays, so that one is not told over and over.
const SOUNDS := 3
const AGAIN := 4.0
const SMALLEST := 14

var state: UiState
## Over a menu the plate is always there.
var over_menu := false:
	set(v):
		if v != over_menu:
			over_menu = v
			restyle()


static func make(s: UiState) -> UiSpeech:
	var v := UiSpeech.new()
	v.state = s
	v.add_theme_constant_override("separation", 6)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	s.said.connect(v.add)
	return v


## Seconds a line stays: time to notice it, then a slow reading speed.
static func reading_time(text: String) -> float:
	return clampf(1.8 + text.length() * 0.07, 3.0, 12.0)


static func wanted(line: Dictionary) -> bool:
	if str(line.get("text", "")).strip_edges() == "":
		return false
	match str(line.get("kind", "speech")):
		"speech": return UiSettings.shared().get_value("subtitles")
		"sound": return UiSettings.shared().get_value("sound_captions")
	return true # typed messages and system lines have no sound to hear


func add(line: Dictionary) -> void:
	if not wanted(line):
		return
	var sound: bool = line.get("kind", "") == "sound"
	# "Gunshots, behind left": the same gunshots, wherever they are now.
	var what := str(line["text"]).get_slice(",", 0) if sound else ""
	for c: Node in get_children():
		if sound and c.get_meta("sound") == what:
			var old := c as RichTextLabel
			old.set_meta("left", maxf(reading_time(line["text"]), AGAIN))
			old.modulate.a = 1.0
			if old.get_parsed_text() != "[%s]" % line["text"]:
				old.clear()
				old.add_text("[%s]" % line["text"])
			return
	var r := RichTextLabel.new()
	r.fit_content = true
	r.scroll_active = false
	r.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.set_meta("left", maxf(reading_time(line["text"]), AGAIN if sound else 0.0))
	r.set_meta("sound", what)
	_style(r)
	var who := str(line.get("who", ""))
	if sound:
		r.add_text("[%s]" % line["text"])
	else:
		if who != "":
			var chan := UiGameLink.variant(line.get("channel", ""))[0] as String
			r.push_bold()
			r.add_text(who)
			r.pop()
			r.add_text(" (party)  " if chan == "Party" else "  ")
		r.add_text(str(line["text"]))
	add_child(r)
	# Speech wins: sounds make way for it and for each other, the one longest unheard first.
	while _sounds().size() > SOUNDS or (get_child_count() > MOST and not _sounds().is_empty()):
		var least: Node = _sounds()[0]
		for c: Node in _sounds():
			if c.get_meta("left") < least.get_meta("left"):
				least = c
		_drop(least.get_index())
	while get_child_count() > MOST:
		_drop(0)


func _sounds() -> Array[Node]:
	return get_children().filter(func(c: Node) -> bool: return c.get_meta("sound") != "")


func lines() -> PackedStringArray:
	var out := PackedStringArray()
	for c in get_children():
		if c.visible:
			out.append((c as RichTextLabel).get_parsed_text())
	return out


func tick(dt: float) -> void:
	for i in range(get_child_count() - 1, -1, -1):
		var c := get_child(i)
		c.set_meta("left", c.get_meta("left") - dt)
		if c.get_meta("left") <= 0.0:
			_drop(i)
		else:
			c.modulate.a = clampf(c.get_meta("left") * 3.0, 0, 1)


## Hides the oldest lines until the rest fit. The newest always shows.
## Older lines go first. A newest line too long for the room, as typed ones can be, gets smaller letters.
func fit(height: float) -> void:
	var total := 0.0
	var order := get_children()
	order.reverse()
	# What is said comes before what is only heard.
	order = order.filter(func(c: Node) -> bool: return c.get_meta("sound") == "") + order.filter(func(c: Node) -> bool: return c.get_meta("sound") != "")
	for i in order.size():
		var c := order[i] as RichTextLabel
		var letters := UiStyle.px(UiStyle.SIZE_BODY)
		if i == 0:
			while _height(c, letters) > height and letters > SMALLEST:
				letters -= 1
		for k in ["normal_font_size", "bold_font_size"]:
			if c.get_theme_font_size(k) != letters:
				c.add_theme_font_size_override(k, letters)
		total += _height(c, letters)
		c.visible = total <= height or i == 0


func _height(c: RichTextLabel, letters: int) -> float:
	var tall := 6.0 + UiStyle.font(true).get_multiline_string_size(c.get_parsed_text(), HORIZONTAL_ALIGNMENT_LEFT, maxf(size.x - 12.0, 40.0), letters).y
	return tall + 12.0 if UiSettings.shared().get_value("subtitle_plate") else tall


func restyle() -> void:
	for c in get_children():
		_style(c)


func _drop(i: int) -> void:
	var c := get_child(i)
	remove_child(c)
	c.queue_free()


func _style(r: RichTextLabel) -> void:
	r.add_theme_font_override("normal_font", UiStyle.font())
	r.add_theme_font_override("bold_font", UiStyle.font(true))
	for k in ["normal_font_size", "bold_font_size"]:
		r.add_theme_font_size_override(k, UiStyle.px(UiStyle.SIZE_BODY))
	r.add_theme_color_override("default_color", UiStyle.TEXT)
	r.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.75))
	r.add_theme_constant_override("shadow_offset_x", 0)
	r.add_theme_constant_override("shadow_offset_y", 1)
	r.add_theme_constant_override("shadow_outline_size", 5)
	var plate: bool = over_menu or UiSettings.shared().get_value("subtitle_plate")
	r.add_theme_stylebox_override("normal", UiStyle.box(Color(0, 0, 0, 0.75), Color.TRANSPARENT, 0, 6) if plate else StyleBoxEmpty.new())

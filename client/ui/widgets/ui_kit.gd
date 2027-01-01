class_name UiKit
extends RefCounted
## Small builders so every screen is made of the same parts.


static func label(text: String, style := "Body", tone := "") -> Label:
	var l := Label.new()
	l.text = text
	l.theme_type_variation = style
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if tone != "":
		l.add_theme_color_override("font_color", UiStyle.tone(tone))
	return l


static func wrapped(text: String, style := "Body") -> Label:
	var l := label(text, style)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


static func vbox(gap := 8) -> VBoxContainer:
	var b := VBoxContainer.new()
	b.add_theme_constant_override("separation", gap)
	return b


static func hbox(gap := 8) -> HBoxContainer:
	var b := HBoxContainer.new()
	b.add_theme_constant_override("separation", gap)
	return b


static func space() -> Control:
	var c := Control.new()
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return c


static func line() -> HSeparator:
	return HSeparator.new()


## "Fuel needed ........ 11%" with a hairline below.
static func fact(name: String, value: String, tone := "") -> VBoxContainer:
	var v := vbox(5)
	var h := hbox(16)
	h.add_child(label(name, "Body"))
	# A long value takes more lines, not a wider panel.
	var l := wrapped(value, "Strong")
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	l.custom_minimum_size.x = minf(UiStyle.font(true).get_string_size(value, HORIZONTAL_ALIGNMENT_LEFT, -1, UiStyle.px(UiStyle.SIZE_BODY)).x + 4.0, UiStyle.px(120))
	if tone != "":
		l.add_theme_color_override("font_color", UiStyle.tone(tone))
	h.add_child(l)
	v.add_child(h)
	v.add_child(line())
	return v


static func button(text: String, pressed: Callable, style := "") -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_ALL
	if style != "":
		b.theme_type_variation = style
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.pressed.connect(pressed)
	return b


static func clear(node: Node) -> void:
	for c in node.get_children():
		node.remove_child(c)
		c.queue_free()


static func scroll(content: Control) -> ScrollContainer:
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.follow_focus = true
	s.scroll_hint_mode = ScrollContainer.SCROLL_HINT_MODE_ALL # a shade where there is more that way
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.add_child(content)
	return s

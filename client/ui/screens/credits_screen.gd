class_name UiCreditsScreen
extends UiScreen
## Credits and full licence texts, read from the files and the engine themselves.

const FONT_LICENCE := "res://assets/fonts/OFL-Barlow.txt"
const PAGES: Array[String] = ["Tamberlight", "Barlow fonts", "Godot Engine", "Libraries in Godot"]

var page := ""
var _text: VBoxContainer
var _scroll: ScrollContainer
var _buttons := {}


func build() -> void:
	var v := UiKit.vbox(18)
	body.add_child(v)
	v.add_child(UiKit.label("Credits", "Title"))
	var cols := UiKit.hbox(48)
	cols.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(cols)
	var list := UiKit.vbox(0)
	var side := UiKit.scroll(list)
	side.size_flags_stretch_ratio = 0.35
	cols.add_child(side)
	var group := ButtonGroup.new()
	for p in PAGES:
		var b := UiKit.button(p, open_page.bind(p), "RowButton")
		b.toggle_mode = true
		b.button_group = group
		b.focus_entered.connect(open_page.bind(p))
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		list.add_child(b)
		_buttons[p] = b
	_text = UiKit.vbox(12)
	_scroll = UiKit.scroll(_text)
	_scroll.focus_mode = Control.FOCUS_ALL
	_scroll.add_theme_stylebox_override("focus", UiStyle.box(Color.TRANSPARENT, UiStyle.FILL, 1, 0))
	_scroll.gui_input.connect(_scroll_keys)
	cols.add_child(_scroll)
	UiPauseScreen.menu_hints(self, [["Arrows", "D-pad", "Choose and scroll"], ["Esc", "B", "Back"]])
	open_page(PAGES[0])


func open_page(p: String) -> void:
	if p == page: return
	page = p
	_buttons[p].button_pressed = true
	UiKit.clear(_text)
	_scroll.scroll_vertical = 0
	match p:
		"Tamberlight":
			_text.add_child(UiKit.label("Tamberlight", "Heading"))
			_text.add_child(UiKit.wrapped("An original game. Designed and directed by Stephen, built with Claude."))
			_text.add_child(UiKit.label("Made with", "Heading"))
			_text.add_child(UiKit.fact("Godot Engine", "MIT licence"))
			_text.add_child(UiKit.fact("Barlow and Barlow Condensed", "SIL Open Font Licence 1.1"))
			_text.add_child(UiKit.wrapped("Barlow was drawn by Jeremy Tribby and the Barlow project authors.", "Quiet"))
		"Barlow fonts":
			_long(FileAccess.get_file_as_string(FONT_LICENCE))
		"Godot Engine":
			_long(Engine.get_license_text())
		"Libraries in Godot":
			var out := ""
			for c in Engine.get_copyright_info():
				out += c["name"] + "\n"
				for part in c["parts"]:
					for who in part["copyright"]:
						out += "  (c) %s\n" % who
					out += "  Licence: %s\n" % part["license"]
				out += "\n"
			var texts := Engine.get_license_info()
			for l in texts:
				out += "%s\n\n%s\n\n" % [l, texts[l]]
			_long(out)


## One label per paragraph block, so a very long text stays quick to lay out.
func _long(text: String) -> void:
	var lines := text.split("\n")
	for i in range(0, lines.size(), 60):
		_text.add_child(UiKit.wrapped("\n".join(lines.slice(i, i + 60)), "Long"))


func _scroll_keys(e: InputEvent) -> void:
	var step := 0
	if e.is_action_pressed("ui_down", true): step = 90
	elif e.is_action_pressed("ui_up", true): step = -90
	elif e.is_action_pressed("ui_page_down", true): step = int(_scroll.size.y * 0.9)
	elif e.is_action_pressed("ui_page_up", true): step = -int(_scroll.size.y * 0.9)
	elif e.is_action_pressed("ui_left"):
		_buttons[page].grab_focus()
		_scroll.accept_event()
	if step != 0:
		_scroll.scroll_vertical += step
		_scroll.accept_event()

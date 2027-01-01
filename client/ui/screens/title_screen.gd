class_name UiTitleScreen
extends UiScreen
## First screen. The live scene shows through; only the left edge is darkened for reading.
## Emits play_here, and go with "servers", "settings", "credits" or "quit".

signal play_here(player_name: String)
signal test_here(player_name: String, fresh: bool) ## fresh: throw the old test world away

const WORDS := [
	["Single player", "The whole game on your own, on this computer. Its character, progress and property stay separate from multiplayer."],
	["Multiplayer", "Join a server, or let friends join you. Nothing comes over from single player."],
	["Test mode", "A separate world for trying things. Go anywhere at once, fly any finished ship, and have everything unfinished switched on. Your own worlds are not touched."],
	["Settings", "Text, comfort, controls, sound and picture."],
	["Credits", "Who and what made this."],
	["Quit", "Close the game."],
]

var about: Label
var confirm: UiPauseScreen.Confirm
var status: Label


func build() -> void:
	cover = 0.0
	var g := Gradient.new()
	g.set_color(0, Color(UiStyle.DARK, 0.82))
	g.set_color(1, Color(UiStyle.DARK, 0.0))
	var t := GradientTexture2D.new()
	t.gradient = g
	var shade := TextureRect.new()
	shade.texture = t
	shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shade.stretch_mode = TextureRect.STRETCH_SCALE
	shade.anchor_right = 0.6
	shade.anchor_bottom = 1.0
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(shade)
	move_child(shade, 0)

	var v := UiKit.vbox(0)
	v.size_flags_vertical = Control.SIZE_EXPAND | Control.SIZE_SHRINK_END
	var mark := UiKit.label("Tamberlight", "HudTitle")
	var spaced := FontVariation.new()
	spaced.base_font = UiStyle.font(true)
	spaced.spacing_glyph = 2
	mark.add_theme_font_override("font", spaced)
	mark.add_theme_font_size_override("font_size", 88) # artwork, so it ignores the text size setting
	v.add_child(mark)
	var gap := Control.new()
	gap.custom_minimum_size.y = 8 if UiStyle.px(100) >= 135 else 28 # large words need the height lower down
	v.add_child(gap)
	var list := UiKit.vbox(0)
	list.custom_minimum_size.x = 380
	list.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	v.add_child(list)
	for w in WORDS:
		var b := UiKit.button(w[0], _chosen.bind(w[0]), "WordButton")
		b.focus_entered.connect(func() -> void: about.text = w[1])
		b.mouse_entered.connect(b.grab_focus)
		list.add_child(b)
	var under := Control.new() # the words about a choice are not part of the last one
	under.custom_minimum_size.y = UiStyle.px(10)
	v.add_child(under)
	about = UiKit.wrapped("", "HudQuiet")
	status = UiKit.wrapped("", "HudBody")
	status.hide()
	var foot := UiKit.vbox(4)
	foot.custom_minimum_size.y = 60
	foot.add_child(status) # first, so that large text does not push it off the screen
	foot.add_child(about)
	v.add_child(foot)
	var s := UiKit.scroll(v)
	body.add_child(s)
	v.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.alignment = BoxContainer.ALIGNMENT_END
	show_hints([["Enter", "A", "Choose"], ["F5", "Y", "Speed test"]])
	hints.add_child(UiKit.space())
	hints.add_child(UiKit.label("Playing as %s" % UiServersScreen.saved_name(), "HudQuiet"))
	var version: String = str(ProjectSettings.get_setting("application/config/version", ""))
	if version != "":
		hints.add_child(UiKit.label("Version %s" % version, "HudQuiet"))


## Shown after a failed start or a lost connection.
func show_status(text: String, tone := "") -> void:
	status.text = text
	status.visible = text != ""
	status.add_theme_color_override("font_color", UiStyle.tone(tone))


func _chosen(word: String) -> void:
	match word:
		"Single player": play_here.emit(UiServersScreen.saved_name())
		"Multiplayer": go.emit("servers")
		"Test mode": _ask_test()
		_: go.emit(word.to_lower())


func _ask_test() -> void:
	confirm = UiPauseScreen.Confirm.ask(self, "Test mode",
		"Go on in the test world as you left it, or begin a new one? A new one throws the old test world away, and nothing else.",
		"Begin a new one", func() -> void: test_here.emit(UiServersScreen.saved_name(), true),
		"Go on", func() -> void: test_here.emit(UiServersScreen.saved_name(), false))


func back() -> bool:
	return UiPauseScreen.Confirm.dismiss(confirm)

class_name UiStyle
extends RefCounted
## Colours, type and the shared Theme. Numbers come from docs/STYLE_GUIDE.md section 4,
## on a 1440 x 810 reference screen.

const REF := Vector2(1440, 810)
const MARGIN := 48.0
const HUD_SIDE := 90.0

const TEXT := Color("ffffff")
const TITLE := Color("d9ecec")
const SECONDARY := Color("b5c4c4")
const FILL := Color("d5e9ea")
const DARK := Color("0e1416")
const SLATE := Color("111c1e")
const LINE := Color(1, 1, 1, 0.22)
const TRACK := Color(1, 1, 1, 0.2)
const TINT := Color(1, 1, 1, 0.15)
const PLATE := Color(0, 0, 0, 0.6)
const SCAN := Color("bfefe6")

const SIZE_TITLE := 34
const SIZE_HEADING := 24
const SIZE_ROW := 21
const SIZE_BODY := 19
const SIZE_SMALL := 17

## good, attention, danger, best. The second and third sets stay apart for red-green
## and blue-yellow colour blindness. A word or a shape always goes with the colour.
const PALETTES := {
	"standard": [Color("7ccb92"), Color("f19f5c"), Color("e1785b"), Color("facb95")],
	"red_green": [Color("7cc4f0"), Color("f2d06b"), Color("e8703a"), Color("fff4dc")],
	"blue_yellow": [Color("6fd3c0"), Color("f0a3b0"), Color("e5533d"), Color("f7d4da")],
}

static var _theme: Theme
static var _fonts := {}


static func good() -> Color: return _status(0)
static func attention() -> Color: return _status(1)
static func danger() -> Color: return _status(2)
static func best() -> Color: return _status(3)


static func _status(i: int) -> Color:
	var key: String = UiSettings.shared().get_value("colours")
	return PALETTES.get(key, PALETTES["standard"])[i]


## Colour for a danger, damage or weather word.
static func tone(name: String) -> Color:
	match name:
		"good", "low": return good()
		"attention", "warn": return attention()
		"danger", "high": return danger()
		"best": return best()
		"quiet": return SECONDARY
	return TEXT


## Font size after the player's text size setting. For custom drawing; labels use the theme.
static func px(size: int) -> int:
	return int(round(size * float(UiSettings.shared().get_value("text_scale"))))


static func font(strong := false) -> Font:
	return _font("BarlowCondensed-SemiBold" if strong else "BarlowCondensed-Medium")


static func long_font() -> Font:
	return _font("Barlow-Regular")


static func _font(file: String) -> Font:
	if _fonts.has(file):
		return _fonts[file]
	var path := "res://assets/fonts/%s.ttf" % file
	var found: Font = load(path) if ResourceLoader.exists(path) else null
	if found == null:
		push_error("Font missing: %s" % path)
		found = ThemeDB.fallback_font
	_fonts[file] = found
	return found


static func theme() -> Theme:
	if _theme == null:
		_theme = Theme.new()
		_build(_theme)
	return _theme


## Called when text size or colours change. Every label using the theme follows.
static func refresh() -> void:
	if _theme != null:
		_build(_theme)


static func _build(t: Theme) -> void:
	t.default_font = font()
	t.default_font_size = px(SIZE_BODY)
	for v in [
		["Title", SIZE_TITLE, true, TITLE], ["Heading", SIZE_HEADING, true, TITLE],
		["Row", SIZE_ROW, true, TEXT], ["Body", SIZE_BODY, false, TITLE],
		["Strong", SIZE_BODY, true, TEXT], ["Quiet", SIZE_BODY, false, SECONDARY],
		["Small", SIZE_SMALL, false, SECONDARY], ["Number", SIZE_TITLE, false, TEXT],
	]:
		t.set_type_variation(v[0], "Label")
		t.set_font("font", v[0], font(v[2]))
		t.set_font_size("font_size", v[0], px(v[1]))
		t.set_color("font_color", v[0], v[3])
	# Text laid straight over the world.
	for v in ["Title", "Heading", "Row", "Body", "Strong", "Quiet", "Small", "Number"]:
		t.set_type_variation("Hud" + v, v)
		t.set_color("font_shadow_color", "Hud" + v, Color(0, 0, 0, 0.75))
		t.set_constant("shadow_offset_x", "Hud" + v, 0)
		t.set_constant("shadow_offset_y", "Hud" + v, 1)
		t.set_constant("shadow_outline_size", "Hud" + v, 5)
	t.set_type_variation("Long", "Label")
	t.set_font("font", "Long", long_font())
	t.set_font_size("font_size", "Long", px(SIZE_SMALL))
	t.set_color("font_color", "Long", TITLE)

	for b in ["Button", "OptionButton", "LineEdit"]:
		t.set_font("font", b, font(b != "LineEdit"))
		t.set_font_size("font_size", b, px(SIZE_ROW if b != "LineEdit" else SIZE_BODY))
	for b in ["Button", "OptionButton"]:
		for s in ["font_color", "font_hover_color", "font_focus_color"]:
			t.set_color(s, b, TEXT)
		t.set_color("font_pressed_color", b, DARK)
		t.set_color("font_hover_pressed_color", b, DARK)
		t.set_color("font_disabled_color", b, Color(SECONDARY, 0.6))
		t.set_stylebox("normal", b, box(Color(0, 0, 0, 0.2), FILL, 1))
		t.set_stylebox("hover", b, box(TINT, FILL, 1))
		t.set_stylebox("focus", b, box(Color(1, 1, 1, 0.1), FILL, 2))
		t.set_stylebox("pressed", b, box(FILL, FILL, 1))
		t.set_stylebox("hover_pressed", b, box(FILL, FILL, 1))
		t.set_stylebox("disabled", b, box(Color.TRANSPARENT, LINE, 1))
	# A list row: hairline below, tint and 2 px line above when chosen or focused.
	t.set_type_variation("RowButton", "Button")
	t.set_stylebox("normal", "RowButton", _row(Color.TRANSPARENT, false))
	t.set_stylebox("hover", "RowButton", _row(Color(1, 1, 1, 0.07), false))
	t.set_stylebox("pressed", "RowButton", _row(TINT, true))
	t.set_stylebox("hover_pressed", "RowButton", _row(TINT, true))
	t.set_stylebox("focus", "RowButton", _row(Color(1, 1, 1, 0.08), true))
	t.set_stylebox("disabled", "RowButton", _row(Color.TRANSPARENT, false))
	for s in ["font_pressed_color", "font_hover_pressed_color"]:
		t.set_color(s, "RowButton", TEXT)
	# A bare word, as in the title menu.
	t.set_type_variation("WordButton", "RowButton")
	t.set_font_size("font_size", "WordButton", px(SIZE_HEADING))

	t.set_stylebox("normal", "LineEdit", box(Color(0, 0, 0, 0.35), LINE, 1))
	t.set_stylebox("focus", "LineEdit", box(Color(0, 0, 0, 0.35), FILL, 2))
	t.set_color("font_color", "LineEdit", TEXT)
	t.set_color("font_placeholder_color", "LineEdit", Color(SECONDARY, 0.7))
	t.set_color("caret_color", "LineEdit", FILL)
	t.set_stylebox("panel", "PanelContainer", box(Color(DARK, 0.9), Color.TRANSPARENT, 0, 20))
	t.set_type_variation("Plate", "PanelContainer")
	t.set_stylebox("panel", "Plate", box(PLATE, Color.TRANSPARENT, 0, 6))
	t.set_stylebox("panel", "PopupMenu", box(DARK, LINE, 1, 8))
	t.set_stylebox("hover", "PopupMenu", box(TINT, Color.TRANSPARENT, 0, 4))
	t.set_font("font", "PopupMenu", font())
	t.set_font_size("font_size", "PopupMenu", px(SIZE_BODY))
	t.set_stylebox("separator", "HSeparator", _line())
	t.set_constant("separation", "HSeparator", 1)
	for c in ["VBoxContainer", "HBoxContainer"]:
		t.set_constant("separation", c, 8)
	var track := box(TRACK, Color.TRANSPARENT, 0, 0)
	track.content_margin_top = 2
	track.content_margin_bottom = 2
	t.set_stylebox("slider", "HSlider", track)
	t.set_stylebox("grabber_area", "HSlider", box(FILL, Color.TRANSPARENT, 0, 0))
	t.set_stylebox("grabber_area_highlight", "HSlider", box(TEXT, Color.TRANSPARENT, 0, 0))
	var bar := box(Color(1, 1, 1, 0.05), Color.TRANSPARENT, 0, 0)
	bar.content_margin_left = 10
	bar.content_margin_right = 2
	bar.border_width_left = 8 # a clear gap, so that numbers on the right do not touch it
	t.set_stylebox("scroll", "VScrollBar", bar)
	for s in ["grabber", "grabber_highlight", "grabber_pressed"]:
		var grip := box(Color(FILL, 0.5), Color.TRANSPARENT, 0, 0)
		grip.border_width_left = 8
		t.set_stylebox(s, "VScrollBar", grip)


static func box(fill: Color, line: Color, width: int, pad := 10) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = fill
	s.border_color = line
	s.set_border_width_all(width)
	s.set_content_margin_all(pad)
	s.anti_aliasing = false
	return s


static func _row(fill: Color, chosen: bool) -> StyleBoxFlat:
	var s := box(fill, FILL if chosen else LINE, 0)
	if chosen:
		s.border_width_top = 2
	else:
		s.border_width_bottom = 1
	s.content_margin_top = 8
	s.content_margin_bottom = 8
	return s


static func _line() -> StyleBoxLine:
	var s := StyleBoxLine.new()
	s.color = LINE
	s.thickness = 1
	return s

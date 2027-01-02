## The character creator: pages down the left, the choices beside them, the person in the middle and the sliders of
## the page on the right. Nothing is sent until Done. It changes nothing about how anyone moves, fights or is paid.
## All of it is free once, for somebody new, and in a test world. After that it opens as "restyle", at the counter of a
## stylist or a clinic, with only what is done there, and is paid for.
class_name UiLookScreen
extends UiScreen

const PAGES: Array[String] = ["Body", "Face", "Eyes", "Hair", "Skin", "Marks"]
## The four builds, by what can be seen of them. art/character/people.py says who they are.
const BUILDS := {"body_m": "Average, tallest", "body_m2": "Heavy, tall", "body_f": "Average, middle height", "body_f2": "Wiry, shortest"}
## The features, in groups, with the words for them.
const FEATURES := [
	["Nose", [["nose", "Nose length"], ["nose_wide", "Nose width"], ["nose_tip", "Nose tip"], ["bridge", "Nose bridge"], ["hook", "Nose hook"]]],
	["Chin and jaw", [["chin", "Chin length"], ["chin_wide", "Chin width"], ["jaw", "Jaw width"]]],
	["Cheeks", [["cheeks", "Cheek fullness"], ["cheekbones", "Cheekbones"]]],
	["Mouth", [["mouth", "Mouth width"], ["mouth_high", "Mouth height"], ["lips", "Lip fullness"], ["smile", "Smile"]]],
	["Head", [["face_long", "Face length"], ["ears", "Ears"], ["old", "Age in the face"]]],
]
const EYE_FEATURES := [["eye_open", "Eye opening"], ["eye_slant", "Eye slant"], ["eye_fold", "Eyelid fold"], ["brow", "Brow height"]]
const HAIR_WORDS := {"bald": "None", "crop": "Cropped", "short": "Short", "curls": "Curls", "tail": "Tied back", "bun": "Bun", "bob": "Bob", "half": "Shaved side"}
const BEARD_WORDS := {"none": "None", "short": "Short", "full": "Full", "moustache": "Moustache"}
const HAIR_COLOURS := [["Black", [22, 19, 18]], ["Soft black", [40, 34, 31]], ["Dark brown", [70, 50, 36]], ["Brown", [92, 58, 38]],
	["Chestnut", [112, 62, 36]], ["Auburn", [126, 50, 30]], ["Ginger", [170, 84, 38]], ["Sandy", [160, 124, 78]], ["Blonde", [196, 162, 102]],
	["Pale blonde", [222, 200, 152]], ["White", [224, 222, 214]], ["Blue", [44, 74, 132]], ["Green", [58, 104, 60]],
	["Violet", [98, 58, 118]], ["Red", [156, 34, 34]], ["Pink", [200, 104, 136]]]
const EYE_COLOURS := [["Deep brown", [58, 36, 24]], ["Brown", [104, 76, 44]], ["Amber", [150, 100, 38]], ["Hazel", [118, 104, 56]],
	["Green", [82, 106, 92]], ["Grey", [110, 120, 124]], ["Blue", [74, 112, 150]], ["Pale blue", [136, 168, 190]]]
const LIP_COLOURS := [["Rose", [150, 60, 60]], ["Red", [160, 30, 34]], ["Coral", [190, 86, 70]], ["Pink", [188, 98, 122]],
	["Berry", [116, 32, 66]], ["Plum", [86, 40, 74]], ["Brown", [122, 72, 54]], ["Black", [28, 22, 26]]]
const SHADOW_COLOURS := [["Smoke", [90, 70, 80]], ["Black", [30, 28, 32]], ["Brown", [110, 74, 52]], ["Copper", [166, 98, 56]],
	["Gold", [176, 140, 66]], ["Green", [56, 104, 80]], ["Blue", [54, 82, 140]], ["Violet", [106, 66, 128]]]
## Places to start from, by how they look: the words, the tone and a dab of it.
const TONES := [["Fair", 8, [236, 201, 178]], ["Light", 25, [219, 172, 140]], ["Medium", 42, [190, 138, 103]],
	["Tan", 60, [153, 103, 71]], ["Brown", 76, [110, 72, 50]], ["Deep", 92, [72, 47, 36]]]
## What is done at each counter: the title, the pages with the names they have there, and the single things. An empty list
## means all that no other counter does. The same split is in crates/tl-core/src/look.rs, which decides.
const WORKS := {
	"term_stylist": {"name": "Stylist", "pages": {"Hair": "Hair", "Marks": "Make-up"}, "does": "Hair, beard, glasses and make-up", "only": [
		"hair", "hair_colour", "grey", "beard", "glasses", "lip_colour", "shadow_colour",
		"marks.stubble", "marks.blush", "marks.liner", "marks.shadow", "marks.lipstick"]},
	"term_clinic": {"name": "Clinic", "pages": {"Body": "Body", "Face": "Face", "Eyes": "Eyes", "Skin": "Skin", "Marks": "Scars"}, "does": "Face, body, eyes, skin and scars", "only": []},
}
const STEP := 5 ## what one press of left or right moves a slider
const WAIT_S := 8.0

var look := {}
var page := ""
var first := false ## there was no look when this opened
var chosen := false ## Done went through
var at_counter := false ## opened at a stylist or a clinic, which `state.counter` names
var work := {} ## the row of WORKS, or {} when all of it is free
var price := 0
var stage: LookStage
var confirm: UiPauseScreen.Confirm
var rows := {} ## path to the control that shows it: "skin", "shape.nose", "hair_colour"
var done_button: Button
var undo_button: Button
var redo_button: Button
var note: Label

var _came := {} ## how they looked when this opened
var _money: Label
var _touched := {} ## paths the player has set, which a change of body keeps
var _undo: Array = [] ## [look, touched]
var _redo: Array = []
var _step := "" ## what the last change was, while more of the same belongs to it
var _tabs := {}
var _left: VBoxContainer
var _right: VBoxContainer
var _sends := -1 ## the number the reply will carry, or -1 while nothing is on its way
var _waited := 0.0
var _failed := false ## Done did not go through, so leaving must not depend on it
var _heads_before := {}
var _grab := {} ## what a dragged handle's two shapes were
var _suit: Button
var _framing: Button ## says what the camera would go to
var _rng := RandomNumberGenerator.new()


## A whole look with every number an int, which the server insists on, from whatever part of one there is.
static func tidy(from: Dictionary) -> Dictionary:
	var body: String = from.get("body", "body_m")
	var out := PersonLook.plain(body if body in PersonLook.BODIES else "body_m")
	for k: String in out:
		if not from.has(k) or k == "body":
			continue
		if out[k] is Dictionary:
			for n: String in out[k]:
				out[k][n] = int(from[k].get(n, out[k][n]))
		elif out[k] is Array:
			out[k] = (from[k] as Array).map(func(x: Variant) -> int: return int(x))
		elif out[k] is int:
			out[k] = int(from[k])
		else:
			out[k] = from[k]
	return out


static func value_at(of: Dictionary, path: String) -> Variant:
	return of[path.get_slice(".", 0)][path.get_slice(".", 1)] if "." in path else of[path]


static func set_at(of: Dictionary, path: String, value: Variant) -> void:
	var copy: Variant = value.duplicate() if value is Array else value
	if "." in path:
		of[path.get_slice(".", 0)][path.get_slice(".", 1)] = copy
	else:
		of[path] = copy


static func paths(of: Dictionary) -> Array[String]:
	var out: Array[String] = []
	for k: String in of:
		if of[k] is Dictionary:
			for n: String in of[k]:
				out.append("%s.%s" % [k, n])
		elif k != "body":
			out.append(k)
	return out


## Whether this can be changed here. `path` may also be "body".
func may(path: String) -> bool:
	if work.is_empty():
		return true
	return path in work["only"] if not work["only"].is_empty() else not path in WORKS["term_stylist"]["only"]


func pages() -> Array[String]:
	return PAGES.filter(func(p: String) -> bool: return work.is_empty() or work["pages"].has(p))


## Where somebody who has a look already can change it, in words, from every place that is known.
static func where_to(of: UiState) -> String:
	var out := PackedStringArray()
	for point: String in WORKS:
		var w: Dictionary = WORKS[point]
		var at: Array = of.sites.filter(func(s: Dictionary) -> bool: return w["name"] in s.get("looks", [])).map(func(s: Dictionary) -> String: return s["name"])
		var more := at.size() - 3
		at = at.slice(0, 3)
		if more > 0:
			at.append("%d more on the map" % more)
		var places: String = "" if at.is_empty() else " at " + (at[0] if at.size() == 1 else ", ".join(PackedStringArray(at.slice(0, -1))) + " and " + at[-1])
		out.append("%s: a %s%s, for %s." % [w["does"], String(w["name"]).to_lower(), places, UiWords.credits(int(prices().get(point, 0)))])
	return "\n".join(out)


static func prices() -> Dictionary:
	return ClassDB.class_call_static("GearBook", "look_prices") if ClassDB.class_exists("GearBook") else {}


func build() -> void:
	cover = 0.95
	if at_counter:
		work = WORKS.get(state.counter.get("point", ""), WORKS["term_stylist"])
		price = int(prices().get(WORKS.find_key(work), 0))
	_rng.randomize()
	first = state.look.is_empty()
	look = tidy(state.look) if not first else PersonLook.plain()
	var usual := PersonLook.plain(look["body"])
	for p in paths(look):
		if value_at(look, p) != value_at(usual, p):
			_touched[p] = true
	_came = look.duplicate(true)
	if at_counter: # another body keeps what this counter does not do
		for p in paths(look):
			if not may(p):
				_touched[p] = true

	var v := UiKit.vbox(10)
	body.add_child(v)
	var top := UiKit.hbox(24)
	v.add_child(top)
	top.add_child(UiKit.label(work.get("name", "Your look"), "Title"))
	if at_counter:
		_money = UiKit.label("")
		_money.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		top.add_child(_money)
	var acts := HFlowContainer.new()
	acts.alignment = FlowContainer.ALIGNMENT_END
	acts.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	acts.add_theme_constant_override("h_separation", 8)
	acts.add_theme_constant_override("v_separation", 8)
	top.add_child(acts)
	acts.add_child(UiKit.button("Surprise me", surprise))
	acts.add_child(UiKit.button("Start again", start_again))
	undo_button = UiKit.button("Undo", undo)
	redo_button = UiKit.button("Redo", redo)
	done_button = UiKit.button("Pay " + UiWords.credits(price) if at_counter else "Done", done)
	for b: Button in [undo_button, redo_button, done_button]:
		acts.add_child(b)
	note = UiKit.wrapped("", "Strong")
	note.visible = false
	v.add_child(note)

	var columns := UiKit.hbox(24)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	var tabs := UiKit.vbox(0)
	var side := UiKit.scroll(tabs)
	side.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	columns.add_child(side)
	var group := ButtonGroup.new()
	for p in pages():
		var b := UiKit.button(work.get("pages", {}).get(p, p), open_page.bind(p), "RowButton")
		b.toggle_mode = true
		b.button_group = group
		b.custom_minimum_size.x = UiStyle.px(96)
		tabs.add_child(b)
		_tabs[p] = b
	_left = UiKit.vbox(8)
	columns.add_child(_column(_left))
	var middle := UiKit.vbox(8)
	middle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	middle.size_flags_stretch_ratio = 1.2
	columns.add_child(middle)
	stage = LookStage.new()
	middle.add_child(stage)
	var under := HFlowContainer.new()
	under.alignment = FlowContainer.ALIGNMENT_CENTER
	under.add_theme_constant_override("h_separation", 6)
	under.add_theme_constant_override("v_separation", 6)
	middle.add_child(under)
	under.add_child(UiKit.button("‹ Turn", func() -> void: stage.turn(-PI / 8.0)))
	under.add_child(UiKit.button("Turn ›", func() -> void: stage.turn(PI / 8.0)))
	_framing = UiKit.button("", func() -> void:
		stage.near = 0.0 if stage.near > 0.5 else 1.0
		_name_framing())
	under.add_child(_framing)
	_suit = UiKit.button("", func() -> void:
		stage.wear_suit(not stage.suited)
		_name_clothes())
	under.add_child(_suit)
	_name_clothes()
	_right = UiKit.vbox(6)
	columns.add_child(_column(_right))

	stage.grabbed.connect(_grabbed)
	stage.dragged.connect(_dragged)
	stage.wheeled.connect(_name_framing)
	stage.let_go.connect(func() -> void: _step = "")
	link.replied.connect(_on_reply)
	show_hints([["Enter", "A", "Choose"], ["Left / Right", "D-pad", "Adjust"], ["Delete", "X", "Back to middle"],
		["Page Up / Down", "LB / RB", "Other pages"], ["Esc", "B", "Back"]])
	state.changed.connect(func(part: String) -> void:
		if part == "money":
			_refresh())
	stage.show_look(look)
	open_page(pages()[0])


func _column(content: VBoxContainer) -> ScrollContainer:
	var pad := MarginContainer.new()
	pad.add_theme_constant_override("margin_right", 14)
	pad.add_child(content)
	return UiKit.scroll(pad)


func first_focus() -> void:
	if is_inside_tree() and not is_instance_valid(confirm):
		_tabs[page].grab_focus()


func open_page(p: String) -> void:
	if p == page:
		return
	page = p
	_step = ""
	_tabs[p].button_pressed = true
	rows.clear()
	UiKit.clear(_left)
	UiKit.clear(_right)
	call("_page_" + p.to_lower())
	(_left.get_parent().get_parent() as ScrollContainer).scroll_vertical = 0
	(_right.get_parent().get_parent() as ScrollContainer).scroll_vertical = 0
	stage.handles = p == "Face"
	stage.near = 0.0 if p == "Body" else 1.0
	_name_framing()
	_refresh()


# --- The pages ---

func _page_body() -> void:
	_heading(_left, "Build")
	var group := ButtonGroup.new()
	var buttons := {}
	for b: String in BUILDS:
		var button := UiKit.button(BUILDS[b], set_body.bind(b), "RowButton")
		button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		button.toggle_mode = true
		button.button_group = group
		_left.add_child(button)
		buttons[b] = button
	rows["body"] = Picks.new(buttons)
	_heading(_right, "Figure")
	for s: Array in [["build", "Slim to heavy"], ["chest", "Chest and shoulders"], ["belly", "Belly"], ["arms", "Arms"], ["legs", "Legs"]]:
		_slider(_right, "figure." + s[0], s[1], -100, 100)
	_right.add_child(UiKit.wrapped("Any face, hair and clothes go with any build.", "Quiet"))
	_right.add_child(UiKit.wrapped("How you look changes nothing about how you move, fight or are paid.", "Quiet"))
	if not at_counter:
		_right.add_child(UiKit.wrapped("Later on, a stylist changes your hair and make-up, and a clinic your face and body. Your first look is free.", "Quiet"))


func _page_face() -> void:
	_heading(_left, "Faces to blend")
	_left.add_child(UiKit.wrapped("Up to %d at once. What is left is the build's own." % PersonLook.MOST_HEADS, "Quiet"))
	for h: String in PersonLook.HEADS:
		_slider(_left, "heads." + h, h.capitalize(), 0, 100, "%")
	_right.add_child(UiKit.wrapped("Drag the rings on the face, or set each here. Double click for the middle.", "Quiet"))
	for g: Array in FEATURES:
		_heading(_right, g[0])
		for f: Array in g[1]:
			_slider(_right, "shape." + f[0], f[1], -100, 100)


func _page_eyes() -> void:
	_swatches(_left, "eyes", "Eye colour", EYE_COLOURS)
	_heading(_right, "Shape")
	for f: Array in EYE_FEATURES:
		_slider(_right, "shape." + f[0], f[1], -100, 100)
	if not at_counter: # a stylist has it with the other make-up
		_slider(_right, "marks.liner", "Eye liner", 0, 100, "%")


func _page_hair() -> void:
	_choices(_left, "hair", "Style", HAIR_WORDS)
	_swatches(_left, "hair_colour", "Colour", HAIR_COLOURS)
	_choices(_left, "beard", "Beard", BEARD_WORDS)
	_heading(_left, "Glasses")
	var glasses := UiKit.button("", func() -> void: edit("glasses", not look["glasses"]))
	glasses.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_left.add_child(glasses)
	rows["glasses"] = Switch.new(glasses, "Wearing glasses", "No glasses")
	_slider(_right, "grey", "Gone grey", 0, 100, "%")
	_slider(_right, "marks.stubble", "Stubble", 0, 100, "%")


func _page_skin() -> void:
	_heading(_left, "Start from")
	var flow := _flow(_left)
	var named := UiKit.label("", "Quiet")
	_left.add_child(named)
	var dabs := []
	for t: Array in TONES:
		var s := PaintSwatch.make(t[0], t[2], false)
		s.pressed.connect(edit.bind("skin", t[1]))
		s.focus_entered.connect(func() -> void: named.text = t[0])
		flow.add_child(s)
		dabs.append([s, t[1]])
	var tones := Tones.new(dabs, named)
	for d: Array in dabs:
		d[0].focus_exited.connect(tones.again)
	rows["tones"] = tones
	_slider(_right, "skin", "Tone, fair to deep", 0, 100)
	_slider(_right, "warmth", "Warmth, cool to warm", -100, 100)
	_slider(_right, "marks.freckles", "Freckles", 0, 100, "%")
	if not at_counter:
		_slider(_right, "marks.blush", "Blush", 0, 100, "%")


func _page_marks() -> void:
	if may("lip_colour"):
		_swatches(_left, "lip_colour", "Lipstick colour", LIP_COLOURS)
		_swatches(_left, "shadow_colour", "Eye shadow colour", SHADOW_COLOURS)
		_heading(_right, "Make-up")
		_slider(_right, "marks.lipstick", "Lipstick", 0, 100, "%")
		_slider(_right, "marks.shadow", "Eye shadow", 0, 100, "%")
		if at_counter:
			_slider(_right, "marks.liner", "Eye liner", 0, 100, "%")
			_slider(_right, "marks.blush", "Blush", 0, 100, "%")
	if not may("marks.scar_brow"):
		return
	_heading(_right, "Scars")
	_slider(_right, "marks.scar_brow", "Through the brow", 0, 100, "%")
	_slider(_right, "marks.scar_cheek", "Across the cheek", 0, 100, "%")
	_slider(_right, "marks.scar_lip", "On the lip", 0, 100, "%")


func _heading(to: Control, words: String) -> void:
	to.add_child(UiKit.wrapped(words, "Heading"))


func _flow(to: Control) -> HFlowContainer:
	var flow := HFlowContainer.new()
	flow.add_theme_constant_override("h_separation", 6)
	flow.add_theme_constant_override("v_separation", 6)
	to.add_child(flow)
	return flow


func _slider(to: Control, path: String, words: String, low: int, high: int, unit := "") -> void:
	var s := Slide.new(words, low, high, unit)
	s.adjust.connect(func(v: int, more: bool) -> void: edit(path, v, more))
	s.let_go.connect(func() -> void: _step = "")
	to.add_child(s)
	rows[path] = s


func _choices(to: Control, path: String, words: String, all: Dictionary) -> void:
	_heading(to, words)
	var flow := _flow(to)
	var group := ButtonGroup.new()
	var buttons := {}
	for k: String in all:
		var b := UiKit.button(all[k], edit.bind(path, k))
		b.toggle_mode = true
		b.button_group = group
		flow.add_child(b)
		buttons[k] = b
	rows[path] = Picks.new(buttons)


func _swatches(to: Control, path: String, words: String, all: Array) -> void:
	_heading(to, words)
	var flow := _flow(to)
	var named := UiKit.wrapped("", "Quiet")
	to.add_child(named)
	var dabs := []
	for c: Array in all:
		var s := PaintSwatch.make(c[0], c[1], false)
		s.pressed.connect(edit.bind(path, c[1]))
		flow.add_child(s)
		dabs.append(s)
	var dye := Dyes.new(dabs, named)
	for s: PaintSwatch in dabs:
		s.focus_entered.connect(dye.say.bind(s.tooltip_text))
		s.mouse_entered.connect(dye.say.bind(s.tooltip_text))
		s.focus_exited.connect(dye.say.bind(""))
		s.mouse_exited.connect(dye.say.bind(""))
	rows[path] = dye


# --- Changing the look ---

## Sets one thing. With `more`, it belongs to the change before it, as the steps of one drag do.
func edit(path: String, value: Variant, more := false) -> void:
	if path.begins_with("heads."):
		_head(path.get_slice(".", 1), int(value), more)
		return
	if value is float:
		value = roundi(value) # the server wants whole numbers
	if value_at(look, path) == value:
		_refresh()
		return
	_remember(path, more)
	set_at(look, path, value)
	_touched[path] = true
	_refresh()


## At most MOST_HEADS faces go in, and together no more than the whole: when one is put up past that, the others
## give way in proportion, reckoned from how they stood when this change began.
func _head(head: String, value: int, more: bool) -> void:
	var going := more and _step == "heads." + head
	var from: Dictionary = _heads_before if going else look["heads"].duplicate()
	value = clampi(value, 0, 100)
	var others := 0
	var used := 0
	for h: String in from:
		if h != head and from[h] > 0:
			others += from[h]
			used += 1
	if value > 0 and used >= PersonLook.MOST_HEADS:
		_say("%d faces at most are blended. Take one of them down to nothing first." % PersonLook.MOST_HEADS, "attention")
		_refresh()
		return
	var now: Dictionary = from.duplicate()
	now[head] = value
	if others + value > 100:
		for h: String in now:
			if h != head:
				now[h] = now[h] * (100 - value) / others
	if now == look["heads"]:
		_refresh()
		return
	if not going:
		_heads_before = from
	_remember("heads." + head, more)
	look["heads"] = now
	for h: String in now:
		if now[h] != from[h]:
			_touched["heads." + h] = true
	_refresh()


func set_body(which: String) -> void:
	if which == look["body"]:
		_refresh()
		return
	_remember("body", false)
	var next := PersonLook.plain(which)
	for p: String in _touched:
		set_at(next, p, value_at(look, p))
	look = next
	_refresh()


func surprise() -> void:
	_remember("surprise", false)
	var next := tidy(PersonLook.chance(_rng))
	if not may("body"):
		next["body"] = look["body"]
	for p in paths(look):
		_touched[p] = true
		if not may(p):
			set_at(next, p, value_at(look, p))
	look = next
	_refresh()


func start_again() -> void:
	if at_counter: # back to how they came in
		if look != _came:
			_remember("start", false)
			look = _came.duplicate(true)
			_refresh()
		return
	if look == PersonLook.plain(look["body"]):
		return
	_remember("start", false)
	look = PersonLook.plain(look["body"])
	_touched.clear()
	_refresh()


func undo() -> void:
	_step_back(_undo, _redo)


func redo() -> void:
	_step_back(_redo, _undo)


func _step_back(from: Array, to: Array) -> void:
	if from.is_empty():
		return
	to.append([look.duplicate(true), _touched.duplicate()])
	var was: Array = from.pop_back()
	look = was[0]
	_touched = was[1]
	_step = ""
	_refresh()


func _remember(what: String, more: bool) -> void:
	_say("")
	if not (more and _step == what):
		_undo.append([look.duplicate(true), _touched.duplicate()])
		if _undo.size() > 100:
			_undo.pop_front()
	_step = what
	_redo.clear()


func _refresh() -> void:
	for path: String in rows:
		if path == "tones":
			rows[path].show_value(look["skin"])
		else:
			rows[path].show_value(value_at(look, path))
	# One with nothing to do keeps the focus it has, so that it is not dropped under the player's thumb.
	undo_button.disabled = _undo.is_empty() and not undo_button.has_focus()
	redo_button.disabled = _redo.is_empty() and not redo_button.has_focus()
	if at_counter:
		var short := state.money != null and float(state.money) < price
		_money.text = "You have %s credits" % UiWords.number(float(state.money)) if state.money != null else ""
		_money.add_theme_color_override("font_color", UiStyle.tone("attention" if short else ""))
		done_button.disabled = (short or look == _came) and not done_button.has_focus()
	stage.show_look(look)


func _name_clothes() -> void:
	_suit.text = "Work clothes" if stage.suited else "Suit"


func _name_framing() -> void:
	_framing.text = "Whole" if stage.near > 0.5 else "Face"


func _grabbed(handle: String) -> void:
	var h: Array = LookStage.HANDLES[handle]
	_grab = {h[0]: look["shape"][h[0]], h[1]: look["shape"][h[1]]}
	_step = ""


func _dragged(handle: String, moved: Vector2) -> void:
	var h: Array = LookStage.HANDLES[handle]
	var next: Dictionary = look["shape"].duplicate()
	next[h[0]] = clampi(roundi(_grab[h[0]] + moved.x * 600.0), -100, 100)
	next[h[1]] = clampi(roundi(_grab[h[1]] + moved.y * (-600.0 if h[1] in LookStage.DOWNWARD else 600.0)), -100, 100)
	if next == look["shape"]:
		return
	_remember("handle", true)
	look["shape"] = next
	_touched["shape." + h[0]] = true
	_touched["shape." + h[1]] = true
	_refresh()


# --- Leaving ---

## Sends the look, and stays until the server has said yes.
func done() -> void:
	if _sends >= 0:
		return
	if at_counter and look == _came:
		_say("Nothing has changed yet, so there is nothing to pay for.")
		return
	if at_counter and state.money != null and float(state.money) < price:
		_say("This costs %s, and you have %s." % [UiWords.credits(price), UiWords.credits(int(state.money))], "attention")
		return
	_sends = link.request({"type": "Look", "value": look.duplicate(true)} if not at_counter else
		{"type": "Restyle", "target": int(state.counter.get("target", -1)), "point": state.counter.get("point", ""), "look": look.duplicate(true)})
	_waited = 0.0
	if _sends < 0:
		_failed = true
		_say("Your look could not be sent. There is no connection to a game just now.", "attention")
	else:
		_say("Keeping your look.")


func _on_reply(seq: int, refusal: String) -> void:
	if seq != _sends or _sends < 0:
		return
	_sends = -1
	if refusal != "":
		_failed = true
		if at_counter:
			_say({"TooFar": "Come back to the counter to pay.", "Busy": "That did not go through. Wait a moment, then try again.",
				"NotAllowed": "Nothing has changed yet, so there is nothing to pay for."}.get(refusal, UiWords.refusal(refusal)), "attention")
		else:
			_say("The server would not keep that look. Try Done again in a moment.", "attention")
		return
	chosen = true
	state.take({"look": look.duplicate(true), "look_known": true})
	close()


## True when the question was asked or closed, so the screen stays. With a look already, leaving keeps it as it was.
## Nobody is held here when Done does not go through, or when we were never told who they are.
func back() -> bool:
	if UiPauseScreen.Confirm.dismiss(confirm):
		return true
	if at_counter and look != _came and not _failed and not chosen:
		confirm = UiPauseScreen.Confirm.ask(self, "Leave as you came?", "You have paid nothing, and nothing about you changes.", "Leave", func() -> void: closed.emit(), "Go on choosing")
		return true
	if _failed or not state.look_known or not state.look.is_empty():
		return false
	confirm = UiPauseScreen.Confirm.ask(self, "Keep this face?", "This once it is free. Later on you go to a stylist or a clinic to change it, and pay for it.", "Keep it", done, "Go on choosing")
	return true


func _process(dt: float) -> void:
	if _sends >= 0:
		_waited += dt
		if _waited > WAIT_S:
			_sends = -1
			_failed = true
			_say("The server did not answer. Try Done again.", "attention")


func _input(event: InputEvent) -> void:
	if is_instance_valid(confirm) and not confirm.is_queued_for_deletion():
		return
	var step := 0
	if event.is_action_pressed("ui_page_down"): step = 1
	elif event.is_action_pressed("ui_page_up"): step = -1
	elif event is InputEventJoypadButton and event.pressed:
		step = {JOY_BUTTON_RIGHT_SHOULDER: 1, JOY_BUTTON_LEFT_SHOULDER: -1}.get(event.button_index, 0)
	if step != 0:
		var all := pages()
		open_page(all[posmod(all.find(page) + step, all.size())])
		_tabs[page].grab_focus()
	elif event is InputEventKey and event.pressed and event.ctrl_pressed and event.keycode in [KEY_Z, KEY_Y]:
		if event.keycode == KEY_Y or event.shift_pressed: redo()
		else: undo()
	else:
		return
	get_viewport().set_input_as_handled()


func _say(text: String, tone := "") -> void:
	note.text = text
	note.visible = text != ""
	note.add_theme_color_override("font_color", UiStyle.tone(tone))


## One number: words and value on a line, a bar under them. Left and right move it, and Delete, the X button or a
## double click put it back in the middle, which for a bar from nothing is nothing.
class Slide:
	extends PanelContainer

	signal adjust(value: int, more: bool) ## `more` while it is the same drag or held key
	signal let_go

	var value := 0
	var low := 0
	var high := 100
	var words := ""
	var unit := ""
	var _shown: Label
	var _bar: Control
	var _dragging := false
	var _hover := false

	func _init(of: String, from: int, to: int, suffix := "") -> void:
		words = of
		low = from
		high = to
		unit = suffix
		focus_mode = Control.FOCUS_ALL
		size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var v := UiKit.vbox(2)
		v.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(v)
		var h := UiKit.hbox(8)
		h.mouse_filter = Control.MOUSE_FILTER_IGNORE
		v.add_child(h)
		h.add_child(UiKit.wrapped(words))
		_shown = UiKit.label("", "Strong")
		h.add_child(_shown)
		_bar = Control.new()
		_bar.custom_minimum_size.y = 14
		_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_bar.draw.connect(_paint)
		v.add_child(_bar)
		focus_entered.connect(_style)
		focus_exited.connect(func() -> void:
			_style()
			let_go.emit())
		mouse_entered.connect(func() -> void:
			_hover = true
			_style())
		mouse_exited.connect(func() -> void:
			_hover = false
			_style())
		_style()

	func show_value(v: Variant) -> void:
		value = int(v)
		_shown.text = "%+d" % value if low < 0 and value != 0 else "%d%s" % [value, unit]
		_bar.queue_redraw()

	func _style() -> void:
		var s := UiStyle._row(UiStyle.TINT if has_focus() else Color(1, 1, 1, 0.07 if _hover else 0.0), has_focus())
		s.content_margin_top = 4
		s.content_margin_bottom = 2
		add_theme_stylebox_override("panel", s)

	func _paint() -> void:
		var wide := _bar.size.x
		var at := inverse_lerp(low, high, value) * wide
		var from := wide / 2.0 if low < 0 else 0.0
		_bar.draw_rect(Rect2(0, 5, wide, 4), UiStyle.TRACK)
		_bar.draw_rect(Rect2(minf(from, at), 5, absf(at - from), 4), UiStyle.FILL)
		if low < 0:
			_bar.draw_rect(Rect2(from - 1, 1, 2, 12), UiStyle.SECONDARY)
		_bar.draw_rect(Rect2(clampf(at - 2, 0, wide - 4), 2, 4, 10), UiStyle.TEXT)

	func _to(point: Vector2, more: bool) -> void:
		var x := (point.x - (_bar.global_position.x - global_position.x)) / maxf(_bar.size.x, 1.0)
		var v := roundi(lerpf(low, high, clampf(x, 0.0, 1.0)))
		if low < 0 and absi(v) < 4:
			v = 0
		adjust.emit(v, more)

	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton:
			if e.button_index != MOUSE_BUTTON_LEFT:
				return
			accept_event()
			if not e.pressed:
				_dragging = false
				let_go.emit()
				return
			grab_focus()
			if e.double_click:
				adjust.emit(0, true) # the first of the two clicks began the step
			else:
				let_go.emit()
				_dragging = true
				_to(e.position, true)
		elif e is InputEventMouseMotion:
			if _dragging:
				accept_event()
				_to(e.position, true)
		elif (e is InputEventKey and e.pressed and e.keycode in [KEY_DELETE, KEY_BACKSPACE]) \
				or (e is InputEventJoypadButton and e.pressed and e.button_index == JOY_BUTTON_X):
			accept_event()
			adjust.emit(0, false)
		else:
			var by := -1 if e.is_action_pressed("ui_left", true) else (1 if e.is_action_pressed("ui_right", true) else 0)
			if by != 0:
				accept_event()
				adjust.emit(clampi(value + by * STEP, low, high), e.is_echo())


## Buttons of which the one in use is down.
class Picks:
	var buttons: Dictionary

	func _init(all: Dictionary) -> void:
		buttons = all

	func show_value(v: Variant) -> void:
		for k: String in buttons:
			buttons[k].set_pressed_no_signal(k == v)


class Switch:
	var button: Button
	var on: String
	var off: String

	func _init(b: Button, yes: String, no: String) -> void:
		button = b
		on = yes
		off = no

	func show_value(v: Variant) -> void:
		button.text = on if v else off


## Colour swatches, and the name of the one in use or looked at.
class Dyes:
	var dabs: Array
	var named: Label
	var used := "Your own colour"

	func _init(all: Array, label: Label) -> void:
		dabs = all
		named = label

	func show_value(v: Variant) -> void:
		used = "Your own colour"
		for s: PaintSwatch in dabs:
			s.used = s.colour == v
			if s.used:
				used = s.tooltip_text
			s.queue_redraw()
		say("")

	func say(looked_at: String) -> void:
		named.text = looked_at if looked_at != "" else used


class Tones:
	var dabs: Array ## [swatch, tone]

	var named: Label

	func _init(all: Array, label: Label) -> void:
		dabs = all
		named = label

	var _last: Variant = 0

	func again() -> void:
		show_value(_last)

	func show_value(v: Variant) -> void:
		_last = v
		named.text = "Somewhere between"
		for d: Array in dabs:
			d[0].used = d[1] == v
			if d[0].used:
				named.text = d[0].tooltip_text
			d[0].queue_redraw()

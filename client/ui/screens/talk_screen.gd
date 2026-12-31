class_name UiTalkScreen
extends UiScreen
## A conversation, low on the screen so that whoever speaks stays in view: their lines one at a time, then
## what you can answer. The world goes on behind it, and so does your ship.

const WIDE := 680.0
## Seconds with no news after an answer before the talk is over.
const QUIET := 0.6
const WAIT_S := 8.0

## [{"who", "text"}], and {"ending", "text"} for how a story ends.
var lines: Array = []
var at := 0
var offer: Variant = null
var waiting := false
var why := "" ## the last refusal
var _waited := 0.0
var _opened := 0
var _panel: PanelContainer
var _words: VBoxContainer
var _scroll: ScrollContainer


func build() -> void:
	cover = 0.0
	_opened = Engine.get_process_frames()
	var v := UiKit.vbox(0)
	v.alignment = BoxContainer.ALIGNMENT_END
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	body.add_child(v)
	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", UiStyle.box(Color(0.02, 0.025, 0.03, 0.88), Color.TRANSPARENT, 0, 20))
	_panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(_panel)
	_words = UiKit.vbox(8)
	_scroll = UiKit.scroll(_words)
	_panel.add_child(_scroll)
	_words.minimum_size_changed.connect(_fit)
	resized.connect(_fit)
	hint("", "Choose", "Enter")
	hint("menu", "Leave")
	# Lines on their way would run over the question.
	lines.append_array(link.take_lines())
	state.changed.connect(func(part: String) -> void:
		if part == "story":
			_redraw())
	link.answered.connect(_on_answer)
	if controls != null:
		controls.device_changed.connect(_on_device)
		_on_device(controls.device)
	_redraw()


## Story news, from `UiGameLink.told`.
func hear(news: Dictionary) -> void:
	match news["type"]:
		"StoryTalk":
			lines.append_array(news["lines"])
			offer = news["offer"]
		"StoryHeard":
			lines.append_array(news["lines"])
		"StoryEnded":
			lines.append({"ending": "%s: %s" % [news["title"], news["ending"]], "text": news["text"]})
			offer = null
		_:
			link.pass_on(news)
			return
	waiting = false
	_redraw()


func asked() -> Variant:
	return state.tale().get("ask")


func _last() -> bool:
	return at >= lines.size() - 1


func _redraw() -> void:
	if _words == null:
		return
	UiKit.clear(_words)
	if at < lines.size():
		var l: Dictionary = lines[at]
		if l.has("ending"):
			_words.add_child(UiKit.wrapped(l["ending"], "Heading"))
		else:
			_words.add_child(UiKit.label(l["who"], "Strong"))
		_words.add_child(UiKit.wrapped(l["text"], "Row"))
	if waiting:
		_words.add_child(UiKit.label("...", "Quiet"))
	elif not _last():
		_choice("Go on", _next)
	elif offer != null:
		_words.add_child(UiKit.line())
		_words.add_child(UiKit.label(offer["title"], "Strong"))
		_words.add_child(UiKit.wrapped(offer["summary"]))
		_choice("Go on with it" if offer["begun"] else "Hear them out", _follow)
		_choice("Not now", close)
	elif asked() != null:
		_words.add_child(UiKit.line())
		_words.add_child(UiKit.wrapped(asked()["question"], "Strong"))
		var n := 0
		for o: Dictionary in asked()["options"]:
			n += 1
			var cost := "" if o["cost"] == null else ", %s credits" % UiWords.number(float(o["cost"]))
			_choice("%d  %s%s" % [n, o["text"], cost], _choose.bind(o["id"]))
	else:
		_choice("Leave", close)
	if why != "":
		var l := UiKit.wrapped(why)
		l.add_theme_color_override("font_color", UiStyle.attention())
		_words.add_child(l)
	_fit()
	first_focus.call_deferred()


func _choice(text: String, pressed: Callable) -> void:
	var b := UiKit.button(text, pressed, "RowButton")
	b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_words.add_child(b)


func choices() -> Array:
	return _words.get_children().filter(func(c: Node) -> bool: return c is Button)


func first_focus() -> void:
	if is_inside_tree() and not choices().is_empty():
		choices()[0].grab_focus()


func _next() -> void:
	at += 1
	_redraw()


func _follow() -> void:
	var id: String = offer["id"]
	offer = null
	_ask({"type": "Follow", "story": id})


func _choose(id: String) -> void:
	_ask({"type": "Choose", "option": id})


## What comes back is read from its first line, with nothing of before it.
func _ask(what: Dictionary) -> void:
	waiting = true
	why = ""
	_waited = 0.0
	at = lines.size()
	link.request({"type": "Story", "value": what})
	_redraw()


func _on_answer(refusal: String) -> void:
	if waiting and refusal != "":
		waiting = false
		why = UiWords.refusal(refusal)
		at = maxi(0, lines.size() - 1)
		_redraw()
	elif waiting:
		_waited = maxf(_waited, WAIT_S - QUIET)


func _process(dt: float) -> void:
	if waiting:
		_waited += dt
		if _waited > WAIT_S:
			waiting = false
			if asked() == null:
				close()
			else:
				_redraw()
	elif not _last() and Input.is_action_just_pressed("use") and Engine.get_process_frames() > _opened + 2:
		_next()


func _on_device(d: String) -> void:
	var h := hints.get_child(0) as UiKeyHint
	h.fixed = "Enter" if d == "keys" else ("A" if d == "pad" else "Button 1")
	h.refresh()


## Number keys pick an answer.
func _input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo):
		return
	var n: int = (e.physical_keycode if e.physical_keycode != KEY_NONE else e.keycode) - KEY_1
	if n >= 0 and n < choices().size():
		get_viewport().set_input_as_handled()
		choices()[n].pressed.emit()


## As tall as the words, but never over the middle of the view.
func _fit() -> void:
	if _scroll == null:
		return
	var large := float(UiSettings.shared().get_value("text_scale"))
	_scroll.custom_minimum_size = Vector2(minf(WIDE * large, size.x - 2.0 * UiStyle.MARGIN - 40.0), minf(_words.get_combined_minimum_size().y, size.y * (0.42 if large < 1.35 else 0.6)))

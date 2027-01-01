class_name MakeDesk
extends Node
## Joins a screen to the server: asks for what it shows, asks again now and then, and sends one request at a
## time. Add it to the screen; it goes with it.

signal answered(why: String) ## "" when the server agreed, else a sentence
signal unseen(why: String) ## the server would not show what the screen looked for

const WAIT_S := 8.0
const LOOK_S := 10.0

var state: UiState
var link: UiGameLink
var looks: Array = [] ## what to ask for, each as `MakeAsk`
var news: Callable ## called whenever there is something new to show
var waiting := false
var looking := false
var _waited := 0.0
var _since := 0.0


static func join(screen: UiScreen, what: Array, news_: Callable) -> MakeDesk:
	var d := MakeDesk.new()
	d.state = screen.state
	d.link = screen.link
	d.looks = what
	d.news = news_
	d.state.changed.connect(d._on_changed)
	d.state.notice.connect(d._on_notice)
	screen.add_child(d)
	return d


func look() -> void:
	_since = 0.0
	looking = true
	for a: Variant in looks:
		link.request({"type": "Make", "value": a})


func ask(what: Variant) -> void:
	if waiting:
		return
	waiting = true
	_waited = 0.0
	link.request({"type": "Make", "value": what})


func _on_changed(part: String) -> void:
	if part == "making":
		looking = false
	if part == "making" and waiting:
		waiting = false
		answered.emit("")
	if part in ["making", "money"]:
		news.call()


func _on_notice(text: String, _tone: String) -> void:
	if waiting and UiWords.is_refusal(text):
		waiting = false
		answered.emit(text)
	elif looking and UiWords.is_refusal(text):
		looking = false
		unseen.emit(text)


func _process(dt: float) -> void:
	_since += dt
	if _since > LOOK_S and not waiting:
		look()
	if waiting:
		_waited += dt
		if _waited > WAIT_S:
			waiting = false
			answered.emit("No answer yet. You can try again.")

extends SceneTree
## The foot combat row of the test menu, in a real test world: fighting is on, and the gun comes out with
## its key. What shooting does is in play.gd. Prints TRY ROW OK.
##
##   XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://fight/tests/try_row.gd

var ok := true
var game: Node
var boot: Node


func _initialize() -> void:
	_run.call_deferred()


func say(good: bool, what: String) -> void:
	ok = ok and good
	print("ok    " if good else "FAIL  ", what)


func until(done: Callable, seconds: float) -> void:
	var end := Time.get_ticks_msec() + int(seconds * 1000)
	while not done.call() and Time.get_ticks_msec() < end:
		await process_frame


func tap(action: String) -> void:
	for down: bool in [true, false]:
		var e := InputEventAction.new()
		e.action = action
		e.pressed = down
		Input.parse_input_event(e)
		await create_timer(0.15).timeout


func _run() -> void:
	RenderingServer.render_loop_enabled = false # Nothing is looked at here, and drawing is slow without a graphics card.
	game = root.get_node("Game")
	boot = load("res://boot/boot.tscn").instantiate()
	root.add_child(boot)
	var ui: Node = boot.ui
	await create_timer(0.5).timeout
	ui.screen.test_here.emit("Tester", true)
	await until(func() -> bool: return ui.state.connected and ui.state.testing, 30)
	var row: Dictionary = TryList.ALL.filter(func(r: Dictionary) -> bool: return r.get("needs", "") == "fight")[0] # the gunfight
	say(TryList.ready(row, game.has_preview), "fighting is on in a test world")
	for a: Array in row["asks"]:
		game.request(TryList.ask(a))
	await create_timer(2.0).timeout
	var guns: Node = boot.guns
	say(guns.gun().is_empty(), "the gun starts put away")
	await tap("tool_head")
	await until(func() -> bool: return not guns.gun().is_empty(), 3)
	say(not guns.gun().is_empty(), "T takes it out")
	print("TRY ROW OK" if ok else "TRY ROW FAILED")
	quit(0 if ok else 1)

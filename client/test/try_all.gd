class_name TryAll
extends RefCounted
## Starts every row of the test menu in turn, for `--try-all`. An exported game cannot run a test
## script, so this is how the finished Windows game is tried. In each: nothing is refused, the player is
## at the controls or on foot as the row means, and on foot can walk at least a little.

var boot: Node
var refused: Array[String] = []


func run(from: Node) -> bool:
	boot = from
	if DirAccess.dir_exists_absolute("user://test"):
		print("TRY ALL: this player already has a test world, which would be lost. Use an empty XDG_DATA_HOME or APPDATA.")
		return false
	Game.replied.connect(func(_seq: int, why: String) -> void:
		if why != "":
			refused.append(why))
	Game.play_test("Tester", true)
	if not await _until(func() -> bool: return boot.ui.state.connected and boot.ui.state.testing, 30.0):
		print("TRY ALL: the test world did not open")
		return false
	await _wait(1.0)
	var bad := 0
	var closed := 0
	for row: Dictionary in TryList.ALL:
		if not TryList.ready(row, Game.has_preview):
			closed += 1
			print("not yet ", row["title"])
			continue
		var fault := await _try(row["asks"])
		bad += int(fault != "")
		print("ok      " if fault == "" else "FAIL    ", row["title"], "" if fault == "" else ": " + fault)
	print("%d tried, %d failed, %d not in this version" % [TryList.ALL.size() - closed, bad, closed])
	Game.leave()
	await _wait(0.5)
	return bad == 0


## What went wrong, or nothing.
func _try(asks: Array) -> String:
	refused.clear()
	for a: Array in asks:
		Game.request(TryList.ask(a))
	await _wait(1.5)
	if not refused.is_empty():
		return "refused, " + ", ".join(refused)
	var want := "foot" if asks[-1][0] in ["foot", "story"] else "pilot"
	if boot.ui.state.context != want:
		return "should be %s, is %s" % [want, boot.ui.state.context]
	return "" if want == "pilot" or await _walks() else "cannot walk any way from here"


func _walks() -> bool:
	for key: Key in [KEY_W, KEY_S, KEY_A, KEY_D]:
		var was := _at()
		boot._press(key, true)
		await _wait(0.6)
		boot._press(key, false)
		var now := _at()
		if was[0] == now[0] and Vector3(was[1], was[2], was[3]).distance_to(Vector3(now[1], now[2], now[3])) > 0.4:
			return true
	return false


## Which body the player is on and where, whatever the drawn world is centred on.
func _at() -> Array:
	return Game.true_place(boot.camera.global_position)


func _until(done: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000.0
	while not done.call() and Time.get_ticks_msec() < end:
		await boot.get_tree().process_frame
	return done.call()


func _wait(seconds: float) -> void:
	await boot.get_tree().create_timer(seconds).timeout

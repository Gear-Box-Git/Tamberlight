class_name UiTest
extends RefCounted
## A tiny test base. Each `test_*` method in tests/test_*.gd is run by run.gd.

var tree: SceneTree
var failures: Array[String] = []


func check(ok: bool, what: String) -> void:
	if not ok:
		failures.append(what)


func same(got: Variant, want: Variant, what: String) -> void:
	check(got == want or (got is float and want is float and is_equal_approx(got, want)), "%s: got %s, wanted %s" % [what, got, want])


func frames(n := 2) -> void:
	for i in n:
		await tree.process_frame


func key(code: Key, down := true) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.keycode = code
	e.pressed = down
	return e


func pad_button(b: JoyButton, down := true) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = b
	e.pressed = down
	e.set_meta("pad", true)
	return e


func axis(a: JoyAxis, v: float, is_pad := true) -> InputEventJoypadMotion:
	var e := InputEventJoypadMotion.new()
	e.axis = a
	e.axis_value = v
	e.device = 7
	if is_pad:
		e.set_meta("pad", true)
	return e

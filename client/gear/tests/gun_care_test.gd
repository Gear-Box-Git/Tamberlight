## godot --headless --path client -s res://gear/tests/gun_care_test.gd
## What the workbench says of a worn and dirty gun and asks for it, the lamp on a gun, and what a warm sight lights up.
extends SceneTree

var _wrong := 0


func _initialize() -> void:
	await process_frame
	UiSettings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	root.size = Vector2i(1440, 810)
	await _bench()
	await _lamp()
	_warm()
	print("gun care: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _wait() -> void:
	for i in 3:
		await process_frame


func _card(dirt: float, condition: float, repair: int) -> Dictionary:
	return {"id": "ostrell_p9", "name": "Pattern 9", "parts": [], "loaded": 30, "capacity": 30, "spare": 0, "mode": 0, "modes": 3,
		"seed": 1, "made": null, "dirt": dirt, "condition": condition, "repair": repair}


func _bench() -> void:
	var s := WorkbenchScreen.new()
	WorkbenchScreen.kept = {}
	s.setup(UiState.new(), UiGameLink.new(), UiControls.new())
	root.add_child(s)
	var asked: Array = []
	s.asked.connect(func(a: Dictionary) -> void: asked.append(a))
	s.show_guns([_card(0.7, 0.5, 840)], [], [], 1000)
	await _wait()
	_check(WorkbenchScreen.state_of(_card(0.7, 0.5, 840)) == "Wear 50%. Dirt 70%. It sounds rough and may jam. Clean it.", "words: " + WorkbenchScreen.state_of(_card(0.7, 0.5, 840)))
	_check(s._bill.visible and s._bill.text.begins_with("Wear 50%"), "the bench shows it beside the buttons: " + s._bill.text)
	_check(s._clean.visible and s._repair.visible and not s._repair.disabled, "both are offered")
	_check(s._repair.text == "Repair for 840", s._repair.text)
	_check(asked.is_empty(), "nothing is asked by looking")
	s._clean.pressed.emit()
	s._repair.pressed.emit()
	var gun := {"type": "Carried", "value": 0}
	_check(asked == [{"type": "Clean", "gun": gun}, {"type": "Repair", "at_most": 840, "gun": gun}], "asked %s" % [asked])
	s.show_guns([_card(0.0, 1.0, 0)], [], [], 1000)
	await _wait()
	_check(not s._clean.visible and not s._repair.visible, "a clean new gun needs neither")
	s.show_guns([_card(0.1, 0.2, 1344)], [], [], 100)
	await _wait()
	_check(s._repair.visible and s._repair.disabled, "not enough money")
	s.queue_free()


func _lamp() -> void:
	_check(GunLamp.part_of(["sight_ring", "light_range"]) == "", "a range finder is no lamp")
	var gun := GunModel.new()
	root.add_child(gun)
	gun.position = Vector3(3, 1, 0)
	gun.build("ostrell_p9", ["light_torch"] as Array[String])
	var lamp := GunLamp.new("light_torch", 60.0)
	root.add_child(lamp)
	await _wait()
	lamp.follow(gun, "light_torch")
	var at := gun.to_local(lamp.lens.global_position)
	_check(at.length() < 0.8 and at.z < -0.1, "the lamp is on the front of the gun: %s" % at)
	_check(gun.to_local(lamp.global_position).z < gun.to_local(gun.point("muzzle").global_position).z, "the beam starts past the barrel")
	_check((-lamp.global_basis.z).dot(-gun.global_basis.z) > 0.99, "it points where the barrel does")
	_check(lamp.spot_range == 60.0 and lamp.shadow_enabled, "it reaches as far as the part says and stops at walls")
	gun.queue_free()
	lamp.queue_free()


func _warm() -> void:
	var near := Node3D.new()
	var far := Node3D.new()
	var body := MeshInstance3D.new()
	var glowing := MeshInstance3D.new()
	var own := StandardMaterial3D.new()
	glowing.material_overlay = own
	var distant := MeshInstance3D.new()
	near.add_child(body)
	near.add_child(glowing)
	far.add_child(distant)
	root.add_child(near)
	root.add_child(far)
	far.position = Vector3(0, 0, -900)
	var sight := WarmSight.new()
	sight.show(true, [near, far], Vector3.ZERO)
	_check(body.material_overlay != null and sight.shown() == 1, "the near one glows")
	_check(glowing.material_overlay == own and distant.material_overlay == null, "nothing else is touched")
	sight.show(false, [], Vector3.ZERO)
	_check(body.material_overlay == null and sight.shown() == 0, "and stops when the eye leaves the sight")

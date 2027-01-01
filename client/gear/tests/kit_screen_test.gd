## godot --headless --path client -s res://gear/tests/kit_screen_test.gd
## The gear screen: what each thing may do, what is asked for when it is pressed or dropped, and that the lists follow the server.
extends SceneTree

const Shot := preload("res://gear/dev/kit_shot.gd")

var _wrong := 0
var _asked: Array = []
var _state := UiState.new()
var _s: KitScreen


class Asked:
	extends RefCounted
	var asked: Array
	var n := 0
	func request(a: Dictionary) -> int:
		asked.append(a["value"])
		n += 1
		return n


func _initialize() -> void:
	await process_frame
	UiSettings.shared().path = "user://test_settings.cfg"
	UiSettings.shared().reset()
	root.size = Vector2i(1440, 810)
	_state.take({"fight": Shot.belongings("full")})
	_s = KitScreen.new()
	var link := UiGameLink.new(_state)
	link.game = Asked.new()
	link.game.asked = _asked
	_s.setup(_state, link, UiControls.new())
	root.add_child(_s)
	await _wait()
	_lists()
	await _press()
	await _amounts()
	await _drops()
	await _drag()
	await _pile()
	await _follow()
	await _keys()
	_every_thing()
	await _clothes()
	print("gear screen: %d wrong" % _wrong)
	quit(1 if _wrong else 0)


func _check(ok: bool, what: String) -> void:
	if not ok:
		_wrong += 1
		printerr("FAIL " + what)


func _wait() -> void:
	for i in 4:
		await process_frame


func _ways() -> Array:
	return _s._ways.get_children().filter(func(b: Node) -> bool: return not b.is_queued_for_deletion()).map(func(b: Button) -> String: return b.text + (" (no)" if b.disabled else ""))


func _lists() -> void:
	var keys: Array = _s._tiles().map(func(t: KitTile) -> String: return t.get_meta("key"))
	for k: String in ["gun:0", "gun:1", "worn:chest", "worn:pack", "worn:blade", "belt:3", "bag:dressing", "bag:supplies", "bag:ostrell_frag", "bag:loose:Mm68:Hot", "locker:gear:0:dray_steward"]:
		_check(k in keys, "'%s' is on the screen: %s" % [k, keys])
	var once := {}
	for k: String in keys:
		once[k] = true
	_check(once.size() == keys.size(), "no two things share a key")
	_check(root.gui_get_focus_owner() is KitTile, "something has focus")


func _choose(key: String) -> void:
	var t := _s._find(key)
	_check(t != null and t.get_meta("key") == key, "there is a '%s'" % key)
	t.grab_focus()
	await _wait()
	t.pressed.emit()
	await _wait()


func _way(text: String) -> void:
	for b: Button in _s._ways.get_children():
		if b.text == text and not b.disabled:
			b.pressed.emit()
			await _wait()
			return
	_check(false, "no way '%s' among %s" % [text, _ways()])


func _press() -> void:
	await _choose("gun:0")
	_check(_ways() == ["Put it away", "Into the backpack", "Into the locker", "Put it down", "Take off the flash hider", "Take off the window sight"], "the ways of a gun in hand: %s" % [_ways()])
	_check(_s._ways.is_ancestor_of(root.gui_get_focus_owner()), "pressing goes on to the choices")
	_check(_asked.is_empty(), "and nothing is asked for yet: %s" % [_asked])
	_check(_s.back() and root.gui_get_focus_owner() is KitTile, "back goes to the thing")
	_check(not _s.back(), "and then out")
	await _way("Put it away")
	await _choose("gun:1")
	await _way("Take it in hand")
	await _choose("gun:1")
	await _way("Into the backpack")
	_check(_asked == [{"type": "Draw", "gun": null}, {"type": "Draw", "gun": 1},
		{"type": "Move", "what": {"type": "Gun", "value": {"at": 1, "id": "ostrell_sp2"}}, "from": "Worn", "to": "Bag", "count": 1, "onto": null}], "asked %s" % [_asked])
	_asked.clear()
	await _choose("worn:pack")
	_check(not "Take off, into the backpack" in _ways() and "Into the locker" in _ways(), "a backpack does not go into itself: %s" % [_ways()])
	await _choose("bag:gear:1:sight_scope12")
	_check(_ways()[0] == "Fit to the P-9", "a scope goes on a gun that takes it: %s" % [_ways()])
	await _choose("locker:gear:4:reefwright_medium_legs")
	await _way("Put it on")
	_check(_asked == [{"type": "Move", "what": {"type": "Made", "value": {"item": 77}}, "from": "Locker", "to": "Worn", "count": 1, "onto": null}], "a made piece goes by its number: %s" % [_asked])
	_asked.clear()


func _amounts() -> void:
	await _choose("bag:loose:Mm68:Hot")
	await _way("All 120")
	await _way("Half, 60")
	_check("Only one" in _ways(), "amounts go round: %s" % [_ways()])
	await _way("Into the locker")
	_check(_asked.size() == 1 and _asked[0]["count"] == 1, "only one is asked for: %s" % [_asked])
	_asked.clear()
	await _choose("bag:dressing")
	_check("All 6" in _ways(), "another thing starts with all of it: %s" % [_ways()])


func _drop(key: String, nook: String, on := "") -> Variant:
	_asked.clear()
	var t := _s._find(key).thing
	var over: Dictionary = _s._find(on).thing if on != "" else {}
	if not _s.may_drop(t, nook, over):
		return null
	_s.drop(t, nook, over)
	return [_asked[0]["to"], _asked[0]["onto"]]


func _drops() -> void:
	_check(_drop("bag:gear:0:harrow_breaker", "Worn", "gun:1") == ["Worn", 1], "a gun dropped on a gun trades places: %s" % [_asked])
	_check(_drop("bag:gear:2:muzzle_hush34", "Worn", "gun:0") == ["Worn", 0], "a part dropped on a gun is fitted to it: %s" % [_asked])
	_check(_drop("bag:magazine:0", "Belt") == ["Belt", null], "a magazine goes onto the belt")
	_check(_drop("belt:0", "Worn") == null, "a magazine is not worn")
	_check(_drop("bag:dressing", "Belt") == null, "a dressing does not go on the belt")
	_check(_drop("belt:0", "Belt") == null, "nothing goes where it is")
	_check(_drop("locker:gear:0:dray_steward", "Bag") == null or _asked[0]["count"] == 1, "a gun goes into the backpack if it fits")
	_check(_drop("bag:supplies", "Ground") == ["Ground", null], "and things are put down")
	_check(_drop("worn:pack", "Bag") == null, "a backpack is not dropped into itself")
	# The box itself answers Godot's question the same way.
	var bag: KitBox = _s._boxes.values().filter(func(b: KitBox) -> bool: return str(b.nook) == "Bag")[0]
	_check(bag._can_drop_data(Vector2.ZERO, {"thing": _s._find("belt:0").thing}) and not bag._can_drop_data(Vector2.ZERO, "text"), "only things are dropped")
	_asked.clear()


func _mouse(at: Vector2, by: Vector2, down: Variant) -> void:
	var e: InputEventMouse = InputEventMouseMotion.new() if down == null else InputEventMouseButton.new()
	e.position = at
	e.global_position = at
	if down == null:
		e.relative = by
		e.button_mask = MOUSE_BUTTON_MASK_LEFT
	else:
		e.button_index = MOUSE_BUTTON_LEFT
		e.pressed = down
	root.push_input(e)
	await process_frame


## With the mouse itself: pick up a gun, carry it over the backpack, and let go.
func _drag() -> void:
	_asked.clear()
	root.notify_mouse_entered()
	var from: Vector2 = _s._find("gun:1").get_global_rect().get_center()
	var bag: KitBox = _s._boxes.values().filter(func(b: KitBox) -> bool: return str(b.nook) == "Bag")[0]
	_s._list.scroll_vertical = 0
	await _wait()
	var to := bag.get_global_rect().position + Vector2(60, 12)
	await _mouse(from, Vector2.ZERO, true)
	for i in 6:
		await _mouse(from.lerp(to, (i + 1) / 6.0), (to - from) / 6.0, null)
	_check(root.gui_is_dragging(), "a pull starts a drag")
	var low := Vector2(to.x, _s._list.get_global_rect().end.y - 8)
	await _mouse(low, low - to, null)
	for i in 30:
		await process_frame
	_check(_s._list.scroll_vertical > 0, "at the edge of the list it moves on, to what is further down")
	_s._list.scroll_vertical = 0
	await _mouse(to, to - low, null)
	# News in the middle of it must not take the thing out of their hand.
	var news := Shot.belongings("full")
	news["kit"]["weight_kg"] = 61.2
	_state.take({"fight": news})
	await process_frame
	_check(root.gui_is_dragging() and _s._find("bag:dressing") != null, "news does not end it")
	await _mouse(to, Vector2.ZERO, false)
	await _wait()
	_check(_asked.size() == 1 and _asked[0]["what"] == {"type": "Gun", "value": {"at": 1, "id": "ostrell_sp2"}} and _asked[0]["to"] == "Bag", "it goes into the backpack: %s" % [_asked])
	_check("61.2" in _s._weight.text, "and the news shows once it is let go")
	_asked.clear()


func _show(how: String) -> void:
	_state.take({"fight": Shot.belongings(how)})
	await _wait()


func _pile() -> void:
	await _show("pile")
	await _choose("pile31:gear:0:patch_rattle")
	_check(_ways() == ["Carry it", "Swap for the P-9", "Swap for the SP-2", "Into the backpack"], "what someone left: %s" % [_ways()])
	await _way("Carry it")
	_check(_asked[0]["from"] == {"type": "Pile", "value": 31}, "is taken from there: %s" % [_asked])
	_asked.clear()
	for b: Button in _s.find_children("*", "Button", true, false):
		if str(b.get_meta("key", "")) == "all:31":
			b.pressed.emit()
	_check(_asked == [{"type": "Search", "who": 31}], "or all at once: %s" % [_asked])
	_asked.clear()


func _follow() -> void:
	# What moved away leaves the focus beside where it was, and nothing flickers while nothing changes.
	await _show("full")
	_s._find("bag:gear:2:muzzle_hush34").grab_focus()
	await _wait()
	var before := _s._tiles()
	_state.take({"fight": Shot.belongings("full")})
	await _wait()
	_check(_s._tiles() == before, "the same news makes no new lists")
	var f := Shot.belongings("full")
	f["kit"]["bag"]["gear"].remove_at(2)
	_state.take({"fight": f})
	await _wait()
	_check(root.gui_get_focus_owner() is KitTile, "focus stays on a thing: %s" % root.gui_get_focus_owner())
	_s._find("bag:gear:1:sight_scope12").grab_focus()
	for i in 2:
		_s._shown = 0
		_s.refresh()
	await _wait()
	_check(root.gui_get_focus_owner() is KitTile, "told twice in one frame, focus stays on a thing")
	await _choose("bag:gear:1:sight_scope12")
	f = f.duplicate(true)
	f["kit"]["bag"]["gear"].remove_at(1)
	_state.take({"fight": f})
	await _wait()
	_check(root.gui_get_focus_owner() is KitTile, "when the chosen thing is gone, focus is not on what to do with another")
	await _show("over")
	_check(KitThings.can_repack(Shot.belongings("full")["kit"]) == KitThings.can_repack({"belt": [Shot.magazine("a", "Mm9", 7, 30), Shot.magazine("a", "Mm9", 11, 30)]}), "two part empty magazines can be made one")
	_check(not KitThings.can_repack({"belt": [Shot.magazine("a", "Mm9", 30, 30), Shot.magazine("a", "Mm9", 11, 30), Shot.magazine("b", "Mm9", 11, 30)]}), "but not with a full one, or another gun's")
	_check("Too much" in _s._weight.text, "too heavy a load is said")
	await _show("empty")
	_check(_ways().is_empty() and root.gui_get_focus_owner() != null, "with nothing at all there is still something in focus")
	_state.take({"fight": {}})
	await _wait()
	await _show("full")


func _keys() -> void:
	_asked.clear()
	_s._find("bag:dressing").grab_focus()
	await _wait()
	_s._key("put_down")
	_check(_asked.size() == 1 and _asked[0]["to"] == "Ground" and _asked[0]["count"] == 6, "G puts it down: %s" % [_asked])
	_asked.clear()
	_s._find("bag:gear:0:harrow_breaker").twice.emit()
	_check(_asked.size() == 1 and _asked[0]["to"] == "Worn", "a double press takes it up: %s" % [_asked])
	var shut := [false]
	_s.closed.connect(func() -> void: shut[0] = true)
	_asked.clear()
	_s._find("bag:dressing").grab_focus()
	_s._key("kit")
	_check(shut[0], "the key that opens it shuts it")
	_check(_asked.is_empty(), "and does nothing to what was in focus: %s" % [_asked])


## Whatever anybody can carry has words, a size and a model to take a picture of.
func _every_thing() -> void:
	var early := KitTile.make({"name": "a"})
	early.show_picture(PlaceholderTexture2D.new())
	_s.add_child(early)
	_check(early._picture.texture != null, "a picture that is there at once shows too")
	for folder: Array in [["guns", "gun"], ["parts", "part"], ["blades", "blade"], ["thrown", "thrown"], ["armour", "piece"]]:
		for file in DirAccess.get_files_at("res://assets/gear/" + folder[0]):
			if not file.ends_with(".glb"):
				continue
			var id := file.trim_suffix(".glb")
			if folder[1] == "part" and GearBook.part(id).is_empty():
				continue
			var t := KitThings._gear({"id": id}, "Bag", "")
			_check(t["kind"] == folder[1] and t["litres"] > 0.0 and t["kg"] > 0.0 and t["name"] != "", "%s is known: %s" % [id, t])
	for ammo: String in KitThings.AMMO:
		_check(GearPictures.ROUNDS.has(ammo) and not GearBook.rounds(ammo, 10).is_empty(), "%s has a picture and a size" % ammo)
	for g: String in ["ostrell_p9", "volt_spark", "harrow_breaker", "reef_tide", "patch_bucket", "harrow_torch", "harrow_tamper", "volt_long44"]:
		_check(KitThings.AMMO.has(_ammo_of(g)), "the rounds of %s have a name" % g)


static func _ammo_of(gun: String) -> String:
	return GearBook.bench(gun, PackedStringArray(), 1, 500, "", "").get("ammo", "")


## The picture shows what others see: everyday clothes, unless a helmet or heavier armour goes over them.
func _clothes() -> void:
	var clothed := func() -> bool:
		var d: Node3D = _s.stage._dressed
		return is_instance_valid(d) and d.visible and not _s.stage._person.visible
	_state.take({"fight": Shot.belongings("clothes"), "person": {"helmet": false}})
	await _wait()
	_check(not clothed.call(), "the suit while no clothes are on")
	_state.take({"outfit": Shot.OUTFIT})
	await _wait()
	_check(clothed.call(), "the clothes that were put on")
	var has := func(what: String) -> bool: return _s.stage._dressed.call("get_skeleton").get_children().any(func(m: Node) -> bool: return m.get_meta(&"clothes", "") == what and m.mesh.get_surface_count() > 0)
	_check(has.call("jumper") and not has.call("tee"), "the very pieces")
	_check(is_instance_valid(_s.stage._sling) and _s.stage._dressed.is_ancestor_of(_s.stage._sling), "guns hang on the one in clothes")
	_state.take({"person": {"helmet": true}})
	await _wait()
	_check(not clothed.call(), "the suit with a helmet on")
	_state.take({"person": {"helmet": false}})
	await _wait()
	_check(clothed.call(), "clothes again with the helmet off")
	_state.take({"fight": Shot.belongings("full")})
	await _wait()
	_check(not clothed.call(), "armour goes over the clothes")
	_check(_s.stage._person.is_ancestor_of(_s.stage._sling), "and the guns hang on it")

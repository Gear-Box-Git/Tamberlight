extends "res://ui/tests/test_everywhere.gd"
## What album.gd takes: the sweeps of test_everywhere.gd, with a picture in place of each check.

## [name, facts, text size, device, keys changed]
const PLAYED := [["plain", "normal", 1.0, "keys", false], ["empty", "no facts", 1.0, "keys", false],
	["long", "extreme", 2.0, "keys", false], ["pad", "normal", 1.0, "pad", false], ["changed", "normal", 1.4, "keys", true]]

const Hud := preload("res://ui/tests/scenes_hud.gd")
var folder := OS.get_environment("ALBUM")


func _shoot(name: String) -> void:
	await frames(4)
	await RenderingServer.frame_post_draw
	tree.root.get_texture().get_image().save_png(folder.path_join(name.validate_filename().replace(" ", "_") + ".png"))


## Sets one way of playing up, and gives back what to fill the state with.
static func _as(way: Array) -> Callable:
	UiSettings.shared().set_value("text_scale", way[2])
	for d: String in UiBindings.DEVICES:
		UiBindings.shared().reset(d)
	if way[4]: # nothing on a screen may still name the old key
		for pair: Array in [["wrist", "key:P"], ["use", "key:Y"], ["menu", "key:F10"], ["tower", "key:O"]]:
			UiBindings.shared().bind(pair[0], "keys", pair[1])
	return {"normal": func(s: UiState) -> void: UiDemo.fill(s), "no facts": blank, "extreme": extreme}[way[1]]


func _sweep(name: String, make: Callable, prepare: Callable) -> void:
	for way: Array in PLAYED:
		var s := UiState.new()
		_as(way).call(s)
		var link := UiGameLink.new(s)
		var c := UiControls.new()
		c.device = way[3]
		var screen: UiScreen = make.call()
		tree.root.add_child(link)
		tree.root.add_child(c)
		screen.setup(s, link, c)
		tree.root.add_child(screen)
		await frames(2)
		for page: Array in prepare.call(screen, way[1]):
			(page[1] as Callable).call()
			await _shoot("%s %s %s" % [name, page[0], way[0]])
		screen.free()
		link.free()
		c.free()


func test_hud_everywhere() -> void:
	for way: Array in PLAYED:
		_as(way)
		for at: Array in _situations():
			var h: UiHud = (Hud as GDScript).call(at[1], tree.root)
			await frames(1)
			# The scenes make controls of their own: put the controller in those hands too.
			h.controls.device = way[3]
			h.controls.device_changed.emit(way[3])
			(at[2] as Callable).call(h)
			await _shoot("Hud %s %s" % [str(at[0]).left(60), way[0]])
			h.free()


## The scenes that capture.gd draws one at a time, which have the game's own HUD, cockpit and slate in them.
func test_scenes_everywhere() -> void:
	for f in DirAccess.get_files_at("res://ui/tests"):
		if not f.begins_with("scenes_") or not f.ends_with(".gd"):
			continue
		var made: GDScript = load("res://ui/tests/" + f)
		for m in made.get_script_method_list():
			var name: String = m["name"]
			if name.begins_with("_") or m["args"].size() != 1:
				continue
			for way: Array in PLAYED.filter(func(w: Array) -> bool: return w[0] in ["plain", "changed"]):
				_as(way)
				var had := tree.root.get_children()
				made.call(name, tree.root)
				await frames(6)
				await _shoot("Scene %s %s" % [name, way[0]])
				for c in tree.root.get_children().filter(func(n: Node) -> bool: return not n in had):
					c.free()

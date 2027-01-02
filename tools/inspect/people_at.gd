extends SceneTree
## The people who stand about a place, in the place itself and doing what they do in the game: a picture of each
## group from two sides, and the same moment later. No server needed. Built library needed.
##
##   xvfb-run -a $G --path client --rendering-method gl_compatibility --audio-driver Dummy -s "$PWD/tools/inspect/people_at.gd" -- out=/tmp/at place=burrow groups=4
##
## place=<name>, groups=<how many pictures>, first=<skip this many>, busy=Lean|Work|... only those, seconds=<clock>, rounds=1 those who walk instead

## Stands in for Game: says who is there, as `tales.rs` does.
class Cast extends Node:
	var items: Array = []
	var poses: Array = []
	func story_scene(_keep: PackedStringArray) -> Array: return items
	func story_poses() -> Array: return poses
	func story_strolls() -> Array: return [] # nobody is on their way

const LINE := "\\(near: Place\\(\"(\\w+)\"\\), at: \\(([-\\d.]+), ([-\\d.]+), ([-\\d.]+)\\), yaw: ([-\\d.]+), busy: (\\w+)\\)"

var _opt := {"out": "/tmp/at", "place": "burrow", "groups": "4", "first": "0", "busy": "", "seconds": "20", "rounds": "0"}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.split("=", true, 1)
		if kv.size() == 2:
			_opt[kv[0]] = kv[1]
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(760, 560)
	DirAccess.make_dir_recursive_absolute(_opt.out)
	var place := Place.new()
	place.place = _opt.place
	place.with_collision = false
	root.add_child(place)
	while not place.is_built:
		await process_frame
	var cast := Cast.new()
	root.add_child(cast)
	var re := RegEx.create_from_string(LINE)
	for m in re.search_all(FileAccess.get_file_as_string("res://../data/characters/setting/spots.ron")):
		if m.get_string(1) != _opt.place:
			continue
		var n := cast.items.size()
		cast.items.append({"kind": "person", "key": "p%d" % n, "resident": n, "spot": n, "name": "", "body": ["m", "f", "m2", "f2"][n % 4],
			"wear": "work", "dye": ["#C96A2B", "#6E7F8D", "#5E8F74", "#D9D2C0", "#4E6A86"][n % 5], "how": "Stand", "busy": m.get_string(6), "place": ""})
		cast.poses.append(Transform3D(Basis(Vector3.UP, deg_to_rad(float(m.get_string(5)))), Vector3(float(m.get_string(2)), float(m.get_string(3)), float(m.get_string(4)))))
	var story := StoryScene.new(null)
	root.add_child(story)
	story._game = cast
	var cam := Camera3D.new()
	cam.fov = 50
	root.add_child(cam)
	cam.make_current()
	cam.global_position = Vector3(0, 500, 0)
	RenderingServer.render_loop_enabled = false
	var clock := float(_opt.seconds)
	for k in cast.items.size() + 240:
		clock += 1.0 / 30.0
		story.run_to(clock, cam, 1.0 / 30.0)
		await process_frame
	var looks: Array = [] # [where, which way they face, name]
	if _opt.rounds == "1":
		if place.residents:
			for w: Dictionary in place.residents._who:
				looks.append([w.plan, 0.0, "walker"])
	else:
		for n in cast.items.size():
			var with: int = story._with[n]
			if (with < 0 or with > n) and (_opt.busy == "" or cast.items[n]["busy"] == _opt.busy):
				var at: Vector3 = cast.poses[n].origin if with < 0 else (cast.poses[n].origin + cast.poses[with].origin) * 0.5
				looks.append([at, cast.poses[n].basis.get_euler().y + (PI * 0.5 if with >= 0 else 0.0), cast.items[n]["busy"] + ("_two" if with >= 0 else "")])
	print("%d people, %d groups" % [cast.items.size(), looks.size()])
	for g in range(int(_opt.first), mini(looks.size(), int(_opt.first) + int(_opt.groups))):
		var sheet := Image.create(root.size.x * 2, root.size.y, false, Image.FORMAT_RGB8)
		for side in 2:
			for f in 75:
				clock += 1.0 / 30.0
				var at: Vector3
				var yaw: float = looks[g][1]
				if looks[g][0] is Dictionary:
					var p := Residents.pose(looks[g][0], clock)
					at = p.at
					yaw = p.yaw
				else:
					at = looks[g][0]
				var way := Basis(Vector3.UP, yaw + [0.5, -0.9][side]) * Vector3.FORWARD
				cam.look_at_from_position(at + way * 2.9 + Vector3.UP * 1.55, at + Vector3.UP * 1.0)
				story.run_to(clock, cam, 1.0 / 30.0)
				place.run_to(clock, cam.global_position)
				if f == 73:
					RenderingServer.render_loop_enabled = true
				await process_frame
			await RenderingServer.frame_post_draw
			var shot := root.get_texture().get_image()
			shot.convert(Image.FORMAT_RGB8)
			sheet.blit_rect(shot, Rect2i(Vector2i.ZERO, root.size), Vector2i(root.size.x * side, 0))
			RenderingServer.render_loop_enabled = false
		sheet.save_png("%s/%s_%02d_%s.png" % [_opt.out, _opt.place, g, looks[g][2]])
	quit()

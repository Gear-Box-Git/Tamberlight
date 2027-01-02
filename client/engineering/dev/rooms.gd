## Development only: every service hatch of a ship as somebody standing in front of it sees it, in her own lamps.
## godot --path client -s res://engineering/dev/rooms.gd -- OUT_FOLDER tern stoat ...
## Each ship gives one sheet: her eight hatches shut, and under each the same one open. Words that are parts of a ship
## (Reactor, Cooler, ...) take only those. Others: away=1.2 (metres to the eye), cell=420, stand=1 (from where
## people stand to work on it: tests/reach.rs, and not from straight in front), held=1 (somebody
## before the first hatch has its unit in their hands, seen from the side, then through their eyes), loose=1 (units out, on the deck in front).
extends SceneTree

const STAGE := "res://engineering/engineering_root.gd"


func _initialize() -> void:
	await process_frame
	var opt := {"away": "1.2", "cell": "420", "loose": "0", "stand": "0", "held": "0"}
	var names: PackedStringArray = []
	var only: PackedStringArray = []
	var args := OS.get_cmdline_user_args()
	for a in args.slice(1):
		if "=" in a:
			opt[a.get_slice("=", 0)] = a.get_slice("=", 1)
		elif UnitLook.KINDS.has(a):
			only.append(a)
		else:
			names.append(a)
	var cell := Vector2i(int(opt.cell), int(opt.cell) * 3 / 4)
	var view := SubViewport.new()
	view.size = cell
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	view.own_world_3d = true
	root.add_child(view)
	var world := WorldEnvironment.new()
	world.environment = Environment.new()
	world.environment.background_mode = Environment.BG_COLOR
	world.environment.background_color = Color("0b0d10")
	world.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	world.environment.ambient_light_color = Color("c8d0d8")
	world.environment.ambient_light_energy = 0.05
	world.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	view.add_child(world)
	var camera := Camera3D.new()
	camera.fov = 70
	camera.near = 0.04
	view.add_child(camera)
	var feet := _feet()
	for ship in names:
		var stage := RealBays.Stage.new()
		view.add_child(stage)
		var model := ShipModel.create(ship)
		stage.add_child(model)
		stage.ships[7] = model
		model.draw_every_room = true
		model.set_aboard(true)
		var all: Node3D = load(STAGE).new(null, stage)
		stage.add_child(all)
		all.set_process(false)
		var state := RealBays.state(ship)
		var bays: Array = state.bays.filter(func(b: Dictionary) -> bool: return only.is_empty() or b.kind in only)
		if opt.loose == "1":
			for i in bays.size():
				var h: Dictionary = bays[i].hatch
				var front: Vector3 = h.at + h.faces * (0.5 * h.wide + 0.35)
				state.loose.append(RealBays.loose(i + 1, bays[i].kind, bays[i].part.maker, bays[i].part.size, Vector3(front.x, _floor(model, h.at), front.z)))
				bays[i].out = true
		if opt.held == "1":
			await _held(view, camera, stage, all, state, bays[0], args[0].path_join(ship + "_held.png"))
			stage.free()
			continue
		var columns := mini(bays.size(), 4)
		var rows := ceili(bays.size() / float(columns))
		var sheet := Image.create(cell.x * columns, cell.y * rows * 2, false, Image.FORMAT_RGB8)
		for open in 2:
			for b: Dictionary in state.bays:
				b.open = open == 1
				b.fuses = 0b11011111 if open == 1 and b.kind == "Shield" else 255
			all.show_state(state.duplicate(true))
			all.step(9.0)
			for i in bays.size():
				var h: Dictionary = bays[i].hatch
				camera.position = _eye(model, h, feet["%s %s" % [ship, bays[i].kind]], float(opt.away))
				if opt.stand == "1":
					var at: Vector2 = feet["%s %s" % [ship, bays[i].kind]]
					camera.position = Vector3(at.x, camera.position.y, at.y)
				var up: Vector3 = (h.at - camera.position) * Vector3(1, 0, 1)
				camera.look_at_from_position(camera.position, h.at, up.normalized() if absf((h.at - camera.position).normalized().y) > 0.95 else Vector3.UP)
				if i == 0 and open == 0:
					for frame in 14: # her lamps and reflections settle
						await process_frame
				model.see_rooms_from(camera.position)
				for frame in 2:
					await process_frame
				await RenderingServer.frame_post_draw
				var image := view.get_texture().get_image()
				image.convert(Image.FORMAT_RGB8)
				sheet.blit_rect(image, Rect2i(Vector2i.ZERO, cell), Vector2i(i % columns, i / columns * 2 + open) * cell)
		sheet.save_png(args[0].path_join(ship + ".png"))
		print(ship, " ", ", ".join(bays.map(func(b: Dictionary) -> String: return b.kind)))
		stage.free()
	quit()


func _held(view: SubViewport, camera: Camera3D, stage: Node3D, all: Node3D, state: Dictionary, b: Dictionary, to: String) -> void:
	var rig := PersonRig.new()
	stage.add_child(rig)
	rig.set_look("res://assets/character/body_f.glb", "res://assets/character/suit_dray_body_f.glb", false)
	rig.light_layer = ShipModel.INSIDE_LAYER
	stage.people[3] = rig
	var h: Dictionary = b.hatch
	var deck := _floor(stage.ships[7], h.at)
	var stand := Transform3D(Basis(Vector3.UP, atan2(h.faces.x, h.faces.z)), Vector3(h.at.x, deck, h.at.z) + h.faces * 1.0)
	rig.set_ground_probe(func(from: Vector3, _way: Vector3) -> Dictionary: return {"position": Vector3(from.x, deck, from.z), "normal": Vector3.UP})
	rig.set_motion(stand.origin, stand.basis, Vector3.ZERO, 0, 0.0, 0.0)
	state.loose.append(RealBays.loose(99, b.kind, b.part.maker, b.part.size, h.at, 3, true))
	b.out = true
	b.open = true
	all.show_state(state)
	var unit: Node3D = stage.units[state.loose[-1].carry]
	rig.set_hands(UnitLook.hand(unit, "left"), UnitLook.hand(unit, "right"))
	var sheet := Image.create(view.size.x * 3, view.size.y, false, Image.FORMAT_RGB8)
	for i in 3:
		var eye: Vector3 = [Vector3(-1.5, 1.5, 0.3), Vector3(-0.9, 1.9, 1.3), Vector3(0, 1.62, -0.16)][i]
		camera.look_at_from_position(stand * eye, stand * ([Vector3(0, 1.1, -0.2), Vector3(0, 1.1, -0.3), Vector3(0, 1.1, -0.9)][i] as Vector3))
		for frame in 12 if i == 0 else 3:
			await process_frame
		await RenderingServer.frame_post_draw
		var image := view.get_texture().get_image()
		image.convert(Image.FORMAT_RGB8)
		sheet.blit_rect(image, Rect2i(Vector2i.ZERO, view.size), Vector2i(i * view.size.x, 0))
	sheet.save_png(to)


## Where people stand to work on each part: STAND in crates/tl-systems/tests/reach.rs.
static func _feet() -> Dictionary:
	var out := {}
	var text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../crates/tl-systems/tests/reach.rs"))
	for m in RegEx.create_from_string("\\(\"(\\w+)\", (\\w+), \\(([-\\d.]+), ([-\\d.]+)\\)\\)").search_all(text):
		out["%s %s" % [m.get_string(1), m.get_string(2)]] = Vector2(float(m.get_string(3)), float(m.get_string(4)))
	return out


static func _floor(model: ShipModel, at: Vector3) -> float:
	var best := -INF
	for r: Dictionary in model.data.rooms:
		if AABB(r.min, r.max - r.min).grow(0.2).has_point(at):
			best = maxf(best, r.min.y)
	return best if best > -INF else at.y - 1.1


## The eyes of somebody there, straight in front of the hatch as far as the room allows.
static func _eye(model: ShipModel, h: Dictionary, feet: Vector2, away: float) -> Vector3:
	var at: Vector3 = h.at
	var out := (h.faces as Vector3) * Vector3(1, 0, 1)
	var stand := Vector3(feet.x, 0, feet.y) - at * Vector3(1, 0, 1)
	out = out.normalized() if out.length() > 0.3 else stand.normalized()
	var eye := at + out * away
	eye.y = _floor(model, at) + 1.6
	return eye

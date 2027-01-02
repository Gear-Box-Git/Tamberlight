## Pictures of work with the hand tool: a seam of ore in every state, and the other heads at work, with the gauge.
## xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 1440x810 -s res://gear/dev/work_shot.gd -- /tmp/out [name] [text=2.0] [colours=red_green]
extends SceneTree

const TESTED := {"tested": "lampstone", "left": 1, "hands": 1}
## Name: head, state, and what came of it or "".
const SEAMS := {
	"untested": ["Drill", {"hands": 1}, ""],
	"testing": ["Drill", {"drilled": 0.6, "hands": 1}, ""],
	"cold": ["Cutter", {"heat": 0.22}, ""],
	"enough": ["Cutter", {"heat": 0.74, "ready": true}, ""],
	"clean": ["Cutter", {"heat": 0.84, "ready": true, "hands": 2}, ""],
	"too_hot": ["Cutter", {"heat": 0.94}, ""],
	"scorched": ["Drill", {"heat": 0.88, "ready": true, "scorched": true}, ""],
	"drill_cold": ["Drill", {"heat": 0.4}, ""],
	"cracking": ["Drill", {"heat": 0.82, "ready": true, "drilled": 0.7}, ""],
	"broke": ["Drill", {"heat": 0.0}, "Clean"],
	"burst": ["Cutter", {"gone": true, "back_s": 240}, "Shattered"],
	"gone": ["Drill", {"gone": true, "back_s": 240, "tested": null}, ""],
}
const OTHERS := {"cutting": ["Cutter", 0.35, -1.0], "scanning": ["Scan", -1.0, 0.7], "sealing": ["Patch", -1.0, 0.45]}


func _initialize() -> void:
	_run.call_deferred()


## What came of it, which is over sooner.
func row_of(name: String) -> String:
	return SEAMS[name][2] if SEAMS.has(name) else ""


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var only := args[1] if args.size() > 1 and not "=" in args[1] else ""
	for a in args:
		if a.begins_with("text="):
			UiSettings.shared().set_value("text_scale", float(a.get_slice("=", 1)))
		elif a.begins_with("colours="):
			UiSettings.shared().set_value("colours", a.get_slice("=", 1))
	UiStyle.refresh()
	var stage := Node3D.new()
	root.add_child(stage)
	var sky := WorldEnvironment.new()
	sky.environment = Environment.new()
	sky.environment.background_mode = Environment.BG_COLOR
	sky.environment.background_color = Color(0.03, 0.03, 0.035)
	sky.environment.ambient_light_color = Color(0.5, 0.5, 0.55)
	sky.environment.ambient_light_energy = 0.5
	sky.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	stage.add_child(sky)
	var lamp := SpotLight3D.new()
	lamp.position = Vector3(0.3, 0.3, 0)
	lamp.light_energy = 5.0
	lamp.spot_angle = 50.0
	stage.add_child(lamp)
	var eye := Camera3D.new()
	eye.fov = 75.0
	stage.add_child(eye)
	var wall := MeshInstance3D.new()
	wall.mesh = QuadMesh.new()
	wall.mesh.size = Vector2(12, 8)
	wall.position.z = -1.95
	var stone := StandardMaterial3D.new()
	stone.albedo_texture = load("res://assets/places/tex/rock_a.jpg")
	stone.albedo_color = Color(0.55, 0.45, 0.4)
	stone.uv1_scale = Vector3(6, 4, 1)
	wall.material_override = stone
	stage.add_child(wall)
	# Names here would load before there is a Game.
	var layer := CanvasLayer.new()
	root.add_child(layer)
	var words: GDScript = load("res://gear/tool_words.gd")
	for name: String in SEAMS.keys() + OTHERS.keys():
		if only != "" and name != only:
			continue
		var gauge := WorkGauge.new()
		layer.add_child(gauge)
		var rock: SeamRock = null
		var what := {}
		if SEAMS.has(name):
			var row: Array = SEAMS[name]
			rock = SeamRock.create(7, {"name": "lampstone"})
			rock.position = Vector3(0, -0.05, -1.9)
			rock.rotation.y = PI
			stage.add_child(rock)
			var first: Dictionary = rock.state.merged({} if name in ["untested", "testing"] else TESTED, true)
			rock.show_state(first)
			rock.show_state(first.merged(row[1], true))
			if row[2] != "":
				rock.break_open(row[2])
				var said := WorkGauge.broke(row[2], rock.lode, 0.95 if row[2] == "Shattered" else 0.8)
				gauge.tell(said[0], said[1], said[2])
			rock.set("_cracks", row[1].get("drilled", 0.0))
			what = WorkGauge.seam(rock.state, rock.lode, rock.state["heat"], row[0], rock.minutes_left())
		else:
			var row: Array = OTHERS[name]
			var done: float = maxf(row[1], row[2])
			var on: Variant = {"type": "Hole", "value": 1} if name == "sealing" else {"type": "Ship", "value": 1} if name == "scanning" else null
			what = {"title": words.doing(row[0], {"on": on}, 2), "about": "", "say": ["%d%%" % roundi(done * 100.0), ""], "done": done}
		for i in 24 if row_of(name) == "" else 4:
			gauge.put(what, 0.05)
			if rock != null and row_of(name) == "": # as if word of it kept coming
				rock.show_state(rock.state)
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s.png" % [args[0], name])
		gauge.free()
		if rock != null:
			rock.free()
	quit()

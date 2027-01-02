class_name ToolRoot
extends Node3D
## What the server says of hand tools: what the player's own points at, what is left in it, what it found,
## and whose beam has hold of which crate. Draws those beams. It decides nothing.

## The beam's range from the eyes and how far off its line a crate may be, metres, to offer the head for it.
const REACH := 4.4
const ACROSS := 0.5
const HOLE_REACH := 2.0
const HURT_REACH := 2.0
const TALL := 1.7
const THIN := 0.012
const LIGHT := Color(0.75, 0.94, 0.9)
## News comes to everybody at once, and a job's every twentieth part. Longer than this without any, it is over.
const STALE := 2.0

var ui: UiRoot
var entities: Node3D
var panel: ToolPanel
## {"on", "no"} as in `ToolNews.Aim`.
var aim := {}
## Who holds which crate in a beam.
var beams: Dictionary[int, int] = {}
var charge := 1.0
var filler := 0
## How far a patch, a scan or a treatment is, and a point of a job or a story. Below 0 for none.
var job := -1.0
var point := -1.0
## The seam in front of the player and the head that a job asks for here, as `ToolChoice` finds them, or null and "".
var rock: SeamRock
var wanted := ""
var _since := 0.0
var _told := 0.0
var _drawn: Dictionary[int, MeshInstance3D] = {}
var _mesh := CylinderMesh.new()


func _init(root: UiRoot = null, all: Node3D = null) -> void:
	name = "Tools"
	ui = root
	entities = all
	panel = ToolPanel.new(root)
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glow.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	glow.cull_mode = BaseMaterial3D.CULL_DISABLED
	glow.albedo_color = Color(LIGHT, 0.55)
	_mesh.material = glow
	_mesh.top_radius = THIN
	_mesh.bottom_radius = THIN * 0.5
	_mesh.height = 1.0
	_mesh.radial_segments = 8
	_mesh.rings = 0


func _ready() -> void:
	add_child(panel)
	Game.event.connect(_on_event)
	Game.despawned.connect(func(id: int) -> void: beams.erase(id))
	Game.disconnected.connect(func(_why: String) -> void: forget())


func forget() -> void:
	aim = {}
	beams.clear()
	job = -1.0
	point = -1.0
	rock = null
	wanted = ""


func _on_event(e: Dictionary) -> void:
	match e["type"]:
		"Tool":
			hear(e["value"])
		"SeamBroke":
			var it: SeamRock = entities.seams.get("%d/%s" % [e["target"], e["point"]])
			if it != null:
				it.break_open(e["how"])
				if it == rock:
					_broke(e["how"], it)


func hear(news: Dictionary) -> void:
	match news["type"]:
		"Cell":
			charge = news["charge"]
			filler = news["filler"]
		"Aim":
			aim = news
		"Working":
			job = news["done"] if news["done"] != null else -1.0
			_since = 0.0
		"Job":
			point = news["done"] if news["done"] != null else -1.0
			_told = 0.0
		"Refused":
			_say(ToolWords.NO[news["why"]].left(1).to_upper() + ToolWords.NO[news["why"]].substr(1), "attention")
		"Sealed":
			_say("The hole is sealed" if news["on"]["type"] == "Hole" else "The suit is sealed", "good")
		"Read":
			panel.show_reading(news["value"])
		"Beam":
			if news["on"] == null:
				beams.erase(news["who"])
			else:
				beams[news["who"]] = news["on"]


func _say(words: String, tone: String) -> void:
	if ui != null:
		ui.state.notice.emit(words, tone)


## The head that suits what the player looks at, or "". The server decides what comes of it.
func suits(me: Dictionary, camera: Transform3D, combat: Node3D, people: FightPeople) -> String:
	if me.get("context") != "foot":
		return ""
	if ui.state.person.get("suit_leak", false):
		return "Patch"
	if beams.has(me["id"]):
		return "Beam"
	var ship: int = Game.ship_of(me["id"])
	if ship >= 0 and combat.state.get("ship", -1) == ship and entities.ships.has(ship):
		var rooms: Array = combat.state["rooms"]
		for i in rooms.size():
			if rooms[i]["breach"] and rooms[i]["here"] and _on_line(camera, entities.ships[ship].global_transform * combat.wounds.hole_of(i, rooms[i])["at"], HOLE_REACH, 0.6):
				return "Patch"
	if me.get("deals", {}).get("open", false):
		for id: int in entities.people:
			if id != me["id"] and people.how(id) in ["Down", "Pressing", "Still"] and entities.people[id].global_position.distance_to(camera.origin) < HURT_REACH and _on_line(camera, entities.people[id].global_position, HURT_REACH, 0.9):
				return "Med"
	for id: int in entities.crates:
		var c: CargoCrate = entities.crates[id]
		if c.edge < CargoCrate.FREIGHT_EDGE and not c.strapped and not id in beams.values() and _on_line(camera, c.global_position + c.global_basis.y * c.edge * 0.5, REACH, ACROSS):
			return "Beam"
	return ""


## Whether the player's own tool works on anything but themselves.
func outward() -> bool:
	var on: Variant = aim.get("on")
	return on is Dictionary and not (on["type"] == "Person" and on["value"] == entities.me)


static func _on_line(camera: Transform3D, at: Vector3, reach: float, across: float) -> bool:
	var to := at - camera.origin
	var along := to.dot(-camera.basis.z)
	if along <= 0.0 or to.length() > reach or (to + camera.basis.z * along).length() > across:
		return false
	# Nothing in between, apart from the thing itself.
	return Game.clear_way(camera.origin, to, 0.0) * to.length() > to.length() - 0.7


func _process(dt: float) -> void:
	_since += dt
	_told += dt
	if _since > STALE:
		job = -1.0
	if _told > STALE:
		point = -1.0
	var mine: int = entities.me if entities != null else -1
	var tool: HandTool = entities.tool_of(mine) if entities != null else null
	if tool == null:
		aim = {} # it was told for the head that was out
	var out := tool != null and ui.state.context == "foot"
	panel.show_cell(out, charge, filler, work(HandTool.HEADS[tool.head] if out else ""), dt)
	_shake_hands(out)
	for who: int in _drawn.keys():
		if not beams.has(who):
			_drawn[who].queue_free()
			_drawn.erase(who)
	for who: int in beams:
		_draw_beam(who)


## What `WorkGauge` shows. `head` is the one in hand, or "".
func work(head: String) -> Dictionary:
	if is_instance_valid(rock) and wanted == "" and head in ToolChoice.HEADS:
		return WorkGauge.seam(rock.state, rock.lode, rock.heat_now(), head, rock.minutes_left())
	if point >= 0.0 and (head != "" and head == wanted or ui.state.context == "pilot"):
		return {"title": ToolWords.DOING.get(head, "Hold her here"), "about": "", "say": ["%d%%" % roundi(point * 100.0), ""], "done": point}
	if job >= 0.0 and head in ToolWords.DOING:
		return {"title": ToolWords.doing(head, aim, entities.me), "about": "", "say": ["%d%%" % roundi(job * 100.0), ""], "done": job}
	return {}


func _broke(how: String, it: SeamRock) -> void:
	var words := WorkGauge.broke(how, it.lode, it.heat_now())
	panel.gauge.tell(words[0], words[1], words[2])
	_rumble(0.7 if how != "Shattered" else 1.0, 0.3)


## The drill is felt in a controller while it bites.
func _shake_hands(out: bool) -> void:
	if out and is_instance_valid(rock) and rock.drilling() and Input.is_action_pressed("tool_use"):
		_rumble(0.18, 0.1)


func _rumble(hard: float, seconds: float) -> void:
	if ui == null or ui.controls.device != "pad":
		return
	hard *= UiSettings.shared().get_value("rumble")
	for pad in Input.get_connected_joypads():
		Input.start_joy_vibration(pad, hard, hard * 0.5, seconds)


func _draw_beam(who: int) -> void:
	if not _drawn.has(who):
		var line := MeshInstance3D.new()
		line.mesh = _mesh
		line.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		line.layers = ShipModel.INSIDE_LAYER | ShipModel.OUTSIDE_LAYER
		add_child(line)
		_drawn[who] = line
	var tool: HandTool = entities.tool_of(who)
	var crate: CargoCrate = entities.crates.get(beams[who])
	_drawn[who].visible = tool != null and crate != null
	if not _drawn[who].visible:
		return
	var from := tool.nozzle().origin
	var to := crate.global_position + crate.global_basis.y * crate.edge * 0.5
	# As far as the near side of the crate.
	to -= (to - from).normalized() * crate.edge * 0.5
	_drawn[who].global_transform = between(from, to)


## A cylinder one metre high, stood between two points.
static func between(from: Vector3, to: Vector3) -> Transform3D:
	var along := to - from
	var long := maxf(along.length(), 0.001)
	var y := along / long if along.length() > 0.001 else Vector3.UP
	var x := y.cross(Vector3.RIGHT if absf(y.x) < 0.9 else Vector3.FORWARD).normalized()
	return Transform3D(Basis(x, y * long, x.cross(y)), (from + to) * 0.5)

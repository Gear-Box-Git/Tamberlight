## For tests and pictures: what `UiState.combat` holds of a ship as she comes from her yard, read from data/systems.
class_name RealBays

const NAMES := {"Reactor": "Reactor", "Cooler": "Cooler", "Shield": "Shield generator", "LongDrive": "Long drive",
	"AirPlant": "Air plant", "Scanner": "Scanner", "Engines": "Engines", "Tanks": "Tanks"}


## What EngineeringRoot and Hands need of client/boot/entities.gd.
class Stage:
	extends Node3D
	var ships: Dictionary[int, ShipModel] = {}
	var people: Dictionary[int, Node3D] = {}
	var units: Dictionary[int, Node3D] = {}
	var crates := {}
	var nodes := {}
	var places := {}
	var bases := {}
	var players := {}
	var prizes := {}
	var locks := {}
	var rovers := {}


static func ships() -> PackedStringArray:
	var out: PackedStringArray = []
	for f in DirAccess.get_files_at(ProjectSettings.globalize_path("res://").path_join("../data/systems")):
		if f.ends_with(".ron") and f != "guns.ron":
			out.append(f.get_basename())
	return out


## The state for somebody aboard ship number `id`, with nothing open and nothing broken.
static func state(ship: String, id := 7) -> Dictionary:
	var text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/systems/%s.ron" % ship))
	var row := RegEx.create_from_string("part: (\\w+), room: (\\d+), at: (\\([^)]*\\)), size: (\\d), fitted: \\(maker: (\\w+), grade: \\w, size: (\\d)\\)(?:, reach: ([\\d.]+))?, hatch: Some\\(\\(at: (\\([^)]*\\)), faces: (\\([^)]*\\)), wide: ([\\d.]+)(?:, deep: ([\\d.]+))?(?:, foot: ([\\d.]+))?(?:, up: (\\([^)]*\\)))?")
	var bays := []
	for m in row.search_all(text):
		bays.append({"kind": m.get_string(1), "name": NAMES[m.get_string(1)], "room": m.get_string(2), "here": true, "at": _three(m.get_string(3)), "reach": 1.6,
			"hatch": {"at": _three(m.get_string(8)), "faces": _three(m.get_string(9)), "wide": float(m.get_string(10)), "deep": float(m.get_string(11)), "foot": float(m.get_string(12)), "up": _three(m.get_string(13)) if m.get_string(13) else Vector3.ZERO},
			"near": true, "acts": [], "open": false, "out": false, "fuses": 255, "tone": "", "health": 1.0, "patched": false, "spent": false,
			"part": part(m.get_string(5), int(m.get_string(6)))})
	return {"ship": id, "bays": bays, "loose": [], "carried": null, "doing": null}


static func part(maker: String, size: int) -> Dictionary:
	return {"maker": maker, "size": size, "heavy": size > 2}


static func loose(id: int, kind: String, maker: String, size: int, at: Vector3, held: Variant = null, mine := false) -> Dictionary:
	return {"id": id, "kind": kind, "name": NAMES[kind], "at": at, "held": held, "mine": mine, "carry": 1 << 62 | 7 << 12 | id, "health": 1.0, "patched": false,
		"part": part(maker, size), "order": {"type": "Order", "value": {"type": "Take", "value": id}}}


static func _three(text: String) -> Vector3:
	var n := text.trim_prefix("(").trim_suffix(")").split_floats(",")
	return Vector3(n[0], n[1], n[2])

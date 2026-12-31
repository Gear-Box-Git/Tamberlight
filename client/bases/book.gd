class_name BaseBook
extends RefCounted
## The rules table shared by the base and workbench screens: names, costs, times and what each thing does.
## Written from data/bases and data/craft by `cargo run -p tl-bases --example catalogue`.

const FILE := "res://assets/bases/catalogue.json"
static var _all: Dictionary = {}


static func all() -> Dictionary:
	if _all.is_empty():
		_all = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	return _all


static func good(key: String) -> String:
	return all().goods.get(key, {}).get("name", key.capitalize())


## How well a thing works against the shop's, from the quality (0 to 1000) of what it is made from. 1 is the same.
static func performance(quality: float) -> float:
	var p: Array = all().performance
	var at := clampf(quality, 0.0, 1000.0) / 100.0
	var i := mini(int(at), p.size() - 2)
	return lerpf(p[i], p[i + 1], at - i) / 1000.0


static func grade(quality: float) -> String:
	var g: Array = all().grades
	for i in 3:
		if quality >= g[i]:
			return "ABC"[i]
	return "D"


## What one crate of this kind holds.
static func crate_kg(kind: String) -> float:
	return 1000.0 if kind.ends_with("_tonne") else float(all().goods.get(kind, {}).get("crate_kg", 0.0))


static func kilos(kg: float) -> String:
	return "%s t" % String.num(kg / 1000.0, 1) if kg >= 10000.0 else "%s kg" % UiWords.number(kg)


static func minutes(m: float) -> String:
	if m < 60.0:
		return "%d min" % ceili(m)
	var h := floori(m / 60.0)
	var left := ceili(m - h * 60.0)
	return "%d h" % h if left == 0 else "%d h %d min" % [h, left]


static func quality_word(q: float) -> String:
	if q >= 800.0: return "Excellent"
	if q >= 600.0: return "Good"
	if q >= 400.0: return "Ordinary"
	return "Poor"


## The quality of a thing made from these goods, weighed by how much of each goes in.
static func mix(takes: Array, stock: Dictionary) -> float:
	var kg := 0.0
	var sum := 0.0
	for t: Array in takes:
		kg += t[1]
		sum += t[1] * float(stock.get(t[0], {}).get("quality", 500))
	return sum / kg if kg > 0.0 else 500.0


static func enough(takes: Array, stock: Dictionary) -> bool:
	return takes.all(func(t: Array) -> bool: return stock.get(t[0], {}).get("kg", 0) >= t[1])


## Why a module cannot stand there, or "" if it looks right. The server has the last word.
## `base` is what BaseScreen shows. `skip` is a module id to leave out.
static func why_not(base: Dictionary, key: String, cell: Vector2i, turn: int) -> String:
	var b: Dictionary = all().base
	var size: Array = all().modules[key].size
	var f := Vector2i(int(size[1]), int(size[0])) if turn % 2 else Vector2i(int(size[0]), int(size[1]))
	var plot := int(b.plot_cells)
	var many := 0
	for m: Dictionary in base.modules:
		if m.key == key:
			many += 1
		var o: Array = all().modules[m.key].size
		var g := Vector2i(int(o[1]), int(o[0])) if m.turn % 2 else Vector2i(int(o[0]), int(o[1]))
		if Rect2i(cell, f).intersects(Rect2i(m.cell, g)):
			return "Something stands there already."
	if many >= all().modules[key].most:
		return "This base has as many of these as it can hold."
	for x in f.x:
		for z in f.y:
			var c := cell + Vector2i(x, z)
			var p := Vector2i(floori(float(c.x) / plot), floori(float(c.y) / plot))
			if p not in base.plots:
				return "That is outside your ground."
			var d := depth(base, c)
			if d < 0.0:
				return "The ground is too high there."
			if d > b.legs_m:
				return "The ground falls away too far for its legs."
	var new := {"id": -2, "key": key, "cell": cell, "turn": turn, "level": 1}
	var shut := _newly_shut(base, base.modules + [new])
	if -2 in shut:
		return "Nobody could get in there. Leave room for its door, or join it to something with one."
	for m: Dictionary in base.modules:
		if m.id in shut:
			return "That would block the only way in to the %s." % all().modules[m.key].name.to_lower()
	return ""


## Why a module cannot be taken down, or "".
static func why_keep(base: Dictionary, id: int) -> String:
	var rest: Array = base.modules.filter(func(m: Dictionary) -> bool: return m.id != id)
	var shut := _newly_shut(base, rest)
	for m: Dictionary in rest:
		if m.id in shut:
			return "It is the only way in to the %s. Take that down first." % all().modules[m.key].name.to_lower()
	return ""


static func _newly_shut(base: Dictionary, after: Array) -> Array:
	var here := func(x: float, z: float) -> float: return depth(base, Vector2i((Vector2(x, z) / float(all().base.cell_m) + Vector2.ONE * float(all().base.plot_cells) * 0.5).floor()))
	var before := BaseModel.shut_in(base.modules, here)
	return BaseModel.shut_in(after, here).filter(func(id: int) -> bool: return id not in before)


## Metres from the floor to the ground under a cell, or 1 if the server has not said.
static func depth(base: Dictionary, c: Vector2i) -> float:
	return base.get("depths", {}).get(c, 1.0)

## Everything a player carries or can reach, as one list of things for the gear screen, and where each may go.
## The sizes are `tl_gear::room`'s, the same that the server goes by, which has the last word.
##
## A thing is {"key", "kind", "id", "name", "what", "from", "n", "litres", "kg", "left", "parts", "about", "gun"}:
## `what` and `from` are a `Held` and a `Nook` of tl_core::fight, `n` how many, `litres` and `kg` for each one,
## `left` its condition or -1, and `gun` its place among the guns carried to hand, or -1.
class_name KitThings
extends RefCounted

const AMMO := {"Mm9": "9 mm", "Mm68": "6.8 mm", "Mm86": "8.6 mm", "Mm102": "10.2 mm", "Long44": "Long 44", "Shell12": "Shotgun shells", "Shell40": "40 mm shells",
	"Slug4": "4 mm slugs", "CellVolt": "Volt charge", "PodAmber": "Amber charge", "Gas": "Cutting gas"}
const ROUND := {"Standard": "", "HardTip": ", hard tip", "Hot": ", hot"}
const MOST_GUNS := 3 # as in crates/tl-server/src/fight/fighter.rs
const SLOTS := ["helmet", "chest", "arms", "legs", "boots", "pack", "pressure", "skin"]
const SLOT_WORDS := {"helmet": "Helmet", "chest": "Chest", "arms": "Arms", "legs": "Legs", "boots": "Boots and gloves", "pack": "Backpack", "pressure": "Pressure suit", "skin": "Skin suit"}


static func worn(kit: Dictionary) -> Dictionary:
	var out := {}
	for p: Dictionary in kit.get("worn", []):
		var t := _gear(p, "Worn", "worn:")
		t["slot"] = str(p["id"]).get_slice("_", 2)
		t["key"] = "worn:" + t["slot"]
		t["what"] = {"type": "Piece", "value": {"slot": t["slot"]}}
		out[t["slot"]] = t
	if kit.get("blade") != null:
		out["blade"] = _gear({"id": kit["blade"]}, "Worn", "").merged({"key": "worn:blade", "what": "Blade"}, true)
	return out


static func guns(kit: Dictionary) -> Array:
	var out := []
	for i in kit.get("guns", []).size():
		var g: Dictionary = kit["guns"][i]
		out.append(_gear(g, "Worn", "").merged({"key": "gun:%d" % i, "gun": i, "what": {"type": "Gun", "value": {"at": i, "id": g["id"]}}}, true))
	return out


static func belt(kit: Dictionary) -> Array:
	return _magazines(kit.get("belt", []), "Belt", "belt:")


static func bag(kit: Dictionary) -> Array:
	var b: Dictionary = kit.get("bag", {}).duplicate()
	for k in ["thrown", "dressings", "supplies"]:
		b[k] = kit.get(k, [] if k == "thrown" else 0)
	return inside(b, "Bag", "bag:")


## What is in a backpack, a locker or a heap on the ground.
static func inside(b: Dictionary, from: Variant, key: String) -> Array:
	var out := []
	var gear: Array = b.get("gear", [])
	for i in gear.size():
		var what := {"type": "Gear", "value": {"at": i, "id": gear[i]["id"]}}
		if gear[i].get("made") != null:
			what = {"type": "Made", "value": {"item": gear[i]["made"]["item"]}}
		out.append(_gear(gear[i], from, "").merged({"key": "%sgear:%d:%s" % [key, i, gear[i]["id"]], "what": what}, true))
	out.sort_custom(func(x: Dictionary, y: Dictionary) -> bool: return _rank(x) < _rank(y))
	out.append_array(_magazines(b.get("magazines", []), from, key + "magazine:"))
	for l: Array in b.get("loose", []):
		var r := GearBook.rounds(l[0], 0)
		out.append(_thing("%sloose:%s:%s" % [key, l[0], l[1]], "round", l[0], AMMO.get(l[0], str(l[0])) + ROUND.get(l[1], ""), {"type": "Loose", "value": {"ammo": l[0], "round": l[1]}}, from, l[2],
			r.get("round_l", 0.0), r.get("round_g", 0.0) / 1000.0, "Loose rounds. They go into magazines, or straight into guns that have none"))
	for t: Array in b.get("thrown", []):
		if t[1] > 0:
			out.append(_plain(t[0], {"type": "Thrown", "value": {"id": t[0]}}, from, t[1], key))
	for c: Array in [["dressing", "Dressings", "dressings"], ["supplies", "Supplies", "supplies"]]:
		if b.get(c[2], 0) > 0:
			out.append(_plain(c[0], c[1], from, b[c[2]], key))
	return out


static func _rank(t: Dictionary) -> String:
	return "%d%s%s" % [["gun", "piece", "part", "blade"].find(t["kind"]), t["name"], t["key"]]


static func _thing(key: String, kind: String, id: String, name: String, what: Variant, from: Variant, n: int, litres: float, kg: float, about: String) -> Dictionary:
	return {"key": key, "kind": kind, "id": id, "name": name, "what": what, "from": from, "n": n, "litres": litres, "kg": kg, "left": -1.0, "parts": [], "about": about, "gun": -1}


static func _plain(id: String, what: Variant, from: Variant, n: int, key: String) -> Dictionary:
	var a := GearBook.about(id)
	return _thing(key + id, a.get("kind", "thrown"), id, a.get("name", FightWords.thing(id)), what, from, n, a.get("litres", 0.0), a.get("weight_kg", 0.0), a.get("line", ""))


## A gun, a piece of armour, a part or a blade.
static func _gear(c: Dictionary, from: Variant, key: String) -> Dictionary:
	var id := str(c["id"])
	var a := GearBook.about(id)
	var t := _thing(key + id, a.get("kind", "part"), id, c.get("name", a.get("name", FightWords.thing(id))), null, from, 1, a.get("litres", 0.0), a.get("weight_kg", 0.0), a.get("line", ""))
	t["parts"] = c.get("parts", [])
	if t["kind"] == "gun":
		t["left"] = c.get("condition", 1.0)
		t["about"] = "%s, %d rounds in it" % [a["maker"], c.get("loaded", 0)]
		if not t["parts"].is_empty():
			t["about"] += ", with %s" % UiWords.list(Array(t["parts"]).map(func(p: String) -> String: return str(GearBook.part(p).get("name", p)).to_lower()))
	elif t["kind"] == "piece":
		t["left"] = GearStage.condition(c) if c.get("sides") != null else 1.0
		var slot := id.get_slice("_", 2)
		t["slot"] = slot
		t["piece"] = {"id": id, "sides": c.get("sides", [1.0, 1.0, 1.0, 1.0])}
		t["about"] = "%s, %s" % [SLOT_WORDS.get(slot, slot), a["maker"]] if slot in ["pressure", "skin"] else "%s, %s, %s" % [SLOT_WORDS.get(slot, slot), id.get_slice("_", 1), a["maker"]]
	elif t["about"] == "":
		t["about"] = a.get("maker", "")
	if GearScreen.made_by(c) != "":
		t["about"] += ". " + GearScreen.made_by(c)
	return t


static func _magazines(list: Array, from: Variant, key: String) -> Array:
	var out := []
	for i in list.size():
		var m: Dictionary = list[i]
		var r := GearBook.rounds(m["ammo"], m["capacity"])
		var fits := GearBook.about(m["gun"])
		var t := _thing("%s%d" % [key, i], "magazine", m["gun"], "%d of %d" % [m["count"], m["capacity"]], {"type": "Magazine", "value": {"at": i, "count": m["count"]}}, from, 1,
			r.get("magazine_l", 0.0), (r.get("magazine_g", 0.0) + r.get("round_g", 0.0) * m["count"]) / 1000.0,
			"Magazine for the %s. %s%s" % [fits.get("name", "gun"), AMMO.get(m["ammo"], m["ammo"]), ROUND.get(m["round"], "")])
		t["ammo"] = m["ammo"]
		t["full"] = m["count"] / maxf(1.0, m["capacity"])
		out.append(t)
	return out


## Whether rounds could go from one part empty magazine into another of its kind.
static func can_repack(kit: Dictionary) -> bool:
	var part := {}
	for m: Dictionary in kit.get("belt", []) + kit.get("bag", {}).get("magazines", []):
		if m["count"] > 0 and m["count"] < m["capacity"]:
			var key := [m["gun"], m["ammo"], m["round"], m["capacity"]]
			if part.has(key):
				return true
			part[key] = true
	return false


# Where it may go


## Every place for a thing, best first: {"label", "to", "onto", "why", "action"}. `why` says what stands in the way, or is
## empty. `here` is {"kit", "locker": one is in reach}. `n` is how many of them are meant.
static func ways(t: Dictionary, here: Dictionary, n: int) -> Array:
	var kit: Dictionary = here["kit"]
	var out := []
	var from: Variant = t["from"]
	var add := func(label: String, to: String, why := "", onto: Variant = null) -> void:
		out.append({"label": label, "to": to, "onto": onto, "why": why,
			"action": {"type": "Move", "what": t["what"], "from": from, "to": to, "count": n, "onto": onto}})
	if not from is String or from != "Worn":
		match t["kind"]:
			"piece":
				var suit := GearBook.suit(kit.get("worn", []), t["piece"], "", 0.0)
				add.call("Put it on", "Worn", suit["why"])
			"blade": add.call("Carry it", "Worn")
			"gun":
				var mine: Array = kit.get("guns", [])
				if mine.size() < MOST_GUNS:
					add.call("Carry it", "Worn")
				for i in mine.size():
					add.call("Swap for the %s" % mine[i]["name"], "Worn", "", i)
			"part":
				for i in kit.get("guns", []).size():
					var g: Dictionary = kit["guns"][i]
					if t["id"] in GearBook.parts_for(g["id"]):
						add.call("Fit to the %s" % g["name"], "Worn", "", i)
			"magazine":
				if not from is String or from != "Belt":
					add.call("Onto the belt", "Belt", "" if kit.get("belt", []).size() < int(kit.get("loops", 0)) else "The belt is full")
	if not from is String or from != "Bag":
		if not (from is String and from == "Worn" and t.get("slot") == "pack"):
			var free: float = kit.get("room", 0.0) - kit.get("litres", 0.0)
			var takes: float = t["litres"] * n
			add.call("Take off, into the backpack" if from is String and from == "Worn" and t["kind"] == "piece" else "Into the backpack", "Bag",
				"" if takes <= free + 0.001 else "It needs %s litres and there are %s free" % [litres(takes), litres(maxf(0.0, free))])
	if here["locker"] and not (from is String and from == "Locker"):
		add.call("Into the locker", "Locker")
	if from is String:
		add.call("Put it down", "Ground")
	return out


static func litres(l: float) -> String:
	return "%.1f" % l if l < 10.0 and absf(l - roundf(l)) > 0.04 else "%.0f" % l


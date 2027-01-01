class_name StoresScreen
extends UiDealScreen
## What is kept where you work, at a port's workshop or a base: goods in and out by the crate, things you have
## made, what stands on the racks, and who may come in.

const STORE := "In the store"
const YARD := "Waiting in the yard"
const CRATES := "Crates near you"
const THINGS := "In your locker"
const RACKS := "On the racks"
const PEOPLE := "Who may come in"

var group := STORE
var chosen := ""
var at_base := false ## set by the root: opened as "base_stores" rather than "stores"
var desk: MakeDesk
var why_unseen := "" ## why the server would not show the stores


func build() -> void:
	super()
	if desk == null:
		desk = MakeDesk.join(self, ["Base", "Bench"] if at_base else ["Bench"], refresh)
		desk.answered.connect(func(why: String) -> void:
			waiting = false
			answer = explain(why)
			refresh())
		desk.unseen.connect(func(why: String) -> void:
			why_unseen = explain(why)
			refresh())


func first_ask() -> void:
	desk.look()


func ask(what: Variant) -> void:
	if waiting:
		return
	waiting = true
	answer = ""
	desk.ask(what)
	refresh()


func explain(words: String) -> String:
	match words:
		"You are too far away.": return "Stand at the workshop or the base first, with your ship near if it is to go aboard."
		"There is no room there.": return "There is no room for that."
		"You are not allowed to do that.": return "Whoever owns this has not said you may."
		"Someone else is using that.": return "Take the parts off it at a workbench first." if group == THINGS else "Your hands are full."
	return words


func base() -> Dictionary:
	return state.making.get("base", {}) if at_base else {}


func bench() -> Dictionary:
	return state.making.get("bench", {})


func rows_of(name: String) -> Array:
	match name:
		STORE: return base().get("goods", []) if at_base else bench().get("goods", [])
		YARD: return base().get("yard", [])
		CRATES: return bench().get("crates", [])
		THINGS: return bench().get("things", [])
		RACKS: return base().get("things", [])
		PEOPLE: return base().get("guests", [])
	return []


## False until the server has said what is in this group.
func known(name: String) -> bool:
	if name in [CRATES, THINGS] or (name == STORE and not at_base):
		return not bench().is_empty()
	return not base().is_empty()


func _empty_words() -> String:
	if not known(group):
		return why_unseen if why_unseen != "" else "Asking..."
	return {STORE: "Nothing is kept here yet. Bring some crates in.", YARD: "Nothing is waiting.",
		CRATES: "You have no crates near. Park your ship close by, or carry one in.", THINGS: "Nothing yet. What you make comes here.",
		RACKS: "The racks are empty.", PEOPLE: "Only you. Someone standing near you can be let in."}[group]


func fill_lists() -> void:
	_title.text = "Stores"
	_sub.text = base()["card"]["name"] if not base().is_empty() else Making.bench_place(state.making) if not bench().is_empty() else ""
	for g: String in ([STORE, YARD, CRATES, THINGS, RACKS, PEOPLE] if at_base else [STORE, CRATES, THINGS]):
		group_row(g, rows_of(g).size() if known(g) else -1, g == group, _pick_group.bind(g))
	var gap := Control.new()
	gap.custom_minimum_size.y = 20
	_side.add_child(gap)
	group_row("Make things", -1, false, func() -> void: go.emit("bench"))
	if at_base:
		group_row("Plan and power", -1, false, func() -> void: go.emit("base"))
	var rows := rows_of(group)
	# With large text the list is under the groups and out of sight, so the words go on the right.
	if rows.is_empty() and not _large():
		_rows.add_child(UiKit.wrapped(_empty_words(), "Quiet"))
	var keys := rows.map(_key)
	if chosen not in keys:
		chosen = keys[0] if not keys.is_empty() else ""
	for r: Dictionary in rows:
		var key := _key(r)
		if group == PEOPLE:
			list_row(key, r["name"] if r["name"] != "" else "Someone", "%s: %s" % [r["role"], Making.ROLES[r["role"]]], [], key == chosen, _pick.bind(key))
		elif r.has("what"):
			list_row(key, Making.thing(r["what"]), "Made by %s" % r["maker"] if r["maker"] != null else "", [["quality", BaseBook.quality_word(r["quality"])]], key == chosen, _pick.bind(key))
		else:
			list_row(key, BaseBook.good(r["good"]), "", [["quality", BaseBook.quality_word(r["quality"])], ["weight", BaseBook.kilos(r["kg"])]], key == chosen, _pick.bind(key))


static func _key(r: Dictionary) -> String:
	return str(r.get("item", r.get("id", r.get("good", ""))))


func _pick_group(g: String) -> void:
	group = g
	chosen = ""
	answer = ""
	refresh()


func _pick(key: String) -> void:
	chosen = key


func _row() -> Dictionary:
	for r: Dictionary in rows_of(group):
		if _key(r) == chosen:
			return r
	return {}


func fill_detail() -> void:
	if waiting:
		_detail.add_child(UiKit.label("One moment.", "Quiet"))
	if _large() and rows_of(group).is_empty():
		_detail.add_child(UiKit.wrapped(_empty_words(), "Quiet"))
	if group == PEOPLE:
		_people()
		return
	var r := _row()
	if r.is_empty():
		if bench().get("unclaimed", false):
			_reclaim()
		return
	var name := Making.thing(r["what"]) if r.has("what") else BaseBook.good(r["good"])
	_detail.add_child(UiKit.wrapped(name, "Heading"))
	var room: int = bench().get("room", 0)
	match group:
		STORE, YARD:
			_detail.add_child(UiKit.fact("Here", "%s, %s" % [BaseBook.kilos(r["kg"]), BaseBook.quality_word(r["quality"]).to_lower()]))
			for c: Dictionary in r["crates"]:
				var short: bool = r["kg"] < c["kg"]
				_detail.add_child(UiKit.fact("One crate holds", BaseBook.kilos(c["kg"]), "attention" if short else ""))
				if c["by_hand"] or not at_base:
					foot_button("Fill a crate of %s%s" % [BaseBook.kilos(c["kg"]), " and take it in your hands" if at_base else " for the freight lift"],
						ask.bind({"type": "Pack", "crate_of": c["kind"], "aboard": false}), short)
				foot_button("Fill a crate of %s into your ship" % BaseBook.kilos(c["kg"]), ask.bind({"type": "Pack", "crate_of": c["kind"], "aboard": true}), short)
		CRATES:
			_detail.add_child(UiKit.fact("Holds", "%s, %s" % [BaseBook.kilos(r["kg"]), BaseBook.quality_word(r["quality"]).to_lower()]))
			_detail.add_child(UiKit.fact("Room here", BaseBook.kilos(room), "attention" if room < r["kg"] else ""))
			foot_button("Empty it into the store", ask.bind({"type": "Bring", "items": [r["item"]]}), room < r["kg"])
			var all := _that_fit(room)
			if all.size() > 1:
				foot_button("Empty all %d that fit" % all.size(), ask.bind({"type": "Bring", "items": all}))
			if at_base:
				foot_button("Put it on the racks as it is", ask.bind({"type": "Rack", "item": r["item"]}))
		THINGS:
			var s: Dictionary = BaseBook.all().designs.get(r["what"], {})
			_detail.add_child(UiKit.fact("Quality", BaseBook.quality_word(r["quality"])))
			var kept: String = {"gun": "gun locker", "armour": "wardrobe", "suit": "wardrobe"}.get(r["what"].get_slice(".", 0), "")
			if kept != "":
				_detail.add_child(UiKit.wrapped("It waits for you in your %s. A port's shop can put it up for sale." % kept))
			_detail.add_child(UiKit.wrapped("Taking it apart gives some of the material back, and teaches you %d%% of its plan." % s.get("teaches", 0)))
			foot_button("Take it apart", ask.bind({"type": "TakeApart", "item": r["item"]}))
			if at_base:
				foot_button("Put it on the racks", ask.bind({"type": "Rack", "item": r["item"]}))
		RACKS:
			if r["maker"] != null:
				_detail.add_child(UiKit.fact("Made by", r["maker"]))
			foot_button("Take it", ask.bind({"type": "Unrack", "item": r["item"]}))
	if bench().get("unclaimed", false):
		_reclaim()


func _that_fit(room: int) -> Array:
	var out: Array = []
	for c: Dictionary in rows_of(CRATES):
		if c["kg"] <= room and out.size() < 32:
			room -= c["kg"]
			out.append(c["item"])
	return out


func _reclaim() -> void:
	_detail.add_child(UiKit.wrapped("What was in a base of yours waits here."))
	foot_button("Fetch what was in your old base", ask.bind("Reclaim"))


func _people() -> void:
	if not known(PEOPLE):
		return
	var own: bool = base().get("may", {}).get("own", false)
	var r := _row()
	if not own:
		_detail.add_child(UiKit.wrapped("Only the owner says who may come in."))
		return
	if not r.is_empty():
		_detail.add_child(UiKit.wrapped(r["name"], "Heading"))
		foot_button("Send them away", ask.bind({"type": "Dismiss", "guest": r["id"]}))
	_detail.add_child(UiKit.wrapped("To let someone in, or to change what they may do, stand near them."))
	for id: int in link.names:
		if id == link.you or link.names[id] == r.get("name", ""):
			continue
		for role: String in Making.ROLES:
			foot_button("Let %s in as %s: %s" % [link.names[id], role.to_lower(), Making.ROLES[role]], ask.bind({"type": "Admit", "who": id, "role": role}))

## The firing range, as far as it needs a screen. Opened at a counter or a workbench it takes the player there with the
## gun in `trying`. Opened at their lane it sends the paper out, and changes guns. The shooting is done on their feet.
class_name RangeScreen
extends UiScreen

const KINDS := [["pistol", "Pistols"], ["shortgun", "Short guns"], ["shotgun", "Shotguns"], ["rifle", "Rifles"], ["longgun", "Long guns"],
	["supportgun", "Support guns"], ["launcher", "Launchers"]]

## What to try, set by whoever opens the screen: {id, parts, seed, quality}.
static var trying := {}

var _ways: HFlowContainer


func build() -> void:
	var at := FiringRange.current
	if at == null or at.lane < 0 and trying.is_empty() and at.door.is_empty():
		_only("Pick a gun at the counter first")
		return
	if at.lane < 0 and not trying.is_empty():
		_only("Going to the firing range")
		_go(trying)
		return
	cover = 0.55
	var v := UiKit.vbox(18)
	body.add_child(v)
	v.add_child(UiKit.label("Lane %d" % (at.lane + 1) if at.lane >= 0 else "Firing range", "Title"))
	var columns := UiKit.hbox(42)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(columns)
	if at.lane >= 0:
		var left := UiKit.vbox(18)
		left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		columns.add_child(left)
		left.add_child(UiKit.label("Send the target to", "Heading"))
		_ways = HFlowContainer.new()
		left.add_child(_ways)
		for d in FiringRange.DISTANCES:
			var b := UiKit.button("%d m" % d, func() -> void:
				at.send(d)
				closed.emit(), "RowButton")
			b.toggle_mode = true
			b.button_pressed = d == at.metres
			b.set_meta("key", "far:%d" % d)
			_ways.add_child(b)
		var row := HFlowContainer.new()
		left.add_child(row)
		for b: Array in [["New paper", "paper", func() -> void:
				at.new_paper()
				closed.emit()], ["Leave the range", "leave", func() -> void:
				link.request({"type": "Fight", "value": {"type": "LeaveRange"}})
				closed.emit()]]:
			var made := UiKit.button(b[0], b[2])
			made.set_meta("key", b[1])
			row.add_child(made)
	var guns := UiKit.vbox(10)
	guns.add_child(UiKit.label("Try another gun" if at.lane >= 0 else "Choose a gun to try", "Heading"))
	var own := _gun("The guns you carry", "own", {})
	own.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN # or it would lie to the right of the guns below
	guns.add_child(own)
	var all := _guns()
	for kind: Array in KINDS:
		if not all.has(kind[0]):
			continue
		guns.add_child(UiKit.label(kind[1], "Quiet"))
		var flow := HFlowContainer.new()
		guns.add_child(flow)
		for g: Array in all[kind[0]]:
			flow.add_child(_gun(g[1], "gun:" + g[0], {"id": g[0]}))
	var list := UiKit.scroll(guns)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.size_flags_stretch_ratio = 1.6
	columns.add_child(list)
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])


## One line and a way back.
func _only(words: String) -> void:
	var v := UiKit.vbox(18)
	v.add_child(UiKit.label(words, "Title"))
	var back := UiKit.button("Back", func() -> void: closed.emit())
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	v.add_child(back)
	body.add_child(v)
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back"]])


func _gun(words: String, key: String, gun: Dictionary) -> Button:
	var b := UiKit.button(words, _go.bind(gun), "RowButton")
	b.set_meta("key", key)
	return b


## Every gun there is, by kind, as [id, name].
static func _guns() -> Dictionary:
	var out := {}
	for file in ResourceLoader.list_directory("res://assets/gear/guns"):
		if not file.ends_with(".glb"):
			continue
		var about: Dictionary = GearBook.bench(file.get_basename(), PackedStringArray(), 0, 500, "", "")
		if about.is_empty() or about["kind"] == "blade":
			continue
		if not out.has(about["kind"]):
			out[about["kind"]] = []
		out[about["kind"]].append([file.get_basename(), about["name"]])
	return out


## Asks for a lane, or only for the gun once they have one. With no gun it is copies of their own.
func _go(gun: Dictionary) -> void:
	var at := {"target": 0, "point": ""}
	if FiringRange.current.lane < 0:
		if state.shelf.has("target") and FiringRange.current.door.is_empty():
			at = {"target": state.shelf["target"], "point": state.shelf["point"]}
		elif not FiringRange.current.door.is_empty():
			at = FiringRange.current.door.duplicate()
	var lent: Variant = null if gun.is_empty() else {"id": gun["id"], "parts": Array(gun.get("parts", [])), "seed": int(gun.get("seed", 0)), "quality": int(gun.get("quality", 500))}
	link.request({"type": "Fight", "value": {"type": "Range", "gun": lent}.merged(at)})


func first_focus() -> void:
	if _ways != null:
		for b: Button in _ways.get_children():
			if b.button_pressed and b.is_inside_tree():
				b.grab_focus()
				return
	super()

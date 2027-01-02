extends RefCounted
## The cockpit panels with the longest and the most they can be asked to show, as test_cockpit_reading.gd has it.

const Reading := preload("res://ui/tests/test_cockpit_reading.gd")


static func _grid(root: Window, shown: Array) -> void:
	var states: Array = Reading.new()._crowded()
	for i in shown.size():
		var p := UiCockpitPanel.make(shown[i][0], states[shown[i][1]])
		p.scale = Vector2.ONE * 0.72
		p.position = Vector2(12 + (i % 3) * 474, 12 + (i / 3) * 356)
		root.add_child(p)


static func cockpit_crowded(root: Window) -> void:
	_grid(root, [["course", 0], ["course", 1], ["course", 2], ["flight", 1], ["systems", 1], ["radar", 1]])


static func cockpit_crowded_2(root: Window) -> void:
	_grid(root, [["course", 4], ["course", 5], ["load", 0], ["crew", 0], ["crew", 3], ["radar", 0]])

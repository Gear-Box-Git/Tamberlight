extends RefCounted
## The page where buttons are set, with a stick and a throttle connected.

static func sticks(root: Window) -> void:
	var s := UiState.new()
	UiDemo.fill(s)
	var screen := UiSettingsScreen.new()
	var link := UiGameLink.new(s)
	var c := UiControls.new()
	root.add_child(link)
	root.add_child(c)
	UiSticks.look([[7, "TWCS Throttle", "t"], [8, "T16000M", "s"]])
	c.device = "stick"
	root.add_child(screen.setup(s, link, c))
	screen.open_page("keys")

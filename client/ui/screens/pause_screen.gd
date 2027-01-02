class_name UiPauseScreen
extends UiScreen
## The menu over a running game. Nothing stops while it is open.
## Emits closed, bring_back, go("settings"), go("controls"), go("quit") and leave_game.

signal leave_game
signal bring_back

var confirm: Confirm


func build() -> void:
	cover = 0.6
	var v := UiKit.vbox(6)
	v.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	v.add_child(UiKit.label("Menu", "Title"))
	v.add_child(UiKit.wrapped("The game keeps running.", "Quiet"))
	if state.open_port > 0:
		v.add_child(UiKit.wrapped(_how_to_join(_own_addresses(IP.get_local_interfaces()))))
	if not state.solo and not state.testing and not state.playing.is_empty():
		v.add_child(UiKit.wrapped(UiWords.who_is_here(state.playing)))
	var gap := Control.new()
	gap.custom_minimum_size.y = 14
	v.add_child(gap)
	v.add_child(UiKit.button("Back to game", close, "WordButton"))
	if state.testing:
		v.add_child(UiKit.button("Test menu", func() -> void: go.emit("test"), "WordButton"))
	if state.connected:
		v.add_child(UiKit.button("Your ships", func() -> void: go.emit("ships"), "WordButton"))
	if state.making.get("bases", false):
		v.add_child(UiKit.button("Your bases", func() -> void: go.emit("bases"), "WordButton"))
	if state.story.get("open", false):
		v.add_child(UiKit.button("Stories", func() -> void: go.emit("stories"), "WordButton"))
	if state.social.get("open", false):
		v.add_child(UiKit.button("Friends and party", func() -> void: go.emit("people"), "WordButton"))
	if state.connected and not state.solo:
		v.add_child(UiKit.button("People near you", func() -> void: go.emit("nearby"), "WordButton"))
	if state.context == "foot" and state.connected:
		v.add_child(UiKit.button("Your look", _look, "WordButton"))
		v.add_child(UiKit.button("Your clothes", func() -> void: go.emit("clothes"), "WordButton"))
	if state.context == "foot":
		v.add_child(UiKit.button("Bring me back", _ask_back, "WordButton"))
	v.add_child(UiKit.button("Settings", func() -> void: go.emit("settings"), "WordButton"))
	v.add_child(UiKit.button("Controls", func() -> void: go.emit("controls"), "WordButton"))
	v.add_child(UiKit.button("Leave game", _ask_leave, "WordButton"))
	v.add_child(UiKit.button("Quit to desktop", _ask_quit, "WordButton"))
	var s := UiKit.scroll(v)
	s.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	s.custom_minimum_size.x = 420
	body.add_child(s)
	show_hints([["Enter", "A", "Choose"], ["Esc", "B", "Back to game"]])


func back() -> bool:
	return Confirm.dismiss(confirm)


## Free for somebody who has no look yet, and in a test world. Everybody else is told where to go.
func _look() -> void:
	if state.testing or state.look.is_empty():
		go.emit("look")
		return
	confirm = Confirm.ask(self, "Changing your look", UiLookScreen.where_to(state), "Open the map", func() -> void: go.emit("map"), "Back")


func _ask_back() -> void:
	confirm = Confirm.ask(self, "Bring you back?",
		"For when you are stuck. Stand still for ten seconds and you are put back on your feet close by, or in your ship. Far from both, you are fetched home for up to 150 credits, and a crate in your hands stays behind.",
		"Bring me back", func() -> void:
			bring_back.emit()
			close())


func _ask_leave() -> void:
	confirm = Confirm.ask(self, "Leave this game?",
		"You go back to the title screen. " + _what_is_kept(),
		"Leave game", func() -> void: leave_game.emit())


## Without the networks that only exist inside this computer, for virtual machines and the like.
static func _own_addresses(networks: Array) -> PackedStringArray:
	var out := PackedStringArray()
	for n: Dictionary in networks:
		var label := (str(n["friendly"]) + " " + str(n["name"])).to_lower()
		if not ["docker", "vethernet", "virtual", "vmware", "vmnet", "veth", "virbr", "br-", "wsl"].any(func(w: String) -> bool: return w in label):
			out.append_array(n["addresses"])
	return out


## Words for friends, from every address this computer has.
func _how_to_join(addresses: PackedStringArray) -> String:
	var home: Array[String] = []
	for a in addresses:
		var n := a.split(".")
		if n.size() == 4 and (n[0] == "10" or (n[0] == "192" and n[1] == "168") or (n[0] == "172" and int(n[1]) in range(16, 32))):
			home.append(a)
	if home.is_empty():
		return "Friends can join at this computer's address, on UDP port %d." % state.open_port
	return "Friends on your network can join at %s. For friends elsewhere, your router must send UDP port %d to this computer." % [" or ".join(home), state.open_port]


func _what_is_kept() -> String:
	if state.solo:
		return "Your world is saved and stops until you come back."
	if state.open_port > 0:
		return "The game stops for everyone in it, and is saved."
	return "The server keeps your ship, cargo and credits, and the game carries on without you."


func _ask_quit() -> void:
	confirm = Confirm.ask(self, "Quit to desktop?",
		"Tamberlight closes. " + _what_is_kept(),
		"Quit", func() -> void: go.emit("quit"))


## A question laid over one screen. The safe answer has focus first.
class Confirm:
	extends ColorRect

	var yes: Button
	var no: Button
	var _back_to: Control

	static func ask(screen: UiScreen, title: String, text: String, yes_text: String, on_yes: Callable, no_text := "Cancel", on_no := Callable()) -> Confirm:
		var c := Confirm.new()
		c.color = Color(UiStyle.DARK, 0.85)
		c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		c.mouse_filter = Control.MOUSE_FILTER_STOP
		c._back_to = screen.get_viewport().gui_get_focus_owner()
		var centre := CenterContainer.new()
		centre.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		c.add_child(centre)
		var panel := PanelContainer.new()
		panel.custom_minimum_size.x = minf(560.0 * maxf(1.0, UiStyle.px(100) / 100.0), 1200.0)
		panel.add_theme_stylebox_override("panel", UiStyle.box(UiStyle.DARK, UiStyle.LINE, 1, 28))
		centre.add_child(panel)
		var v := UiKit.vbox(16)
		panel.add_child(v)
		v.add_child(UiKit.wrapped(title, "Heading"))
		v.add_child(UiKit.wrapped(text))
		var h := UiKit.hbox(12)
		c.no = UiKit.button(no_text, func() -> void:
			dismiss(c)
			if on_no.is_valid():
				on_no.call())
		c.yes = UiKit.button(yes_text, func() -> void:
			dismiss(c)
			on_yes.call())
		for b: Button in [c.no, c.yes]:
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			h.add_child(b)
		v.add_child(h)
		screen.add_child(c)
		# Focus cannot wander to the screen underneath.
		for b: Button in [c.no, c.yes]:
			var self_path := b.get_path()
			var other := c.yes if b == c.no else c.no
			b.focus_neighbor_top = self_path
			b.focus_neighbor_bottom = self_path
			b.focus_neighbor_left = other.get_path()
			b.focus_neighbor_right = other.get_path()
			b.focus_next = other.get_path()
			b.focus_previous = other.get_path()
		c.no.grab_focus()
		return c

	## Closes without answering. True when there was something to close.
	## `c` may be gone already, which only an untyped argument survives.
	static func dismiss(c: Variant) -> bool:
		if not is_instance_valid(c) or c.is_queued_for_deletion():
			return false
		c.hide()
		if is_instance_valid(c._back_to) and c._back_to.is_inside_tree():
			c._back_to.grab_focus()
		c.queue_free()
		return true


## The older way to call `show_hints`, for screens outside this folder.
static func menu_hints(screen: UiScreen, rows: Array) -> void:
	screen.show_hints(rows)

extends RefCounted


## The keys over the server screen, half way through an address.
static func keyboard_address(root: Window) -> void:
	UiServersScreen.path = "user://test_servers.cfg"
	var s := UiState.new()
	var link := UiGameLink.new(s)
	var c := UiControls.new()
	root.add_child(c)
	c._use_device("pad")
	var screen := UiServersScreen.new()
	screen.setup(s, link, c)
	root.add_child(screen)
	var k := UiKeyboard.make(c)
	root.add_child(k)
	screen.address_edit.text = "[2001:db8::5]:7"
	k.open(screen.address_edit)
	k.at = Vector2i(9, 0)


## The same for chat with a flight stick, in a party and with a long message.
static func keyboard_chat(root: Window) -> void:
	var s := UiState.new()
	UiDemo.fill(s)
	s.crew = [{"name": "Ari"}]
	var link := UiGameLink.new(s)
	var c := UiControls.new()
	root.add_child(c)
	c._use_device("stick")
	var chat := UiChatBox.make(link, c)
	chat.theme = UiStyle.theme()
	root.add_child(chat)
	var k := UiKeyboard.make(c)
	root.add_child(k)
	chat.open()
	chat.edit.text = "Meet me at the far landing pad behind the market, I have the crates of medicine and the ship is nearly out of fuel, so bring the tanker if it is free and tell Juno on the way over"
	k.open(chat.edit)
	k.shift = 2
	k.at = Vector2i(1, 5)

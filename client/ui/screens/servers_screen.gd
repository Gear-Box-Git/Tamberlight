class_name UiServersScreen
extends UiScreen
## Join a friend's server or start one here.
## The root calls show_status and set_busy as the connection goes on.

signal join(address: String, player_name: String)
signal host(player_name: String)
signal stop ## gave up waiting

const PATH := "user://servers.cfg"
const KEEP := 6
const NAME_MAX := 24

static var path := PATH

var name_edit: LineEdit
var address_edit: LineEdit
var join_button: Button
var host_button: Button
var stop_button: Button
var status: Label
var busy := false
var _recent: VBoxContainer


func build() -> void:
	var page := UiKit.vbox(18)
	page.add_child(UiKit.label("Play with friends", "Title"))
	var cols := UiKit.hbox(64)
	page.add_child(cols)

	var left := UiKit.vbox(10)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 1.4
	cols.add_child(left)
	left.add_child(UiKit.label("Your name", "Body"))
	name_edit = _field(saved_name(false), "What others see")
	name_edit.max_length = NAME_MAX
	left.add_child(name_edit)
	left.add_child(UiKit.label("Server address", "Body"))
	address_edit = _field("", "For example 192.168.1.20 or play.example.org:7000")
	address_edit.text_submitted.connect(func(_t: String) -> void: _join())
	left.add_child(address_edit)
	join_button = UiKit.button("Join", _join)
	left.add_child(join_button)
	stop_button = UiKit.button("Stop trying", _stop)
	stop_button.hide()
	left.add_child(stop_button)
	status = UiKit.wrapped("")
	left.add_child(status)
	_recent = UiKit.vbox(0)
	left.add_child(_recent)

	var right := UiKit.vbox(10)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cols.add_child(right)
	right.add_child(UiKit.label("Host on this computer", "Heading"))
	right.add_child(UiKit.wrapped("Starts a server here and joins it. Friends on your home network can join with this computer's address. Friends elsewhere need your router to let them in."))
	right.add_child(UiKit.wrapped("The game stops for everyone when you leave.", "Quiet"))
	host_button = UiKit.button("Host a game", _host)
	right.add_child(host_button)

	body.add_child(UiKit.scroll(page))
	UiPauseScreen.menu_hints(self, [["Enter", "A", "Choose"], ["Esc", "B", "Back"]])
	_fill_recent()


func first_focus() -> void:
	if is_inside_tree():
		(address_edit if name_edit.text != "" else name_edit).grab_focus()


func back() -> bool:
	if busy:
		_stop()
		return true
	return false


func show_status(text: String, tone := "") -> void:
	status.text = text
	status.add_theme_color_override("font_color", UiStyle.tone(tone))


## While waiting only "Stop trying" can be used.
func set_busy(on: bool) -> void:
	busy = on
	for b: Button in [join_button, host_button]:
		b.disabled = on
		b.focus_mode = Control.FOCUS_NONE if on else Control.FOCUS_ALL
	for e: LineEdit in [name_edit, address_edit]:
		e.editable = not on
	for b in _recent.find_children("*", "Button", true, false):
		b.disabled = on
	stop_button.visible = on
	if is_inside_tree():
		(stop_button if on else join_button).grab_focus()


func _field(text: String, hint_text: String) -> LineEdit:
	var e := LineEdit.new()
	e.text = text
	e.placeholder_text = hint_text
	e.select_all_on_focus = true
	e.context_menu_enabled = false
	return e


func _join() -> void:
	if busy: return
	var who := _checked_name()
	if who == "": return
	var a := parse_address(address_edit.text)
	if a["error"] != "":
		show_status(a["error"], "attention")
		address_edit.grab_focus()
		return
	remember(a["text"], who)
	_fill_recent()
	set_busy(true)
	show_status("Connecting to %s" % a["text"])
	join.emit(a["text"], who)


func _host() -> void:
	if busy: return
	var who := _checked_name()
	if who == "": return
	remember("", who)
	set_busy(true)
	show_status("Starting a server on this computer")
	host.emit(who)


func _stop() -> void:
	set_busy(false)
	show_status("Stopped.")
	stop.emit()


func _checked_name() -> String:
	var who := clean_name(name_edit.text)
	if who == "":
		show_status("Type a name of 2 to %d letters first." % NAME_MAX, "attention")
		name_edit.grab_focus()
	return who


func _fill_recent() -> void:
	UiKit.clear(_recent)
	var all := recent()
	if all.is_empty(): return
	_recent.add_child(UiKit.label("Joined before", "Heading"))
	for a in all:
		var h := UiKit.hbox(8)
		var use := UiKit.button(a, func() -> void:
			address_edit.text = a
			_join(), "RowButton")
		use.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		use.clip_text = true
		h.add_child(use)
		h.add_child(UiKit.button("Forget", func() -> void:
			forget(a)
			_fill_recent()
			address_edit.grab_focus(), "RowButton"))
		_recent.add_child(h)


## "" when the name cannot be used.
static func clean_name(text: String) -> String:
	var out := ""
	for ch in text.strip_edges().strip_escapes():
		if ch == " " and out.ends_with(" "): continue
		out += ch
	return out if out.length() >= 2 and out.length() <= NAME_MAX else ""


## {"host", "port": 0 when not given, "text": tidy form, "error": plain words or ""}.
static func parse_address(raw: String) -> Dictionary:
	var t := raw.strip_edges()
	var host_part := t
	var port_part := ""
	var has_port := false
	if t == "":
		return _bad("Type the address your friend gave you.")
	if "://" in t or "/" in t:
		return _bad("Use only the name or number, without https:// or slashes.")
	if t.begins_with("["):
		var end := t.find("]")
		if end < 0:
			return _bad("The ] at the end of the address is missing.")
		host_part = t.substr(1, end - 1)
		var rest := t.substr(end + 1)
		if rest != "":
			if not rest.begins_with(":"):
				return _bad("Put a colon between the address and the port.")
			has_port = true
			port_part = rest.substr(1)
		if ":" not in host_part or not host_part.is_valid_ip_address():
			return _bad("That is not a full IPv6 address.")
	elif t.count(":") > 1:
		if not t.is_valid_ip_address():
			return _bad("That is not a full IPv6 address.")
	else:
		if ":" in t:
			has_port = true
			host_part = t.get_slice(":", 0)
			port_part = t.get_slice(":", 1)
		if not _good_host(host_part):
			return _bad("That address does not look right. Check it for spaces and typing mistakes.")
	var port := 0
	if has_port:
		var digits := RegEx.create_from_string("^[0-9]{1,5}$")
		if digits.search(port_part) == null or int(port_part) < 1 or int(port_part) > 65535:
			return _bad("The port after the colon must be a number from 1 to 65535.")
		port = int(port_part)
	var v6 := ":" in host_part
	host_part = host_part.to_lower()
	var tidy := host_part
	if port > 0:
		tidy = ("[%s]:%d" if v6 else "%s:%d") % [host_part, port]
	return {"host": host_part, "port": port, "text": tidy, "error": ""}


static func _bad(why: String) -> Dictionary:
	return {"host": "", "port": 0, "text": "", "error": why}


static func _good_host(h: String) -> bool:
	if h.length() < 1 or h.length() > 253: return false
	if RegEx.create_from_string("^[0-9.]+$").search(h) != null:
		return h.is_valid_ip_address()
	return RegEx.create_from_string("^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$").search(h) != null


static func saved_name(or_default := true) -> String:
	var f := ConfigFile.new()
	f.load(path)
	var n := clean_name(str(f.get_value("player", "name", "")))
	return "Pilot" if n == "" and or_default else n


static func recent() -> Array[String]:
	var f := ConfigFile.new()
	f.load(path)
	var out: Array[String] = []
	var got: Variant = f.get_value("servers", "recent", [])
	if got is Array:
		for a in got:
			if a is String and parse_address(a)["error"] == "" and a not in out and out.size() < KEEP:
				out.append(a)
	return out


static func remember(address: String, player_name: String) -> void:
	var all := recent()
	if address != "":
		all.erase(address)
		all.push_front(address)
	_write(all.slice(0, KEEP), player_name)


static func forget(address: String) -> void:
	var all := recent()
	all.erase(address)
	_write(all, saved_name(false))


static func _write(all: Array, player_name: String) -> void:
	var f := ConfigFile.new()
	f.set_value("player", "name", player_name)
	f.set_value("servers", "recent", Array(all))
	f.save(path)

extends RefCounted
## Capture scenes for friends, party and company.

const Menus := preload("res://ui/tests/scenes_menus.gd")


static func _open(root: Node, group: String, chosen := "", facts := UiDemo.social()) -> UiPeopleScreen:
	var s := UiPeopleScreen.new()
	Menus._put(root, s)
	s.link.names = {11: "Sam", 12: "Ari", 14: "Teo"}
	s.link.me = 11
	s.state.take({"social": facts})
	s.group = group
	s.chosen = chosen
	s.refresh()
	return s


static func people_waiting(root: Node) -> void:
	_open(root, UiPeopleScreen.WAITING)


static func people_friends(root: Node) -> void:
	_open(root, UiPeopleScreen.FRIENDS)


static func people_party(root: Node) -> void:
	_open(root, UiPeopleScreen.PARTY, "who:2")


static func people_party_own(root: Node) -> void:
	_open(root, UiPeopleScreen.PARTY, "own")


static func people_company(root: Node) -> void:
	_open(root, UiPeopleScreen.COMPANY, "own")


static func people_hangar(root: Node) -> void:
	_open(root, UiPeopleScreen.HANGAR, "ship:602")


static func people_near(root: Node) -> void:
	_open(root, UiPeopleScreen.NEAR, "near:14")


static func people_lessons(root: Node) -> void:
	_open(root, UiPeopleScreen.LESSONS, "own")


static func people_ranks(root: Node) -> void:
	_open(root, UiPeopleScreen.RANKS, "rank:1")


static func people_new_company(root: Node) -> void:
	var facts := UiDemo.social()
	facts["company"] = null
	facts.erase("roster")
	_open(root, UiPeopleScreen.COMPANY, "", facts)


static func _nearby(root: Node) -> UiNearbyScreen:
	var s := UiNearbyScreen.new()
	Menus._put(root, s)
	s.link.names = {11: "Sam", 12: "Ari", 14: "Teo", 15: "Alexandria Featherstonehaugh"}
	s.link.me = 11
	s.link.heard = {14: "Teo", 16: "Wren"}
	s.link.mute("Wren", true)
	s.state.take({"money": 8450, "player_name": "Sam", "talking": ["Teo"]})
	s.chosen = "Ari"
	s.refresh()
	return s


static func nearby(root: Node) -> void:
	_nearby(root)


static func nearby_money(root: Node) -> void:
	var s := _nearby(root)
	s.sending = true
	s.refresh()


static func nearby_confirm(root: Node) -> void:
	var s := _nearby(root)
	s.sending = true
	s.refresh()
	s._ask_send(12, "Ari")


static func nearby_waiting(root: Node) -> void:
	var s := _nearby(root)
	s.link.paying = {"seq": 1, "name": "Ari", "amount": 50, "since": -60_000}
	s.refresh()

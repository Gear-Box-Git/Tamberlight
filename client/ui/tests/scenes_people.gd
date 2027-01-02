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

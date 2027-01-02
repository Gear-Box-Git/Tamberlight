extends RefCounted
## Capture scenes for the shop, contracts and trade.

const Menus := preload("res://ui/tests/scenes_menus.gd")


static func _open(root: Node, screen: UiDealScreen, deals: Dictionary) -> UiDealScreen:
	Menus._put(root, screen)
	screen.link.names[4] = "Ari"
	screen.state.take({"deals": deals})
	return screen


static func trade_buy(root: Node) -> void:
	_open(root, UiTradeScreen.new(), UiDemo.deals())


static func trade_sell(root: Node) -> void:
	var s: UiTradeScreen = _open(root, UiTradeScreen.new(), UiDemo.deals())
	s._pick_group(UiTradeScreen.MINE)


static func trade_order(root: Node) -> void:
	var s: UiTradeScreen = _open(root, UiTradeScreen.new(), UiDemo.deals())
	s._open_form("order")


static func contract_open(root: Node) -> void:
	_open(root, UiContractScreen.new(), UiDemo.deals())


static func contract_send(root: Node) -> void:
	var s: UiContractScreen = _open(root, UiContractScreen.new(), UiDemo.deals())
	s.group = UiContractScreen.SEND
	s.refresh()


static func swap_table(root: Node) -> void:
	_open(root, UiSwapScreen.new(), UiDemo.deals().merged({"swap": UiDemo.swap()}))


static func ships(root: Node) -> void:
	_open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))


static func ships_own(root: Node) -> void:
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("302")
	s.refresh()


static func works_melt(root: Node) -> void:
	_open(root, UiWorksScreen.new(), UiDemo.deals().merged({"works": UiDemo.works()}))


static func works_inside(root: Node) -> void:
	var s: UiWorksScreen = _open(root, UiWorksScreen.new(), UiDemo.deals().merged({"works": UiDemo.works()}))
	s._pick_group(UiWorksScreen.INSIDE)


static func ships_paint(root: Node) -> void:
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("302")
	s._start_painting(s._own())
	s.stage.still = true
	s._try_on(0, {"key": "brick", "rgb": [158, 70, 46]})
	s._try_on(1, {"key": "sand", "rgb": [196, 168, 120]})
	s.trying["number"] = 42
	s.trying["wear"] = 40
	s.refresh()


static func ships_fit(root: Node) -> void:
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("301")
	s.state.money = 84500
	s._start_fitting(s._own())
	s._look_at("tern_escort")
	s.stage.still = true


static func _insure(root: Node, id: String) -> UiYardScreen:
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick(id)
	s.state.take({"money": 1500})
	s._start_insuring(s._own())
	return s


static func ships_insure(root: Node) -> void:
	_insure(root, "301")


static func ships_insure_more(root: Node) -> void:
	_insure(root, "302")


static func ships_own_lost(root: Node) -> void:
	var ships := UiDemo.ships()
	ships["mine"][0]["lost"] = {"cover": "Hull", "seconds": 184, "fee": 0, "whole": 400, "fit": false, "shells": true, "crates": 6}
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": ships}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("301")
	s.refresh()

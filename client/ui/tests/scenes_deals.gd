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


static func trade_trip(root: Node) -> void:
	var s: UiTradeScreen = _open(root, UiTradeScreen.new(), UiDemo.deals())
	s.state.take({"money": 900, "places": {"oru": {"trip_min": 6.0, "fuel": 0.14}}})


static func trade_past(root: Node) -> void:
	var s: UiTradeScreen = _open(root, UiTradeScreen.new(), UiDemo.deals())
	await root.get_tree().process_frame
	await root.get_tree().process_frame
	s._detail_scroll.scroll_vertical = 9999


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


static func contract_send_share(root: Node) -> void:
	var s: UiContractScreen = _open(root, UiContractScreen.new(), UiDemo.deals())
	s.group = UiContractScreen.SEND
	s.way = UiContractScreen.BOTH
	s.costs = 40
	s.refresh()


static func contract_open_share(root: Node) -> void:
	var deals := UiDemo.deals()
	deals["contracts"]["open"][0].merge({"mine": false, "pay": 0, "share": 0.25, "least_share": 120, "costs": 40}, true)
	_open(root, UiContractScreen.new(), deals)


static func swap_table(root: Node) -> void:
	_open(root, UiSwapScreen.new(), UiDemo.deals().merged({"swap": UiDemo.swap()}))


static func ships(root: Node) -> void:
	_open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))


static func ships_own(root: Node) -> void:
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(UiYardScreen.YOURS)
	s._pick("302")
	s.refresh()


static func ships_rover(root: Node) -> void:
	_rover(root, UiYardScreen.SALE, "cob")


static func ships_rover_away(root: Node) -> void:
	_rover(root, UiYardScreen.YOURS, "402")


static func _rover(root: Node, group: String, key: String) -> void:
	var s: UiYardScreen = _open(root, UiYardScreen.new(), UiDemo.deals().merged({"ships": UiDemo.ships()}))
	s._pick_group(group)
	s._pick(key)
	s.refresh()


static func works_melt(root: Node) -> void:
	_open(root, UiWorksScreen.new(), UiDemo.deals().merged({"works": UiDemo.works()}))


static func works_inside(root: Node) -> void:
	var s: UiWorksScreen = _open(root, UiWorksScreen.new(), UiDemo.deals().merged({"works": UiDemo.works()}))
	s._pick_group(UiWorksScreen.INSIDE)

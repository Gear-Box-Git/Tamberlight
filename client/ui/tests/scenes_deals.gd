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

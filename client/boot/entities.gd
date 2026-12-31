extends Node3D
## Gives everything the server tells us about a body on screen.
## Grey boxes stand in until the ship, character and place models are joined up.

var nodes: Dictionary[int, Node3D] = {}


func _ready() -> void:
	Game.spawned.connect(_on_spawned)
	Game.despawned.connect(_remove)
	Game.disconnected.connect(func(_reason: String) -> void:
		for id: int in nodes.keys():
			_remove(id))


func _on_spawned(id: int, info: Dictionary) -> void:
	_remove(id)
	var node := _box_for(info["kind"])
	nodes[id] = node
	add_child(node)
	Game.follow(id, node)


func _remove(id: int) -> void:
	if nodes.has(id):
		nodes[id].queue_free()
		nodes.erase(id)


func _box_for(kind: Dictionary) -> Node3D:
	var root := Node3D.new()
	match kind["type"]:
		"Ship":
			_box(root, Vector3(7, 4, 24), Vector3.ZERO, Color("9a9ea0"))
			_box(root, Vector3(18, 0.4, 5), Vector3(0, 0, 4), Color("6a6a69"))
			_box(root, Vector3(2.4, 1.2, 3), Vector3(0, 2.2, -9), Color("232a2e"))
		"Person":
			_box(root, Vector3(0.5, 1.8, 0.3), Vector3(0, 0.9, 0), Color("4f7566"))
		_:
			_box(root, Vector3(20, 20, 20), Vector3.ZERO, Color("b8923a"))
	return root


func _box(parent: Node3D, size: Vector3, at: Vector3, colour: Color) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var paint := StandardMaterial3D.new()
	paint.albedo_color = colour
	paint.roughness = 0.6
	mesh.material = paint
	var box := MeshInstance3D.new()
	box.mesh = mesh
	box.position = at
	parent.add_child(box)

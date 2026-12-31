@tool
extends EditorScenePostImport
## Runs as the model of a place or a ship is imported: see import_script in its .import file. Only the editor has this class, so the
## game must never load this file.


func _post_import(scene: Node) -> Object:
	var spec: Dictionary = {"paint": {"double": true}}  # what ShipFiles does to materials
	if get_source_file().contains("_lod") and not get_source_file().contains("_lod0"):
		spec = {"*": {"double": true}}
	elif get_source_file().begins_with("res://assets/places/"):
		spec = JSON.parse_string(FileAccess.get_file_as_string("res://assets/places/materials.json"))
	for n: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		var plain := PlaceShades.make(n.mesh, spec) if n.mesh is ArrayMesh else null
		if plain:
			n.mesh.set_meta(PlaceShades.KEY, plain)
	return scene

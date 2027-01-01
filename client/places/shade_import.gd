@tool
extends EditorScenePostImport
## Joins shadows (PlaceShades), finds the lights of places (PlaceGlow), and makes a ship's materials as they will be worn. Otherwise Godot makes shaders for them
## as they are in the file, only for ShipFiles to change them a moment later, and the game stops for both.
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
		if n.mesh is ArrayMesh and get_source_file().begins_with("res://assets/places/"):
			PlaceGlow.bake(n.mesh, spec)
	if get_source_file().begins_with("res://assets/ships/"):
		for n: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
			for i in n.mesh.get_surface_count():
				_wear(n.mesh.surface_get_material(i) as BaseMaterial3D, spec.has("*"))
	return scene


## Does what ShipFiles._shared does, as far as it can be done here.
static func _wear(m: BaseMaterial3D, far: bool) -> void:
	if m == null:
		return
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if far or m.resource_name == "paint":
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if m.resource_name.begins_with("glass"):  # near by, ShipFiles gives it a shader of its own
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED

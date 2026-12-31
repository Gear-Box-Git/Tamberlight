@tool
extends EditorScenePostImport
## Finishes a person's materials as Godot imports body_*.glb: a .glb cannot say that skin lets light through,
## that hair fades out softly at its tips or that eyes are wet. Named in each file's .import.

const EYES := "res://character/eyes.gdshader"


func _post_import(scene: Node) -> Object:
	var near := not "_lod" in get_source_file()
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		for i in m.mesh.get_surface_count():
			var mat := m.mesh.surface_get_material(i) as BaseMaterial3D
			if mat:
				var made := _finish(mat, near)
				if made != mat:
					m.mesh.surface_set_material(i, made)
		if m.name.begins_with("eyes") or m.name.begins_with("brows") or m.name.begins_with("lashes"):
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return scene


func _finish(mat: BaseMaterial3D, near: bool) -> Material:
	match mat.resource_name:
		"skin_head", "skin_hands":
			mat.metallic_specular = 0.30
			mat.ao_light_affect = 0.35
			if near:
				mat.subsurf_scatter_enabled = true
				mat.subsurf_scatter_strength = 0.22
				mat.subsurf_scatter_skin_mode = true
		"hair":
			mat.vertex_color_use_as_albedo = true
			mat.metallic_specular = 0.10
			mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
			if near:
				mat.anisotropy_enabled = true
				mat.anisotropy = -0.5
				mat.backlight_enabled = true
				mat.backlight = mat.albedo_color * 0.25
				_soften(mat)
		"brows", "lashes":
			mat.vertex_color_use_as_albedo = true
			mat.metallic_specular = 0.3
			if near:
				_soften(mat)
		"wet":
			mat.vertex_color_use_as_albedo = true
			mat.render_priority = Material.RENDER_PRIORITY_MIN
		"eyes":
			var eyes := ShaderMaterial.new()
			eyes.resource_name = "eyes"
			eyes.shader = load(EYES)
			eyes.set_shader_parameter("picture", mat.albedo_texture)
			return eyes
	return mat


## Soft tips: the solid middle of each strand is drawn as cut-out, and a second pass blends its faint edges in.
## Blending all of it would draw hair on top of water, windows and visors. Tight curls (cut at half) stay cut-out.
func _soften(mat: BaseMaterial3D) -> void:
	if mat.alpha_scissor_threshold > 0.45:
		return
	mat.alpha_scissor_threshold = 0.65
	var edge := mat.duplicate() as BaseMaterial3D
	edge.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	edge.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	edge.render_priority = Material.RENDER_PRIORITY_MIN # so whatever is clear and in front still covers it
	mat.next_pass = edge

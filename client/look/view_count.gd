class_name ViewCount
extends RefCounted
## What the last frame drew. The same counts are used by the budget check, F9 and the frame rate log.


static func of(view: Viewport) -> Dictionary:
	var out := cheap(view)
	out.merge(lamps(view))
	return out


## Costs nothing to ask.
static func cheap(view: Viewport) -> Dictionary:
	var rid := view.get_viewport_rid()
	var ask := func(kind: int, what: int) -> int: return RenderingServer.viewport_get_render_info(rid, kind, what)
	var see := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE
	var shade := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW
	var draws := RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME
	var triangles := RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME
	var out := {"shadow draws": ask.call(shade, draws), "shadow triangles": ask.call(shade, triangles)}
	out["draws"] = ask.call(see, draws) + out["shadow draws"]
	out["triangles"] = ask.call(see, triangles) + out["shadow triangles"]
	out["video MB"] = RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576
	out["picture MB"] = RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576
	return out


## Lamps whose light can reach something in view, and how many of those cast shadows. Looks at every lamp, so
## not for every frame.
static func lamps(view: Viewport) -> Dictionary:
	var out := {"lamps": 0, "shadow lamps": 0}
	var cam := view.get_camera_3d()
	if cam == null:
		return out
	var planes := cam.get_frustum()
	for l: Light3D in view.find_children("*", "Light3D", true, false):
		if l is DirectionalLight3D or not l.is_visible_in_tree() or l.light_energy <= 0.0:
			continue
		var reach := reach_of(l)
		var far := l.global_position.distance_to(cam.global_position)
		if l.distance_fade_enabled and far > l.distance_fade_begin + l.distance_fade_length:
			continue
		if planes.any(func(p: Plane) -> bool: return p.distance_to(l.global_position) > reach):
			continue
		out["lamps"] += 1
		if l.shadow_enabled and not (l.distance_fade_enabled and far > l.distance_fade_shadow + l.distance_fade_length):
			out["shadow lamps"] += 1
	return out


## How far from its middle a lamp's light goes. A panel's range counts from its edges.
static func reach_of(l: Light3D) -> float:
	if l is SpotLight3D:
		return l.spot_range
	if l is AreaLight3D:
		return l.area_range + l.area_size.length() * 0.5
	return l.omni_range

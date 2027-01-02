class_name Look
extends Node
## The shared look of the game: grade, exposure, glow, corner shadows, reflections, light in the
## air and bounce light. Add one after the world scene and set `world`. See README.md.
##
## It finds places by itself. At each quality level it changes how smooth and rich the
## picture is, never how far a player can see: air is equally thick at every level.

## Layers that hold rooms. The glow of Ondra has no shadow, so it must not reach them.
const ROOMS := Place.INDOOR_LAYER | Place.SHUT_LAYER | ShipModel.INSIDE_LAYER

const ALL_LAYERS := 0xFFFFFFFF & ~ShipModel.SHADE_LAYER

## Environment values that are the same at every level.
const ALWAYS := {
	"tonemap_mode": Environment.TONE_MAPPER_AGX,
	"tonemap_agx_contrast": 1.3,
	"adjustment_enabled": true,
	"adjustment_saturation": 0.97,
	"glow_enabled": true,
	"glow_normalized": false,
	"glow_blend_mode": Environment.GLOW_BLEND_MODE_SCREEN,
	"glow_intensity": 1.5,  # times the setting "bloom", which is a half unless someone moves it. Judge it at 1920x1080: small pictures show less glow
	"glow_strength": 1.0,
	"glow_hdr_threshold": 2.2,  # over what white paint throws back in good light, so only lamps, flames and glints glow
	"glow_hdr_scale": 1.0,
	# How bright a spot may count as when it glows. The Sun in a puddle is hundreds of times brighter than a lamp and
	# once hid the end of a landing pad; engine flames hid the engine bells.
	"glow_hdr_luminance_cap": 3.0,
	"ssao_radius": 0.8,
	"ssao_intensity": 2.5,
	"ssao_power": 1.6,
	"ssao_detail": 1.0,
	"ssao_light_affect": 0.25,
	"ssao_ao_channel_affect": 0.0,
	"ssil_radius": 6.0,
	"ssil_intensity": 1.1,
	"ssr_fade_in": 0.1,
	"ssr_fade_out": 2.0,
	# Metres a thing is taken to be thick. At 0.4 the thin rim of a plate was smeared down a shiny worktop in streaks that flickered.
	"ssr_depth_tolerance": 0.01,
	"sdfgi_use_occlusion": true,
	"sdfgi_read_sky_light": false,
	"sdfgi_cascades": 4,
	"sdfgi_min_cell_size": 0.2,
	"sdfgi_bounce_feedback": 0.4,
	"sdfgi_energy": 1.0,
	"volumetric_fog_density": 0.0,
	"volumetric_fog_length": 90.0,
	"volumetric_fog_detail_spread": 1.6,
	"volumetric_fog_anisotropy": 0.35,
	"volumetric_fog_gi_inject": 0.6,
	"volumetric_fog_sky_affect": 0.0,
}

## High must hold 60 frames a second at 1920x1080 on a GTX 1070, so what costs most is for Ultra only.
## Environment values by level of "lighting" (Low, Medium, High, Ultra).
const LIGHTING := {
	"ssao_enabled": [true, true, true, true],
	"ssil_enabled": [false, false, false, true],
	"ssr_enabled": [false, false, true, true],
	"ssr_max_steps": [16, 32, 32, 128],
}
## Glow in more sizes: the wide ones are what reads as light in the air round a lamp.
const GLOW := [
	[0.0, 0.7, 0.5, 0.0, 0.0, 0.0, 0.0],
	[0.0, 0.7, 0.5, 0.25, 0.0, 0.0, 0.0],
	[0.0, 0.6, 0.5, 0.35, 0.2, 0.0, 0.0],
	[0.2, 0.6, 0.5, 0.35, 0.25, 0.12, 0.0],
]
const CORNERS := [RenderingServer.ENV_SSAO_QUALITY_VERY_LOW, RenderingServer.ENV_SSAO_QUALITY_LOW,
	RenderingServer.ENV_SSAO_QUALITY_MEDIUM, RenderingServer.ENV_SSAO_QUALITY_HIGH]

## Sun shadows by level of "shadows". Splits are shares of the distance.
const SUN_FAR := [300.0, 900.0, 1500.0, 3000.0]
## In a closed room, most of the drawing would be the Sun's shadows of things nobody can see.
const ROOM_SUN_FAR := 60.0
const SUN_SPLITS := [[0.06, 0.2, 0.45], [0.04, 0.16, 0.4], [0.03, 0.12, 0.35], [0.02, 0.08, 0.3]]

## In open space there is nothing for a shadow to fall on but the ships about, so the map covers only them, in much
## finer cells. Otherwise its steps show as teeth where the light runs out along a round hull.
const SHIP_SPLITS := [0.25, 0.5, 0.75]
const SHIP_FAR := 40.0
## Above this height, metres, a moon's ground is out of reach of any shadow.
const HIGH_UP := 20000.0

## How wide the Sun looks, in degrees. Above 0 its shadows soften with distance, which needs many more samples.
const SUN_WIDTH := [0.0, 0.0, 0.0, 0.5]

## Light in the air by level of "effects": cells across and in depth.
const AIR_CELLS := [[0, 0], [0, 0], [64, 48], [160, 128]]

## How much a metre of room air hides.
const ROOM_AIR := 0.0045
const STREET_AIR := 0.006
const AIR_COLOR := Color(0.93, 0.95, 0.98)

## Eyes open up in a place's rooms, over about a second.
const EXPOSURE := 0.6
const ROOM_EXPOSURE := 0.75
const PANE := 0.45                                # how much sunlight comes through a window
const PANE_GLINT := 0.25                         # of its glint, which on steel doors was a white sheet
const DIM_ROOM := 1.7                            # times that, in the darkest rooms. See LookRooms.dim_here
## And outdoors at night, when the Sun is this weak or weaker. Without it nobody can read a sign or see the ground.
const NIGHT_EXPOSURE := 1.3
## With the Sun low over a moon with thin air most ground is in shade, though cliffs that face it are not.
const DUSK_EXPOSURE := 0.95
const NIGHT_SUN := 0.05
const DAY_SUN := 0.45
## The shadows floodlights cast fade away by the time the Sun is this strong.
const FLOOD_SUN := 0.3

## Shaded sides are lit by the sky where there is one. Black space lights nothing, so there a faint warm fill
## stands in for Ondra and her rings. Without it half of a station is a black hole.
const AIR_AMBIENT := 1.0
const SPACE_AMBIENT := 0.3
## The same on the decks and in the yards of a station, whose lamps light each other's corners.
const MOON_YARD := 0.35                           # how much of the soft light in the yards of a moon is the work lamps' and not the sky's
const YARD_AMBIENT := 0.4
const YARD_NEAR := 12.0  ## metres from where people go: all of it up to here,
const YARD_FAR := 60.0  ## and none from here, so that ships in flight keep their dark sides.
const SPACE_FILL := Color(1.0, 0.93, 0.85)

var world: Node3D

var _env: Environment
var _sun: DirectionalLight3D
var _full_sun := 0.0  # as `World` has it
var _tinted_sun := -1.0
var _pane := 1.0
var _lens: LookLens
var _rooms: Array[LookRooms] = []
var _ships: Array[ShipModel] = []
var _belt: BeltView
var _sun_far := 0.0
var _air := false


func _ready() -> void:
	var holder: WorldEnvironment = world.get_node("Environment")
	_env = holder.environment
	_sun = world.get_node("Sun")
	var glow: DirectionalLight3D = world.get_node("OndraLight")
	glow.light_cull_mask &= ~ROOMS
	glow.light_specular = 0.0  # she fills half the sky, and reflections show her there. A point's glare burnt door sills white
	glow.light_volumetric_fog_energy = 0.0  # it has no shadow, so it would light the air indoors
	for key: String in ALWAYS:
		_env.set(key, ALWAYS[key])
	_env.ambient_light_color = SPACE_FILL
	_env.adjustment_color_correction = LookGrade.table()
	var eye := CameraAttributesPractical.new()
	eye.auto_exposure_enabled = false
	holder.camera_attributes = eye
	_lens = LookLens.new()
	add_child(_lens)
	get_tree().node_added.connect(_found)
	_search(get_tree().root)
	Quality.follow(self, apply)
	UiSettings.shared().changed.connect(func(_key: String) -> void: _comfort())
	_comfort()


func apply() -> void:
	var light := Quality.level("lighting")
	for key: String in LIGHTING:
		_env.set(key, LIGHTING[key][light])
	for i in 7:
		_env.set_glow_level(i, GLOW[light][i])
	RenderingServer.environment_set_ssao_quality(CORNERS[light], light < 3, 0.5, 2, 60.0, 400.0)
	RenderingServer.environment_set_ssil_quality(CORNERS[light] as int as RenderingServer.EnvironmentSSILQuality, true, 0.5, 4, 60.0, 400.0)
	RenderingServer.environment_set_ssr_half_size(light < 3)
	RenderingServer.environment_glow_set_use_bicubic_upscale(light >= 2)
	RenderingServer.gi_set_use_half_resolution(true)

	var shade := Quality.level("shadows")
	_sun_far = 0.0
	_sun.light_angular_distance = SUN_WIDTH[shade]
	_sun.directional_shadow_blend_splits = shade >= 2
	_sun.shadow_contact_shadows_allow = shade >= 2

	var cells: Array = AIR_CELLS[Quality.level("effects")]
	_air = cells[0] > 0
	if _air:
		RenderingServer.environment_set_volumetric_fog_volume_size(cells[0], cells[1])
		RenderingServer.environment_set_volumetric_fog_filter_active(true)
	for r in _rooms:
		r.show_air(_air)


func _comfort() -> void:
	var opts := UiSettings.shared()
	_lens.grain = opts.get_value("grain")
	_env.glow_intensity = ALWAYS.glow_intensity * opts.get_value("bloom") * (0.4 if opts.get_value("flashes") else 1.0)


func _search(node: Node) -> void:
	_found(node)
	for child in node.get_children():
		_search(child)


func _found(node: Node) -> void:
	if node is Place and not node.has_node("LookRooms"):
		_fit.call_deferred(node)
	elif node is ShipModel and node not in _ships:
		_ships.append(node)
		node.tree_exiting.connect(func() -> void: _ships.erase(node), CONNECT_ONE_SHOT)
	elif node is BeltView:
		_belt = node


func _fit(node: Place) -> void:
	if not is_instance_valid(node) or not node.is_inside_tree() or node.has_node("LookRooms"):
		return
	var r := LookRooms.new()
	r.name = "LookRooms"
	node.add_child(r)
	r.fit(node)
	r.show_air(_air)
	_rooms.append(r)
	r.tree_exiting.connect(func() -> void: _rooms.erase(r))


func _process(dt: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var thick := 0.0
	var tint := Color.BLACK
	var indoors := false
	var dim := 0.0
	var sunny := true  # the Sun can shine into the room the camera is in
	for r in _rooms:
		r.look_from(cam.global_position)
		if r.air_here > thick:
			thick = r.air_here
			tint = r.air_tint
		if r.in_room:
			indoors = true
			dim = r.dim_here
			sunny = r.place.lets_in(_sun.global_basis.z)
	_env.volumetric_fog_enabled = _air and thick > 0.0
	# Without light in the air, plain fog hides as much. It stops thickening where the cells do.
	_env.fog_enabled = not _air and thick > 0.0
	if _env.fog_enabled:
		var far: float = ALWAYS.volumetric_fog_length
		_env.fog_mode = Environment.FOG_MODE_DEPTH
		_env.fog_depth_begin = 0.0
		_env.fog_depth_end = far
		_env.fog_density = 1.0 - exp(-thick * far)
		_env.fog_light_color = tint
		_env.fog_sky_affect = 0.0
	if indoors:
		_reach_shadows(ROOM_SUN_FAR, 0.0)
	else:
		_reach_shadows(sun_reach(cam.global_position), exp(-dt * 2.0))
	# Under a place's roof the hull keeps the Sun off a ship's rooms, so they need not be drawn into its shadows.
	# Nor, from out in space, do a station's walls let it reach the things in its rooms.
	var hidden := 0
	if indoors:
		hidden = ShipModel.INSIDE_LAYER
	elif not (world.surroundings as Dictionary).has("planet"):
		hidden = Place.INDOOR_LAYER | Place.SHUT_LAYER
	_sun.shadow_caster_mask = ALL_LAYERS & ~hidden
	# Where it cannot reach, it lights nothing in the room, so there are no shadows to draw. Skins outside stay lit.
	if _sun.shadow_enabled != sunny:
		_sun.shadow_enabled = sunny
	_sun.light_cull_mask = ALL_LAYERS if sunny else Place.HULL_LAYER
	# They are looked for in the picture, and ground far off is so flat to the eye that they drew rows of dashes on it.
	_sun.shadow_contact_shadows_allow = Quality.level("shadows") >= 2 and (indoors or not world.surroundings.get("has_ground", false))
	var sky := air_share(world.surroundings)
	_tint(indoors, dt)
	var sunlight := _full_sun if _sun.visible else 0.0
	for r in _rooms:
		r.place.set_night(1.0 - smoothstep(NIGHT_SUN, FLOOD_SUN, sunlight))
	var dark: float = world.surroundings.get("darkness", 0.0)
	var open := room_eyes(dim, dark) if indoors else open_eyes(sunlight * (1.0 - smoothstep(0.05, 0.35, dark)), sky, World.sun_height(world.surroundings) if World.SHADE_LIGHT.has(world.surroundings.get("planet", 0)) else 1.0)
	_env.tonemap_exposure = lerpf(open, _env.tonemap_exposure, exp(-dt * 3.0))
	var yard := _in_yard(cam.global_position)
	_env.ambient_light_sky_contribution = sky * (1.0 - MOON_YARD * yard)
	_env.ambient_light_energy = lerpf(lerpf(SPACE_AMBIENT, YARD_AMBIENT, yard) if sky < 1.0 else 0.0, AIR_AMBIENT, sky)
	_env.sdfgi_enabled = indoors and Quality.level("lighting") == 3


## Eyes open up in a dim room, but not in a dark mine: the suit's lamp is on there, and the walls went white.
static func room_eyes(dim: float, dark: float) -> float:
	return ROOM_EXPOSURE * lerpf(1.0, DIM_ROOM, dim * (1.0 - smoothstep(0.05, 0.35, dark)))


## Windows are tinted. At full strength the Sun burnt white walls out to a blank sheet.
## `World` may set the Sun again at any time, or not for a while, so what it last set is kept.
func _tint(indoors: bool, dt: float) -> void:
	if not is_equal_approx(_sun.light_energy, _tinted_sun):
		_full_sun = _sun.light_energy
	_pane = lerpf(PANE if indoors else 1.0, _pane, exp(-dt * 3.0))
	_tinted_sun = _full_sun * _pane
	_sun.light_energy = _tinted_sun
	_sun.light_specular = lerpf(PANE_GLINT, 1.0, inverse_lerp(PANE, 1.0, _pane))


## 1 among the places where people go at a station, 0 well away from them.
func _in_yard(eye: Vector3) -> float:
	var near := INF
	for r in _rooms:
		near = minf(near, r.near_people(eye, YARD_FAR))
	return 1.0 - smoothstep(YARD_NEAR, YARD_FAR, near)


## How far from the camera the Sun's shadows are needed: over the ships about when that is all there is, else as far as
## the level says.
func sun_reach(eye: Vector3) -> float:
	var most: float = SUN_FAR[Quality.level("shadows")]
	var by_a_place := func(r: LookRooms) -> bool: return r.place.global_position.distance_to(eye) < most + 1000.0
	var rocks: bool = is_instance_valid(_belt) and _belt.surroundings.get("richness", 0.0) > 0.0
	if rocks or (world.surroundings as Dictionary).get("altitude", INF) < HIGH_UP or _rooms.any(by_a_place):
		return most
	var far := 0.0
	for ship: ShipModel in _ships:
		var edge := ship.global_position.distance_to(eye) + ship.data.length * 0.6
		if edge < most and ship.is_visible_in_tree():
			far = maxf(far, edge)
	return maxf(far, SHIP_FAR) if far > 0.0 else most


## Longer at once, or something would stand there without its shadow. Shorter bit by bit, so that nobody sees it.
func _reach_shadows(far: float, keep: float) -> void:
	_sun_far = far if far > _sun_far or _sun_far - far < 1.0 else lerpf(far, _sun_far, keep)
	_sun.directional_shadow_max_distance = _sun_far
	# Keep is 0 in a room, which has the level's own steps.
	var even := 0.0 if keep == 0.0 else 1.0 - smoothstep(100.0, 280.0, _sun_far)
	var wide: Array = SUN_SPLITS[Quality.level("shadows")]
	_sun.directional_shadow_split_1 = lerpf(wide[0], SHIP_SPLITS[0], even)
	_sun.directional_shadow_split_2 = lerpf(wide[1], SHIP_SPLITS[1], even)
	_sun.directional_shadow_split_3 = lerpf(wide[2], SHIP_SPLITS[2], even)


## 1 down in a moon's air, 0 above it, and in between on the way up, so nothing jumps.
static func air_share(s: Dictionary) -> float:
	if not s.has("planet") or s.air_top <= 0.0:
		return 0.0
	return 1.0 - smoothstep(s.air_top * 0.4, s.air_top * 0.9, s.altitude)


## Exposure outdoors. Down on a moon it rises as the Sun goes. In space it stays, so that a ship's shadow does not flash.
static func open_eyes(sunlight: float, sky: float, sun_height := 1.0) -> float:
	var dusk := lerpf(EXPOSURE, DUSK_EXPOSURE, 1.0 - smoothstep(0.05, 0.4, sun_height))
	var night := 1.0 - smoothstep(NIGHT_SUN, DAY_SUN, sunlight)
	return lerpf(EXPOSURE, maxf(dusk, lerpf(EXPOSURE, NIGHT_EXPOSURE, night)), sky)

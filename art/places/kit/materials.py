"""Every material places may use. `tex` names a texture set in textures.py, `tile` its size in metres.
Colours are paint targets from docs/STYLE_GUIDE.md. Add here rather than inventing one in a model."""


def _m(color, rough=0.6, metal=0.0, tex=None, tile=2.0, emit=0.0, **k):
    if tex == "metal_paint":  # paint and steel are smooth: at full strength the bumps read as concrete up close
        k.setdefault("bump", 0.3)
    return {"color": color, "rough": rough, "metal": metal, "tex": tex, "tile": tile, "emit": emit, **k}


MATERIALS = {
    # structure
    "wall_panel": _m("#9A9EA0", 0.55, 0.0, "metal_paint", 3.0),
    "wall_panel_dark": _m("#7C8184", 0.55, 0.0, "metal_paint", 3.0),
    "white_panel": _m("#DAD8D2", 0.5, 0.0, "metal_paint", 3.0),
    "orange_panel": _m("#B5602F", 0.55, 0.0, "metal_paint", 3.0),
    # outside skins, with seams and fasteners in the texture. See kits/hullwork.py
    "hull_white": _m("#DAD8D2", 0.55, 0.0, "hull", 8.0),
    "hull_grey": _m("#9DA2A4", 0.55, 0.0, "hull", 8.0),
    "hull_dark": _m("#55595D", 0.6, 0.0, "hull", 8.0),
    "hull_orange": _m("#B5602F", 0.55, 0.0, "hull", 8.0),
    "steel_dark": _m("#3C3F42", 0.6, 0.35, "metal_paint", 2.0),
    "steel": _m("#8B8F92", 0.42, 0.85, "metal_paint", 2.0),
    "steel_bright": _m("#C4C7C8", 0.25, 1.0, "metal_paint", 2.0),
    "rust": _m("#6E4630", 0.85, 0.3, "metal_paint", 1.5),
    "ceramic_bone": _m("#D2CCBD", 0.45, 0.0, "crazing", 2.0),
    "plate_rust": _m("#7A4A34", 0.8, 0.2, "metal_paint", 3.0),
    "yellow": _m("#B8923A", 0.5, 0.0, "metal_paint", 2.0),
    "red": _m("#9A3B2C", 0.5, 0.0, "metal_paint", 2.0),
    "teal": _m("#2F5A5C", 0.5, 0.0, "metal_paint", 2.0),
    "green": _m("#1F4A38", 0.5, 0.0, "metal_paint", 2.0),
    "sign_green": _m("#4F7566", 0.6, 0.0, "metal_paint", 2.0),
    "blue_grey": _m("#4C5A66", 0.55, 0.0, "metal_paint", 2.0),
    "black": _m("#17181A", 0.55, 0.0, "metal_paint", 2.0),
    "white": _m("#E4DDD2", 0.5, 0.0, "metal_paint", 2.0),
    "orange": _m("#C2622B", 0.5, 0.0, "metal_paint", 2.0),
    "paint_white": _m("#D8D6D0", 0.7),
    "gold_foil": _m("#B08A4A", 0.3, 1.0, "cloth", 1.0),
    "solar": _m("#141B2B", 0.25, 0.4),
    "rubber": _m("#1D1D1E", 0.85),
    "plastic_orange": _m("#C8552A", 0.45),
    "grating": _m("#55585A", 0.6, 0.6, "grating", 1.0, cut=True),
    "hangar_panel": _m("#AEB3B5", 0.6, 0.0, "metal_paint", 3.2),
    "blanket_blue": _m("#4B6076", 0.95, 0.0, "cloth", 0.6),
    "linen": _m("#C9C0AF", 0.95, 0.0, "cloth", 0.6, double=True),
    # ground and building
    "floor_polished": _m("#626261", 0.75, 0.0, "damp_concrete", 12.0, bump=0.3, spec=1.0),
    "concrete": _m("#8E8A84", 0.85, 0.0, "concrete", 4.0),
    "grown_floor": _m("#8E8A84", 0.85, 0.0, "concrete", 13.0),  # broad ground seen from ships: four metres a tile shows as a pattern
    "apron": _m("#6E6A64", 0.8, 0.0, "damp_slab", 14.0, spec=1.0),
    "pad_slab": _m("#6E6A64", 0.75, 0.0, "damp_slab", 24.0, spec=1.0),
    "apron_dry": _m("#7A756E", 0.9, 0.0, "dry_slab", 14.0),  # the same slabs where it never rains
    "pad_dry": _m("#7A756E", 0.9, 0.0, "dry_slab", 24.0),
    "snow": _m("#FFFFFF", 0.9, 0.0, "snow", 5.0),
    "blown_sand": _m("#FFFFFF", 0.95, 0.0, "blown_sand", 4.0, spec=0.2),  # drifts, painted like the open ground: see kit/drift.py
    "blown_snow": _m("#FFFFFF", 0.95, 0.0, "blown_snow", 4.0, spec=0.2),
    "blown_dust": _m("#FFFFFF", 0.95, 0.0, "blown_dust", 4.0, spec=0.2),
    # hills of no set shape: `wrap` blends the texture from three sides, so a mesh needs no uv and shows no seams
    "hill_dust": _m("#FFFFFF", 0.95, 0.0, "blown_dust", 4.0, spec=0.2, wrap=True),
    "hill_rock": _m("#FFFFFF", 0.95, 0.0, "stone", 7.0, spec=0.2, wrap=True),  # painted in beds: `beds` in burrow/common.py
    "hill_ice": _m("#FFFFFF", 0.8, 0.0, "blown_snow", 6.0, spec=0.3, wrap=True),
    "hill_stone": _m("#A39E97", 0.95, 0.0, "stone", 12.0, wrap=True),
    "loose_rock": _m("#FFFFFF", 0.95, 0.0, "rock", 3.0),  # takes the colour of the ground it lies on
    "boulder": _m("#FFFFFF", 0.95, 0.0, "stone", 3.5, wrap=True),  # loose rock of any moon: see ground_stone in kit/stone.py
    "cliff": _m("#A8714F", 0.95, 0.0, "rock", 60.0),
    "strata": _m("#CC9E75", 0.95, 0.0, "strata", 60.0),  # canyon wall
    "strata_near": _m("#C08A62", 0.95, 0.0, "strata", 18.0),  # the same beds for rock at arm's length
    "dust": _m("#A8714F", 0.95, 0.0, "concrete", 5.0),  # trodden or weathered rock seen from above
    "terrazzo": _m("#C9C3BB", 0.3, 0.0, "terrazzo", 2.0),
    "terrazzo_hall": _m("#B9B3AB", 0.36, 0.0, "terrazzo", 2.0),
    "timber": _m("#7A5C43", 0.6, 0.0, "wood", 1.5),
    "timber_dark": _m("#4A3526", 0.7, 0.0, "wood", 1.5),
    "timber_pale": _m("#A88A66", 0.6, 0.0, "wood", 1.5),
    "plaster_white": _m("#E6E4DE", 0.86),   # walls and vaults of Corrin's public rooms
    "bronze": _m("#FFFFFF", 0.42, 0.9),              # statues; the colour is in the mesh
    "sign_ink": _m("#F1EEE6", 0.4, emit=0.9),       # letters of lit signs: white, amber and green
    "sign_amber": _m("#F0B23A", 0.4, emit=0.9),
    "sign_go": _m("#6FD39A", 0.4, emit=0.9),
    "plaster": _m("#CDBfA6".upper(), 0.9, 0.0, "plaster", 4.0),
    "plaster_ochre": _m("#A67F62", 0.9, 0.0, "plaster", 4.0),
    "plaster_red": _m("#8E5E4A", 0.9, 0.0, "plaster", 4.0),
    "brick": _m("#8D6853", 0.9, 0.0, "brick", 1.6),
    "brick_dark": _m("#664A3D", 0.9, 0.0, "brick", 1.6),
    "flagstone": _m("#7F7163", 0.9, 0.0, "flagstone", 4.0),
    "flagstone_wet": _m("#857566", 0.85, 0.0, "flagstone", 4.0),
    "rock": _m("#A8714F", 0.95, 0.0, "rock", 14.0),
    "stone": _m("#8D8C88", 0.95, 0.0, "broken", 1.6),     # Hale's grey, freshly broken. Tint it for other moons
    "ore": _m("#E2E0DA", 0.8, 1.0, "ore", 1.1, metal_map=True),  # the same with veins of metal in it
    "tile_white": _m("#D6D8D4", 0.25, 0.0, "tile", 1.2),
    "tile_street": _m("#D6D8D4", 0.6, 0.0, "tile", 1.2, spec=0.3),  # the same out of doors: dust has dulled it, so lamps close by do not glare in it
    # soft
    "cloth": _m("#FFFFFF", 0.95, 0.0, "cloth", 0.6, double=True),
    "leather": _m("#6B452F", 0.5, 0.0, "hide", 0.5),
    # clothes and boots borrowed from the people (kit/borrow.py) keep the relief of their own textures; the colour is baked in
    "work_cloth": _m("#FFFFFF", 1.0, maps="work", double=True),
    "work_boot": _m("#FFFFFF", 1.0, maps="work"),
    "foliage": _m("#4A6138", 0.8, double=True),
    "clay": _m("#9A7F66", 0.9, 0.0, "concrete", 1.0),
    "skin_fruit": _m("#FFFFFF", 0.5),
    "satin": _m("#D3CCC0", 0.42),   # sprayed fronts: cupboards, doors, wall linings of a home
    # for things held in the hand or looked at up close: no texture, coloured with `color=` on each shape
    "enamel": _m("#FFFFFF", 0.28),
    "plastic": _m("#FFFFFF", 0.5),
    "mirror": _m("#FFFFFF", 0.05),
    "steel_clean": _m("#C9CCCE", 0.3, 1.0),
    "steel_satin": _m("#A3A7A9", 0.45, 0.9),
    "paper": _m("#FFFFFF", 0.92),
    "leaf": _m("#5B7F45", 0.5, double=True),
    "glass_hall": _m("#1A2223", 0.06, 0.0, alpha=0.07, spec=0.35),  # in bright white rooms, where pale glass turns to milk
    "bark": _m("#5B4A3B", 0.9, 0.0, "wood", 1.5, bump=1.0),
    "glass_clear": _m("#DCE8E5", 0.05, 0.0, alpha=0.2),
    # screens: a dim page, and what is written on it. See kit/screens.py
    "screen_page": _m("#0C2226", 0.2, emit=0.7),
    "screen_ink": _m("#A6E9DC", 0.4, emit=1.1),
    "screen_mark": _m("#FFB45A", 0.4, emit=1.2),
    # glass and light
    "stain": _m("#14110D", 0.45, 0.0, alpha=0.16),        # oil and rubber on a floor; lay several thin coats
    "paint_gone": _m("#77787A", 0.8, 0.0),
    "glass": _m("#20282B", 0.06, 0.0, alpha=0.25),
    "glass_dark": _m("#0C1012", 0.08, 0.3),
    "screen": _m("#111C1E", 0.2, emit=0.0),
    "screen_lit": _m("#D5E9EA", 0.3, emit=1.6),
    "lamp_cool": _m("#F2F5FF", 0.5, emit=7.0),
    "lamp_warm": _m("#FFC98A", 0.5, emit=6.0),
    "window_warm": _m("#FFCE93", 0.4, emit=1.4),
    "window_room": _m("#FFFFFF", 0.12, emit=0.75, glow="rooms", mean="#836E54"),  # kits/canyon.py cuts one of the four rooms out of the picture
    "window_dark": _m("#FFFFFF", 1.0, 0.0, "window", 1.0, spec=0.6),  # a window by day, one of four in the picture; the vertex colour paints its frame
    "window_dusk": _m("#FFCE93", 0.4, emit=0.1),  # give it a dark vertex colour: a dark pane by day, a lit one by night
    "pane_amber": _m("#C9792E", 0.4, emit=0.8),
    "glow_dull": _m("#B02A16", 0.7, emit=0.9),   # radiator walls
    "glow_hot": _m("#FF6A1E", 0.6, emit=3.0),    # furnace mouths
    "lamp_red": _m("#FF4A32", 0.5, emit=5.0),
    "lamp_green": _m("#6BE08E", 0.5, emit=4.0),
    "lamp_amber": _m("#FFA640", 0.5, emit=5.0),
    # Lantern Gardens: leaves, petals and grass, coloured on each shape. "leaf" is green already and can't be tinted paler
    "lantern_leaf": _m("#FFFFFF", 0.55, double=True),
    "lantern_leaf_cut": _m("#FFFFFF", 1.0, 0.0, "leaves", 1.0, cut=True, open=True),  # outlines and veins from a sheet of four leaves
}


def linear(h):
    h = h.lstrip("#")
    return [round((int(h[i:i + 2], 16) / 255) ** 2.2, 4) for i in (0, 2, 4)]


def spec(name):
    """What a material is like. Printed paper is "print_<set>" and "print_shadow"; the game makes those (PrintPaper)."""
    if name == "print_shadow":
        return _m("#000000", 1.0, alpha=0.4)
    if name.startswith("print_"):
        return _m("#DAD4C5", 0.9)
    return MATERIALS[name]


def fallback(name):
    m = spec(name)
    d = {"name": name, "pbrMetallicRoughness": {
        "baseColorFactor": linear(m["color"]) + [m.get("alpha", 1.0)],
        "metallicFactor": m["metal"], "roughnessFactor": m["rough"]}}
    if m["emit"]:
        d["emissiveFactor"] = linear(m["color"])
    if "alpha" in m:
        d["alphaMode"] = "BLEND"
    if m.get("double"):
        d["doubleSided"] = True
    return d

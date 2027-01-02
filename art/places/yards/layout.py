"""Where everything in Corrin Yards stands. Each part has its own module here with an `add(p)`; sites/corrin_yards.py calls them all.

The site's own axes, in metres: -Z is north, with Ondra over it, +X is east, and streets and floors outdoors are at y = 0.
The land is level 0.2 m below that and is the game's own ground, so nothing here draws bare earth.

    north   the yard: three slips under cranes, the furnace, the breakers
            Scale Street, from west to east: bunkhouses, committee room, yard gate, Harrow office, repair shop
            and across it: clinic, gunsmith and outfitter, ship hall, market and canteen
    south   three open pads, then four medium hangars, then six small ones
    west    the long berth, where the Slow Lorry and other big freighters load

A plot is (x0, x1, z0, z1). Everything of a part stays inside its plot, but for signs, steps and awnings of up to 1.5 m over the street.
"""
F = 0.3                                   # floors indoors: one step up from the street
STREET = (-116.0, 116.0, -8.0, 8.0)       # Scale Street, paved
SQUARE = (-20.0, 20.0, -8.0, 8.0)         # its middle, between the yard gate and the ship hall
YARD_ROAD = (-9.0, 9.0, -44.0, -8.0)      # from the square through the gate to the slips, with the weigh gate on it

# north side of the street: fronts on z = -8, facing +Z
HOMES = (-112.0, -60.0, -40.0, -8.0)
COMMITTEE = (-54.0, -22.0, -36.0, -8.0)
GATE = (-16.0, 16.0, -36.0, -8.0)
OFFICE = (22.0, 54.0, -36.0, -8.0)
REPAIR = (60.0, 112.0, -40.0, -8.0)
# south side: fronts on z = 8, facing -Z
CLINIC = (-112.0, -72.0, 8.0, 36.0)
SHOPS = (-66.0, -30.0, 8.0, 36.0)
HALL = (-24.0, 24.0, 8.0, 42.0)
MARKET = (30.0, 84.0, 8.0, 36.0)

YARD = (-116.0, 116.0, -172.0, -44.0)     # the slips
SLIP_WEST = (-108.0, -50.0, -160.0, -50.0)
SLIP_BIG = (-38.0, 38.0, -168.0, -50.0)   # under the great gantry crane
SLIP_EAST = (50.0, 112.0, -160.0, -50.0)  # where old ships are broken up

PORT_ROAD = (-116.0, 116.0, 42.0, 50.0)
# number: (middle x, middle z, wide, long)
PADS = {1: (-60.0, 73.0, 48.0, 44.0), 2: (0.0, 73.0, 48.0, 44.0), 3: (60.0, 73.0, 48.0, 44.0), 4: (-172.0, 0.0, 70.0, 220.0)}
# closed hangars with a sliding roof, by number: (kind, x, z). Ships come straight down, so nothing may hang over one.
BAYS = {5 + i: ("pitmedium", -87.0 + 58.0 * i, 146.0) for i in range(4)} | {9 + i: ("pitsmall", -87.5 + 35.0 * i, 212.0) for i in range(6)}

WARM, COOL, SODIUM = "#FFC98A", "#E8EEFF", "#FFB070"   # lamps indoors, on masts, over the street

"""Every size the Slow Lorry's outside and inside must agree on. Build axes, metres, origin at the empty centre of mass."""
from drudge import harrow as H

LENGTH, GROUND, O = 205.0, -25.0, 102.5                          # O: s = y + O
BELLY = -21.0
S = lambda y: y+O
MID = H.section(10, 13, 13, BELLY, -17.5, -12.1, -12.0)
FULL = H.section(10, 13, 10, BELLY, -17.5, 1.0, 5.0)

BOW = H.Frame([(S(64), FULL), (S(90), FULL), (S(96), H.section(9.6, 12.2, 9, -19.6, -16.5, -.5, 3.2)),
               (S(102.5), H.section(7.5, 9, 6.5, -13, -10.5, -5, -2))], O)
STERN = H.Frame([(S(-92), H.section(9, 12, 9, -19, -16, 1.5, 5.5)), (S(-86), H.section(10, 13, 10, BELLY, -17.5, 2.5, 6.5)),
                 (S(-63), H.section(10, 13, 10, BELLY, -17.5, 2.5, 6.5))], O)
TRAY = H.Frame([(S(-63), MID), (S(64), MID)], O)

BAYS, PITCH, BAY0 = 10, 12.4, -62.0                              # container bays between the two blocks
BOX = (3.02, 12.0, 3.0)                                          # one container
RUN = dict(x0=13.0, x1=27.0, y0=-80.0, y1=80.0, z0=-12.6, z1=-6.0)
LIFT_X, LIFT_Y, LIFT_R = 16.6, (-73.8, -36.9, 36.9, 73.8), 2.8
FOOT_X, FOOT_Y = 19.3, (-61.5, 0.0, 61.5)

# decks of the command block: floor heights, 4 m apart
DECKS = [-16.5, -12.5, -8.5, -4.5, -.5, 3.5, 7.5]
HEAD = 2.6
HOLD_Z = -20.5
RAMP = dict(y=82.0, long=8.0, half=1.4, turn=30.6)               # belly ramp: hinge line, length, half width
STAIR = dict(x0=1.6, x1=4.3, y0=70.0, y1=75.2, land=1.3)
BRIDGE = dict(x=6.0, y0=75.3, y1=91.5, sill=.35, top=2.45)
# real windows: (side, middle y, middle height); each .95 wide and .8 high
WINDOWS = [(1, y, z+1.05) for z, ys in ((-4.5, (76.4, 79.6, 81.4)), (-.5, (76.4, 79.6, 81.4))) for y in ys]
WW, WH, WALL_X = .95, .8, 11.9                                   # and where the rooms behind them end
CORRIDOR = 1.5                                                   # half width
HALL = ((-9.0, -88.0, -16.5), (9.0, -64.1, -10.6))

"""Tern: every size that the outside, the rooms and the cockpit must agree on.

s is metres from the nozzle mouths (0) to the nose tip (40). Build y = s - 17.
"""
from shipkit import Hull

LENGTH, ORIGIN, GROUND = 40.0, 17.0, -4.0
def Y(s): return s-ORIGIN

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([
    (1.3, 2.45, -2.25, 2.60, 0.0, 2.6, 4), (5, 2.70, -2.55, 2.92, 0, 2.6, 5.5), (9, 2.75, -2.60, 3.00, 0, 2.6, 6),
    (24, 2.75, -2.60, 3.00, 0, 2.6, 6), (28, 2.75, -2.60, 3.08, 0, 2.6, 6), (31.6, 2.72, -2.60, 3.35, 0, 2.6, 5.5),
    (34, 2.55, -2.55, 2.30, -.1, 2.6, 5), (36.3, 2.12, -2.42, 1.70, -.3, 2.3, 3.4), (38, 1.72, -2.12, 1.10, -.45, 2.1, 2.5),
    (40, 1.35, -1.80, .55, -.6, 2.0, 2.1)], ORIGIN, round_nose=2.6)
def Q(s, z, port=False): return HULL.q_at(s, z, port)

# ---- decks (heights of the walking surface and ceiling)
LOW, LOW_TOP = -2.05, 0.10
UP, UP_TOP = 0.25, 2.55
CAB, CAB_TOP = 1.15, 3.38

# ---- rooms: name, label, s0, s1. Walls between them are 0.1 m, centred on these lines
UPPER = [("suits", "Suit room", 11.1, 13.1), ("sickbay", "Sick bay", 13.1, 16.2), ("washroom", "Washroom", 16.2, 18.2),
         ("galley", "Galley", 18.2, 21.2), ("bunks", "Bunks", 21.2, 24.4), ("lobby", "Lobby", 24.4, 31.35)]
LOWER = [("engineer", "Engineer's bay", 11.1, 14.7), ("hold", "Cargo hold", 14.7, 27.5),
         ("dockside", "Docking lobby", 27.5, 31.0), ("airlock", "Airlock", 31.0, 33.4)]
DOOR_W, DOOR_H = 0.9, 2.0
UPPER_DOOR_X = -1.15                     # the passage runs down the port side of the upper deck

# stair between decks: port side, bottom at the front, climbing aft
STAIR = dict(s_foot=30.1, s_top=27.8, x0=-2.25, x1=-1.25)
STAIR_HOLE = (27.8, 30.35, -2.45, -1.2)  # s0, s1, x0, x1 cut in the upper floor (and lower ceiling)
# steps from the lobby up to the cockpit door: middle of the ship
CAB_STEPS = dict(s0=30.1, s1=31.2, n=4, w=1.1)
CAB_DOOR_S = 31.35

# ---- holes in the skin: s0, s1, q0, q1
SIDE_DOOR = (31.7, 32.7, Q(32.2, LOW), Q(32.2, -.05))                              # starboard, into the airlock
CARGO_DOOR = (24.9, 27.1, Q(26, .10, True), Q(26, LOW, True))                      # port, front of the hold
def _win(s): return (s-.28, s+.28, Q(s, 1.32), Q(s, 1.90))
WINDOWS_S = [13.9, 15.3, 17.2, 19.0, 20.4, 21.9, 23.3] + [26.6, 28.1]
WINDOWS = [_win(s) for s in WINDOWS_S]                                             # starboard
WINDOWS_PORT = [(a, b, 1-d, 1-c) for a, b, c, d in WINDOWS]
CAB_HOLE = (31.6, 36.3, Q(33.8, 1.25), Q(33.8, 1.25, True))                        # under the cab
NOSE_S = 36.9                                                                      # nose hinges open from here forward

# ---- cab: plan outline at the sill and at the roof, starboard half from the back forward, (s, x)
SILL_Z, ROOF_Z = 1.95, 3.42
CAB_SILL = [(31.6, 2.46), (33.2, 2.42), (34.7, 2.22), (35.8, 1.55), (36.35, .60)]
CAB_ROOF = [(31.6, 2.02), (33.0, 2.00), (34.2, 1.82), (35.0, 1.28), (35.42, .50)]

# ---- people: pilots. Hip point and eye
PILOT_X, PILOT_S = -.78, 34.35
EYE_Z = CAB+1.25

# ---- wings, engines, legs
WING_LE = [(31.5, 2.55), (29, 3.15), (26.5, 3.75), (24, 4.25), (20, 4.9), (16, 5.7), (12.5, 7.1), (9.5, 9.0), (7, 10.6), (5, 11.35), (3.4, 11.5)]
WING_TE = 2.1
MAIN_ENGINES = [(-1.02, 1.12), (1.02, 1.12), (-1.02, -1.0), (1.02, -1.0)]          # x, z, mouths at s = 0
LIFT_ENGINES = [("fl", -3.62, 24.0), ("fr", 3.62, 24.0), ("al", -3.62, 10.0), ("ar", 3.62, 10.0)]
MAIN_GEAR = (3.75, 8.0)                                                            # x, s
NOSE_GEAR_S = 34.4
POD = dict(x=3.6, z=-.82, r=1.25, s0=1.0, s1=11.2)

OFFWHITE, DGREEN, TILEGREY, OLIVE, PATCHGREY = "#E4DDD2", "#1F4A38", "#6B655E", "#8A8A4E", "#7B7770"

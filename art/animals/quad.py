"""Four-legged movement shared by the dune grazer and the pack hunter."""
import math
from kit import *


def muscle(c, bone, a, b, at, length, thick, k):
    """A swelling along the bone from a to b, its middle at the given share of the way."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    f = frame(b - a, (1, 0, 0))
    c.blob(bone, a + (b - a) * at, (length, thick[0], thick[1]), k, f)


def stand(c, p, drop=0.0, targets=None, pads=None, cannons=None):
    """Plant all four feet at home (or at given offsets)."""
    worst = 0
    for n, L in c.legs.items():
        home = L["contact"] + (targets or {}).get(n, v3(0, 0, 0))
        worst = max(worst, p.plant(n, home, (pads or {}).get(n, 0), 0, (cannons or {}).get(n, 0)))
    return worst


def gait(c, p, u, T, duty, phases, lift, v=0.0, w=0.0, side=0.0, heel=0.6, fold=0.7, width=1.0, lead=None, hind=(0.35, 1.7)):
    """Drive every leg around its ground path. The toe is the planted point. hind: lift and hock fold of the back legs, as shares of lift and fold."""
    worst = 0
    for n, L in c.legs.items():
        home = L["contact"] * v3(width, 1, 1) + v3(0, 0, (lead or {}).get(n[0], 0))
        P, planted, q = foot_path(u - phases[n], home, T, duty, lift * (hind[0] if n[0] == "H" else 1.0), v, w, side)
        length = np.linalg.norm(c.head(L["bones"][0]) - L["contact"])
        cannon = 0.75 * math.atan2(home[2] - P[2], length)
        if planted:
            pad = -heel * ease((q - 0.62) / 0.38)
        else:
            pad = -heel * (1 - ease(q / 0.85)) - 0.5 * fold * math.sin(math.pi * min(q / 0.8, 1)) ** 2 + 0.18 * math.sin(math.pi * q) * q
            cannon -= fold * (hind[1] if n[0] == "H" else 1.0) * math.sin(math.pi * q) ** 1.6 * (1 - 0.6 * q)
        yaw = 0.0
        if w:
            tau = (q - 0.5) * duty * T if planted else (0.5 - ease(q)) * duty * T
            yaw = -w * tau
        worst = max(worst, p.plant(n, P, pad, yaw, cannon))
    return worst


def contacts(c, phases, duty):
    """For the checker: which joint point is planted, and when."""
    return {n: dict(joint=L["bones"][-1], point=np.round(L["contact"] - c.head(L["bones"][-1]), 4).tolist(),
                    down=round(phases[n] % 1, 4), up=round((phases[n] + duty) % 1, 4)) for n, L in c.legs.items()}


def planted(c, spans=None):
    """Feet that must not move in an action clip. spans: leg -> list of (from, to)."""
    return {n: dict(joint=L["bones"][-1], point=np.round(L["contact"] - c.head(L["bones"][-1]), 4).tolist(),
                    spans=(spans or {}).get(n, [[0, 1]])) for n, L in c.legs.items()}


def tail_sway(p, names, u, amp, waves=1, lag=0.09, droop=0.0, lift=0.0):
    for i, b in enumerate(names):
        p.turn(b, x=droop + lift * wave(2 * waves * u, -lag * i), y=amp * wave(waves * u, -lag * i))


WALK = dict(HL=0.0, FL=0.25, HR=0.5, FR=0.75)          # lateral sequence
TROT = dict(HL=0.0, FR=0.02, HR=0.5, FL=0.52)
GALLOP = dict(HL=0.0, HR=0.12, FL=0.42, FR=0.55)

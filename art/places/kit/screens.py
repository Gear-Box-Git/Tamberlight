"""Readable screens, drawn as flat lettering and bars so that they stay sharp up close.

    page(m, "ship", (0.64, 0.42), at, rot)      `at` is the middle of the glass, which faces +Z before `rot`
"""
import numpy as np

from .mesh import I3

# title, then rows: (label, value) text, (label, 0..1) bar, "text" alone. A leading "!" marks a row in amber.
PAGES = {
    "ship": ("SHIP  TERN 117", [("HULL", 0.96), ("FUEL", 0.72), ("AIR", 0.88), ("CARGO", "0 / 12"), ("CREW DOOR", "OPEN"), ("!GEAR PINS", "FITTED")]),
    "door": ("MAIN DOOR", [("LEAVES", "1-5"), ("AIR CURTAIN", "ON"), ("BAY", "HELD 1.0"), ("!SWEEP", "KEEP CLEAR")]),
    "jobs": ("JOB BOARD", [("MEDICINE", "VANTRY"), ("TEA, 4 CRATES", "CORRIN"), ("AIR FILTERS", "VANTRY"), ("SPARES", "HARROW"), ("!NEW TODAY", "4")]),
    "harrow": ("HARROW TODAY", [("WELDERS", "6"), ("CUTTERS", "4"), ("DRILLERS", "9"), ("HAULERS", "3"), ("COOK", "STILL 1"), ("!REPORT AT", "0600")]),
    "lift": ("FREIGHT LIFT", [("SERVES", "BAY, GALLERY"), ("LOAD LIMIT", "6 T"), ("STATE", "READY"), ("COLLECT", "FLOOR MARK"), ("!DROP OFF", "ON DECK")]),
    "base": ("THIS BASE", [("PLOT", "CLAIMED"), ("POWER", 0.74), ("WATER", 0.58), ("AIR", 0.93), ("!PLANS", "TOUCH")]),
    # what the standing screens around the outposts are for, one page for each job they do
    "weather": ("WEATHER", [("WIND", "31 KM/H, W"), ("GUSTS", 0.46), ("DUST", 0.28), ("PRESSURE", "FALLING"), ("!NEXT STORM", "9 H")]),
    "scale": ("SCALE", [("GROSS", "0 KG"), ("TARE", "0 KG"), ("UNITS", "KG"), ("LAST LOAD", "1 180 KG"), ("!PLATE", "CLEAR")]),
    "station_power": ("STATION POWER", [("REACTOR", 0.68), ("BATTERIES", 0.91), ("LIFE SUPPORT", "ON"), ("WORKSHOPS", "ON"), ("!SPARE RING", "OFF")]),
    "drill": ("DRILL FACE", [("FEED", 0.55), ("BIT WEAR", 0.34), ("WATER", "ON"), ("DUST FANS", "ON"), ("!FACE", "KEEP BACK")]),
    "belts": ("BELTS", [("BELT 1", "RUNNING"), ("BELT 2", "RUNNING"), ("LOAD", 0.62), ("HOPPER", 0.44), ("!STOP CORD", "SET")]),
    "radio": ("DISTRESS RADIO", [("CHANNEL", "16"), ("SIGNAL", 0.72), ("OPEN CALLS", "0"), ("LAST HEARD", "0412"), ("!LISTENING", "ALWAYS")]),
    "records": ("RECORDS", [("TODAY", "212"), ("THIS WEEK", "1 604"), ("STORE", 0.57), ("UNREAD", "3"), ("!SEALED", "1")]),
    "dish": ("DISH CONTROL", [("BEARING", "214"), ("TILT", "38"), ("SIGNAL", 0.83), ("WIND LOCK", "OFF"), ("!DRIVE", "READY")]),
    "feed": ("VINE FEED", [("WATER", 0.77), ("FEED MIX", 0.52), ("BED WARMTH", "24 C"), ("NEXT ROUND", "1400"), ("!PICK TODAY", "ROW 3")]),
    "farm_work": ("FARM WORK", [("PICKING", "4 BEDS"), ("PRUNING", "ROW 6"), ("WATER LINES", "2"), ("CRATES OUT", "12"), ("!PAID", "DAILY")]),
    "watch_log": ("WATCH LOG", ["0200 ALL QUIET", "0315 ONE SHIP, PASSED", "0440 GATE LAMP CHANGED", "!0600 RELIEF", "0610 TEA"]),
    "storage": ("STORAGE", [("YOUR LOCKERS", "TOUCH"), ("FREE SHELVES", "14"), ("COLD ROOM", "4 C"), ("CRATE LIFT", "READY"), ("!DOORS SHUT", "2300")]),
    "port": ("PORT OFFICE", [("PADS", "TOUCH"), ("WIND", "18 KM/H"), ("FUEL TRUCK", "ON CALL"), ("CUSTOMS", "OPEN"), ("!PAD LAMPS", "ON")]),
    "lift_small": ("LIFT", ["READY"]),
    "power": ("PANEL 7", [("MAIN", "ON"), ("LOAD", 0.42)]),
    "engine": ("ENGINE 3  STAND", [("PUMP", 0.81), ("SEALS", 0.64), ("!NOZZLE", 0.38), ("HOURS", "2 114"), ("DUE", "RING CHECK")]),
    "parts": ("STORES", [("O-RING 40", "18"), ("FILTER B", "6"), ("!FUSE 15A", "2"), ("HOSE 12MM", "31 M"), ("TILE, BLACK", "44")]),
    "notes": ("WORK LOG", ["0610 GEAR GREASED", "0725 FUSE 12 CHANGED", "0840 TILES 3 AND 9", "!1000 ASK FOR SEALS", "1115 TEA"]),
}


def page(m, name, size, at=(0, 0, 0), rot=I3):
    if name == "off":  # a screen with nothing to say is dark glass
        m.box("glass_dark", (*size, 0.002), np.asarray(at, float) - np.asarray(rot, float) @ (0, 0, 0.0005), rot, bevel=0)
        return
    title, rows = PAGES[name]
    w, h = size
    at, rot = np.asarray(at, float), np.asarray(rot, float)
    put = lambda x, y, z: at + rot @ np.array([x, y, z])
    bar = lambda mat, x0, x1, y0, y1, z=0.0012: m.box(mat, (x1 - x0, y1 - y0, 0.0004), put((x0 + x1) / 2, (y0 + y1) / 2, z), rot, bevel=0, skip="-x+x-y+y-z")
    m.box("screen_page", (w, h, 0.002), put(0, 0, -0.0005), rot, bevel=0)
    e = 0.05 * min(w, h) + 0.02 * w
    x0, x1, top = -w / 2 + e, w / 2 - e, h / 2 - e
    step = (h - 2 * e) / (len(rows) + 1.25)
    m.text("screen_ink", title, step * 0.62, put(x0, top - step * 0.7, 0.001), rot, 0.0004, align="l")
    bar("screen_ink", x0, x1, top - step * 0.98, top - step * 0.93)
    for i, row in enumerate(rows):
        y = top - step * (2.0 + i)
        label, value = (row, None) if isinstance(row, str) else row
        mat = "screen_mark" if label.startswith("!") else "screen_ink"
        m.text(mat, label.lstrip("!"), step * 0.46, put(x0, y, 0.001), rot, 0.0004, align="l")
        if isinstance(value, str):
            m.text(mat, value, step * 0.46, put(x1, y, 0.001), rot, 0.0004, align="r")
        elif value is not None:
            a = 0.08 * w
            bar(mat, a, x1, y, y + step * 0.06)
            bar(mat, a, a + (x1 - a) * value, y + step * 0.1, y + step * 0.42)

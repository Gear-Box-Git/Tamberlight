"""Paints the outside of a ship: colours, panel seams, rivets, lettering and wear.

One Atlas per ship. Each painted part takes a Region and draws on it in its own units
(normally metres; a hull uses s along and q around). b runs up the picture.
"""
import os
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = os.path.join(os.path.dirname(__file__), "..", "fonts")


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return np.array([int(c[i:i+2], 16) / 255 for i in (0, 2, 4)], np.float32)
    return np.asarray(c, np.float32)


def periodic_noise(n, m, scale, rng, power=1.6):
    """Cloudy noise that tiles, mean 0, about -1..1. scale is the largest blob in pixels."""
    f = np.fft.rfft2(rng.standard_normal((n, m)).astype(np.float32))
    fy, fx = np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(m)[None]
    k = np.sqrt(fx*fx + fy*fy)
    f *= 1 / np.maximum(k, 1/scale) ** power
    f[0, 0] = 0
    a = np.fft.irfft2(f, (n, m)).astype(np.float32)
    return a / (np.abs(a).max() + 1e-9)


class Atlas:
    def __init__(self, w=4096, h=4096, base="#E4DDD2", rough=0.55, seed=1, scale=None):
        """scale below 1 paints a smaller picture for quick tests; layout is unchanged."""
        scale = scale or (0.25 if os.environ.get("SHIPKIT_QUICK") else 1.0)
        self.k, self.base = scale, base
        self.w, self.h = int(w*scale), int(h*scale)
        self.full = (w, h)
        self.rng = np.random.default_rng(seed)
        self.col = np.empty((self.h, self.w, 3), np.float32)
        self.col[:] = rgb(base)
        self.rough = np.full((self.h, self.w), rough, np.float32)
        self.metal = np.zeros((self.h, self.w), np.float32)
        self.height = np.zeros((self.h, self.w), np.float32)   # millimetres
        self.heat = np.zeros((self.h, self.w), np.float32)     # 1 glows fully on a hot entry, 0 not at all
        self.px_per_m = 100.0
        self._files = None
        self._row = [0, 0, 0]                                  # simple shelf packer: x, y, height

    def region(self, px_w, px_h, a=(0, 1), b=(0, 1), pad=6):
        """Take a rectangle of the picture. a and b are the ranges it covers in your units."""
        x, y, rh = self._row
        if x + px_w + pad > self.full[0]:
            x, y, rh = 0, y + rh + pad, 0
        if y + px_h > self.full[1] or px_w > self.full[0]:
            raise ValueError(f"atlas full: wanted {px_w}x{px_h} at {x},{y}")
        self._row = [x + px_w + pad, y, max(rh, px_h)]
        return Region(self, x, y, px_w, px_h, a, b)

    def files(self, name):
        """Paint once per run, however many detail levels use it."""
        if not self._files:
            self._files = self.finish(os.path.join(tempfile.gettempdir(), f"shipkit_{name}_{os.getpid()}"), "paint")
        return self._files

    def finish(self, folder, name, grain=0.012, quality=90):
        """Write colour, roughness/metal and normal pictures. Returns their paths."""
        rng = self.rng
        n = 1024
        def tiled(a):
            return np.tile(a, (self.h//n+1, self.w//n+1))[:self.h, :self.w]
        cloud = tiled(periodic_noise(n, n, 300, rng))
        fineg = tiled(periodic_noise(n, n, 6, rng, 0.6))
        col = self.col * (1 + 0.05*cloud + grain*4*fineg)[..., None]
        rough = np.clip(self.rough + 0.07*cloud + 0.05*fineg, 0.05, 1)
        mm = self.height
        px = 1000 / (self.px_per_m * self.k)                    # mm per pixel
        gy, gx = np.gradient(mm)
        nx, ny = -gx/px, gy/px
        ln = np.sqrt(nx*nx + ny*ny + 1)
        nrm = np.stack([nx/ln, ny/ln, 1/ln], -1)*0.5 + 0.5
        orm = np.stack([np.ones_like(rough), rough, self.metal], -1)
        os.makedirs(folder, exist_ok=True)
        out = {}
        for key, arr in (("col", col), ("orm", orm), ("nrm", nrm)):
            im = Image.fromarray((np.clip(arr, 0, 1)*255+0.5).astype(np.uint8))
            if key == "orm":
                im = im.resize((self.w//2, self.h//2), Image.LANCZOS)
            p = os.path.join(folder, f"{name}_{key}.jpg")
            im.save(p, quality=quality, subsampling=0 if key == "nrm" else 2)
            out[key] = p
        if self.heat.max() > 0:
            im = Image.fromarray((np.clip(self.heat*(1+.25*fineg), 0, 1)*255+0.5).astype(np.uint8)).convert("RGB")
            out["heat"] = os.path.join(folder, f"{name}_heat.jpg")
            im.resize((self.w//4, self.h//4), Image.LANCZOS).save(out["heat"], quality=85)
        return out


class Region:
    def __init__(self, atlas, x, y, w, h, a, b):
        self.at, self.x, self.y, self.w, self.h, self.a, self.b = atlas, x, y, w, h, a, b

    # -- coordinates --
    def px(self, a, b):
        k = self.at.k
        return ((self.x + (a-self.a[0])/(self.a[1]-self.a[0])*self.w)*k,
                (self.y + self.h - (b-self.b[0])/(self.b[1]-self.b[0])*self.h)*k)

    def uv(self, a, b):
        """Texture coordinate for a point, for Mesh uvs. Kept half a pixel inside the region."""
        x = self.x + np.clip((a-self.a[0])/(self.a[1]-self.a[0])*self.w, .5, self.w-.5)
        y = self.y + self.h - np.clip((b-self.b[0])/(self.b[1]-self.b[0])*self.h, .5, self.h-.5)
        return (float(x)/self.at.full[0], 1 - float(y)/self.at.full[1])

    def _clip(self):
        k = self.at.k
        return int(self.x*k), int(self.y*k), int((self.x+self.w)*k), int((self.y+self.h)*k)

    def _apply(self, draw, box, color, rough, metal, height, alpha, add, heat=None):
        """draw(ImageDraw, map) paints white on a 2x mask covering box in pixels."""
        cx0, cy0, cx1, cy1 = self._clip()
        x0, y0 = max(cx0, int(np.floor(box[0]))-2), max(cy0, int(np.floor(box[1]))-2)
        x1, y1 = min(cx1, int(np.ceil(box[2]))+2), min(cy1, int(np.ceil(box[3]))+2)
        if x1 <= x0 or y1 <= y0:
            return
        im = Image.new("L", ((x1-x0)*2, (y1-y0)*2))
        draw(ImageDraw.Draw(im), lambda p: ((p[0]-x0)*2, (p[1]-y0)*2), im)
        m = np.asarray(im.resize((x1-x0, y1-y0), Image.BOX), np.float32)/255*alpha
        s = (slice(y0, y1), slice(x0, x1))
        A = self.at
        if color is not None:
            A.col[s] += (rgb(color) - A.col[s]) * m[..., None]
        if rough is not None:
            A.rough[s] += (rough - A.rough[s]) * m
        if metal is not None:
            A.metal[s] += (metal - A.metal[s]) * m
        if height is not None:
            A.height[s] += height*m if add else (height - A.height[s])*m
        if heat is not None:
            A.heat[s] += (heat - A.heat[s]) * m

    # -- drawing, all in the region's own units --
    def poly(self, pts, color=None, rough=None, metal=None, height=None, alpha=1.0, add=False, heat=None):
        """heat: how much this area glows on a hot entry, 0 to 1. Set it on painted heat tiles."""
        p = [self.px(*q) for q in pts]
        xs, ys = zip(*p)
        self._apply(lambda d, f, _: d.polygon([f(q) for q in p], fill=255),
                    (min(xs), min(ys), max(xs), max(ys)), color, rough, metal, height, alpha, add, heat)

    def rect(self, a0, b0, a1, b1, color=None, **k):
        self.poly([(a0, b0), (a1, b0), (a1, b1), (a0, b1)], color, **k)

    def fill(self, color=None, **k):
        self.rect(self.a[0], self.b[0], self.a[1], self.b[1], color, **k)

    def line(self, pts, width_px=1.5, color=None, rough=None, metal=None, height=None, alpha=1.0, add=False):
        p = [self.px(*q) for q in pts]
        xs, ys = zip(*p)
        w = max(1, width_px*self.at.k*2)
        self._apply(lambda d, f, _: d.line([f(q) for q in p], fill=255, width=int(round(w)), joint="curve"),
                    (min(xs)-w, min(ys)-w, max(xs)+w, max(ys)+w), color, rough, metal, height, alpha, add)

    def seam(self, pts, width_px=1.4, dark=0.75, depth=4):
        """A gap between two panels, with grime in it."""
        self.line(pts, width_px+3, "#3A3733", alpha=0.10*dark)
        self.line(pts, width_px, "#26231F", rough=0.8, height=-depth, alpha=dark)

    def dot(self, a, b, r_px=1.6, **k):
        x, y = self.px(a, b)
        r = r_px*self.at.k
        self._apply(lambda d, f, _: d.ellipse([*f((x-r, y-r)), *f((x+r, y+r))], fill=255), (x-r, y-r, x+r, y+r),
                    k.get("color"), k.get("rough"), k.get("metal"), k.get("height"), k.get("alpha", 1), False)

    def rivets(self, p0, p1, every_px=14, r_px=1.3, color="#8E887E", alpha=0.55, height=1.2):
        x0, x1 = np.asarray(self.px(*p0)), np.asarray(self.px(*p1))
        n = int(np.linalg.norm(x1-x0) / (every_px*self.at.k))
        for t in (np.arange(n)+0.5)/max(n, 1):
            self.dot(p0[0]+(p1[0]-p0[0])*t, p0[1]+(p1[1]-p0[1])*t, r_px, color=color, alpha=alpha, height=height)

    def text(self, s, a, b, size_px, color, font="Barlow-Bold.ttf", turn=False, tracking=0, alpha=0.95):
        """Centred on (a, b). turn=True for the port side of a hull, which is seen the other way up."""
        k = self.at.k
        f = ImageFont.truetype(os.path.join(FONTS, font), max(4, int(size_px*k*2)))
        ws = [f.getlength(c) + tracking*k*2 for c in s]
        w = int(sum(ws))+8
        asc, desc = f.getmetrics()
        im = Image.new("L", (w, asc+desc))
        d, x = ImageDraw.Draw(im), 4
        for c, cw in zip(s, ws):
            d.text((x, 0), c, font=f, fill=255)
            x += cw
        im = im.crop(im.getbbox())
        if turn:
            im = im.rotate(180)
        cx, cy = self.px(a, b)
        hw, hh = im.width/4, im.height/4
        self._apply(lambda _, m, full: full.paste(im, tuple(int(v) for v in m((cx-hw, cy-hh)))),
                    (cx-hw, cy-hh, cx+hw, cy+hh), color, 0.5, 0, None, alpha, False)

    def panels(self, a_edges, b_edges, tone=0.035, rivet=False, skip=0.12, wide_px=1.4, dark=0.7):
        """A grid of panels: each a slightly different shade, some seams left out."""
        rng = self.at.rng
        for i in range(len(a_edges)-1):
            for j in range(len(b_edges)-1):
                t = float(rng.normal(0, tone))
                self.rect(a_edges[i], b_edges[j], a_edges[i+1], b_edges[j+1],
                          "#FFFFFF" if t > 0 else "#4A443B", alpha=min(abs(t), 0.12),
                          rough=float(np.clip(0.55+rng.normal(0, .06), .35, .8)))
        for i, a in enumerate(a_edges):
            for j in range(len(b_edges)-1):
                if rng.random() > skip or i in (0, len(a_edges)-1):
                    self.seam([(a, b_edges[j]), (a, b_edges[j+1])], wide_px, dark)
        for b in b_edges:
            for i in range(len(a_edges)-1):
                if rng.random() > skip:
                    self.seam([(a_edges[i], b), (a_edges[i+1], b)], wide_px, dark)
                    if rivet:
                        d = 5*(self.b[1]-self.b[0])/self.h
                        self.rivets((a_edges[i], b+d), (a_edges[i+1], b+d))

    def tiles(self, a0, b0, a1, b1, size_px=26, color="#2B2927", odd=0.04):
        """Dark heat tiles in brick courses, with a few replaced ones."""
        rng = self.at.rng
        A = (self.a[1]-self.a[0])/self.w*size_px
        B = (self.b[1]-self.b[0])/self.h*size_px
        self.rect(a0, b0, a1, b1, color, rough=0.82, metal=0, heat=1)
        nb, na = max(1, round((b1-b0)/B)), max(1, round((a1-a0)/A))
        for j in range(nb):
            y0, y1 = b0+(b1-b0)*j/nb, b0+(b1-b0)*(j+1)/nb
            for i in range(na+1):
                x0 = max(a0, a0+(a1-a0)*(i-(j % 2)*.5)/na)
                x1 = min(a1, a0+(a1-a0)*(i+1-(j % 2)*.5)/na)
                if x1 <= x0:
                    continue
                r = rng.random()
                if r < odd:
                    self.rect(x0, y0, x1, y1, "#4B4741" if r < odd/2 else "#191817", alpha=0.8)
                else:
                    self.rect(x0, y0, x1, y1, "#FFFFFF" if r > .5 else "#000000", alpha=float(rng.random()*.05))
                self.line([(x1, y0), (x1, y1)], 1, "#100F0E", height=-3, alpha=0.7)
            self.line([(a0, y1), (a1, y1)], 1, "#100F0E", height=-3, alpha=0.7)

    def streaks(self, a0, b0, a1, b1, n=40, length=0.15, color="#5A5145", alpha=0.10, along="a"):
        """Dirt dragged by air (along a) or gravity (along b, downwards)."""
        rng = self.at.rng
        for _ in range(n):
            a, b = rng.uniform(a0, a1), rng.uniform(b0, b1)
            ln = length*rng.uniform(.3, 1)
            for t in range(3):
                e = (a-ln*(1-t*.3), b) if along == "a" else (a, b-ln*(1-t*.3))
                self.line([(a, b), e], 2+t, color, alpha=alpha*float(rng.uniform(.3, 1))/2)

    def chips(self, a0, b0, a1, b1, n=60, color="#7C776E", r_px=1.6):
        rng = self.at.rng
        for _ in range(n):
            self.dot(rng.uniform(a0, a1), rng.uniform(b0, b1), r_px*float(rng.uniform(.4, 1.3)),
                     color=color, rough=0.45, metal=0.4, alpha=float(rng.uniform(.3, .9)))

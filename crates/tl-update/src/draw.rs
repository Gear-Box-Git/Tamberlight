//! A picture in memory, with what the window needs to draw on it. The colours are those of client/ui/theme/ui_style.gd.

use fontdue::{Font, FontSettings};
use std::sync::LazyLock;

pub const TEXT: Color = [255, 255, 255];
pub const TITLE: Color = [0xd9, 0xec, 0xec];
pub const SECONDARY: Color = [0xb5, 0xc4, 0xc4];
pub const FILL: Color = [0xd5, 0xe9, 0xea];
pub const DARK: Color = [0x0e, 0x14, 0x16];
pub const WARNING: Color = [0xfa, 0xcb, 0x95];

pub type Color = [u8; 3];

pub enum Face {
    Body,
    Strong,
    Title,
}

static FONTS: LazyLock<[Font; 3]> = LazyLock::new(|| {
    let font = |data: &[u8]| Font::from_bytes(data, FontSettings::default()).expect("our own font");
    [
        font(include_bytes!("../../../client/assets/fonts/Barlow-Regular.ttf")),
        font(include_bytes!("../../../client/assets/fonts/Barlow-SemiBold.ttf")),
        font(include_bytes!("../../../client/assets/fonts/BarlowCondensed-SemiBold.ttf")),
    ]
});

#[derive(Clone)]
pub struct Picture {
    pub width: usize,
    pub height: usize,
    /// 0RGB, as the window wants it.
    pub dots: Vec<u32>,
}

impl Picture {
    pub fn new(width: usize, height: usize) -> Self {
        Self { width, height, dots: vec![0; width * height] }
    }

    fn mix(&mut self, x: i32, y: i32, c: Color, much: f32) {
        if x < 0 || y < 0 || x as usize >= self.width || y as usize >= self.height {
            return;
        }
        let dot = &mut self.dots[y as usize * self.width + x as usize];
        let old = dot.to_be_bytes();
        let one = |i: usize| (f32::from(old[i + 1]) + (f32::from(c[i]) - f32::from(old[i + 1])) * much.clamp(0., 1.)).round() as u8;
        *dot = u32::from_be_bytes([0, one(0), one(1), one(2)]);
    }

    pub fn fill(&mut self, [x, y, w, h]: [f32; 4], c: Color, much: f32) {
        for py in y.round() as i32..(y + h).round() as i32 {
            for px in x.round() as i32..(x + w).round() as i32 {
                self.mix(px, py, c, much);
            }
        }
    }

    pub fn frame(&mut self, [x, y, w, h]: [f32; 4], thick: f32, c: Color, much: f32) {
        let t = thick.round().max(1.);
        self.fill([x, y, w, t], c, much);
        self.fill([x, y + h - t, w, t], c, much);
        self.fill([x, y + t, t, h - 2. * t], c, much);
        self.fill([x + w - t, y + t, t, h - 2. * t], c, much);
    }

    /// `y` is the line the letters stand on, `gap` more room between them.
    pub fn text(&mut self, text: &str, [mut x, y]: [f32; 2], size: f32, gap: f32, face: Face, c: Color) {
        let font = &FONTS[face as usize];
        let mut last = None;
        for letter in text.chars() {
            x += last.and_then(|l| font.horizontal_kern(l, letter, size)).unwrap_or(0.);
            let (m, shape) = font.rasterize(letter, size);
            let (left, top) = (x.round() as i32 + m.xmin, y.round() as i32 - m.ymin - m.height as i32);
            for (i, much) in shape.iter().enumerate() {
                self.mix(left + (i % m.width) as i32, top + (i / m.width) as i32, c, f32::from(*much) / 255.);
            }
            x += m.advance_width + gap;
            last = Some(letter);
        }
    }

    /// Space, with the ringed planet Ondra low on the right. `clear` keeps the left dark enough for text.
    pub fn sky(&mut self) {
        let (w, h) = (self.width as f32, self.height as f32);
        let (cx, cy, r) = (w * 0.97, h * 0.56, h * 0.42);
        let (sun_x, sun_y) = (-0.62_f32, -0.58_f32);
        for i in 0..self.dots.len() {
            let (x, y) = ((i % self.width) as f32, (i / self.width) as f32);
            let down = y / h;
            let mut c = [13. + 6. * down, 21. + 8. * down, 24. + 9. * down];
            // Stars, the same every time.
            let n = (i as u32).wrapping_mul(0x9e37_79b1) ^ (i as u32 >> 7).wrapping_mul(0x85eb_ca6b);
            if n.wrapping_mul(0xc2b2_ae35) >> 21 == 0 {
                let bright = 30. + (n >> 9 & 127) as f32;
                c = c.map(|v| v + bright);
            }
            let (dx, dy) = ((x - cx) / r, (y - cy) / r);
            let far = (dx * dx + dy * dy).sqrt();
            let soft = ((1. - far) * r + 0.5).clamp(0., 1.);
            // The ring, tilted: flat coordinates in its plane.
            let (tx, ty) = (dx * 0.96 + dy * 0.28, (dy * 0.96 - dx * 0.28) * 4.6);
            let ring = (tx * tx + ty * ty).sqrt();
            let band = if (1.32..1.75).contains(&ring) { 0.30 + 0.22 * (ring * 41.).sin() * (ring * 17.).cos() } else { 0. };
            let edge = ((ring - 1.32) * 30.).clamp(0., 1.) * ((1.75 - ring) * 20.).clamp(0., 1.);
            let front = ty > 0.;
            let shadowed = far > 1. || front;
            if soft > 0. {
                let z = (1. - far * far).max(0.).sqrt();
                let light = (dx * sun_x + dy * sun_y + z * 0.45).max(0.);
                let lines = 0.5 + 0.5 * ((dy * 0.96 - dx * 0.28) * 19. + (dx * 3.).sin() * 0.35).sin();
                let skin = [206. - 34. * lines, 164. - 26. * lines, 118. - 12. * lines];
                let rim = (1. - z).powi(3) * light * 70.;
                for k in 0..3 {
                    let lit = skin[k] * (light * 1.05 + 0.025) + rim * [0.7, 0.9, 1.][k];
                    c[k] += (lit - c[k]) * soft;
                }
            }
            if shadowed && band * edge > 0. {
                // In the planet's shadow behind it.
                let dark = if dx > 0.25 && far < 1.6 && !front { 0.2 } else { 1. };
                for k in 0..3 {
                    c[k] += ([214., 190., 160.][k] * dark - c[k]) * band * edge;
                }
            }
            // Darker on the left, where the words are.
            let calm = 1. - 0.25 * (1. - x / w).clamp(0., 1.);
            let [r, g, b] = c.map(|v| (v * calm).clamp(0., 255.) as u8);
            self.dots[i] = u32::from_be_bytes([0, r, g, b]);
        }
    }

    /// Breaks the text into lines no wider than `room`.
    pub fn lines(text: &str, size: f32, room: f32) -> Vec<String> {
        let wide = |t: &str| width(t, size, Face::Body);
        let mut out = vec![String::new()];
        // A long folder breaks after one of its parts.
        let words = text.split(' ').flat_map(|w| if wide(w) > room { w.split_inclusive(['/', '\\']).collect() } else { vec![w] });
        let mut glue = "";
        for word in words {
            let line = out.last_mut().expect("never empty");
            let longer = if line.is_empty() { word.to_string() } else { format!("{line}{glue}{word}") };
            glue = if word.ends_with(['/', '\\']) { "" } else { " " };
            if wide(&longer) <= room || line.is_empty() {
                *line = longer;
            } else {
                out.push(word.to_string());
            }
        }
        out
    }

    /// Just enough of PNG to write one, without making it smaller.
    pub fn png(&self, seen: impl Fn(usize) -> u8) -> Vec<u8> {
        let mut raw = Vec::with_capacity(self.dots.len() * 4 + self.height);
        for (i, dot) in self.dots.iter().enumerate() {
            if i % self.width == 0 {
                raw.push(0);
            }
            raw.extend(&dot.to_be_bytes()[1..]);
            raw.push(seen(i));
        }
        let (mut a, mut b) = (1u32, 0u32);
        for &byte in &raw {
            a = (a + u32::from(byte)) % 65521;
            b = (b + a) % 65521;
        }
        let mut packed = vec![0x78, 1];
        let parts = raw.chunks(65535).count();
        for (i, part) in raw.chunks(65535).enumerate() {
            let n = part.len() as u16;
            packed.push((i + 1 == parts).into());
            packed.extend(n.to_le_bytes());
            packed.extend((!n).to_le_bytes());
            packed.extend(part);
        }
        packed.extend((b << 16 | a).to_be_bytes());
        let mut head = Vec::new();
        head.extend((self.width as u32).to_be_bytes());
        head.extend((self.height as u32).to_be_bytes());
        head.extend([8, 6, 0, 0, 0]);
        let mut out = b"\x89PNG\r\n\x1a\n".to_vec();
        for (name, data) in [(b"IHDR", &head[..]), (b"IDAT", &packed[..]), (b"IEND", &[][..])] {
            out.extend((data.len() as u32).to_be_bytes());
            let sum = name.iter().chain(data).fold(!0u32, |sum, &byte| {
                (0..8).fold(sum ^ u32::from(byte), |s, _| if s & 1 == 1 { s >> 1 ^ 0xedb8_8320 } else { s >> 1 })
            });
            out.extend(name);
            out.extend(data);
            out.extend((!sum).to_be_bytes());
        }
        out
    }
}

pub fn width(text: &str, size: f32, face: Face) -> f32 {
    let font = &FONTS[face as usize];
    text.chars().map(|c| font.metrics(c, size).advance_width).sum()
}

/// The program's icon: the planet and its ring on a dark tile with cut corners. Red, green, blue and how solid.
pub fn icon(side: usize) -> (Picture, Vec<u8>) {
    let mut big = Picture::new(side * 4, side * 4);
    let s = (side * 4) as f32;
    let mut solid = vec![0u32; side * side];
    let mut sums = vec![[0u32; 3]; side * side];
    for i in 0..big.dots.len() {
        let (x, y) = ((i % big.width) as f32 / s - 0.5, (i / big.width) as f32 / s - 0.5);
        if x.abs() + y.abs() > 0.86 {
            continue;
        }
        let mut c = [17., 28., 31.];
        let far = (x * x + y * y).sqrt() / 0.25;
        let (tx, ty) = (x * 0.94 + y * 0.34, (y * 0.94 - x * 0.34) * 3.6);
        let ring = (tx * tx + ty * ty).sqrt() / 0.25;
        if far < 1. {
            let light = (-(x * 0.66 + y * 0.6) / 0.25 + (1. - far * far).sqrt() * 0.55).clamp(0.10, 1.15);
            c = [242. * light, 178. * light, 112. * light].map(|v: f32| v.min(255.));
        }
        if (1.34..1.72).contains(&ring) && (far >= 1. || ty > 0.) {
            c = [213., 233., 234.];
        }
        let at = (i / big.width / 4) * side + i % big.width / 4;
        solid[at] += 1;
        (0..3).for_each(|k| sums[at][k] += c[k] as u32);
    }
    big = Picture::new(side, side);
    for (i, n) in solid.iter().enumerate().filter(|(_, n)| **n > 0) {
        let [r, g, b] = sums[i].map(|v| (v / n) as u8);
        big.dots[i] = u32::from_be_bytes([0, r, g, b]);
    }
    (big, solid.iter().map(|n| (n * 255 / 16) as u8).collect())
}

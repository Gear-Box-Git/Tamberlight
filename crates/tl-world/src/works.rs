//! Ground levelled and dug out for sites, so that floors sit on it and cellars are not full of it.

use crate::data::{Body, Cut, Patch};
use crate::ground;
use crate::noise::{lerp, smoothstep};
use crate::terrain::{PieceId, CELLS, FINEST};
use glam::{DQuat, DVec3};

/// How far under a site's origin the level ground lies.
const UNDER: f64 = 0.2;
/// Distance over which level ground runs out into the hills.
const EASE: f64 = 60.0;

pub(crate) struct Works {
    pub body: u16,
    pub up: DVec3,
    /// Origin height above datum.
    pub elevation: f64,
    /// Furthest changed ground from the origin.
    pub reach: f64,
    x: DVec3,
    z: DVec3,
    level: Vec<Patch>,
    cuts: Vec<Cut>,
    /// Longest side of a finest-level triangle. Edges are moved out by this much, so that the flat
    /// triangles between points keep to the plan too.
    grid: f64,
}

/// Distance outside a rectangle, 0 inside.
fn outside(x: (f64, f64), z: (f64, f64), px: f64, pz: f64) -> f64 {
    let past = |(a, b): (f64, f64), v: f64| (a - v).max(v - b).max(0.0);
    past(x, px).hypot(past(z, pz))
}

impl Works {
    /// `up` and `rot` place the site on `ground`, in the ground's axes.
    pub fn new(ground: &Body, site: &Body, up: DVec3, rot: DQuat, elevation: Option<f64>) -> Self {
        let reach = site.level.iter().flat_map(|p| [p.x.0, p.x.1].map(|x| [p.z.0, p.z.1].map(|z| x.hypot(z)))).flatten().fold(0.0, f64::max);
        let edge = PieceId { face: 0, depth: FINEST, x: 0, y: 0 }.edge(ground.radius);
        let mut works = Self {
            body: ground.id,
            up,
            elevation: 0.0,
            reach: reach + EASE + 10.0,
            x: rot * DVec3::X,
            z: rot * DVec3::Z,
            level: site.level.clone(),
            cuts: site.cuts.clone(),
            grid: edge / CELLS as f64 * 1.5,
        };
        works.elevation = elevation.unwrap_or_else(|| {
            // The middle height, so that about as much is filled as dug.
            let mut heights = works.heights(ground);
            heights.sort_by(f64::total_cmp);
            heights.get(heights.len() / 2).map_or(0.0, |h| h + UNDER)
        });
        works
    }

    /// Untouched land every few metres over the level part.
    pub fn heights(&self, ground: &Body) -> Vec<f64> {
        let Some(kind) = ground.ground else { return Vec::new() };
        let mut found = Vec::new();
        for p in &self.level {
            for k in 0..15 * 15 {
                let at = |(a, b): (f64, f64), i: usize| lerp(a, b, i as f64 / 14.0);
                let dir = (self.up * ground.radius + self.x * at(p.x, k % 15) + self.z * at(p.z, k / 15)).normalize();
                found.push(ground::height(kind, ground.radius, dir));
            }
        }
        found
    }

    /// The new height where the land was `h`, and how much of the old land is left, 0..=1.
    pub fn shape(&self, on: &Body, dir: DVec3, h: f64) -> Option<(f64, f64)> {
        let straight = dir.dot(self.up);
        if on.id != self.body || straight < (self.reach / on.radius).cos() {
            return None;
        }
        // On the site's flat plane, not the curve of the moon.
        let far = (on.radius + self.elevation) / straight;
        let (x, z) = (dir.dot(self.x) * far, dir.dot(self.z) * far);
        let away = self.level.iter().map(|p| outside(p.x, p.z, x, z)).fold(f64::INFINITY, f64::min);
        let kept = smoothstep(self.grid, self.grid + EASE, away);
        let pit = self.cuts.iter().filter(|c| outside(c.x, c.z, x, z) <= self.grid).map(|c| c.depth).fold(UNDER, f64::max);
        let flat = (on.radius + self.elevation - pit) / straight - on.radius;
        (kept < 1.0).then(|| (lerp(flat, h, kept), kept))
    }
}

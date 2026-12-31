//! Police cameras on the walls of towns. They are witnesses like anyone who sees a crime, until
//! somebody shoots them out.

use super::*;
use data::FightData;

/// How far they see, metres, and the cosine of half their view.
const FAR: f64 = 35.0;
const VIEW: f64 = 0.45;
const SIZE: DVec3 = DVec3::new(0.18, 0.16, 0.34);
/// Damage that breaks one, and the ticks until the town has mended it.
const TOUGH: f64 = 25.0;
const MENDED: u64 = 300 * SECOND;

pub struct Camera {
    pose: Pose,
    /// Its entity while it works.
    id: Option<EntityId>,
    back: Tick,
}

/// Finds the wall for each.
pub fn hang(around: &Around, data: &FightData) -> Result<Vec<Camera>, String> {
    data.cameras.iter().map(|c| {
        let bad = || format!("no wall for the camera at {} in {}", c.spot, c.place);
        let built = scene().iter().find(|b| b.name == c.place).ok_or_else(bad)?;
        let spot = built.place.spawn(&c.spot).ok_or_else(bad)?;
        let from = built.out(spot.at + DVec3::Y * c.high, DQuat::IDENTITY);
        let along = built.pose.rot * DVec3::new(c.way.0, 0.0, c.way.1).normalize() * 14.0;
        let wall = around.struck(from.frame, from.pos, along).filter(|w| w.part > 0.05).ok_or_else(bad)?;
        let pos = from.pos + along * wall.part + wall.normal * 0.25;
        let up = built.pose.up();
        let look = (from.pos - up * (c.high - 1.0) - pos).normalize();
        let right = look.cross(up).normalize();
        let rot = DQuat::from_mat3(&glam::DMat3::from_cols(right, right.cross(look), -look));
        Ok(Camera { pose: Pose { frame: from.frame, pos, rot }, id: None, back: Tick(0) })
    }).collect()
}

/// Whether a working camera sees either of two people.
pub(super) fn seen(all: &[Camera], stuck: &[Stuck], smoke: &[Smoke], around: &Around, who: [&FootState; 2]) -> bool {
    let works = |c: &&Camera| c.id.is_some_and(|id| stuck.iter().any(|s| s.id == id && s.left > 0.0));
    all.iter().filter(works).any(|c| {
        let ahead = c.pose.rot * DVec3::NEG_Z;
        // From in front of its own casing.
        let eye = c.pose.pos + c.pose.up() * (SIZE.y / 2.0) + ahead * 0.3;
        who.iter().any(|f| {
            let chest = Pose { pos: f.pos + f.up() * 1.1_f64.min(f.height * 0.7), ..f.pose() };
            let Some(p) = around.pose_in(&chest, c.pose.frame) else { return false };
            let to = p.pos - eye;
            to.length() < FAR && to.normalize_or_zero().dot(ahead) > VIEW && around.clear(c.pose.frame, eye, p.pos) && !smoke.iter().any(|s| s.frame == c.pose.frame && npc::near_line(s.pos, eye, p.pos) < s.radius)
        })
    })
}

impl Fight {
    /// Broken ones come back after a while.
    pub(super) fn mend_cameras(&mut self, h: &mut Here) {
        let tick = h.tick();
        for c in &mut self.cameras {
            if let Some(id) = c.id {
                if !self.stuck.iter().any(|s| s.id == id) {
                    (c.id, c.back) = (None, Tick(tick.0 + MENDED));
                }
            } else if tick >= c.back {
                let id = h.new_id();
                c.id = Some(id);
                self.stuck.push(Stuck { id, by: AccountId(0), kind: "camera".into(), pose: c.pose, size: SIZE, left: TOUGH, until: Tick(u64::MAX) });
            }
        }
    }

    #[doc(hidden)]
    pub fn cameras(&self) -> Vec<(EntityId, Pose)> {
        self.cameras.iter().filter_map(|c| Some((c.id?, c.pose))).collect()
    }
}

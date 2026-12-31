//! Holding one ship against another, door to door, so that people can float across.

use crate::{balls, cabin::{cabin, Cabin}};
use glam::{DQuat, DVec3};
use tl_flight::ShipSpec;

/// Room left between the two hulls, metres.
const GAP: f64 = 1.5;
/// Hulls too awkward to bring their doors nearer than this do not fit, metres.
const FAR: f64 = 60.0;

/// Where the other ship is held, in the axes of the one that holds her.
#[derive(Clone, Debug)]
pub struct Alongside {
    pub pos: DVec3,
    pub rot: DQuat,
    /// The doors that face each other: hers who holds, and the other's.
    pub ours: &'static str,
    pub theirs: &'static str,
    /// Metres between the two doors.
    pub apart: f64,
}

/// The place where two of their outside doors are nearest to each other with the hulls clear.
/// `None` if either has no way out in a wall.
pub fn alongside(ours: (&str, &ShipSpec), theirs: (&str, &ShipSpec)) -> Option<Alongside> {
    let (a, b) = (cabin(ours.0)?, cabin(theirs.0)?);
    let (balls_a, balls_b) = (balls(ours.1), balls(theirs.1));
    let mut best: Option<Alongside> = None;
    for (door, at, out) in ways(a) {
        for (other, middle, faces) in ways(b) {
            // Both the same way up, her door towards ours.
            let turn = |v: DVec3| v.x.atan2(v.z);
            let rot = DQuat::from_rotation_y(turn(-out) - turn(faces));
            let place = |far: f64| at + out * far - rot * middle;
            let clear = |far: f64| {
                let off = place(far);
                !balls_a.iter().any(|(p, r)| balls_b.iter().any(|(q, s)| (off + rot * *q - *p).length() < r + s + GAP))
            };
            let Some(apart) = (6..).map(|i| f64::from(i) * 0.5).take_while(|f| *f < FAR).find(|f| clear(*f)) else { continue };
            if best.as_ref().is_none_or(|b| apart < b.apart) {
                best = Some(Alongside { pos: place(apart), rot, ours: door, theirs: other, apart });
            }
        }
    }
    best
}

/// Ways out through a wall: the door, its middle, and which way is out.
fn ways(c: &'static Cabin) -> impl Iterator<Item = (&'static str, DVec3, DVec3)> {
    c.doors.iter().filter(|d| d.is_outer()).filter_map(|d| {
        let way = c.way_out(d)?;
        let out = way.out.with_y(0.0);
        (out.length() > 0.5).then(|| (d.name.as_str(), way.at, out.normalize()))
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cabin::ship_spec;

    #[test]
    fn every_pair_that_matters_fits_door_to_door() {
        for ours in ["tern", "wren", "magpie", "mastiff", "gannet", "stoat"] {
            for theirs in ["stray", "pick", "wren", "magpie", "drudge", "stoat"] {
                let (sa, sb) = (ship_spec(ours).unwrap(), ship_spec(theirs).unwrap());
                let a = alongside((ours, sa), (theirs, sb)).unwrap_or_else(|| panic!("{ours} cannot hold {theirs}"));
                println!("{ours} {} - {theirs} {}: {} m", a.ours, a.theirs, a.apart);
                assert!(a.apart < 25.0, "{ours} and {theirs}: {} m", a.apart);
                let (ca, cb) = (cabin(ours).unwrap(), cabin(theirs).unwrap());
                let (da, db) = (ca.door(a.ours).unwrap(), cb.door(a.theirs).unwrap());
                let there = a.pos + a.rot * db.middle();
                assert!((there.distance(da.middle()) - a.apart).abs() < 0.01);
                let (out, back) = (ca.way_out(da).unwrap().out.with_y(0.0), a.rot * cb.way_out(db).unwrap().out.with_y(0.0));
                assert!(out.normalize().dot(back.normalize()) < -0.999, "face to face");
            }
        }
    }
}

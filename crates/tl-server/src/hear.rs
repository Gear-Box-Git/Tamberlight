//! Who hears of what ships do: shots, hits, turning guns. In a big fight there are thousands of
//! these a second. Everybody is told of what is near them, what comes at them and what their own
//! ship does, and of a few of the rest, so that a fight far away still looks like one.
//!
//! Nothing is told about a ship the player has not been shown.

use crate::sight::Sight;
use glam::DVec3;
use tl_core::EntityId;

/// A shot that passes this near is always told, metres.
const PAST: f64 = 300.0;
/// Turning guns can be made out this far off, metres.
const FINE: f64 = 2_000.0;
/// How many far shots each player is told of in a tick, about.
const SHARE: usize = 1;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Reach {
    /// To everybody who has been shown the ship.
    All,
    /// A shot as far as this, in the ship's own axes.
    Shot(DVec3),
    /// Seen where it happens, such as a hit.
    Near,
    /// Only seen from close by, such as where a turret points.
    Fine,
}

#[derive(Clone, Copy, Debug)]
pub struct Noise {
    /// The ship it is about. Its own crew always hears.
    pub ship: EntityId,
    /// Another crew that always hears if they know of `ship`: whoever hit it, say.
    pub also: Option<EntityId>,
    pub reach: Reach,
}

struct Heard {
    noise: Noise,
    at: DVec3,
    /// From `at` to where a shot ends.
    way: DVec3,
}

/// One tick's worth, measured once for everybody.
pub struct Noises {
    all: Vec<Heard>,
    /// Of the far shots, each player is told of one in this many.
    every: usize,
    tick: usize,
}

impl Noises {
    pub fn new(sight: &Sight, noises: impl IntoIterator<Item = Noise>, tick: u64) -> Self {
        let place = |noise: Noise| {
            // Something that has just been blown up is not listed any more. Nowhere is near nobody.
            let at = sight.place(noise.ship).map_or(DVec3::INFINITY, |(at, _)| at);
            let way = match noise.reach {
                Reach::Shot(way) => sight.turned(noise.ship, way).unwrap_or(DVec3::ZERO),
                _ => DVec3::ZERO,
            };
            Heard { noise, at, way }
        };
        let all: Vec<_> = noises.into_iter().map(place).collect();
        let shots = all.iter().filter(|h| matches!(h.noise.reach, Reach::Shot(_))).count();
        Self { all, every: shots.div_ceil(SHARE).max(1), tick: tick as usize }
    }

    /// Which of them `viewer` hears, by their place in the list. `known` is in order of id, and
    /// `detail` is [`Sight::detail`].
    pub fn heard_by<'a>(&'a self, sight: &Sight, viewer: EntityId, known: &'a [EntityId], detail: f64) -> impl Iterator<Item = usize> + 'a {
        let me = sight.place(viewer);
        self.all.iter().enumerate().filter_map(move |(i, h)| {
            let (me, mine) = me?;
            let own = mine.is_some() && (mine == Some(h.noise.ship) || mine == h.noise.also);
            let near = |reach: f64| h.at.distance_squared(me) < reach * reach;
            let hears = own
                || match h.noise.reach {
                    Reach::All => true,
                    Reach::Near => near(detail),
                    Reach::Fine => near(detail.min(FINE)),
                    Reach::Shot(_) => near(detail) || passes(h, me) || (i + viewer.0 as usize + self.tick).is_multiple_of(self.every),
                };
            // Last, because it is the slowest to work out.
            (hears && known.binary_search(&h.noise.ship).is_ok()).then_some(i)
        })
    }
}

fn passes(h: &Heard, me: DVec3) -> bool {
    let to = me - h.at;
    let k = (to.dot(h.way) / h.way.length_squared().max(1e-9)).clamp(0.0, 1.0);
    (to - h.way * k).length_squared() < PAST * PAST
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sight::{still, Kind, DETAIL};
    use glam::DQuat;
    use tl_core::{FrameId, Pose, Tick};
    use tl_sim::AllDoors;
    use tl_world::{body, World};

    const ME: EntityId = EntityId(1);
    const MINE: EntityId = EntityId(2);

    /// Me in my ship, and other ships from id 10 on, each this far along x and turned about.
    fn fight(ships: impl IntoIterator<Item = f64>) -> (Sight, Vec<EntityId>) {
        let mut s = Sight::default();
        let mut add = |id, kind, frame, x| s.add(kind, still(EntityId(id), Pose { frame, pos: DVec3::X * x, rot: DQuat::from_rotation_y(std::f64::consts::PI) }));
        add(1, Kind::Person { at_glass: true }, FrameId::Interior(MINE), 0.0);
        add(2, Kind::Ship { open: false }, FrameId::Body(body::CORRIN), 0.0);
        let mut known = vec![ME, MINE];
        for (i, x) in ships.into_iter().enumerate() {
            add(10 + i as u64, Kind::Ship { open: false }, FrameId::Body(body::CORRIN), x);
            known.push(EntityId(10 + i as u64));
        }
        s.finish(&World::tamber(), &AllDoors::default(), Tick(90));
        (s, known)
    }
    fn hears(s: &Sight, known: &[EntityId], ship: u64, also: Option<EntityId>, reach: Reach) -> bool {
        // Others shooting at the same time, so that a far shot is told by luck one time in 200.
        let others = std::iter::repeat_n(Noise { ship: MINE, also: None, reach: Reach::Shot(DVec3::Y) }, 199);
        let n = Noises::new(s, [Noise { ship: EntityId(ship), also, reach }].into_iter().chain(others), 7);
        let first = n.heard_by(s, ME, known, s.detail(ME, known)).next();
        first == Some(0)
    }

    #[test]
    fn a_player_hears_what_is_near_what_comes_at_them_and_what_they_do() {
        // A crowd close by, and one ship 5 km off, turned half round: its own +x points at me.
        let (s, known) = fight((0..DETAIL).map(|i| 100.0 + i as f64).chain([5_000.0]));
        let far = 10 + DETAIL as u64;
        let shot = |x| Reach::Shot(DVec3::X * x);
        assert!(hears(&s, &known, 10, None, shot(-3_000.0)));
        assert!(hears(&s, &known, 10, None, Reach::Fine));
        assert!(!hears(&s, &known, far, None, shot(-9_000.0)), "going away");
        assert!(hears(&s, &known, far, None, shot(9_000.0)), "coming at me");
        assert!(!hears(&s, &known, far, None, shot(3_000.0)), "falling short");
        assert!(!hears(&s, &known, far, None, Reach::Near));
        assert!(hears(&s, &known, far, Some(MINE), Reach::Near), "my own hit on it");
        assert!(hears(&s, &known, far, None, Reach::All));
        assert!(hears(&s, &known, 2, None, Reach::Fine), "my own ship");
    }

    #[test]
    fn nothing_is_told_of_a_ship_that_was_not_shown() {
        let (s, mut known) = fight([100.0]);
        known.retain(|id| *id != EntityId(10));
        for reach in [Reach::All, Reach::Near, Reach::Fine, Reach::Shot(DVec3::X * 9_000.0)] {
            assert!(!hears(&s, &known, 10, Some(MINE), reach), "{reach:?}");
        }
    }

    #[test]
    fn the_end_of_a_ship_is_told_after_it_is_gone() {
        let (s, mut known) = fight([100.0]);
        known.push(EntityId(99));
        assert!(hears(&s, &known, 99, None, Reach::All));
        assert!(!hears(&s, &known, 99, None, Reach::Near));
    }

    #[test]
    fn with_few_ships_about_every_shot_is_told() {
        let (s, known) = fight([90_000.0]);
        assert!(hears(&s, &known, 10, None, Reach::Shot(DVec3::NEG_X)));
        assert!(!hears(&s, &known, 10, None, Reach::Fine));
    }

    #[test]
    fn a_big_fight_far_off_is_told_in_part_and_in_turn() {
        let (s, known) = fight((0..DETAIL).map(|i| 100.0 + i as f64).chain((0..450).map(|i| 5_000.0 + i as f64)));
        let from = 10 + DETAIL as u64;
        let mut told = std::collections::BTreeSet::new();
        for tick in 0..300 {
            let shots = (0..40).map(|i| Noise { ship: EntityId(from + (i * 7 + tick) % 450), also: None, reach: Reach::Shot(DVec3::NEG_X * 3_000.0) });
            let n = Noises::new(&s, shots, tick);
            let heard: Vec<_> = n.heard_by(&s, ME, &known, s.detail(ME, &known)).collect();
            assert_eq!(heard.len(), 1);
            told.extend(heard);
        }
        assert_eq!(told.len(), 40, "every gun gets its turn");
    }
}

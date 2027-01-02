//! The way on foot to what comes next, worked out beside the game so that no picture waits for it.

use crate::{facts, nav, view::View};
use glam::DVec3;
use serde_json::{json, Value};
use std::{
    sync::mpsc::{channel, Receiver, TryRecvError},
    time::{Duration, Instant},
};
use tl_core::{msg::GameEvent, EntityId, FrameId, Pose};
use tl_sim::{
    cabin::{cabin, Cabin},
    route::{self, By, Stop, Ways},
    scene, Aboard, Built,
};

/// The way is looked for again this often.
const AGAIN: Duration = Duration::from_millis(500);
/// Something that has moved this far is somewhere else, metres.
const MOVED: f64 = 1.5;
/// A corner this near has been reached. Any sooner, and what is behind it would be cut off.
const REACHED: f64 = 0.45;
/// Someone this near to a line is walking along it.
const ON_IT: f64 = 0.3;
/// A door, lift or ladder this near along the way is worth a word.
const BEFORE: f64 = 2.5;
/// On a lift there is no floor to start from, so the last way counts for this long.
const KEPT: Duration = Duration::from_secs(12);
/// How much of the way is drawn on the floor, and the space between the marks.
const TRAIL: f64 = 16.0;
const APART: f64 = 1.3;

type Found = Option<Vec<Stop>>;

#[derive(Default)]
pub struct WayOnFoot {
    asked: Option<(DVec3, usize, Receiver<Found>)>,
    /// Where to, in which building's axes, by which stops, and when that was found.
    got: Option<(DVec3, usize, Vec<Stop>, Instant)>,
    /// How many of those stops are behind them. It never goes back, or the marker would jump between two.
    done: usize,
    last: Option<Instant>,
    /// There was no way to here when it was last looked for, so it is looked for less often.
    lost: Option<DVec3>,
}

impl WayOnFoot {
    /// The next corner of the way from `me` to `to`, both in the frame of a station or town, or nothing where
    /// there is no way to be found.
    pub fn next(&mut self, view: &View, me: Pose, to: DVec3, ships: &[Aboard]) -> Option<Leg> {
        let (n, home) = built_round(&me)?;
        let inside = |p: DVec3| home.pose.rot.inverse() * (p - home.pose.pos);
        let (feet, goal) = (inside(me.pos), inside(to));
        if let Some((for_, at, answer)) = &self.asked {
            match answer.try_recv() {
                Ok(found) => {
                    self.lost = found.is_none().then_some(*for_);
                    if let Some(stops) = found {
                        self.done = 0;
                        self.got = Some((*for_, *at, stops, Instant::now()));
                    }
                }
                Err(TryRecvError::Empty) => return self.shown(n, home, feet, goal),
                Err(TryRecvError::Disconnected) => {}
            }
            self.asked = None;
        }
        let elsewhere = self.got.as_ref().is_none_or(|g| g.1 != n || g.0.distance(goal) > MOVED);
        if self.last.is_none_or(|t| t.elapsed() > if self.lost.is_some_and(|l| l.distance(goal) < MOVED) { AGAIN * 4 } else if elsewhere { AGAIN / 4 } else { AGAIN }) {
            self.last = Some(Instant::now());
            let parked: Vec<(Pose, &'static Cabin)> = ships.iter().filter_map(|s| Some((view.seen_from(s.pose, me.frame)?, cabin(s.model)?))).collect();
            let (tell, answer) = channel();
            std::thread::spawn(move || drop(tell.send(Ways::new(home, &parked).route(feet, goal))));
            self.asked = Some((goal, n, answer));
        }
        self.shown(n, home, feet, goal)
    }

    fn shown(&mut self, n: usize, home: &Built, feet: DVec3, goal: DVec3) -> Option<Leg> {
        let (_, _, stops, _) = self.got.as_ref().filter(|g| g.1 == n && g.0.distance(goal) <= MOVED && g.3.elapsed() < KEPT)?;
        self.done = self.done.max(stops.len() - ahead(feet, stops).len());
        let left = &stops[self.done..];
        let out = |p: DVec3| home.out(p, glam::DQuat::IDENTITY).pos;
        let far = route::length(feet, left) + left.last().map_or(0.0, |s| (goal - s.at).with_y(0.0).length());
        // The last stop is where to stand, which matters less than what is there.
        let next = left.first().filter(|_| left.len() > 1);
        let door = left.iter().enumerate().take_while(|(i, _)| route::length(feet, &left[..=*i]) < BEFORE).find_map(|(_, s)| s.by);
        Some(Leg { next: next.map(|s| out(s.at)), by: next.and(door), far, trail: trail(feet, left).into_iter().map(out).collect() })
    }
}

/// How to go on. `next` is `None` when what they want is straight ahead.
pub struct Leg {
    pub next: Option<DVec3>,
    pub by: Option<By>,
    pub far: f64,
    pub trail: Vec<DVec3>,
}

impl Leg {
    /// In a few words, for beside the marker.
    pub fn words(&self) -> &'static str {
        match self.by {
            Some(By::Door) => "through the door",
            Some(By::Ship) => "through the ship's hatch",
            Some(By::LiftUp) => "take the lift up",
            Some(By::LiftDown) => "take the lift down",
            Some(By::LadderUp) => "climb the ladder",
            Some(By::LadderDown) => "climb down the ladder",
            None => "",
        }
    }
}

/// The stops not yet reached.
fn ahead(feet: DVec3, stops: &[Stop]) -> &[Stop] {
    let near = |s: &Stop| {
        let off = s.at - feet;
        off.with_y(0.0).length() < REACHED && off.y.abs() < 1.0
    };
    let on = |ends: &[Stop]| {
        let way = ends[1].at - ends[0].at;
        let t = ((feet - ends[0].at).dot(way) / way.length_squared().max(1e-9)).clamp(0.0, 1.0);
        ((feet - ends[0].at - way * t) * DVec3::new(1.0, 2.0, 1.0)).length() < ON_IT
    };
    // The part of the way they are walking, so that a way found a moment ago does not lead back. Beside a ramp
    // is not on it.
    let mut from = stops.windows(2).rposition(on).map_or(usize::from(stops.len() > 1 && stops[0].by.is_none()), |i| i + 1);
    while from + 1 < stops.len() && near(&stops[from]) && matches!(stops[from].by, None | Some(By::Door | By::Ship)) {
        from += 1;
    }
    &stops[from..]
}

/// Spots along the floor, evenly spaced, as far as the next lift or ladder.
fn trail(feet: DVec3, stops: &[Stop]) -> Vec<DVec3> {
    let mut out = vec![];
    let (mut at, mut due, mut gone) = (feet, APART, 0.0);
    for s in stops {
        let leg = s.at - at;
        let long = leg.length();
        while due <= long && gone + due <= TRAIL {
            out.push(at + leg * (due / long));
            due += APART;
        }
        gone += long;
        if gone > TRAIL || !matches!(s.by, None | Some(By::Door | By::Ship)) {
            break;
        }
        due -= long;
        at = s.at;
    }
    out
}

/// The same spot as measured from the station or town it is at. A ship that lands stays in the moon's own frame, and
/// so does whoever walks out of her.
pub fn in_town(view: &View, me: Pose) -> Option<Pose> {
    if built_round(&me).is_some() {
        return Some(me);
    }
    let star = view.seen_from(me, FrameId::System)?;
    let mut last = None;
    let towns = scene().iter().map(|b| b.pose.frame).filter(|f| last.replace(*f) != Some(*f));
    towns.filter_map(|f| view.seen_from(star, f)).find(|p| built_round(p).is_some())
}

/// Someone aboard a ship, or on a lift, is no higher than this over the floor of the building they are in, metres.
const OVER: f64 = 15.0;

/// The building someone is in or nearest to, by its place in `scene()`. Halls and hangars stand under, over and
/// inside the same port, some with one middle, so it is the one whose floor is next beneath their feet.
fn built_round(at: &Pose) -> Option<(usize, &'static Built)> {
    let away = |b: &Built| b.pose.pos.distance(at.pos);
    let over = |b: &Built| b.above_floor(at.pos).filter(|h| *h < OVER).unwrap_or(OVER);
    // Vantry's far tram stops are up to a kilometre from its middle.
    let near = scene().iter().enumerate().filter(|(_, b)| b.pose.frame == at.frame && (away(b) < 400.0 || over(b) < OVER));
    near.map(|(n, b)| (over(b), away(b), n, b)).min_by(|a, b| a.0.total_cmp(&b.0).then(a.1.total_cmp(&b.1))).map(|(_, _, n, b)| (n, b))
}

/// The player's own ship that is nearest, as the server last told of it.
#[derive(Default)]
pub struct Parked(Option<(EntityId, String, Pose)>);

impl Parked {
    pub fn hear(&mut self, e: &GameEvent) {
        if let GameEvent::OwnShip { ship, model, pose } = e {
            self.0 = Some((*ship, model.clone(), *pose));
        }
    }

    /// Her kind and where she stands.
    pub fn stands(&self, view: &View) -> Option<(&str, Pose)> {
        let (id, model, told) = self.0.as_ref()?;
        Some((model, view.pose(*id).unwrap_or(*told)))
    }

    /// Her number, name and place in words, and how far she is from `me`.
    pub fn show(&self, view: &View, me: EntityId) -> Option<Value> {
        let (id, model, told) = self.0.as_ref()?;
        let pose = view.pose(*id).unwrap_or(*told);
        let at = view.outside(view.pose(me)?, 0)?;
        let there = view.seen_from(pose, at.frame)?;
        let ((mark, _), (eye, _)) = (view.draw_pose(there)?, view.draw_pose(at)?);
        let away = there.pos.distance(at.pos);
        let mark = eye + (mark - eye).normalize_or(DVec3::NEG_Z) * away.min(10_000.0);
        Some(json!({
            "id": id.0, "model": model, "name": tl_sim::cabin::ship_spec(model).map_or(model.as_str(), |s| s.name.as_str()),
            "where": whereabouts(view, pose), "distance": away, "position": { "Vector3": [mark.x, mark.y, mark.z] },
        }))
    }
}

/// Where a ship stands: `Corrin Ring, hangar 1`.
fn whereabouts(view: &View, pose: Pose) -> String {
    let (name, _) = nav::where_is(view, pose);
    facts::standing(view, pose).unwrap_or_else(|| if name == "Open space" { name } else { format!("near {name}") })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stops_behind_are_left_out_and_the_trail_runs_ahead() {
        let stop = |x: f64, by| Stop { at: DVec3::X * x, by };
        let way = [stop(0.0, None), stop(5.0, Some(By::Door)), stop(9.0, None), stop(12.0, Some(By::LiftUp)), Stop { at: DVec3::new(12.0, 4.0, 0.0), by: None }];
        assert_eq!(ahead(DVec3::ZERO, &way)[0].by, Some(By::Door));
        assert_eq!((ahead(DVec3::X * 4.4, &way)[0].at.x, ahead(DVec3::X * 4.6, &way)[0].at.x), (5.0, 9.0), "up to the door, then through it");
        assert_eq!(ahead(DVec3::X * 11.6, &way)[0].by, Some(By::LiftUp), "until they have ridden it");
        assert_eq!(ahead(DVec3::new(12.0, 3.9, 0.0), &way).len(), 1);
        let t = trail(DVec3::ZERO, ahead(DVec3::ZERO, &way));
        assert!((t[0].x - APART).abs() < 1e-9 && t.iter().all(|p| p.y == 0.0 && p.x < 12.1) && t.len() == 9, "{t:?}");
    }

    /// Every spot in every building that somebody starts or works at is in that building, and not in the
    /// one on top of it or the hall with the same middle.
    #[test]
    fn whoever_stands_in_a_building_is_in_it() {
        let mut bad = vec![];
        for (n, b) in scene().iter().enumerate() {
            // A port marks where each of its hangars stands.
            for s in b.place.spawns.iter().filter(|s| !s.name.contains("_origin_")) {
                let at = b.out(s.at + DVec3::Y * 0.05, glam::DQuat::IDENTITY);
                if b.above_floor(at.pos).is_none_or(|h| h > 1.0) {
                    continue; // no floor of its own there, such as where a lift stops
                }
                let got = built_round(&at);
                if got.is_none_or(|g| g.0 != n) {
                    bad.push(format!("{} {:?} {}: in {:?} {:?}", b.name, b.bay, s.name, got.map(|g| g.1.name), got.and_then(|g| g.1.bay)));
                }
            }
        }
        assert!(bad.is_empty(), "{} wrong: {:#?}", bad.len(), &bad[..bad.len().min(20)]);
    }

    /// From her hold on the open pad at Vantry to the clinic, by the building the game would pick.
    #[test]
    fn the_way_from_the_pad_at_vantry_goes_through_the_town() {
        let pad = tl_sim::pads(tl_world::body::VANTRY)[0];
        let (n, town) = built_round(&Pose { pos: pad.pos + pad.up() * 2.0, ..pad }).unwrap();
        assert_eq!((town.name, scene()[n].name), ("vantry", "vantry"));
    }
}

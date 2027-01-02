//! Whether the stories can be played where `data/stories/stage` puts them: everyone stands on a floor,
//! and everything can be walked to from where ships land.

use glam::{DQuat, DVec3};
use std::{
    collections::{BTreeMap, BTreeSet, HashMap, VecDeque},
    path::Path,
    sync::LazyLock,
};
use tl_core::{FrameId, Pose, Tick};
use tl_residents::{
    stage::{Act, Near, Spot},
    Library, Stages,
};
use tl_sim::{place::Block, scene, Built};
use tl_world::Environment as _;
use tl_world::{cave::Cave, World};

static ALL: LazyLock<(World, Library, Stages)> = LazyLock::new(|| {
    tl_world::set_outposts(true);
    // `STORY_DATA` tries out another `data` folder.
    let data = std::env::var("STORY_DATA").unwrap_or(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data").into());
    let data = Path::new(&data);
    let library = Library::load(data).unwrap_or_else(|e| panic!("{e}"));
    let stages = Stages::load(data, &library).unwrap_or_else(|e| panic!("{e}"));
    (World::current(), library, stages)
});

#[test]
fn every_place_is_in_the_world() {
    let (world, _, stages) = &*ALL;
    assert_eq!(stages.missing(world), Vec::<String>::new());
}

/// A hangar opens only to whoever has a ship of its size in it, so nobody in a story waits in one.
#[test]
fn nobody_in_a_story_waits_in_a_hangar() {
    let wrong: Vec<String> = ALL.2.spots().filter(|(_, s)| matches!(&s.near, Near::Place(p) if p.contains("hangar"))).map(|(what, _)| what).collect();
    assert_eq!(wrong, Vec::<String>::new());
}

/// One step of the search, metres. Longer steps miss a cabin door, which leaves 0.39 m for somebody's middle.
const STEP: f64 = 0.3;
/// Room a person needs round their middle, metres.
const GIRTH: f64 = 0.28;
/// Nobody in a story walks further than this from the middle of a place, metres. The long berth of Corrin Yards is the furthest.
const FAR: i32 = 140;
type Cell = (i32, i32, i32);

fn cell(p: DVec3) -> Cell {
    ((p.x / STEP).round() as i32, (p.y / 0.5).round() as i32, (p.z / STEP).round() as i32)
}

/// The solid boxes of a place with every door open, by the square metres they touch.
struct Walk {
    built: &'static Built,
    /// The rock it stands in, which has the same axes, for the prison mine.
    cave: Option<&'static Cave>,
    boxes: HashMap<(i32, i32), Vec<Block>>,
}

fn square(x: f64, z: f64) -> (i32, i32) {
    (x.floor() as i32, z.floor() as i32)
}

impl Walk {
    fn new(built: &'static Built) -> Self {
        let mut boxes: HashMap<(i32, i32), Vec<Block>> = HashMap::new();
        let doors: Vec<_> = built.place.points.iter().filter(|p| p.moves()).map(|p| p.name.as_str()).collect();
        for b in built.place.colliders.iter().filter(|b| b.point.as_ref().is_none_or(|p| !doors.contains(&p.as_str()))) {
            let turned = |v: DVec3| (b.rot * v).abs();
            let half = turned(DVec3::X * b.half.x) + turned(DVec3::Y * b.half.y) + turned(DVec3::Z * b.half.z) + DVec3::splat(GIRTH);
            let (low, high) = (square(b.at.x - half.x, b.at.z - half.z), square(b.at.x + half.x, b.at.z + half.z));
            for x in low.0.max(-FAR)..=high.0.min(FAR) {
                for z in low.1.max(-FAR)..=high.1.min(FAR) {
                    boxes.entry((x, z)).or_default().push(b.clone());
                }
            }
        }
        let cave = (built.name == "hale_prison").then(|| ALL.0.caves().and_then(|c| c.all().iter().find(|c| c.name == "Hale Mine")).expect("the mine is in the world"));
        Self { built, cave, boxes }
    }
    fn close(&self, at: DVec3) -> &[Block] {
        self.boxes.get(&square(at.x, at.z)).map_or(&[], Vec::as_slice)
    }
    /// The floor under somebody whose feet are at about `at`.
    fn floor(&self, at: DVec3) -> Option<DVec3> {
        let tops = self.close(at).iter().filter_map(|b| b.top(at.x, at.z)).filter(|y| (at.y - 0.6..at.y + 0.5).contains(y));
        // Only round the gate, which is where its staff are: the field is slow to ask.
        let rock = self.cave.filter(|_| at.x < -40.0).and_then(|c| c.floor(at + DVec3::Y * 0.5)).map(|(f, _)| f.y).filter(|y| *y > at.y - 0.6);
        tops.chain(rock).max_by(f64::total_cmp).map(|y| DVec3 { y, ..at })
    }
    fn room(&self, at: DVec3) -> bool {
        [0.85, 1.45].into_iter().all(|h| {
            let p = at + DVec3::Y * h;
            self.cave.is_none_or(|c| c.field(p) < -GIRTH) && self.close(at).iter().all(|b| {
                let here = b.rot.inverse() * (p - b.at);
                here.distance(here.clamp(-b.half, b.half)) > GIRTH
            })
        })
    }
    /// Everywhere someone can walk to from where ships land. Lifts and ladders are taken too.
    fn reach(&self) -> BTreeSet<Cell> {
        let place = &self.built.place;
        let starts = place.spawns.iter().filter(|s| ["arriv", "pad", "ship", "hangar", "flat", "camp", "deck", "guest", "yard", "hall", "inside", "market", "dock"].iter().any(|n| s.name.starts_with(n)));
        let mut next: VecDeque<DVec3> = starts.filter_map(|s| self.floor(s.at)).collect();
        for p in place.points.iter().filter(|p| p.kind == "lift" || p.kind == "ladder") {
            let ends = [p.at, p.at + p.travel, p.origin, p.origin + p.travel];
            next.extend(ends.into_iter().flat_map(|e| [DVec3::ZERO, DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].map(|w| e + w)).filter_map(|p| self.floor(p)));
        }
        // And out by the doors beside a lift, which may stand a shaft's width from its middle.
        for lift in place.points.iter().filter(|p| p.kind == "lift") {
            let stops = [lift.at, lift.at + lift.travel];
            let doors = place.points.iter().filter(|d| d.kind == "door" && stops.iter().any(|s| s.distance(d.at) < 3.0));
            next.extend(doors.flat_map(|d| [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].map(|w| d.at + w)).filter_map(|p| self.floor(p)));
        }
        let mut seen = BTreeSet::new();
        // On the grid, or rounding would make two steps look like one.
        let snap = |p: DVec3| DVec3 { x: (p.x / STEP).round() * STEP, z: (p.z / STEP).round() * STEP, ..p };
        next = next.into_iter().filter_map(|p| self.floor(snap(p))).collect();
        while let Some(at) = next.pop_front() {
            if !self.room(at) || !seen.insert(cell(at)) {
                continue;
            }
            next.extend([DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].into_iter().filter_map(|w| {
                // A foot also crosses the crack under a door.
                let over = || Some(at + w * STEP).filter(|p| self.room(snap(*p))).and_then(|_| self.floor(snap(at + w * 2.0 * STEP)));
                self.floor(snap(at + w * STEP)).or_else(over)
            }).filter(|p| !seen.contains(&cell(*p))));
        }
        seen
    }
}

/// Points to fly through are clear of the ground and of each other, and can be reached in time.
fn gates(world: &World, stages: &Stages, only: &str) -> Vec<String> {
    let mut wrong = Vec::new();
    let from = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    for (story, beats) in &stages.beats {
        for (beat, stage) in beats.iter().filter(|(b, _)| format!("{story}/{b}").contains(only)) {
            let mut last: Option<(Pose, f64)> = None;
            let mut way = 0.0;
            for t in stage.tasks.iter().filter(|t| t.act == Act::Fly) {
                let name = format!("{story}/{beat}: {}", t.text);
                let at = t.spot.pose(world, &from, Tick(0)).expect("checked by the other test");
                let height = tl_sim::ground_under(world, &at, Tick(0)).map_or(f64::INFINITY, |g| g.height);
                if height < 25.0 || t.radius < 25.0 {
                    wrong.push(format!("{name}: {height:.0} m over the ground with a radius of {} m", t.radius));
                }
                if let Some((l, _)) = last.filter(|(l, _)| l.frame == at.frame) {
                    let apart = l.pos.distance(at.pos);
                    way += apart;
                    if apart < t.radius {
                        wrong.push(format!("{name}: only {apart:.0} m from the one before"));
                    }
                }
                last = Some((at, t.radius));
            }
            // A Tern manages 60 m/s on average through gates without being thrown about.
            if let Some(clock) = stage.clock.filter(|c| way / 60.0 > f64::from(*c)) {
                wrong.push(format!("{story}/{beat}: {way:.0} m in {clock} s"));
            }
        }
    }
    wrong
}

/// Set `STAGE` to part of a name, such as `second_place` or `marrow/hull`, to check only that.
#[test]
fn everyone_stands_on_a_floor_and_everything_can_be_walked_to() {
    let (world, library, stages) = &*ALL;
    let only = std::env::var("STAGE").unwrap_or_default();
    let mut spots: Vec<(String, &Spot, f64, bool)> = Vec::new();
    for (who, l) in &stages.looks {
        spots.extend(l.home.iter().map(|s| (format!("people/{who}"), s, 1.6, true)));
    }
    // Behind a counter is near enough.
    spots.extend(library.setting.stands.iter().map(|s| (format!("residents/{}", s.address), &s.spot, 1.5, true)));
    for (story, beats) in &stages.beats {
        for (beat, stage) in beats {
            let name = |what: &str| format!("{story}/{beat}: {what}");
            spots.push((name("spot"), &stage.spot, 1.0, true));
            spots.extend(stage.people.iter().map(|s| (name(&s.who), &s.spot, 1.5, s.how == Default::default())));
            for t in &stage.tasks {
                match &t.act {
                    Act::Go if t.radius < 10.0 => spots.push((name(&t.text), &t.spot, t.radius, true)),
                    Act::Look | Act::Tool(_) => spots.push((name(&t.text), &t.spot, t.radius, false)),
                    Act::Bring { from, .. } => spots.extend([(name(&t.text), &t.spot, 1.5, true), (name("crates"), from, 1.5, true)]),
                    _ => {}
                }
            }
        }
    }
    let mut wrong = gates(world, stages, &only);
    let mut reached: BTreeMap<&str, (Walk, BTreeSet<Cell>)> = BTreeMap::new();
    for (what, spot, reach, floor) in spots.into_iter().filter(|s| s.0.contains(&only)) {
        let Near::Place(place) = &spot.near else {
            wrong.push(format!("{what}: people only walk about in a Place"));
            continue;
        };
        let built = scene().iter().find(|b| b.name == place).expect("checked above");
        let from = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        assert!(spot.pose(world, &from, Tick(0)).is_some());
        let (walk, cells) = reached.entry(built.name).or_insert_with(|| {
            let walk = Walk::new(built);
            let cells = walk.reach();
            (walk, cells)
        });
        let at = DVec3::from(spot.at);
        if floor {
            match walk.floor(at) {
                Some(f) if (f.y - at.y).abs() < 0.12 => {}
                other => wrong.push(format!("{what} at {at}: the floor is at {:?}", other.map(|f| f.y))),
            }
        }
        // Nobody floats off at what they came for.
        let chest = at + DVec3::Y * 0.9;
        let own = world.sample(&built.out(chest, DQuat::IDENTITY), Tick(0)).gravity.length();
        if own < 0.3 && !built.place.volumes("gravity").any(|v| v.holds(chest)) {
            wrong.push(format!("{what} at {at}: there is no weight here"));
        }
        // Within reach of where the feet can be, allowing for something hung at eye height.
        let near = cells.iter().map(|c| DVec3::new(f64::from(c.0) * STEP, f64::from(c.1) * 0.5, f64::from(c.2) * STEP)).map(|p| (p.distance(at), p));
        match near.min_by(|a, b| a.0.total_cmp(&b.0)) {
            Some((d, _)) if d < reach.max(0.6) => {}
            other => wrong.push(format!("{what} at {at}: nobody gets nearer than {other:?} of {} cells", cells.len())),
        }
    }
    assert!(wrong.is_empty(), "\n{}", wrong.join("\n"));
}

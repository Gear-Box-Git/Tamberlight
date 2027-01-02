//! Ways on foot between the spots of every building.

use glam::DVec3;
use std::{collections::BTreeMap, path::Path, time::Instant};
use tl_residents::{stage::Near, ways::Ways, Library};
use tl_sim::place::Nearest;

#[test]
fn people_can_walk_between_spots_and_through_nothing() {
    tl_world::set_outposts(true);
    let library = Library::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    let mut all: BTreeMap<&str, Vec<DVec3>> = BTreeMap::new();
    for s in &library.setting.stands {
        let Near::Place(name) = &s.spot.near else { continue };
        all.entry(name).or_default().push(s.spot.at.into());
    }
    let (mut wrong, mut found, mut asked) = (Vec::new(), 0, 0);
    // The rooms of an outpost have shut doors between them, so its people keep to their rooms. Towns are open, but for
    // Corrin Yards, where the yard, the office, the committee room and the bunkhouses are each behind a gate or a door.
    let small = |name: &str| name == "corrin_yards" || library.setting.home(name).is_some_and(|h| h.residents < 40);
    for (name, stands) in &all {
        let place = &tl_sim::scene().iter().find(|b| b.name == *name).unwrap().place;
        let t = Instant::now();
        let ways = Ways::new(place, stands);
        let (made, mut here, mut tried, mut slow) = (t.elapsed(), 0, 0, 0.0f64);
        for (i, a) in stands.iter().enumerate() {
            // One in three, which is enough to find a fault and quick.
            for b in stands.iter().skip(i + 1).chain(&ways.exits).step_by(3) {
                tried += 1;
                let t = Instant::now();
                let Some(way) = ways.way(*a, *b) else { continue };
                slow = slow.max(t.elapsed().as_secs_f64());
                here += 1;
                assert_eq!((way[0], way[way.len() - 1]), (*a, *b));
                for w in way.windows(2) {
                    let gap = w[0].distance(w[1]);
                    if gap > 1.2 {
                        wrong.push(format!("{name}: a gap of {gap:.2} m at {:.2}", w[0]));
                    }
                    for p in [w[0], w[0].midpoint(w[1])] {
                        let chest = [0.6, 1.1, 1.6].map(|y| p + DVec3::Y * y);
                        let hit = place.colliders.iter().filter(|b| b.at.distance(p) < b.half.length() + 2.0).any(|b| chest.iter().any(|c| matches!(b.nearest(*c), Nearest::Inside { .. })));
                        if hit {
                            wrong.push(format!("{name}: through something at {p:.2}"));
                        }
                    }
                }
            }
        }
        println!("{name}: {here} ways, {} exits, made in {made:.0?}, slowest way {:.0} ms", ways.exits.len(), slow * 1000.0);
        if small(name) {
            // But each of them can at least walk to somebody else, or out.
            for a in stands {
                if !stands.iter().chain(&ways.exits).any(|b| b.distance(*a) > 0.5 && ways.way(*a, *b).is_some()) {
                    wrong.push(format!("{name}: no way from {a:.2}"));
                }
            }
            continue;
        }
        (found, asked) = (found + here, asked + tried);
    }
    println!("{found} of {asked}");
    wrong.dedup();
    assert!(wrong.is_empty(), "{} wrong\n{}", wrong.len(), wrong[..wrong.len().min(30)].join("\n"));
    assert!(found * 10 > asked * 6, "{found} of {asked} found");
}

#[test]
fn named_people_can_walk_to_where_they_spend_the_evening() {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let library = Library::load(&data).unwrap();
    let stages = tl_residents::Stages::load(&data, &library).unwrap();
    let mut known: BTreeMap<&str, Ways> = BTreeMap::new();
    let mut with = 0;
    for (who, l) in &stages.looks {
        let (Some(home), Some(evening)) = (&l.home, &l.evening) else { continue };
        let Near::Place(name) = &home.near else { panic!("{who} lives outdoors") };
        assert_eq!(home.near, evening.near, "{who}");
        let place = &tl_sim::scene().iter().find(|b| b.name == *name).unwrap().place;
        let ways = known.entry(name).or_insert_with(|| {
            let all = library.setting.stands.iter().map(|s| &s.spot).chain(stages.looks.values().flat_map(|l| l.home.iter().chain(&l.evening)));
            Ways::new(place, &all.filter(|s| s.near == home.near).map(|s| s.at.into()).collect::<Vec<_>>())
        });
        assert!(ways.way(home.at.into(), evening.at.into()).is_some(), "{who} cannot get to their evening");
        assert!(tl_residents::crowd::room_at(place, evening.at.into()).is_some(), "no room for {who}");
        let shift = library.characters[who].shift;
        let at = |h: u32| stages.usual(&library, who, h).unwrap();
        assert_eq!((at(shift.start), at(shift.start + shift.hours)), (home, evening));
        with += 1;
    }
    assert!(with >= 5);
}

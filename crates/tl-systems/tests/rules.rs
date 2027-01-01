//! One test for each rule in the SYS part of docs/REQUIREMENTS.md that this crate settles.

use glam::DVec3;
use tl_core::{EntityId, Tick, TICK_DT};
use tl_systems::{
    crew::{fix_first, may_crew},
    damage::wound,
    dock,
    guns::{self, may_use, swing, try_fire, Catalogue, NoFire},
    missiles::{self, Decoy, InFlight},
    spec::{FitError, Gun, Mount},
    state::{FUSES, PATCH_LIMIT},
    *,
};

const WHO: EntityId = EntityId(1);
const MATE: EntityId = EntityId(2);
// Rooms of the Tern, checked below.
const BAY: usize = 0;
const HOLD: usize = 1;
const GALLEY: usize = 7;
const COCKPIT: usize = 10;
const SHIP: EntityId = EntityId(100);

fn run(s: &mut Systems, spec: &SystemsSpec, out: &Outside, seconds: f64) -> Vec<Event> {
    let mut events = Vec::new();
    for _ in 0..(seconds / TICK_DT) as usize {
        step(s, spec, out, TICK_DT, &mut events);
    }
    events
}

fn space(s: &mut Systems, spec: &SystemsSpec, seconds: f64) -> Vec<Event> {
    run(s, spec, &Outside::default(), seconds)
}

fn seat(s: &mut Systems, spec: &SystemsSpec, who: EntityId, role: Role) {
    let i = spec.seats.iter().position(|x| x.role == role).expect("has the seat");
    s.board(who, spec.seats[i].room);
    s.moved(who, spec.seats[i].room);
    order(s, spec, who, Order::Sit(i)).unwrap();
}

/// Puts somebody in the right room and has them finish a job.
fn do_job(s: &mut Systems, spec: &SystemsSpec, job: Job) -> Result<(), No> {
    s.board(WHO, 0);
    s.moved(WHO, job.room(spec).unwrap_or(0));
    order(s, spec, WHO, Order::Start(job))?;
    space(s, spec, job.seconds() + 0.1);
    Ok(())
}

fn shot(at: DVec3, damage: f64, kind: Damage) -> Hit {
    Hit { at, dir: -at.normalize(), damage, kind, weak_spots: false }
}

#[test]
fn a_ship_left_alone_stays_healthy() {
    for spec in SystemsSpec::builtin() {
        for preset in [Preset::Fight, Preset::Run, Preset::Work, Preset::Hide] {
            let mut s = Systems::new(&spec, 1);
            s.use_preset(&spec, preset);
            let events = space(&mut s, &spec, 150.0);
            assert!(events.is_empty(), "{} on {preset:?}: {events:?}", spec.name);
            assert_eq!(s.status(&spec), Status::Working);
        }
        let c = Systems::new(&spec, 1).condition(&spec);
        assert!((0.85..=1.2).contains(&c.main), "{}: {c:?}", spec.name);
        assert!(c.drive_ready && !c.engines_dead);
        assert_eq!(c.side_drag, [0.0; 2]);
    }
}

#[test]
fn every_hull_has_a_layout_that_fits_its_flight_data() {
    let ships = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data/ships");
    let mut names: Vec<String> = std::fs::read_dir(ships.clone())
        .unwrap()
        .filter_map(|f| Some(f.unwrap().file_name().to_str()?.strip_suffix(".ron")?.to_string()))
        .collect();
    names.sort();
    let mut have: Vec<&str> = spec::HULLS.iter().map(|h| h.0).collect();
    have.sort();
    assert_eq!(names, have);
    for n in have {
        let spec = SystemsSpec::named(n).unwrap();
        let text = std::fs::read_to_string(ships.join(format!("{n}.ron"))).unwrap();
        let size = text.split("size: (").nth(1).unwrap().split(',').next().unwrap();
        let length: f64 = size.parse().unwrap();
        assert!((spec.half.z * 2.0 - length).abs() <= 0.02 * length, "{n}: {} against {length}", spec.half.z * 2.0);
        for r in &spec.rooms {
            assert!((r.at.abs() + r.half).cmple(spec.half + 1.0).all(), "{n}: {} sticks out", r.name);
        }
        for b in &spec.bays {
            let r = &spec.rooms[b.room];
            assert!((b.at - r.at).abs().cmple(r.half + 0.6).all(), "{n}: {:?} is not in {}", b.part, r.name);
        }
    }
}

#[test]
fn the_terns_rooms_are_the_ones_these_tests_name() {
    let spec = SystemsSpec::tern();
    let names = [BAY, HOLD, GALLEY, COCKPIT].map(|i| spec.rooms[i].name.as_str());
    assert_eq!(names, ["engineer", "hold", "galley", "cockpit"]);
}

#[test]
fn guns_and_shields_stay_out_while_a_ship_is_dark() {
    let spec = SystemsSpec::mastiff();
    let mut s = Systems::new(&spec, 1);
    s.use_preset(&spec, Preset::Fight);
    seat(&mut s, &spec, WHO, Role::Pilot);
    let dark = |left| Outside { dark: left, ..Outside::default() };
    run(&mut s, &spec, &dark(8.0), 1.0);
    let bow = shot(DVec3::NEG_Z * 17.0, 20.0, Damage::Beam);
    let before = s.shield.sides.clone();
    let res = hit(&mut s, &spec, &bow, &mut Vec::new());
    assert!(res.shield == 0.0 && res.plate > 0.0, "{res:?}");
    assert_eq!(s.shield.sides, before, "the shield is out, not worn down");
    assert_eq!(try_fire(&mut s, &spec, SHIP, Some(WHO), 0, Tick(1)), Err(NoFire::NoPower));
    assert!(!swing(&mut s, &spec, 0, DVec3::NEG_Z, TICK_DT));
    assert!(!missiles::launch_rack(&mut s, 0) && !missiles::launch_tube(&mut s, 0));
    assert!(s.tubes[0].loaded, "a refused launch wastes nothing");
    assert_eq!(s.racks[0], spec.racks[0].count);

    run(&mut s, &spec, &dark(0.0), 0.1);
    assert!(try_fire(&mut s, &spec, SHIP, Some(WHO), 0, Tick(2)).is_ok());
    assert!(missiles::launch_rack(&mut s, 0));
    assert_eq!(hit(&mut s, &spec, &bow, &mut Vec::new()).shield, 20.0);
}

#[test]
fn the_wick_shares_the_long_drives_bay() {
    // No ninth part: whatever stops the long drive stops the Wick, through `drive_ready`.
    let spec = SystemsSpec::named("conger").unwrap();
    let ready = |f: fn(&mut Systems)| {
        let mut s = Systems::new(&spec, 1);
        f(&mut s);
        s.condition(&spec).drive_ready
    };
    assert!(ready(|_| {}));
    assert!(!ready(|s| s.part_mut(PartKind::LongDrive).health = 0.2));
    assert!(!ready(|s| s.part_mut(PartKind::LongDrive).fuses = 0));
    assert!(!ready(|s| s.blocks[Consumer::LongDrive as usize] = 0));
}

#[test]
fn air_and_smoke_pass_where_there_is_no_door() {
    let spec = SystemsSpec::tern();
    let &(low, up) = spec.passages.first().expect("the stair");
    let mut s = Systems::new(&spec, 1);
    s.rooms[low].venting = true;
    space(&mut s, &spec, 20.0);
    assert!(s.rooms[up].air < 0.7, "{}", s.rooms[up].air);
    assert!(s.rooms[BAY].air > 0.95);
}

#[test]
fn sys_002_oversize_parts_are_refused() {
    let mut spec = SystemsSpec::tern();
    spec.bays[0].fitted.size = spec.bays[0].size + 1;
    assert!(matches!(spec.check(Catalogue::builtin()), Err(FitError::TooBig { .. })));
    // A smaller one fits, and does about a third of the work.
    spec.bays[0].fitted.size = spec.bays[0].size - 1;
    spec.check(Catalogue::builtin()).unwrap();
    let ratio = Systems::new(&spec, 1).supply(&spec) / Systems::new(&SystemsSpec::tern(), 1).supply(&SystemsSpec::tern());
    assert!((ratio - 1.0 / 3.0).abs() < 1e-9);
}

#[test]
fn sys_003_the_maker_is_the_type() {
    let part = |maker| Part { maker, grade: Grade::C, size: 2 }.traits();
    let all = [
        Maker::Harrow,
        Maker::Ostrell,
        Maker::Reefwright,
        Maker::Dray,
        Maker::Calloway,
        Maker::Halloran,
        Maker::Patchwork,
    ];
    for m in all.map(part) {
        assert!(part(Maker::Ostrell).toughness >= m.toughness);
        assert!(part(Maker::Halloran).output >= m.output && part(Maker::Halloran).heat >= m.heat);
        assert!(part(Maker::Reefwright).noise <= m.noise);
        assert!(part(Maker::Harrow).mass >= m.mass);
        assert!(part(Maker::Patchwork).price <= m.price);
    }
}

#[test]
fn sys_004_every_kind_and_shape_of_gun_exists() {
    use guns::Shape::*;
    let cat = Catalogue::builtin();
    for shape in [Cannon, Rotary, Scatter, Rail, Cutter] {
        assert!(cat.guns.iter().any(|g| g.shape == shape), "{shape:?}");
    }
    for kind in [Damage::Shell, Damage::Beam, Damage::Stunner] {
        assert!(cat.guns.iter().any(|g| g.kind == kind), "{kind:?}");
    }
    for g in &cat.guns {
        assert_eq!(g.kind == Damage::Shell, g.rounds > 0, "{}: only shell guns count rounds", g.name);
        assert!(g.sizes.0 >= 1 && g.sizes.1 <= 8 && g.sizes.0 <= g.sizes.1);
    }
}

#[test]
fn sys_005_swivels_cost_one_size_and_turrets_two() {
    for size in 1..=8u8 {
        for (mount, cost) in [(Mount::Fixed, 0), (Mount::Swivel, 1), (Mount::Remote, 2), (Mount::Crewed(1), 2)] {
            for gun in 1..=6u8 {
                let mut spec = SystemsSpec::stoat_crew();
                let h = &mut spec.hardpoints[0];
                (h.mount, h.size) = (mount, size);
                h.fitted = Some(Gun { model: "Pike Single".into(), size: gun });
                let fits = spec.check(Catalogue::builtin()).is_ok();
                assert_eq!(fits, gun + cost <= size, "size {gun} on a size {size} {mount:?}");
            }
        }
    }
}

#[test]
fn sys_006_each_lock_has_its_own_counter() {
    let spec = SystemsSpec::stoat();
    let cat = Catalogue::builtin();
    for m in &cat.missiles {
        let mut s = Systems::new(&spec, 9);
        s.decoys = [1000; 3];
        let mut fooled = |d| (0..1000).filter(|_| missiles::decoy(&mut s, &spec, d, m)).count();
        for d in [Decoy::Flare, Decoy::Chaff, Decoy::Blinder] {
            let n = fooled(d);
            assert!(if d == m.lock.answer() { n > 380 } else { n < 90 }, "{} against {d:?}: {n}", m.name);
        }
    }
    // Going quiet makes the ship harder to lock.
    let mut s = Systems::new(&spec, 1);
    let loud = s.signature(&spec, 1.0, 1.0);
    s.use_preset(&spec, Preset::Hide);
    space(&mut s, &spec, 30.0);
    let quiet = s.signature(&spec, 0.0, 0.0);
    let ember = cat.missile("Ember").unwrap();
    assert!(missiles::lock_rate(ember, &loud, 1500.0) > 0.0);
    assert_eq!(missiles::lock_rate(ember, &quiet, 1500.0), 0.0);
    assert!(quiet.radar < loud.radar);
}

#[test]
fn sys_006_missiles_chase_and_torpedoes_are_slow() {
    let cat = Catalogue::builtin();
    let fastest = cat.missiles.iter().filter(|m| m.torpedo).map(|m| m.speed).fold(0.0, f64::max);
    for m in &cat.missiles {
        assert!(m.torpedo || m.speed > 2.0 * fastest);
        let mut f = InFlight {
            model: m.name.clone(),
            from: SHIP,
            target: Some(WHO),
            pos: DVec3::ZERO,
            vel: DVec3::NEG_Z * 50.0,
            base: DVec3::ZERO,
            hp: m.hp,
            left: m.burn,
        };
        let (mut pos, vel) = (DVec3::new(400.0, 0.0, -1500.0), DVec3::new(0.0, 40.0, 0.0));
        let hit = (0..(m.burn / TICK_DT) as usize).any(|_| {
            pos += vel * TICK_DT;
            missiles::fly(&mut f, m, Some((pos, vel)), 5.0, TICK_DT)
        });
        assert!(hit, "{} missed a ship that did nothing", m.name);
    }
}

#[test]
fn sys_006_torpedoes_are_loaded_by_hand() {
    let spec = SystemsSpec::mastiff();
    let mut s = Systems::new(&spec, 1);
    assert!(missiles::launch_tube(&mut s, 0));
    assert!(!missiles::launch_tube(&mut s, 0));
    space(&mut s, &spec, 60.0);
    assert!(!s.tubes[0].loaded, "nobody loaded it");
    do_job(&mut s, &spec, Job::LoadTube(0)).unwrap();
    assert!(missiles::launch_tube(&mut s, 0));
    assert_eq!(s.tubes[0].spares, spec.tubes[0].spares - 1);
}

#[test]
fn sys_007_turrets_sleep_until_somebody_sits_there() {
    let spec = SystemsSpec::mastiff();
    let of = |m: fn(&Mount) -> bool| spec.hardpoints.iter().position(|h| m(&h.mount)).unwrap();
    let crewed = of(|m| matches!(m, Mount::Crewed(_)));
    let remote = of(|m| *m == Mount::Remote);
    let guard = of(|m| *m == Mount::PointDefence);
    let mut s = Systems::new(&spec, 1);
    s.use_preset(&spec, Preset::Fight);
    seat(&mut s, &spec, WHO, Role::Pilot);
    assert_eq!(may_use(&s, &spec, WHO, 0), Ok(()));
    assert_eq!(may_use(&s, &spec, WHO, crewed), Err(NoFire::Unmanned));
    assert_eq!(may_use(&s, &spec, WHO, remote), Err(NoFire::Unmanned));
    assert_eq!(try_fire(&mut s, &spec, SHIP, None, guard, Tick(1)), Err(NoFire::Unmanned));
    assert_eq!(order(&mut s, &spec, WHO, Order::Turret(Some(remote))), Err(No::WrongStation));

    seat(&mut s, &spec, MATE, Role::Gunner);
    assert_eq!(may_use(&s, &spec, MATE, crewed), Ok(()));
    assert_eq!(may_use(&s, &spec, WHO, crewed), Err(NoFire::NotYours));
    assert!(try_fire(&mut s, &spec, SHIP, None, guard, Tick(1)).is_ok());
    // One pair of hands, one turret.
    assert_eq!(order(&mut s, &spec, MATE, Order::Turret(Some(remote))), Err(No::WrongStation));
    seat(&mut s, &spec, EntityId(3), Role::Scanner);
    order(&mut s, &spec, EntityId(3), Order::Turret(Some(remote))).unwrap();
    assert_eq!(may_use(&s, &spec, EntityId(3), remote), Ok(()));

    // Knocking the gunner out silences the gun.
    s.person_mut(MATE).unwrap().able = false;
    assert_eq!(may_use(&s, &spec, MATE, crewed), Err(NoFire::Unmanned));
}

#[test]
fn sys_008_shifting_shields_makes_nothing() {
    let spec = SystemsSpec::mastiff();
    assert_eq!(spec.shield.sides, 4);
    assert_eq!(SystemsSpec::stoat().shield.sides, 2);
    let mut s = Systems::new(&spec, 1);
    let total = |s: &Systems| s.shield.sides.iter().sum::<f64>();
    let before = total(&s);
    for (from, to, amount) in [(1, 0, 500.0), (1, 0, 1e9), (2, 0, 300.0), (0, 1, -50.0), (0, 0, 10.0), (9, 0, 1.0), (3, 2, f64::NAN)] {
        s.shift_shield(&spec, from, to, amount);
        assert!((total(&s) - before).abs() < 1e-6);
        assert!(s.shield.sides.iter().all(|&x| (0.0..=spec.shield.strength * 1.6 + 1e-6).contains(&x)));
    }
    assert!(s.shield.sides[0] > spec.shield.strength * 1.5);
}

/// "shields dont seem to regenerate": on everyday power they sank to 60% by themselves and stayed there.
#[test]
fn sys_008_shields_come_back_whole_on_every_ship_and_every_power_that_feeds_them() {
    for spec in SystemsSpec::builtin() {
        for preset in [Preset::Fight, Preset::Run, Preset::Work] {
            let what = format!("{} {preset:?}", spec.name);
            let mut s = Systems::new(&spec, 1);
            s.use_preset(&spec, preset);
            run(&mut s, &spec, &Outside::default(), 60.0);
            assert!(s.shield.sides.iter().all(|x| *x > spec.shield.strength * 0.99), "{what}: sinks by itself to {:?}", s.shield.sides);
            hit(&mut s, &spec, &shot(DVec3::NEG_Z * spec.half.z, spec.shield.strength, Damage::Beam), &mut Vec::new());
            assert_eq!(s.shield.sides[0], 0.0);
            let ShieldNow::Down { seconds } = s.shield_now(&spec, 0) else { panic!("{what}") };
            run(&mut s, &spec, &Outside::default(), seconds + 1.0);
            let ShieldNow::Charging { seconds } = s.shield_now(&spec, 0) else { panic!("{what}") };
            assert!(seconds < 90.0, "{what}: {seconds} s to fill");
            run(&mut s, &spec, &Outside::default(), seconds + 2.0);
            assert_eq!(s.shield_now(&spec, 0), ShieldNow::Full, "{what}");
        }
    }
}

#[test]
fn sys_008_a_shield_that_stays_low_says_why() {
    let spec = SystemsSpec::tern();
    let after = |f: fn(&mut Systems), dark| {
        let mut s = Systems::new(&spec, 1);
        s.shield.sides[0] = 10.0;
        f(&mut s);
        run(&mut s, &spec, &Outside { dark, ..Outside::default() }, 120.0);
        s.shield_now(&spec, 0)
    };
    assert_eq!(after(|_| {}, 0.0), ShieldNow::Full);
    assert_eq!(after(|_| {}, 500.0), ShieldNow::Out(ShieldOut::Dark));
    assert_eq!(after(|s| s.part_mut(PartKind::Shield).health = 0.0, 0.0), ShieldNow::Out(ShieldOut::Broken));
    assert_eq!(after(|s| s.part_mut(PartKind::Shield).fuses = 0, 0.0), ShieldNow::Out(ShieldOut::NoFuses));
    assert_eq!(after(|s| s.part_mut(PartKind::Reactor).health = 0.0, 0.0), ShieldNow::Out(ShieldOut::NoReactor));
    assert_eq!(after(|s| s.blocks[Consumer::Shield as usize] = 0, 0.0), ShieldNow::Out(ShieldOut::NoBlocks));
    assert_eq!(after(|s| s.part_mut(PartKind::Shield).health = 0.5, 0.0), ShieldNow::Held);
    assert_eq!(after(|s| s.part_mut(PartKind::Shield).fuses = 0x0F, 0.0), ShieldNow::Held);
}

#[test]
fn sys_008_shots_meet_the_side_they_come_from() {
    let spec = SystemsSpec::mastiff();
    let from = [DVec3::NEG_Z * 17.0, DVec3::Z * 17.0, DVec3::NEG_X * 10.0, DVec3::X * 10.0];
    for (side, at) in from.into_iter().enumerate() {
        let mut s = Systems::new(&spec, 1);
        let res = hit(&mut s, &spec, &shot(at, 100.0, Damage::Beam), &mut Vec::new());
        assert_eq!(res, HitResult { shield: 100.0, plate: 0.0, hull: 0.0 });
        let mut want = vec![spec.shield.strength; 4];
        want[side] -= 100.0;
        assert_eq!(s.shield.sides, want);
    }
}

#[test]
fn sys_009_plates_are_lost_one_by_one_and_drag_on_that_side() {
    let spec = SystemsSpec::stoat();
    let mut s = Systems::new(&spec, 1);
    s.shield.sides = vec![0.0; 2];
    let i = spec.plates.iter().position(|p| p.name == "left bow").unwrap();
    let mut events = Vec::new();
    let first = hit(&mut s, &spec, &shot(spec.plates[i].at, 20.0, Damage::Shell), &mut events);
    assert!(first.plate > 0.0 && first.hull < 20.0);
    while s.plates[i] > 0.0 {
        hit(&mut s, &spec, &shot(spec.plates[i].at, 20.0, Damage::Shell), &mut events);
    }
    assert_eq!(events.iter().filter(|e| **e == Event::PlateLost { plate: i }).count(), 1);
    let bare = hit(&mut s, &spec, &shot(spec.plates[i].at, 20.0, Damage::Shell), &mut events);
    assert_eq!(bare.plate, 0.0);
    let [left, right] = s.condition(&spec).side_drag;
    assert!(left > 0.0 && right == 0.0, "{left} {right}");
}

#[test]
fn sys_010_power_comes_in_blocks() {
    let spec = SystemsSpec::tern();
    assert_eq!(spec.power.blocks, 24);
    let mut s = Systems::new(&spec, 1);
    seat(&mut s, &spec, WHO, Role::Pilot);
    seat(&mut s, &spec, MATE, Role::Engineer);
    for p in [Preset::Fight, Preset::Run, Preset::Work, Preset::Hide] {
        order(&mut s, &spec, WHO, Order::Preset(p)).unwrap();
        assert_eq!(s.blocks, spec.power.preset(p));
    }
    order(&mut s, &spec, WHO, Order::Preset(Preset::Work)).unwrap();
    let before = s.blocks;
    let one = Order::MoveBlock { from: Some(Consumer::Engines), to: Some(Consumer::Cooling) };
    assert_eq!(order(&mut s, &spec, WHO, one), Err(No::WrongStation));
    order(&mut s, &spec, MATE, one).unwrap();
    assert_eq!(s.blocks[2], before[2] - 1);
    assert_eq!(s.blocks[5], before[5] + 1);
    // Nobody can ask for more than there is.
    while order(&mut s, &spec, MATE, Order::MoveBlock { from: None, to: Some(Consumer::Guns) }).is_ok() {}
    while order(&mut s, &spec, MATE, Order::MoveBlock { from: None, to: Some(Consumer::Shield) }).is_ok() {}
    let used: u32 = s.blocks.iter().map(|&b| b as u32).sum();
    assert!(used <= s.limit(&spec));
    // A seat without its own engineer gives the pilot those controls.
    let solo = SystemsSpec::stoat();
    let mut s = Systems::new(&solo, 1);
    seat(&mut s, &solo, WHO, Role::Pilot);
    order(&mut s, &solo, WHO, one).unwrap();
}

#[test]
fn sys_010_used_blocks_make_heat() {
    let spec = SystemsSpec::tern();
    let hot = |preset| {
        let mut s = Systems::new(&spec, 1);
        s.use_preset(&spec, preset);
        space(&mut s, &spec, 200.0);
        s.part(PartKind::Reactor).temp
    };
    assert!(hot(Preset::Fight) > hot(Preset::Hide) + 20.0);
    // With the panels shut, as on the way down, everything runs hotter.
    let mut s = Systems::new(&spec, 1);
    s.use_preset(&spec, Preset::Work);
    run(&mut s, &spec, &Outside { panels: 0.0, ..Outside::default() }, 200.0);
    assert!(s.part(PartKind::Reactor).temp > hot(Preset::Work) + 10.0);
}

/// The way down to a moon and a long stand on its pad, with the heat panels shut all the while.
#[test]
fn sys_010_no_fuse_blows_on_the_way_down_or_on_the_pad() {
    for (name, _) in spec::HULLS {
        let spec = SystemsSpec::named(name).unwrap();
        let flight = std::fs::read_to_string(format!("{}/../../data/ships/{name}.ron", env!("CARGO_MANIFEST_DIR"))).unwrap();
        let limit: f64 = flight.split("heat: (").nth(1).and_then(|t| t.split("limit: ").nth(1)).unwrap().split([',', ')']).next().unwrap().parse().unwrap();
        for seed in 0..3 {
            let mut s = Systems::new(&spec, seed);
            for (skin_temp, seconds) in [(420.0, 200.0), (limit * 0.85, 80.0), (420.0, 400.0)] {
                let events = run(&mut s, &spec, &Outside { panels: 0.0, air: 1.0, skin_temp, ..Outside::default() }, seconds);
                assert!(events.is_empty(), "{name} at {skin_temp} K: {events:?}");
                // The screens warn from 0.85.
                let heat = tl_systems::heat_share(&s);
                assert!(skin_temp > 1000.0 || (0.2..0.82).contains(&heat), "{name} stands at {heat}");
            }
        }
    }
}

#[test]
fn sys_011_the_engineer_sees_what_to_fix_first_and_how_far() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    assert!(fix_first(&s, &spec, COCKPIT).is_empty());
    s.part_mut(PartKind::Scanner).health = 0.4;
    s.part_mut(PartKind::Engines).health = 0.0;
    s.part_mut(PartKind::Cooler).fuses = 0b0011_1111;
    let list = fix_first(&s, &spec, COCKPIT);
    assert_eq!(list[0].job, Job::PatchPart(PartKind::Engines));
    assert!(list.iter().any(|f| f.job == Job::SwapFuse(PartKind::Cooler)));
    assert!(list[0].distance > 15.0, "the engineer's bay is at the far end: {}", list[0].distance);
}

#[test]
fn sys_012_dead_fuses_cut_power_and_spares_bring_it_back() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    let full = s.power(&spec, Consumer::Shield);
    s.part_mut(PartKind::Shield).fuses = 0b1010_1010;
    assert_eq!(s.part(PartKind::Shield).good_fuses(), FUSES / 2);
    assert!((s.power(&spec, Consumer::Shield) - full / 2.0).abs() < 1e-9);
    let spares = s.stores.fuses;
    for _ in 0..4 {
        do_job(&mut s, &spec, Job::SwapFuse(PartKind::Shield)).unwrap();
    }
    assert_eq!(s.power(&spec, Consumer::Shield), full);
    assert_eq!(s.stores.fuses, spares - 4);
    assert_eq!(do_job(&mut s, &spec, Job::SwapFuse(PartKind::Shield)), Err(No::NothingToDo));
    s.part_mut(PartKind::Shield).fuses = 0;
    s.stores.fuses = 0;
    assert_eq!(do_job(&mut s, &spec, Job::SwapFuse(PartKind::Shield)), Err(No::NoSupplies));
}

#[test]
fn sys_013_fire_grows_smokes_and_dies_without_air() {
    let spec = SystemsSpec::tern();
    let burning = || {
        let mut s = Systems::new(&spec, 3);
        s.rooms[BAY].fire = 0.2;
        s
    };
    let mut left = burning();
    space(&mut left, &spec, 60.0);
    assert!(left.rooms[BAY].fire > 0.5 && left.rooms[BAY].smoke > 0.3);
    assert!(left.part(PartKind::Reactor).health < 1.0, "it damages what is in the room");

    let mut vented = burning();
    vented.rooms[BAY].venting = true;
    let events = space(&mut vented, &spec, 20.0);
    assert!(events.contains(&Event::FireOut { room: BAY }));
    assert!(vented.hazard(BAY).airless, "and nobody can breathe in there");
    assert!(!vented.hazard(HOLD).airless, "the shut door holds");
    vented.rooms[BAY].venting = false;
    space(&mut vented, &spec, 120.0);
    assert!(!vented.hazard(BAY).airless, "the air plant fills it again");

    let mut fought = burning();
    fought.board(WHO, BAY);
    order(&mut fought, &spec, WHO, Order::Start(Job::Extinguish)).unwrap();
    space(&mut fought, &spec, 5.0);
    assert_eq!(fought.rooms[BAY].fire, 0.0);
}

#[test]
fn sys_013_shut_doors_slow_the_spread() {
    let spec = SystemsSpec::tern();
    let spread = |open: bool| {
        (0..40)
            .filter(|&seed| {
                let mut s = Systems::new(&spec, seed);
                s.doors = vec![open; spec.doors.len()];
                s.rooms[BAY].fire = 0.5;
                space(&mut s, &spec, 40.0).iter().any(|e| matches!(e, Event::FireStarted { .. }))
            })
            .count()
    };
    let (shut, open) = (spread(false), spread(true));
    assert!(open > 30 && shut < 20, "shut {shut}, open {open}");
}

#[test]
fn sys_014_patches_are_partial_and_only_a_dock_clears_them() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    s.part_mut(PartKind::Cooler).health = 0.0;
    do_job(&mut s, &spec, Job::PatchPart(PartKind::Cooler)).unwrap();
    let p = *s.part(PartKind::Cooler);
    assert_eq!((p.health, p.patched), (PATCH_LIMIT, true));

    // Runs hotter than an unpatched one just as worn.
    let heat = |patched| {
        let mut s = Systems::new(&spec, 1);
        s.part_mut(PartKind::Engines).patched = patched;
        space(&mut s, &spec, 200.0);
        s.part(PartKind::Engines).temp
    };
    assert!(heat(true) > heat(false) + 10.0);

    // Breaks again: hands cannot help.
    s.part_mut(PartKind::Cooler).health = 0.01;
    s.rooms[BAY].fire = 1.0;
    space(&mut s, &spec, 3.0);
    s.rooms[BAY].fire = 0.0;
    assert_eq!(s.part(PartKind::Cooler).health, 0.0);
    assert_eq!(do_job(&mut s, &spec, Job::PatchPart(PartKind::Cooler)), Err(No::NeedsDock));

    let bill = dock::quote(&s, &spec);
    assert!(bill.price > 0 && bill.seconds > 0);
    assert!(dock::repair(&mut s, &spec));
    assert_eq!(*s.part(PartKind::Cooler), state::PartState::new(spec.bay(PartKind::Cooler).fitted));
    assert_eq!(dock::quote(&s, &spec), dock::Quote::default());
    assert!(s.person(WHO).is_some(), "people stay aboard");
}

#[test]
fn sys_015_overheating_takes_fuses_then_parts_then_starts_fires() {
    for spec in SystemsSpec::builtin() {
        let mut burned = 0;
        for seed in 0..20 {
            let mut s = Systems::new(&spec, seed);
            s.use_preset(&spec, Preset::Fight);
            s.part_mut(PartKind::Cooler).health = 0.0;
            // Coming down with the panels shut and a glowing hull, and nobody doing anything.
            let out = Outside { panels: 0.0, skin_temp: 1500.0, ..Outside::default() };
            let events = run(&mut s, &spec, &out, 400.0);
            let first = |f: fn(&Event) -> bool| events.iter().position(f).unwrap_or(usize::MAX);
            let fuse = first(|e| matches!(e, Event::FuseBlew(_)));
            let part = first(|e| matches!(e, Event::PartHurt(_) | Event::PartDied(_)));
            let fire = first(|e| matches!(e, Event::FireStarted { .. }));
            assert!(fuse < part && part <= fire, "{}: {fuse} {part} {fire}", spec.name);
            burned += (fire != usize::MAX) as u32;
        }
        assert!(burned >= 12, "{} caught fire {burned} times in 20", spec.name);
    }
}

#[test]
fn a_bad_day_aboard() {
    // The chain the artifact describes: cooler breaks, bay runs hot, fuses blow, and hands undo it.
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 5);
    s.use_preset(&spec, Preset::Fight);
    space(&mut s, &spec, 60.0);
    s.part_mut(PartKind::Cooler).health = 0.0;
    let events = space(&mut s, &spec, 45.0);
    assert!(events.iter().any(|e| matches!(e, Event::FuseBlew(_))), "{events:?}");
    do_job(&mut s, &spec, Job::PatchPart(PartKind::Cooler)).unwrap();
    s.use_preset(&spec, Preset::Hide);
    space(&mut s, &spec, 60.0);
    for k in PartKind::ALL {
        while s.part(k).fuses != 0xFF && s.stores.fuses > 0 {
            do_job(&mut s, &spec, Job::SwapFuse(k)).unwrap();
        }
    }
    assert!(s.parts.iter().all(|p| p.temp < 400.0));
    assert_eq!(s.status(&spec), Status::Working);
}

#[test]
fn sys_016_ordinary_fire_disables_before_it_destroys() {
    let spec = SystemsSpec::stoat();
    let mut s = Systems::new(&spec, 1);
    s.shield.sides = vec![0.0; 2];
    wound(&mut s, &spec, spec.hull + 50.0);
    assert_eq!(s.status(&spec), Status::Disabled);
    assert!(s.condition(&spec).engines_dead);
    wound(&mut s, &spec, spec.structure + 1.0);
    assert_eq!(s.status(&spec), Status::Destroyed);
    assert!(!dock::repair(&mut s, &spec), "that is for insurance");
    // Only something like a torpedo does both at once.
    let mut s = Systems::new(&spec, 1);
    wound(&mut s, &spec, spec.hull + spec.structure * 2.0);
    assert_eq!(s.status(&spec), Status::Destroyed);
}

#[test]
fn a_dead_ship_can_be_brought_back_to_limp_home() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    wound(&mut s, &spec, spec.hull);
    s.board(WHO, BAY);
    order(&mut s, &spec, WHO, Order::Start(Job::BraceHull)).unwrap();
    let events = space(&mut s, &spec, 50.0);
    assert!(events.contains(&Event::Revived));
    assert_eq!(s.status(&spec), Status::Working);
}

#[test]
fn a_runaway_reactor_can_be_stopped() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    s.runaway = Some(25.0);
    do_job(&mut s, &spec, Job::StopReactor).unwrap();
    space(&mut s, &spec, 60.0);
    assert_eq!(s.status(&spec), Status::Working);
    s.runaway = Some(25.0);
    assert!(space(&mut s, &spec, 26.0).contains(&Event::Exploded));
}

#[test]
fn sys_018_no_computer_run_crew_on_player_ships() {
    assert!(!may_crew(true, true));
    assert!(may_crew(true, false) && may_crew(false, true) && may_crew(false, false));
}

#[test]
fn sys_021_an_engineer_stretches_fuel_and_power() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    let alone = (s.condition(&spec).fuel_use, s.limit(&spec));
    seat(&mut s, &spec, WHO, Role::Engineer);
    let with = (s.condition(&spec).fuel_use, s.limit(&spec));
    assert!(with.0 < alone.0 && with.1 > alone.1);
    order(&mut s, &spec, WHO, Order::Trim(DVec3::splat(99.0))).unwrap();
    assert!(s.trim.length() < 1.0);
    assert_eq!(order(&mut s, &spec, WHO, Order::Trim(DVec3::NAN)), Err(No::NoSuchThing));
}

#[test]
fn sys_022_a_scanner_sees_further_and_jams_better() {
    let spec = SystemsSpec::mastiff();
    let mut s = Systems::new(&spec, 1);
    let other = Systems::new(&SystemsSpec::stoat(), 1).signature(&SystemsSpec::stoat(), 0.5, 1.0);
    let m = Catalogue::builtin().missile("Tally").unwrap();
    let alone = (s.sight(&spec, &other), missiles::decoy_chance(&s, &spec, Decoy::Chaff, m));
    seat(&mut s, &spec, WHO, Role::Scanner);
    let with = (s.sight(&spec, &other), missiles::decoy_chance(&s, &spec, Decoy::Chaff, m));
    assert!(with.0 > 1.4 * alone.0 && with.1 > alone.1 + 0.2);
}

#[test]
fn people_can_only_use_what_is_in_front_of_them() {
    let spec = SystemsSpec::tern();
    let mut s = Systems::new(&spec, 1);
    assert_eq!(order(&mut s, &spec, WHO, Order::Stand), Err(No::NotAboard));
    s.board(WHO, GALLEY);
    let pilot = spec.seats.iter().position(|x| x.role == Role::Pilot).unwrap();
    assert_eq!(order(&mut s, &spec, WHO, Order::Sit(pilot)), Err(No::WrongRoom));
    assert_eq!(order(&mut s, &spec, WHO, Order::Sit(77)), Err(No::NoSuchThing));
    assert_eq!(order(&mut s, &spec, WHO, Order::Preset(Preset::Run)), Err(No::WrongStation));
    s.part_mut(PartKind::Cooler).health = 0.1;
    assert_eq!(order(&mut s, &spec, WHO, Order::Start(Job::PatchPart(PartKind::Cooler))), Err(No::WrongRoom));
    // The pilot has to leave the seat to mend anything.
    seat(&mut s, &spec, WHO, Role::Pilot);
    let cockpit = s.person(WHO).unwrap().room;
    s.rooms[cockpit].fire = 0.1;
    assert_eq!(order(&mut s, &spec, WHO, Order::Start(Job::Extinguish)), Err(No::SittingDown));
    s.board(MATE, s.person(WHO).unwrap().room);
    assert_eq!(order(&mut s, &spec, MATE, Order::Sit(pilot)), Err(No::Taken));
    // Walking off drops the work.
    s.moved(MATE, BAY);
    order(&mut s, &spec, MATE, Order::Start(Job::PatchPart(PartKind::Cooler))).unwrap();
    s.moved(MATE, HOLD);
    space(&mut s, &spec, 20.0);
    assert!(s.part(PartKind::Cooler).health < 0.2);
}

#[test]
fn net_003_a_burst_is_one_message_that_everybody_draws_alike() {
    let spec = SystemsSpec::stoat();
    let mut s = Systems::new(&spec, 1);
    s.use_preset(&spec, Preset::Fight);
    seat(&mut s, &spec, WHO, Role::Pilot);
    let gun = guns::stats(&spec.hardpoints[0]).unwrap();
    let (mut messages, mut rounds) = (Vec::new(), 0u32);
    let before = s.guns[0].rounds as u32;
    for t in 0..150 {
        if let Ok(e) = try_fire(&mut s, &spec, SHIP, Some(WHO), 0, Tick(t)) {
            rounds += e.rounds as u32;
            messages.push(e);
        }
        space(&mut s, &spec, TICK_DT * 1.01);
    }
    assert_eq!(s.guns[0].rounds as u32, before - rounds);
    assert!(rounds as f64 > 5.0 * gun.rate * 0.7 && messages.len() <= 26, "{rounds} in {}", messages.len());
    for e in &messages {
        let copy: guns::FireEvent = ron::from_str(&ron::to_string(e).unwrap()).unwrap();
        for i in 0..e.rounds {
            let d = e.direction(i, gun.spread);
            assert_eq!(d, copy.direction(i, gun.spread));
            assert!(d.angle_between(e.aim) <= gun.spread + 1e-6);
        }
    }
}

#[test]
fn guns_run_dry_or_hot_and_stay_in_their_arc() {
    let spec = SystemsSpec::stoat();
    let mut s = Systems::new(&spec, 1);
    s.use_preset(&spec, Preset::Fight);
    seat(&mut s, &spec, WHO, Role::Pilot);
    s.guns[0].rounds = 1;
    assert!(try_fire(&mut s, &spec, SHIP, Some(WHO), 0, Tick(0)).is_ok());
    space(&mut s, &spec, 2.0);
    assert_eq!(try_fire(&mut s, &spec, SHIP, Some(WHO), 0, Tick(1)), Err(NoFire::Empty));
    s.guns[1].heat = 1.0;
    s.guns[1].locked = true;
    assert_eq!(try_fire(&mut s, &spec, SHIP, Some(WHO), 1, Tick(1)), Err(NoFire::TooHot));
    space(&mut s, &spec, 8.0);
    assert!(try_fire(&mut s, &spec, SHIP, Some(WHO), 1, Tick(2)).is_ok());
    // A wing gun cannot shoot backwards however long it tries.
    for _ in 0..300 {
        assert!(!swing(&mut s, &spec, 0, DVec3::Z, TICK_DT));
    }
    let h = &spec.hardpoints[0];
    assert!(h.facing.angle_between(s.guns[0].aim) <= h.arc + 1e-6);
}

#[test]
fn nonsense_never_breaks_a_ship() {
    // Every kind of hit from everywhere, with the crew doing whatever comes to mind.
    for spec in SystemsSpec::builtin() {
        for seed in 0..4u64 {
            let mut s = Systems::new(&spec, seed);
            for (i, seat) in spec.seats.iter().enumerate() {
                s.board(EntityId(i as u64), seat.room);
            }
            let mut events = Vec::new();
            for t in 0..400u64 {
                let a = (t * 7 + seed) as f64;
                let at = DVec3::new(a.sin(), (a * 1.7).cos(), (a * 0.3).sin()) * spec.half;
                let kind = [Damage::Shell, Damage::Beam, Damage::Stunner, Damage::Blast][t as usize % 4];
                hit(&mut s, &spec, &shot(at, 1.0 + (t % 23) as f64, kind), &mut events);
                hit(&mut s, &spec, &Hit { damage: f64::NAN, ..shot(at, 1.0, kind) }, &mut events);
                if let Some(f) = fix_first(&s, &spec, 0).first() {
                    let who = EntityId(t % spec.seats.len() as u64);
                    s.moved(who, f.room);
                    let _ = order(&mut s, &spec, who, Order::Start(f.job));
                }
                for _ in 0..15 {
                    step(&mut s, &spec, &Outside::default(), TICK_DT, &mut events);
                }
                assert!((0.0..=spec.hull).contains(&s.hull) && (0.0..=spec.structure).contains(&s.structure));
                for r in &s.rooms {
                    assert!([r.air, r.smoke, r.fire].iter().all(|x| (0.0..=1.0 + 1e-9).contains(x)), "{r:?}");
                }
                assert!(s.parts.iter().all(|p| (0.0..=1.0).contains(&p.health) && p.temp.is_finite()));
                assert!(s.shield.sides.iter().all(|x| x.is_finite() && *x >= 0.0));
                let c = s.condition(&spec);
                assert!((0.0..=1.2).contains(&c.main) && c.fuel_leak >= 0.0);
            }
        }
    }
}

#[test]
fn a_ship_saves_and_replays_exactly() {
    let spec = SystemsSpec::tern();
    let mut a = Systems::new(&spec, 8);
    hit(&mut a, &spec, &shot(DVec3::Z * 20.0, 700.0, Damage::Shell), &mut Vec::new());
    let mut b: Systems = ron::from_str(&ron::to_string(&a).unwrap()).unwrap();
    assert_eq!(a, b);
    let (x, y) = (space(&mut a, &spec, 90.0), space(&mut b, &spec, 90.0));
    assert_eq!(x, y);
    assert_eq!(a, b);
}

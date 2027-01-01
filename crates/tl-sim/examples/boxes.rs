//! What the solid boxes of towns and stations cost, and a number that changes if any result does:
//! `cargo run --release -p tl-sim --example boxes`.

use glam::{DQuat, DVec3};
use std::time::Instant;
use tl_core::{msg::FootInput, ship::{FlightMode, PilotInput}, FrameId, Pose, Tick, Velocity};
use tl_flight::ShipState;
use tl_foot::FootState;
use tl_sim::{cabin::ship_spec, ground_under, pad_target, room_round, round_about, scene, step_person, step_ship, AllDoors, Around, Built};
use tl_world::{body, World};

struct Dice(u64);

impl Dice {
    /// From -1 to 1.
    fn roll(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 33) as f64 / f64::from(1 << 30) - 1.0
    }
    fn spot(&mut self, half: DVec3) -> DVec3 {
        DVec3::new(self.roll(), self.roll(), self.roll()) * half
    }
}

/// Everything that came out, to the last bit.
#[derive(Default)]
struct Sum(u64);

impl Sum {
    fn add(&mut self, x: f64) {
        self.0 = (self.0 ^ x.to_bits()).wrapping_mul(0x0100_0000_01b3).rotate_left(23);
    }
    fn spot(&mut self, v: DVec3) {
        v.to_array().into_iter().for_each(|x| self.add(x));
    }
}

fn time(what: &str, count: u32, mut run: impl FnMut(u32, &mut Sum)) {
    let (mut sum, start) = (Sum::default(), Instant::now());
    (0..count).for_each(|i| run(i, &mut sum));
    println!("  {what:<34}{:>9.2} us each   {:016x}", start.elapsed().as_secs_f64() * 1e6 / f64::from(count), sum.0);
}

fn main() {
    tl_world::set_outposts(true);
    let world = World::current();
    for name in ["vantry", "corrin_hub", "harrow_refinery"] {
        let built = scene().iter().find(|b| b.name == name).expect("it stands");
        println!("{name}, {} boxes", built.place.colliders.len());
        try_out(&world, built);
    }
}

fn try_out(world: &World, built: &Built) {
    let mut doors = AllDoors::default();
    for (d, b) in doors.0.iter_mut().zip(scene()) {
        // Some open, some shut.
        b.place.points.iter().step_by(2).for_each(|p| d.put(&b.place, &p.name, true));
    }
    let mut dice = Dice(7);
    let spawns: Vec<DVec3> = built.place.spawns.iter().map(|s| s.at).collect();
    let mut near = |far: DVec3| {
        let at = spawns[((dice.roll() + 1.0) * 0.5 * spawns.len() as f64) as usize % spawns.len()];
        built.out(at + dice.spot(far), DQuat::from_rotation_y(dice.roll() * 3.0))
    };
    let around = Around { world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(9) };

    let mut who: Vec<FootState> = (0..20).map(|_| near(DVec3::new(2.0, 0.0, 2.0))).map(|p| FootState::new(p.frame, p.pos + p.up() * 0.2, p.up(), 0.0)).collect();
    time("a tick of walking", 20_000, |i, sum| {
        let s = &mut who[i as usize % 20];
        let input = FootInput { move_dir: DVec3::NEG_Z, yaw: f64::from(i) * 0.0004, pitch: 0.0, jump: i % 1_900 < 20, ..Default::default() };
        step_person(s, &input, &around);
        sum.spot(s.pos);
    });

    let shots: Vec<(Pose, DVec3)> = (0..400).map(|_| (near(DVec3::new(20.0, 10.0, 20.0)), near(DVec3::ONE))).map(|(p, q)| (p, (q.pos - p.pos).clamp_length_max(120.0))).collect();
    time("a shot", 20_000, |i, sum| {
        let (p, along) = &shots[i as usize % 400];
        let hit = around.struck(p.frame, p.pos, *along);
        sum.add(hit.map_or(2.0, |h| h.part));
        sum.spot(hit.map_or(DVec3::ZERO, |h| h.normal));
    });

    let high: Vec<Pose> = (0..400).map(|_| near(DVec3::new(150.0, 80.0, 150.0))).collect();
    time("the floor under a ship", 20_000, |i, sum| {
        let p = &high[i as usize % 400];
        sum.add(ground_under(world, p, Tick(9)).map_or(-1.0, |g| g.height));
    });

    let tern = ship_spec("tern").expect("a ship");
    time("the room round a ship", 2_000, |i, sum| sum.add(room_round(world, &doors, &high[i as usize % 400], tern, 50.0, Tick(9))));

    let port = match built.pose.frame { FrameId::Body(id) => id, _ => body::VANTRY };
    let frame = world.anchor(port).map_or(built.pose.frame, |a| if matches!(a.frame, FrameId::Body(_)) { a.frame } else { built.pose.frame });
    let ship = |p: &Pose, speed: DVec3| {
        let (pose, _) = world.change_frame(p, &Velocity::default(), frame, Tick(0)).expect("it is near");
        let mut s = ShipState::new(pose, tern);
        s.vel.linear = pose.rot * speed;
        s
    };
    let mut ships: Vec<ShipState> = high.iter().take(40).map(|p| ship(p, DVec3::new(0.0, -4.0, -40.0))).collect();
    let by_hand = PilotInput { mode: FlightMode::Air, lift_engines: true, throttle: 0.2, ..Default::default() };
    time("a tick by hand among the houses", 12_000, |i, sum| {
        let s = &mut ships[i as usize % 40];
        step_ship(s, &by_hand, tern, world, &doors, Tick(u64::from(i) / 40 + 1));
        sum.spot(s.pose.pos);
        sum.add(s.hull);
    });

    let mut lands = by_hand;
    (lands.throttle, lands.assists.autoland) = (0.0, true);
    let mut ships: Vec<ShipState> = high.iter().skip(40).take(20).map(|p| ship(&Pose { pos: p.pos + built.pose.rot * DVec3::Y * 350.0, ..*p }, DVec3::ZERO)).collect();
    ships.iter_mut().for_each(|s| s.landing = pad_target(world, port, 0));
    time("a tick of Land for me", 6_000, |i, sum| {
        let s = &mut ships[i as usize % 20];
        step_ship(s, &lands, tern, world, &doors, Tick(u64::from(i) / 20 + 1));
        sum.spot(s.pose.pos);
    });
    time("what a raider looks round at", 2_000, |i, sum| {
        let s = &ships[i as usize % 20];
        let all = round_about(world, &doors, s, tern, Tick(301));
        all.near.iter().flatten().for_each(|n| {
            sum.spot(n.away);
            sum.add(n.gap);
        });
    });
}

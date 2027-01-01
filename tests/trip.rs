//! The Tern flown from Corrin Ring to the pad at Vantry with the real flight model, over the real
//! ground, air and wind, on stick and switch positions only.

use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{burn::Obstacle, state::level, *};
use tl_world::{body, Environment, World};

const PAD_RADIUS: f64 = 40.0;

struct Flight {
    world: World,
    spec: ShipSpec,
    ship: ShipState,
    tick: Tick,
    pad: LandingTarget,
    /// Whether something stands there, or it is only a spot on open ground.
    pad_built: bool,
    /// Leave out the terrain, to tell its faults from the rest.
    flat: bool,
    flat_height: f64,
    /// Least height of the ship's origin over open ground.
    lowest: f64,
}

fn target(world: &World, pos: DVec3, up: DVec3, heading: DVec3) -> LandingTarget {
    let mut t = LandingTarget::open(pos, up, heading);
    t.clearance = auto::clearance(&t, |p| world.surface(body::ORU, p).unwrap().0 + 2.0e5 - pos.length());
    t
}

/// The main pad in Oru's frame.
fn pad(world: &World) -> LandingTarget {
    let at = |p: DVec3| {
        let pose = Pose { frame: FrameId::Body(body::VANTRY), pos: p, rot: DQuat::IDENTITY };
        world.change_frame(&pose, &Velocity::default(), FrameId::Body(body::ORU), Tick(0)).unwrap().0
    };
    let origin = at(DVec3::ZERO);
    target(world, origin.pos, origin.up(), origin.rot * DVec3::Z)
}

impl Flight {
    fn new(frame: FrameId, pos: DVec3, rot: DQuat, tick: u64) -> Self {
        let spec = ShipSpec::tern();
        let mut ship = ShipState::new(Pose { frame, pos, rot }, &spec);
        ship.visible.gear = 0.0;
        ship.cargo = Load { mass: 60.0, at: DVec3::ZERO };
        let world = World::tamber();
        Self { pad: pad(&world), world, pad_built: true, flat: false, flat_height: -190.0, spec, ship, tick: Tick(tick), lowest: f64::MAX }
    }
    fn step(&mut self, input: &PilotInput) {
        if !self.pad_built && !self.flat {
            // Open country: the game's own step, which knows what stands there and rests on all the feet.
            self.tick.0 += 1;
            tl_sim::step_ship(&mut self.ship, input, &self.spec, &self.world, &Default::default(), self.tick);
            return;
        }
        let mut env = self.world.sample(&self.ship.pose, self.tick);
        if self.ship.pose.frame == FrameId::Body(body::ORU) {
            let pos = self.ship.pose.pos;
            let altitude = pos.length() - self.world.body(body::ORU).unwrap().radius;
            env.ground = if self.flat { Some((self.flat_height, pos.normalize())) } else { self.world.surface(body::ORU, pos) }.map(|(h, normal)| Ground { height: altitude - h, normal });
            let off = pos - self.pad.pos;
            let above = off.dot(self.pad.up);
            if self.pad_built && (off - self.pad.up * above).length() < PAD_RADIUS && above > -5.0 {
                // The pad stands out from the canyon wall. Track G builds it; the terrain has only the drop below.
                env.ground = Some(Ground { height: above, normal: self.pad.up });
            } else if let Some(g) = env.ground {
                self.lowest = self.lowest.min(g.height);
            }
        }
        step(&mut self.ship, input, &env, &self.spec, TICK_DT);
        self.tick.0 += 1;
    }
    /// Over Oru, `range` metres short of the target, heading `degrees` from north.
    fn approaching(target: LandingTarget, degrees: f64, range: f64, height: f64, speed: f64) -> Self {
        let (east, north) = tl_world::ground::compass(target.up);
        let (s, c) = degrees.to_radians().sin_cos();
        let ahead = east * s + north * c;
        let up = DQuat::from_axis_angle(target.up.cross(ahead), -range / 2.0e5) * target.up;
        let mut f = Self::new(FrameId::Body(body::ORU), up * (2.0e5 + height), level(ahead, up), 0);
        f.ship.vel.linear = f.ship.pose.forward() * speed;
        f.ship.landing = Some(target);
        f.pad = target;
        f
    }
    fn change_frame(&mut self, to: FrameId) {
        (self.ship.pose, self.ship.vel) = self.world.change_frame(&self.ship.pose, &self.ship.vel, to, self.tick).unwrap();
    }
    /// Flies until settled. Returns seconds taken.
    fn land(&mut self, limit: f64) -> f64 {
        let input = PilotInput { mode: FlightMode::Air, assists: Assists { autoland: true, ..Default::default() }, ..Default::default() };
        for i in 0..(limit / TICK_DT) as u32 {
            self.step(&input);
            if self.ship.on_ground() && self.ship.vel.linear.length() < 0.1 {
                return i as f64 * TICK_DT;
            }
        }
        limit
    }
    fn good(&self) -> bool {
        self.ship.on_ground() && self.ship.hull == 1.0 && self.ship.pose.pos.distance(self.pad.pos) < 10.0
    }
    fn report(&self) -> String {
        let p = self.ship.landing.unwrap_or(self.pad);
        let off = self.ship.pose.pos - p.pos;
        format!(
            "{:.1} m from the pad ({:.1} up), hull {:.2}, touchdown {:.1} m/s, lowest {:.0} m, fuel {:.0}, down {}, tick {}",
            off.length(), off.dot(p.up), self.ship.hull, self.ship.telemetry.touchdown, self.lowest, self.ship.fuel, self.ship.on_ground(), self.tick.0
        )
    }
}

/// From the edge of space and from 10 km up, from eight directions.
fn approaches(flat: bool) -> Vec<String> {
    let mut bad = vec![];
    for degrees in (0..360).step_by(45) {
        for (range, height, speed) in [(100_000.0, 80_000.0, 300.0), (25_000.0, 10_000.0, 220.0)] {
            let mut f = Flight::approaching(pad(&World::tamber()), f64::from(degrees), range, height, speed);
            f.flat = flat;
            f.land(1500.0);
            if !f.good() {
                bad.push(format!("heading {degrees} from {height} m: {}", f.report()));
            }
        }
    }
    bad
}

/// Without terrain, so a failure here is not the ground's doing.
#[test]
fn autoland_reaches_the_vantry_pad_when_the_canyon_is_left_out() {
    assert_eq!(approaches(true), Vec::<String>::new());
}

#[test]
fn autoland_reaches_the_vantry_pad() {
    assert_eq!(approaches(false), Vec::<String>::new());
}

/// Leaves the Ring, burns to Oru and lands, all in one flight.
#[test]
fn the_whole_way_from_corrin_ring_to_vantry() {
    let world = World::tamber();
    let ring = world.body_pose(body::CORRIN, Tick(0)).pos;
    let oru = world.body_pose(body::ORU, Tick(0)).pos;
    let start = ring + (oru - ring).normalize() * 2000.0;
    let mut f = Flight::new(FrameId::System, start, DQuat::IDENTITY, 0);

    // Come out of the burn 100 km short of the pad and 100 km up, moving with the ground below.
    let above = |tick| {
        let g = Flight::approaching(pad(&world), 0.0, 100_000.0, 100_000.0, 0.0);
        world.change_frame(&g.ship.pose, &Velocity::default(), FrameId::System, tick).unwrap()
    };
    let arrive = |f: &Flight, seconds: f64| above(Tick(f.tick.0 + (seconds / TICK_DT) as u64));
    let (guess, _) = above(f.tick);
    let seconds = burn::duration(guess.pos.distance(start), f.spec.drive.speed);
    let (to, to_vel) = arrive(&f, seconds + 20.0);
    let moon = Obstacle { pos: oru, radius: 2.0e5 };
    let plan = burn::Burn::plot(start, DVec3::ZERO, to.pos, to_vel.linear, &f.spec, f.ship.fuel, &[moon]).unwrap();
    f.ship.burn = Some(plan);
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    while f.ship.burn.is_some() {
        f.step(&go);
        assert!(f.tick.0 < 30 * 700, "the burn never ended");
    }
    let burned = f.tick.0 as f64 * TICK_DT;
    f.change_frame(FrameId::Body(body::ORU));
    f.ship.landing = Some(f.pad);
    let t = f.land(1800.0);
    println!("burn {burned:.0} s, descent {t:.0} s, {}", f.report());
    assert!(f.good(), "{}", f.report());
}

/// Where a pilot with dead engines would aim, starting from five places around Vantry.
fn fields(world: &World) -> Vec<LandingTarget> {
    let up = pad(world).up;
    let (east, north) = tl_world::ground::compass(up);
    let places = [(40e3, 0.0), (-40e3, 10e3), (30e3, 60e3), (-60e3, -50e3), (10e3, -30e3)];
    let height = |p: DVec3| world.surface(body::ORU, p).unwrap().0;
    let on_ground = |(x, z): (f64, f64)| {
        let up = (up * 2.0e5 + east * x + north * z).normalize();
        up * (2.0e5 + height(up))
    };
    places.map(|p| auto::smoothest(on_ground(p), 20_000.0, height)).to_vec()
}

fn glides(flat: bool) -> Vec<String> {
    let mut bad = vec![];
    for (n, field) in fields(&World::tamber()).into_iter().enumerate() {
        let world = World::tamber();
        let ground = world.surface(body::ORU, field.pos).unwrap().0;
        for degrees in [0.0, 90.0, 180.0, 270.0] {
            let mut f = Flight::approaching(field, degrees, 20_000.0, 10_000.0 + ground, 200.0);
            f.flat = flat;
            f.flat_height = ground;
            f.pad_built = false;
            f.ship.faults.engines_dead = true;
            f.land(1500.0);
            if f.ship.hull < 1.0 || !f.ship.on_ground() {
                bad.push(format!("field {n}, heading {degrees}: {}", f.report()));
            }
        }
    }
    bad
}

#[test]
fn dead_engine_glides_from_10_km_land_intact_on_flat_ground() {
    assert_eq!(glides(true), Vec::<String>::new());
}

/// Milestone 1 asks for this one. Issue #26: there was no salt flat in reach of three of these places,
/// and the search for a field took no notice of small bumps.
#[test]
fn dead_engine_glides_from_10_km_land_intact_on_real_ground() {
    assert_eq!(glides(false), Vec::<String>::new());
}

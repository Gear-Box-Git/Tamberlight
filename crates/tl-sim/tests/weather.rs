//! "Land for me" in the worst wind each place gets, with ships that are not whole.

use tl_core::{ship::{FlightMode, PilotInput}, Pose, Tick};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{cabin::ship_spec, pad_target, step_ship, AllDoors};
use tl_world::World;

/// From 5 km up and 4 km to one side, until it has lain still for 20 s. Gives the hull left and how
/// far from the middle of the pad it ended.
fn land(model: &str, site: &str, at: u64, harm: fn(&mut ShipState, &ShipSpec)) -> (f64, f64) {
    tl_world::set_outposts(true);
    let (world, doors) = (World::current(), AllDoors::default());
    let id = world.site(site).unwrap().id;
    let (pad, spec) = (pad_target(&world, id, 0).unwrap(), ship_spec(model).unwrap());
    let from = pad.pos + pad.up * 5_000.0 + pad.up.any_orthonormal_vector() * 4_000.0;
    let mut ship = ShipState::new(Pose { frame: world.anchor(id).unwrap().frame, pos: from, rot: pad.attitude() }, spec);
    ship.landing = Some(pad);
    harm(&mut ship, spec);
    let mut input = PilotInput { mode: FlightMode::Air, gear_down: true, lift_engines: true, ..Default::default() };
    input.assists.autoland = true;
    let mut still = 0;
    for n in 0..30 * 300 {
        step_ship(&mut ship, &input, spec, &world, &doors, Tick(at + n));
        let down = ship.on_ground() || (ship.pose.pos - pad.pos).dot(pad.up) < spec.standing_height();
        still = if down && ship.vel.linear.length() < 0.1 { still + 1 } else { 0 };
        if still >= 600 || ship.hull <= 0.0 {
            break;
        }
    }
    assert!(still >= 600, "{model} at {site} never came to rest: hull {:.2}, {:?}", ship.hull, ship.vel.linear);
    (ship.hull, (ship.pose.pos - pad.pos).reject_from_normalized(pad.up).length())
}

/// The dust storm is over the weather post, 33 m/s.
const STORM: u64 = 3_585_270;

#[test]
fn a_ship_without_legs_lies_still_in_wind_and_on_a_gap_in_the_pad() {
    // It used to shake on the edges of the gap until nothing was left of it.
    let bare: fn(&mut ShipState, &ShipSpec) = |s, _| s.faults.gear_lost = true;
    for (model, site, at) in [("fry", "reefwright_limpet", 4_399_590), ("arc_44", "reefwright_limpet", 4_399_590), ("fry", "reefwright_spire", STORM)] {
        let (hull, miss) = land(model, site, at, bare);
        assert!(hull > 0.95 && miss < 3.0, "{model} at {site}: hull {hull:.2}, {miss:.1} m off");
    }
}

#[test]
fn weak_thrusters_and_a_light_ship_still_stop_over_hale() {
    // There is hardly any air there to slow down in.
    let weak: fn(&mut ShipState, &ShipSpec) = |s, _| s.condition.thrusters = 0.4;
    let light: fn(&mut ShipState, &ShipSpec) = |s, p| s.fuel = p.fuel_capacity * 0.15;
    for (model, site, at, harm) in [("stoat", "stack_breakers", 395_850, weak), ("evensong", "stack_breakers", 395_850, weak), ("conger", "burrow_cellars", 2_838_810, weak), ("arc_44", "stack_breakers", 395_850, light), ("relay", "burrow_cellars", 2_838_810, light)] {
        let (hull, miss) = land(model, site, at, harm);
        assert!(hull > 0.99 && miss < 3.0, "{model} at {site}: hull {hull:.2}, {miss:.1} m off");
    }
}

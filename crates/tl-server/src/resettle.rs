//! A save can be older than the world it is opened in: an outpost may stand now where a ship, a person or
//! a crate was left, on ground made level for it. Everything comes out of walls and out of the ground,
//! nothing is left in the air, and nobody pays for it.

use super::*;
use crate::work::Around as _;
use tl_sim::{caught_in, frame_for, ground_under};

/// Further than this into the ground a ship did not land like that, metres.
const SUNK: f64 = 1.0;
/// A ship at rest with her legs out and less than this over the ground, metres, is set down on it.
const IN_THE_AIR: f64 = 60.0;
/// The share of their stroke that legs give under a ship at rest. Set down higher than that on ground that
/// is not quite level she stands on one leg, and that is not standing.
const GIVE: f64 = 0.2;
/// The same for a person's feet.
const FEET: (f64, f64) = (3.0, 60.0);
/// Slower than this is at rest, m/s.
const AT_REST: f64 = 0.5;
/// Two ships with their middles nearer than this do not fit side by side, metres.
const SIDE_BY_SIDE: f64 = 40.0;

impl<S: Storage> Game<S> {
    /// Once, when everything that stands in the world has been put up and before anyone moves.
    pub(super) fn resettle(&mut self) {
        if std::mem::replace(&mut self.settled, true) {
            return;
        }
        let ids: Vec<_> = self.ships.iter().filter(|(_, s)| !s.was.down && !s.state.held && s.state.burn.is_none_or(|b| b.elapsed.is_none())).map(|(id, _)| *id).collect();
        // Where the ground is another with outposts than without, whichever way it changed.
        let sites = World::with_sites();
        let levelled: Vec<Pose> = (0..sites.bodies().len() as u16).filter(|id| *id > body::VANTRY).filter_map(|id| sites.anchor(id)).collect();
        for id in ids {
            self.resettle_ship(id, &levelled);
        }
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors };
        let around = around(&self.world, &self.doors, &self.ships, self.traffic.as_ref(), &self.work, Vec::new(), self.tick);
        // Corrin Ring and Vantry have always been there. In space nothing is left lying.
        let now = |p: &Pose| {
            let FrameId::Body(id) = p.frame else { return None };
            if [body::CORRIN, body::CORRIN_RIM, body::VANTRY].contains(&id) {
                return None;
            }
            self.world.change_frame(p, &Velocity::default(), around.outside_frame(p), self.tick).map(|(p, _)| p)
        };
        let ground = |p: &Pose| ground_under(&self.world, p, self.tick).map(|g| g.height);
        self.work.land_changed(&near, now, ground);
    }

    fn resettle_ship(&mut self, id: EntityId, levelled: &[Pose]) {
        let s = &self.ships[&id];
        let spec = self.specs[&s.model].clone();
        let mut state = s.state.clone();
        let stands = state.visible.gear > 0.5;
        let on_land = matches!(state.pose.frame, FrameId::Body(b) if self.world.body(b).is_some_and(|b| b.ground.is_some()));
        let quiet = state.vel.linear.length() < AT_REST;
        let legs = if stands { spec.standing_height() } else { spec.lying_height() };
        let over = |p: &Pose| Some(ground_under(&self.world, p, self.tick)?.height - legs);
        let promised = self.stations.iter().any(|st| st.tower.pad(s.item).is_some());
        // A little over the new ground or in it she would bounce, and hover there until her tank is dry.
        let changed = levelled.iter().any(|p| p.frame == state.pose.frame && p.pos.distance(state.pose.pos) < TOW_STUCK);
        // Twice, because from under the ground a floor looks like a roof.
        for _ in 0..2 {
            let Some(over) = over(&state.pose).filter(|_| on_land && quiet) else { break };
            if over < -SUNK || (stands && !promised && over < IN_THE_AIR && changed) {
                state.pose.pos -= state.pose.pos.normalize() * over;
                tl_sim::spots::upright(&self.world, &mut state, &spec, self.tick);
                state.pose.pos -= state.pose.up() * (GIVE * spec.gear.stroke);
            }
        }
        // Saves do not say that a ship stands, and one that thinks she flies pushes herself off the ground.
        if stands && quiet && over(&state.pose).is_some_and(|o| o.abs() < SUNK / 2.0) {
            state.telemetry.feet_down = spec.gear.feet.len() as u8;
        }
        // Where she was as well: lifted out of a house she would stand on its roof.
        let caught = [&s.state.pose, &state.pose].into_iter().find_map(|p| caught_in(&self.world, &self.doors, p, &spec, self.tick));
        let moved = state.pose != s.state.pose;
        if let Some(outpost) = caught {
            log("a ship was where an outpost stands now", s.item.0);
            if let Some(pose) = self.pad_at(outpost, id, &spec) {
                state.pose = pose;
            } else {
                // As for one that made way for another: its owner finds it on a pad at home.
                let pose = self.berth_outside(&spec);
                let Some(s) = self.ships.get_mut(&id) else { return };
                rescue::put(s, pose);
                (s.at, s.stowed) = (None, Some(self.stations[0].id));
                self.record_place(id, None);
                return;
            }
        } else if !moved {
            if let Some(s) = self.ships.get_mut(&id) {
                s.state.telemetry.feet_down = state.telemetry.feet_down;
            }
            return;
        }
        let pose = state.pose;
        if let Some(s) = self.ships.get_mut(&id) {
            rescue::put(s, pose);
            s.state.visible.gear = 1.0;
            s.state.telemetry.feet_down = spec.gear.feet.len() as u8;
        }
        self.record_place(id, None);
    }

    /// Standing on a free pad of an outpost with room for this ship, in the frame ships there use.
    fn pad_at(&self, outpost: u16, ship: EntityId, spec: &ShipSpec) -> Option<Pose> {
        tl_sim::pads(outpost).into_iter().find_map(|p| {
            let pose = Pose { pos: p.pos + p.up() * (spec.standing_height() - GIVE * spec.gear.stroke), ..p };
            let at = self.in_system(&pose);
            let free = !self.ships.iter().any(|(id, s)| *id != ship && self.in_system(&s.state.pose).distance(at) < SIDE_BY_SIDE);
            let pose = self.world.change_frame(&pose, &Velocity::default(), frame_for(&self.world, &pose, false, self.tick), self.tick)?.0;
            (free && caught_in(&self.world, &self.doors, &pose, spec, self.tick).is_none()).then_some(pose)
        })
    }

    /// Someone's feet out of the ground, or down on to it.
    pub(super) fn back_to_the_land(&self, foot: &mut FootState) {
        let at = Pose { frame: foot.frame, pos: foot.pos, rot: foot.basis };
        if !self.near().over_ground(&at).is_finite() {
            return; // no weight to fall with, or a deck that was always there
        }
        let Some(g) = ground_under(&self.world, &at, self.tick) else { return };
        if g.height < -0.05 || (FEET.0..FEET.1).contains(&g.height) {
            foot.pos -= foot.up() * (g.height - 0.05);
        }
    }
}

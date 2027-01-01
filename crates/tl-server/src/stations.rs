use tl_core::{FrameId, ItemId, Pose, Tick, Velocity};
use tl_flight::{LandingTarget, ShipSpec, ShipState};
use tl_sim::{dock_target, Port};
use tl_jobs::Tower;
use tl_world::{body, World};

/// A port, in its own frame.
pub struct Station {
    pub id: u16,
    /// What jobs call it.
    pub key: &'static str,
    /// Where a ship standing here is, for jobs.
    pub site: &'static str,
    /// On the floor, facing out. Docking ports come last, and have their sill here.
    pub pads: Vec<Pose>,
    ports: Vec<&'static Port>,
    /// The same pads as the autopilot wants them, in the frame ships there use.
    targets: Vec<LandingTarget>,
    pub tower: Tower,
}

/// A ship this close to a pad is on it.
const ON_PAD: f64 = 25.0;
/// Near enough to the middle of a pad in a hangar for the door to shut behind a ship, metres.
const IN_MIDDLE: f64 = 10.0;
/// A ship this far from every pad has left.
const LEFT: f64 = 400.0;

impl Station {
    pub fn all(world: &World) -> Vec<Station> {
        let make = |id, key, site| {
            let pads = tl_sim::berths(id);
            let targets = (0..tl_sim::pads(id).len() as u16).filter_map(|p| tl_sim::pad_target(world, id, p)).collect();
            let tower = Tower::new(pads.len() as u16);
            let ports = tl_sim::ports().iter().filter(|p| p.pose.frame == FrameId::Body(id)).collect();
            Station { id, key, site, pads, ports, targets, tower }
        };
        let mut all = vec![make(body::CORRIN, "corrin", "corrin.hangar"), make(body::VANTRY, "vantry", "vantry.pad")];
        // Of the outposts, those that ships dock at have a tower.
        all.extend(world.site("ostrell_picket").map(|b| make(b.id, "ostrell_picket", "ostrell_picket.dock")));
        all
    }

    /// The nearest pad and its distance, for a ship in any frame.
    pub fn nearest(&self, world: &World, ship: &Pose, tick: Tick) -> Option<(u16, f64)> {
        let (here, _) = world.change_frame(ship, &Velocity::default(), FrameId::Body(self.id), tick)?;
        let near = self.pads.iter().zip(0..).map(|(p, i)| (i, p.pos.distance(here.pos)));
        near.min_by(|a, b| a.1.total_cmp(&b.1))
    }
    pub fn pad_under(&self, world: &World, ship: &Pose, tick: Tick) -> Option<u16> {
        self.nearest(world, ship, tick).filter(|n| n.1 < ON_PAD).map(|n| n.0)
    }
    /// Whether a ship that touches the floor here is down. In a hangar, one that is still on its way in
    /// from the door is not, until it stops: the door would shut on its nose.
    pub fn down_at_once(&self, world: &World, ship: &Pose, tick: Tick) -> bool {
        self.nearest(world, ship, tick).is_some_and(|n| n.1 < IN_MIDDLE || self.target(n.0).is_none_or(|t| t.door <= 0.0))
    }
    pub fn is_away(&self, world: &World, ship: &Pose, tick: Tick) -> bool {
        self.nearest(world, ship, tick).is_none_or(|n| n.1 > LEFT)
    }
    /// Tells a ship's autopilot where its pad or port is. Far away in another frame that would mean
    /// nothing yet: the pilot hails again when closer.
    pub fn point_out(&self, pad: u16, ship: &mut ShipState, spec: &ShipSpec) {
        if ship.pose.frame != self.target_frame() || ship.held {
            return;
        }
        (ship.landing, ship.docking) = match self.port(pad) {
            Some(port) => (None, dock_target(port, spec)),
            None => (self.target(pad), None),
        };
    }
    pub fn target(&self, pad: u16) -> Option<LandingTarget> {
        self.targets.get(usize::from(pad)).copied()
    }
    pub fn port(&self, pad: u16) -> Option<&'static Port> {
        self.ports.get(usize::from(pad).checked_sub(self.targets.len())?).copied()
    }
    /// Whether there is anywhere here for this ship at all.
    pub fn takes(&self, spec: &ShipSpec) -> bool {
        (!self.targets.is_empty() && tl_sim::pad_fits(self.id, spec)) || self.ports.iter().any(|p| dock_target(p, spec).is_some())
    }
    /// The frame `target` is in.
    pub fn target_frame(&self) -> FrameId {
        FrameId::Body(if self.id == body::VANTRY { body::ORU } else { self.id })
    }
    /// The first pad with nothing on it or promised, for a ship that has to appear somewhere.
    pub fn free_pad(&self, taken: impl Fn(u16) -> bool) -> Option<Pose> {
        self.pads.iter().zip(0..).find(|(_, i)| !taken(*i)).map(|(p, _)| *p)
    }
    pub fn park(&mut self, ship: ItemId, pad: u16) {
        self.tower.parked(ship, pad);
    }
}

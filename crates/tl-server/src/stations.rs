use tl_core::{FrameId, ItemId, Pose, Tick, Velocity};
use tl_flight::{LandingTarget, ShipSpec, ShipState};
use tl_sim::{dock_target, Port, Size};
use tl_jobs::{Need, Room, Tower};
use tl_world::{body, World};

/// A port, in its own frame.
pub struct Station {
    pub id: u16,
    /// The frame `targets` are in.
    host: FrameId,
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

/// The other ports by the file of their building: what jobs call them, and the site in `data/jobs/sites.ron` and
/// `spots.ron` where their dock hands put things down. A place with a ship desk needs a line here.
pub const PORTS: [(&str, &str, &str); 10] = [
    ("ostrell_picket", "ostrell_picket", "ostrell_picket.dock"),
    ("harrow_refinery", "harrow_refinery", "harrow_refinery.hall"),
    ("ostrell_bastion", "ostrell_bastion", "ostrell_bastion.hall"),
    ("stackhouse", "stackhouse", "stackhouse.hall"),
    ("lantern_drum_two", "lantern_gardens", "lantern_gardens.hall"),
    ("reefwright_shell", "reefwright_shell", "reefwright_shell.hall"),
    ("odd_lot", "odd_lot", "odd_lot.hall"),
    ("burrow", "burrow", "burrow.hall"),
    ("sill_camp", "sill_camp", "sill_camp.strip"),
    ("corrin_yards", "corrin_yards", "corrin_yards.hall"),
];

/// What trade calls a port: by its building, as `data/market/outposts.ron` does. Jobs call one by another name.
pub fn building<'a>(key: &'a str) -> &'a str {
    PORTS.iter().find(|p| p.1 == key).map_or(key, |p| p.0)
}

/// A ship this close to a pad is on it.
const ON_PAD: f64 = 25.0;
/// Near enough to the middle of a pad in a hangar for the door to shut behind a ship, metres.
const IN_MIDDLE: f64 = 10.0;
/// A ship this far from every pad has left.
const LEFT: f64 = 400.0;

/// The key of the port whose own frame this is.
pub fn port_at(frame: FrameId) -> Option<&'static str> {
    let FrameId::Body(id) = frame else { return None };
    match id {
        body::CORRIN | body::CORRIN_RIM => Some("corrin"),
        body::VANTRY => Some("vantry"),
        _ => {
            let name = tl_sim::scene().iter().find(|b| b.pose.frame == frame && b.bay.is_none())?.name;
            PORTS.iter().find(|p| p.0 == name).map(|p| p.1)
        }
    }
}

impl Station {
    pub fn all(world: &World) -> Vec<Station> {
        let make = |id, key, site| {
            // Ships come to a town on a moon in the moon's frame.
            let host = match world.anchor(id).map(|a| a.frame) {
                Some(FrameId::Body(moon)) => moon,
                _ => id,
            };
            let pads = tl_sim::berths(id);
            let targets = (0..tl_sim::pads(id).len() as u16).filter_map(|p| tl_sim::pad_target(world, id, p)).collect();
            // Docking ports take whatever their collar fits, which `takes` has looked at.
            let port = Room { size: Size::Huge as u8, shut: false, by_hand: false };
            let rooms = tl_sim::pad_list(id).iter().map(|p| Room { size: p.size as u8, shut: p.bay.is_some(), by_hand: p.by_hand });
            let tower = Tower::with(rooms.chain(std::iter::repeat(port)).take(pads.len()).collect());
            let ports = tl_sim::ports().iter().filter(|p| p.pose.frame == FrameId::Body(id)).collect();
            Station { id, host: FrameId::Body(host), key, site, pads, ports, targets, tower }
        };
        tl_sim::towers().iter().filter_map(|&id| match id {
            body::CORRIN => Some(make(id, "corrin", "corrin.hangar")),
            body::VANTRY => Some(make(id, "vantry", "vantry.pad")),
            _ => {
                let name = tl_sim::scene().iter().find(|b| b.pose.frame == FrameId::Body(id) && b.bay.is_none())?.name;
                let (key, site) = PORTS.iter().find(|p| p.0 == name).map(|p| (p.1, p.2))?;
                Some(make(id, key, site))
            }
        }).collect()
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
        self.host
    }
    /// What a ship needs of a pad here. `shut` if nobody may see it come.
    pub fn need(&self, spec: &ShipSpec, shut: bool) -> Need {
        let hangar = || tl_sim::pad_list(self.id).iter().enumerate().any(|(i, p)| p.bay.is_some() && tl_sim::fits(self.id, i as u16, spec));
        Need { size: Size::of(spec) as u8, shut: shut && hangar(), open: false }
    }
    /// Whether there is a pad here under the open sky for a ship.
    pub fn has_open(&self, spec: &ShipSpec) -> bool {
        tl_sim::pad_list(self.id).iter().any(|p| p.bay.is_none() && !p.by_hand && Size::of(spec) <= p.size)
    }
    /// The smallest pad a ship fits with nothing on it or promised, for one that has to appear somewhere.
    pub fn free_pad(&self, spec: &ShipSpec, taken: impl Fn(u16) -> bool) -> Option<u16> {
        let list = tl_sim::pad_list(self.id);
        let fits = |i: &u16| list.get(usize::from(*i)).is_none_or(|p| !p.by_hand && Size::of(spec) <= p.size);
        let free = (0..self.pads.len() as u16).filter(|i| !taken(*i)).filter(fits);
        free.min_by_key(|i| list.get(usize::from(*i)).map_or(Size::Huge, |p| p.size))
    }
    pub fn park(&mut self, ship: ItemId, pad: u16) {
        self.tower.parked(ship, pad);
    }
}

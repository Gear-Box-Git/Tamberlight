//! Rovers: who owns them, who sits in them, and where they are kept. How they drive is in `tl_sim::rover`.
//!
//! They come from test worlds only, until they are sold: see `TestAsk::Rover`. They are not in the books yet.

use super::*;
use tl_core::rover::DriveInput;
use tl_sim::rover::{overturned, rover_spec, set_right, step_rover, RoverSpec, RoverState, DRIVER, RIGHT};

pub const KIND_ROVER: &str = "rover";
/// Someone in a suit, kg.
const BODY: f64 = 90.0;
/// Seconds that an empty battery takes to fill, in a ship's hold or at a port.
const FILL: f64 = 600.0;
/// This far in front of whoever asks for one, metres.
const AHEAD: f64 = 3.6;
/// Most that one player can have.
const MOST: usize = 4;

pub(super) struct Rover {
    item: ItemId,
    owner: AccountId,
    model: String,
    pub(super) state: RoverState,
    /// What whoever is at the wheel holds down. `None` with nobody there.
    input: Option<DriveInput>,
    /// Lamps and percent of charge, as last told to those who see it.
    told: (u8, u8),
}

#[derive(serde::Serialize, serde::Deserialize)]
struct Saved {
    owner: AccountId,
    model: String,
    pose: Pose,
    charge: f64,
    /// The ship whose hold it is in, or that it floats beside, as their numbers change from run to run.
    #[serde(default)]
    aboard: Option<ItemId>,
}

#[derive(Default)]
pub(super) struct Rovers {
    all: BTreeMap<EntityId, Rover>,
    /// In the hold of a ship that is not in the world now. Their records stay as they are.
    away: Vec<(ItemId, Saved)>,
}

impl Rover {
    fn spec(&self) -> &'static RoverSpec {
        rover_spec(&self.model).expect("only known models are made")
    }
    fn news(&self) -> (u8, u8) {
        (self.state.lamps, (self.state.charge * 100.0).ceil() as u8)
    }
}

impl Rovers {
    pub fn open(records: Vec<(String, Vec<u8>)>) -> Self {
        let read = |(key, bytes): (String, Vec<u8>)| {
            let item = ItemId(u128::from_str_radix(&key, 16).ok()?);
            match serde_json::from_slice::<Saved>(&bytes) {
                Ok(s) if rover_spec(&s.model).is_some() && s.pose.pos.is_finite() && s.pose.rot.is_finite() => Some((item, s)),
                Ok(_) => None,
                Err(e) => {
                    log("a saved rover is unreadable", e);
                    None
                }
            }
        };
        Self { all: BTreeMap::new(), away: records.into_iter().filter_map(read).collect() }
    }

    /// What is solid of each of them.
    pub fn solid(&self) -> impl Iterator<Item = (FrameId, Block)> + '_ {
        self.all.values().flat_map(|r| r.spec().solid(&r.state.pose))
    }

    /// The same as balls, for doors that must not shut on them.
    pub fn balls(&self, frame: FrameId) -> impl Iterator<Item = (DVec3, f64)> + '_ {
        self.all.values().filter(move |r| r.state.pose.frame == frame).flat_map(|r| r.spec().balls(&r.state.pose))
    }

    /// What they weigh in each ship's hold.
    pub fn loads(&self) -> impl Iterator<Item = (EntityId, f64, DVec3)> + '_ {
        self.all.values().filter_map(|r| match r.state.pose.frame {
            FrameId::Interior(ship) => Some((ship, r.spec().drive.mass, r.state.pose.pos)),
            _ => None,
        })
    }

    pub fn has(&self, id: EntityId) -> bool {
        self.all.contains_key(&id)
    }
    pub fn get(&self, id: EntityId) -> Option<&Rover> {
        self.all.get(&id)
    }
    pub fn states(&self) -> impl Iterator<Item = (EntityId, &RoverState)> {
        self.all.iter().map(|(id, r)| (*id, &r.state))
    }

    /// Its kind and what is told of it, for someone who has just come near.
    pub fn intro(&self, id: EntityId) -> Option<(EntityKind, Pose, GameEvent)> {
        let r = self.all.get(&id)?;
        let (lamps, charge) = r.news();
        Some((EntityKind::Rover { model: r.model.clone() }, r.state.pose, GameEvent::Rover { id, lamps, charge }))
    }
}

impl<S: Storage> Game<S> {
    /// The rover this player is at the wheel of.
    pub(super) fn driving(&self, who: AccountId) -> Option<EntityId> {
        let seat = self.people.get(&who)?.seat.as_ref().filter(|s| s.name == DRIVER)?;
        self.rovers.as_ref()?.has(seat.ship).then_some(seat.ship)
    }

    pub(super) fn drive(&mut self, rover: EntityId, input: DriveInput) {
        if let Some(r) = self.rovers.as_mut().and_then(|r| r.all.get_mut(&rover)) {
            r.input = Some(input);
        }
    }

    /// For tests and moderators' tools.
    pub fn rover(&self, who: AccountId) -> Option<(EntityId, &RoverState)> {
        self.rovers.as_ref()?.all.iter().find(|(_, r)| r.owner == who).map(|(id, r)| (*id, &r.state))
    }

    pub fn rover_mut(&mut self, who: AccountId) -> Option<&mut RoverState> {
        self.rovers.as_mut()?.all.values_mut().find(|r| r.owner == who).map(|r| &mut r.state)
    }

    /// Moves every rover, and whoever sits in one with it. After ships and their doors, before people.
    pub(super) fn step_rovers(&mut self) {
        let Some(mut rovers) = self.rovers.take() else { return };
        self.sort_rovers(&mut rovers);
        let solid: Vec<Vec<_>> = rovers.all.values().map(|r| r.spec().solid(&r.state.pose).collect()).collect();
        let mut knocks = Vec::new();
        {
            let foam = self.fight.iter().flat_map(|f| f.solid()).collect();
            let around = around(&self.world, &self.doors, &self.ships, self.traffic.as_ref(), &self.work, foam, self.tick);
            for (i, (id, r)) in rovers.all.iter_mut().enumerate() {
                let aboard = self.people.values().filter(|p| p.seat.as_ref().is_some_and(|s| s.ship == *id)).count();
                let others: Vec<_> = solid.iter().enumerate().filter(|(j, _)| *j != i).flat_map(|(_, b)| b.iter().cloned()).collect();
                let spec = r.spec();
                let input = r.input.take();
                step_rover(&mut r.state, input.as_ref(), spec, aboard as f64 * BODY, &around, &others);
                if r.state.knock > 0.0 {
                    knocks.push((*id, r.state.knock));
                }
                if self.tick.0.is_multiple_of(SECOND) && r.state.charge < 1.0 {
                    let at_port = || self.stations.iter().any(|s| s.nearest(&self.world, &r.state.pose, self.tick).is_some_and(|n| n.1 < PORT));
                    if matches!(r.state.pose.frame, FrameId::Interior(_)) || at_port() {
                        r.state.charge = (r.state.charge + 1.0 / FILL).min(1.0);
                    }
                }
            }
        }
        for p in self.people.values_mut() {
            let Some(seat) = &p.seat else { continue };
            let Some(r) = rovers.all.get(&seat.ship) else { continue };
            let Some(pose) = r.spec().seat_pose(&seat.name, &r.state.pose) else { continue };
            (p.foot.frame, p.foot.pos, p.foot.basis, p.foot.vel) = (pose.frame, pose.pos, pose.rot, r.state.vel.linear);
        }
        let mut told = Vec::new();
        for (id, r) in &mut rovers.all {
            let now = r.news();
            if now != r.told {
                r.told = now;
                told.push(GameEvent::Rover { id: *id, lamps: now.0, charge: now.1 });
            }
        }
        self.rovers = Some(rovers);
        for event in told {
            if let GameEvent::Rover { id, .. } = event {
                self.send_seen(id, event);
            }
        }
    }

    /// Those whose ship has gone leave the world with her, and those whose ship is back come back.
    fn sort_rovers(&mut self, rovers: &mut Rovers) {
        let here = |ship: EntityId| self.ships.get(&ship).is_some_and(|s| !s.in_store());
        let gone: Vec<_> = rovers.all.iter().filter(|(_, r)| matches!(r.state.pose.frame, FrameId::Interior(s) | FrameId::Beside(s) if !here(s))).map(|(id, _)| *id).collect();
        for id in gone {
            let r = rovers.all.remove(&id).expect("just listed");
            let saved = self.saved_rover(&r);
            let riders: Vec<_> = self.people.iter().filter(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == id)).map(|(w, _)| *w).collect();
            riders.into_iter().for_each(|w| self.empty_seat(w));
            rovers.away.push((r.item, saved));
        }
        if rovers.away.is_empty() {
            return;
        }
        for (item, s) in std::mem::take(&mut rovers.away) {
            let frame = match (s.aboard, s.pose.frame) {
                (Some(ship), _) => self.ships.iter().find(|(_, o)| o.item == ship && !o.in_store()).map(|(id, _)| if matches!(s.pose.frame, FrameId::Beside(_)) { FrameId::Beside(*id) } else { FrameId::Interior(*id) }),
                (None, FrameId::Interior(_) | FrameId::Beside(_)) => None,
                (None, frame) => self.is_there(frame).then_some(frame),
            };
            let Some(frame) = frame else {
                rovers.away.push((item, s));
                continue;
            };
            let mut state = RoverState::new(Pose { frame, rot: s.pose.rot.normalize(), ..s.pose });
            state.charge = s.charge.clamp(0.0, 1.0);
            let id = self.new_id();
            rovers.all.insert(id, Rover { item, owner: s.owner, model: s.model, state, input: None, told: (0, 0) });
        }
    }

    fn saved_rover(&self, r: &Rover) -> Saved {
        let aboard = match r.state.pose.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => self.ships.get(&ship).map(|s| s.item),
            _ => None,
        };
        Saved { owner: r.owner, model: r.model.clone(), pose: r.state.pose, charge: r.state.charge, aboard }
    }

    pub(super) fn rover_records(&self) -> Vec<RecordChange> {
        let Some(rovers) = &self.rovers else { return Vec::new() };
        let put = |item: ItemId, s: &Saved| RecordChange::put(KIND_ROVER, key(item), serde_json::to_vec(s).expect("finite numbers"));
        let all = rovers.all.values().map(|r| put(r.item, &self.saved_rover(r)));
        all.chain(rovers.away.iter().map(|(item, s)| put(*item, s))).collect()
    }

    /// Something asked of a rover: a seat, or to be put back on its wheels.
    pub(super) fn use_rover(&mut self, who: AccountId, id: EntityId, point: &str) -> Result<(), Refusal> {
        let r = self.rovers.as_ref().and_then(|r| r.get(id)).ok_or(Refusal::Gone)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() || self.work.carried_by(who).is_some() {
            return Err(Refusal::Busy);
        }
        let feet = me.foot.pose();
        if point == RIGHT {
            if feet.frame != r.state.pose.frame || feet.pos.distance(r.state.pose.pos) > 3.5 {
                return Err(Refusal::TooFar);
            }
            let mut state = r.state;
            if !overturned(&state, &self.around()) {
                return Err(Refusal::Invalid);
            }
            set_right(&mut state, &self.around());
            if let Some(r) = self.rovers.as_mut().and_then(|r| r.all.get_mut(&id)) {
                r.state = state;
            }
            return Ok(());
        }
        let pose = r.spec().seat_pose(point, &r.state.pose).ok_or(Refusal::Invalid)?;
        if !r.spec().in_reach(point, &r.state.pose, &feet) {
            return Err(Refusal::TooFar);
        }
        if point == DRIVER && !self.may_fly(who, r.owner) {
            return Err(Refusal::NotAllowed);
        }
        let seat = Seat { ship: id, name: point.into() };
        if self.people.values().any(|p| p.seat.as_ref() == Some(&seat)) {
            return Err(Refusal::Busy);
        }
        let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        tl_foot::sit(&mut me.foot, pose);
        me.seat = Some(seat);
        let person = me.id;
        self.send_seen(person, GameEvent::Seated { who: person, ship: id, seat: point.into() });
        Ok(())
    }

    /// Out of a rover, beside it.
    pub(super) fn get_out(&mut self, who: AccountId, seat: &Seat) -> Result<(), Refusal> {
        let r = self.rovers.as_ref().and_then(|r| r.get(seat.ship)).ok_or(Refusal::Gone)?;
        // Nobody jumps off at speed.
        if r.state.vel.linear.length() > 2.5 {
            return Err(Refusal::Busy);
        }
        let mut foot = self.people.get(&who).ok_or(Refusal::Gone)?.foot;
        if !r.spec().get_out(&mut foot, &seat.name, &r.state.pose, &self.around()) {
            return Err(Refusal::NoSpace);
        }
        if let Some(p) = self.people.get_mut(&who) {
            p.foot = foot;
        }
        self.empty_seat(who);
        Ok(())
    }

    /// A rover of their own right in front of someone in a test world. The one they have is brought.
    pub(super) fn bring_rover(&mut self, who: AccountId, model: &str) -> Result<(), Refusal> {
        rover_spec(model).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let (up, turn) = (me.foot.up(), me.foot.body_rot());
        let pose = Pose { frame: me.foot.frame, pos: me.foot.pos + turn * DVec3::NEG_Z * AHEAD + up * 0.4, rot: turn * DQuat::from_rotation_y(std::f64::consts::FRAC_PI_2) };
        let rovers = self.rovers.as_ref().ok_or(Refusal::Invalid)?;
        let mine: Vec<_> = rovers.all.iter().filter(|(_, r)| r.owner == who).map(|(id, r)| (*id, r.model == model)).collect();
        if let Some((id, _)) = mine.iter().find(|m| m.1) {
            if self.people.values().any(|p| p.seat.as_ref().is_some_and(|s| s.ship == *id)) {
                return Err(Refusal::Busy);
            }
            let r = self.rovers.as_mut().and_then(|r| r.all.get_mut(id)).ok_or(Refusal::Gone)?;
            r.state = RoverState::new(pose);
            return Ok(());
        }
        if mine.len() >= MOST {
            return Err(Refusal::NoSpace);
        }
        let id = self.new_id();
        let rover = Rover { item: ItemId(rand::random()), owner: who, model: model.into(), state: RoverState::new(pose), input: None, told: (0, 0) };
        self.rovers.as_mut().ok_or(Refusal::Invalid)?.all.insert(id, rover);
        Ok(())
    }
}

//! Fighting on foot, injuries, death and the law. All of it is off unless the server is started
//! with `--preview fight`. [`Fight`] never sees the game: it is told where people are and what they
//! ask, and hands back what to tell them and where to put them.

pub mod aboard;
mod bag;
mod beds;
mod cameras;
pub mod care;
mod data;
mod detour;
pub mod fighter;
pub(crate) mod law;
mod made;
pub mod moving;
mod npc;
mod police;
mod prison;
mod range;
mod shop;
mod shots;
mod stuck;
mod tactics;
mod tally;
mod trade;
mod warder;

use beds::Supplies;
use cameras::Camera;
use data::{FightData, Side};
use fighter::{Fighter, Kit, Pack, SavedFighter, Stored};
use glam::{DQuat, DVec3};
use law::Law;
use rand::{rngs::StdRng, Rng, SeedableRng};
use serde::{Deserialize, Serialize};
use shots::{Bullet, Remains, Tossed};
use stuck::{Growing, Stuck};
use std::collections::BTreeMap;
use tl_body::{Body, BodySpec, Cause, Hurt, Life};
use tl_core::{
    fight::{Burst, FightAction, FightEvent, Fired, GunHold, GunMoment, Hands, RoundKind, Shout},
    msg::{EntityKind, GameEvent, Refusal},
    person::{Limb, Outside, PersonOwn},
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, TICK_DT, TICK_HZ,
};
use tl_foot::{FootInput, FootState};
use tl_gear::{
    armour::{Blow, BodyPart, Harm, PieceSlot, Side as PlateSide, Spot},
    catalogue::{Catalogue, Energy, Kind},
    gun::{self, GunEvent, GunInput, Round},
    hold::{turned, Stance},
    melee,
    shelf::Stock,
    thrown::{Contact, Effect, Flying, ThrownEvent},
};
use tl_jobs::locker;
use tl_law::book::Witness;
use tl_ledger::{npc_account, Batch, Entry, Ledger, LedgerError, Outcome, RecordChange, Storage};
use tl_sim::{scene, Around};
use tl_world::body;

const KIND_FIGHTER: &str = "fighter";
const KIND_STOCK: &str = "gear_stock";
const KIND_REMAINS: &str = "remains";
const KIND_SUPPLIES: &str = "supplies";
const KIND_LAW: &str = "law";

const SECOND: u64 = TICK_HZ as u64;
/// Ticks for which further shots wait to be told of together.
const BURST: u64 = 8;
/// Ticks between telling those about that someone was hit.
const STRUCK: u64 = 6;
/// Seconds it takes to get up again after being helped, as the animation does.
const GET_UP: u64 = 2 * SECOND;
/// Metres within which people see a crime well enough to report it.
const WITNESS: f64 = 60.0;
/// Metres at which hands reach another person or something on the ground.
const REACH: f64 = 2.2;
const THROW: f64 = 15.0;
/// Guards look for whoever did it this long.
const ALARM: u64 = 90 * SECOND;
/// What is left of the kick of a gun that lies on something.
const RESTED_KICK: f64 = 0.6;
/// A blast from a launcher: full damage inside, none outside, metres.
const SHELL: (f64, f64) = (1.5, 5.5);
const MOST_THROWN: u32 = 6;

/// The one way to the save.
pub trait Books {
    fn commit(&mut self, batch: Batch) -> Result<Outcome, LedgerError>;
    /// Whether this request was already carried out.
    fn did(&mut self, tx: TxId) -> bool;
    fn credits(&self, who: AccountId) -> i64;
    fn rows(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, LedgerError>;
    /// Reads the books again if the last save left it unclear what they say.
    fn settle(&mut self) -> Result<(), LedgerError>;
    fn holder(&self, item: ItemId) -> Option<&tl_ledger::Holder>;
    /// Everything this holder has, in a fixed order.
    fn held(&self, by: &tl_ledger::Holder) -> Vec<ItemId>;
}

impl<S: Storage> Books for Ledger<S> {
    fn commit(&mut self, batch: Batch) -> Result<Outcome, LedgerError> {
        Ledger::commit(self, batch)
    }
    fn did(&mut self, tx: TxId) -> bool {
        self.applied(tx).is_ok_and(|e| e.is_some())
    }
    fn credits(&self, who: AccountId) -> i64 {
        Ledger::credits(self, who)
    }
    fn rows(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, LedgerError> {
        self.records(kind)
    }
    fn settle(&mut self) -> Result<(), LedgerError> {
        if self.needs_reload() { self.reload() } else { Ok(()) }
    }
    fn holder(&self, item: ItemId) -> Option<&tl_ledger::Holder> {
        Ledger::holder(self, item)
    }
    fn held(&self, by: &tl_ledger::Holder) -> Vec<ItemId> {
        let mut out: Vec<ItemId> = self.items_at(&by.place).filter(|i| Ledger::holder(self, *i) == Some(by)).collect();
        out.sort_unstable();
        out
    }
}

/// The game round the fighters at this tick.
pub struct Here<'a, 'w> {
    pub around: &'a Around<'w>,
    pub books: &'a mut dyn Books,
    pub ids: &'a mut u64,
    /// The entity of each building in `scene()`.
    pub buildings: &'a [EntityId],
    /// Which ship an entity is, by the number that outlives the server.
    pub hull: &'a dyn Fn(EntityId) -> Option<ItemId>,
    /// Unix seconds.
    pub now: i64,
    /// What two players are to each other.
    pub ties: &'a dyn Fn(AccountId, AccountId) -> law::Ties,
    /// Workshops, where they are switched on.
    pub making: Option<&'a crate::make::Making>,
}

impl Here<'_, '_> {
    fn new_id(&mut self) -> EntityId {
        *self.ids += 1;
        EntityId(*self.ids - 1)
    }
    fn tick(&self) -> Tick {
        self.around.tick
    }
}

/// Ticks that others wait to hear how worn someone's plates are.
const WORN: u64 = 45;

pub enum Say {
    Me(AccountId, GameEvent),
    /// To everyone who can see this.
    Seen(EntityId, GameEvent),
    /// The same, of something small, such as a magazine going in: in a crowd only of the nearest.
    /// This other person always hears if they see it.
    Near(EntityId, Option<AccountId>, GameEvent),
    /// Shots by this person, who knows already, to those near enough to hear.
    Shots(AccountId, EntityId, Burst),
}

/// A shot or shout that the computer's people may hear.
struct Noise {
    by: AccountId,
    at: Pose,
    reach: f64,
}

/// An animal as a bullet finds it.
pub(crate) struct Beast {
    pub id: EntityId,
    pub pose: Pose,
    pub shape: &'static [(DVec3, DVec3, f64)],
}

/// Harm done to an animal, and where from in the frame it is in.
pub(crate) struct Wound {
    pub on: EntityId,
    pub by: EntityId,
    pub damage: f64,
    pub from: DVec3,
}

struct Smoke {
    frame: FrameId,
    pos: DVec3,
    radius: f64,
    until: Tick,
}

#[derive(Serialize, Deserialize)]
struct SavedRemains {
    owner: AccountId,
    name: String,
    pose: Pose,
    since: i64,
    #[serde(default)]
    nth: u64,
    pack: Pack,
}

pub struct Fight {
    body: BodySpec,
    cat: Catalogue,
    data: FightData,
    fighters: BTreeMap<AccountId, Fighter>,
    bullets: Vec<Bullet>,
    tossed: Vec<Tossed>,
    smoke: Vec<Smoke>,
    /// Supplies left at each medical bed that has been used, and when that was counted.
    supplies: BTreeMap<String, Supplies>,
    stuck: Vec<Stuck>,
    cameras: Vec<Camera>,
    growing: Vec<Growing>,
    noises: Vec<Noise>,
    remains: Vec<Remains>,
    /// What each counter has left, by `shop::counter`.
    stock: BTreeMap<String, Stock>,
    /// How each thing that a player made was when it was last put away.
    used: BTreeMap<ItemId, Stored>,
    unsure: Vec<made::Unsure>,
    law: Law,
    /// The warders' rounds in the mine.
    beat: warder::Beat,
    /// Who guards are looking for, and until when.
    alarm: BTreeMap<AccountId, Tick>,
    police: police::Police,
    /// What the scanner of the marshal who asks now has found on whoever they stop.
    hot: Option<tl_law::stop::Load>,
    /// Players who brought in another alive since this was last read: who, and whom.
    brought_in: Vec<(AccountId, AccountId)>,
    posts: Vec<npc::Post>,
    rng: StdRng,
    /// Whose shots landed this tick, and on whom.
    hits: BTreeMap<AccountId, FightEvent>,
    /// Who was hit this tick, from where, and by how much.
    stung: BTreeMap<AccountId, (Pose, f64)>,
    say: Vec<Say>,
    moves: Vec<(AccountId, Pose)>,
    /// Doors that the crews of ships want open.
    opens: Vec<(EntityId, String)>,
    /// Animals that a shot could meet, set by the game before each tick, and what met them.
    pub(crate) beasts: Vec<Beast>,
    pub(crate) wounds: Vec<Wound>,
}

fn limb(part: BodyPart) -> Limb {
    match part {
        BodyPart::Head => Limb::Head,
        BodyPart::Chest => Limb::Chest,
        BodyPart::LeftArm => Limb::LeftArm,
        BodyPart::RightArm => Limb::RightArm,
        BodyPart::LeftLeg => Limb::LeftLeg,
        BodyPart::RightLeg => Limb::RightLeg,
    }
}

fn round(r: Round) -> RoundKind {
    match r {
        Round::Standard => RoundKind::Standard,
        Round::HardTip => RoundKind::HardTip,
        Round::Hot => RoundKind::Hot,
    }
}

fn key(who: AccountId) -> String {
    format!("{:032x}", who.0)
}

fn log(what: &str, e: impl std::fmt::Display) {
    eprintln!("fight, {what}: {e}");
}

/// How far apart two poses are, whatever frames they are in.
fn apart(around: &Around, a: &Pose, b: &Pose) -> f64 {
    around.pose_in(a, b.frame).map_or(f64::INFINITY, |p| p.pos.distance(b.pos))
}

/// How far up from their feet one can see the other, smoke aside: the chest if they can, or else the head.
fn sees(around: &Around, from: &FootState, to: &FootState) -> Option<f64> {
    let frame = around.open_frame(&from.pose());
    let spot = |f: &FootState, up: f64| around.pose_in(&Pose { pos: f.pos + f.up() * up, ..f.pose() }, frame).map(|p| p.pos);
    let eye = spot(from, from.height - 0.12)?;
    let clear = |up: &f64| spot(to, *up).is_some_and(|at| around.clear(frame, eye, at));
    [to.height * 0.61, to.height - 0.15].into_iter().find(clear)
}

fn in_view(around: &Around, from: &FootState, to: &FootState) -> bool {
    sees(around, from, to).is_some()
}

/// Whether a gun held up here could lie on something: a crate, a rail or a wall just under the eye.
fn lies_on(around: &Around, foot: &FootState) -> bool {
    let frame = around.open_frame(&foot.pose());
    let ahead = (foot.view_rot() * DVec3::NEG_Z).reject_from_normalized(foot.up()).normalize_or(DVec3::NEG_Z);
    let at = |up: f64| around.pose_in(&Pose { pos: foot.pos + foot.up() * (foot.height - 0.12 - up), rot: DQuat::from_rotation_arc(DVec3::NEG_Z, ahead), ..foot.pose() }, frame);
    let (Some(eye), Some(hand)) = (at(0.0), at(0.6)) else { return false };
    let along = hand.rot * DVec3::NEG_Z * 0.95;
    foot.grounded && (foot.vel - foot.floor_vel).length() < 0.4 && around.struck(frame, hand.pos, along).is_some() && around.struck(frame, eye.pos, along).is_none()
}

impl Fight {
    pub fn open(h: &mut Here) -> Result<Self, String> {
        let (cat, data) = (Catalogue::builtin(), FightData::standard());
        data.check(&cat)?;
        let mut read = |kind| h.books.rows(kind).map_err(|e| e.to_string());
        let law = Law::open(read(KIND_LAW)?.first().map(|(_, v)| v.as_slice()), h.now)?;
        let rows = read(KIND_REMAINS)?;
        let cameras = cameras::hang(h.around, &data)?;
        let supplies = read(KIND_SUPPLIES)?.into_iter().map(|(k, v)| Ok((k, serde_json::from_slice(&v)?))).collect::<Result<_, serde_json::Error>>().map_err(|e| format!("supplies: {e}"))?;
        let mut stock = BTreeMap::new();
        for (k, v) in read(KIND_STOCK)? {
            stock.insert(k, serde_json::from_slice(&v).map_err(|e| format!("saved shelves: {e}"))?);
        }
        let mut used = BTreeMap::new();
        for (k, v) in read(made::KIND_GEAR)? {
            let item = u128::from_str_radix(&k, 16).map(ItemId).map_err(|e| format!("saved gear: {e}"))?;
            used.insert(item, serde_json::from_slice(&v).map_err(|e| format!("saved gear: {e}"))?);
        }
        let mut fight = Self {
            body: BodySpec::standard(),
            posts: npc::posts(&data),
            cat,
            data,
            fighters: BTreeMap::new(),
            bullets: Vec::new(),
            tossed: Vec::new(),
            smoke: Vec::new(),
            supplies,
            stuck: Vec::new(),
            cameras,
            growing: Vec::new(),
            noises: Vec::new(),
            remains: Vec::new(),
            stock,
            used,
            unsure: Vec::new(),
            law,
            beat: warder::Beat::default(),
            alarm: BTreeMap::new(),
            police: police::Police::default(),
            hot: None,
            brought_in: Vec::new(),
            rng: StdRng::seed_from_u64(h.tick().0),
            hits: BTreeMap::new(),
            stung: BTreeMap::new(),
            say: Vec::new(),
            beasts: Vec::new(),
            wounds: Vec::new(),
            moves: Vec::new(),
            opens: Vec::new(),
        };
        for (_, row) in rows {
            let mut s: SavedRemains = serde_json::from_slice(&row).map_err(|e| format!("saved pack: {e}"))?;
            // Ships have other numbers now, so nobody can say which one it lay in.
            if let FrameId::Interior(ship) = &mut s.pose.frame {
                *ship = EntityId(0);
            }
            fight.remains.push(Remains { entity: h.new_id(), owner: s.owner, name: s.name, pose: s.pose, since: s.since, nth: s.nth, npc: false, pack: s.pack });
        }
        fight.moved_in(h)?;
        Ok(fight)
    }

    // What the game asks for

    /// Doors of ships that someone of their crew is at and wants open.
    pub fn take_opens(&mut self) -> Vec<(EntityId, String)> {
        std::mem::take(&mut self.opens)
    }

    pub fn take_out(&mut self) -> (Vec<Say>, Vec<(AccountId, Pose)>) {
        (std::mem::take(&mut self.say), std::mem::take(&mut self.moves))
    }

    /// A player is here, or back. `home` says which of the hangars has their flat.
    pub fn join(&mut self, h: &mut Here, who: AccountId, id: EntityId, name: &str, foot: &FootState, home: usize) -> Result<(), String> {
        if !self.fighters.contains_key(&who) {
            let rows = h.books.rows(KIND_FIGHTER).map_err(|e| e.to_string())?;
            let saved = match rows.into_iter().find(|(k, _)| *k == key(who)) {
                Some((_, row)) => serde_json::from_slice(&row).map_err(|e| format!("saved fighter: {e}"))?,
                None => SavedFighter { kit: Kit::starting(&self.cat), air: 1.0, ..SavedFighter::default() },
            };
            let mut f = Fighter::new(id, name.into(), *foot, saved);
            f.unsaved = true;
            if f.body.is_dead() {
                f.died_at = Some(h.tick());
            }
            self.fighters.insert(who, f);
            self.square(h, who);
            self.give_back(h, who);
        }
        let f = self.fighters.get_mut(&who).expect("just added");
        (f.online, f.name, f.home, f.untold, f.told) = (true, name.into(), home, true, Default::default());
        Ok(())
    }

    /// Their body has gone from the world, and its state was saved with it.
    pub fn gone(&mut self, who: AccountId) {
        self.fighters.remove(&who);
    }

    /// Packs that nobody can reach any more go back to whoever died: those left aboard a ship when
    /// the server stopped, and those that have waited long enough.
    fn give_back(&mut self, h: &mut Here, who: AccountId) {
        let late = |r: &Remains| r.owner == who && (matches!(r.pose.frame, FrameId::Interior(s) if !h.around.ships.iter().any(|x| x.id == s)) || h.now - r.since > self.data.pack_waits);
        let back: Vec<_> = self.remains.iter().filter(|r| late(r)).map(|r| r.entity).collect();
        for id in back {
            if let Err(e) = self.take_pack(h, TxId(rand::random()), id, who, false) {
                log("giving a pack back", format!("{e:?}"));
            }
        }
    }

    /// Before anyone moves: takes note of where a player is and what they do, holds back what their
    /// injuries do not allow, and returns the share of walking speed they have left.
    #[allow(clippy::too_many_arguments)] // one call a tick, with what only the game knows
    pub fn before(&mut self, who: AccountId, foot: &FootState, seated: bool, online: bool, input: Option<&mut FootInput>, now: Tick) -> f64 {
        let Some(f) = self.fighters.get_mut(&who) else { return foot.speed_scale };
        (f.seated, f.online) = (seated, online);
        if input.as_ref().is_some_and(|i| i.jump || i.move_dir.length() > 0.3) {
            f.resting = None;
        }
        let able = f.able(now);
        let s = f.body.symptoms(&self.body);
        f.unheard = input.as_ref().is_none_or(|i| i.trigger && f.unheard);
        if let Some(i) = input {
            if !able {
                *i = FootInput { yaw: i.yaw, pitch: i.pitch, seen: i.seen, ..FootInput::default() };
            }
            i.run &= s.can_run;
            f.input = *i;
            f.just_here &= i.move_dir == DVec3::ZERO;
        } else {
            f.input = FootInput { yaw: foot.last_input_yaw, pitch: foot.last_input_pitch, ..FootInput::default() };
        }
        if !able {
            return 0.0;
        }
        let load = f.kit.worn.totals(&self.cat.armour, f.kit.load_kg(&self.cat) + f.ore as f64 / 1000.0);
        s.speed * (1.0 - load.slower) * f.stats.map_or(1.0, |g| 1.0 - (1.0 - g.walk) * f.hold.aimed)
    }

    /// Whether they can hold a ship's controls.
    pub fn at_controls(&self, who: AccountId) -> bool {
        self.fighters.get(&who).is_none_or(|f| f.body.is_up())
    }

    /// Whether they may use their hands: doors, crates, seats.
    pub fn may_act(&self, who: AccountId, now: Tick) -> bool {
        self.fighters.get(&who).is_none_or(|f| f.able(now))
    }

    /// Neither wanted, locked up nor in a fight: on their feet, unhurt for a minute and with no gun out.
    pub fn at_peace(&self, who: AccountId, now: u64, tick: Tick) -> bool {
        let calm = |f: &Fighter| f.able(tick) && f.in_hand.is_none() && f.hurt_by.is_none_or(|(_, t)| t.0 + 60 * u64::from(TICK_HZ) < tick.0);
        self.fighters.get(&who).is_none_or(calm) && !self.is_wanted(who) && self.law.prison.left(who, now as i64).is_none()
    }

    pub fn moved(&mut self, who: AccountId, foot: &FootState) {
        if let Some(f) = self.fighters.get_mut(&who) {
            f.foot = *foot;
        }
    }

    /// Once everyone has moved.
    pub fn after(&mut self, h: &mut Here) {
        let tick = h.tick();
        self.noises.clear();
        self.think(h);
        for f in self.fighters.values_mut() {
            f.past.push_back((tick, f.foot));
            if f.past.len() > fighter::PAST {
                f.past.pop_front();
            }
        }
        self.land(h);
        self.work_guns(h);
        self.find_ranges(h);
        self.fly(h);
        self.toss(h);
        self.live(h);
        if tick.0.is_multiple_of(SECOND) {
            self.every_second(h);
        }
        self.tell(tick);
    }

    /// Records for the save every few seconds. Death, buying and arrests are saved at once.
    pub fn records(&self) -> Vec<RecordChange> {
        self.fighters.iter().filter(|(_, f)| !f.is_npc()).map(|(who, f)| fighter_record(*who, f)).chain([self.law_record()]).collect()
    }

    fn law_record(&self) -> RecordChange {
        RecordChange::put(KIND_LAW, "law", serde_json::to_vec(&self.law).expect("finite numbers"))
    }

    pub fn own(&self, who: AccountId) -> PersonOwn {
        let Some(f) = self.fighters.get(&who) else { return PersonOwn::default() };
        PersonOwn { limbs: f.body.health(), air: f.air as f32, outside: f.outside, suit_leak: f.torn, ..PersonOwn::default() }
    }

    /// Whether they have a gun in hand, so that no tool may be.
    pub fn gun_out(&self, who: AccountId) -> bool {
        self.fighters.get(&who).is_some_and(|f| f.in_hand.is_some() && !f.seated && f.body.is_up())
    }

    pub fn helmet_on(&self, who: AccountId) -> bool {
        self.fighters.get(&who).is_some_and(|f| f.outside != Outside::Safe && f.kit.worn.get(PieceSlot::Helmet).is_some())
    }

    /// People and packs that only this module knows: what they are, where, and how they move.
    pub fn others(&self) -> impl Iterator<Item = (EntityId, EntityKind, Pose, Option<&FootState>)> {
        let people = self.fighters.values().filter(|f| f.is_npc()).map(|f| (f.id, EntityKind::Person { name: f.name.clone(), player: false, look: None, outfit: None }, f.foot.pose(), Some(&f.foot)));
        people.chain(self.remains.iter().map(|r| (r.entity, EntityKind::Pack { name: r.name.clone() }, r.pose, None)))
            .chain(self.stuck.iter().map(|s| (s.id, s.kind(), s.pose, None)))
    }

    pub fn other(&self, id: EntityId) -> Option<(EntityKind, Pose)> {
        self.others().find(|o| o.0 == id).map(|(_, kind, pose, _)| (kind, pose))
    }

    /// What someone who has just caught sight of a person must be told.
    pub fn intro(&self, id: EntityId) -> Vec<GameEvent> {
        let Some((who, f)) = self.fighters.iter().find(|(_, f)| f.id == id) else { return Vec::new() };
        // What everyone was told last is quicker to copy than to work out, and is true unless news waits.
        let ((pieces, paint, scars), guns) = if f.untold { (f.wearing(), f.slung()) } else { (f.told.wearing.clone(), f.told.slung.clone()) };
        let mut out = vec![
            FightEvent::Wearing { who: id, pieces, paint, scars },
            FightEvent::Slung { who: id, guns },
            FightEvent::Fettle { who: id, how: f.fettle() },
        ];
        if f.told.holding.0.is_some() {
            out.push(FightEvent::Holding { who: id, gun: f.told.holding.0.clone(), hold: f.told.holding.1, lit: f.told.holding.2 });
        }
        if self.wanted(*who) {
            out.push(FightEvent::Wanted { who: id, wanted: true });
        }
        out.into_iter().map(GameEvent::Fight).collect()
    }

    fn wanted(&self, who: AccountId) -> bool {
        self.law.book.is_outlaw(who) || self.side(who) == Some(Side::Outlaw)
    }

    /// `None` for players.
    fn side(&self, who: AccountId) -> Option<Side> {
        let m = self.fighters.get(&who)?.mind.as_ref()?;
        Some(self.data.kinds[&m.kind].side)
    }

    fn me(&mut self, who: AccountId, e: FightEvent) {
        if self.fighters.get(&who).is_some_and(|f| !f.is_npc()) {
            self.say.push(Say::Me(who, GameEvent::Fight(e)));
        }
    }

    fn who(&self, id: EntityId) -> Result<AccountId, Refusal> {
        self.fighters.iter().find(|(_, f)| f.id == id).map(|(a, _)| *a).ok_or(Refusal::Gone)
    }

    // Requests

    pub fn ask(&mut self, h: &mut Here, who: AccountId, tx: TxId, ask: FightAction) -> Result<(), Refusal> {
        use FightAction as A;
        let now = h.tick();
        // Sent again after a dropped connection.
        if h.books.did(tx) {
            return Ok(());
        }
        let f = self.fighters.get_mut(&who).ok_or(Refusal::Gone)?;
        // What someone can still do on the ground, or with their hands up.
        match ask {
            A::Press { on } => {
                f.body.pressing = on && matches!(f.body.life, Life::Down { .. });
                return Ok(());
            }
            A::Flare => return self.flare(h, who),
            A::LetGo => {
                if !matches!(f.body.life, Life::Down { .. }) {
                    return Err(Refusal::Invalid);
                }
                f.body.life = Life::Dead;
                self.dies(h, who);
                return Ok(());
            }
            A::GiveUp => {
                if !f.body.is_up() {
                    return Err(Refusal::NotAllowed);
                }
                f.given_up = !f.given_up;
                f.draw(&self.cat, None);
                return Ok(());
            }
            A::Forgive { crime } => return self.forgive(h, who, crime),
            _ => {}
        }
        // Getting out of bed takes no request.
        f.resting = None;
        if !f.able(now) {
            return Err(Refusal::NotAllowed);
        }
        let jailed = self.law.prison.left(who, h.now).is_some();
        if f.loan.is_some() && !range::allowed(&ask) {
            return Err(Refusal::NotAllowed);
        }
        match ask {
            A::Draw { gun } => {
                if gun.is_some() && (f.seated || jailed) {
                    return Err(Refusal::NotAllowed);
                }
                if gun.is_some_and(|g| usize::from(g) >= f.kit.guns.len()) {
                    return Err(Refusal::Invalid);
                }
                f.doing = None;
                f.draw(&self.cat, gun.map(usize::from));
                Ok(())
            }
            A::Reload { round } => {
                f.press.reload = Some(match round {
                    RoundKind::Standard => Round::Standard,
                    RoundKind::HardTip => Round::HardTip,
                    RoundKind::Hot => Round::Hot,
                });
                Ok(())
            }
            A::NextMode => {
                f.press.next_mode = true;
                Ok(())
            }
            A::Light { on } => {
                f.lit = on;
                Ok(())
            }
            A::Clear => {
                f.press.clear = true;
                Ok(())
            }
            _ if f.seated => Err(Refusal::NotAllowed),
            A::Range { target, point, gun } => self.enter_range(h, who, target, &point, gun),
            A::LeaveRange => self.leave_range(h, who),
            A::Strike { alive } => self.strike(h, who, alive),
            A::Throw { kind, dir } => self.throw(h, who, &kind, dir),
            A::Treat { who: on } => self.treat(h, who, on),
            A::PatchSuit { who: on } => self.patch(h, who, on),
            A::Search { who: on } => {
                let r = self.remains.iter().find(|r| r.entity == on).ok_or(Refusal::Gone)?;
                if apart(h.around, &r.pose, &self.fighters[&who].foot.pose()) > REACH {
                    return Err(Refusal::TooFar);
                }
                self.take_pack(h, tx, on, who, true)?;
                self.near(h, who)
            }
            A::Rest { target, point } => self.rest(h, who, target, &point),
            A::Browse { target, point } => self.browse(h, who, target, &point),
            A::Buy { target, point, id, count } => self.buy(h, who, tx, target, &point, &id, count),
            A::Take { stored } => self.take(h, who, tx, stored.into()),
            A::TakeMade { item } => self.take_made(h, who, tx, item),
            A::Store { gun } => self.store(h, who, tx, gun.into()),
            A::FitPart { gun, part } => self.fit_part(h, who, tx, gun.into(), &part),
            A::TakeOff { slot } => self.take_off(h, who, tx, &slot),
            A::RemovePart { gun, part } => self.remove_part(h, who, tx, gun.into(), &part),
            A::Build { target, point, from, parts, at_most } => self.build(h, who, tx, target, &point, from, parts, at_most),
            A::Rummage => self.near(h, who),
            A::Move { what, from, to, count, onto } => self.shift(h, who, tx, bag::Shift { what, from, to, count, onto }),
            A::Repack => self.repack(h, who, tx),
            A::Clean { gun } => self.clean_gun(h, who, tx, gun),
            A::Repair { gun, at_most } => self.repair_gun(h, who, tx, gun, at_most),
            A::Mend { gun } => self.mend_gun(h, who, tx, gun.into()),
            A::Paint { paint } => self.paint(h, who, tx, paint),
            A::Arrest { who: on } => self.arrest(h, who, tx, on),
            A::PayFines => self.pay_fines(h, who, tx),
            A::JoinMarshals => self.join_marshals(h, who),
            A::Shift { on } => {
                self.law.unsaved = true;
                self.law.office.set_shift(who, on, &mut self.law.book, h.now).map_err(|_| Refusal::NotAllowed)?;
                if on {
                    self.open_calls(h, who);
                }
                Ok(())
            }
            A::Stop { who: on } => {
                let hot = self.hot;
                self.stop(h, who, on, hot)
            }
            A::Answer { how } => self.answer(h, who, tx, how),
            A::Labour { target, point } => self.labour(h, who, target, &point),
            A::Favour { to, seconds } => {
                let to = self.who(to)?;
                self.law.unsaved = true;
                self.law.prison.favour(who, to, seconds.into(), h.now).map_err(|_| Refusal::NotAllowed)
            }
            A::Press { .. } | A::Flare | A::LetGo | A::GiveUp | A::Forgive { .. } => Err(Refusal::Invalid),
        }
    }

    /// Saves a change to one person along with the money it moves, then makes it. `NotEnoughMoney`
    /// and a failed save change nothing, and the same `tx` twice changes nothing the second time.
    fn change(&mut self, h: &mut Here, who: AccountId, tx: TxId, kit: Kit, entries: Vec<Entry>, mut records: Vec<RecordChange>) -> Result<(), Refusal> {
        let Some(f) = self.fighters.get(&who) else { return Err(Refusal::Gone) };
        // What a player made is one thing in the books, and goes along in the same save.
        let (on, off) = (made::left(&kit, &f.kit), made::left(&f.kit, &kit));
        let mut entries = entries;
        for item in on.keys() {
            entries.extend(Entry::item(locker(who), made::worn_by(who), *item));
        }
        for (item, what) in &off {
            entries.extend(Entry::item(made::worn_by(who), locker(who), *item));
            records.push(made::record(*item, what));
        }
        self.save_kit(h, who, tx, kit, entries, records, off, Vec::new())
    }

    /// The same once it is known what moves in the books: `off` is what goes to the locker there, and
    /// `piles` is how things on the ground are afterwards.
    #[allow(clippy::too_many_arguments)]
    fn save_kit(&mut self, h: &mut Here, who: AccountId, tx: TxId, kit: Kit, entries: Vec<Entry>, mut records: Vec<RecordChange>, off: BTreeMap<ItemId, Stored>, piles: Vec<Remains>) -> Result<(), Refusal> {
        self.settle_up(h);
        if self.unsure.iter().any(|u| u.who == who || u.piles.iter().any(|a| piles.iter().any(|b| a.entity == b.entity))) {
            return Err(Refusal::Busy);
        }
        // Asked again after a lost reply. What it would move now may not be what it moved then.
        if h.books.did(tx) {
            return Ok(());
        }
        let f = self.fighters.get_mut(&who).ok_or(Refusal::Gone)?;
        let was = std::mem::replace(&mut f.kit, kit);
        records.push(fighter_record(who, f));
        records.extend(piles.iter().filter(|r| !r.npc).map(|r| if r.pack.is_empty() { RecordChange::delete(KIND_REMAINS, remains_key(r)) } else { remains_record(r) }));
        let paid: i64 = entries.iter().filter(|e| e.holder.owner == who && e.asset == tl_ledger::Asset::Credits).map(|e| e.amount).sum();
        let out = h.books.commit(Batch { tx, entries, records });
        let f = self.fighters.get_mut(&who).expect("just seen");
        match out {
            Ok(Outcome::Applied) => {
                f.untold = true;
                self.used.extend(off);
                self.lay(piles);
                if paid != 0 {
                    self.say.push(Say::Me(who, GameEvent::Paid { amount: paid, balance: h.books.credits(who) }));
                }
                Ok(())
            }
            Ok(Outcome::AlreadyApplied) => {
                f.kit = was;
                Ok(())
            }
            Err(e) => {
                // It may have been saved all the same, which only the books can say.
                let kit = std::mem::replace(&mut f.kit, was);
                log("saving", e);
                self.unsure.push(made::Unsure { who, tx, kit, off, piles });
                self.settle_up(h);
                Err(Refusal::Busy)
            }
        }
    }

    /// Whose pack this is.
    pub(crate) fn pack_of(&self, id: EntityId) -> Option<AccountId> {
        self.remains.iter().find(|r| r.entity == id).map(|r| r.owner)
    }

    // Guns

    fn work_guns(&mut self, h: &mut Here) {
        let tick = h.tick();
        let mut shots = Vec::new();
        for (who, f) in &mut self.fighters {
            let running = f.input.run && f.foot.grounded;
            f.stamina = (f.stamina + if running { -TICK_DT / 40.0 } else { TICK_DT / 15.0 }).clamp(0.0, 1.0);
            if tick >= f.tell_at && f.burst.is_some() {
                self.say.extend(f.tell_burst(*who));
                f.tell_at = Tick(tick.0 + BURST);
            }
            let (Some(i), Some(stats)) = (f.in_hand, f.stats) else { continue };
            let s = f.body.symptoms(&self.body);
            let Some(spec) = f.kit.guns.get(i).and_then(|g| self.cat.gun(&g.spec)) else { continue };
            let two = !matches!(spec.kind, Kind::Pistol | Kind::Blade);
            if !s.can_hold || f.seated {
                f.draw(&self.cat, None);
                continue;
            }
            let usable = f.able(tick) && f.doing.is_none() && (!two || s.two_hands);
            let loading = f.kit.guns[i].reloading();
            let want = match f.input.gun {
                _ if !usable => Stance::Lowered,
                GunHold::Lowered => Stance::Lowered,
                // Nobody looks along the sights of a gun they are loading.
                GunHold::Aiming if loading => Stance::Ready,
                GunHold::Ready => Stance::Ready,
                GunHold::Aiming => Stance::Aiming,
            };
            if tick.0.is_multiple_of(5) && f.mind.is_none() {
                f.rested = want == Stance::Aiming && lies_on(h.around, &f.foot);
            }
            let holder = f.holder(s.shake);
            // How fast they look about. Being put somewhere else is not turning.
            let was = f.past.iter().rev().nth(1).map_or(f.foot, |p| p.1);
            let turned_by = (f.foot.view_rot() * DVec3::NEG_Z).angle_between(was.view_rot() * DVec3::NEG_Z).to_degrees();
            f.hold.turn(&stats, if was.frame == f.foot.frame { turned_by / TICK_DT } else { 0.0 }, TICK_DT);
            f.hold.step(&stats, want, &holder, TICK_DT / s.slow_hands);
            let dead = tick < f.dead_power && matches!(spec.ammo.energy(), Energy::Beam | Energy::Rail);
            let press = std::mem::take(&mut f.press);
            let input = GunInput { trigger: f.input.trigger && usable && f.hold.can_fire() && !dead, unheard: f.unheard, ..press };
            f.unheard &= !input.trigger;
            let gravity = f.pull(h.around);
            let g = &mut f.kit.guns[i];
            let dt = if g.reloading() { TICK_DT / s.slow_hands } else { TICK_DT };
            // Those the computer runs see to their own guns.
            let dust = if f.mind.is_some() { 0.0 } else { care::dust_at(h.around, &f.foot, &self.data.grit) };
            let events = g.step(spec, &stats, &input, &mut f.kit.pouch, &gun::Around { gravity, dust }, dt);
            let cone = f.kit.guns[i].cone(&stats, f.hold.aimed) + f.hold.stray(&stats);
            for e in events {
                let what = match e {
                    GunEvent::Shot { seed, round: r, kick } => {
                        let kick = if f.rested { kick * RESTED_KICK } else { kick };
                        let (right, up) = f.hold.sway_at(&stats, &holder, tick.0 as f64 * TICK_DT);
                        let from = f.eye();
                        let aim = f.foot.view_rot() * turned(right, up) * DVec3::NEG_Z;
                        // What is judged here is what everyone is told: the same direction, cone and seed.
                        let new = |tick| (Burst { round: round(r), kick: kick as f32, cone: cone as f32, seed, from, shots: Vec::new() }, tick);
                        let fits = |b: &Burst| b.round == round(r) && (f64::from(b.cone) - cone).abs() < 0.3 * cone;
                        if f.burst.as_ref().is_some_and(|(b, _)| !fits(b)) {
                            self.say.extend(f.tell_burst(*who));
                        }
                        let (burst, since) = f.burst.get_or_insert_with(|| new(tick));
                        let fired = Fired::new((tick.0 - since.0) as u8, aim);
                        let (seed, cone) = (burst.seed(burst.shots.len()), f64::from(burst.cone));
                        burst.shots.push(fired);
                        if f.mind.is_none() {
                            let one = Burst { seed, from, shots: vec![Fired::new(0, aim)], ..burst.clone() };
                            self.say.push(Say::Me(*who, GameEvent::Fight(FightEvent::Shots { who: f.id, burst: one })));
                        }
                        // The first is told of at once. The rest wait, so that a fast gun does not
                        // mean a message for every round to everyone about.
                        if tick >= f.tell_at {
                            self.say.extend(f.tell_burst(*who));
                            f.tell_at = Tick(tick.0 + BURST);
                        }
                        let view = DQuat::from_rotation_arc(DVec3::NEG_Z, fired.dir());
                        let frame = h.around.open_frame(&f.foot.pose());
                        if let Some(p) = h.around.pose_in(&Pose { frame: f.foot.frame, pos: from, rot: view }, frame) {
                            let late = if f.input.seen.0 == 0 { 0 } else { tick.0.saturating_sub(f.input.seen.0).min(fighter::PAST as u64) };
                            for (right, up) in gun::pellets(seed, spec.pellets, cone) {
                                let dir = p.rot * turned(right, up) * DVec3::NEG_Z;
                                // Light and heat arrive at once.
                                let speed = if spec.speed > 0.0 { spec.speed } else { stats.far * 1.6 / TICK_DT };
                                shots.push(Bullet {
                                    by: *who,
                                    frame,
                                    pos: p.pos,
                                    vel: dir * speed,
                                    far: 0.0,
                                    most: stats.far * if spec.kind == Kind::Blade { 1.0 } else { 1.6 },
                                    late,
                                    damage: stats.damage,
                                    pierce: stats.pierce,
                                    energy: spec.ammo.energy(),
                                    round: r,
                                    near: stats.near,
                                    half: stats.far,
                                });
                            }
                            f.just_here = false;
                            if f.loan.is_some() {
                                continue; // the walls keep it in
                            }
                            self.noises.push(Noise { by: *who, at: Pose { frame: f.foot.frame, pos: from, rot: DQuat::IDENTITY }, reach: stats.noise_m * self.data.hearing });
                        }
                        continue;
                    }
                    GunEvent::Empty => GunMoment::Empty,
                    GunEvent::TooHot => GunMoment::TooHot,
                    GunEvent::LeverMoving(m) => GunMoment::LeverMoving(m as u8),
                    GunEvent::Rough => GunMoment::Rough,
                    GunEvent::Jammed => GunMoment::Jammed,
                    GunEvent::Cleared => GunMoment::Cleared,
                    GunEvent::ReloadStarted { from_pack, empty } => GunMoment::ReloadStarted { from_pack, empty },
                    GunEvent::Worked => GunMoment::Worked,
                    GunEvent::MagazineOut => GunMoment::MagazineOut,
                    GunEvent::MagazineIn => GunMoment::MagazineIn,
                    GunEvent::Opened => GunMoment::Opened,
                    GunEvent::RoundIn => GunMoment::RoundIn,
                    GunEvent::Closed => GunMoment::Closed,
                    GunEvent::ReloadDone => GunMoment::ReloadDone,
                    GunEvent::NothingToLoad => GunMoment::NothingToLoad,
                    GunEvent::Cycled | GunEvent::Charging(_) | GunEvent::ModeReady(_) => continue,
                };
                f.untold |= matches!(what, GunMoment::ReloadDone | GunMoment::Jammed);
                self.say.push(Say::Near(f.id, None, GameEvent::Fight(FightEvent::Gun { who: f.id, what })));
            }
        }
        self.bullets.extend(shots);
    }

    /// What the sights are on, for those who aim with a range finder. Three times a second.
    fn find_ranges(&mut self, h: &mut Here) {
        /// Beyond this it reads nothing.
        const REACHES: f64 = 1000.0;
        let tick = h.tick();
        if !tick.0.is_multiple_of(SECOND / 3) {
            return;
        }
        let mut stood = shots::Stood::default();
        let read: Vec<_> = self.fighters.iter().filter(|(_, f)| f.mind.is_none() && f.stats.is_some_and(|s| s.ranges)).map(|(who, f)| {
            let aiming = f.hold.aimed > 0.5 && tick >= f.dead_power;
            let frame = h.around.open_frame(&f.foot.pose());
            let eye = Pose { frame: f.foot.frame, pos: f.eye(), rot: f.foot.view_rot() };
            let metres = h.around.pose_in(&eye, frame).filter(|_| aiming).and_then(|p| {
                let along = p.rot * DVec3::NEG_Z * REACHES;
                let wall = h.around.struck(frame, p.pos, along).map(|s| s.part);
                let person = stood.first(h.around, &self.fighters, *who, tick, frame, p.pos, along).map(|m| m.0);
                wall.into_iter().chain(person).reduce(f64::min)
            });
            (*who, metres.map_or(0, |part| (part * REACHES).round() as u16))
        }).collect();
        for (who, range) in read {
            self.fighters.get_mut(&who).expect("just seen").range = range;
        }
    }

    fn fly(&mut self, h: &mut Here) {
        let tick = h.tick();
        let mut going = Vec::new();
        let mut stood = shots::Stood::default();
        let bullets = std::mem::take(&mut self.bullets);
        // Walls do not change while this tick's bullets fly, so each can be asked about on its own.
        let walls = crate::game::side_by_side(&bullets, |b| h.around.struck(b.frame, b.pos, b.along()));
        for (mut b, wall) in bullets.into_iter().zip(walls) {
            let along = b.along();
            let met = stood.first(h.around, &self.fighters, b.by, Tick(tick.0.saturating_sub(b.late)), b.frame, b.pos, along);
            let met = met.filter(|m| wall.is_none_or(|w| m.0 < w.part));
            let solid = met.map(|m| m.0).or(wall.map(|w| w.part));
            let beast = shots::first_beast(h.around, &self.beasts, b.frame, b.pos, along).filter(|m| solid.is_none_or(|s| m.0 < s));
            let (met, part) = if beast.is_some() { (None, beast.map(|m| m.0)) } else { (met, solid) };
            if b.energy == Energy::Blast {
                if let Some(part) = part {
                    let at = b.pos + along * (part - 0.05 / along.length().max(0.05)).max(0.0);
                    self.blast(h, b.by, b.frame, at, &Effect::Frag { damage: b.damage, inner: SHELL.0, outer: SHELL.1 });
                    let id = h.new_id().0;
                    let near = self.fighters.get(&b.by).map(|f| f.id);
                    let went = FightEvent::Went { id, kind: "shell".into(), at: Pose { frame: b.frame, pos: at, rot: DQuat::IDENTITY } };
                    self.say.extend(near.map(|n| Say::Seen(n, GameEvent::Fight(went))));
                    continue;
                }
            } else if let Some((s, on, spot)) = met {
                let far = b.far + along.length() * s;
                let left = 1.0 - 0.5 * ((far - b.near) / (b.half - b.near).max(0.1)).clamp(0.0, 1.0);
                self.blow(h, on, Some(b.by), spot, Blow::shot(b.energy, b.round, b.damage * left, b.pierce), Cause::Shot);
                continue;
            }
            if let Some((s, on)) = beast {
                let far = b.far + along.length() * s;
                let left = 1.0 - 0.5 * ((far - b.near) / (b.half - b.near).max(0.1)).clamp(0.0, 1.0);
                self.wound(h.around, on, b.by, b.damage * left, b.frame, b.pos - along * (b.far / along.length().max(1e-9)));
                continue;
            }
            if let Some(part) = part {
                self.wear_foam(b.frame, b.pos + along * part, 0.03, b.damage);
            }
            b.pos += along;
            b.far += along.length();
            if part.is_none() && b.far < b.most - 0.01 {
                going.push(b);
            }
        }
        self.bullets = going;
    }

    fn strike(&mut self, h: &mut Here, who: AccountId, alive: bool) -> Result<(), Refusal> {
        let tick = h.tick();
        let me = &self.fighters[&who];
        let blade = me.kit.blade.as_ref().and_then(|b| self.cat.blades.iter().find(|x| x.id == *b)).cloned();
        if tick < me.next_swing || (blade.is_none() && !alive) {
            return Err(Refusal::Busy);
        }
        let reach = blade.as_ref().map_or(melee::TAKEDOWN_REACH, |b| b.reach.max(melee::TAKEDOWN_REACH));
        let here = me.foot;
        let ahead = here.view_rot() * DVec3::NEG_Z;
        let near = self.fighters.iter().filter(|(a, f)| **a != who && !f.body.is_dead());
        let near = near.filter_map(|(a, f)| {
            let p = h.around.pose_in(&f.foot.pose(), here.frame)?;
            let to = p.pos - here.pos;
            let flat = to.length();
            (flat < reach + 0.3 && to.normalize_or_zero().dot(ahead) > 0.3).then_some((*a, p, flat))
        });
        let met = near.min_by(|a, b| a.2.total_cmp(&b.2)).filter(|m| in_view(h.around, &here, &self.fighters[&m.0].foot));
        let me = self.fighters.get_mut(&who).expect("asked");
        me.next_swing = Tick(tick.0 + (blade.as_ref().map_or(1.0, |b| b.swing) * f64::from(TICK_HZ)) as u64);
        self.say.push(Say::Seen(me.id, GameEvent::Fight(FightEvent::Swung { who: me.id })));
        let Some((on, p, far)) = met else {
            let eye = here.pos + here.up() * (here.height - 0.4);
            if let (Some(b), Some((_, on))) = (&blade, shots::first_beast(h.around, &self.beasts, here.frame, eye, ahead * (reach + 0.4))) {
                self.wound(h.around, on, who, b.damage, here.frame, here.pos);
                return Ok(());
            }
            // Foam can be hacked away.
            let eye = here.pos + here.up() * (here.height - 0.12);
            if let Some(s) = h.around.struck(here.frame, eye, ahead * reach) {
                self.wear_foam(here.frame, eye + ahead * reach * s.part, 0.05, blade.as_ref().map_or(20.0, |b| b.damage));
            }
            return Ok(());
        };
        let aware = self.fighters[&on].mind.as_ref().is_some_and(|m| m.foe.is_some());
        if self.fighters[&on].body.is_up() && melee::can_take_down(here.pos, p.pos, p.rot * DVec3::NEG_Z, aware) {
            let how = if alive { melee::Takedown::KnockOut } else { melee::Takedown::Kill };
            if melee::take_down(how).alive() {
                self.fighters.get_mut(&on).expect("met").body.knock_out(melee::OUT_COLD_S);
                self.hurt(h, on, Some(who), Limb::Head, 0.0, 0.0, Cause::Blade, false, true);
                self.falls(on);
            } else {
                self.hurt(h, on, Some(who), Limb::Chest, 400.0, 0.0, Cause::Blade, false, true);
            }
            return Ok(());
        }
        if let Some(damage) = blade.as_ref().and_then(|b| melee::swing(b, (far - 0.3).max(0.0))) {
            let side = if (p.rot.inverse() * (here.pos - p.pos)).z < 0.0 { PlateSide::Front } else { PlateSide::Back };
            let spot = Spot { part: BodyPart::Chest, side, tip: false };
            self.blow(h, on, Some(who), spot, Blow { harm: Harm::Blade, damage, pierce: 0.0, burn: 0.0 }, Cause::Blade);
        }
        Ok(())
    }

    // Thrown things

    fn throw(&mut self, h: &mut Here, who: AccountId, kind: &str, dir: DVec3) -> Result<(), Refusal> {
        let tick = h.tick();
        if !dir.is_finite() || dir.length() < 0.1 || self.law.prison.left(who, h.now).is_some() {
            return Err(Refusal::Invalid);
        }
        let f = self.fighters.get_mut(&who).ok_or(Refusal::Gone)?;
        let have = f.kit.thrown.get_mut(kind).filter(|n| **n > 0).ok_or(Refusal::Gone)?;
        if tick < f.next_throw {
            return Err(Refusal::Busy);
        }
        *have -= 1;
        (f.next_throw, f.untold) = (Tick(tick.0 + SECOND), true);
        let from = Pose { frame: f.foot.frame, pos: f.eye(), rot: DQuat::from_rotation_arc(DVec3::NEG_Z, dir.normalize()) };
        let vel = f.foot.vel;
        self.let_fly(h, who, kind, &from, vel, THROW)
    }

    fn flare(&mut self, h: &mut Here, who: AccountId) -> Result<(), Refusal> {
        let f = self.fighters.get_mut(&who).ok_or(Refusal::Gone)?;
        if f.body.is_dead() || h.tick() < f.next_throw {
            return Err(Refusal::Busy);
        }
        f.next_throw = Tick(h.tick().0 + 20 * SECOND);
        let from = Pose { frame: f.foot.frame, pos: f.foot.pos + f.foot.up() * 0.5, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, f.foot.up()) };
        self.let_fly(h, who, "flare", &from, DVec3::ZERO, 22.0)
    }

    fn let_fly(&mut self, h: &mut Here, who: AccountId, kind: &str, from: &Pose, vel: DVec3, speed: f64) -> Result<(), Refusal> {
        let foot = self.fighters[&who].foot;
        let frame = h.around.open_frame(&foot.pose());
        let p = h.around.pose_in(from, frame).ok_or(Refusal::Gone)?;
        let turn = p.rot * from.rot.inverse();
        let fly = Flying::throw(p.pos, turn * vel, p.rot * DVec3::NEG_Z, speed);
        let t = Tossed { id: h.new_id().0, by: who, kind: kind.into(), frame, fly, on: DVec3::Y };
        let e = FightEvent::Thrown { id: t.id, kind: kind.into(), at: p, vel: fly.vel };
        self.say.push(Say::Seen(self.fighters[&who].id, GameEvent::Fight(e)));
        self.tossed.push(t);
        Ok(())
    }

    fn toss(&mut self, h: &mut Here) {
        let tick = h.tick();
        for mut t in std::mem::take(&mut self.tossed) {
            // The client draws a flare by itself. Here it only has to end.
            let Some(spec) = self.cat.thrown.iter().find(|s| s.id == t.kind) else { continue };
            let gravity = h.around.weight(t.frame, t.fly.pos);
            let ray = |a: DVec3, b: DVec3| h.around.struck(t.frame, a, b - a).map(|s| Contact { point: a + (b - a) * s.part, normal: s.normal });
            let effect = match t.fly.step(spec, gravity, 0.004, &ray, TICK_DT) {
                Some(ThrownEvent::Goes(e)) => Some(e),
                Some(ThrownEvent::Fizzled) => None,
                other => {
                    if let Some(ThrownEvent::Touched(c)) = other {
                        t.on = c.normal;
                    }
                    self.tossed.push(t);
                    continue;
                }
            };
            let at = Pose { frame: t.frame, pos: t.fly.pos, rot: DQuat::IDENTITY };
            // Whoever threw it may have gone; then nobody is told, and the client's own copy ends.
            if let Some(f) = self.fighters.get(&t.by) {
                self.say.push(Say::Seen(f.id, GameEvent::Fight(FightEvent::Went { id: t.id, kind: t.kind.clone(), at })));
            }
            let Some(effect) = effect else { continue };
            let until = |s: f64| Tick(tick.0 + (s * f64::from(TICK_HZ)) as u64);
            match effect {
                Effect::Frag { .. } => {
                    self.noises.push(Noise { by: t.by, at, reach: 150.0 });
                    if let Some(f) = self.fighters.get_mut(&t.by) {
                        f.just_here = false;
                    }
                    self.blast(h, t.by, t.frame, t.fly.pos, &effect);
                }
                Effect::Smoke { radius, seconds } => self.smoke.push(Smoke { frame: t.frame, pos: t.fly.pos + DVec3::Y * 1.0, radius, until: until(seconds) }),
                Effect::Flash { radius, seconds } => {
                    for f in self.fighters.values_mut() {
                        let Some(p) = h.around.pose_in(&Pose { pos: f.eye(), ..f.foot.pose() }, t.frame) else { continue };
                        if p.pos.distance(t.fly.pos) < radius && h.around.clear(t.frame, t.fly.pos, p.pos) {
                            f.blind = until(seconds);
                        }
                    }
                }
                Effect::Pulse { radius, seconds } => {
                    for f in self.fighters.values_mut() {
                        if apart(h.around, &f.foot.pose(), &at) < radius {
                            f.dead_power = until(seconds);
                        }
                    }
                }
                // Out in space it has nothing to hold on to that stays put.
                Effect::Foam { .. } | Effect::Light { .. } if t.frame == FrameId::System => {}
                Effect::Foam { opening_m2, grows, strength } => {
                    let (pose, size) = stuck::foam_shape(h.around, t.frame, t.fly.pos, t.on, opening_m2);
                    let stuck = Stuck { id: h.new_id(), by: t.by, kind: t.kind.clone(), pose, size, left: strength, until: Tick(0) };
                    self.growing.push(Growing { stuck, sets: until(grows) });
                }
                Effect::Light { seconds, .. } => {
                    let pose = Pose { rot: DQuat::from_rotation_arc(DVec3::Y, t.on), ..at };
                    self.stick(Stuck { id: h.new_id(), by: t.by, kind: t.kind.clone(), pose, size: DVec3::ZERO, left: 1.0, until: until(seconds) });
                }
            }
        }
        self.smoke.retain(|s| s.until > tick);
        self.set_foam(h.around, tick);
        self.mend_cameras(h);
    }

    fn blast(&mut self, h: &mut Here, by: AccountId, frame: FrameId, at: DVec3, effect: &Effect) {
        self.wear_foam(frame, at, 0.5, effect.blast(0.0) * 4.0);
        let met: Vec<_> = self.fighters.iter().filter(|(_, f)| !f.body.is_dead()).filter_map(|(who, f)| {
            let p = h.around.pose_in(&Pose { pos: f.foot.centre(), ..f.foot.pose() }, frame)?;
            let damage = effect.blast(p.pos.distance(at));
            (damage > 1.0 && h.around.clear(frame, at, p.pos)).then(|| (*who, damage, p.rot.inverse() * (at - p.pos)))
        }).collect();
        let hit: Vec<_> = self.beasts.iter().filter_map(|b| {
            let p = h.around.pose_in(&b.pose, frame)?;
            let mid = p.pos + p.up() * b.shape[0].0.y;
            // From its skin, not its middle: some of them are as big as a house.
            let damage = effect.blast((mid.distance(at) - b.shape[0].2).max(0.0));
            (damage > 1.0 && h.around.clear(frame, at, mid)).then_some((b.id, damage))
        }).collect();
        for (on, damage) in hit {
            self.wound(h.around, on, by, damage, frame, at);
        }
        for (on, damage, from) in met {
            let side = if from.z < 0.0 { PlateSide::Front } else { PlateSide::Back };
            for (part, share) in [(BodyPart::Chest, 0.7), (BodyPart::LeftLeg, 0.3), (BodyPart::RightLeg, 0.3)] {
                let blow = Blow { harm: Harm::Shot(Energy::Blast), damage: damage * share, pierce: 0.0, burn: 0.0 };
                self.blow(h, on, Some(by), Spot { part, side, tip: false }, blow, Cause::Blast);
            }
        }
    }

    fn wound(&mut self, around: &Around, on: EntityId, by: AccountId, damage: f64, frame: FrameId, from: DVec3) {
        let Some(b) = self.beasts.iter().find(|b| b.id == on) else { return };
        let from = around.pose_in(&Pose { frame, pos: from, rot: DQuat::IDENTITY }, b.pose.frame).map_or(b.pose.pos, |p| p.pos);
        if let Some(by) = self.fighters.get(&by) {
            self.wounds.push(Wound { on, by: by.id, damage, from });
        }
    }

    /// Whether this one has just fired, for whatever has ears.
    pub fn loud(&self, who: AccountId) -> bool {
        self.noises.iter().any(|n| n.by == who)
    }

    /// Teeth, claws and feet of animals.
    pub(crate) fn bitten(&mut self, h: &mut Here, on: EntityId, damage: f64, crushed: bool) {
        let Ok(who) = self.who(on) else { return };
        if crushed {
            return self.hurt(h, who, None, Limb::Chest, damage, 0.0, Cause::Blast, false, true);
        }
        // Low and from in front, where plates help.
        let part = [BodyPart::LeftLeg, BodyPart::RightLeg, BodyPart::LeftArm, BodyPart::RightArm][self.rng.random_range(0..4)];
        let spot = Spot { part, side: PlateSide::Front, tip: false };
        self.blow(h, who, None, spot, Blow { harm: Harm::Blade, damage, pierce: 0.0, burn: 0.0 }, Cause::Blade);
    }

    // Harm

    /// Something lands on someone, who may be wearing a plate there.
    fn blow(&mut self, h: &mut Here, on: AccountId, by: Option<AccountId>, spot: Spot, blow: Blow, cause: Cause) {
        if self.at_range(on, by) {
            return;
        }
        let Some(f) = self.fighters.get_mut(&on).filter(|f| !f.body.is_dead()) else { return };
        let w = f.kit.worn.take(&self.cat.armour, spot, blow);
        f.torn |= w.tear;
        f.untold |= w.stopped > 0.0;
        let lasting = w.flesh + w.burn > 6.0;
        self.hurt(h, on, by, limb(spot.part), w.flesh, w.burn, cause, w.stopped > w.flesh, lasting);
    }

    /// Harm that has reached the body, and everything that follows from it. Ship combat calls this
    /// for people aboard, with no plate.
    #[allow(clippy::too_many_arguments)]
    pub fn hurt(&mut self, h: &mut Here, on: AccountId, by: Option<AccountId>, limb: Limb, amount: f64, burn: f64, cause: Cause, plate: bool, lasting: bool) {
        if self.at_range(on, by) {
            return;
        }
        let tick = h.tick();
        let Some(f) = self.fighters.get_mut(&on).filter(|f| !f.body.is_dead()) else { return };
        let bad = |f: &Fighter| limb == Limb::Head && f.body.harm(limb) >= self.body.steps.1;
        let was_bad = bad(f);
        let then = f.body.harm_by(&self.body, limb, amount, burn, cause);
        if bad(f) && !was_bad && !f.is_npc() {
            // Chance of its own, so that a scar changes nothing about how the fight goes on.
            f.scar(&mut StdRng::seed_from_u64(tick.0));
        }
        let id = f.id;
        if let Some(by) = by.filter(|b| *b != on) {
            f.hurt_by = Some((by, tick));
        }
        if lasting && f.doing.is_some() {
            f.doing = None;
        }
        f.resting = None;
        // Those about need not hear of every round that lands.
        let event = GameEvent::Fight(FightEvent::Struck { who: id, limb, plate });
        if tick.0 >= f.struck_at.0 + STRUCK || f.struck_at.0 == 0 {
            f.struck_at = tick;
            self.say.push(Say::Near(id, by, event));
        } else if f.mind.is_none() {
            self.say.push(Say::Me(on, event));
        }
        if let (Some(by), true) = (by, cause != Cause::Blast) {
            let at = self.fighters.get(&by).filter(|b| b.id != id).map(|b| b.foot.pose());
            if let Some(at) = at {
                let s = self.stung.entry(on).or_insert((at, 0.0));
                (s.0, s.1) = (at, s.1 + amount + burn);
            }
        }
        if let Some(by) = by.filter(|b| *b != on) {
            let fell = matches!(then, Hurt::WentDown | Hurt::Died);
            let new = FightEvent::Hit { who: id, limb, plate, fell };
            self.hits.entry(by).and_modify(|e| {
                if let FightEvent::Hit { who, limb: l, plate: p, fell: f } = e {
                    // The best of them counts.
                    let head = limb == Limb::Head;
                    if fell && !*f || head && *l != Limb::Head {
                        (*who, *l) = (id, limb);
                    }
                    (*p, *f) = (*p && plate, *f || fell);
                }
            }).or_insert(new);
        }
        self.minds_a_hit(h.around, on, by);
        if let Some(by) = by {
            self.judge(h, by, on, then == Hurt::Died, lasting);
        }
        match then {
            Hurt::WentDown => self.falls(on),
            Hurt::Died => self.dies(h, on),
            _ => {}
        }
    }

    /// For test worlds: a scar without the wound.
    pub fn scar(&mut self, who: AccountId) -> Result<(), Refusal> {
        self.fighters.get_mut(&who).ok_or(Refusal::Gone)?.scar(&mut self.rng);
        Ok(())
    }

    fn falls(&mut self, who: AccountId) {
        let Some(f) = self.fighters.get_mut(&who) else { return };
        f.draw(&self.cat, None);
        (f.doing, f.given_up, f.resting) = (None, false, None);
    }

    /// The legs take a hard landing.
    fn land(&mut self, h: &mut Here) {
        let hard: Vec<_> = self.fighters.iter().filter(|(_, f)| f.foot.landed_at > self.body.fall_from && !f.seated).map(|(w, f)| (*w, f.foot.landed_at)).collect();
        for (who, speed) in hard {
            match self.fighters.get_mut(&who).and_then(|f| f.body.land(&self.body, speed)) {
                Some(Hurt::Died) => self.dies(h, who),
                Some(Hurt::WentDown) => self.falls(who),
                _ => {}
            }
        }
    }

    /// Whether the law minds, and who saw.
    fn judge(&mut self, h: &mut Here, by: AccountId, on: AccountId, died: bool, lasting: bool) {
        if by == on || self.side(by).is_some() || self.posts.iter().any(|p| npc_account(&p.key) == by) {
            return;
        }
        let outlaw = self.side(on) == Some(Side::Outlaw);
        let Self { fighters, law, alarm, .. } = self;
        let Some(b) = fighters.get(&on) else { return };
        // Whoever left the game before their victim bled to death still answers for it.
        let a = fighters.get(&by).unwrap_or(b);
        let area = law::area(h.around.outside_frame(&outside(h.around, &b.foot.pose())));
        // One is enough, so who is quick to ask goes first: who was hurt, the cameras, then everyone near.
        let witnesses = || {
            if b.online && !died {
                return vec![(Witness::Person, false)];
            }
            if cameras::seen(&self.cameras, &self.stuck, &self.smoke, h.around, [&a.foot, &b.foot]) {
                return vec![(Witness::Camera, false)];
            }
            let saw = |(w, f): (&AccountId, &Fighter)| {
                *w != by && *w != on && f.online && f.body.is_up()
                    && f.mind.as_ref().is_none_or(|m| self.data.kinds[&m.kind].side != Side::Outlaw)
                    && apart(h.around, &f.foot.pose(), &b.foot.pose()) < WITNESS
                    && (in_view(h.around, &f.foot, &a.foot) || in_view(h.around, &f.foot, &b.foot))
            };
            fighters.iter().any(saw).then_some((Witness::Person, false)).into_iter().collect()
        };
        let ties = if b.is_npc() { law::Ties::default() } else { (h.ties)(by, on) };
        let on_duty = law.office.on_shift(by) && (law.book.sentence(on) > 0 || alarm.contains_key(&on));
        let harm = law::Harm { by, on, died, lasting, outlaw, on_duty, ties };
        let (warn, crime) = law.harmed(&harm, area, witnesses, h.now);
        self.accuse(h, &harm, area, warn, crime);
    }

    /// Tells both sides what the law made of it, and the guards.
    fn accuse(&mut self, h: &Here, harm: &law::Harm, area: &'static str, warn: bool, crime: Option<(u64, tl_law::Crime)>) {
        let (by, on) = (harm.by, harm.on);
        if warn {
            self.me(by, FightEvent::Warning);
        }
        if let Some((id, crime)) = crime {
            if let Some(f) = self.fighters.get(&by) {
                self.law.names.insert(by, f.name.clone());
            }
            // What friends do to each other brings no guards, and no marshals.
            if !harm.ties.linked {
                self.alarm.insert(by, Tick(h.tick().0 + ALARM));
                self.raise(h, crime, by, on, area);
                if self.law.office.on_shift(by) {
                    self.law.office.strike(by, &mut self.law.book, h.now);
                }
            }
            if crime == tl_law::Crime::Assault {
                let name = self.fighters.get(&by).map_or("Someone who has left".into(), |f| f.name.clone());
                self.me(on, FightEvent::Wronged { by: name, crime: id });
            }
        }
    }

    /// One ship's fire landed on another. `hull` is false for what its shield took whole.
    /// The ship that was hit reports it by itself, so no one else has to see.
    pub fn ship_hit(&mut self, h: &mut Here, by: AccountId, on: AccountId, at: &Pose, hull: bool) {
        let place = h.around.outside_frame(at);
        self.ship_stopped(h, by, on, place, hull);
    }

    /// The same for a damper, which reaches so far that its caller says whose law it falls under. `hull`
    /// is whether it cost them their crossing.
    pub fn ship_stopped(&mut self, h: &mut Here, by: AccountId, on: AccountId, place: FrameId, hull: bool) {
        let area = law::area(place);
        let on_duty = self.law.office.on_shift(by) && self.law.book.sentence(on) > 0;
        let harm = law::Harm { by, on, died: false, lasting: hull, outlaw: false, on_duty, ties: (h.ties)(by, on) };
        let (warn, crime) = self.law.harmed(&harm, area, || vec![(Witness::Person, false)], h.now);
        self.accuse(h, &harm, area, warn, crime);
    }

    /// Fire, blast or a hard knock hurt someone inside their ship, by nobody's hand that can be named.
    pub fn hurt_aboard(&mut self, h: &mut Here, on: EntityId, damage: f64, burnt: bool) {
        let Some(who) = self.fighters.iter().find(|(_, f)| f.id == on).map(|(a, _)| *a) else { return };
        const LIMBS: [Limb; 6] = [Limb::Head, Limb::Chest, Limb::LeftArm, Limb::RightArm, Limb::LeftLeg, Limb::RightLeg];
        if !burnt {
            let limb = LIMBS[self.rng.random_range(0..LIMBS.len())];
            return self.hurt(h, who, None, limb, damage, 0.0, Cause::Blast, false, true);
        }
        // Fire comes a little every tick and all over, so nobody is told of each lick of it.
        let Some(f) = self.fighters.get_mut(&who).filter(|f| !f.body.is_dead()) else { return };
        for limb in LIMBS {
            match f.body.harm_by(&self.body, limb, damage / 6.0, 0.0, Cause::Burn) {
                Hurt::WentDown => return self.falls(who),
                Hurt::Died => return self.dies(h, who),
                _ => {}
            }
        }
    }

    fn forgive(&mut self, _: &mut Here, who: AccountId, crime: u64) -> Result<(), Refusal> {
        let by = self.fighters.keys().copied().find(|by| self.law.book.forgive(who, *by, crime)).ok_or(Refusal::Gone)?;
        self.alarm.remove(&by);
        self.law.unsaved = true;
        Ok(())
    }

    // Telling

    fn tell(&mut self, tick: Tick) {
        for (who, e) in std::mem::take(&mut self.hits) {
            self.me(who, e);
        }
        for (who, (from, amount)) in std::mem::take(&mut self.stung) {
            self.me(who, FightEvent::Stung { from, hard: (amount / 40.0).min(1.0) as f32 });
        }
        let Self { fighters, law, cat, body, say, .. } = self;
        for (who, f) in fighters.iter_mut() {
            let id = f.id;
            let mut seen = |e| say.push(Say::Seen(id, GameEvent::Fight(e)));
            let how = f.fettle();
            if how != f.told.fettle {
                seen(FightEvent::Fettle { who: id, how });
                f.told.fettle = how;
            }
            let gun = f.in_hand.and_then(|i| f.kit.guns.get(i)).map(|g| (g.spec.clone(), g.parts.clone()));
            let hold = if gun.is_some() && f.able(tick) { f.input.gun } else { GunHold::Lowered };
            let power = f.body.is_up() && tick >= f.dead_power;
            let lit = f.lit && power && gun.is_some() && f.stats.is_some_and(|s| s.light_m > 0.0);
            if f.told.holding.1 != hold || f.told.holding.0 != gun || f.told.holding.2 != lit {
                f.told.holding = (gun.clone(), hold, lit);
                seen(FightEvent::Holding { who: id, gun, hold, lit });
            }
            let npc = f.is_npc();
            let wanted = law.book.is_outlaw(*who);
            if wanted != f.told.wanted && !npc {
                f.told.wanted = wanted;
                seen(FightEvent::Wanted { who: id, wanted });
            }
            if f.untold || f.worn_waits.is_some_and(|t| tick >= t) {
                let wearing = f.wearing();
                let was = &f.told.wearing;
                // In a fight plates wear with every hit. That can wait a little, other clothes cannot.
                let dressed = (wearing.1, wearing.2) != (was.1, was.2) || !wearing.0.iter().map(|p| &p.0).eq(was.0.iter().map(|p| &p.0));
                if wearing == *was {
                    f.worn_waits = None;
                } else if dressed || f.worn_waits.is_some_and(|t| tick >= t) {
                    f.worn_waits = None;
                    f.told.wearing.clone_from(&wearing);
                    seen(FightEvent::Wearing { who: id, pieces: wearing.0, paint: wearing.1, scars: wearing.2 });
                } else if f.worn_waits.is_none() {
                    f.worn_waits = Some(Tick(tick.0 + WORN));
                }
            }
            if f.untold {
                let guns = f.slung();
                if guns != f.told.slung {
                    f.told.slung.clone_from(&guns);
                    seen(FightEvent::Slung { who: id, guns });
                }
            }
            if npc {
                f.untold = false;
                continue;
            }
            let mut me = |e| say.push(Say::Me(*who, GameEvent::Fight(e)));
            if std::mem::take(&mut f.untold) {
                f.told.care = f.care();
                me(FightEvent::Kit(Box::new(f.kit.card(cat, f.in_hand))));
            }
            let left = if let Life::Down { left } = f.body.life { Some(left as f32) } else { None };
            let s = f.body.symptoms(body);
            // Someone down is told that by `left`; their legs may be sound.
            let can_run = s.can_run || !f.body.is_up();
            let blur = s.blur.max(f64::from(tick < f.blind)) as f32;
            let blood = f.body.blood as f32;
            let coarse = (f.body.bleeding(), (blood * 50.0) as i32, (blur * 20.0) as i32, left.map_or(-1, |l| l as i32), can_run);
            if f.told.hurt != Some(coarse) {
                f.told.hurt = Some(coarse);
                me(FightEvent::Hurt { bleeding: coarse.0, blood, blur, can_run, left });
            }
            if tick.0.is_multiple_of(3) {
                let hands = hands(cat, f, body);
                if hands != f.told.hands {
                    f.told.hands = hands;
                    me(FightEvent::Hands(hands));
                }
                let record = law.card(*who);
                if record != f.told.record {
                    f.told.record.clone_from(&record);
                    me(FightEvent::Record(record));
                }
            }
        }
    }

    // For tests

    #[doc(hidden)]
    pub fn body_of(&self, who: AccountId) -> Option<&Body> {
        self.fighters.get(&who).map(|f| &f.body)
    }
    #[doc(hidden)]
    pub fn harm_for_test(&mut self, h: &mut Here, on: AccountId, by: Option<AccountId>, limb: Limb, amount: f64) {
        self.hurt(h, on, by, limb, amount, 0.0, Cause::Shot, false, true);
    }
    #[doc(hidden)]
    pub fn take_in_for_test(&mut self, h: &mut Here, on: AccountId) {
        self.take_in(h, on);
    }

    pub fn charge_for_test(&mut self, h: &Here, crime: tl_law::Crime, by: AccountId, on: AccountId) {
        self.law.report(crime, by, Some(on), "vantry", false, vec![(Witness::Person, false)], h.now);
    }

    /// The police's book, the marshals' office and the prison.
    #[doc(hidden)]
    pub fn law_for_test(&mut self) -> (&mut tl_law::LawBook, &mut tl_law::marshal::MarshalOffice, &mut tl_law::prison::Prison) {
        (&mut self.law.book, &mut self.law.office, &mut self.law.prison)
    }

    /// Seconds they still have to serve.
    pub fn sentence_left(&self, who: AccountId, now: i64) -> Option<i64> {
        self.law.prison.left(who, now)
    }

    pub fn kit_for_test(&mut self, who: AccountId) -> &mut Kit {
        &mut self.fighters.get_mut(&who).expect("joined").kit
    }
    #[doc(hidden)]
    pub fn give_supplies_for_test(&mut self, who: AccountId, n: u32) {
        self.fighters.get_mut(&who).expect("joined").kit.supplies += n;
    }
    /// This gun in hand, set to keep firing, with twelve magazines.
    #[doc(hidden)]
    pub fn arm_for_test(&mut self, who: AccountId, gun: &str) {
        let f = self.fighters.get_mut(&who).expect("joined");
        f.kit.arm(&self.cat, gun, 12);
        f.draw(&self.cat, Some(f.kit.guns.len() - 1));
        f.press.next_mode = true;
    }
    #[doc(hidden)]
    pub fn record_of(&self, who: AccountId) -> tl_core::fight::RecordCard {
        self.law.card(who)
    }
    #[doc(hidden)]
    pub fn kit_of(&self, who: AccountId) -> Option<&Kit> {
        self.fighters.get(&who).map(|f| &f.kit)
    }
    pub fn is_wanted(&self, who: AccountId) -> bool {
        self.law.book.is_outlaw(who)
    }
    #[doc(hidden)]
    pub fn fighter(&self, who: AccountId) -> Option<&Fighter> {
        self.fighters.get(&who)
    }
    /// The computer's people here now: who, what kind, and where.
    #[doc(hidden)]
    pub fn people(&self) -> Vec<(EntityId, AccountId, String, Pose)> {
        self.fighters.iter().filter_map(|(a, f)| Some((f.id, *a, f.mind.as_ref()?.kind.clone(), f.foot.pose()))).collect()
    }
    /// Every round, thrown thing and dressing there is, in kits and in packs left behind.
    #[doc(hidden)]
    pub fn count(&self) -> (u32, u32, u32) {
        let pouch = |p: &gun::Pouch| p.belt.iter().chain(&p.pack).map(|m| m.count).sum::<u32>() + p.loose.values().sum::<u32>();
        let mut all = (0, 0, 0);
        for f in self.fighters.values().filter(|f| !f.is_npc()) {
            all.0 += pouch(&f.kit.pouch) + f.kit.guns.iter().map(|g| g.loaded()).sum::<u32>();
            all.1 += f.kit.thrown.values().sum::<u32>();
            all.2 += f.kit.dressings;
            all.0 += f.kit.bag.iter().map(|s| if let Stored::Gun(g) = s { g.loaded() } else { 0 }).sum::<u32>();
        }
        for r in self.remains.iter().filter(|r| !r.npc) {
            all.0 += pouch(&r.pack.pouch);
            all.1 += r.pack.thrown.values().sum::<u32>();
            all.2 += r.pack.dressings;
        }
        all
    }
}

fn hands(cat: &Catalogue, f: &Fighter, body: &BodySpec) -> Hands {
    let (Some((g, spec)), Some(stats)) = (f.gun(cat), f.stats) else { return Hands::default() };
    let s = f.body.symptoms(body);
    let holder = f.holder(s.shake);
    // Rounded, so that nothing is sent while nothing changes.
    let r = |x: f64| ((x * 50.0).round() / 50.0) as f32;
    Hands {
        raised: r(f.hold.raised),
        aimed: r(f.hold.aimed),
        sway: r(f.hold.sway(&stats, &holder)),
        cone: r(g.cone(&stats, f.hold.aimed) + f.hold.stray(&stats)),
        heat: r(g.heat),
        loaded: g.loaded(),
        spare: f.kit.pouch.rounds(spec.ammo),
        jammed: g.jammed,
        reloading: g.reloading(),
        winded: r(f.hold.winded),
        rested: f.rested,
        range: if stats.ranges { f.range } else { 0 },
    }
}

/// A pose out of any ship it is in.
fn outside(around: &Around, pose: &Pose) -> Pose {
    match pose.frame {
        FrameId::Interior(id) => around.ships.iter().find(|s| s.id == id).map_or(*pose, |s| pose.out_of(&s.pose)),
        _ => *pose,
    }
}

fn fighter_record(who: AccountId, f: &Fighter) -> RecordChange {
    RecordChange::put(KIND_FIGHTER, key(who), serde_json::to_vec(&f.saved()).expect("finite numbers"))
}

fn remains_key(r: &Remains) -> String {
    let n = if r.nth == 0 { String::new() } else { format!("-{:x}", r.nth) };
    format!("{}-{}{n}", key(r.owner), r.since)
}

fn remains_record(r: &Remains) -> RecordChange {
    let saved = SavedRemains { owner: r.owner, name: r.name.clone(), pose: r.pose, since: r.since, nth: r.nth, pack: r.pack.clone() };
    RecordChange::put(KIND_REMAINS, remains_key(r), serde_json::to_vec(&saved).expect("finite numbers"))
}

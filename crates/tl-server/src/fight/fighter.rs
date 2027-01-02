//! One person as a fighter: their body, what they carry and how they hold it.

use super::{npc::Mind, Say};
use crate::game::copies::Copy;
use rand::Rng;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, VecDeque};
use tl_body::{Body, Grade};
use tl_core::{
    fight::{BagCard, Burst, CrewCard, Fettle, GunCard, GunHold, Hands, KitCard, MadeCard, MagazineCard, NeedsCard, Paint, PieceCard, RecordCard, RoundKind, Scars, StoredCard, Threat, Work},
    person::Outside,
    AccountId, EntityId, FrameId, ItemId, Tick,
};
use tl_foot::{FootInput, FootState};
use tl_gear::{
    armour::{Piece, PieceSlot, Weight, Worn},
    catalogue::{Ammo, Catalogue, Feed, GunSpec, Kind, Maker},
    gun::{Gun, GunInput, Magazine, Pouch, Round},
    hold,
    made::Made,
    room,
    stats::Stats,
};

/// Guns a person can carry, and of those how many may be longer than a pistol.
pub const MOST_GUNS: usize = 3;
pub const MOST_LONG: usize = 2;
/// Ticks of the past kept, to judge shots by what the shooter saw. A third of a second.
pub const PAST: usize = 10;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Stored {
    Gun(Gun),
    Piece(Piece),
    Part(String),
    Blade(String),
}

/// What dying does not take, what it does, and what waits at home.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Kit {
    pub worn: Worn,
    pub guns: Vec<Gun>,
    pub blade: Option<String>,
    #[serde(with = "pouch")]
    pub pouch: Pouch,
    pub thrown: BTreeMap<String, u32>,
    pub dressings: u32,
    /// Medical supplies for a ship's sick bay.
    #[serde(default)]
    pub supplies: u32,
    pub stored: Vec<Stored>,
    #[serde(default)]
    pub paint: Paint,
    /// Spare gear in the backpack. Ammunition, dressings and the like are in the fields above.
    #[serde(default)]
    pub bag: Vec<Stored>,
    /// What comes in numbers, put by in the locker. Its `gear` stays empty: that is `stored`.
    #[serde(default)]
    pub kept: Pack,
    /// Kept with what is theirs, so that a clinic's work and its price are in one save.
    #[serde(default)]
    pub scars: Scars,
}

/// What a body keeps in its backpack until someone takes it.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Pack {
    #[serde(with = "pouch")]
    pub pouch: Pouch,
    pub thrown: BTreeMap<String, u32>,
    pub dressings: u32,
    #[serde(default)]
    pub supplies: u32,
    #[serde(default)]
    pub gear: Vec<Stored>,
}

/// JSON keys are text, and loose rounds are keyed by two things.
mod pouch {
    use super::*;
    #[derive(Serialize, Deserialize)]
    struct Saved {
        belt: Vec<Magazine>,
        pack: Vec<Magazine>,
        loose: Vec<(Ammo, Round, u32)>,
    }
    pub fn serialize<S: serde::Serializer>(p: &Pouch, s: S) -> Result<S::Ok, S::Error> {
        let loose = p.loose.iter().filter(|(_, n)| **n > 0).map(|((a, r), n)| (*a, *r, *n)).collect();
        Saved { belt: p.belt.clone(), pack: p.pack.clone(), loose }.serialize(s)
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(d: D) -> Result<Pouch, D::Error> {
        let s = Saved::deserialize(d)?;
        Ok(Pouch { belt: s.belt, pack: s.pack, loose: s.loose.into_iter().map(|(a, r, n)| ((a, r), n)).collect() })
    }
}

impl Pack {
    pub fn is_empty(&self) -> bool {
        let p = &self.pouch;
        p.belt.is_empty() && p.pack.is_empty() && p.loose.values().all(|n| *n == 0) && self.thrown.values().all(|n| *n == 0) && self.dressings == 0 && self.supplies == 0 && self.gear.is_empty()
    }
}

impl Kit {
    /// What every new player owns: a light Dray & Sons suit and a small pistol.
    pub fn starting(cat: &Catalogue) -> Self {
        let mut kit = Kit { dressings: 3, ..Self::default() };
        kit.dress(cat, Maker::Dray, Weight::Light, &PieceSlot::ALL);
        kit.arm(cat, "dray_courier", 2);
        kit
    }

    pub fn dress(&mut self, cat: &Catalogue, maker: Maker, weight: Weight, slots: &[PieceSlot]) {
        for slot in PieceSlot::ALL.into_iter().filter(|s| slots.contains(s)) {
            self.worn.put_on(&cat.armour, Piece::new(maker, weight, slot)).expect("inner layers come first in ALL");
        }
    }

    /// Adds a loaded gun and this many more fillings for it.
    pub fn arm(&mut self, cat: &Catalogue, id: &str, spares: u32) {
        let spec = cat.gun(id).unwrap_or_else(|| panic!("no gun called {id}"));
        let mut gun = Gun::new(spec, tl_ledger::derive_id(id, &[self.guns.len() as u128]) as u64);
        match spec.feed {
            Feed::Magazine => gun.mag = Some(full(spec)),
            _ => gun.mag.as_mut().expect("made with one").count = spec.capacity,
        }
        for _ in 0..spares {
            self.pack_filling(spec);
        }
        self.guns.push(gun);
    }

    fn pack_filling(&mut self, spec: &GunSpec) {
        match spec.feed {
            Feed::Magazine => self.pouch.belt.push(full(spec)),
            _ => *self.pouch.loose.entry((spec.ammo, Round::Standard)).or_default() += spec.capacity,
        }
    }

    /// For test worlds: medium armour, these guns and up to seven fillings for each, but never so many that
    /// they slow a person to a crawl. Each gun gets one whatever it weighs.
    pub fn arm_for_trying(&mut self, cat: &Catalogue, guns: &[String]) {
        guns.iter().for_each(|g| self.arm(cat, g, 1));
        self.dress(cat, Maker::Ostrell, Weight::Medium, &PieceSlot::ALL);
        self.thrown.extend([("ostrell_frag".into(), 3), ("dray_smoke".into(), 2)]);
        for _ in 1..7 {
            for spec in guns.iter().filter_map(|g| cat.gun(g)) {
                let before = self.pouch.clone();
                self.pack_filling(spec);
                if self.worn.totals(&cat.armour, self.load_kg(cat)).slower > 0.4 {
                    self.pouch = before;
                }
            }
        }
    }

    pub fn may_carry(&self, cat: &Catalogue, new: &GunSpec) -> bool {
        let long = |g: &GunSpec| g.kind != Kind::Pistol;
        let have = self.guns.iter().filter(|g| cat.gun(&g.spec).is_some_and(long)).count();
        self.guns.len() < MOST_GUNS && (!long(new) || have < MOST_LONG)
    }

    /// Dying: what was worn and held comes back worse for wear, and the backpack stays behind.
    pub fn die(&mut self) -> Pack {
        self.worn.after_death();
        for g in &mut self.guns {
            g.condition = (g.condition - 0.1).max(0.0);
        }
        self.open_bag()
    }

    pub fn gain(&mut self, pack: Pack) {
        self.pouch.belt.extend(pack.pouch.belt);
        self.pouch.pack.extend(pack.pouch.pack);
        for (k, n) in pack.pouch.loose {
            *self.pouch.loose.entry(k).or_default() += n;
        }
        for (k, n) in pack.thrown {
            *self.thrown.entry(k).or_default() += n;
        }
        self.dressings += pack.dressings;
        self.supplies += pack.supplies;
        self.bag.extend(pack.gear);
    }

    /// Everything out of the backpack and pockets. The belt stays where it is.
    pub fn open_bag(&mut self) -> Pack {
        let belt = std::mem::take(&mut self.pouch.belt);
        let pouch = std::mem::take(&mut self.pouch);
        self.pouch.belt = belt;
        Pack { pouch, thrown: std::mem::take(&mut self.thrown), dressings: std::mem::take(&mut self.dressings), supplies: std::mem::take(&mut self.supplies), gear: std::mem::take(&mut self.bag) }
    }

    /// Litres taken in the backpack and pockets.
    pub fn litres(&self, cat: &Catalogue) -> f64 {
        let gear: f64 = self.bag.iter().map(|s| s.litres(cat)).sum();
        let mags: f64 = self.pouch.pack.iter().map(|m| room::magazine(m.ammo, m.capacity)).sum();
        let loose: f64 = self.pouch.loose.iter().map(|((a, _), n)| f64::from(*n) * room::round(*a)).sum();
        let thrown: f64 = self.thrown.iter().map(|(k, n)| cat.thrown.iter().find(|t| t.id == *k).map_or(0.0, |t| room::thrown(t.weight_g)) * f64::from(*n)).sum();
        gear + mags + loose + thrown + room::DRESSING * f64::from(self.dressings) + room::SUPPLIES * f64::from(self.supplies)
    }

    /// Whether the backpack closes. One that was too full before, as in an old save, may stay so but not get fuller.
    pub fn closes(&self, cat: &Catalogue, before: &Kit) -> bool {
        let (used, room) = (self.litres(cat), room::held_by(&cat.armour, &self.worn));
        used <= room + 1e-6 || (used <= before.litres(cat) + 1e-6 && room + 1e-6 >= room::held_by(&cat.armour, &before.worn))
    }

    /// Everything carried besides armour, kilograms.
    pub fn load_kg(&self, cat: &Catalogue) -> f64 {
        let guns: f64 = self.guns.iter().filter_map(|g| Some(cat.gun(&g.spec)?.weight_g + f64::from(g.loaded()) * cat.gun(&g.spec)?.ammo.round_g())).sum();
        let mags = self.pouch.belt.iter().chain(&self.pouch.pack);
        let mags: f64 = mags.map(|m| room::MAGAZINE_G + f64::from(m.count) * m.ammo.round_g()).sum();
        let loose: f64 = self.pouch.loose.iter().map(|((a, _), n)| f64::from(*n) * a.round_g()).sum();
        let thrown: f64 = self.thrown.iter().map(|(k, n)| cat.thrown.iter().find(|t| t.id == *k).map_or(0.0, |t| t.weight_g) * f64::from(*n)).sum();
        let bag: f64 = self.bag.iter().map(|s| s.grams(cat)).sum();
        (guns + mags + loose + thrown + bag + room::DRESSING_G * f64::from(self.dressings) + room::SUPPLIES_G * f64::from(self.supplies)) / 1000.0
    }

    pub fn card(&self, cat: &Catalogue, in_hand: Option<usize>) -> KitCard {
        let guns = self.guns.iter().filter_map(|g| {
            let spec = cat.gun(&g.spec)?;
            Some(GunCard {
                id: g.spec.clone(),
                name: spec.name.clone(),
                parts: g.parts.clone(),
                loaded: g.loaded(),
                capacity: g.mag.as_ref().map_or(spec.capacity, |m| m.capacity),
                spare: self.pouch.rounds(spec.ammo),
                mode: g.mode as u8,
                modes: spec.modes.len() as u8,
                condition: g.condition as f32,
                dirt: g.dirt as f32,
                seed: g.seed as i64,
                made: made_card(&g.made),
            })
        });
        let totals = self.worn.totals(&cat.armour, self.load_kg(cat));
        let worn = self.worn.pieces.iter().map(|p| PieceCard { id: p.id(), name: cat.armour.name(p).unwrap_or_default().into(), sides: p.sides.map(|s| s as f32), made: made_card(&p.made) });
        KitCard {
            guns: guns.collect(),
            in_hand: in_hand.map(|i| i as u8),
            worn: worn.collect(),
            paint: self.paint,
            blade: self.blade.clone(),
            thrown: self.thrown.iter().filter(|(_, n)| **n > 0).map(|(k, n)| (k.clone(), *n)).collect(),
            dressings: self.dressings,
            supplies: self.supplies,
            weight_kg: totals.weight_kg as f32,
            limit_kg: totals.limit_kg as f32,
            belt: self.pouch.belt.iter().map(|m| magazine_card(cat, m)).collect(),
            loops: room::loops(&cat.armour, &self.worn) as u32,
            bag: BagCard {
                gear: self.bag.iter().map(stored_card).collect(),
                magazines: self.pouch.pack.iter().map(|m| magazine_card(cat, m)).collect(),
                loose: loose_cards(&self.pouch),
                ..BagCard::default()
            },
            litres: self.litres(cat) as f32,
            room: room::held_by(&cat.armour, &self.worn) as f32,
            crew: None,
        }
    }
}

pub fn made_card(m: &Option<Made>) -> Option<MadeCard> {
    m.as_ref().map(|m| MadeCard { item: ItemId(m.item), quality: m.quality, by: m.by.clone() })
}

pub fn stored_card(s: &Stored) -> StoredCard {
    let plain = |id: &str| StoredCard { id: id.into(), sides: None, parts: Vec::new(), seed: 0, condition: 1.0, loaded: 0, made: None };
    match s {
        Stored::Gun(g) => StoredCard { parts: g.parts.clone(), seed: g.seed as i64, condition: g.condition as f32, loaded: g.loaded(), made: made_card(&g.made), ..plain(&g.spec) },
        Stored::Piece(p) => StoredCard { sides: Some(p.sides.map(|s| s as f32)), condition: s.condition() as f32, made: made_card(&p.made), ..plain(&p.id()) },
        Stored::Part(p) | Stored::Blade(p) => plain(p),
    }
}

pub fn magazine_card(cat: &Catalogue, m: &Magazine) -> MagazineCard {
    let fits = cat.guns.iter().find(|g| g.maker == m.maker && g.ammo == m.ammo && g.feed == Feed::Magazine);
    MagazineCard { gun: fits.map(|g| g.id.clone()).unwrap_or_default(), ammo: format!("{:?}", m.ammo), round: super::round(m.round), count: m.count, capacity: m.capacity }
}

fn loose_cards(p: &Pouch) -> Vec<(String, RoundKind, u32)> {
    p.loose.iter().filter(|(_, n)| **n > 0).map(|((a, r), n)| (format!("{a:?}"), super::round(*r), *n)).collect()
}

impl Pack {
    pub fn card(&self, cat: &Catalogue) -> BagCard {
        BagCard {
            gear: self.gear.iter().map(stored_card).collect(),
            magazines: self.pouch.belt.iter().chain(&self.pouch.pack).map(|m| magazine_card(cat, m)).collect(),
            loose: loose_cards(&self.pouch),
            thrown: self.thrown.iter().filter(|(_, n)| **n > 0).map(|(k, n)| (k.clone(), *n)).collect(),
            dressings: self.dressings,
            supplies: self.supplies,
        }
    }
}

impl Stored {
    pub fn litres(&self, cat: &Catalogue) -> f64 {
        match self {
            Stored::Gun(g) => cat.gun(&g.spec).map_or(0.0, room::gun),
            Stored::Piece(p) => room::piece(p),
            Stored::Part(_) => room::PART,
            Stored::Blade(_) => room::BLADE,
        }
    }
    pub fn grams(&self, cat: &Catalogue) -> f64 {
        match self {
            Stored::Gun(g) => cat.gun(&g.spec).map_or(0.0, |s| s.weight_g + f64::from(g.loaded()) * s.ammo.round_g()),
            Stored::Piece(p) => cat.armour.numbers(p).map_or(0.0, |n| n.weight_g),
            Stored::Part(p) => cat.part(p).map_or(room::PART_G, room::part_g),
            Stored::Blade(_) => room::BLADE_G,
        }
    }
}

pub fn full(spec: &GunSpec) -> Magazine {
    Magazine { maker: spec.maker, ammo: spec.ammo, round: Round::Standard, count: spec.capacity, capacity: spec.capacity }
}

/// Something that takes time and must not be interrupted.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Doing {
    pub work: Work,
    pub on: AccountId,
    pub left: f64,
}

/// Where someone wakes after dying.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Bed {
    /// A building, or empty for a bed aboard `ship`.
    pub place: String,
    #[serde(default)]
    pub ship: Option<ItemId>,
    /// Which of the buildings of that name.
    #[serde(default)]
    pub nth: usize,
    pub point: String,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct SavedFighter {
    pub body: Body,
    pub kit: Kit,
    #[serde(default)]
    pub bed: Option<Bed>,
    /// Suit air, 0 to 1.
    #[serde(default = "one")]
    pub air: f64,
    #[serde(default)]
    pub torn: bool,
    #[serde(default)]
    pub needs: tl_body::Needs,
    /// They took their crew's paint off and wear their own.
    #[serde(default)]
    pub own_paint: bool,
}

fn one() -> f64 {
    1.0
}

pub struct Fighter {
    pub id: EntityId,
    pub name: String,
    pub foot: FootState,
    pub seated: bool,
    pub online: bool,
    /// The copy of a hall they are in. People in another copy of it are not there for them.
    pub copy: Option<Copy>,
    pub input: FootInput,
    /// No input has come from them for a while, or they hold the trigger since then and the gun is not up again yet.
    pub unheard: bool,
    pub body: Body,
    pub kit: Kit,
    pub bed: Option<Bed>,
    pub air: f64,
    pub torn: bool,
    pub own_paint: bool,
    pub belongs: super::scheme::Belongs,
    pub crew: Option<CrewCard>,
    pub in_hand: Option<usize>,
    pub hold: hold::Hold,
    /// The one-off gun presses not yet used.
    pub press: GunInput,
    pub stats: Option<Stats>,
    pub doing: Option<Doing>,
    pub given_up: bool,
    /// Just put here by the test menu, perhaps still looking at a black screen: nobody minds them until
    /// they walk or shoot.
    pub just_here: bool,
    /// Getting to their feet until then.
    pub up_at: Tick,
    /// Lying in a bed of this grade.
    pub resting: Option<Grade>,
    /// Ore dug in the Hale mine and not yet weighed, grams.
    pub ore: i64,
    /// Which of the buildings of its name holds their own flat.
    pub home: usize,
    pub outside: Outside,
    pub needs: tl_body::Needs,
    /// What is round them, as of a moment ago.
    pub round: tl_body::Surroundings,
    /// What they bear, against what a person can carry.
    pub load: f64,
    /// What the meal they are eating costs.
    pub bill: i64,
    /// The gun lies on something while they aim.
    pub rested: bool,
    pub next_swing: Tick,
    pub next_throw: Tick,
    /// Who last hurt them and when, for whoever answers for a slow death.
    pub hurt_by: Option<(AccountId, Tick)>,
    pub died_at: Option<Tick>,
    pub past: VecDeque<(Tick, FootState)>,
    /// `None` for players.
    pub mind: Option<Box<Mind>>,
    /// Blinded until then, by a flash.
    pub blind: Tick,
    /// Powered things do not work until then.
    pub dead_power: Tick,
    /// Has changed since it was last saved, and since the player was last told.
    pub unsaved: bool,
    pub untold: bool,
    /// When others hear how worn their plates have become.
    pub worn_waits: Option<Tick>,
    /// How hard things fall where they stand, in g, until this tick and while in this frame.
    pull: (Tick, FrameId, f64),
    /// Shots others have not been told of yet, since when, and when they will be.
    pub burst: Option<(Burst, Tick)>,
    pub tell_at: Tick,
    /// When others were last told that this one was hit.
    pub struck_at: Tick,
    /// While at the firing range. `kit` is then only lent.
    pub loan: Option<Loan>,
    pub told: Told,
}

/// What someone at the firing range gets back on leaving it.
pub struct Loan {
    pub kit: Kit,
    pub back: tl_core::Pose,
    pub lane: u8,
}

/// What others were last told, so that only changes are sent.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Told {
    pub fettle: Fettle,
    pub holding: (Option<(String, Vec<String>)>, GunHold),
    pub hurt: Option<([bool; 6], i32, i32, i32, bool)>,
    pub area: Option<(&'static str, Option<Threat>, i64)>,
    pub hands: Hands,
    pub needs: NeedsCard,
    pub record: RecordCard,
    pub wearing: (Vec<(String, u8)>, Paint, Scars),
    pub slung: Vec<(String, Vec<String>)>,
    pub chest: Vec<String>,
    pub wanted: bool,
    pub prison: Option<i64>,
    /// Which edition of the wanted list.
    pub list: u64,
}

impl Fighter {
    pub fn new(id: EntityId, name: String, foot: FootState, saved: SavedFighter) -> Self {
        Self {
            id,
            name,
            foot,
            seated: false,
            online: true,
            input: FootInput::default(),
            body: saved.body,
            kit: saved.kit,
            bed: saved.bed,
            air: saved.air,
            torn: saved.torn,
            own_paint: saved.own_paint,
            belongs: Default::default(),
            crew: None,
            in_hand: None,
            hold: hold::Hold::default(),
            press: GunInput::default(),
            stats: None,
            copy: None,
            doing: None,
            given_up: false,
            up_at: Tick(0),
            resting: None,
            ore: 0,
            home: 0,
            outside: Outside::Safe,
            needs: saved.needs,
            round: tl_body::Surroundings { felt: None, dose: 0.0 },
            load: 0.0,
            bill: 0,
            rested: false,
            next_swing: Tick(0),
            next_throw: Tick(0),
            hurt_by: None,
            died_at: None,
            just_here: false,
            unheard: false,
            past: VecDeque::new(),
            mind: None,
            blind: Tick(0),
            dead_power: Tick(0),
            unsaved: false,
            untold: true,
            worn_waits: None,
            pull: (Tick(0), foot.frame, 1.0),
            burst: None,
            tell_at: Tick(0),
            struck_at: Tick(0),
            loan: None,
            told: Told::default(),
        }
    }

    pub fn saved(&self) -> SavedFighter {
        SavedFighter { body: self.body.clone(), kit: self.own_kit().clone(), bed: self.bed.clone(), air: self.air, torn: self.torn, needs: self.needs, own_paint: self.own_paint }
    }

    /// What is really theirs, whatever they have been lent.
    pub fn own_kit(&self) -> &Kit {
        self.loan.as_ref().map_or(&self.kit, |l| &l.kit)
    }

    pub fn own_kit_mut(&mut self) -> &mut Kit {
        self.loan.as_mut().map_or(&mut self.kit, |l| &mut l.kit)
    }

    pub fn is_npc(&self) -> bool {
        self.mind.is_some()
    }

    /// Whoever sees them hears of the shots that waited. The shooter knows already.
    pub fn tell_burst(&mut self, who: AccountId) -> Option<Say> {
        let (burst, _) = self.burst.take()?;
        Some(Say::Shots(who, self.id, burst))
    }

    /// On their feet and free to use their hands.
    pub fn able(&self, now: Tick) -> bool {
        self.body.is_up() && self.online && !self.given_up && self.resting.is_none() && now >= self.up_at
    }

    /// What hangs in the loops of the chest plate, in the order they fill: magazines with rounds left, then
    /// grenades, then a pouch of dressings. `mag:` and a gun they fit, a thrown thing's name, or `dressing`.
    pub fn chest(&self, cat: &Catalogue) -> Vec<String> {
        let kit = &self.kit;
        if kit.worn.get(PieceSlot::Chest).is_none() {
            return Vec::new();
        }
        let mags = kit.pouch.belt.iter().filter(|m| m.count > 0).map(|m| format!("mag:{}", magazine_card(cat, m).gun));
        let thrown = kit.thrown.iter().flat_map(|(k, n)| std::iter::repeat_n(k.clone(), *n as usize));
        let dressing = (kit.dressings > 0).then(|| "dressing".to_string());
        mags.chain(thrown).chain(dressing).take(room::loops(&cat.armour, &kit.worn)).collect()
    }

    pub fn gun<'a>(&self, cat: &'a Catalogue) -> Option<(&Gun, &'a GunSpec)> {
        let g = self.kit.guns.get(self.in_hand?)?;
        Some((g, cat.gun(&g.spec)?))
    }

    pub fn holder(&self, shake: f64) -> hold::Holder {
        let moving = (self.foot.vel - self.foot.floor_vel).length() > 0.4;
        hold::Holder { stamina: self.needs.stamina, moving, rested: self.rested, hands_c: 15.0 + 60.0 * self.needs.core.min(0.0), wants_breath: self.input.breath, shake }
    }

    pub fn draw(&mut self, cat: &Catalogue, gun: Option<usize>) {
        if let Some(g) = self.in_hand.and_then(|i| self.kit.guns.get_mut(i)) {
            g.interrupt();
        }
        self.in_hand = gun.filter(|i| *i < self.kit.guns.len());
        self.hold = hold::Hold::default();
        self.press = GunInput::default();
        self.stats = self.gun(cat).and_then(|(g, _)| g.stats(cat).ok());
        self.untold = true;
    }

    /// What others see on them: each piece, how worn it is in tenths, their colours and their scars.
    pub fn wearing(&self) -> (Vec<(String, u8)>, Paint, Scars) {
        let worn = |p: &Piece| ((1.0 - p.sides.iter().sum::<f64>() / 4.0) * 10.0).round() as u8;
        let paint = match self.crew.and_then(|c| c.scheme.filter(|_| c.on)) {
            // Each keeps their own number.
            Some(s) => Paint { number: self.kit.paint.number, ..s },
            None => self.kit.paint,
        };
        (self.kit.worn.pieces.iter().map(|p| (p.id(), worn(p))).collect(), paint, self.own_kit().scars)
    }

    /// A bad wound to the head stays on the face. It goes where there is none yet.
    pub fn scar(&mut self, rng: &mut impl Rng) {
        let scars = &mut self.own_kit_mut().scars;
        let free: Vec<_> = (0..scars.len()).filter(|i| scars[*i] == 0).collect();
        if !free.is_empty() {
            scars[free[rng.random_range(0..free.len())]] = rng.random_range(70..=100);
            (self.untold, self.unsaved) = (true, true);
        }
    }

    /// Changes slowly and is slow to work out, so it is kept for half a second.
    pub fn pull(&mut self, around: &tl_sim::Around) -> f64 {
        if around.tick >= self.pull.0 || self.foot.frame != self.pull.1 {
            let g = around.weight(self.foot.frame, self.foot.pos).length() / 9.81;
            self.pull = (Tick(around.tick.0 + 15), self.foot.frame, g);
        }
        self.pull.2
    }

    /// The guns on their back or hip.
    pub fn slung(&self) -> Vec<(String, Vec<String>)> {
        self.kit.guns.iter().enumerate().filter(|(i, _)| self.in_hand != Some(*i)).map(|(_, g)| (g.spec.clone(), g.parts.clone())).collect()
    }

    pub fn fettle(&self) -> Fettle {
        use tl_body::Life::*;
        match self.body.life {
            Up if self.given_up => Fettle::GivenUp,
            Up => Fettle::Up,
            Down { .. } if self.body.pressing => Fettle::Pressing,
            Down { .. } => Fettle::Down,
            Out { .. } | Dead => Fettle::Still,
        }
    }

    /// Where they were when the shooter saw them.
    pub fn at(&self, tick: Tick) -> &FootState {
        self.past.iter().rev().find(|(t, _)| *t <= tick).or(self.past.front()).map_or(&self.foot, |(_, f)| f)
    }

    pub fn eye(&self) -> glam::DVec3 {
        self.foot.pos + self.foot.up() * (self.foot.height - 0.12)
    }

    pub fn wake(&mut self, spec: &tl_body::BodySpec, grade: Grade) {
        self.body = Body::wake(spec, grade);
        self.died_at = None;
        self.hurt_by = None;
        self.given_up = false;
        self.doing = None;
        self.resting = None;
        self.ore = 0;
        self.in_hand = None;
        self.stats = None;
        self.air = 1.0;
        self.torn = false;
        self.needs.wake();
        self.past.clear();
        self.unsaved = true;
        self.untold = true;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// "A gunfight from far off" came with 960 rounds for a support gun, and whoever tried it could only crawl.
    #[test]
    fn nobody_crawls_under_what_the_test_menu_hands_out() {
        let cat = Catalogue::builtin();
        let rows = include_str!("../../../../client/test/try_list.gd");
        let lists: Vec<Vec<String>> =
            rows.split("[\"arm\", [").skip(1).map(|r| r[..r.find(']').unwrap()].split(',').map(|g| g.trim().trim_matches('"').to_string()).collect()).collect();
        assert!(lists.len() >= 4, "the rows that hand out guns: {lists:?}");
        for guns in lists {
            let mut kit = Kit::default();
            kit.arm_for_trying(&cat, &guns);
            let slower = kit.worn.totals(&cat.armour, kit.load_kg(&cat)).slower;
            assert!(slower <= 0.4, "{guns:?} make a person {:.0}% slower", slower * 100.0);
            for g in &guns {
                let spec = cat.gun(g).unwrap();
                assert!(kit.pouch.rounds(spec.ammo) >= spec.capacity, "{g} has next to nothing to fire");
            }
        }
    }
}

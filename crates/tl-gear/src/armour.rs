//! Armour: eight mixable pieces, what they weigh and stop, and how plates wear where they are hit.

use serde::{Deserialize, Serialize};

use crate::{
    catalogue::{Energy, Maker},
    gun::Round,
    made::{performance, Made},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Weight {
    Light,
    Medium,
    Heavy,
    /// A heavy suit that needs a charged cell to walk.
    Powered,
}

impl Weight {
    /// Pierce at which a shot goes through this weight. Matches the last workbench bar.
    pub fn pierced_at(self) -> f64 {
        match self {
            Weight::Light => 25.0,
            Weight::Medium => 45.0,
            Weight::Heavy => 70.0,
            Weight::Powered => 90.0,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum PieceSlot {
    Skin,
    Pressure,
    Helmet,
    Chest,
    Arms,
    Legs,
    Boots,
    Pack,
}

impl PieceSlot {
    pub const ALL: [PieceSlot; 8] = [
        PieceSlot::Skin,
        PieceSlot::Pressure,
        PieceSlot::Helmet,
        PieceSlot::Chest,
        PieceSlot::Arms,
        PieceSlot::Legs,
        PieceSlot::Boots,
        PieceSlot::Pack,
    ];

    /// Share of the body this piece covers, for the total on the suit locker.
    pub fn covers(self) -> f64 {
        match self {
            PieceSlot::Helmet => 0.12,
            PieceSlot::Chest => 0.43,
            PieceSlot::Arms => 0.15,
            PieceSlot::Legs => 0.22,
            PieceSlot::Boots => 0.08,
            _ => 0.0,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ClassSpec {
    pub weight: Weight,
    pub protect: f64,
    pub turn: f64,
    pub litres: u32,
    pub loops: u32,
    /// Damage one side of a plate takes before it is spent.
    pub plate: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ArmourMaker {
    pub maker: Maker,
    pub gun: f64,
    pub beam: f64,
    pub blast: f64,
    pub rock: f64,
    pub hot: f64,
    pub cold: f64,
    pub turn: f64,
    pub climb: f64,
    pub noise: f64,
    pub life: f64,
    pub whole: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PressureSpec {
    pub name: String,
    pub weight_g: f64,
    pub price: i64,
    pub turn: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SkinSpec {
    pub name: String,
    pub weight_g: f64,
    pub price: i64,
    pub widen: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LayerSpec {
    pub maker: Maker,
    pub pressure: PressureSpec,
    pub skin: SkinSpec,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PieceSpec {
    pub slot: PieceSlot,
    pub name: String,
    pub weight_g: f64,
    pub price: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SetSpec {
    pub maker: Maker,
    pub weight: Weight,
    pub name: String,
    pub pieces: Vec<PieceSpec>,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PoweredSpec {
    pub cell: f64,
    pub drain_still: f64,
    pub drain_moving: f64,
    /// Share of the whole load the suit bears itself.
    pub carries: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ArmourData {
    pub limit_kg: f64,
    pub limit_slow: f64,
    pub classes: Vec<ClassSpec>,
    pub powered: PoweredSpec,
    pub makers: Vec<ArmourMaker>,
    pub layers: Vec<LayerSpec>,
    pub sets: Vec<SetSpec>,
}

/// One piece as owned. Two of these with the same maker, weight and slot are the same model.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Piece {
    pub maker: Maker,
    /// Skin and pressure suits come in one weight and ignore this.
    pub weight: Weight,
    pub slot: PieceSlot,
    /// How much is left of each side, 1 new to 0 spent: front, back, left, right for helmet and chest;
    /// left front, left back, right front, right back for arms and legs; left hand, right hand,
    /// left foot, right foot for boots.
    pub sides: [f64; 4],
    /// `None` for one from a shop.
    #[serde(default)]
    pub made: Option<Made>,
}

impl Piece {
    pub fn new(maker: Maker, weight: Weight, slot: PieceSlot) -> Self {
        Self { maker, weight, slot, sides: [1.0; 4], made: None }
    }

    /// Such as `ostrell_medium_chest`, as the models are named.
    pub fn id(&self) -> String {
        format!("{:?}_{:?}_{:?}", self.maker, self.weight, self.slot).to_lowercase()
    }

    /// A new piece from its id.
    pub fn from_id(id: &str) -> Option<Self> {
        let mut words = id.split('_');
        let word = words.next()?;
        let maker = Maker::ALL.into_iter().find(|m| format!("{m:?}").to_lowercase() == word)?;
        let word = words.next()?;
        let weight = [Weight::Light, Weight::Medium, Weight::Heavy, Weight::Powered].into_iter().find(|w| format!("{w:?}").to_lowercase() == word)?;
        let word = words.next()?;
        let slot = PieceSlot::ALL.into_iter().find(|s| format!("{s:?}").to_lowercase() == word)?;
        words.next().is_none().then(|| Self::new(maker, weight, slot))
    }
}

/// The four numbers shown on a piece, plus stopping power by kind.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PieceNumbers {
    pub weight_g: f64,
    pub gun: f64,
    pub rock: f64,
    pub hot: f64,
    pub cold: f64,
    /// g of turning tolerance: negative is a cost.
    pub turn: f64,
}

impl ArmourData {
    pub fn maker(&self, maker: Maker) -> Option<&ArmourMaker> {
        self.makers.iter().find(|m| m.maker == maker)
    }

    pub fn class(&self, weight: Weight) -> &ClassSpec {
        self.classes.iter().find(|c| c.weight == weight).expect("tests check every weight class is listed")
    }

    fn layer(&self, maker: Maker) -> Option<&LayerSpec> {
        self.layers.iter().find(|l| l.maker == maker)
    }

    pub fn spec(&self, piece: &Piece) -> Option<&PieceSpec> {
        let set = self.sets.iter().find(|s| s.maker == piece.maker && s.weight == piece.weight)?;
        set.pieces.iter().find(|p| p.slot == piece.slot)
    }

    pub fn name(&self, piece: &Piece) -> Option<&str> {
        match piece.slot {
            PieceSlot::Skin => Some(&self.layer(piece.maker)?.skin.name),
            PieceSlot::Pressure => Some(&self.layer(piece.maker)?.pressure.name),
            _ => Some(&self.spec(piece)?.name),
        }
    }

    pub fn numbers(&self, piece: &Piece) -> Option<PieceNumbers> {
        let m = self.maker(piece.maker)?;
        let (weight_g, turn) = match piece.slot {
            PieceSlot::Skin => (self.layer(piece.maker)?.skin.weight_g, 0.0),
            PieceSlot::Pressure => {
                let p = &self.layer(piece.maker)?.pressure;
                (p.weight_g, p.turn)
            }
            _ => {
                let set = self.sets.iter().find(|s| s.maker == piece.maker && s.weight == piece.weight)?;
                let total: f64 = set.pieces.iter().map(|p| p.weight_g).sum();
                let own = self.spec(piece)?.weight_g;
                (own, -self.class(piece.weight).turn * m.turn * own / total)
            }
        };
        let left = piece.sides.iter().sum::<f64>() / 4.0;
        let stops = if piece.slot.covers() > 0.0 { self.class(piece.weight).protect * left } else { 0.0 };
        Some(PieceNumbers { weight_g, gun: stops * m.gun, rock: stops * m.rock, hot: m.hot, cold: m.cold, turn })
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WearError {
    UnknownPiece,
    /// Plates mount on a pressure suit.
    NeedsPressureSuit,
    /// A pack needs a chest of the same weight or heavier.
    ChestTooLight,
}

/// Everything someone has on.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Worn {
    pub pieces: Vec<Piece>,
    /// Charge left in a powered suit.
    pub cell: f64,
}

/// The right-hand side of the suit locker.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Totals {
    pub weight_kg: f64,
    /// Of that, what the wearer bears: a charged powered suit carries most of it.
    pub borne: f64,
    pub limit_kg: f64,
    pub gun: f64,
    pub rock: f64,
    pub hottest: f64,
    pub coldest: f64,
    /// Share of running speed lost.
    pub slower: f64,
    /// g added to what the wearer can take before blacking out.
    pub turn: f64,
    pub climb: f64,
    pub step_noise: f64,
    pub litres: u32,
    pub loops: u32,
}

impl Worn {
    pub fn get(&self, slot: PieceSlot) -> Option<&Piece> {
        self.pieces.iter().find(|p| p.slot == slot)
    }

    /// Put a piece on. Returns the one it replaces.
    pub fn put_on(&mut self, data: &ArmourData, piece: Piece) -> Result<Option<Piece>, WearError> {
        data.name(&piece).ok_or(WearError::UnknownPiece)?;
        let mut next = self.clone();
        let old = next.pieces.iter().position(|p| p.slot == piece.slot).map(|i| next.pieces.remove(i));
        next.pieces.push(piece);
        next.pieces.sort_by_key(|p| p.slot);
        next.check()?;
        *self = next;
        Ok(old)
    }

    /// Take a piece off. Refused while something else depends on it.
    pub fn take_off(&mut self, slot: PieceSlot) -> Result<Option<Piece>, WearError> {
        let mut next = self.clone();
        let old = next.pieces.iter().position(|p| p.slot == slot).map(|i| next.pieces.remove(i));
        next.check()?;
        *self = next;
        Ok(old)
    }

    fn check(&self) -> Result<(), WearError> {
        let plated = self.pieces.iter().any(|p| p.slot.covers() > 0.0 || p.slot == PieceSlot::Pack);
        if plated && self.get(PieceSlot::Pressure).is_none() {
            return Err(WearError::NeedsPressureSuit);
        }
        if let Some(pack) = self.get(PieceSlot::Pack) {
            // With no chest plate a light pack hangs from the pressure suit's own straps.
            let holds = self.get(PieceSlot::Chest).map_or(Weight::Light, |c| c.weight);
            if pack.weight > holds {
                return Err(WearError::ChestTooLight);
            }
        }
        Ok(())
    }

    /// True when any powered piece is worn. The suit walks only when complete and charged.
    pub fn powered(&self) -> bool {
        self.pieces.iter().any(|p| p.weight == Weight::Powered)
    }

    pub fn can_walk(&self) -> bool {
        !self.powered() || (self.whole() && self.cell > 0.0)
    }

    /// Every piece of a powered suit is on.
    fn whole(&self) -> bool {
        self.pieces.iter().filter(|p| p.weight == Weight::Powered && p.slot > PieceSlot::Pressure).count() == 6
    }

    pub fn drain(&mut self, data: &ArmourData, moving: bool, dt: f64) {
        if self.powered() {
            let rate = if moving { data.powered.drain_moving } else { data.powered.drain_still };
            self.cell = (self.cell - rate * dt).max(0.0);
        }
    }

    /// `extra_kg` is guns, ammunition and pack contents.
    pub fn totals(&self, data: &ArmourData, extra_kg: f64) -> Totals {
        let mut t = Totals {
            weight_kg: extra_kg,
            borne: 0.0,
            limit_kg: data.limit_kg,
            gun: 0.0,
            rock: 0.0,
            // What bare skin and ordinary clothes stand.
            hottest: 40.0,
            coldest: -5.0,
            slower: 0.0,
            turn: 0.0,
            climb: 1.0,
            step_noise: 1.0,
            litres: 0,
            loops: 0,
        };
        let (mut hot, mut cold) = (f64::INFINITY, f64::NEG_INFINITY);
        let mut widen = 0.0;
        for piece in &self.pieces {
            let (Some(n), Some(m)) = (data.numbers(piece), data.maker(piece.maker)) else { continue };
            t.weight_kg += n.weight_g / 1000.0;
            t.turn += n.turn;
            t.gun += n.gun * piece.slot.covers();
            t.rock += n.rock * piece.slot.covers();
            // The piece least able to stand the heat, or the cold, sets the limit for all.
            if piece.slot == PieceSlot::Skin {
                widen = data.layer(piece.maker).map_or(0.0, |l| l.skin.widen);
            } else {
                hot = hot.min(n.hot);
                cold = cold.max(n.cold);
            }
            match piece.slot {
                PieceSlot::Legs | PieceSlot::Arms => t.climb *= m.climb,
                PieceSlot::Boots => t.step_noise = m.noise,
                PieceSlot::Pack => t.litres = data.class(piece.weight).litres,
                PieceSlot::Chest => t.loops = data.class(piece.weight).loops,
                _ => {}
            }
        }
        if hot.is_finite() {
            t.hottest = hot;
            t.coldest = cold;
        }
        t.hottest += widen;
        t.coldest -= widen;
        let borne = if self.powered() && self.can_walk() { 1.0 - data.powered.carries } else { 1.0 };
        t.borne = t.weight_kg * borne;
        let load = t.borne / data.limit_kg;
        t.slower = if self.can_walk() {
            (data.limit_slow * load * load).min(0.75)
        } else if self.whole() {
            // Without charge the legs lock.
            1.0
        } else {
            // A few pieces are dead weight. Whoever is taken away from their locker in them can still get back to it.
            SHUFFLE
        };
        t
    }
}

/// Share of running speed lost in part of a powered suit.
const SHUFFLE: f64 = 0.9;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum BodyPart {
    Head,
    Chest,
    LeftArm,
    RightArm,
    LeftLeg,
    RightLeg,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Side {
    Front,
    Back,
    Left,
    Right,
}

/// Exactly where something landed.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Spot {
    pub part: BodyPart,
    pub side: Side,
    /// A hand or a foot, covered by gloves and boots.
    pub tip: bool,
}

impl Spot {
    fn plate(self) -> (PieceSlot, usize) {
        let back = usize::from(self.side == Side::Back);
        let around = match self.side {
            Side::Front => 0,
            Side::Back => 1,
            Side::Left => 2,
            Side::Right => 3,
        };
        match (self.part, self.tip) {
            (BodyPart::Head, _) => (PieceSlot::Helmet, around),
            (BodyPart::Chest, _) => (PieceSlot::Chest, around),
            (BodyPart::LeftArm, false) => (PieceSlot::Arms, back),
            (BodyPart::RightArm, false) => (PieceSlot::Arms, 2 + back),
            (BodyPart::LeftLeg, false) => (PieceSlot::Legs, back),
            (BodyPart::RightLeg, false) => (PieceSlot::Legs, 2 + back),
            (BodyPart::LeftArm, true) => (PieceSlot::Boots, 0),
            (BodyPart::RightArm, true) => (PieceSlot::Boots, 1),
            (BodyPart::LeftLeg, true) => (PieceSlot::Boots, 2),
            (BodyPart::RightLeg, true) => (PieceSlot::Boots, 3),
        }
    }

    /// How much worse a wound here is than one in the chest.
    fn matters(self) -> f64 {
        match self.part {
            BodyPart::Head => 2.0,
            BodyPart::Chest => 1.0,
            _ => 0.7,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Harm {
    Shot(Energy),
    Rock,
    Blade,
}

/// One bullet, pellet, beam or blow as it arrives.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Blow {
    pub harm: Harm,
    pub damage: f64,
    pub pierce: f64,
    /// Burn over the next few seconds, from hot rounds.
    pub burn: f64,
}

impl Blow {
    /// A shot as the round type changes it.
    pub fn shot(energy: Energy, round: Round, damage: f64, pierce: f64) -> Self {
        let harm = Harm::Shot(energy);
        match round {
            Round::Standard => Self { harm, damage, pierce, burn: 0.0 },
            // Always through light and medium, and through heavy only from the hardest hitting guns.
            Round::HardTip => Self { harm, damage: damage * 0.8, pierce: pierce.max(45.0) + pierce * 0.15, burn: 0.0 },
            Round::Hot => Self { harm, damage: damage * 0.9, pierce: pierce * 0.7, burn: damage * 0.3 },
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Wound {
    /// Damage to the person.
    pub flesh: f64,
    pub burn: f64,
    /// Damage the plate took instead.
    pub stopped: f64,
    pub went_through: bool,
    /// This blow finished that side of the plate.
    pub plate_spent: bool,
    /// The pressure suit is torn and leaks.
    pub tear: bool,
}

/// Share of a plate's stopping power that still counts against a shot that goes through it.
pub const THROUGH: f64 = 0.25;

impl Worn {
    /// Take a blow: wears the plate it lands on and returns what reached the person.
    pub fn take(&mut self, data: &ArmourData, spot: Spot, blow: Blow) -> Wound {
        let (slot, side) = spot.plate();
        let damage = blow.damage.max(0.0);
        let suited = self.get(PieceSlot::Pressure).is_some();
        let mut stopped = 0.0;
        let (mut through, mut spent, mut burn) = (false, false, blow.burn.max(0.0));
        let plate = self.pieces.iter_mut().find(|p| p.slot == slot && p.sides[side] > 0.0);
        if let Some((piece, m)) = plate.and_then(|p| data.maker(p.maker).map(|m| (p, m))) {
            let class = data.class(piece.weight);
            let factor = match blow.harm {
                Harm::Shot(Energy::Bullet | Energy::Rail) | Harm::Blade => m.gun,
                Harm::Shot(Energy::Beam | Energy::CuttingHeat) => m.beam,
                Harm::Shot(Energy::Blast) => m.blast,
                Harm::Rock => m.rock,
            };
            through = matches!(blow.harm, Harm::Shot(_)) && blow.pierce >= class.weight.pierced_at();
            // A worn plate stops less, down to half just before it is spent.
            let stops = (class.protect * factor * (0.5 + 0.5 * piece.sides[side])).min(0.9);
            stopped = damage * stops * if through { THROUGH } else { 1.0 };
            burn *= 1.0 - stops;
            // Being hit wears the plate whether or not it stopped much.
            let life = m.life * piece.made.as_ref().map_or(1.0, |made| performance(made.quality));
            piece.sides[side] = (piece.sides[side] - damage * 0.4 / (class.plate * life)).max(0.0);
            // A cracked Reefwright band is finished; it cannot be worn down to nothing.
            if m.whole && piece.sides[side] < 0.3 {
                piece.sides[side] = 0.0;
            }
            spent = piece.sides[side] == 0.0;
        }
        let flesh = (damage - stopped) * spot.matters();
        let sharp = !matches!(blow.harm, Harm::Rock);
        let covered = stopped > 0.0 && !through;
        Wound { flesh, burn, stopped, went_through: through, plate_spent: spent, tear: suited && sharp && !covered && damage > 8.0 }
    }

    /// Coming back after death: everything worn comes too, with a tenth more wear.
    pub fn after_death(&mut self) {
        for piece in &mut self.pieces {
            for side in &mut piece.sides {
                *side = (*side - 0.1).max(0.0);
            }
        }
    }
}

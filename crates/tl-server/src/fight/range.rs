//! The firing range. Whoever goes there shoots lent guns with rounds that never run out, and gets
//! back exactly what they came with. Nothing done there can hurt anyone or break the law.

use super::fighter::{full, Loan};
use super::*;
use tl_core::fight::Lent;
use tl_gear::{catalogue::Feed, gun::{Gun, Pouch}, made::Made, stats};
use tl_sim::Built;

const RANGE: &str = "firing_range";
/// The door from the street. It needs no shelf behind it.
const DOOR: &str = "way_range";
/// The way out again.
const OUT: &str = "way_shop";
const LANES: u8 = 4;
/// Metres from the lanes at which someone has clearly gone elsewhere.
const GONE: f64 = 130.0;
/// Fillings on the belt for each gun.
const FILLINGS: u32 = 4;
/// Nobody gets out of a fight by trying a gun.
const CALM: u64 = 30 * SECOND;
/// For someone who comes through the door with no gun of their own.
const HOUSE_GUN: &str = "ostrell_p9";

/// What someone may ask for while there.
pub(super) fn allowed(ask: &FightAction) -> bool {
    use FightAction as A;
    matches!(ask, A::Draw { .. } | A::Reload { .. } | A::NextMode | A::Clear | A::Range { .. } | A::LeaveRange)
}

fn range() -> Option<&'static Built> {
    scene().iter().find(|b| b.name == RANGE)
}

/// Outside the range's door, for those who have nowhere else to go back to.
fn street() -> Option<Pose> {
    let town = scene().iter().find(|b| b.name == "vantry")?;
    if let Some(p) = town.place.point(DOOR) {
        return Some(town.out(p.at, DQuat::IDENTITY));
    }
    town.place.spawn("arrive_1").map(|s| town.out(s.at, s.rot()))
}

/// Endless rounds: enough of each kind the guns take.
fn rounds(cat: &Catalogue, guns: &[Gun]) -> Pouch {
    let mut out = Pouch::default();
    for spec in guns.iter().filter_map(|g| cat.gun(&g.spec)) {
        match spec.feed {
            Feed::Magazine => out.belt.extend((0..FILLINGS).map(|_| full(spec))),
            _ => *out.loose.entry((spec.ammo, Round::Standard)).or_default() += FILLINGS * spec.capacity,
        }
    }
    out
}

/// Cleaned, cooled and loaded.
fn ready(spec: &tl_gear::catalogue::GunSpec, seed: u64, parts: Vec<String>, made: Option<Made>) -> Gun {
    let mut gun = Gun::new(spec, seed);
    (gun.parts, gun.made, gun.mag) = (parts, made, Some(full(spec)));
    gun
}

impl Fight {
    /// Whether either of them is at the range, where nobody comes to harm.
    pub(super) fn at_range(&self, on: AccountId, by: Option<AccountId>) -> bool {
        [Some(on), by].into_iter().flatten().any(|w| self.fighters.get(&w).is_some_and(|f| f.loan.is_some()))
    }

    pub(super) fn enter_range(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str, gun: Option<Lent>) -> Result<(), Refusal> {
        let to = range().ok_or(Refusal::Gone)?;
        let here = self.fighters[&who].loan.as_ref().map(|l| l.lane);
        let mut back = self.fighters[&who].foot.pose();
        if here.is_none() {
            let i = self.at_point(h, who, target, point)?;
            if scene()[i].name == RANGE {
                back = street().unwrap_or(back);
            } else if point != DOOR {
                self.sells(i, point)?;
            }
            let f = &self.fighters[&who];
            let fought = f.hurt_by.is_some_and(|(_, t)| t.0 + CALM > h.tick().0);
            if fought || self.law.prison.left(who, h.now).is_some() {
                return Err(Refusal::NotAllowed);
            }
            self.settle_up(h);
            if self.unsure.iter().any(|u| u.who == who) {
                return Err(Refusal::Busy);
            }
        }
        let own = self.fighters[&who].own_kit();
        let guns = match gun {
            Some(g) => vec![self.lend(g)?],
            None => {
                let copies = own.guns.iter().filter_map(|g| Some(ready(self.cat.gun(&g.spec)?, g.seed, g.parts.clone(), g.made.clone())));
                let mut all: Vec<_> = copies.collect();
                if all.is_empty() {
                    all.push(self.lend(Lent { id: HOUSE_GUN.into(), parts: Vec::new(), seed: 0, quality: 500 })?);
                }
                all
            }
        };
        let kit = Kit { pouch: rounds(&self.cat, &guns), guns, worn: own.worn.clone(), paint: own.paint, ..Kit::default() };
        let lane = match here {
            Some(lane) => lane,
            None => {
                let taken: Vec<_> = self.fighters.values().filter_map(|f| Some(f.loan.as_ref()?.lane)).collect();
                (0..LANES).find(|l| !taken.contains(l)).ok_or(Refusal::NoSpace)?
            }
        };
        let f = self.fighters.get_mut(&who).expect("just seen");
        f.draw(&self.cat, None);
        f.doing = None;
        let was = std::mem::replace(&mut f.kit, kit);
        if here.is_none() {
            f.loan = Some(Loan { kit: was, back, lane });
            let s = to.place.spawn(&format!("lane_{}", lane + 1)).ok_or(Refusal::Gone)?;
            self.moves.push((who, to.out(s.at, s.rot())));
        }
        f.draw(&self.cat, Some(0));
        self.me(who, FightEvent::Range { lane: Some(lane) });
        Ok(())
    }

    fn lend(&self, g: Lent) -> Result<Gun, Refusal> {
        let spec = self.cat.gun(&g.id).filter(|s| s.ammo.energy() != Energy::CuttingHeat).ok_or(Refusal::Invalid)?;
        stats::fit(&self.cat, spec, &g.parts, g.seed as u64).map_err(|_| Refusal::Invalid)?;
        let made = (g.quality != 500).then(|| Made { item: 0, quality: g.quality.clamp(0, 1000), by: String::new() });
        Ok(ready(spec, g.seed as u64, g.parts, made))
    }

    pub(super) fn leave_range(&mut self, h: &mut Here, who: AccountId) -> Result<(), Refusal> {
        if let Some(back) = self.end_loan(who) {
            self.moves.push((who, back));
            return Ok(());
        }
        // Back in the game after the server stopped, which forgets where they came from.
        let i = scene().iter().position(|b| b.name == RANGE).ok_or(Refusal::Gone)?;
        self.at_point(h, who, h.buildings[i], OUT)?;
        self.moves.push((who, street().ok_or(Refusal::Gone)?));
        Ok(())
    }

    /// Their own things back in their own hands. Returns where they came from.
    pub(super) fn end_loan(&mut self, who: AccountId) -> Option<Pose> {
        let f = self.fighters.get_mut(&who)?;
        let loan = f.loan.take()?;
        f.draw(&self.cat, None);
        f.kit = loan.kit;
        self.me(who, FightEvent::Range { lane: None });
        Some(loan.back)
    }

    /// Fills belts again, and sees who has gone.
    pub(super) fn tend_range(&mut self, h: &mut Here) {
        let Some(to) = range() else { return };
        let mid = to.out(DVec3::ZERO, DQuat::IDENTITY);
        let mut gone = Vec::new();
        for (who, f) in self.fighters.iter_mut().filter(|(_, f)| f.loan.is_some()) {
            if apart(h.around, &f.foot.pose(), &mid) > GONE {
                gone.push(*who);
                continue;
            }
            let full = rounds(&self.cat, &f.kit.guns);
            if f.kit.pouch != full && !f.kit.guns.iter().any(Gun::reloading) {
                f.kit.pouch = full;
                f.untold = true;
            }
            for g in &mut f.kit.guns {
                (g.dirt, g.condition) = (0.0, 1.0);
            }
        }
        for who in gone {
            self.end_loan(who);
        }
    }
}

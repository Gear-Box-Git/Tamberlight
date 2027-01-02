//! What people carry besides what they wear: the belt, the backpack, the locker, and what lies on the
//! ground. Every move takes from one place and adds to another in one save, so nothing is lost or doubled.
//!
//! Something a player made is one thing in the books as well, at `worn` while someone has it on them,
//! at `pile` while it lies on the ground, and at `locker` otherwise (see `made.rs`).

use super::*;
use fighter::{stored_card, Stored};
use shop::{MOST_DRESSINGS, MOST_STORED, MOST_SUPPLIES};
use tl_core::fight::{Nook, PileCard, Held};
use tl_gear::{
    catalogue::Ammo,
    gun::Magazine,
    locker::{change_into, change_out_of},
    room,
};

/// Nobody changes plates in the middle of a fight.
const CALM: u64 = 10 * SECOND;
/// Seconds that what the computer's people leave lies about.
const LITTER: i64 = 900;
/// Things in reach that are told of at once.
const MOST_PILES: usize = 6;
const MOST_MAGAZINES: usize = 40;

/// What is asked of [`Fight::shift`].
pub(super) struct Shift {
    pub what: Held,
    pub from: Nook,
    pub to: Nook,
    pub count: u32,
    pub onto: Option<u8>,
}

/// What is between two places. Never more than a few at once, so their size does not matter.
#[allow(clippy::large_enum_variant)]
enum Load {
    Gear(Stored),
    Magazine(Magazine),
    Loose(Ammo, Round, u32),
    Thrown(String, u32),
    Dressings(u32),
    Supplies(u32),
}

/// Takes this many out of a count, or says that they are not there.
fn less(have: &mut u32, n: u32) -> Result<u32, Refusal> {
    *have = have.checked_sub(n).ok_or(Refusal::Gone)?;
    Ok(n)
}

fn named(s: &Stored, id: &str) -> bool {
    match s {
        Stored::Gun(g) => g.spec == id,
        Stored::Piece(p) => p.id() == id,
        Stored::Part(p) | Stored::Blade(p) => p == id,
    }
}

impl Pack {
    fn take(&mut self, what: &Held, n: u32) -> Result<Load, Refusal> {
        // A pack has one place for magazines, whatever it was filled from.
        let belt = std::mem::take(&mut self.pouch.belt);
        self.pouch.pack.splice(0..0, belt);
        Ok(match what {
            Held::Gear { at, id } => {
                let at = usize::from(*at);
                if !self.gear.get(at).is_some_and(|s| named(s, id) && s.item().is_none()) {
                    return Err(Refusal::Gone);
                }
                Load::Gear(self.gear.remove(at))
            }
            Held::Made { item } => {
                let at = self.gear.iter().position(|s| s.item() == Some(*item)).ok_or(Refusal::Gone)?;
                Load::Gear(self.gear.remove(at))
            }
            Held::Magazine { at, count } => Load::Magazine(pick(&mut self.pouch.pack, *at, *count)?),
            Held::Loose { ammo, round } => {
                let ammo: Ammo = serde_json::from_value(ammo.as_str().into()).map_err(|_| Refusal::Invalid)?;
                let round = of_kind(*round);
                Load::Loose(ammo, round, less(self.pouch.loose.get_mut(&(ammo, round)).ok_or(Refusal::Gone)?, n)?)
            }
            Held::Thrown { id } => Load::Thrown(id.clone(), less(self.thrown.get_mut(id).ok_or(Refusal::Gone)?, n)?),
            Held::Dressings => Load::Dressings(less(&mut self.dressings, n)?),
            Held::Supplies => Load::Supplies(less(&mut self.supplies, n)?),
            Held::Gun { .. } | Held::Piece { .. } | Held::Blade | Held::Fitted { .. } => return Err(Refusal::Invalid),
        })
    }

    fn put(&mut self, load: Load) {
        match load {
            Load::Gear(s) => self.gear.push(s),
            Load::Magazine(m) => self.pouch.pack.push(m),
            Load::Loose(a, r, n) => *self.pouch.loose.entry((a, r)).or_default() += n,
            Load::Thrown(k, n) => *self.thrown.entry(k).or_default() += n,
            Load::Dressings(n) => self.dressings += n,
            Load::Supplies(n) => self.supplies += n,
        }
    }

    fn pour(&mut self, other: Pack) {
        let Pack { pouch, thrown, dressings, supplies, gear } = other;
        let mags = pouch.belt.into_iter().chain(pouch.pack).map(Load::Magazine);
        let loose = pouch.loose.into_iter().map(|((a, r), n)| Load::Loose(a, r, n));
        let thrown = thrown.into_iter().map(|(k, n)| Load::Thrown(k, n));
        let rest = [Load::Dressings(dressings), Load::Supplies(supplies)];
        gear.into_iter().map(Load::Gear).chain(mags).chain(loose).chain(thrown).chain(rest).for_each(|l| self.put(l));
    }
}

fn pick(from: &mut Vec<Magazine>, at: u16, count: u32) -> Result<Magazine, Refusal> {
    let at = usize::from(at);
    if from.get(at).is_none_or(|m| m.count != count) {
        return Err(Refusal::Gone);
    }
    Ok(from.remove(at))
}

fn of_kind(r: RoundKind) -> Round {
    match r {
        RoundKind::Standard => Round::Standard,
        RoundKind::HardTip => Round::HardTip,
        RoundKind::Hot => Round::Hot,
    }
}

/// Whether someone may have this much of what comes in numbers. Whoever had more before may keep it.
fn few_enough(kit: &Kit, was: &Kit) -> bool {
    let mags = |k: &Kit| k.pouch.belt.len() + k.pouch.pack.len();
    kit.thrown.iter().all(|(k, n)| *n <= MOST_THROWN.max(was.thrown.get(k).copied().unwrap_or(0)))
        && kit.dressings <= MOST_DRESSINGS.max(was.dressings)
        && kit.supplies <= MOST_SUPPLIES.max(was.supplies)
        && mags(kit) <= MOST_MAGAZINES.max(mags(was))
}

impl Fight {
    /// How things on the ground are now. Those with nothing left in them are gone.
    pub(super) fn lay(&mut self, piles: Vec<Remains>) {
        for p in piles {
            self.remains.retain(|r| r.entity != p.entity);
            if !p.pack.is_empty() {
                self.remains.push(p);
            }
        }
    }

    pub(super) fn clear_away(&mut self, now: i64) {
        self.remains.retain(|r| !r.npc || now - r.since < LITTER);
    }

    fn reaches(&self, h: &Here, who: AccountId, r: &Remains) -> bool {
        apart(h.around, &r.pose, &self.fighters[&who].foot.pose()) <= REACH
    }

    fn pile(&self, h: &Here, who: AccountId, id: EntityId) -> Result<Remains, Refusal> {
        let r = self.remains.iter().find(|r| r.entity == id).ok_or(Refusal::Gone)?;
        if self.reaches(h, who, r) { Ok(r.clone()) } else { Err(Refusal::TooFar) }
    }

    /// What they put down here before, or a new place for it.
    fn ground(&self, h: &mut Here, who: AccountId) -> Result<Remains, Refusal> {
        let f = &self.fighters[&who];
        if let Some(r) = self.remains.iter().find(|r| r.owner == who && self.reaches(h, who, r)) {
            return Ok(r.clone());
        }
        // Out in the open with nothing to lie on, it would be gone at once.
        if !f.foot.grounded && !matches!(f.foot.frame, FrameId::Interior(_)) {
            return Err(Refusal::NotAllowed);
        }
        Ok(Remains { entity: h.new_id(), owner: who, name: f.name.clone(), pose: f.foot.pose(), since: h.now, nth: rand::random::<u64>() | 1, npc: false, pack: Pack::default() })
    }

    /// Tells someone what is in reach.
    pub(super) fn near(&mut self, h: &mut Here, who: AccountId) -> Result<(), Refusal> {
        self.settle_up(h);
        let me = self.fighters[&who].foot.pose();
        let mut close: Vec<_> = self.remains.iter().map(|r| (apart(h.around, &r.pose, &me), r)).filter(|(d, _)| *d <= REACH).collect();
        close.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut piles: Vec<_> = close.into_iter().take(MOST_PILES).map(|(_, r)| PileCard { who: Some(r.entity), name: r.name.clone(), inside: r.pack.card(&self.cat) }).collect();
        if self.at_a_shelf(h, who).is_ok() {
            let kit = self.fighters[&who].own_kit();
            let mut inside = kit.kept.card(&self.cat);
            // What players made comes last: the others go by their place in the list.
            inside.gear = kit.stored.iter().chain(&self.in_locker(h, who)).map(stored_card).chain(self.unused(h, who).into_iter().map(|u| u.1)).collect();
            piles.insert(0, PileCard { who: None, name: String::new(), inside });
        }
        self.me(who, FightEvent::Near { piles });
        Ok(())
    }

    /// Whether they may go through their things at all.
    fn hands_free(&self, h: &Here, who: AccountId) -> Result<(), Refusal> {
        let f = &self.fighters[&who];
        if f.loan.is_some() || self.law.prison.left(who, h.now).is_some() {
            return Err(Refusal::NotAllowed);
        }
        if f.doing.is_some() { Err(Refusal::Busy) } else { Ok(()) }
    }

    /// Moves one thing, or some of what comes in numbers. What it takes the place of goes where it came
    /// from, or on the ground when that was something lying there.
    pub(super) fn shift(&mut self, h: &mut Here, who: AccountId, tx: TxId, ask: Shift) -> Result<(), Refusal> {
        let Shift { what, from, to, count, onto } = ask;
        self.hands_free(h, who)?;
        if from == to || count == 0 || from == Nook::Ground || matches!(to, Nook::Pile(_)) {
            return Err(Refusal::Invalid);
        }
        if from == Nook::Locker || to == Nook::Locker {
            self.at_a_shelf(h, who)?;
        }
        self.stop_loading(who);
        let was = self.fighters[&who].kit.clone();
        let mut kit = was.clone();
        let mut bag = kit.open_bag();
        let mut kept = std::mem::take(&mut kit.kept);
        kept.gear = std::mem::take(&mut kit.stored);
        let mut source = if let Nook::Pile(id) = from { Some(self.pile(h, who, id)?) } else { None };
        let mut ground = None;
        let mut entries = Vec::new();

        // Out of where it is.
        let mut loads = Vec::new();
        match from {
            Nook::Worn => loads.extend(self.off_body(&mut kit, &what)?),
            Nook::Belt => match what {
                Held::Magazine { at, count } => loads.push(Load::Magazine(pick(&mut kit.pouch.belt, at, count)?)),
                _ => return Err(Refusal::Invalid),
            },
            Nook::Bag => loads.push(bag.take(&what, count)?),
            Nook::Pile(_) => loads.push(source.as_mut().expect("just found").pack.take(&what, count)?),
            Nook::Locker => match what {
                Held::Made { item } => loads.push(self.out_of_books(h, who, item, &mut entries)?),
                _ => loads.push(kept.take(&what, count)?),
            },
            Nook::Ground => return Err(Refusal::Invalid),
        }
        // A backpack that is taken off takes what is in it along.
        let pack_off = from == Nook::Worn && loads.iter().any(|l| matches!(l, Load::Gear(Stored::Piece(p)) if p.slot == PieceSlot::Pack));

        // And into where it goes.
        let mut back = Vec::new();
        match to {
            Nook::Worn => {
                for l in loads {
                    back.extend(self.onto_body(&mut kit, l, onto, from == Nook::Locker)?);
                }
            }
            Nook::Belt => {
                for l in loads {
                    let Load::Magazine(m) = l else { return Err(Refusal::Invalid) };
                    kit.pouch.belt.push(m);
                }
                if kit.pouch.belt.len() > room::loops(&self.cat.armour, &kit.worn) {
                    return Err(Refusal::NoSpace);
                }
            }
            Nook::Bag => loads.into_iter().for_each(|l| bag.put(l)),
            Nook::Locker => {
                loads.into_iter().for_each(|l| kept.put(l));
                if pack_off {
                    kept.pour(std::mem::take(&mut bag));
                }
            }
            Nook::Ground => {
                // Shuffling things about on the ground would only make more of them.
                if source.is_some() {
                    return Err(Refusal::Invalid);
                }
                let g = ground.insert(self.ground(h, who)?);
                loads.into_iter().for_each(|l| g.pack.put(l));
                if pack_off {
                    g.pack.pour(std::mem::take(&mut bag));
                }
            }
            Nook::Pile(_) => return Err(Refusal::Invalid),
        }
        for s in back {
            match from {
                Nook::Locker => kept.gear.push(s),
                Nook::Pile(_) => match &mut source {
                    Some(r) if r.owner == who => r.pack.gear.push(s),
                    _ => {
                        if ground.is_none() {
                            ground = Some(self.ground(h, who)?);
                        }
                        ground.as_mut().expect("just set").pack.gear.push(s);
                    }
                },
                _ => bag.gear.push(s),
            }
        }

        self.may_change_clothes(h, who, &was, &kit)?;
        kit.gain(bag);
        // A backpack picked up off the ground or a body by someone who wore none comes with what is in it.
        let pack = |k: &Kit| k.worn.get(PieceSlot::Pack).is_some();
        if let Some(r) = source.as_mut().filter(|_| to == Nook::Worn && !pack(&was) && pack(&kit)) {
            self.fill(&mut kit, &mut r.pack);
        }
        let stored = std::mem::take(&mut kept.gear);
        let (made, plain): (Vec<_>, Vec<_>) = stored.into_iter().partition(|s| s.item().is_some());
        (kit.stored, kit.kept) = (plain, kept);
        let pouring = to == Nook::Bag || to == Nook::Belt || to == Nook::Worn;
        let crowded = [&source, &ground].into_iter().flatten().map(|r| r.pack.gear.len()).chain([kit.stored.len()]).any(|n| n > MOST_STORED);
        if crowded || !kit.closes(&self.cat, &was) || (pouring && !few_enough(&kit, &was)) {
            return Err(Refusal::NoSpace);
        }

        let off: BTreeMap<_, _> = made.into_iter().filter_map(|s| Some((s.item()?, s))).collect();
        let piles: Vec<_> = source.into_iter().chain(ground).collect();
        self.save_move(h, who, tx, was, kit, entries, off, piles)?;
        self.near(h, who)
    }

    /// Saves a move once it is known how everything is after it. The books say where each made thing is now.
    #[allow(clippy::too_many_arguments)]
    fn save_move(&mut self, h: &mut Here, who: AccountId, tx: TxId, was: Kit, kit: Kit, mut entries: Vec<Entry>, off: BTreeMap<ItemId, Stored>, piles: Vec<Remains>) -> Result<(), Refusal> {
        let goes = |to: tl_ledger::Holder, item: ItemId, entries: &mut Vec<Entry>| {
            let at = h.books.holder(item).cloned().ok_or(Refusal::Gone)?;
            let ours = at == locker(who) || at == made::worn_by(who) || at == made::pile_of(who) || piles.iter().any(|r| at == made::pile_of(r.owner));
            if !ours {
                return Err(Refusal::Gone);
            }
            if at != to {
                entries.extend(Entry::item(at, to, item));
            }
            Ok(())
        };
        for item in made::left(&kit, &Kit::default()).keys() {
            goes(made::worn_by(who), *item, &mut entries)?;
        }
        for r in &piles {
            for item in r.pack.gear.iter().filter_map(Stored::item) {
                goes(made::pile_of(r.owner), item, &mut entries)?;
            }
        }
        for item in off.keys() {
            goes(locker(who), *item, &mut entries)?;
        }
        let records = off.iter().map(|(i, s)| made::record(*i, s)).collect();
        // The gun in hand stays there if nothing was done to it.
        let in_hand = self.fighters[&who].in_hand.and_then(|i| was.guns.get(i)).and_then(|g| kit.guns.iter().position(|k| k == g));
        self.save_kit(h, who, tx, kit, entries, records, off, piles)?;
        let f = self.fighters.get_mut(&who).expect("just seen");
        match in_hand {
            Some(i) => f.in_hand = Some(i),
            None if f.in_hand.is_some() => f.draw(&self.cat, None),
            None => {}
        }
        Ok(())
    }

    /// A made thing out of the locker. Parts, blades and grenades are like any other once they are out.
    fn out_of_books(&self, h: &Here, who: AccountId, item: ItemId, entries: &mut Vec<Entry>) -> Result<Load, Refusal> {
        use tl_craft::Blueprint as B;
        if h.books.holder(item) != Some(&locker(who)) {
            return Err(Refusal::Gone);
        }
        let plain = match h.making.and_then(|m| m.work_of(item)).map(|w| &w.design.makes) {
            Some(B::GunPart(id)) => Load::Gear(Stored::Part(id.clone())),
            Some(B::Blade(id)) => Load::Gear(Stored::Blade(id.clone())),
            Some(B::Thrown(id)) => Load::Thrown(id.clone(), 1),
            _ => return self.off_bench(h, item).map(Load::Gear).ok_or(Refusal::Invalid),
        };
        entries.extend(Entry::item(locker(who), tl_ledger::Holder::wallet(tl_ledger::SCRAP), item));
        Ok(plain)
    }

    fn off_body(&self, kit: &mut Kit, what: &Held) -> Result<Vec<Load>, Refusal> {
        let out = match what {
            Held::Gun { at, id } => {
                let at = usize::from(*at);
                if kit.guns.get(at).is_none_or(|g| g.spec != *id) {
                    return Err(Refusal::Gone);
                }
                vec![Stored::Gun(kit.guns.remove(at))]
            }
            Held::Piece { slot } => {
                let slot = PieceSlot::ALL.into_iter().find(|s| format!("{s:?}").to_lowercase() == *slot).ok_or(Refusal::Invalid)?;
                change_out_of(&mut kit.worn, slot).into_iter().map(Stored::Piece).collect()
            }
            Held::Blade => kit.blade.take().map(Stored::Blade).into_iter().collect(),
            Held::Fitted { gun, part } => {
                let slot = self.cat.part(part).ok_or(Refusal::Invalid)?.slot;
                let g = kit.guns.get_mut(usize::from(*gun)).filter(|g| g.parts.contains(part)).ok_or(Refusal::Gone)?;
                g.remove_part(&self.cat, slot).map(Stored::Part).into_iter().collect()
            }
            _ => return Err(Refusal::Invalid),
        };
        if out.is_empty() { Err(Refusal::Gone) } else { Ok(out.into_iter().map(Load::Gear).collect()) }
    }

    /// Puts something on, and returns what it takes the place of.
    fn onto_body(&self, kit: &mut Kit, load: Load, onto: Option<u8>, at_locker: bool) -> Result<Vec<Stored>, Refusal> {
        let Load::Gear(s) = load else { return Err(Refusal::Invalid) };
        let onto = onto.map(usize::from);
        Ok(match s {
            Stored::Gun(g) => {
                let spec = self.cat.gun(&g.spec).ok_or(Refusal::Invalid)?;
                let old = match onto {
                    Some(i) if i >= kit.guns.len() => return Err(Refusal::Gone),
                    Some(i) => Some((i, kit.guns.remove(i))),
                    None => None,
                };
                if !kit.may_carry(&self.cat, spec) {
                    return Err(Refusal::NoSpace);
                }
                kit.guns.insert(old.as_ref().map_or(kit.guns.len(), |o| o.0), g);
                old.map(|o| Stored::Gun(o.1)).into_iter().collect()
            }
            Stored::Piece(p) => {
                let cell = kit.worn.cell;
                let off = change_into(&mut kit.worn, &self.cat.armour, p).map_err(|_| Refusal::NotAllowed)?;
                // Only a locker charges a powered suit.
                if !at_locker {
                    kit.worn.cell = cell;
                }
                off.into_iter().map(Stored::Piece).collect()
            }
            Stored::Blade(b) => kit.blade.replace(b).map(Stored::Blade).into_iter().collect(),
            Stored::Part(p) => {
                let g = onto.and_then(|i| kit.guns.get_mut(i)).ok_or(Refusal::Invalid)?;
                g.fit_part(&self.cat, &p).map_err(|_| Refusal::NotAllowed)?.map(Stored::Part).into_iter().collect()
            }
        })
    }

    /// Clothes are changed in peace, and what keeps the air in stays on where there is none.
    fn may_change_clothes(&self, h: &Here, who: AccountId, was: &Kit, now: &Kit) -> Result<(), Refusal> {
        if was.worn.pieces == now.worn.pieces {
            return Ok(());
        }
        let f = &self.fighters[&who];
        if f.hurt_by.is_some_and(|(_, t)| t.0 + CALM > h.tick().0) {
            return Err(Refusal::Busy);
        }
        let sealed = |s| was.worn.get(s) != now.worn.get(s);
        if f.outside != Outside::Safe && (sealed(PieceSlot::Helmet) || sealed(PieceSlot::Pressure)) { Err(Refusal::NotAllowed) } else { Ok(()) }
    }

    /// A hand in the backpack is not loading a gun.
    fn stop_loading(&mut self, who: AccountId) {
        let f = self.fighters.get_mut(&who).expect("just seen");
        if let Some(g) = f.in_hand.and_then(|i| f.kit.guns.get_mut(i)).filter(|g| g.reloading()) {
            g.interrupt();
        }
    }

    /// Moves into a kit what fits of this pack, what is needed most first, one at a time. The rest stays.
    fn fill(&self, kit: &mut Kit, from: &mut Pack) {
        let mut all = Pack::default();
        all.pour(std::mem::take(from));
        let Pack { pouch, thrown, dressings, supplies, gear } = all;
        let ones = (0..dressings).map(|_| Load::Dressings(1)).chain(pouch.pack.into_iter().map(Load::Magazine));
        let ones = ones.chain(pouch.loose.into_iter().flat_map(|((a, r), n)| (0..n).map(move |_| Load::Loose(a, r, 1))));
        let ones = ones.chain(thrown.into_iter().flat_map(|(k, n)| (0..n).map(move |_| Load::Thrown(k.clone(), 1))));
        for l in ones.chain((0..supplies).map(|_| Load::Supplies(1))).chain(gear.into_iter().map(Load::Gear)) {
            let mut one = Pack::default();
            one.put(l);
            let before = kit.clone();
            kit.gain(one.clone());
            if !(kit.closes(&self.cat, &before) && few_enough(kit, &before)) {
                *kit = before;
                from.pour(one);
            }
        }
    }

    /// Everything that fits out of something on the ground. With `fits` off all of it, for what goes back to its owner.
    pub(super) fn take_pack(&mut self, h: &mut Here, tx: TxId, id: EntityId, who: AccountId, fits: bool) -> Result<(), Refusal> {
        if fits {
            self.hands_free(h, who)?;
        }
        let mut pile = self.remains.iter().find(|r| r.entity == id).ok_or(Refusal::Gone)?.clone();
        self.stop_loading(who);
        let was = self.fighters.get(&who).ok_or(Refusal::Gone)?.kit.clone();
        let mut kit = was.clone();
        if fits {
            self.fill(&mut kit, &mut pile.pack);
            if kit == was {
                return Err(Refusal::NoSpace);
            }
        } else {
            kit.gain(std::mem::take(&mut pile.pack));
        }
        self.save_move(h, who, tx, was, kit, Vec::new(), BTreeMap::new(), vec![pile])
    }

    /// Fills magazines from others that are part empty, those on the belt first.
    pub(super) fn repack(&mut self, h: &mut Here, who: AccountId, tx: TxId) -> Result<(), Refusal> {
        self.hands_free(h, who)?;
        self.stop_loading(who);
        let was = self.fighters[&who].kit.clone();
        let mut kit = was.clone();
        let mut mags: Vec<_> = kit.pouch.belt.iter_mut().chain(&mut kit.pouch.pack).collect();
        let same = |a: &Magazine, b: &Magazine| (a.maker, a.ammo, a.round, a.capacity) == (b.maker, b.ammo, b.round, b.capacity);
        for to in 0..mags.len() {
            for from in (to + 1..mags.len()).rev() {
                let n = (mags[to].capacity - mags[to].count.min(mags[to].capacity)).min(mags[from].count);
                if n > 0 && mags[to].count > 0 && same(mags[to], mags[from]) {
                    mags[to].count += n;
                    mags[from].count -= n;
                }
            }
        }
        if kit == was {
            return Err(Refusal::Gone);
        }
        self.save_move(h, who, tx, was, kit, Vec::new(), BTreeMap::new(), Vec::new())
    }
}

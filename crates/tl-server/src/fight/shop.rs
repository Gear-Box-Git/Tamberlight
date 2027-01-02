//! Lockers and counters: buying gear, storing it, wearing it and fitting parts.

use super::*;
use data::Ware;
use fighter::{full, stored_card, Stored};
use tl_core::fight::{BuildFrom, Paint, Scars, ShelfRow};
use tl_gear::{
    armour::Piece,
    catalogue::Feed,
    locker::{change_into, change_out_of},
};
use tl_jobs::locker;
use tl_ledger::{Holder, SCRAP};

/// The clinic's work on a face, among its goods.
const SCARS: &str = "scars";
pub(super) const MOST_DRESSINGS: u32 = 10;
pub(super) const MOST_SUPPLIES: u32 = 6;
/// Nobody can buy ammunition beyond this load, kilograms.
const MOST_KG: f64 = 40.0;
pub(super) const MOST_STORED: usize = 60;

impl Fight {
    pub(super) fn sells(&self, i: usize, point: &str) -> Result<&[Ware], Refusal> {
        self.data.sells(scene()[i].name, point).ok_or(Refusal::Invalid)
    }

    pub(super) fn browse(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        self.settle_up(h);
        let i = self.at_point(h, who, target, point)?;
        let mut rows = self.rows(who, self.sells(i, point)?);
        let stock = self.stock.get(&counter(i, point));
        for r in rows.iter_mut().filter(|r| runs_out(&r.kind)) {
            r.left = Some(stock.unwrap_or(&Stock::default()).left(&r.id, r.price, h.now));
        }
        // What players made comes last: the others go by their place in the list.
        let stored = self.fighters[&who].kit.stored.iter().chain(&self.in_locker(h, who)).map(|s| stored_card(&self.cat, s)).chain(self.unused(h, who).into_iter().map(|u| u.1)).collect();
        self.me(who, FightEvent::Shelf { rows, stored });
        // Dirt builds up without a word, and the bench shows it. Only when it has changed: a client at a
        // counter asks again whenever its kit is told.
        let f = self.fighters.get_mut(&who).expect("at a counter");
        f.untold |= f.care() != f.told.care;
        Ok(())
    }

    fn rows(&self, who: AccountId, wares: &[Ware]) -> Vec<ShelfRow> {
        let row = |id: String, name: &str, kind: &str, price: i64, line: String| ShelfRow { id, name: name.into(), kind: kind.into(), price, line, left: None };
        let mine = &self.fighters[&who].kit.guns;
        let mut out = Vec::new();
        for w in wares {
            match w {
                Ware::Guns => out.extend(self.cat.guns.iter().map(|g| {
                    row(g.id.clone(), &g.name, "gun", g.price, format!("{} · {} rounds · {:.1} kg", g.maker.name(), g.capacity, g.weight_g / 1000.0))
                })),
                Ware::Parts => out.extend(self.cat.parts.iter().map(|p| row(p.id.clone(), &p.name, "part", p.price, p.line.clone()))),
                Ware::Blades => out.extend(self.cat.blades.iter().map(|b| row(b.id.clone(), &b.name, "blade", b.price, b.maker.name().into()))),
                Ware::Thrown => out.extend(self.cat.thrown.iter().map(|t| row(t.id.clone(), &t.name, "thrown", t.price, t.maker.name().into()))),
                Ware::Care => {
                    out.push(row("dressing".into(), "Dressing", "care", self.data.dressing_price, "Closes one wound".into()));
                    if self.fighters[&who].own_kit().scars != Scars::default() {
                        out.push(row(SCARS.into(), "Scar treatment", "care", self.data.scar_price, "Removes every scar your injuries left. Scars you chose for yourself stay".into()));
                    }
                }
                Ware::Supplies => out.push(row("supplies".into(), "Medical supplies", "care", self.data.supply_price, "Lets one person wake in a ship's sick bay · 1.5 kg".into())),
                Ware::Ammo => {
                    let mut seen = Vec::new();
                    for spec in mine.iter().filter_map(|g| self.cat.gun(&g.spec)) {
                        // Loose rounds fit any gun of their kind; magazines only their maker's.
                        let same = (spec.ammo, (spec.feed == Feed::Magazine).then(|| spec.id.clone()));
                        if seen.contains(&same) {
                            continue;
                        }
                        seen.push(same);
                        let kinds: &[Round] = if spec.ammo.has_round_types() { &[Round::Standard, Round::HardTip, Round::Hot] } else { &[Round::Standard] };
                        for r in kinds {
                            let id = format!("ammo:{}:{r:?}", spec.id);
                            let name = match r {
                                Round::Standard => "rounds",
                                Round::HardTip => "hard tip rounds",
                                Round::Hot => "hot rounds",
                            };
                            out.push(row(id, &format!("{} {name}", spec.name), "ammo", self.ammo_price(spec, *r), format!("{} in each", spec.capacity)));
                        }
                    }
                }
                Ware::Armour => {
                    for set in &self.cat.armour.sets {
                        for p in &set.pieces {
                            let id = Piece::new(set.maker, set.weight, p.slot).id();
                            out.push(row(id, &p.name, "armour", p.price, format!("{} {} · {:.1} kg", set.maker.name(), set.name, p.weight_g / 1000.0)));
                        }
                    }
                    for l in &self.cat.armour.layers {
                        let id = |slot| Piece::new(l.maker, tl_gear::armour::Weight::Light, slot).id();
                        out.push(row(id(PieceSlot::Pressure), &l.pressure.name, "armour", l.pressure.price, format!("{} pressure suit", l.maker.name())));
                        out.push(row(id(PieceSlot::Skin), &l.skin.name, "armour", l.skin.price, format!("{} skin suit", l.maker.name())));
                    }
                }
            }
        }
        out
    }

    fn ammo_price(&self, spec: &tl_gear::catalogue::GunSpec, r: Round) -> i64 {
        // Charge weighs nothing but still costs something to fill.
        let grams = spec.ammo.round_g().max(4.0) * f64::from(spec.capacity);
        let kind = if r == Round::Standard { 1.0 } else { 2.0 };
        (grams * self.data.ammo_price * kind).ceil() as i64
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn buy(&mut self, h: &mut Here, who: AccountId, tx: TxId, target: EntityId, point: &str, id: &str, count: u32) -> Result<(), Refusal> {
        let i = self.at_point(h, who, target, point)?;
        // Asked again after a lost reply. A scar that is gone is no longer on the list.
        if h.books.did(tx) {
            return self.browse(h, who, target, point);
        }
        // The price is always the server's, and so is the list.
        let row = self.rows(who, self.sells(i, point)?).into_iter().find(|r| r.id == id).ok_or(Refusal::Invalid)?;
        let count = if matches!(row.kind.as_str(), "ammo" | "thrown" | "care") && id != SCARS { count } else { 1 };
        if !(1..=20).contains(&count) {
            return Err(Refusal::Invalid);
        }
        let mut kit = self.fighters[&who].kit.clone();
        match row.kind.as_str() {
            "gun" => {
                let spec = self.cat.gun(id).ok_or(Refusal::Invalid)?;
                let gun = gun::Gun::new(spec, tx.0 as u64);
                if kit.may_carry(&self.cat, spec) { kit.guns.push(gun) } else { put_by(&mut kit, Stored::Gun(gun))? }
            }
            "part" => put_by(&mut kit, Stored::Part(id.into()))?,
            "armour" => {
                let piece = Piece::from_id(id).ok_or(Refusal::Invalid)?;
                // Straight on. What cannot be worn yet waits in the locker.
                match change_into(&mut kit.worn, &self.cat.armour, piece.clone()) {
                    Ok(off) => put_all_by(&mut kit, off)?,
                    Err(_) => put_by(&mut kit, Stored::Piece(piece))?,
                }
            }
            "blade" => wear_blade(&mut kit, id)?,
            "thrown" => pocket(&mut kit, id, count)?,
            "care" if id == SCARS => kit.scars = Scars::default(),
            "care" => {
                let (have, most) = if id == "supplies" { (&mut kit.supplies, MOST_SUPPLIES) } else { (&mut kit.dressings, MOST_DRESSINGS) };
                *have += count;
                if *have > most {
                    return Err(Refusal::NoSpace);
                }
            }
            _ => {
                let mut parts = id.split(':').skip(1);
                let spec = parts.next().and_then(|g| self.cat.gun(g)).ok_or(Refusal::Invalid)?;
                let r = match parts.next() {
                    Some("HardTip") => Round::HardTip,
                    Some("Hot") => Round::Hot,
                    _ => Round::Standard,
                };
                if spec.feed == Feed::Magazine {
                    for _ in 0..count {
                        // The first few go on the chest, the rest in the backpack.
                        let list = if kit.pouch.belt.len() < 6.min(tl_gear::room::loops(&self.cat.armour, &kit.worn)) { &mut kit.pouch.belt } else { &mut kit.pouch.pack };
                        list.push(gun::Magazine { round: r, ..full(spec) });
                    }
                } else {
                    *kit.pouch.loose.entry((spec.ammo, r)).or_default() += count * spec.capacity;
                }
                if kit.load_kg(&self.cat) > MOST_KG || kit.pouch.belt.len() + kit.pouch.pack.len() > 40 {
                    return Err(Refusal::NoSpace);
                }
            }
        }
        if !kit.closes(&self.cat, &self.fighters[&who].kit) {
            return Err(Refusal::NoSpace);
        }
        self.sell(h, who, tx, &counter(i, point), &[(&row, count)], kit, Vec::new())?;
        self.browse(h, who, target, point)
    }

    /// Takes these goods off a shelf and their price from the buyer, in the same save as the kit that has them.
    /// `entries` is what else moves with it.
    #[allow(clippy::too_many_arguments)]
    fn sell(&mut self, h: &mut Here, who: AccountId, tx: TxId, shelf: &str, goods: &[(&ShelfRow, u32)], kit: Kit, mut entries: Vec<Entry>) -> Result<(), Refusal> {
        let price: i64 = goods.iter().map(|(r, n)| r.price * i64::from(*n)).sum();
        if h.books.credits(who) < price {
            return Err(Refusal::NotEnoughMoney);
        }
        // The shelf is saved with the sale, so a kill between them can lose neither.
        let mut records = Vec::new();
        let mut stock = self.stock.get(shelf).cloned().unwrap_or_default();
        for (r, n) in goods.iter().filter(|(r, _)| runs_out(&r.kind)) {
            if !stock.take(&r.id, r.price, *n, h.now) {
                return Err(Refusal::Gone);
            }
            records = vec![RecordChange::put(KIND_STOCK, shelf.to_string(), serde_json::to_vec(&stock).expect("plain numbers"))];
        }
        let till = Holder::wallet(npc_account("corrin.outfitter"));
        if price > 0 {
            entries.extend(Entry::credits(Holder::wallet(who), till, price));
        }
        self.change(h, who, tx, kit, entries, records)?;
        self.stock.insert(shelf.into(), stock);
        Ok(())
    }

    /// A gun with exactly these parts, for the price of those the player has not got.
    #[allow(clippy::too_many_arguments)]
    pub(super) fn build(&mut self, h: &mut Here, who: AccountId, tx: TxId, target: EntityId, point: &str, from: BuildFrom, parts: Vec<String>, at_most: i64) -> Result<(), Refusal> {
        let i = self.at_point(h, who, target, point)?;
        // Asked again after a lost reply. The parts are on the gun by now, so the sums below would differ.
        if h.books.did(tx) {
            return self.browse(h, who, target, point);
        }
        let rows = self.rows(who, self.sells(i, point)?);
        let sold = |kind: &str, id: &str| rows.iter().find(|r| r.kind == kind && r.id == id).ok_or(Refusal::Gone);
        let mut kit = self.fighters[&who].kit.clone();
        let mut goods = Vec::new();
        let mut gun = match &from {
            BuildFrom::Carried(at) => kit.guns.get(usize::from(*at)).cloned().ok_or(Refusal::Gone)?,
            BuildFrom::Stored(at) => match kit.stored.get(usize::from(*at)) {
                Some(Stored::Gun(g)) => g.clone(),
                _ => return Err(Refusal::Gone),
            },
            BuildFrom::New(id) => {
                goods.push((sold("gun", id)?, 1));
                gun::Gun::new(self.cat.gun(id).ok_or(Refusal::Invalid)?, tx.0 as u64)
            }
        };
        let had = std::mem::replace(&mut gun.parts, parts);
        gun.stats(&self.cat).map_err(|_| Refusal::NotAllowed)?;
        let off: Vec<_> = had.iter().filter(|p| !gun.parts.contains(p)).cloned().collect();
        let mut used = Vec::new();
        let mut used_up = Vec::new();
        let made = self.unused(h, who);
        for p in gun.parts.iter().filter(|p| !had.contains(p)) {
            match kit.stored.iter().position(|s| matches!(s, Stored::Part(have) if have == p)) {
                Some(at) => used.push(at),
                None => match made.iter().find(|(_, c)| c.id == *p) {
                    Some((item, _)) => used_up.extend(Entry::item(locker(who), Holder::wallet(SCRAP), *item)),
                    None => goods.push((sold("part", p)?, 1)),
                },
            }
        }
        if goods.iter().map(|(r, _)| r.price).sum::<i64>() > at_most {
            return Err(Refusal::PriceMoved);
        }
        // The gun goes back in its place before the used parts leave the locker, which moves what is after them.
        match from {
            BuildFrom::Carried(at) => kit.guns[usize::from(at)] = gun,
            BuildFrom::Stored(at) => kit.stored[usize::from(at)] = Stored::Gun(gun),
            BuildFrom::New(id) => {
                let spec = self.cat.gun(&id).ok_or(Refusal::Invalid)?;
                if kit.may_carry(&self.cat, spec) { kit.guns.push(gun) } else { put_by(&mut kit, Stored::Gun(gun))? }
            }
        }
        used.sort_unstable();
        for at in used.into_iter().rev() {
            kit.stored.remove(at);
        }
        off.into_iter().try_for_each(|p| put_by(&mut kit, Stored::Part(p)))?;
        self.fighters.get_mut(&who).expect("at a counter").draw(&self.cat, None);
        self.sell(h, who, tx, &counter(i, point), &goods, kit, used_up)?;
        self.browse(h, who, target, point)
    }

    /// At any shelf of theirs.
    pub(super) fn at_a_shelf(&self, h: &Here, who: AccountId) -> Result<(), Refusal> {
        let near = scene().iter().zip(h.buildings).any(|(b, id)| {
            b.place.points.iter().any(|p| self.data.sells(b.name, &p.name).is_some() && self.at_point(h, who, *id, &p.name).is_ok())
        });
        if near { Ok(()) } else { Err(Refusal::TooFar) }
    }

    pub(super) fn take(&mut self, h: &mut Here, who: AccountId, tx: TxId, i: usize) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        if i >= kit.stored.len() {
            return Err(Refusal::Gone);
        }
        match kit.stored.remove(i) {
            Stored::Gun(g) => {
                let spec = self.cat.gun(&g.spec).ok_or(Refusal::Invalid)?;
                if !kit.may_carry(&self.cat, spec) {
                    return Err(Refusal::NoSpace);
                }
                kit.guns.push(g);
            }
            Stored::Piece(p) => {
                let off = change_into(&mut kit.worn, &self.cat.armour, p).map_err(|_| Refusal::NotAllowed)?;
                put_all_by(&mut kit, off)?;
            }
            Stored::Blade(b) => kit.stored.extend(kit.blade.replace(b).map(Stored::Blade)),
            Stored::Part(_) => return Err(Refusal::Invalid),
        }
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }

    pub(super) fn store(&mut self, h: &mut Here, who: AccountId, tx: TxId, i: usize) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        if i >= kit.guns.len() {
            return Err(Refusal::Gone);
        }
        let g = kit.guns.remove(i);
        put_by(&mut kit, Stored::Gun(g))?;
        self.fighters.get_mut(&who).expect("at a shelf").draw(&self.cat, None);
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }

    /// Fits a stored part. The one it replaces is stored.
    pub(super) fn fit_part(&mut self, h: &mut Here, who: AccountId, tx: TxId, i: usize, part: &str) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        let mut used_up = Vec::new();
        if let Some(have) = kit.stored.iter().position(|s| *s == Stored::Part(part.into())) {
            kit.stored.remove(have);
        } else {
            let made = self.unused(h, who).into_iter().find(|(_, c)| c.id == part).ok_or(Refusal::Gone)?;
            used_up.extend(Entry::item(locker(who), Holder::wallet(SCRAP), made.0));
        }
        let old = kit.guns.get_mut(i).ok_or(Refusal::Gone)?.fit_part(&self.cat, part).map_err(|_| Refusal::NotAllowed)?;
        kit.stored.extend(old.map(Stored::Part));
        self.rebuilt(h, who, tx, kit, used_up)
    }

    pub(super) fn remove_part(&mut self, h: &mut Here, who: AccountId, tx: TxId, i: usize, part: &str) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        let slot = self.cat.part(part).ok_or(Refusal::Invalid)?.slot;
        let g = kit.guns.get_mut(i).ok_or(Refusal::Gone)?;
        // By name, so that a second press cannot take off whatever was fitted in between.
        if !g.parts.iter().any(|p| p == part) {
            return Err(Refusal::Gone);
        }
        let off = g.remove_part(&self.cat, slot).ok_or(Refusal::Gone)?;
        put_by(&mut kit, Stored::Part(off))?;
        self.rebuilt(h, who, tx, kit, Vec::new())
    }

    /// The gun that is on the bench: one carried or stored, never one still in the shop.
    fn on_bench<'k>(kit: &'k mut Kit, which: &BuildFrom) -> Result<&'k mut gun::Gun, Refusal> {
        match which {
            BuildFrom::Carried(at) => kit.guns.get_mut(usize::from(*at)).ok_or(Refusal::Gone),
            BuildFrom::Stored(at) => match kit.stored.get_mut(usize::from(*at)) {
                Some(Stored::Gun(g)) => Ok(g),
                _ => Err(Refusal::Gone),
            },
            BuildFrom::New(_) => Err(Refusal::Invalid),
        }
    }

    pub(super) fn clean_gun(&mut self, h: &mut Here, who: AccountId, tx: TxId, which: BuildFrom) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        let g = Self::on_bench(&mut kit, &which)?;
        if g.dirt <= 0.0 {
            return Err(Refusal::Invalid);
        }
        g.clean();
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }

    pub(super) fn repair_gun(&mut self, h: &mut Here, who: AccountId, tx: TxId, which: BuildFrom, at_most: i64) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        let g = Self::on_bench(&mut kit, &which)?;
        let spec = self.cat.gun(&g.spec).ok_or(Refusal::Invalid)?;
        let price = gun::repair_price(g.condition, spec.price);
        if price == 0 {
            return Err(Refusal::Invalid);
        }
        if price > at_most {
            return Err(Refusal::PriceMoved);
        }
        if h.books.credits(who) < price {
            return Err(Refusal::NotEnoughMoney);
        }
        g.repair(spec, true);
        let till = Holder::wallet(npc_account("corrin.outfitter"));
        self.change(h, who, tx, kit, Entry::credits(Holder::wallet(who), till, price).into(), Vec::new())?;
        Ok(())
    }

    /// Where they stand, without a bench: as far as its maker's promise goes. Harrow's goes furthest.
    pub(super) fn mend_gun(&mut self, h: &mut Here, who: AccountId, tx: TxId, i: usize) -> Result<(), Refusal> {
        let f = &self.fighters[&who];
        if f.hurt_by.is_some_and(|(_, t)| t.0 + 10 * SECOND > h.tick().0) || f.doing.is_some() {
            return Err(Refusal::Busy);
        }
        let mut kit = f.kit.clone();
        let g = kit.guns.get_mut(i).ok_or(Refusal::Gone)?;
        let spec = self.cat.gun(&g.spec).ok_or(Refusal::Invalid)?;
        if g.condition >= spec.maker.field_repair() - 0.005 {
            return Err(Refusal::Invalid);
        }
        g.interrupt();
        g.repair(spec, false);
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }

    /// A gun that has just been worked on is on the bench, not in the hand.
    fn rebuilt(&mut self, h: &mut Here, who: AccountId, tx: TxId, kit: Kit, used_up: Vec<Entry>) -> Result<(), Refusal> {
        self.fighters.get_mut(&who).expect("at a shelf").draw(&self.cat, None);
        self.change(h, who, tx, kit, used_up, Vec::new())
    }

    pub(super) fn take_off(&mut self, h: &mut Here, who: AccountId, tx: TxId, slot: &str) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        let slot = PieceSlot::ALL.into_iter().find(|s| format!("{s:?}").to_lowercase() == slot).ok_or(Refusal::Invalid)?;
        let off = change_out_of(&mut kit.worn, slot);
        if off.is_empty() {
            return Err(Refusal::Gone);
        }
        put_all_by(&mut kit, off)?;
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }

    pub(super) fn paint(&mut self, h: &mut Here, who: AccountId, tx: TxId, paint: Paint) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        if paint.number.is_some_and(|n| n > Paint::HIGHEST) {
            return Err(Refusal::Invalid);
        }
        let kit = Kit { paint, ..self.fighters[&who].kit.clone() };
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }
}

/// One counter of one building, for its stock. Each hangar has shelves of its own.
fn counter(building: usize, point: &str) -> String {
    let all = scene();
    let nth = all[..building].iter().filter(|b| b.name == all[building].name).count();
    format!("{}.{nth}.{point}", all[building].name)
}

/// Rounds and dressings never run out: nobody should be stuck without them.
fn runs_out(kind: &str) -> bool {
    !matches!(kind, "ammo" | "care")
}

/// Something a player made goes back to their workshop locker instead, which [`Fight::change`] sees to.
pub(super) fn put_by(kit: &mut Kit, what: Stored) -> Result<(), Refusal> {
    if what.made().is_some() {
        return Ok(());
    }
    if kit.stored.len() >= MOST_STORED {
        return Err(Refusal::NoSpace);
    }
    kit.stored.push(what);
    Ok(())
}

/// The blade they had is stored.
pub(super) fn wear_blade(kit: &mut Kit, id: &str) -> Result<(), Refusal> {
    if kit.blade.as_deref() == Some(id) {
        return Err(Refusal::Busy);
    }
    kit.blade.replace(id.into()).map_or(Ok(()), |old| put_by(kit, Stored::Blade(old)))
}

pub(super) fn pocket(kit: &mut Kit, id: &str, count: u32) -> Result<(), Refusal> {
    let n = kit.thrown.entry(id.into()).or_default();
    *n += count;
    if *n > MOST_THROWN { Err(Refusal::NoSpace) } else { Ok(()) }
}

pub(super) fn put_all_by(kit: &mut Kit, off: Vec<Piece>) -> Result<(), Refusal> {
    off.into_iter().try_for_each(|p| put_by(kit, Stored::Piece(p)))
}

//! Lockers and counters: buying gear, storing it, wearing it and fitting parts.

use super::*;
use data::Ware;
use fighter::{full, piece_from, Stored};
use tl_core::fight::ShelfRow;
use tl_gear::{armour::Piece, catalogue::Feed, stats::fit};
use tl_ledger::Holder;

const MOST_DRESSINGS: u32 = 10;
const MOST_SUPPLIES: u32 = 6;
/// Nobody can buy ammunition beyond this load, kilograms.
const MOST_KG: f64 = 40.0;
const MOST_STORED: usize = 60;

impl Fight {
    fn sells(&self, i: usize, point: &str) -> Result<&[Ware], Refusal> {
        let place = scene()[i].name;
        self.data.shelves.iter().find(|s| s.place == place && s.point == point).map(|s| s.sells.as_slice()).ok_or(Refusal::Invalid)
    }

    pub(super) fn browse(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        let i = self.at_point(h, who, target, point)?;
        let rows = self.rows(who, self.sells(i, point)?);
        let stored = self.fighters[&who].kit.stored.iter().map(stored_id).collect();
        self.me(who, FightEvent::Shelf { rows, stored });
        Ok(())
    }

    fn rows(&self, who: AccountId, wares: &[Ware]) -> Vec<ShelfRow> {
        let row = |id: String, name: &str, kind: &str, price: i64, line: String| ShelfRow { id, name: name.into(), kind: kind.into(), price, line };
        let mine = &self.fighters[&who].kit.guns;
        let mut out = Vec::new();
        for w in wares {
            match w {
                Ware::Guns => out.extend(self.cat.guns.iter().filter(|g| g.ammo.energy() != Energy::CuttingHeat).map(|g| {
                    row(g.id.clone(), &g.name, "gun", g.price, format!("{} · {} rounds · {:.1} kg", g.maker.name(), g.capacity, g.weight_g / 1000.0))
                })),
                Ware::Parts => out.extend(self.cat.parts.iter().map(|p| row(p.id.clone(), &p.name, "part", p.price, p.line.clone()))),
                Ware::Blades => out.extend(self.cat.blades.iter().map(|b| row(b.id.clone(), &b.name, "blade", b.price, b.maker.name().into()))),
                Ware::Thrown => out.extend(self.cat.thrown.iter().map(|t| row(t.id.clone(), &t.name, "thrown", t.price, t.maker.name().into()))),
                Ware::Care => out.push(row("dressing".into(), "Dressing", "care", self.data.dressing_price, "Closes one wound".into())),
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
                            let id = piece_id(&Piece::new(set.maker, set.weight, p.slot));
                            out.push(row(id, &p.name, "armour", p.price, format!("{} {} · {:.1} kg", set.maker.name(), set.name, p.weight_g / 1000.0)));
                        }
                    }
                    for l in &self.cat.armour.layers {
                        let id = |slot| piece_id(&Piece::new(l.maker, tl_gear::armour::Weight::Light, slot));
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
        // The price is always the server's, and so is the list.
        let row = self.rows(who, self.sells(i, point)?).into_iter().find(|r| r.id == id).ok_or(Refusal::Invalid)?;
        let count = if matches!(row.kind.as_str(), "ammo" | "thrown" | "care") { count } else { 1 };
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
                let piece = piece_from(id).ok_or(Refusal::Invalid)?;
                if kit.worn.get(piece.slot).is_some() || kit.worn.put_on(&self.cat.armour, piece.clone()).is_err() {
                    put_by(&mut kit, Stored::Piece(piece))?;
                }
            }
            "blade" => {
                if kit.blade.as_deref() == Some(id) {
                    return Err(Refusal::Busy);
                }
                kit.blade = Some(id.into());
            }
            "thrown" => {
                let n = kit.thrown.entry(id.into()).or_default();
                *n += count;
                if *n > MOST_THROWN {
                    return Err(Refusal::NoSpace);
                }
            }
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
                        let list = if kit.pouch.belt.len() < 6 { &mut kit.pouch.belt } else { &mut kit.pouch.pack };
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
        let price = row.price * i64::from(count);
        if h.books.credits(who) < price {
            return Err(Refusal::NotEnoughMoney);
        }
        let till = Holder::wallet(npc_account("corrin.outfitter"));
        self.change(h, who, tx, kit, Entry::credits(Holder::wallet(who), till, price).to_vec(), Vec::new())?;
        self.browse(h, who, target, point)
    }

    /// At any shelf of theirs.
    fn at_a_shelf(&self, h: &Here, who: AccountId) -> Result<(), Refusal> {
        let near = self.data.shelves.iter().any(|s| scene().iter().zip(h.buildings).any(|(b, id)| b.name == s.place && self.at_point(h, who, *id, &s.point).is_ok()));
        if near { Ok(()) } else { Err(Refusal::TooFar) }
    }

    pub(super) fn take(&mut self, h: &mut Here, who: AccountId, i: usize) -> Result<(), Refusal> {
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
                let old = kit.worn.put_on(&self.cat.armour, p).map_err(|_| Refusal::NotAllowed)?;
                kit.stored.extend(old.map(Stored::Piece));
            }
            Stored::Part(_) => return Err(Refusal::Invalid),
        }
        self.change(h, who, TxId(rand::random()), kit, Vec::new(), Vec::new())
    }

    pub(super) fn store(&mut self, h: &mut Here, who: AccountId, i: usize) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        if i >= kit.guns.len() {
            return Err(Refusal::Gone);
        }
        let g = kit.guns.remove(i);
        put_by(&mut kit, Stored::Gun(g))?;
        self.fighters.get_mut(&who).expect("at a shelf").draw(&self.cat, None);
        self.change(h, who, TxId(rand::random()), kit, Vec::new(), Vec::new())
    }

    /// Fits a stored part. The one it replaces is stored.
    pub(super) fn fit_part(&mut self, h: &mut Here, who: AccountId, i: usize, part: &str) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        let mut kit = self.fighters[&who].kit.clone();
        let slot = self.cat.part(part).ok_or(Refusal::Invalid)?.slot;
        let have = kit.stored.iter().position(|s| *s == Stored::Part(part.into())).ok_or(Refusal::Gone)?;
        kit.stored.remove(have);
        let g = kit.guns.get_mut(i).ok_or(Refusal::Gone)?;
        let old = g.parts.iter().position(|p| self.cat.part(p).is_some_and(|p| p.slot == slot)).map(|at| g.parts.remove(at));
        g.parts.push(part.into());
        let spec = self.cat.gun(&g.spec).ok_or(Refusal::Invalid)?;
        fit(&self.cat, spec, &g.parts, g.seed).map_err(|_| Refusal::NotAllowed)?;
        kit.stored.extend(old.map(Stored::Part));
        self.fighters.get_mut(&who).expect("at a shelf").draw(&self.cat, None);
        self.change(h, who, TxId(rand::random()), kit, Vec::new(), Vec::new())
    }
}

fn put_by(kit: &mut Kit, what: Stored) -> Result<(), Refusal> {
    if kit.stored.len() >= MOST_STORED {
        return Err(Refusal::NoSpace);
    }
    kit.stored.push(what);
    Ok(())
}

fn stored_id(s: &Stored) -> String {
    match s {
        Stored::Gun(g) => g.spec.clone(),
        Stored::Piece(p) => piece_id(p),
        Stored::Part(p) => p.clone(),
    }
}

//! Changing at a suit locker or a workbench. The screens preview with exactly the functions the
//! server uses to make the change, so what is shown is what you get.

use crate::{
    armour::{ArmourData, Piece, PieceSlot, Totals, WearError, Weight, Worn},
    catalogue::{Catalogue, GunSpec, Slot},
    gun::Gun,
    stats::{can_fit, compare, fit, Bar, FitError, Stats},
};

/// Puts a piece on and returns everything that came off for it: the piece it replaces, and a pack
/// the new chest plate cannot hold. A powered suit is charged at the locker.
pub fn change_into(worn: &mut Worn, data: &ArmourData, piece: Piece) -> Result<Vec<Piece>, WearError> {
    let mut next = worn.clone();
    let mut off = Vec::new();
    if piece.slot == PieceSlot::Chest && next.get(PieceSlot::Pack).is_some_and(|p| p.weight > piece.weight) {
        off.extend(next.take_off(PieceSlot::Pack)?);
    }
    off.extend(next.put_on(data, piece)?);
    if next.powered() {
        next.cell = data.powered.cell;
    }
    *worn = next;
    Ok(off)
}

/// Takes a piece off, with whatever hangs from it: a heavier pack from a chest plate, everything
/// from a pressure suit. Returns them, or nothing when the slot was bare.
pub fn change_out_of(worn: &mut Worn, slot: PieceSlot) -> Vec<Piece> {
    let hangs = |p: &Piece| match slot {
        PieceSlot::Pressure => p.slot > PieceSlot::Pressure,
        PieceSlot::Chest => p.slot == PieceSlot::Pack && p.weight > Weight::Light,
        _ => false,
    };
    if worn.get(slot).is_none() {
        return Vec::new();
    }
    let (off, keep) = std::mem::take(&mut worn.pieces).into_iter().partition(|p| p.slot == slot || hangs(p));
    worn.pieces = keep;
    off
}

/// The lines on the right of the suit locker, for changing from one outfit to another.
pub fn compare_suits(before: &Totals, after: &Totals) -> [Bar; 9] {
    let bar = |name, of: fn(&Totals) -> f64, high_is_good: bool| Bar::new(name, of(before), of(after), high_is_good);
    [
        bar("Weight", |t| t.weight_kg, false),
        bar("Stops bullets", |t| t.gun, true),
        bar("Stops rock", |t| t.rock, true),
        bar("Hottest", |t| t.hottest, true),
        bar("Coldest", |t| t.coldest, false),
        bar("Running speed", |t| 1.0 - t.slower, true),
        bar("Turning in flight", |t| t.turn, true),
        bar("Climbing", |t| t.climb, true),
        bar("Pack room", |t| f64::from(t.litres), true),
    ]
}

/// The part fitted in a slot, if any.
pub fn part_in<'a>(cat: &Catalogue, parts: &'a [String], slot: Slot) -> Option<&'a String> {
    parts.iter().find(|p| cat.part(p).is_some_and(|p| p.slot == slot))
}

/// The parts a gun has after fitting one, and the part that came off for it.
pub fn with_part(cat: &Catalogue, gun: &GunSpec, parts: &[String], part: &str) -> Result<(Vec<String>, Option<String>), FitError> {
    let spec = cat.part(part).ok_or(FitError::UnknownPart)?;
    can_fit(gun, spec)?;
    let old = part_in(cat, parts, spec.slot).cloned();
    let mut next: Vec<_> = parts.iter().filter(|p| Some(*p) != old.as_ref()).cloned().collect();
    next.push(part.into());
    fit(cat, gun, &next, 0)?;
    Ok((next, old))
}

impl Gun {
    /// Fits a part and returns the one it replaces.
    pub fn fit_part(&mut self, cat: &Catalogue, part: &str) -> Result<Option<String>, FitError> {
        let spec = cat.gun(&self.spec).ok_or(FitError::UnknownPart)?;
        let (parts, old) = with_part(cat, spec, &self.parts, part)?;
        self.parts = parts;
        Ok(old)
    }

    pub fn remove_part(&mut self, cat: &Catalogue, slot: Slot) -> Option<String> {
        let part = part_in(cat, &self.parts, slot)?.clone();
        self.parts.retain(|p| *p != part);
        Some(part)
    }

    pub fn stats(&self, cat: &Catalogue) -> Result<Stats, FitError> {
        let stats = fit(cat, cat.gun(&self.spec).ok_or(FitError::UnknownPart)?, &self.parts, self.seed)?;
        Ok(self.made.as_ref().map_or(stats, |m| crate::made::gun(stats, m.quality)))
    }

    /// The seven bars for fitting a part, without fitting it.
    pub fn preview_part(&self, cat: &Catalogue, part: &str) -> Result<[Bar; 7], FitError> {
        let mut next = self.clone();
        next.fit_part(cat, part)?;
        Ok(compare(&self.stats(cat)?, &next.stats(cat)?))
    }
}

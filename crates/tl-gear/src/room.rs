//! How much space things take in a backpack, a pocket or a locker, in litres. The client shows these same
//! numbers, so a thing that seems to fit does.

use crate::{
    armour::{ArmourData, Piece, PieceSlot, Weight, Worn},
    catalogue::{Ammo, GunSpec, Kind, PartSpec},
};

/// What fits in pockets, with no pack on.
pub const POCKETS: f64 = 4.0;
/// Magazines that hang from a pressure suit's own straps, and from a belt with no suit at all.
pub const STRAPS: usize = 4;
pub const PART: f64 = 0.3;
pub const BLADE: f64 = 0.6;
pub const DRESSING: f64 = 0.1;
pub const SUPPLIES: f64 = 2.5;
pub const PART_G: f64 = 150.0;
pub const BLADE_G: f64 = 300.0;
pub const DRESSING_G: f64 = 60.0;
pub const SUPPLIES_G: f64 = 1500.0;
/// An empty magazine, grams.
pub const MAGAZINE_G: f64 = 110.0;

/// What a part weighs off a gun. In the catalogue a short barrel weighs less than nothing, because it takes the
/// place of a longer one.
pub fn part_g(p: &PartSpec) -> f64 {
    p.weight_g.max(PART_G)
}

pub fn gun(spec: &GunSpec) -> f64 {
    match spec.kind {
        Kind::Pistol | Kind::Blade | Kind::Thrown => 1.5,
        Kind::ShortGun => 6.0,
        Kind::Shotgun => 11.0,
        Kind::Rifle => 12.0,
        Kind::LongGun => 18.0,
        Kind::Launcher => 20.0,
        Kind::SupportGun => 22.0,
    }
}

/// Armour folds and nests a little, but plates are plates.
pub fn piece(p: &Piece) -> f64 {
    let of = match p.slot {
        PieceSlot::Skin => return 3.0,
        PieceSlot::Pressure => return 10.0,
        PieceSlot::Helmet => 9.0,
        PieceSlot::Chest => 12.0,
        PieceSlot::Arms | PieceSlot::Boots => 6.0,
        PieceSlot::Legs => 9.0,
        // Flat, because what it held came out.
        PieceSlot::Pack => 5.0,
    };
    of * match p.weight {
        Weight::Light => 0.8,
        Weight::Medium => 1.0,
        Weight::Heavy => 1.3,
        Weight::Powered => 1.6,
    }
}

/// One loose round. Charge weighs nothing but its cell takes space.
pub fn round(ammo: Ammo) -> f64 {
    ammo.round_g().max(4.0) * 0.0005
}

pub fn magazine(ammo: Ammo, capacity: u32) -> f64 {
    0.1 + f64::from(capacity) * round(ammo)
}

/// A thrown thing of this weight.
pub fn thrown(weight_g: f64) -> f64 {
    weight_g * 0.0011
}

/// What the pack on someone's back holds, or their pockets.
pub fn held_by(data: &ArmourData, worn: &Worn) -> f64 {
    POCKETS + worn.get(PieceSlot::Pack).map_or(0.0, |p| f64::from(data.class(p.weight).litres))
}

/// Places for magazines that are quick to reach.
pub fn loops(data: &ArmourData, worn: &Worn) -> usize {
    worn.get(PieceSlot::Chest).map_or(STRAPS, |c| data.class(c.weight).loops as usize)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::catalogue::Catalogue;

    #[test]
    fn the_smallest_pack_holds_a_rifle_and_no_gun_fits_in_a_pocket_but_a_pistol() {
        let cat = Catalogue::builtin();
        let light = f64::from(cat.armour.class(Weight::Light).litres);
        for g in &cat.guns {
            assert_eq!(gun(g) <= POCKETS, g.kind == Kind::Pistol || matches!(g.kind, Kind::Blade | Kind::Thrown), "{}", g.id);
        }
        assert!(cat.guns.iter().filter(|g| g.kind == Kind::Rifle).all(|g| gun(g) < light));
        // Nobody carries a second whole suit of plates in a small pack.
        let suit: f64 = PieceSlot::ALL.iter().map(|s| piece(&Piece::new(crate::catalogue::Maker::Dray, Weight::Heavy, *s))).sum();
        assert!(suit > light * 2.0, "{suit}");
    }
}

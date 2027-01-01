//! Counts what players own, wherever it is, so that tests can see nothing get lost or doubled.

use super::*;
use fighter::Stored;

type Tally = BTreeMap<String, i64>;

fn pouch(out: &mut Tally, p: &tl_gear::gun::Pouch, thrown: &BTreeMap<String, u32>, dressings: u32) {
    let mags = p.belt.iter().chain(&p.pack);
    let rounds: u32 = mags.map(|m| m.count).chain(p.loose.values().copied()).sum();
    *out.entry("rounds".into()).or_default() += i64::from(rounds);
    for (k, n) in thrown {
        *out.entry(format!("thrown {k}")).or_default() += i64::from(*n);
    }
    *out.entry("dressings".into()).or_default() += i64::from(dressings);
}

fn gun(out: &mut Tally, g: &gun::Gun) {
    *out.entry(format!("gun {}", g.spec)).or_default() += 1;
    *out.entry("rounds".into()).or_default() += i64::from(g.loaded());
    for p in &g.parts {
        *out.entry(format!("part {p}")).or_default() += 1;
    }
}

fn kit(out: &mut Tally, k: &Kit) {
    pouch(out, &k.pouch, &k.thrown, k.dressings);
    k.guns.iter().for_each(|g| gun(out, g));
    k.worn.pieces.iter().for_each(|p| *out.entry(format!("piece {}", p.id())).or_default() += 1);
    k.blade.iter().for_each(|b| *out.entry(format!("blade {b}")).or_default() += 1);
    *out.entry("supplies".into()).or_default() += i64::from(k.supplies);
    pack(out, &k.kept);
    gear(out, k.stored.iter().chain(&k.bag));
}

fn pack(out: &mut Tally, p: &Pack) {
    pouch(out, &p.pouch, &p.thrown, p.dressings);
    *out.entry("supplies".into()).or_default() += i64::from(p.supplies);
    gear(out, p.gear.iter());
}

fn gear<'a>(out: &mut Tally, all: impl Iterator<Item = &'a Stored>) {
    for s in all {
        match s {
            Stored::Gun(g) => gun(out, g),
            Stored::Piece(p) => *out.entry(format!("piece {}", p.id())).or_default() += 1,
            Stored::Blade(b) => *out.entry(format!("blade {b}")).or_default() += 1,
            Stored::Part(p) => *out.entry(format!("part {p}")).or_default() += 1,
        }
    }
}

impl Fight {
    /// Everything that belongs to players: on them, in their lockers, in packs on the ground, and
    /// saved for those who are away.
    pub fn tally(&self, h: &mut Here) -> Tally {
        let mut out = Tally::new();
        self.fighters.values().filter(|f| !f.is_npc()).for_each(|f| kit(&mut out, f.own_kit()));
        for r in self.remains.iter().filter(|r| !r.npc) {
            pack(&mut out, &r.pack);
        }
        for (k, row) in h.books.rows(KIND_FIGHTER).expect("the store works") {
            if !self.fighters.keys().any(|w| key(*w) == k) {
                let s: SavedFighter = serde_json::from_slice(&row).expect("a saved fighter");
                kit(&mut out, &s.kit);
            }
        }
        out.retain(|_, n| *n != 0);
        out
    }
}

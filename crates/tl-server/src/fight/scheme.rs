//! Crew paint. Whoever leads a party, or may paint for a company, saves two colours, trim and wear for it,
//! and everyone in it wears them, each keeping their own number. It is a coat over their own paint, which
//! stays as it was: anyone may take it off, and it goes when they leave.

use super::*;
use tl_core::fight::{CrewCard, Paint};

pub(super) const KIND_SCHEME: &str = "paint_scheme";

/// What someone belongs to, as the game tells it, and whether they may paint it. A party goes before a
/// company: it is who they are out with.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Belongs {
    pub party: Option<(u64, bool)>,
    pub company: Option<(u64, bool)>,
}

impl Belongs {
    fn key(company: bool, id: u64) -> String {
        format!("{}.{id}", if company { "company" } else { "party" })
    }
}

impl Fight {
    /// Says who someone is with. Their colours follow.
    pub fn belongs(&mut self, who: AccountId, now: Belongs) {
        let Some(f) = self.fighters.get_mut(&who) else { return };
        let of = |company: bool, x: Option<(u64, bool)>| x.and_then(|(id, _)| Some((company, *self.schemes.get(&Belongs::key(company, id))?)));
        let scheme = of(false, now.party).or_else(|| of(true, now.company));
        let leads = now.party.is_some_and(|p| p.1);
        let may = now.company.is_some_and(|c| c.1);
        let card = (scheme.is_some() || leads || may).then(|| CrewCard {
            scheme: scheme.map(|s| s.1),
            company: scheme.is_some_and(|s| s.0),
            on: !f.own_paint,
            party_has: now.party.is_some_and(|(id, _)| self.schemes.contains_key(&Belongs::key(false, id))),
            company_has: now.company.is_some_and(|(id, _)| self.schemes.contains_key(&Belongs::key(true, id))),
            leads,
            may,
        });
        f.belongs = now;
        if f.crew != card {
            (f.crew, f.untold) = (card, true);
        }
    }

    /// Saves the colours and wear of a party's or a company's scheme, or with `None` drops it.
    pub fn save_scheme(&mut self, h: &mut Here, who: AccountId, tx: TxId, company: bool, paint: Option<Paint>) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        if paint.is_some_and(|p| p.wear > Paint::MOST_WEAR) {
            return Err(Refusal::Invalid);
        }
        let mine = self.fighters.get(&who).ok_or(Refusal::Gone)?.belongs;
        let (id, may) = if company { mine.company } else { mine.party }.ok_or(Refusal::Gone)?;
        if !may {
            return Err(Refusal::NotAllowed);
        }
        if h.books.did(tx) {
            return Ok(());
        }
        let key = Belongs::key(company, id);
        // Nobody's number is the crew's.
        let paint = paint.map(|p| Paint { number: None, ..p });
        let record = match &paint {
            Some(p) => RecordChange::put(KIND_SCHEME, key.clone(), serde_json::to_vec(p).expect("plain numbers")),
            None => RecordChange::delete(KIND_SCHEME, key.clone()),
        };
        h.books.commit(Batch { tx, entries: Vec::new(), records: vec![record] }).map_err(|e| {
            log("saving a crew's paint", e);
            Refusal::Busy
        })?;
        match paint {
            Some(p) => self.schemes.insert(key, p),
            None => self.schemes.remove(&key),
        };
        let all: Vec<_> = self.fighters.iter().map(|(a, f)| (*a, f.belongs)).collect();
        all.into_iter().for_each(|(a, b)| self.belongs(a, b));
        Ok(())
    }

    /// Puts on the crew's colours, or goes back to their own.
    pub fn wear_scheme(&mut self, h: &mut Here, who: AccountId, tx: TxId, on: bool) -> Result<(), Refusal> {
        let f = self.fighters.get_mut(&who).ok_or(Refusal::Gone)?;
        let was = std::mem::replace(&mut f.own_paint, !on);
        let record = fighter_record(who, f);
        if let Err(e) = h.books.commit(Batch { tx, entries: Vec::new(), records: vec![record] }) {
            log("saving", e);
            f.own_paint = was;
            return Err(Refusal::Busy);
        }
        if let Some(c) = &mut f.crew {
            c.on = on;
        }
        f.untold = true;
        Ok(())
    }
}

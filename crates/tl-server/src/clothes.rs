//! Everyday clothes. Two outfitters sell them, whatever previews are on, and they can be changed anywhere.

use super::*;
use serde::Deserialize;
use std::{collections::BTreeSet, sync::LazyLock};
use tl_core::clothes::{Catalogue, ClothesRow, Outfit, Shop};
use tl_ledger::{npc_account, Entry, Holder};

/// `data/clothes/clothes.ron`, built into the program.
pub fn catalogue() -> &'static Catalogue {
    static ALL: LazyLock<Catalogue> = LazyLock::new(|| {
        let all: Catalogue = ron::from_str(include_str!("../../../data/clothes/clothes.ron")).expect("data/clothes/clothes.ron");
        all.check().expect("data/clothes/clothes.ron");
        all
    });
    &ALL
}

/// What one player has of them.
#[derive(Default)]
pub(super) struct Wardrobe {
    pub(super) bought: BTreeSet<String>,
    /// None until they have chosen one.
    pub(super) outfit: Option<Outfit>,
    /// Paid for with this, in a save that may or may not have worked.
    unsure: Option<(TxId, Unsure)>,
}

#[derive(Clone)]
enum Unsure {
    Piece(String),
    Look(Look),
}

impl Wardrobe {
    pub(super) fn is_sure(&self) -> bool {
        self.unsure.is_none()
    }
    pub(super) fn wait_for(&mut self, tx: TxId, look: Look) {
        self.unsure = Some((tx, Unsure::Look(look)));
    }
    fn owns(&self, id: &str) -> bool {
        catalogue().is_free(id) || self.bought.contains(id)
    }
}

/// The part of a saved person that is about clothes. Read by itself, so that nothing else in the record can
/// cost anyone what they paid for.
#[derive(Default, Deserialize)]
struct Saved {
    #[serde(default)]
    clothes: BTreeSet<String>,
    #[serde(default)]
    outfit: Option<serde_json::Value>,
}

impl<S: Storage> Game<S> {
    pub(super) fn clothes_ask(&mut self, who: AccountId, tx: TxId, ask: ClothesAction) -> Result<(), Refusal> {
        match ask {
            ClothesAction::Browse { target, point } => {
                self.desk_call(who)?;
                let shop = self.at_clothes_counter(who, target, &point)?;
                self.settle_clothes(who)?;
                self.send_wardrobe(who, Some(shop));
                Ok(())
            }
            ClothesAction::Buy { target, point, id } => {
                self.desk_call(who)?;
                let shop = self.at_clothes_counter(who, target, &point)?;
                self.buy_clothes(who, tx, shop, &id)?;
                self.send_wardrobe(who, Some(shop));
                Ok(())
            }
            ClothesAction::Wear { outfit } => self.wear_clothes(who, tx, outfit),
        }
    }

    /// The shop whose counter this is, if they stand at it.
    fn at_clothes_counter(&self, who: AccountId, target: EntityId, name: &str) -> Result<&'static Shop, Refusal> {
        let built = self.buildings.iter().position(|b| *b == target).and_then(|i| scene().get(i)).ok_or(Refusal::Invalid)?;
        let shop = catalogue().shops.iter().find(|s| s.place == built.name && s.point == name).ok_or(Refusal::Invalid)?;
        self.at_counter(who, target, name).map(|_| shop)
    }

    /// The building with this counter, if they stand at it.
    pub(super) fn at_counter(&self, who: AccountId, target: EntityId, name: &str) -> Result<&'static Built, Refusal> {
        let built = self.buildings.iter().position(|b| *b == target).and_then(|i| scene().get(i)).ok_or(Refusal::Invalid)?;
        let point = built.place.point(name).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let near = self.inside(built, &me.pose()).is_some_and(|here| here.distance(point.at) <= point.radius + SLACK);
        if near { Ok(built) } else { Err(Refusal::TooFar) }
    }

    /// The price and the new wardrobe are in one save, so neither can be had without the other.
    fn buy_clothes(&mut self, who: AccountId, tx: TxId, shop: &'static Shop, id: &str) -> Result<(), Refusal> {
        self.settle_clothes(who)?;
        // Asked again after a lost reply.
        if self.jobs.ledger_mut().applied(tx).map_err(|e| refusal("clothes", e.into()))?.is_some() {
            return Ok(());
        }
        // The price is always the server's, and so is the list.
        let item = catalogue().sold_at(shop).find(|i| i.id == id).ok_or(Refusal::Invalid)?;
        let mine = &mut self.people.get_mut(&who).ok_or(Refusal::Gone)?.clothes;
        if mine.owns(id) {
            return Err(Refusal::NotAllowed);
        }
        if self.jobs.ledger().credits(who) < item.price {
            return Err(Refusal::NotEnoughMoney);
        }
        mine.bought.insert(id.into());
        let record = self.person_record(who).ok_or(Refusal::Gone)?;
        let till = Holder::wallet(npc_account(&format!("clothes.{}", shop.place)));
        let entries = Entry::credits(Holder::wallet(who), till, item.price).to_vec();
        if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx, entries, records: vec![record] }) {
            log("selling clothes", e);
            // It may have been saved all the same, which only the books can say.
            let mine = &mut self.people.get_mut(&who).ok_or(Refusal::Gone)?.clothes;
            mine.bought.remove(id);
            mine.unsure = Some((tx, Unsure::Piece(id.into())));
            self.settle_clothes(who)?;
            if !self.people[&who].clothes.owns(id) {
                return Err(Refusal::Busy);
            }
        }
        let balance = self.jobs.ledger().credits(who);
        self.send(who, ToClient::Event(GameEvent::Paid { amount: -item.price, balance }));
        Ok(())
    }

    /// Finds out whether a purchase went through that the last save left unclear. `Busy` while the books cannot say.
    pub(super) fn settle_clothes(&mut self, who: AccountId) -> Result<(), Refusal> {
        let Some((tx, what)) = self.people.get(&who).and_then(|p| p.clothes.unsure.clone()) else { return Ok(()) };
        let books = self.jobs.ledger_mut();
        let read = if books.needs_reload() { books.reload() } else { Ok(()) };
        let paid = read.and_then(|()| books.applied(tx)).map_err(|e| {
            log("whether clothes or a look were paid for", e);
            Refusal::Busy
        })?;
        let mine = &mut self.people.get_mut(&who).ok_or(Refusal::Gone)?.clothes;
        mine.unsure = None;
        if paid.is_none() {
            return Ok(());
        }
        match what {
            Unsure::Piece(id) => {
                mine.bought.insert(id);
                self.send_wardrobe(who, None);
            }
            Unsure::Look(look) => {
                let person = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
                person.look = Some(look);
                let id = person.id;
                self.send_seen(id, GameEvent::Look { who: id, look });
            }
        }
        Ok(())
    }

    pub(super) fn settle_all_clothes(&mut self) {
        let unsure: Vec<_> = self.people.iter().filter(|(_, p)| !p.clothes.is_sure()).map(|(a, _)| *a).collect();
        for who in unsure {
            let _ = self.settle_clothes(who);
        }
    }

    /// Kept at once, and told to everyone who can see them.
    fn wear_clothes(&mut self, who: AccountId, tx: TxId, outfit: Outfit) -> Result<(), Refusal> {
        self.job_call(who)?;
        self.settle_clothes(who)?;
        let person = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        let outfit = outfit.cleaned(catalogue(), |id| person.clothes.owns(id));
        let was = person.clothes.outfit.replace(outfit.clone());
        let id = person.id;
        let record = self.person_record(who).ok_or(Refusal::Gone)?;
        if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx, entries: Vec::new(), records: vec![record] }) {
            self.people.get_mut(&who).ok_or(Refusal::Gone)?.clothes.outfit = was;
            log("saving an outfit", e);
            return Err(Refusal::Busy);
        }
        self.send_seen(id, GameEvent::Clothes { who: id, outfit });
        Ok(())
    }

    /// What they own, free things too, and what this shop sells if they are at one.
    pub(super) fn send_wardrobe(&mut self, who: AccountId, shop: Option<&'static Shop>) {
        let Some(p) = self.people.get(&who) else { return };
        let owned = catalogue().items.iter().filter(|i| p.clothes.owns(&i.id)).map(|i| i.id.clone()).collect();
        let row = |i: &tl_core::clothes::Item| ClothesRow { id: i.id.clone(), kind: i.kind, name: i.name.clone(), line: i.line.clone(), price: i.price };
        let rows = shop.iter().flat_map(|s| catalogue().sold_at(s)).map(row).collect();
        self.send(who, ToClient::Event(GameEvent::Wardrobe { owned, rows }));
    }

    /// Nobody comes in with an empty wardrobe because it could not be read: the next save would make that true.
    pub(super) fn saved_clothes(&mut self, who: AccountId) -> Result<Wardrobe, Refusal> {
        let rows = self.jobs.ledger_mut().records(KIND_PERSON).map_err(|e| refusal("reading clothes", e.into()))?;
        let Some((_, row)) = rows.into_iter().find(|(k, _)| *k == person_key(who)) else { return Ok(Wardrobe::default()) };
        let saved: Saved = serde_json::from_slice(&row).map_err(|e| log("saved clothes unreadable", e)).unwrap_or_default();
        let mut mine = Wardrobe { bought: saved.clothes, ..Wardrobe::default() };
        let outfit = saved.outfit.and_then(|o| serde_json::from_value::<Outfit>(o).map_err(|e| log("saved outfit unreadable", e)).ok());
        mine.outfit = outfit.map(|o| o.cleaned(catalogue(), |id| mine.owns(id)));
        Ok(mine)
    }
}

//! Freight between the two depots: the Harrow depot and the freight floor in Corrin's hall. Put your crates on
//! the floor of one, ask at its desk, and a tug takes them to the floor of the other. They stand where you put them
//! until she leaves, and change their place in one save together with what it costs, so nothing is ever in between.
//!
//! What is booked is not saved. After a restart the crates stand where they stood, and nothing was paid.

use super::*;
use tl_core::story::{LocalNews, Said};

struct Depot {
    place: &'static str,
    desk: &'static str,
    /// Key into `data/jobs/sites.ron`.
    site: &'static str,
    /// As in "the freight floor at Corrin".
    floor: &'static str,
}
/// The client offers the same: `FREIGHT` in client/boot/hands.gd.
const DEPOTS: [Depot; 2] = [
    Depot { place: "harrow_depot", desk: "term_manifest", site: "harrow_depot.dock", floor: "the loading docks of the Harrow depot" },
    Depot { place: "corrin_hall", desk: "term_port_freight", site: "corrin_hall.freight", floor: "the freight floor in Corrin's hall" },
];
/// Ticks until the tug leaves.
const LEAVES: u64 = 120 * SECOND;
/// So many of one person's crates on a floor, and of everybody's.
const MOST: usize = 6;
const FULL: usize = 18;
/// For each crate, credits and hundredths of its worth.
const FEE: (i64, i64) = (25, 10);

struct Booked {
    who: AccountId,
    item: ItemId,
    from: usize,
    leaves: Tick,
}

#[derive(Default)]
pub(super) struct Depots(Vec<Booked>);

fn at(place: &str, point: &str) -> Option<usize> {
    DEPOTS.iter().position(|d| d.place == place && d.desk == point)
}

impl<S: Storage> Game<S> {
    pub(super) fn is_freight_desk(&self, target: EntityId, point: &str) -> bool {
        // Both ends have to be there.
        tl_world::outposts_open() && self.building(target).and_then(|i| scene().get(i)).is_some_and(|b| at(b.name, point).is_some())
    }

    fn freight_says(&mut self, who: AccountId, text: String) {
        let line = Said { id: "freight".into(), who: "resident".into(), text };
        self.send(who, ToClient::Event(GameEvent::Local(LocalNews::Says { name: "Freight desk".into(), line })));
    }

    /// Crates on this floor that no job waits for: whose they are, and which.
    fn on_floor(&self, depot: usize) -> Vec<(AccountId, ItemId)> {
        let content = self.jobs.content();
        let free = |item: ItemId| matches!(self.jobs.item(item).map(|i| &i.kind), Some(ItemKind::Crate { job: None, .. }));
        let all = self.work.waiting_at(content, DEPOTS[depot].site).into_iter().filter(|i| free(*i));
        all.filter_map(|i| Some((self.jobs.ledger().holder(i)?.owner, i))).collect()
    }

    fn freight_fee(&self, item: ItemId) -> i64 {
        FEE.0 + self.jobs.worth(item) * FEE.1 / 100
    }

    pub(super) fn book_freight(&mut self, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        let built = self.building(target).and_then(|i| scene().get(i)).ok_or(Refusal::Invalid)?;
        let from = at(built.name, point).ok_or(Refusal::Invalid)?;
        let p = built.place.point(point).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        let here = self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?;
        if here.distance(p.at) > p.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        let to = 1 - from;
        let mine: Vec<ItemId> = self.on_floor(from).into_iter().filter(|c| c.0 == who).map(|c| c.1).collect();
        let booked = |item: &ItemId| self.depots.0.iter().any(|b| b.item == *item);
        let new: Vec<ItemId> = mine.iter().copied().filter(|i| !booked(i)).take(MOST).collect();
        let text = if mine.is_empty() {
            format!("Put your crates on {}, then ask here. A tug takes them to {} for {} credits each and a tenth of their worth.", DEPOTS[from].floor, DEPOTS[to].floor, FEE.0)
        } else if new.is_empty() {
            let left = self.depots.0.iter().filter(|b| b.who == who && b.from == from).map(|b| b.leaves.0.saturating_sub(self.tick.0)).max().unwrap_or(0);
            format!("Your crates are booked. The tug leaves in {} seconds. Take one off the floor and it stays here.", left.div_ceil(SECOND))
        } else {
            let fee: i64 = new.iter().map(|i| self.freight_fee(*i)).sum();
            if self.jobs.ledger().credits(who) < fee {
                return Err(Refusal::NotEnoughMoney);
            }
            let leaves = Tick(self.tick.0 + LEAVES);
            self.depots.0.extend(new.iter().map(|item| Booked { who, item: *item, from, leaves }));
            format!("{} to go to {}. The tug leaves in {} minutes, and you pay {fee} credits when she does.", if new.len() == 1 { "One crate".into() } else { format!("{} crates", new.len()) }, DEPOTS[to].floor, LEAVES / SECOND / 60)
        };
        self.freight_says(who, text);
        Ok(())
    }

    /// Every tick: tugs that leave take what is still on the floor.
    pub(super) fn step_depots(&mut self) {
        let tick = self.tick;
        if self.depots.0.iter().all(|b| b.leaves > tick) {
            return;
        }
        let (go, stay) = std::mem::take(&mut self.depots.0).into_iter().partition(|b| b.leaves <= tick);
        self.depots.0 = stay;
        let mut told: BTreeMap<(AccountId, usize), (usize, &str)> = BTreeMap::new();
        for b in go {
            let (to, there) = (1 - b.from, self.on_floor(1 - b.from));
            let sent = told.entry((b.who, to)).or_default();
            // Taken away again, sold, or somebody else's by now.
            if !self.on_floor(b.from).contains(&(b.who, b.item)) {
                continue;
            }
            if there.len() >= FULL || there.iter().filter(|c| c.0 == b.who).count() >= MOST {
                sent.1 = " There was no more room, so the rest stayed.";
                continue;
            }
            let ctx = Ctx::new(TxId(rand::random()), self.now);
            match self.jobs.freight(ctx, b.who, b.item, DEPOTS[to].site, self.freight_fee(b.item)) {
                Ok(_) => sent.0 += 1,
                Err(JobError::Refused(Refusal::NotEnoughMoney)) => sent.1 = " You could not pay for the rest, so it stayed.",
                Err(e) => log("freight", e),
            }
            // So that the next one sees that this floor is taken.
            self.pass_on_notices();
        }
        for ((who, to), (n, more)) in told {
            let what = match n {
                0 => "None of your crates went.".into(),
                1 => format!("One crate stands on {}.", DEPOTS[to].floor),
                n => format!("{n} crates stand on {}.", DEPOTS[to].floor),
            };
            self.freight_says(who, what + more);
        }
    }
}

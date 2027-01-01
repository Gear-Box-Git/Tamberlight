use crate::{Applied, Asset, Batch, DayTotal, Entry, Holder, Outcome, Place, Storage, StorageError, TxRecord, AWAY, MINT, SCRAP};
use std::{
    collections::{BTreeMap, BTreeSet, HashMap, HashSet},
    fmt,
};
use tl_core::{AccountId, ItemId, TxId};

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum LedgerError {
    /// The entries for this asset do not sum to zero.
    Unbalanced(Asset),
    /// This holder does not have that much, or does not have that item there.
    NotHeld { holder: Holder, asset: Asset },
    /// This item exists already, or existed once and was destroyed.
    ItemUsed(ItemId),
    /// A sum does not fit in 64 bits.
    TooLarge,
    /// A parcel for another server with no property in it.
    NothingSent,
    /// This id was used before for a different change.
    TxReused(TxId),
    /// Credits only sit in wallets and escrow, and things never do (except at [`MINT`] and [`SCRAP`]).
    WrongPlace { holder: Holder, asset: Asset },
    Storage(StorageError),
    /// An earlier storage failure left it unclear what was saved. Call [`Ledger::reload`].
    NeedsReload,
}

impl fmt::Display for LedgerError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unbalanced(a) => write!(f, "entries for {a:?} do not sum to zero"),
            Self::NotHeld { holder, asset } => write!(f, "{holder:?} does not hold enough {asset:?}"),
            Self::ItemUsed(i) => write!(f, "item {:032x} already exists or was destroyed", i.0),
            Self::TooLarge => write!(f, "amount too large"),
            Self::NothingSent => write!(f, "nothing to send"),
            Self::TxReused(t) => write!(f, "transaction {:032x} was used for a different change", t.0),
            Self::WrongPlace { holder, asset } => write!(f, "{asset:?} cannot be kept at {holder:?}"),
            Self::Storage(e) => e.fmt(f),
            Self::NeedsReload => write!(f, "ledger must be reloaded after a storage failure"),
        }
    }
}
impl std::error::Error for LedgerError {}

/// Totals from [`Ledger::audit`].
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Audit {
    /// Credits held by everyone, wallets and escrow, which equals what was ever minted or sent here less what came back or was sent away.
    pub credits: i64,
    /// Items that exist now.
    pub items: usize,
    pub scrapped: usize,
}

pub struct Ledger<S> {
    storage: S,
    /// All but items that are here, destroyed or at the mint. Those follow from the next two, and
    /// there may be millions of them after a while.
    balances: HashMap<(Holder, Asset), i64>,
    /// Who has each living item, and where.
    items: HashMap<ItemId, Holder>,
    /// Every item that was destroyed, since its id may never be used again.
    scrapped: HashSet<ItemId>,
    by_place: HashMap<Place, BTreeSet<ItemId>>,
    stale: bool,
    reloads: u64,
}

impl<S: Storage> Ledger<S> {
    pub fn open(storage: S) -> Result<Self, LedgerError> {
        let mut l = Self { storage, balances: HashMap::new(), items: HashMap::new(), scrapped: HashSet::new(), by_place: HashMap::new(), stale: true, reloads: 0 };
        l.reload()?;
        Ok(l)
    }

    /// Reads everything again from storage.
    pub fn reload(&mut self) -> Result<(), LedgerError> {
        self.stale = true;
        let all = self.storage.balances().map_err(LedgerError::Storage)?;
        self.balances.clear();
        self.items.clear();
        self.scrapped.clear();
        self.by_place.clear();
        for (holder, asset, amount) in all {
            self.set(holder, asset, amount);
        }
        self.stale = false;
        self.reloads += 1;
        Ok(())
    }

    /// Moves property. Repeating a `tx` that was already applied is fine and does nothing.
    pub fn apply(&mut self, tx: TxId, entries: &[Entry]) -> Result<(), LedgerError> {
        self.commit(Batch { tx, entries: entries.to_vec(), records: Vec::new() }).map(|_| ())
    }

    /// Moves property and saves records in the same transaction.
    pub fn commit(&mut self, batch: Batch) -> Result<Outcome, LedgerError> {
        if self.stale {
            return Err(LedgerError::NeedsReload);
        }
        if let Some(before) = self.storage.applied(batch.tx).map_err(LedgerError::Storage)? {
            return if before.is(&batch.entries) { Ok(Outcome::AlreadyApplied) } else { Err(LedgerError::TxReused(batch.tx)) };
        }
        let changes = self.check(&batch.entries)?;
        if let Err(e) = self.storage.commit(&batch) {
            // The change may or may not be on disk. Ask; if even that fails, stop until reloaded.
            match self.storage.applied(batch.tx) {
                Ok(Some(_)) => {}
                Ok(None) => return Err(LedgerError::Storage(e)),
                Err(_) => {
                    self.stale = true;
                    return Err(LedgerError::Storage(e));
                }
            }
        }
        // Clear old item holders first, so that a move never erases the new one.
        let (down, up): (Vec<_>, Vec<_>) = changes.into_iter().partition(|(_, n)| *n <= 0);
        for ((holder, asset), n) in down.into_iter().chain(up) {
            self.set(holder, asset, n);
        }
        Ok(Outcome::Applied)
    }

    /// Checks entries and returns the new balance of everything they touch.
    fn check(&self, entries: &[Entry]) -> Result<BTreeMap<(Holder, Asset), i64>, LedgerError> {
        let mut sums: BTreeMap<Asset, i128> = BTreeMap::new();
        let mut net: BTreeMap<(Holder, Asset), i128> = BTreeMap::new();
        for e in entries {
            *sums.entry(e.asset.clone()).or_default() += i128::from(e.amount);
            *net.entry((e.holder.clone(), e.asset.clone())).or_default() += i128::from(e.amount);
        }
        if let Some((asset, _)) = sums.iter().find(|(_, n)| **n != 0) {
            return Err(LedgerError::Unbalanced(asset.clone()));
        }
        let mut out = BTreeMap::new();
        for ((holder, asset), change) in net {
            if change == 0 {
                continue;
            }
            let special = matches!(holder.owner, MINT | SCRAP | AWAY);
            let wallet = holder.place == Place::Wallet;
            let money_place = wallet || matches!(holder.place, Place::Escrow(_));
            let fits = match &asset {
                _ if special => wallet,
                Asset::Credits => money_place,
                Asset::Item(_) | Asset::Bulk(_) => !money_place,
            };
            if !fits {
                return Err(LedgerError::WrongPlace { holder, asset });
            }
            let total = i128::from(self.balance(&holder, &asset)) + change;
            let total = i64::try_from(total).map_err(|_| LedgerError::TooLarge)?;
            let allowed = match &asset {
                Asset::Credits | Asset::Bulk(_) => matches!(holder.owner, MINT | AWAY) || total >= 0,
                // An item leaves the mint once and never goes back; it leaves scrap never.
                Asset::Item(item) if holder.owner == MINT => {
                    if total != -1 {
                        return Err(LedgerError::ItemUsed(*item));
                    }
                    true
                }
                Asset::Item(_) if holder.owner == SCRAP => total == 1,
                Asset::Item(_) if holder.owner == AWAY => (-1..=1).contains(&total),
                Asset::Item(_) => total == 0 || total == 1,
            };
            if !allowed {
                return Err(LedgerError::NotHeld { holder, asset });
            }
            out.insert((holder, asset), total);
        }
        Ok(out)
    }

    fn set(&mut self, holder: Holder, asset: Asset, amount: i64) {
        match asset {
            // What the mint is short of an item is whatever everyone else has of it.
            Asset::Item(_) if holder.owner == MINT => {}
            Asset::Item(item) if holder.owner == SCRAP => {
                if amount == 0 { self.scrapped.remove(&item) } else { self.scrapped.insert(item) };
            }
            Asset::Item(item) if holder.owner != AWAY => {
                if amount == 0 {
                    self.items.remove(&item);
                    if let Some(set) = self.by_place.get_mut(&holder.place) {
                        set.remove(&item);
                        if set.is_empty() {
                            self.by_place.remove(&holder.place);
                        }
                    }
                } else {
                    self.by_place.entry(holder.place.clone()).or_default().insert(item);
                    self.items.insert(item, holder);
                }
            }
            _ if amount == 0 => drop(self.balances.remove(&(holder, asset))),
            _ => drop(self.balances.insert((holder, asset), amount)),
        }
    }

    pub fn balance(&self, holder: &Holder, asset: &Asset) -> i64 {
        match asset {
            Asset::Item(item) if holder.owner != AWAY => {
                let here = self.items.get(item);
                let scrapped = i64::from(self.scrapped.contains(item));
                match holder.owner {
                    MINT if holder.place != Place::Wallet => 0,
                    MINT => -(i64::from(here.is_some()) + scrapped + self.balance(&Holder::wallet(AWAY), asset)),
                    SCRAP if holder.place != Place::Wallet => 0,
                    SCRAP => scrapped,
                    _ => i64::from(here == Some(holder)),
                }
            }
            _ => self.balances.get(&(holder.clone(), asset.clone())).copied().unwrap_or(0),
        }
    }
    /// Credits this account can spend.
    pub fn credits(&self, owner: AccountId) -> i64 {
        self.balance(&Holder::wallet(owner), &Asset::Credits)
    }
    /// Who has this item and where, or `None` if it does not exist.
    pub fn holder(&self, item: ItemId) -> Option<&Holder> {
        self.items.get(&item)
    }
    pub fn items_at(&self, place: &Place) -> impl Iterator<Item = ItemId> + '_ {
        self.by_place.get(place).into_iter().flatten().copied()
    }
    /// Every living item, in no particular order.
    pub fn items(&self) -> impl Iterator<Item = (ItemId, &Holder)> + '_ {
        self.items.iter().map(|(i, h)| (*i, h))
    }
    /// Every balance that is not zero, in no particular order, but for items at the mint or
    /// destroyed.
    pub fn holdings(&self) -> impl Iterator<Item = (&Holder, Asset, i64)> + '_ {
        let items = self.items.iter().map(|(i, h)| (h, Asset::Item(*i), 1));
        self.balances.iter().map(|((h, a), n)| (h, a.clone(), *n)).chain(items)
    }
    /// How often everything was read from storage. Anything cached beside the ledger is out of date
    /// when this changes.
    pub fn reloads(&self) -> u64 {
        self.reloads
    }
    /// What this id moved, if it was saved before.
    pub fn applied(&mut self, tx: TxId) -> Result<Option<Applied>, LedgerError> {
        self.storage.applied(tx).map_err(LedgerError::Storage)
    }
    pub fn records(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, LedgerError> {
        self.storage.records(kind).map_err(LedgerError::Storage)
    }
    pub fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, LedgerError> {
        self.storage.history(owner, limit).map_err(LedgerError::Storage)
    }
    /// Notes which day it is, and lets old changes give up their entries for daily totals: at most `most`
    /// of those made before `day` less `keep` days. Says how many, or how
    /// many it was last time if the store does this later. See [`Storage::roll_up`].
    pub fn tidy(&mut self, day: i64, keep: i64, most: usize) -> Result<usize, LedgerError> {
        self.storage.tidy(day, day - keep, most).map_err(LedgerError::Storage)
    }
    pub fn totals(&mut self, owner: AccountId) -> Result<Vec<DayTotal>, LedgerError> {
        self.storage.totals(owner).map_err(LedgerError::Storage)
    }
    /// How many changes were made and how many of those are on the disk. See [`Storage::queued`].
    pub fn queued(&self) -> u64 {
        self.storage.queued()
    }
    pub fn written(&self) -> u64 {
        self.storage.written()
    }
    /// Waits for the disk. Needed before another ledger builds on what this one did.
    pub fn flush(&mut self) -> Result<(), LedgerError> {
        self.storage.flush().map_err(LedgerError::Storage)
    }
    pub fn needs_reload(&self) -> bool {
        self.stale
    }

    /// Counts everything and compares memory with storage. Any error is a serious fault.
    pub fn audit(&mut self) -> Result<Audit, String> {
        let saved = self.storage.balances().map_err(|e| e.to_string())?;
        // The mint's side of each item is not kept, but compared below.
        let count = saved.iter().filter(|(h, a, _)| !(h.owner == MINT && matches!(a, Asset::Item(_)))).count();
        let here = self.balances.len() + self.items.len() + self.scrapped.len();
        if count != here {
            return Err(format!("{count} balances saved, {here} in memory"));
        }
        let mut sums: HashMap<Asset, i128> = HashMap::new();
        let mut homes: HashMap<ItemId, u32> = HashMap::new();
        let mut audit = Audit::default();
        for (holder, asset, amount) in saved {
            if self.balance(&holder, &asset) != amount {
                return Err(format!("{holder:?} {asset:?}: {amount} saved, {} in memory", self.balance(&holder, &asset)));
            }
            *sums.entry(asset.clone()).or_default() += i128::from(amount);
            match asset {
                _ if matches!(holder.owner, MINT | AWAY) => {}
                _ if amount < 0 => return Err(format!("{holder:?} has {amount} of {asset:?}")),
                Asset::Credits => audit.credits += amount,
                Asset::Bulk(_) => {}
                Asset::Item(item) => {
                    let n = homes.entry(item).or_default();
                    *n += 1;
                    if *n > 1 || amount != 1 {
                        return Err(format!("{item:?} exists more than once"));
                    }
                    if holder.owner == SCRAP {
                        audit.scrapped += 1;
                    } else {
                        audit.items += 1;
                    }
                }
            }
        }
        match sums.iter().find(|(_, n)| **n != 0) {
            Some((asset, n)) => Err(format!("{asset:?} is out by {n}")),
            None => Ok(audit),
        }
    }
}

//! Rules between people: friends, parties, companies, agreed wars and mentors. No clock and no network: the
//! caller passes the time in Unix seconds, and an id for every request.
//!
//! Everything is saved through the one ledger, in the same transaction as any money or goods that
//! move, so a crash never leaves half a deal. A repeated request id does nothing.
//!
//! The server uses all of it in every shared world.

mod company;
mod friend;
mod hold;
mod mentor;
mod names;
mod party;
mod rules;
mod war;

pub use company::{company_account, Company, Invitation, Member, Rank};
pub use mentor::{Lesson, Person};
pub use names::alike;
pub use party::{Marker, Party};
pub use rules::{CompanyRules, FriendRules, MentorRules, PartyRules, Rules, WarRules};
pub use tl_core::social::{Asking, Right};
pub use war::{Goal, Phase, Side, Stake, Terms, War};

use serde::{de::DeserializeOwned, Serialize};
use std::{collections::{BTreeMap, BTreeSet}, fmt};
use tl_core::{msg::Refusal, AccountId, ItemId, TxId};
use tl_ledger::{derive_id, Asset, Batch, Entry, Ledger, LedgerError, Outcome, RecordChange, Storage};

pub const KIND_PARTY: &str = "party";
pub const KIND_COMPANY: &str = "company";
pub const KIND_WAR: &str = "war";
pub const KIND_PERSON: &str = "social_person";

#[derive(Clone, Copy, Debug)]
pub struct Ctx {
    /// The same request must always bring the same id, also after a reconnect or a restart.
    pub tx: TxId,
    /// Unix seconds, from the server's clock.
    pub now: u64,
}

impl Ctx {
    pub fn new(tx: TxId, now: u64) -> Self {
        Self { tx, now }
    }
    /// What this request makes, such as a party, gets this id. 63 bits, since Godot's numbers are signed.
    pub fn id(&self) -> u64 {
        (derive_id("social", &[self.tx.0]) as u64) >> 1
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum SocialError {
    /// Tell the player.
    Refused(Refusal),
    /// The server's problem. Safe to try again with the same id.
    Ledger(LedgerError),
    /// A saved record cannot be read.
    BadRecord(String),
}
impl From<Refusal> for SocialError {
    fn from(r: Refusal) -> Self {
        Self::Refused(r)
    }
}
impl From<LedgerError> for SocialError {
    fn from(e: LedgerError) -> Self {
        Self::Ledger(e)
    }
}
impl fmt::Display for SocialError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Refused(r) => write!(f, "refused: {r:?}"),
            Self::Ledger(e) => e.fmt(f),
            Self::BadRecord(e) => write!(f, "unreadable record {e}"),
        }
    }
}
impl std::error::Error for SocialError {}

/// What to tell people. Collect with [`Social::take_notices`] after each call.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Notice {
    Asked { to: AccountId, by: AccountId, what: Asking },
    /// Someone's friends, or which party or company they are in, changed.
    PersonChanged { who: AccountId },
    PartyChanged { party: u64 },
    CompanyChanged { company: u64 },
    WarChanged { war: u64 },
    /// `None` is a draw.
    WarOver { war: u64, winner: Option<u64> },
    /// A staked thing has a new owner, or came home.
    ItemMoved { item: ItemId },
    /// A mentor earned something to wear or show.
    LookEarned { to: AccountId, look: String },
    /// They put a look on or took it off.
    LooksChanged { who: AccountId },
    /// `counted` if it was long enough.
    LessonOver { mentor: AccountId, student: AccountId, counted: bool },
    /// Storage failed and everything was read again. Send everyone their party and company afresh.
    Reloaded,
}

/// What has changed, for a server that only reads about the people of another one.
#[derive(Clone, Default)]
pub struct Copied {
    /// This is everything there is, not only what changed.
    all: bool,
    parties: BTreeMap<u64, Option<Party>>,
    companies: BTreeMap<u64, Option<Company>>,
    wars: BTreeMap<u64, Option<War>>,
    people: BTreeMap<AccountId, Option<Person>>,
}

impl Copied {
    /// Whose own record changed.
    pub fn people(&self) -> impl Iterator<Item = AccountId> + '_ {
        self.people.keys().copied()
    }
}

/// Everything one call changes. Memory is touched only after it is saved. `None` deletes.
#[derive(Default)]
struct Change {
    entries: Vec<Entry>,
    parties: BTreeMap<u64, Option<Party>>,
    companies: BTreeMap<u64, Option<Company>>,
    wars: BTreeMap<u64, Option<War>>,
    people: BTreeMap<AccountId, Option<Person>>,
    notices: Vec<Notice>,
}

pub struct Social {
    pub(crate) rules: Rules,
    pub(crate) parties: BTreeMap<u64, Party>,
    pub(crate) companies: BTreeMap<u64, Company>,
    pub(crate) wars: BTreeMap<u64, War>,
    pub(crate) people: BTreeMap<AccountId, Person>,
    /// Which party each person is in, worked out from `parties`.
    in_party: BTreeMap<AccountId, u64>,
    /// Whose ledger account each company's is, worked out from `companies`.
    accounts: BTreeMap<AccountId, u64>,
    /// Worked out from `people`: everyone each mentor ever taught, who waits, and who has a lesson now.
    pupils: BTreeMap<AccountId, BTreeSet<AccountId>>,
    waiting: BTreeSet<AccountId>,
    taught_now: BTreeSet<AccountId>,
    notices: Vec<Notice>,
    /// `Ledger::reloads` when the rest was last read.
    loaded: Option<u64>,
    /// What changed since [`Social::take_copied`], if anyone wants to know.
    copied: Option<Copied>,
}

impl Social {
    /// From now on, notes what changes, beginning with everything there is.
    pub fn copy_out(&mut self) {
        self.copied = Some(self.everything());
    }
    fn everything(&self) -> Copied {
        fn all<K: Ord + Clone, V: Clone>(table: &BTreeMap<K, V>) -> BTreeMap<K, Option<V>> {
            table.iter().map(|(k, v)| (k.clone(), Some(v.clone()))).collect()
        }
        Copied { all: true, parties: all(&self.parties), companies: all(&self.companies), wars: all(&self.wars), people: all(&self.people) }
    }
    pub fn company_ids(&self) -> impl Iterator<Item = u64> + '_ {
        self.companies.keys().copied()
    }
    /// What changed since the last time.
    pub fn take_copied(&mut self) -> Option<Copied> {
        let c = self.copied.as_mut()?;
        let any = c.all || !(c.parties.is_empty() && c.companies.is_empty() && c.wars.is_empty() && c.people.is_empty());
        any.then(|| std::mem::take(c))
    }
    /// Follows another server's. Nothing is saved here: the other one does that.
    pub fn follow(&mut self, c: &Copied) {
        if c.all {
            self.parties.clear();
            self.companies.clear();
            self.wars.clear();
            self.people.clear();
        }
        update(&mut self.parties, c.parties.clone());
        update(&mut self.companies, c.companies.clone());
        if c.all || !c.companies.is_empty() {
            self.sort_accounts();
        }
        update(&mut self.wars, c.wars.clone());
        update(&mut self.people, c.people.clone());
        if c.all || !c.parties.is_empty() {
            self.sort_people();
        }
        if c.all {
            self.sort_mentors();
        } else {
            self.note_mentors(&c.people().collect::<Vec<_>>());
        }
    }
    pub fn open<S: Storage>(ledger: &mut Ledger<S>, rules: Rules) -> Result<Self, SocialError> {
        let mut s = Self { rules, parties: BTreeMap::new(), companies: BTreeMap::new(), wars: BTreeMap::new(), people: BTreeMap::new(), in_party: BTreeMap::new(), accounts: BTreeMap::new(), pupils: BTreeMap::new(), waiting: BTreeSet::new(), taught_now: BTreeSet::new(), notices: Vec::new(), loaded: None, copied: None };
        s.ready(ledger)?;
        s.notices.clear();
        Ok(s)
    }

    pub fn take_notices(&mut self) -> Vec<Notice> {
        std::mem::take(&mut self.notices)
    }
    pub fn rules(&self) -> &Rules {
        &self.rules
    }

    fn sort_people(&mut self) {
        self.in_party = self.parties.iter().flat_map(|(id, p)| p.members.iter().map(|m| (m.0, *id))).collect();
    }

    fn sort_accounts(&mut self) {
        // The same companies nearly always, and working out an account takes a hash.
        if self.accounts.len() != self.companies.len() || !self.accounts.values().all(|id| self.companies.contains_key(id)) {
            self.accounts = self.companies.keys().map(|id| (company_account(*id), *id)).collect();
        }
    }

    /// Reads everything again after a storage failure left it unclear what was saved. Every call that
    /// changes something does this first; whatever reads before that must do it itself.
    pub fn ready<S: Storage>(&mut self, ledger: &mut Ledger<S>) -> Result<(), SocialError> {
        if ledger.needs_reload() {
            ledger.reload()?;
        }
        if self.loaded != Some(ledger.reloads()) {
            let number = |k: &str| k.parse().ok();
            self.parties = load(ledger, KIND_PARTY, number)?;
            self.companies = load(ledger, KIND_COMPANY, number)?;
            self.wars = load(ledger, KIND_WAR, number)?;
            self.people = load(ledger, KIND_PERSON, |k| u128::from_str_radix(k, 16).ok().map(AccountId))?;
            self.sort_people();
            self.sort_accounts();
            self.sort_mentors();
            self.loaded = Some(ledger.reloads());
            if self.copied.is_some() {
                self.copied = Some(self.everything());
            }
            self.notices.push(Notice::Reloaded);
        }
        Ok(())
    }

    /// Carries out one request: works out the change, saves it, then keeps it.
    fn act<S: Storage>(&mut self, ledger: &mut Ledger<S>, tx: TxId, work: impl FnOnce(&Self, &Ledger<S>, &mut Change) -> Result<(), Refusal>) -> Result<Outcome, SocialError> {
        self.ready(ledger)?;
        if ledger.applied(tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut c = Change::default();
        work(self, ledger, &mut c)?;
        let mut records = Vec::new();
        record(&mut records, KIND_PARTY, &c.parties, u64::to_string);
        record(&mut records, KIND_COMPANY, &c.companies, u64::to_string);
        record(&mut records, KIND_WAR, &c.wars, u64::to_string);
        record(&mut records, KIND_PERSON, &c.people, |k| format!("{:032x}", k.0));
        match ledger.commit(Batch { tx, entries: c.entries, records }) {
            Ok(Outcome::Applied) => {}
            Ok(done) => return Ok(done),
            Err(LedgerError::NotHeld { asset: Asset::Credits, .. }) => return Err(Refusal::NotEnoughMoney.into()),
            Err(LedgerError::NotHeld { .. }) => return Err(Refusal::Gone.into()),
            Err(e) => return Err(e.into()),
        }
        if let Some(copied) = &mut self.copied {
            copied.parties.extend(c.parties.clone());
            copied.companies.extend(c.companies.clone());
            copied.wars.extend(c.wars.clone());
            copied.people.extend(c.people.clone());
        }
        if !c.parties.is_empty() {
            update(&mut self.parties, c.parties);
            self.sort_people();
        }
        if !c.companies.is_empty() {
            update(&mut self.companies, c.companies);
            self.sort_accounts();
        }
        update(&mut self.wars, c.wars);
        let changed: Vec<_> = c.people.keys().copied().collect();
        update(&mut self.people, c.people);
        self.note_mentors(&changed);
        self.notices.append(&mut c.notices);
        Ok(Outcome::Applied)
    }

    /// Ends what has run out of time. Call every few seconds.
    pub fn update<S: Storage>(&mut self, ledger: &mut Ledger<S>, now: u64) -> Result<(), SocialError> {
        self.ready(ledger)?;
        let wars = self.update_wars(ledger, now);
        wars.and(self.update_parties(ledger, now))
    }
}

fn load<K: Ord, V: DeserializeOwned, S: Storage>(ledger: &mut Ledger<S>, kind: &str, key: impl Fn(&str) -> Option<K>) -> Result<BTreeMap<K, V>, SocialError> {
    let rows = ledger.records(kind)?;
    rows.into_iter()
        .map(|(k, v)| {
            let id = key(&k).ok_or_else(|| SocialError::BadRecord(format!("{kind}/{k}: bad key")))?;
            let value = serde_json::from_slice(&v).map_err(|e| SocialError::BadRecord(format!("{kind}/{k}: {e}")))?;
            Ok((id, value))
        })
        .collect()
}

fn record<K, V: Serialize>(out: &mut Vec<RecordChange>, kind: &str, changes: &BTreeMap<K, Option<V>>, name: impl Fn(&K) -> String) {
    out.extend(changes.iter().map(|(k, v)| match v {
        Some(v) => RecordChange::put(kind, name(k), serde_json::to_vec(v).expect("plain data always serialises")),
        None => RecordChange::delete(kind, name(k)),
    }));
}

fn update<K: Ord, V>(table: &mut BTreeMap<K, V>, changes: BTreeMap<K, Option<V>>) {
    for (k, v) in changes {
        match v {
            Some(v) => table.insert(k, v),
            None => table.remove(&k),
        };
    }
}

/// A key or place name from a player, short enough to save.
fn good_key(key: &str) -> bool {
    (1..=64).contains(&key.len())
}

/// A short name people will see: letters, digits, spaces and a few marks.
fn good_name(name: &str, least: usize, most: usize) -> bool {
    let n = name.chars().count();
    (least..=most).contains(&n) && name.trim() == name && name.chars().all(|c| c.is_alphanumeric() || " '&.-".contains(c))
}

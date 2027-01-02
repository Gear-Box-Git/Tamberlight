use crate::{BeginAs, Closed, Content, CrewMember, Goal, ItemInfo, ItemKind, Job, JobDef, Listing, Order, Player, Posting, Prop, ShareOwed, Step, Verb, Why};
use serde::{de::DeserializeOwned, Serialize};
use std::{
    collections::BTreeMap,
    fmt,
};
use tl_core::{msg::{GameEvent, JobCard, Refusal}, AccountId, ItemId, TxId};
use std::collections::BTreeSet;
use tl_ledger::{derive_id, npc_account, Batch, Entry, Holder, Ledger, LedgerError, Outcome, Place, RecordChange, Storage, AWAY, MINT, SCRAP};

pub const KIND_JOB: &str = "job";
pub const KIND_ITEM: &str = "item";
pub const KIND_PLAYER: &str = "player";
pub const KIND_POSTING: &str = "posting";
pub const KIND_SHARE: &str = "share";
pub const KIND_LISTING: &str = "listing";
pub const KIND_ORDER: &str = "order";
pub const MAX_CREW: usize = 12;
/// Work that begins and ends at one port is not offered again to who led it until this long after they
/// took it, seconds. Otherwise the best short job could be done over and over. Between ports, the
/// flight back sets the pace.
pub const RESTS: u64 = 30 * 60;
/// Jobs off the boards one player can lead at once. Without a limit a single flight could carry every
/// delivery there is, for several times what honest work pays. Contracts between players do not count.
pub const MOST_IN_HAND: usize = 3;

/// What every request carries.
///
/// Calls that take one answer `AlreadyApplied` for a repeat: reply to the player as before, but do
/// not change the world again, because it may have moved on since.
#[derive(Clone, Debug)]
pub struct Ctx {
    /// The same request must always bring the same id, also after a reconnect or a restart.
    pub tx: TxId,
    /// Unix seconds, from the server's clock.
    pub now: u64,
    /// The server's own records to save in the same transaction, such as where a crate lies.
    /// Do not use this crate's kinds, the `KIND_` constants.
    pub records: Vec<RecordChange>,
}

impl Ctx {
    pub fn new(tx: TxId, now: u64) -> Self {
        Self { tx, now, records: Vec::new() }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum JobError {
    /// Tell the player.
    Refused(Refusal),
    /// The server's problem. Safe to try again with the same id.
    Ledger(LedgerError),
    /// A saved record cannot be read.
    BadRecord(String),
}

impl From<Refusal> for JobError {
    fn from(r: Refusal) -> Self {
        Self::Refused(r)
    }
}
impl From<LedgerError> for JobError {
    fn from(e: LedgerError) -> Self {
        Self::Ledger(e)
    }
}
impl fmt::Display for JobError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Refused(r) => write!(f, "refused: {r:?}"),
            Self::Ledger(e) => e.fmt(f),
            Self::BadRecord(e) => write!(f, "unreadable record {e}"),
        }
    }
}
impl std::error::Error for JobError {}

/// Something the server saw happen. Report each once, when it starts being true. `station` and
/// `body` are keys such as `corrin`, `vantry` and `oru`.
#[derive(Clone, Copy, Debug)]
pub enum Fact<'a> {
    Entered { who: AccountId, site: &'a str },
    /// Took the pilot's seat.
    Sat { who: AccountId, ship: ItemId },
    Cleared { ship: ItemId, station: &'a str },
    Left { ship: ItemId, station: &'a str },
    /// A long burn began.
    Burning { ship: ItemId },
    InAir { ship: ItemId, body: &'a str },
    Landed { ship: ItemId, station: &'a str },
    /// Flies close by a port, however it came there. May be told again and again.
    Near { ship: ItemId, station: &'a str },
}

/// What to send out or change in the world. Collect with [`Jobs::take_notices`] after each call.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Notice {
    JobChanged { to: AccountId, job: u64, stage: u8 },
    JobCount { to: AccountId, job: u64, stage: u8, done: u32 },
    JobClosed { to: AccountId, job: u64, stage: u8, how: Closed },
    /// `amount` is negative for a charge.
    Paid { to: AccountId, amount: i64, balance: i64 },
    /// Play a line from `data/dialogue`.
    Say { to: AccountId, line: String },
    /// Build these for the job, tagged with its id, and take them away when it closes.
    Setup { job: u64, props: Vec<Prop> },
    CrateAppeared { item: ItemId, good: String, site: String },
    /// Taken behind the counter, called back or destroyed: remove it from the world.
    CrateGone { item: ItemId },
    /// Passed from hand to hand, or packed aboard a ship: look in the ledger for where it is.
    CrateMoved { item: ItemId },
    /// 0 to 1000.
    CrateDamaged { item: ItemId, condition: u16 },
    /// Storage failed and everything was read again. Earlier notices may be missing, so compare the
    /// world with `ledger().items()`, and send every player their jobs and balance.
    Reloaded,
}

/// A job this player could accept now. `def` is a key into [`Content::jobs`].
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Offer {
    pub id: u64,
    pub def: String,
}

/// Everything one call changes. Memory is touched only after it is saved. `None` deletes.
#[derive(Default)]
pub(crate) struct Change {
    pub entries: Vec<Entry>,
    pub records: Vec<RecordChange>,
    pub jobs: BTreeMap<u64, Option<Job>>,
    pub items: BTreeMap<ItemId, Option<ItemInfo>>,
    pub players: BTreeMap<AccountId, Option<Player>>,
    pub postings: BTreeMap<u64, Option<Posting>>,
    pub shares: BTreeMap<u64, Option<ShareOwed>>,
    pub listings: BTreeMap<u64, Option<Listing>>,
    pub orders: BTreeMap<u64, Option<Order>>,
    pub notices: Vec<Notice>,
    /// Paid notices need the balance after saving.
    pub paid: Vec<(AccountId, i64)>,
}

impl Change {
    pub fn with(records: Vec<RecordChange>) -> Self {
        Self { records, ..Self::default() }
    }
    /// Moves spendable credits between two accounts and tells both.
    pub fn pay(&mut self, from: AccountId, to: AccountId, amount: i64) {
        if amount != 0 {
            self.entries.extend(Entry::credits(Holder::wallet(from), Holder::wallet(to), amount));
            self.paid.extend([(from, -amount), (to, amount)]);
        }
    }
}

/// Whose money moves in [`Jobs::settle`].
pub enum Purse {
    Player(AccountId),
    /// A client or character, by key.
    Npc(String),
}

impl Purse {
    fn account(&self) -> AccountId {
        match self {
            Self::Player(who) => *who,
            Self::Npc(key) => npc_account(key),
        }
    }
}

pub struct Jobs<S> {
    pub(crate) ledger: Ledger<S>,
    pub(crate) content: Content,
    pub(crate) jobs: BTreeMap<u64, Job>,
    pub(crate) items: BTreeMap<ItemId, ItemInfo>,
    pub(crate) players: BTreeMap<AccountId, Player>,
    pub(crate) postings: BTreeMap<u64, Posting>,
    pub(crate) shares: BTreeMap<u64, ShareOwed>,
    pub(crate) listings: BTreeMap<u64, Listing>,
    pub(crate) orders: BTreeMap<u64, Order>,
    pub(crate) notices: Vec<Notice>,
    /// Ships that players have taken, which are not items.
    pub(crate) prizes: BTreeSet<ItemId>,
    /// `Ledger::reloads` when the rest was last read.
    loaded: Option<u64>,
    offer_all: bool,
    offer_trials: bool,
    offer_fights: bool,
    /// Ports that are not in this world.
    shut: Vec<String>,
    /// Keys into [`Content::rush`] that are on offer now, each with the event it is for.
    rush: BTreeMap<String, u64>,
    /// The same for wrecks, each with its number.
    wrecks: BTreeMap<String, u64>,
    /// The last day clients were topped up.
    topped_up: u64,
    /// Unix seconds, as last heard.
    clock: u64,
}

impl<S: Storage> Jobs<S> {
    /// Loads everything saved, and gives computer-run clients their starting money the first time.
    pub fn open(ledger: Ledger<S>, content: Content) -> Result<Self, JobError> {
        let mut j = Self {
            ledger,
            content,
            jobs: BTreeMap::new(),
            items: BTreeMap::new(),
            players: BTreeMap::new(),
            postings: BTreeMap::new(),
            shares: BTreeMap::new(),
            listings: BTreeMap::new(),
            orders: BTreeMap::new(),
            notices: Vec::new(),
            prizes: BTreeSet::new(),
            loaded: None,
            offer_all: false,
            offer_trials: false,
            offer_fights: false,
            shut: Vec::new(),
            rush: BTreeMap::new(),
            wrecks: BTreeMap::new(),
            topped_up: 0,
            clock: 0,
        };
        j.ready()?;
        j.notices.clear();
        let floats: Vec<_> = j.content.clients.iter().map(|(key, c)| (npc_account(key), c.credits)).collect();
        for (who, credits) in floats {
            let tx = TxId(derive_id("client.start", &[who.0]));
            if j.ledger.applied(tx)?.is_none() {
                j.ledger.apply(tx, &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), credits))?;
            }
        }
        Ok(j)
    }

    /// Reads everything again after a storage failure left it unclear what was saved. Every change does
    /// this first; call it before only looking.
    pub fn ready(&mut self) -> Result<(), JobError> {
        if self.ledger.needs_reload() {
            self.ledger.reload()?;
        }
        if self.loaded != Some(self.ledger.reloads()) {
            let number = |k: &str| k.parse().ok();
            let hex = |k: &str| u128::from_str_radix(k, 16).ok();
            self.jobs = load(&mut self.ledger, KIND_JOB, number)?;
            self.items = load(&mut self.ledger, KIND_ITEM, |k| hex(k).map(ItemId))?;
            self.players = load(&mut self.ledger, KIND_PLAYER, |k| hex(k).map(AccountId))?;
            self.postings = load(&mut self.ledger, KIND_POSTING, number)?;
            self.shares = load(&mut self.ledger, KIND_SHARE, number)?;
            self.listings = load(&mut self.ledger, KIND_LISTING, number)?;
            self.orders = load(&mut self.ledger, KIND_ORDER, number)?;
            self.loaded = Some(self.ledger.reloads());
            self.notices.push(Notice::Reloaded);
        }
        Ok(())
    }

    /// True if this request was already carried out, so there is nothing left to do.
    pub(crate) fn repeated(&mut self, tx: TxId) -> Result<bool, JobError> {
        self.ready()?;
        Ok(self.ledger.applied(tx)?.is_some())
    }

    pub(crate) fn save(&mut self, tx: TxId, mut c: Change) -> Result<Outcome, JobError> {
        let mut records = std::mem::take(&mut c.records);
        for j in c.jobs.values_mut().flatten() {
            j.rev += 1;
        }
        record(&mut records, KIND_JOB, &c.jobs, u64::to_string);
        record(&mut records, KIND_ITEM, &c.items, |k| format!("{:032x}", k.0));
        record(&mut records, KIND_PLAYER, &c.players, |k| format!("{:032x}", k.0));
        record(&mut records, KIND_POSTING, &c.postings, u64::to_string);
        record(&mut records, KIND_SHARE, &c.shares, u64::to_string);
        record(&mut records, KIND_LISTING, &c.listings, u64::to_string);
        record(&mut records, KIND_ORDER, &c.orders, u64::to_string);
        if self.ledger.commit(Batch { tx, entries: c.entries, records })? == Outcome::AlreadyApplied {
            return Ok(Outcome::AlreadyApplied);
        }
        update(&mut self.jobs, c.jobs);
        update(&mut self.items, c.items);
        update(&mut self.players, c.players);
        update(&mut self.postings, c.postings);
        update(&mut self.shares, c.shares);
        update(&mut self.listings, c.listings);
        update(&mut self.orders, c.orders);
        self.notices.append(&mut c.notices);
        for (to, amount) in c.paid.into_iter().filter(|(to, _)| self.players.contains_key(to)) {
            self.notices.push(Notice::Paid { to, amount, balance: self.ledger.credits(to) });
        }
        Ok(Outcome::Applied)
    }

    /// The player as this change leaves them, to be changed further.
    pub(crate) fn player_in<'c>(&self, c: &'c mut Change, who: AccountId) -> Option<&'c mut Player> {
        let now = self.players.get(&who)?;
        c.players.entry(who).or_insert_with(|| Some(now.clone())).as_mut()
    }

    pub(crate) fn steps(&self, job: &Job) -> &[Step] {
        self.content.def(&job.def).map(|d| d.steps.as_slice()).unwrap_or_default()
    }

    /// Also offers work that is not open yet, or needs more trust, for tests and for trying things out.
    pub fn offer_all(&mut self, yes: bool) {
        self.offer_all = yes;
    }
    /// Also offers work marked `trial`, on a server that previews it.
    pub fn offer_trials(&mut self, yes: bool) {
        self.offer_trials = yes;
    }
    /// Also offers work that needs ships to fight, on a server that has them.
    pub fn offer_fights(&mut self, yes: bool) {
        self.offer_fights = yes;
    }

    /// Offers no work that begins or ends at a port that is not one of these, except when all work is asked for.
    pub fn open_ports(&mut self, open: &[&str]) {
        self.shut = self.content.sites.values().map(|s| s.station.clone()).filter(|s| !open.contains(&s.as_str())).collect();
    }

    /// Whether the ports this work begins and ends at are in this world.
    fn stands(&self, key: &str, d: &JobDef) -> bool {
        let points = self.content.marks.get(key).into_iter().flatten().map(|m| m.near);
        let choices = self.content.twists.get(key).into_iter().flat_map(|t| &t.choices).map(|c| c.near);
        let eyes = self.content.twists.get(key).and_then(|t| t.watch.as_ref()).into_iter().flat_map(|w| &w.eyes).map(|e| e.near);
        [&d.from, &d.to].into_iter().all(|site| self.content.sites.get(site).is_none_or(|s| !self.shut.contains(&s.station)))
            && points.chain(choices).chain(eyes).all(|n| !self.shut.iter().any(|s| s == n.station()))
    }

    /// The work of the events that are on now: its key, and a number for the event. Each player can take it
    /// once for each event.
    pub fn set_rush(&mut self, now: BTreeMap<String, u64>) {
        self.rush = now;
    }

    /// The wrecks there are work for now, in the same way. `true` if the boards have changed.
    pub fn set_wrecks(&mut self, now: BTreeMap<String, u64>) -> bool {
        let changed = self.wrecks != now;
        self.wrecks = now;
        changed
    }

    /// The jobs about a wreck that somebody is on.
    pub fn with_wrecks(&self) -> impl Iterator<Item = &Job> + '_ {
        self.jobs.values().filter(|j| j.about.is_some() && j.def.starts_with(crate::rush::WRECK))
    }

    /// What a job was about is no longer there, by nobody's fault who was on it. Nobody is paid or blamed.
    pub fn call_off(&mut self, ctx: Ctx, job: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let job = self.jobs.get(&job).cloned().ok_or(Refusal::Gone)?;
        let mut c = Change::with(ctx.records);
        self.give_up(job, Closed::Gone, ctx.now, &mut c);
        self.save(ctx.tx, c)
    }

    // Reading

    pub fn content(&self) -> &Content {
        &self.content
    }
    pub fn ledger(&self) -> &Ledger<S> {
        &self.ledger
    }
    /// For audits and history. Property that belongs to a job must only move through `Jobs`.
    pub fn ledger_mut(&mut self) -> &mut Ledger<S> {
        &mut self.ledger
    }
    pub fn job(&self, id: u64) -> Option<&Job> {
        self.jobs.get(&id)
    }
    /// Jobs this player is on. Send these when someone reconnects.
    pub fn jobs_of(&self, who: AccountId) -> impl Iterator<Item = &Job> + '_ {
        self.jobs.values().filter(move |j| j.has(who))
    }
    /// Jobs under way that bring ships along.
    pub fn with_fights(&self) -> impl Iterator<Item = &Job> + '_ {
        self.jobs.values().filter(|j| self.content.fights.contains_key(&j.def))
    }
    /// Jobs under way that another player pays for.
    pub fn with_contracts(&self) -> impl Iterator<Item = &Job> + '_ {
        self.jobs.values().filter(|j| j.contract.is_some())
    }
    /// Jobs under way that have points to visit.
    pub fn with_marks(&self) -> impl Iterator<Item = &Job> + '_ {
        self.jobs.values().filter(|j| self.content.marks.contains_key(&j.def))
    }
    /// Jobs under way with choices, care or eyes to stay out of.
    pub fn with_twists(&self) -> impl Iterator<Item = &Job> + '_ {
        self.jobs.values().filter(|j| self.content.twists.contains_key(&j.def))
    }
    pub fn item(&self, id: ItemId) -> Option<&ItemInfo> {
        self.items.get(&id)
    }
    pub fn player(&self, who: AccountId) -> Option<&Player> {
        self.players.get(&who)
    }
    pub fn take_notices(&mut self) -> Vec<Notice> {
        std::mem::take(&mut self.notices)
    }

    pub(crate) fn tell(&mut self, n: Notice) {
        self.notices.push(n);
    }

    pub(crate) fn offer_id(&self, def: &str, who: AccountId, p: &Player) -> u64 {
        let n = p.taken.get(def).copied().unwrap_or(0);
        // 63 bits, because Godot's whole numbers are signed.
        (derive_id(&format!("offer:{def}"), &[who.0, u128::from(n)]) as u64) >> 1
    }

    pub fn offers(&self, who: AccountId) -> Vec<Offer> {
        // A first ship comes before any other work.
        let Some(p) = self.players.get(&who).filter(|p| !p.choosing) else { return Vec::new() };
        let done = |def: &str| p.done.get(def).copied().unwrap_or(0) > 0;
        // Work that waits for the first delivery waits for whichever job they began with.
        let done_or_like_it = |a: &String| done(a) || self.content.begun_with(a).is_some() && self.content.starts.iter().any(|s| done(&s.job));
        // Everyone who was given the free Tern began with the first of them.
        let theirs = |s: &BeginAs| if p.began.is_empty() { self.content.starts[0].key == s.key } else { p.began == s.key };
        self.content
            .jobs
            .iter()
            .filter(|(key, d)| {
                // Not only as its leader: one pass through the gates would count for a friend's copy as well.
                let busy = self.jobs.values().any(|j| j.has(who) && j.def == **key);
                let rests = !self.offer_all && p.rests.get(*key).is_some_and(|taken| self.clock.saturating_sub(*taken) < RESTS);
                let funded = d.paid_by_mint || self.ledger.credits(npc_account(&d.client)) >= d.pay;
                let ready = self.offer_all || (self.is_open(key, d) && p.trust(&d.client) >= d.trust && self.content.begun_with(key).is_none_or(theirs));
                let there = self.offer_all || self.stands(key, d);
                ready && there && !busy && !rests && funded && !(d.once && done(key)) && d.after.as_ref().is_none_or(done_or_like_it)
            })
            .map(|(key, _)| key)
            .chain(self.rush.iter().chain(&self.wrecks).filter(|(key, event)| {
                let d = self.content.rush.get(*key);
                let busy = self.jobs.values().any(|j| j.leader == who && j.def == **key);
                d.is_some_and(|d| self.stands(key, d) && self.ledger.credits(npc_account(&d.client)) >= d.pay) && !busy && p.rushed.get(*key) != Some(event)
            }).map(|(key, _)| key))
            .map(|key| Offer { id: self.offer_id(key, who, p), def: key.clone() })
            .collect()
    }

    /// Whether anybody at all is offered this here.
    fn is_open(&self, key: &str, d: &JobDef) -> bool {
        d.open || d.trial && self.offer_trials && (self.offer_fights || !self.content.fights.contains_key(key))
    }

    /// The whole jobs screen for this player, ready to send.
    pub fn screen(&self, who: AccountId, now: u64) -> GameEvent {
        let left = |at: Option<u64>| at.map(|at| at as i64 - now as i64);
        let offers = self.offers(who).into_iter().map(|o| JobCard { id: o.id, stage: 0, done: 0, pay: self.content.def(&o.def).map_or(0, |d| d.pay), late_in: None, ends_in: None, crates: Vec::new(), notes: Vec::new(), guard: None, key: o.def });
        let lost = |j: &Job| (j.lost > 0).then(|| format!("You have lost {} percent of the pay so far.", j.lost));
        let active = self.jobs_of(who).map(|j| JobCard { id: j.id, key: j.def.clone(), stage: j.stage, done: j.count(), pay: j.pay, late_in: left(j.due).filter(|_| j.late_loses > 0), ends_in: left(j.expires), crates: j.waiting().collect(), notes: lost(j).into_iter().collect(), guard: None });
        GameEvent::Jobs { offers: offers.collect(), active: active.collect(), balance: self.ledger.credits(who) }
    }

    // Players and ships

    /// Sets up a new account with a free ship and starting money. Safe to call at every login.
    pub fn new_player(&mut self, who: AccountId) -> Result<ItemId, JobError> {
        let ship = self.content.new_player.ship.clone();
        self.enrol(who, Some(&ship))
    }

    /// The same without a ship: that comes with [`Jobs::begin`]. Whoever is known already stays as they are.
    pub fn newcomer(&mut self, who: AccountId) -> Result<ItemId, JobError> {
        self.enrol(who, None)
    }

    fn enrol(&mut self, who: AccountId, ship: Option<&str>) -> Result<ItemId, JobError> {
        self.ready()?;
        if let Some(p) = self.players.get(&who) {
            return Ok(p.first_ship);
        }
        if matches!(who, MINT | SCRAP | AWAY) || self.content.clients.keys().any(|k| npc_account(k) == who) {
            return Err(Refusal::NotAllowed.into());
        }
        let first_ship = ItemId(derive_id("first_ship", &[who.0]));
        let mut c = Change::default();
        c.entries.extend(Entry::credits(Holder::wallet(MINT), Holder::wallet(who), self.content.new_player.credits));
        if let Some(model) = ship {
            self.give_first(&mut c, who, first_ship, model);
        }
        let player = Player { first_ship, taken: BTreeMap::new(), done: BTreeMap::new(), trust: BTreeMap::new(), given: (0, 0), rushed: BTreeMap::new(), rests: BTreeMap::new(), began: String::new(), choosing: ship.is_none() };
        c.players.insert(who, Some(player));
        self.save(TxId(derive_id("new_player", &[who.0])), c)?;
        Ok(first_ship)
    }

    fn give_first(&self, c: &mut Change, who: AccountId, ship: ItemId, model: &str) {
        let site = Place::Site(self.content.new_player.site.clone());
        c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(who, site), ship));
        c.items.insert(ship, Some(ItemInfo::new(ItemKind::Ship { model: model.to_owned() })));
    }

    /// What someone who has still to choose can begin as. Empty for everybody else.
    pub fn starts(&self, who: AccountId) -> Vec<&BeginAs> {
        if !self.players.get(&who).is_some_and(|p| p.choosing) {
            return Vec::new();
        }
        self.content.starts.iter().filter(|s| self.content.jobs.get(&s.job).is_some_and(|d| self.is_open(&s.job, d))).collect()
    }

    /// Their one choice: the ship is theirs from now on, and its first job is on their board.
    pub fn begin(&mut self, ctx: Ctx, who: AccountId, start: &str) -> Result<ItemId, JobError> {
        self.ready()?;
        let player = self.players.get(&who).cloned().ok_or(Refusal::Gone)?;
        if !player.choosing {
            // Asked again after a dropped connection.
            return if player.began == start { Ok(player.first_ship) } else { Err(Refusal::NotAllowed.into()) };
        }
        let model = self.starts(who).into_iter().find(|s| s.key == start).map(|s| s.ship.clone()).ok_or(Refusal::Invalid)?;
        let ship = player.first_ship;
        let mut c = Change::with(ctx.records);
        // In a test world they can choose again, with the ship they have.
        let again = self.ledger.holder(ship).is_some();
        if !again {
            self.give_first(&mut c, who, ship, &model);
        }
        c.players.insert(who, Some(Player { began: start.to_owned(), choosing: false, ..player }));
        // The request itself goes on to take the job, so it cannot name this change.
        let tx = if again { derive_id("begin again", &[who.0, ctx.tx.0]) } else { derive_id("begin", &[who.0]) };
        self.save(TxId(tx), c)?;
        Ok(ship)
    }

    /// Records that a ship is now standing at a site, or away from any (`None`).
    pub fn move_ship(&mut self, ctx: Ctx, ship: ItemId, site: Option<&str>) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        let from = self.ledger.holder(ship).cloned().ok_or(Refusal::Gone)?;
        let to = Holder::new(from.owner, self.at(site)?);
        let entries = if from == to { Vec::new() } else { Entry::item(from, to, ship).to_vec() };
        self.save(ctx.tx, Change { entries, records: ctx.records, ..Change::default() })
    }

    /// Takes up to `amount`, but never more than the player has. Returns what was taken.
    pub fn fine(&mut self, ctx: Ctx, who: AccountId, amount: i64) -> Result<i64, JobError> {
        self.ready()?;
        if let Some(before) = self.ledger.applied(ctx.tx)? {
            return Ok(before.entries().first().map_or(0, |e| -e.amount));
        }
        if amount < 0 {
            return Err(Refusal::Invalid.into());
        }
        let amount = amount.min(self.ledger.credits(who));
        let port = Holder::wallet(npc_account(&self.content.new_player.port));
        let entries = Entry::credits(Holder::wallet(who), port, amount).to_vec();
        self.save(ctx.tx, Change { entries, records: ctx.records, paid: vec![(who, -amount)], ..Change::default() })?;
        Ok(amount)
    }

    /// Moves money for a moment in a story, which happens once. A computer-run owner who is short gets
    /// the rest as new money, so that a story never waits for somebody else's.
    pub fn settle(&mut self, ctx: Ctx, moves: &[(Purse, Purse, i64)]) -> Result<Outcome, JobError> {
        self.ready()?;
        if self.ledger.applied(ctx.tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut c = Change::with(ctx.records);
        let mut left: BTreeMap<AccountId, i64> = BTreeMap::new();
        for (from, to, amount) in moves {
            if *amount <= 0 {
                return Err(Refusal::Invalid.into());
            }
            let (payer, paid) = (from.account(), to.account());
            let has = *left.entry(payer).or_insert_with(|| self.ledger.credits(payer));
            if has < *amount {
                if let Purse::Player(_) = from {
                    return Err(Refusal::NotEnoughMoney.into());
                }
                c.entries.extend(Entry::credits(Holder::wallet(MINT), Holder::wallet(payer), amount - has));
            }
            left.insert(payer, (has - amount).max(0));
            *left.entry(paid).or_insert_with(|| self.ledger.credits(paid)) += amount;
            c.entries.extend(Entry::credits(Holder::wallet(payer), Holder::wallet(paid), *amount));
            c.paid.extend([(from, -amount), (to, *amount)].into_iter().filter_map(|(p, n)| if let Purse::Player(who) = p { Some((*who, n)) } else { None }));
        }
        self.save(ctx.tx, c)
    }

    /// New money for something done outside a job, such as a bounty on a raider.
    pub fn reward(&mut self, ctx: Ctx, shares: &[(AccountId, i64)]) -> Result<Outcome, JobError> {
        self.ready()?;
        if self.ledger.applied(ctx.tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        if shares.iter().any(|s| s.1 <= 0) {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        for (who, amount) in shares {
            c.entries.extend(Entry::credits(Holder::wallet(MINT), Holder::wallet(*who), *amount));
            c.paid.push((*who, *amount));
        }
        self.save(ctx.tx, c)
    }

    /// Something that many had a hand in has ended: `entries` is what moved, and `thanks` who is thought better
    /// of, by which client and by how much.
    pub fn outcome(&mut self, ctx: Ctx, entries: Vec<Entry>, thanks: &[(AccountId, String, i32)]) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut c = Change::with(ctx.records);
        c.entries = entries;
        for (who, client, points) in thanks {
            if let Some(p) = self.player_in(&mut c, *who) {
                p.trust.entry(client.clone()).or_default().add(*points, Why::GoodWork, ctx.now);
            }
        }
        self.save(ctx.tx, c)
    }

    pub(crate) fn ship(&self, id: ItemId) -> Result<(), JobError> {
        match self.items.get(&id).map(|i| &i.kind) {
            Some(ItemKind::Ship { .. }) => Ok(()),
            _ if self.prizes.contains(&id) => Ok(()),
            _ => Err(Refusal::Gone.into()),
        }
    }

    pub(crate) fn rover(&self, id: ItemId) -> Result<(), JobError> {
        match self.items.get(&id).map(|i| &i.kind) {
            Some(ItemKind::Rover { .. }) => Ok(()),
            _ => Err(Refusal::Gone.into()),
        }
    }

    pub(crate) fn at(&self, site: Option<&str>) -> Result<Place, JobError> {
        match site {
            None => Ok(Place::Loose),
            Some(s) if self.content.sites.contains_key(s) => Ok(Place::Site(s.to_owned())),
            Some(_) => Err(Refusal::Invalid.into()),
        }
    }

    // Contracts

    /// Signs a contract. The pay goes into escrow and the crates appear at the starting site.
    /// The job's id is the offer's. `party` is everyone else who shares the pay; the leader's own
    /// weight is `leader_weight`.
    pub fn accept(&mut self, ctx: Ctx, leader: AccountId, offer: u64, leader_weight: u16, party: &[CrewMember]) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.clock = ctx.now;
        let Some(Offer { id, def: key }) = self.offers(leader).into_iter().find(|o| o.id == offer) else {
            return Err(Refusal::Gone.into());
        };
        if !self.offer_all && self.jobs.values().filter(|j| j.leader == leader && j.contract.is_none()).count() >= MOST_IN_HAND {
            return Err(Refusal::Busy.into());
        }
        self.take(ctx, leader, id, key, leader_weight, party)
    }

    /// The rest of `accept`, once it is known that the job is on offer.
    pub(crate) fn take(&mut self, ctx: Ctx, leader: AccountId, id: u64, key: String, leader_weight: u16, party: &[CrewMember]) -> Result<Outcome, JobError> {
        if self.jobs.contains_key(&id) {
            return Err(Refusal::Gone.into());
        }
        // Whoever is on a copy of their own earns there, and what they do counts once.
        let party: Vec<_> = party.iter().filter(|m| !self.jobs.values().any(|j| j.def == key && j.has(m.who))).copied().collect();
        let crew = self.crew(leader, leader_weight, &party)?;
        let d = self.content.def(&key).ok_or(Refusal::Gone)?.clone();
        if d.paid_by_mint && !party.is_empty() {
            // Otherwise throwaway accounts could pass their one-off pay to a main account.
            return Err(Refusal::NotAllowed.into());
        }
        if self.ledger.credits(leader) < d.deposit {
            return Err(Refusal::NotEnoughMoney.into());
        }
        let client = npc_account(&d.client);
        let payer = if d.paid_by_mint { MINT } else { client };
        let about = self.rush.get(&key).or_else(|| self.wrecks.get(&key)).copied();
        let mut c = Change::with(ctx.records);
        if let Some(p) = self.player_in(&mut c, leader) {
            *p.taken.entry(key.clone()).or_default() += 1;
            p.rushed.extend(about.map(|event| (key.clone(), event)));
        }
        c.entries.extend(Entry::credits(Holder::wallet(payer), Holder::new(client, Place::Escrow(id)), d.pay));
        self.hold_deposit(leader, id, d.deposit, &mut c);
        let after = |m: u32| ctx.now + u64::from(m) * 60;
        let job = Job {
            id,
            def: key,
            client,
            payer,
            leader,
            crew,
            from: d.from,
            to: d.to,
            crates: Vec::new(),
            before: Vec::new(),
            settled: BTreeMap::new(),
            stage: 0,
            reached: 0,
            progress: BTreeMap::new(),
            to_come: d.crates,
            ship: None,
            lost: 0,
            missing: BTreeMap::new(),
            score: None,
            contract: None,
            about,
            pay: d.pay,
            deposit: d.deposit,
            late_loses: d.late_loses,
            damage_loses: d.damage_loses,
            accepted: ctx.now,
            due: d.due_minutes.map(after),
            expires: d.expires_minutes.map(after),
            rev: 0,
        };
        if !d.setup.is_empty() {
            c.notices.push(Notice::Setup { job: id, props: d.setup });
        }
        self.go_on(job, true, ctx.now, &mut c);
        self.save(ctx.tx, c)
    }

    pub(crate) fn crew(&self, leader: AccountId, leader_weight: u16, party: &[CrewMember]) -> Result<Vec<CrewMember>, JobError> {
        let mut crew = vec![CrewMember { who: leader, weight: leader_weight }];
        crew.extend_from_slice(party);
        if crew.len() > MAX_CREW {
            return Err(Refusal::NoSpace.into());
        }
        // A new account cannot give its pay away by taking a tiny part of it.
        if self.is_new(leader) && party.iter().any(|m| m.weight > leader_weight) {
            return Err(Refusal::NotAllowed.into());
        }
        for (i, m) in crew.iter().enumerate() {
            if m.weight == 0 || !self.players.contains_key(&m.who) || crew[..i].iter().any(|o| o.who == m.who) {
                return Err(Refusal::Invalid.into());
            }
        }
        Ok(crew)
    }

    pub(crate) fn hold_deposit(&self, leader: AccountId, id: u64, deposit: i64, c: &mut Change) {
        if deposit > 0 {
            c.entries.extend(Entry::credits(Holder::wallet(leader), Holder::new(leader, Place::Escrow(id)), deposit));
            c.paid.push((leader, -deposit));
        }
    }

    /// Saves a job after something changed: brings out crates that are due, tells the crew, and ends
    /// it if nothing is left to do.
    pub(crate) fn go_on(&self, mut job: Job, announce: bool, now: u64, c: &mut Change) {
        let steps = self.steps(&job);
        job.restage(steps);
        let due = self.content.def(&job.def).filter(|d| job.to_come > 0 && job.stage >= d.crates_due());
        if let Some(d) = due {
            for n in 0..job.to_come {
                let item = ItemId(derive_id("job.crate", &[job.id.into(), n.into()]));
                c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(job.client, Place::Site(job.from.clone())), item));
                c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: d.good.clone(), job: Some(job.id) })));
                c.notices.push(Notice::CrateAppeared { item, good: d.good.clone(), site: job.from.clone() });
                job.crates.push(item);
            }
            job.to_come = 0;
        }
        let stuck = !job.settled.is_empty() && job.to_come == 0 && job.waiting().next().is_none() && job.settled.values().all(Option::is_none);
        if stuck || (!steps.is_empty() && job.finished(steps)) || (steps.is_empty() && job.waiting().next().is_none()) {
            let how = if job.settled.values().all(Option::is_some) { Closed::Paid } else { Closed::CargoLost };
            self.close(job, how, now, c);
            return;
        }
        if announce {
            self.announce(&job, c);
        }
        let (id, stage, done) = (job.id, job.stage, job.count());
        if done > 0 && self.jobs.get(&id).is_none_or(|j| (j.stage, j.count()) != (stage, done)) {
            c.notices.extend(job.crew.iter().map(|to| Notice::JobCount { to: to.who, job: id, stage, done }));
        }
        c.jobs.insert(job.id, Some(job));
    }

    /// The leader gives up. Crates not yet handed over are called back.
    pub fn abandon(&mut self, ctx: Ctx, who: AccountId, job: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let job = self.jobs.get(&job).cloned().ok_or(Refusal::Gone)?;
        if job.leader != who {
            return Err(Refusal::NotAllowed.into());
        }
        let mut c = Change::with(ctx.records);
        self.give_up(job, Closed::Abandoned, ctx.now, &mut c);
        self.save(ctx.tx, c)
    }

    /// Ends contracts that ran out of time. Call every few seconds.
    pub fn update(&mut self, now: u64) -> Result<(), JobError> {
        self.ready()?;
        self.clock = now;
        let over: Vec<Job> = self.jobs.values().filter(|j| j.expires.is_some_and(|e| now >= e)).cloned().collect();
        for job in over {
            let mut c = Change::default();
            let tx = job_tx(&job);
            self.give_up(job, Closed::Expired, now, &mut c);
            self.save(tx, c)?;
        }
        self.top_up(now / 86_400)?;
        self.update_deals(now)
    }

    /// Gives clients their daily money, once a day.
    fn top_up(&mut self, day: u64) -> Result<(), JobError> {
        if self.topped_up == day {
            return Ok(());
        }
        let due: Vec<_> = self.content.clients.iter().map(|(key, c)| (npc_account(key), c.credits, c.daily)).collect();
        for (who, most, daily) in due {
            let amount = daily.min(most - self.ledger.credits(who));
            let tx = TxId(derive_id("client.day", &[who.0, day.into()]));
            // After a restart the amount may differ, but it is still once a day.
            if amount > 0 && self.ledger.applied(tx)?.is_none() {
                self.ledger.apply(tx, &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), amount))?;
            }
        }
        self.topped_up = day;
        Ok(())
    }

    pub(crate) fn give_up(&self, mut job: Job, how: Closed, now: u64, c: &mut Change) {
        for item in job.waiting().collect::<Vec<_>>() {
            if let Some(at) = self.ledger.holder(item) {
                if job.contract.is_some() {
                    self.send_back(at.clone(), item, &job, c);
                } else {
                    self.scrap(at.clone(), item, c);
                }
            }
            job.settled.insert(item, None);
        }
        self.close(job, how, now, c);
    }

    /// A crate that belongs to another player goes back to where it started, into their store.
    fn send_back(&self, at: Holder, item: ItemId, job: &Job, c: &mut Change) {
        if at.place != Place::Site(job.from.clone()) {
            c.entries.extend(Entry::item(at.clone(), Holder::new(at.owner, Place::Store(job.from.clone())), item));
            c.notices.push(Notice::CrateGone { item });
        }
        self.free(item, None, c);
    }

    /// The crate no longer belongs to a job. It may owe a share to one.
    fn free(&self, item: ItemId, share: Option<u64>, c: &mut Change) {
        if let Some(mut info) = self.items.get(&item).cloned() {
            if let ItemKind::Crate { job, .. } = &mut info.kind {
                *job = None;
            }
            info.share = share.or(info.share);
            c.items.insert(item, Some(info));
        }
    }

    fn scrap(&self, at: Holder, item: ItemId, c: &mut Change) {
        c.entries.extend(Entry::item(at, Holder::wallet(SCRAP), item));
        c.items.insert(item, None);
        c.notices.push(Notice::CrateGone { item });
    }

    /// Empties the escrow: what was earned to the crew, the rest to whoever paid.
    fn close(&self, mut job: Job, how: Closed, now: u64, c: &mut Change) {
        let done = how == Closed::Paid;
        let escrow = Place::Escrow(job.id);
        let def = self.content.def(&job.def);
        let mut earned = job.earned(now, job.quality(def), done);
        if let Some(minutes) = self.minutes_done(&job).filter(|_| !done) {
            // Time already served for another player is paid, however it ended.
            earned = (i128::from(job.pay) * i128::from(minutes) * i128::from(job.quality(def)) / i128::from(100 * job.needed(0))) as i64;
        }
        // An NPC keeps the whole deposit of a failed job. A player gets the part for crates that are gone,
        // so that nobody can earn by making a contract fail.
        let forfeit = match (done, &job.contract) {
            (true, _) => 0,
            (false, None) => job.deposit,
            (false, Some(_)) => {
                let gone = |i: &&ItemId| job.settled.get(i).copied().flatten().is_none() && !c.items.get(i).map_or(self.items.contains_key(i), Option::is_some);
                (i128::from(job.deposit) * job.crates.iter().filter(gone).count() as i128 / job.crates.len().max(1) as i128) as i64
            }
        };
        let back = job.deposit - forfeit;
        let from = Holder::new(job.client, escrow.clone());
        for (who, share) in job.split(earned) {
            c.entries.extend(Entry::credits(from.clone(), Holder::wallet(who), share));
            let total = share + if who == job.leader { back } else { 0 };
            if done || total > 0 {
                c.paid.push((who, total));
            }
        }
        c.entries.extend(Entry::credits(from, Holder::wallet(job.payer), job.pay - earned));
        if job.deposit > 0 {
            let held = Holder::new(job.leader, escrow);
            c.entries.extend(Entry::credits(held.clone(), Holder::wallet(job.leader), back));
            c.entries.extend(Entry::credits(held, Holder::wallet(job.client), forfeit));
            if job.contract.is_some() {
                self.ungive(c, job.leader, back, job.accepted, now);
            }
        }
        if done {
            job.stage = self.steps(&job).len() as u8;
        }
        if let Some(terms) = job.contract.clone() {
            self.close_contract(&job, &terms, how, now, c);
        } else {
            let local = self.content.jobs.get(&job.def).is_some_and(|d| self.content.at_one_port(d));
            if let Some(p) = self.player_in(c, job.leader) {
                if done {
                    *p.done.entry(job.def.clone()).or_default() += 1;
                }
                // Also if it was given up once most of it was paid. Nobody has to wait after earning nothing.
                if local && (done || earned > 0) {
                    p.rests.insert(job.def.clone(), job.accepted);
                }
            }
            self.remember(&job, how, now, c);
        }
        c.jobs.insert(job.id, None);
        c.notices.extend(job.crew.iter().map(|m| Notice::JobClosed { to: m.who, job: job.id, stage: job.stage, how }));
    }

    /// For contracts paid by time: how many of the agreed minutes were served.
    fn minutes_done(&self, job: &Job) -> Option<u32> {
        job.contract.as_ref()?;
        let i = self.steps(job).iter().position(|s| matches!(s.goal, Goal::Do(Verb::Guard, _, 0)))?;
        Some(job.progress.get(&(i as u8)).copied().unwrap_or(0).min(job.needed(0)))
    }

    /// The client's trust in everyone who worked on the job changes, and so does its rival's. For a job
    /// that came to nothing only the leader is blamed: the others never signed it and cannot give it up.
    fn remember(&self, job: &Job, how: Closed, now: u64, c: &mut Change) {
        let Some(d) = self.content.def(&job.def) else { return };
        let (points, why) = match how {
            Closed::Paid if job.due.is_some_and(|due| now > due) => (2, Why::Late),
            Closed::Paid if job.lost > 0 || job.settled.values().flatten().any(|v| *v < 900) => (4, Why::Broken),
            Closed::Paid => (10 + 5 * d.grade as i32, Why::GoodWork),
            Closed::CargoLost => (-10, Why::LostCargo),
            Closed::Abandoned => (-5, Why::Quit),
            Closed::Expired | Closed::Failed => (-8, Why::Failed),
            Closed::Gone => return,
        };
        let rival = self.content.clients.get(&d.client).and_then(|k| k.rival.clone()).filter(|_| points >= 10);
        for m in job.crew.iter().filter(|m| points > 0 || m.who == job.leader) {
            if let Some(p) = self.player_in(c, m.who) {
                p.trust.entry(d.client.clone()).or_default().add(points, why, now);
                if let Some(r) = &rival {
                    p.trust.entry(r.clone()).or_default().add(-points / 4, Why::Rival, now);
                }
            }
        }
    }

    // Crates. The server checks reach and line of sight before calling these.

    pub(crate) fn crate_job(&self, item: ItemId) -> Result<Option<&Job>, JobError> {
        match self.items.get(&item).map(|i| &i.kind) {
            Some(ItemKind::Crate { job, .. }) => Ok(job.and_then(|j| self.jobs.get(&j))),
            _ => Err(Refusal::Gone.into()),
        }
    }

    /// Takes a crate from the ground, a site or a ship into someone's hands.
    pub fn pick_up(&mut self, ctx: Ctx, who: AccountId, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let (at, job) = self.may_move(who, item)?;
        let hands = Place::Hands(who);
        if self.ledger.items_at(&hands).next().is_some() {
            return Err(Refusal::Busy.into());
        }
        let mut c = Change::with(ctx.records);
        let owner = if at.owner == crate::finders_keepers() { who } else { at.owner };
        c.entries.extend(Entry::item(at.clone(), Holder::new(owner, hands), item));
        if let Some(job) = job {
            self.taken_off(&at, job, ctx.now, &mut c);
        }
        self.save(ctx.tx, c)
    }

    /// Where a crate is and the job it belongs to, if this player may have it moved.
    fn may_move(&self, who: AccountId, item: ItemId) -> Result<(Holder, Option<Job>), JobError> {
        let job = self.crate_job(item)?.cloned();
        let at = self.ledger.holder(item).cloned().ok_or(Refusal::Gone)?;
        match at.place {
            Place::Hands(_) => return Err(Refusal::Busy.into()),
            Place::Store(_) => return Err(Refusal::Gone.into()),
            _ => {}
        }
        if self.items.get(&item).is_some_and(|i| i.listed) {
            return Err(Refusal::NotAllowed.into());
        }
        // While a job lasts, only its crew may move the crates, not even the player who owns them.
        if !job.as_ref().map_or(at.owner == who || at.owner == crate::finders_keepers(), |j| j.has(who)) {
            return Err(Refusal::NotAllowed.into());
        }
        Ok((at, job))
    }

    /// Out of a ship again before the destination: the guide goes back to loading.
    fn taken_off(&self, from: &Holder, mut job: Job, now: u64, c: &mut Change) {
        let place = |g| self.steps(&job).iter().position(|s| s.goal == g).unwrap_or(0);
        let (load, deliver) = (place(Goal::Load), place(Goal::Deliver));
        let flew = matches!(from.place, Place::Ship(s) if self.rover(s).is_err());
        if flew && (load + 1..deliver).contains(&usize::from(job.stage)) {
            job.reached = load as u8;
            self.go_on(job, true, now, c);
        }
    }

    /// The dock crew has taken a crate into a ship, or out to a site, for someone who could have carried it. In
    /// one save, and whatever that player has in their own hands meanwhile. `ship` comes with how many crates
    /// it can hold.
    pub fn haul(&mut self, ctx: Ctx, who: AccountId, item: ItemId, ship: Option<(ItemId, usize)>, site: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.may_move(who, item)?.0;
        match ship {
            Some((ship, room)) => self.load_from(ctx, at, item, ship, room),
            None => self.set_down_from(ctx, at, item, Some(site)),
        }
    }

    /// Puts the carried crate down aboard a ship, strapped or not. `capacity` is how many crates
    /// that ship can hold.
    pub fn load(&mut self, ctx: Ctx, who: AccountId, item: ItemId, ship: ItemId, capacity: usize) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.carried(who, item)?;
        self.load_from(ctx, at, item, ship, capacity)
    }

    fn load_from(&mut self, ctx: Ctx, at: Holder, item: ItemId, ship: ItemId, capacity: usize) -> Result<Outcome, JobError> {
        // Only a ship takes a job's crates on their way: on a rover they have still to be loaded.
        let flies = self.rover(ship).is_err();
        if flies {
            self.ship(ship)?;
        }
        let hold = Place::Ship(ship);
        if self.ledger.items_at(&hold).count() >= capacity {
            return Err(Refusal::NoSpace.into());
        }
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(at.clone(), Holder::new(at.owner, hold.clone()), item));
        if let Some(job) = self.crate_job(item)?.filter(|_| flies) {
            let aboard = |i: ItemId| i == item || self.ledger.holder(i).is_some_and(|h| h.place == hold);
            if job.waiting().all(aboard) {
                if let Some(job) = self.moved_on(job, |g| *g == Goal::Load) {
                    self.go_on(job, true, ctx.now, &mut c);
                }
            }
        }
        self.save(ctx.tx, c)
    }

    /// Puts the carried crate down off the ship, at a site or anywhere else (`None`). At the job's
    /// destination this hands it over, and the last crate pays everyone.
    pub fn set_down(&mut self, ctx: Ctx, who: AccountId, item: ItemId, site: Option<&str>) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.carried(who, item)?;
        self.set_down_from(ctx, at, item, site)
    }

    fn set_down_from(&mut self, ctx: Ctx, at: Holder, item: ItemId, site: Option<&str>) -> Result<Outcome, JobError> {
        let place = self.at(site)?;
        let mut c = Change::with(ctx.records);
        match self.crate_job(item)?.cloned() {
            Some(mut job) if site == Some(job.to.as_str()) => {
                let store = Holder::new(job.client, Place::Store(job.to.clone()));
                c.entries.extend(Entry::item(at, store, item));
                let share = job.contract.as_ref().filter(|t| t.share_bp > 0).map(|_| job.id);
                self.free(item, share, &mut c);
                c.notices.push(Notice::CrateGone { item });
                let condition = self.items.get(&item).map_or(0, |i| i.condition);
                job.settled.insert(item, Some(condition));
                if job.to_come == 0 && job.waiting().next().is_none() {
                    if let Some(i) = self.steps(&job).iter().position(|s| s.goal == Goal::Deliver) {
                        job.passed(i, self.steps(&job));
                    }
                }
                self.go_on(job, true, ctx.now, &mut c);
            }
            job => {
                c.entries.extend(Entry::item(at.clone(), Holder::new(at.owner, place), item));
                if let Some(job) = job {
                    self.taken_off(&at, job, ctx.now, &mut c);
                }
            }
        }
        self.save(ctx.tx, c)
    }

    fn carried(&self, who: AccountId, item: ItemId) -> Result<Holder, JobError> {
        let at = self.ledger.holder(item).ok_or(Refusal::Gone)?;
        if at.place == Place::Hands(who) { Ok(at.clone()) } else { Err(Refusal::NotAllowed.into()) }
    }

    /// A crate was hit or dropped at `speed` metres a second. Returns its condition, 0 to 1000.
    pub fn knock(&mut self, item: ItemId, speed: f64) -> Result<u16, JobError> {
        self.knock_all(&[(item, speed)])?;
        self.items.get(&item).map(|i| i.condition).ok_or(Refusal::Gone.into())
    }

    /// Several crates hit at once, such as those in a ship that lands hard. Saved together.
    pub fn knock_all(&mut self, hits: &[(ItemId, f64)]) -> Result<(), JobError> {
        self.ready()?;
        let mut c = Change::default();
        let mut parts = Vec::new();
        for (item, speed) in hits {
            self.crate_job(*item)?;
            let mut info = self.items[item].clone();
            let ItemKind::Crate { good, .. } = &info.kind else { return Err(Refusal::Gone.into()) };
            let Some(g) = self.content.goods.get(good) else { continue };
            let harm = ((speed - g.safe_knock) / (g.ruin_knock - g.safe_knock)).clamp(0.0, 1.0);
            let harm = (harm * 1000.0).round() as u16; // NaN becomes 0.
            if harm == 0 || info.condition == 0 || c.items.contains_key(item) {
                continue;
            }
            info.condition = info.condition.saturating_sub(harm);
            info.knocks += 1;
            parts.extend([item.0, info.knocks.into()]);
            c.notices.push(Notice::CrateDamaged { item: *item, condition: info.condition });
            c.items.insert(*item, Some(info));
        }
        if parts.is_empty() {
            return Ok(());
        }
        self.save(TxId(derive_id("knock", &parts)), c).map(drop)
    }

    /// A crate is gone for good, for example burnt up. If it was the last one still out, the job ends
    /// and the player can take it again.
    pub fn destroy(&mut self, ctx: Ctx, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let job = self.crate_job(item)?.cloned();
        let at = self.ledger.holder(item).cloned().ok_or(Refusal::Gone)?;
        let mut c = Change::with(ctx.records);
        self.scrap(at, item, &mut c);
        if let Some(mut job) = job {
            job.settled.insert(item, None);
            self.go_on(job, true, ctx.now, &mut c);
        }
        self.save(ctx.tx, c)
    }

    // Progress

    /// Moves guides on. Players may do things in any order: reaching a later step skips earlier ones.
    pub fn report(&mut self, fact: Fact<'_>) -> Result<(), JobError> {
        self.ready()?;
        let changed: Vec<Job> = self
            .jobs
            .values()
            .filter(|job| match fact {
                Fact::Entered { who, .. } => job.has(who),
                Fact::Sat { who, ship } => job.has(who) && (job.waiting().next().is_none() || self.all_aboard(job, ship)),
                Fact::Cleared { ship, .. } | Fact::Left { ship, .. } | Fact::Burning { ship } | Fact::InAir { ship, .. } | Fact::Landed { ship, .. } | Fact::Near { ship, .. } => self.all_aboard(job, ship),
            })
            .filter_map(|job| {
                let brought = match fact {
                    Fact::Near { station, .. } => return self.came_near(job, station),
                    Fact::Landed { station, .. } => self.back_at(job, station),
                    _ => None,
                };
                brought.or_else(|| self.moved_on(job, |g| match (g, fact) {
                    (Goal::Enter(a), Fact::Entered { site: b, .. }) => a == b,
                    (Goal::Clearance(a), Fact::Cleared { station: b, .. }) => a == b,
                    (Goal::Leave(a), Fact::Left { station: b, .. }) => a == b,
                    (Goal::Air(a), Fact::InAir { body: b, .. }) => a == b,
                    (Goal::Land(a), Fact::Landed { station: b, .. }) => a == b,
                    (Goal::Sit, Fact::Sat { .. }) | (Goal::Burn, Fact::Burning { .. }) => true,
                    _ => false,
                }))
            })
            .collect();
        for job in changed {
            let mut c = Change::default();
            let tx = job_tx(&job);
            // Facts never end a job, so the time does not matter.
            self.go_on(job, true, 0, &mut c);
            self.save(tx, c)?;
        }
        if let Fact::Sat { who, ship } = fact {
            let theirs: Vec<Job> = self.jobs_of(who).filter(|j| j.ship != Some(ship)).cloned().collect();
            for mut job in theirs {
                let tx = job_tx(&job);
                job.ship = Some(ship);
                self.save(tx, Change { jobs: BTreeMap::from([(job.id, Some(job))]), ..Change::default() })?;
            }
        }
        Ok(())
    }

    /// Someone on a job did something, `n` times or units of it (see [`Verb`]). `target` is a tag from
    /// the job's setup, a site, a good or a person. Give the `job` if the thing belongs to one;
    /// otherwise it counts for the job this person took first of those that ask for it, and for no other.
    /// The last deed needed pays the crew.
    ///
    /// Report a mishap once for each thing or event, not by weight. In a contract, do not report one that
    /// the poster or the person being looked after brought about, such as flying away from their escort.
    pub fn did(&mut self, ctx: Ctx, who: AccountId, job: Option<u64>, verb: Verb, target: &str, n: u32) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut c = Change::with(ctx.records);
        let mut on: Vec<Job> = self.jobs_of(who).filter(|j| job.is_none_or(|id| id == j.id)).cloned().collect();
        on.sort_by_key(|j| j.accepted);
        for mut job in on {
            let steps = self.steps(&job);
            let before = job.stage;
            let def = self.content.def(&job.def);
            let step = job.wants(steps, |g| matches!(g, Goal::Do(v, t, _) if *v == verb && t == target));
            if let Some(i) = step {
                let done = job.progress.entry(i as u8).or_default();
                *done = done.saturating_add(n);
                if job.done(i, &steps[i]) {
                    job.passed(i, steps);
                }
            }
            let hurt = def.and_then(|d| d.mishaps.iter().find(|m| m.when == verb && m.what == target));
            if let Some(m) = hurt {
                job.lost = u32::from(job.lost).saturating_add(u32::from(m.loses).saturating_mul(n)).min(100) as u8;
                if let Some(d) = def.filter(|_| matches!(verb, Verb::Lose | Verb::Shatter)) {
                    job.lost_for_good(d, target, n);
                }
                if m.ends {
                    self.give_up(job, Closed::Failed, ctx.now, &mut c);
                    break;
                }
            }
            if step.is_some() || hurt.is_some() {
                let news = job.stage != before;
                self.go_on(job, news, ctx.now, &mut c);
                break;
            }
        }
        self.save(ctx.tx, c)
    }

    /// Sets a job's score, such as a race time. The latest one counts, so report it before the deed
    /// that ends the job.
    pub fn score(&mut self, ctx: Ctx, job: u64, value: u32) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut job = self.jobs.get(&job).cloned().ok_or(Refusal::Gone)?;
        job.score = Some(value);
        self.save(ctx.tx, Change { jobs: BTreeMap::from([(job.id, Some(job))]), records: ctx.records, ..Change::default() })
    }

    fn all_aboard(&self, job: &Job, ship: ItemId) -> bool {
        if job.waiting().next().is_none() {
            return job.ship == Some(ship);
        }
        let hold = Place::Ship(ship);
        job.waiting().all(|i| self.ledger.holder(i).is_some_and(|h| h.place == hold))
    }

    /// The job with its stage after the next step whose goal matches, if there is one.
    fn moved_on(&self, job: &Job, matches: impl Fn(&Goal) -> bool) -> Option<Job> {
        let steps = self.steps(job);
        let i = job.next(steps, matches)?;
        let mut job = job.clone();
        job.passed(i, steps);
        Some(job)
    }

    /// The leg of the flight that the job is on, if it is on one: its steps from leaving a port to landing at the next.
    fn leg(&self, job: &Job) -> Option<(std::ops::Range<usize>, &[Step])> {
        let steps = self.steps(job);
        let flown = |s: &Step| matches!(s.goal, Goal::Clearance(_) | Goal::Leave(_) | Goal::Burn | Goal::Air(_));
        let now = usize::from(job.stage);
        let from = (0..now).rev().take_while(|i| flown(&steps[*i])).last().unwrap_or(now);
        let to = (now..steps.len()).find(|i| !flown(&steps[*i]))?;
        matches!(steps[to].goal, Goal::Land(_)).then_some((from..to, steps))
    }

    /// Where a job that this ship is flying for lands next.
    pub fn bound_for(&self, ship: ItemId) -> impl Iterator<Item = &str> + '_ {
        self.jobs.values().filter(move |j| self.all_aboard(j, ship)).filter_map(|j| {
            let (leg, steps) = self.leg(j)?;
            if let Goal::Land(port) = &steps[leg.end].goal { Some(port.as_str()) } else { None }
        })
    }

    /// Towed or flown back to the port a flight began at: leaving it is asked for again. Otherwise somebody who
    /// stands in a hangar would be told to start a long burn.
    fn back_at(&self, job: &Job, station: &str) -> Option<Job> {
        let (leg, steps) = self.leg(job)?;
        if matches!(&steps[leg.end].goal, Goal::Land(p) if p == station) {
            return None; // there and back
        }
        let port = |g: &Goal| matches!(g, Goal::Clearance(p) | Goal::Leave(p) if p == station);
        let left = (leg.start..usize::from(job.stage)).find(|i| port(&steps[*i].goal))?;
        if (left..usize::from(job.stage)).all(|i| matches!(steps[i].goal, Goal::Clearance(_))) {
            return None; // she has not left yet
        }
        let mut job = job.clone();
        job.reached = left as u8;
        job.restage(steps);
        Some(job)
    }

    /// Already where the long burn goes, by another way, such as the Wick or a long flight by hand.
    fn came_near(&self, job: &Job, station: &str) -> Option<Job> {
        let (leg, steps) = self.leg(job)?;
        let now = usize::from(job.stage);
        let there = matches!(&steps[leg.end].goal, Goal::Land(p) if p == station);
        if steps[now].goal != Goal::Burn || !there {
            return None;
        }
        let mut job = job.clone();
        job.passed(now, steps);
        Some(job)
    }

    fn announce(&self, job: &Job, c: &mut Change) {
        let line = self.steps(job).get(usize::from(job.stage)).and_then(|s| s.say.as_ref());
        for m in &job.crew {
            c.notices.push(Notice::JobChanged { to: m.who, job: job.id, stage: job.stage });
            if let Some(line) = line {
                c.notices.push(Notice::Say { to: m.who, line: line.clone() });
            }
        }
    }
}

/// For changes the server makes by itself: the next save of this job.
fn job_tx(job: &Job) -> TxId {
    TxId(derive_id("job.save", &[job.id.into(), job.rev.into()]))
}

fn json(value: &impl Serialize) -> Vec<u8> {
    serde_json::to_vec(value).expect("plain data always serialises")
}

fn load<K: Ord, V: DeserializeOwned, S: Storage>(ledger: &mut Ledger<S>, kind: &str, key: impl Fn(&str) -> Option<K>) -> Result<BTreeMap<K, V>, JobError> {
    let rows = ledger.records(kind)?;
    rows.into_iter()
        .map(|(k, v)| {
            let id = key(&k).ok_or_else(|| JobError::BadRecord(format!("{kind}/{k}: bad key")))?;
            let value = serde_json::from_slice(&v).map_err(|e| JobError::BadRecord(format!("{kind}/{k}: {e}")))?;
            Ok((id, value))
        })
        .collect()
}

fn record<K, V: Serialize>(out: &mut Vec<RecordChange>, kind: &str, changes: &BTreeMap<K, Option<V>>, name: impl Fn(&K) -> String) {
    out.extend(changes.iter().map(|(k, v)| match v {
        Some(v) => RecordChange::put(kind, name(k), json(v)),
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

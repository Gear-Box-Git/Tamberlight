use crate::{Closed, Content, CrewMember, Goal, ItemInfo, ItemKind, Job, Player};
use serde::{de::DeserializeOwned, Serialize};
use std::{
    collections::{BTreeMap, HashMap},
    fmt,
};
use tl_core::{msg::{GameEvent, JobCard, Refusal}, AccountId, ItemId, TxId};
use tl_ledger::{derive_id, npc_account, Batch, Entry, Holder, Ledger, LedgerError, Outcome, Place, RecordChange, Storage, MINT, SCRAP};

pub const KIND_JOB: &str = "job";
pub const KIND_ITEM: &str = "item";
pub const KIND_PLAYER: &str = "player";
pub const MAX_CREW: usize = 12;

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
    /// Do not use this crate's kinds: `job`, `item`, `player`.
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
}

/// What to send out or change in the world. Collect with [`Jobs::take_notices`] after each call.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Notice {
    JobChanged { to: AccountId, job: u64, stage: u8 },
    JobClosed { to: AccountId, job: u64, stage: u8, how: Closed },
    /// `amount` is negative for a charge.
    Paid { to: AccountId, amount: i64, balance: i64 },
    /// Play a line from `data/dialogue`.
    Say { to: AccountId, line: String },
    CrateAppeared { item: ItemId, good: String, site: String },
    /// Taken behind the counter, called back or destroyed: remove it from the world.
    CrateGone { item: ItemId },
    /// 0 to 1000.
    CrateDamaged { item: ItemId, condition: u16 },
    /// Storage failed and everything was read again. Earlier notices may be missing, so compare the
    /// world with `ledger().items()`, and send every player their jobs and balance.
    Reloaded,
}

/// A job this player could accept now. The terms are in `data/jobs/board` under `def`.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Offer {
    pub id: u64,
    pub def: String,
}

/// Everything one call changes. Memory is touched only after it is saved.
#[derive(Default)]
struct Change {
    entries: Vec<Entry>,
    records: Vec<RecordChange>,
    jobs: Vec<Job>,
    closed: Vec<u64>,
    items: Vec<(ItemId, Option<ItemInfo>)>,
    players: Vec<(AccountId, Player)>,
    notices: Vec<Notice>,
    /// Paid notices need the balance after saving.
    paid: Vec<(AccountId, i64)>,
}

pub struct Jobs<S> {
    ledger: Ledger<S>,
    content: Content,
    jobs: BTreeMap<u64, Job>,
    items: HashMap<ItemId, ItemInfo>,
    players: HashMap<AccountId, Player>,
    notices: Vec<Notice>,
    /// `Ledger::reloads` when the rest was last read.
    loaded: Option<u64>,
}

impl<S: Storage> Jobs<S> {
    /// Loads everything saved, and gives computer-run clients their starting money the first time.
    pub fn open(ledger: Ledger<S>, content: Content) -> Result<Self, JobError> {
        let mut j = Self { ledger, content, jobs: BTreeMap::new(), items: HashMap::new(), players: HashMap::new(), notices: Vec::new(), loaded: None };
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

    /// Reads everything again after a storage failure left it unclear what was saved.
    fn ready(&mut self) -> Result<(), JobError> {
        if self.ledger.needs_reload() {
            self.ledger.reload()?;
        }
        if self.loaded != Some(self.ledger.reloads()) {
            let jobs = load::<u64, Job, S>(&mut self.ledger, KIND_JOB, |k| k.parse().ok())?;
            let items = load(&mut self.ledger, KIND_ITEM, |k| u128::from_str_radix(k, 16).ok().map(ItemId))?;
            let players = load(&mut self.ledger, KIND_PLAYER, |k| u128::from_str_radix(k, 16).ok().map(AccountId))?;
            self.jobs = jobs.into_iter().collect();
            self.items = items.into_iter().collect();
            self.players = players.into_iter().collect();
            self.loaded = Some(self.ledger.reloads());
            self.notices.push(Notice::Reloaded);
        }
        Ok(())
    }

    /// True if this request was already carried out, so there is nothing left to do.
    fn repeated(&mut self, tx: TxId) -> Result<bool, JobError> {
        self.ready()?;
        Ok(self.ledger.applied(tx)?.is_some())
    }

    fn save(&mut self, tx: TxId, mut c: Change) -> Result<Outcome, JobError> {
        let mut records = std::mem::take(&mut c.records);
        for j in &mut c.jobs {
            j.rev += 1;
            records.push(RecordChange::put(KIND_JOB, j.id.to_string(), json(j)));
        }
        for id in &c.closed {
            records.push(RecordChange::delete(KIND_JOB, id.to_string()));
        }
        for (id, info) in &c.items {
            let key = format!("{:032x}", id.0);
            records.push(match info {
                Some(i) => RecordChange::put(KIND_ITEM, key, json(i)),
                None => RecordChange::delete(KIND_ITEM, key),
            });
        }
        for (id, p) in &c.players {
            records.push(RecordChange::put(KIND_PLAYER, format!("{:032x}", id.0), json(p)));
        }
        if self.ledger.commit(Batch { tx, entries: c.entries, records })? == Outcome::AlreadyApplied {
            return Ok(Outcome::AlreadyApplied);
        }
        for j in c.jobs {
            self.jobs.insert(j.id, j);
        }
        for id in c.closed {
            self.jobs.remove(&id);
        }
        for (id, info) in c.items {
            match info {
                Some(i) => self.items.insert(id, i),
                None => self.items.remove(&id),
            };
        }
        self.players.extend(c.players);
        self.notices.append(&mut c.notices);
        for (to, amount) in c.paid {
            self.notices.push(Notice::Paid { to, amount, balance: self.ledger.credits(to) });
        }
        Ok(Outcome::Applied)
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
    pub fn item(&self, id: ItemId) -> Option<&ItemInfo> {
        self.items.get(&id)
    }
    pub fn player(&self, who: AccountId) -> Option<&Player> {
        self.players.get(&who)
    }
    pub fn take_notices(&mut self) -> Vec<Notice> {
        std::mem::take(&mut self.notices)
    }

    fn offer_id(&self, def: &str, who: AccountId, p: &Player) -> u64 {
        let n = p.taken.get(def).copied().unwrap_or(0);
        // 63 bits, because Godot's whole numbers are signed.
        (derive_id(&format!("offer:{def}"), &[who.0, u128::from(n)]) as u64) >> 1
    }

    pub fn offers(&self, who: AccountId) -> Vec<Offer> {
        let Some(p) = self.players.get(&who) else { return Vec::new() };
        let done = |def: &str| p.done.get(def).copied().unwrap_or(0) > 0;
        self.content
            .jobs
            .iter()
            .filter(|(key, d)| {
                let busy = self.jobs.values().any(|j| j.leader == who && j.def == **key);
                let funded = d.paid_by_mint || self.ledger.credits(npc_account(&d.client)) >= d.pay;
                !busy && funded && !(d.once && done(key)) && d.after.as_ref().is_none_or(|a| done(a))
            })
            .map(|(key, _)| Offer { id: self.offer_id(key, who, p), def: key.clone() })
            .collect()
    }

    /// The whole jobs screen for this player, ready to send.
    pub fn screen(&self, who: AccountId) -> GameEvent {
        let offers = self.offers(who).into_iter().map(|o| JobCard { id: o.id, stage: 0, pay: self.content.jobs[&o.def].pay, due: None, crates: Vec::new(), key: o.def });
        let active = self.jobs_of(who).map(|j| JobCard { id: j.id, key: j.def.clone(), stage: j.stage, pay: j.pay, due: j.due, crates: j.waiting().collect() });
        GameEvent::Jobs { offers: offers.collect(), active: active.collect(), balance: self.ledger.credits(who) }
    }

    // Players and ships

    /// Sets up a new account with a free ship and starting money. Safe to call at every login.
    pub fn new_player(&mut self, who: AccountId) -> Result<ItemId, JobError> {
        self.ready()?;
        if let Some(p) = self.players.get(&who) {
            return Ok(p.first_ship);
        }
        if who == MINT || who == SCRAP || self.content.clients.keys().any(|k| npc_account(k) == who) {
            return Err(Refusal::NotAllowed.into());
        }
        let n = self.content.new_player.clone();
        let ship = ItemId(derive_id("first_ship", &[who.0]));
        let mint = Holder::wallet(MINT);
        let mut c = Change::default();
        c.entries.extend(Entry::credits(mint.clone(), Holder::wallet(who), n.credits));
        c.entries.extend(Entry::item(mint, Holder::new(who, Place::Site(n.site)), ship));
        c.items.push((ship, Some(ItemInfo { kind: ItemKind::Ship { model: n.ship }, condition: 1000, knocks: 0 })));
        c.players.push((who, Player { first_ship: ship, taken: BTreeMap::new(), done: BTreeMap::new() }));
        self.save(TxId(derive_id("new_player", &[who.0])), c)?;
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
            return Ok(before.first().map_or(0, |e| -e.amount));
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

    fn ship(&self, id: ItemId) -> Result<(), JobError> {
        match self.items.get(&id).map(|i| &i.kind) {
            Some(ItemKind::Ship { .. }) => Ok(()),
            _ => Err(Refusal::Gone.into()),
        }
    }

    fn at(&self, site: Option<&str>) -> Result<Place, JobError> {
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
        let Some(Offer { id, def: key }) = self.offers(leader).into_iter().find(|o| o.id == offer) else {
            return Err(Refusal::Gone.into());
        };
        if self.jobs.contains_key(&id) {
            return Err(Refusal::Gone.into());
        }
        let mut crew = vec![CrewMember { who: leader, weight: leader_weight }];
        crew.extend_from_slice(party);
        if crew.len() > MAX_CREW {
            return Err(Refusal::NoSpace.into());
        }
        for (i, m) in crew.iter().enumerate() {
            if m.weight == 0 || !self.players.contains_key(&m.who) || crew[..i].iter().any(|o| o.who == m.who) {
                return Err(Refusal::Invalid.into());
            }
        }
        let d = self.content.jobs[&key].clone();
        if d.paid_by_mint && !party.is_empty() {
            // Otherwise throwaway accounts could pass their one-off pay to a main account.
            return Err(Refusal::NotAllowed.into());
        }
        if self.ledger.credits(leader) < d.deposit {
            return Err(Refusal::NotEnoughMoney.into());
        }
        let client = npc_account(&d.client);
        let payer = if d.paid_by_mint { MINT } else { client };
        let mut player = self.players[&leader].clone();
        *player.taken.entry(key.clone()).or_default() += 1;

        let mut c = Change { records: ctx.records, ..Change::default() };
        c.entries.extend(Entry::credits(Holder::wallet(payer), Holder::new(client, Place::Escrow(id)), d.pay));
        if d.deposit > 0 {
            c.entries.extend(Entry::credits(Holder::wallet(leader), Holder::new(leader, Place::Escrow(id)), d.deposit));
            c.paid.push((leader, -d.deposit));
        }
        let crates: Vec<ItemId> = (0..d.crates).map(|n| ItemId(derive_id("job.crate", &[id.into(), n.into()]))).collect();
        for item in &crates {
            c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(client, Place::Site(d.from.clone())), *item));
            let kind = ItemKind::Crate { good: d.good.clone(), job: Some(id) };
            c.items.push((*item, Some(ItemInfo { kind, condition: 1000, knocks: 0 })));
            c.notices.push(Notice::CrateAppeared { item: *item, good: d.good.clone(), site: d.from.clone() });
        }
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
            crates,
            settled: BTreeMap::new(),
            stage: 0,
            pay: d.pay,
            deposit: d.deposit,
            late_loses: d.late_loses,
            damage_loses: d.damage_loses,
            accepted: ctx.now,
            due: d.due_minutes.map(after),
            expires: d.expires_minutes.map(after),
            rev: 0,
        };
        self.announce(&job, &mut c);
        c.players.push((leader, player));
        c.jobs.push(job);
        self.save(ctx.tx, c)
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
        let mut c = Change { records: ctx.records, ..Change::default() };
        self.give_up(job, Closed::Abandoned, ctx.now, &mut c);
        self.save(ctx.tx, c)
    }

    /// Ends contracts that ran out of time. Call every few seconds.
    pub fn update(&mut self, now: u64) -> Result<(), JobError> {
        self.ready()?;
        let over: Vec<Job> = self.jobs.values().filter(|j| j.expires.is_some_and(|e| now >= e)).cloned().collect();
        for job in over {
            let mut c = Change::default();
            let tx = job_tx(&job);
            self.give_up(job, Closed::Expired, now, &mut c);
            self.save(tx, c)?;
        }
        Ok(())
    }

    fn give_up(&self, mut job: Job, how: Closed, now: u64, c: &mut Change) {
        for item in job.waiting().collect::<Vec<_>>() {
            if let Some(at) = self.ledger.holder(item) {
                self.scrap(at.clone(), item, c);
            }
            job.settled.insert(item, None);
        }
        self.close(job, how, now, c);
    }

    fn scrap(&self, at: Holder, item: ItemId, c: &mut Change) {
        c.entries.extend(Entry::item(at, Holder::wallet(SCRAP), item));
        c.items.push((item, None));
        c.notices.push(Notice::CrateGone { item });
    }

    /// Counts one crate as handed over or lost, and ends the job if it was the last.
    fn settle(&self, mut job: Job, item: ItemId, condition: Option<u16>, now: u64, c: &mut Change) {
        job.settled.insert(item, condition);
        if job.waiting().next().is_some() {
            c.notices.extend(job.crew.iter().map(|m| Notice::JobChanged { to: m.who, job: job.id, stage: job.stage }));
            c.jobs.push(job);
            return;
        }
        let how = if job.settled.values().all(Option::is_some) { Closed::Paid } else { Closed::CargoLost };
        self.close(job, how, now, c);
    }

    /// Empties the escrow: what was earned to the crew, the rest to whoever paid.
    fn close(&self, mut job: Job, how: Closed, now: u64, c: &mut Change) {
        let done = how == Closed::Paid;
        let escrow = Place::Escrow(job.id);
        let earned = job.earned(now);
        let from = Holder::new(job.client, escrow.clone());
        for (who, share) in job.split(earned) {
            c.entries.extend(Entry::credits(from.clone(), Holder::wallet(who), share));
            let total = share + if done && who == job.leader { job.deposit } else { 0 };
            if done || total > 0 {
                c.paid.push((who, total));
            }
        }
        c.entries.extend(Entry::credits(from, Holder::wallet(job.payer), job.pay - earned));
        if job.deposit > 0 {
            let to = if done { job.leader } else { job.client };
            c.entries.extend(Entry::credits(Holder::new(job.leader, escrow), Holder::wallet(to), job.deposit));
        }
        if done {
            if let Some(d) = self.content.jobs.get(&job.def) {
                job.stage = d.steps.len() as u8;
            }
            if let Some(mut p) = self.players.get(&job.leader).cloned() {
                *p.done.entry(job.def.clone()).or_default() += 1;
                c.players.push((job.leader, p));
            }
        }
        c.closed.push(job.id);
        c.notices.extend(job.crew.iter().map(|m| Notice::JobClosed { to: m.who, job: job.id, stage: job.stage, how }));
    }

    // Crates. The server checks reach and line of sight before calling these.

    fn crate_job(&self, item: ItemId) -> Result<Option<&Job>, JobError> {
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
        let job = self.crate_job(item)?.cloned();
        let at = self.ledger.holder(item).cloned().ok_or(Refusal::Gone)?;
        match at.place {
            Place::Hands(_) => return Err(Refusal::Busy.into()),
            Place::Store(_) => return Err(Refusal::Gone.into()),
            _ => {}
        }
        if at.owner != who && !job.as_ref().is_some_and(|j| j.has(who)) {
            return Err(Refusal::NotAllowed.into());
        }
        let hands = Place::Hands(who);
        if self.ledger.items_at(&hands).next().is_some() {
            return Err(Refusal::Busy.into());
        }
        let mut c = Change { records: ctx.records, ..Change::default() };
        c.entries.extend(Entry::item(at.clone(), Holder::new(at.owner, hands), item));
        if let (Place::Ship(_), Some(mut job)) = (&at.place, job) {
            // Taken off again before the destination: the guide goes back to loading.
            let steps = self.content.jobs.get(&job.def).map(|d| d.steps.as_slice()).unwrap_or_default();
            let load = steps.iter().position(|s| s.goal == Goal::Load).unwrap_or(0);
            let stage = usize::from(job.stage);
            if stage > load && stage + 1 < steps.len() {
                job.stage = load as u8;
                self.announce(&job, &mut c);
                c.jobs.push(job);
            }
        }
        self.save(ctx.tx, c)
    }

    /// Puts the carried crate down aboard a ship, strapped or not. `capacity` is how many crates
    /// that ship can hold.
    pub fn load(&mut self, ctx: Ctx, who: AccountId, item: ItemId, ship: ItemId, capacity: usize) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        let at = self.carried(who, item)?;
        let hold = Place::Ship(ship);
        if self.ledger.items_at(&hold).count() >= capacity {
            return Err(Refusal::NoSpace.into());
        }
        let mut c = Change { records: ctx.records, ..Change::default() };
        c.entries.extend(Entry::item(at.clone(), Holder::new(at.owner, hold.clone()), item));
        if let Some(job) = self.crate_job(item)? {
            let aboard = |i: ItemId| i == item || self.ledger.holder(i).is_some_and(|h| h.place == hold);
            if job.waiting().all(aboard) {
                if let Some(job) = self.moved_on(job, |g| *g == Goal::Load) {
                    self.announce(&job, &mut c);
                    c.jobs.push(job);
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
        let place = self.at(site)?;
        let mut c = Change { records: ctx.records, ..Change::default() };
        match self.crate_job(item)?.cloned() {
            Some(job) if site == Some(job.to.as_str()) => {
                let store = Holder::new(job.client, Place::Store(job.to.clone()));
                c.entries.extend(Entry::item(at, store, item));
                if let Some(mut info) = self.items.get(&item).cloned() {
                    if let ItemKind::Crate { job, .. } = &mut info.kind {
                        *job = None;
                    }
                    c.items.push((item, Some(info)));
                }
                c.notices.push(Notice::CrateGone { item });
                let condition = self.items.get(&item).map_or(0, |i| i.condition);
                self.settle(job, item, Some(condition), ctx.now, &mut c);
            }
            _ => c.entries.extend(Entry::item(at.clone(), Holder::new(at.owner, place), item)),
        }
        self.save(ctx.tx, c)
    }

    fn carried(&self, who: AccountId, item: ItemId) -> Result<Holder, JobError> {
        let at = self.ledger.holder(item).ok_or(Refusal::Gone)?;
        if at.place == Place::Hands(who) { Ok(at.clone()) } else { Err(Refusal::NotAllowed.into()) }
    }

    /// A crate was hit or dropped at `speed` metres a second. Returns its condition, 0 to 1000.
    pub fn knock(&mut self, item: ItemId, speed: f64) -> Result<u16, JobError> {
        self.ready()?;
        self.crate_job(item)?;
        let mut info = self.items[&item].clone();
        let ItemKind::Crate { good, .. } = &info.kind else { return Err(Refusal::Gone.into()) };
        let Some(g) = self.content.goods.get(good) else { return Ok(info.condition) };
        let harm = ((speed - g.safe_knock) / (g.ruin_knock - g.safe_knock)).clamp(0.0, 1.0);
        let harm = (harm * 1000.0).round() as u16; // NaN becomes 0.
        if harm == 0 || info.condition == 0 {
            return Ok(info.condition);
        }
        info.condition = info.condition.saturating_sub(harm);
        info.knocks += 1;
        let condition = info.condition;
        let tx = TxId(derive_id("knock", &[item.0, info.knocks.into()]));
        let notices = vec![Notice::CrateDamaged { item, condition }];
        self.save(tx, Change { items: vec![(item, Some(info))], notices, ..Change::default() })?;
        Ok(condition)
    }

    /// A crate is gone for good, for example burnt up. If it was the last one still out, the job ends
    /// and the player can take it again.
    pub fn destroy(&mut self, ctx: Ctx, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let job = self.crate_job(item)?.cloned();
        let at = self.ledger.holder(item).cloned().ok_or(Refusal::Gone)?;
        let mut c = Change { records: ctx.records, ..Change::default() };
        self.scrap(at, item, &mut c);
        if let Some(job) = job {
            self.settle(job, item, None, ctx.now, &mut c);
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
                Fact::Sat { who, ship } => job.has(who) && self.all_aboard(job, ship),
                Fact::Cleared { ship, .. } | Fact::Left { ship, .. } | Fact::Burning { ship } | Fact::InAir { ship, .. } | Fact::Landed { ship, .. } => self.all_aboard(job, ship),
            })
            .filter_map(|job| {
                self.moved_on(job, |g| match (g, fact) {
                    (Goal::Enter(a), Fact::Entered { site: b, .. }) => a == b,
                    (Goal::Clearance(a), Fact::Cleared { station: b, .. }) => a == b,
                    (Goal::Leave(a), Fact::Left { station: b, .. }) => a == b,
                    (Goal::Air(a), Fact::InAir { body: b, .. }) => a == b,
                    (Goal::Land(a), Fact::Landed { station: b, .. }) => a == b,
                    (Goal::Sit, Fact::Sat { .. }) | (Goal::Burn, Fact::Burning { .. }) => true,
                    _ => false,
                })
            })
            .collect();
        for job in changed {
            let mut c = Change::default();
            self.announce(&job, &mut c);
            let tx = job_tx(&job);
            c.jobs.push(job);
            self.save(tx, c)?;
        }
        Ok(())
    }

    fn all_aboard(&self, job: &Job, ship: ItemId) -> bool {
        let hold = Place::Ship(ship);
        job.waiting().all(|i| self.ledger.holder(i).is_some_and(|h| h.place == hold))
    }

    /// The job with its stage after the next step whose goal matches, if there is one.
    fn moved_on(&self, job: &Job, matches: impl Fn(&Goal) -> bool) -> Option<Job> {
        let steps = &self.content.jobs.get(&job.def)?.steps;
        let i = steps.iter().skip(job.stage.into()).position(|s| matches(&s.goal))?;
        let mut job = job.clone();
        job.stage += i as u8 + 1;
        Some(job)
    }

    fn announce(&self, job: &Job, c: &mut Change) {
        let line = self.content.jobs.get(&job.def).and_then(|d| d.steps.get(usize::from(job.stage))).and_then(|s| s.say.as_ref());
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

fn load<K, V: DeserializeOwned, S: Storage>(ledger: &mut Ledger<S>, kind: &str, key: impl Fn(&str) -> Option<K>) -> Result<Vec<(K, V)>, JobError> {
    let rows = ledger.records(kind)?;
    rows.into_iter()
        .map(|(k, v)| {
            let id = key(&k).ok_or_else(|| JobError::BadRecord(format!("{kind}/{k}: bad key")))?;
            let value = serde_json::from_slice(&v).map_err(|e| JobError::BadRecord(format!("{kind}/{k}: {e}")))?;
            Ok((id, value))
        })
        .collect()
}

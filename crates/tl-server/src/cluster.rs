//! Several copies of the system, or shards, run together by one program. Every player and all they
//! own are in exactly one of them. `tl-match` decides which, and [`Game::pack`] and
//! [`Game::unpack`] move them.
//!
//! All shards keep the same time, so that one network clock serves them all.
//!
//! Friends, parties and companies are the same in all of them. The first shard keeps these and the
//! companies' banks; the others follow it (`together.rs`). Money that somebody in another shard pays or is
//! paid goes there and back by parcel, so that a crash never loses or doubles any.

use crate::{circle::Abroad, game::Game};
use rand::random;
use std::collections::BTreeMap;
use tl_core::{
    msg::{Action, Control, GameEvent, Refusal, ToClient},
    social::{SocialAsk, SocialNews, WhyNot},
    AccountId, Tick, TxId,
};
use tl_ledger::{parcel::Parcel, Storage};
use tl_social::{company_account, Social};
use tl_match::{Call, Limits, Refused, ShardId, Shards, Standing, Tie, Ties, Why};

/// Nobody knows anybody, and nothing keeps anyone where they are, but for what the shards themselves say.
pub struct Strangers;
impl Ties for Strangers {
    fn tie(&self, _: AccountId, _: AccountId) -> Option<Tie> {
        None
    }
    fn blocked(&self, _: AccountId, _: AccountId) -> bool {
        false
    }
}
impl People for Strangers {
    fn held(&self, _: AccountId, _: u64) -> Option<Why> {
        None
    }
}

/// What is known about people from elsewhere, besides the friends and companies, fights and bounties that
/// the shards know of.
pub trait People: Ties {
    /// See [`Standing::held`].
    fn held(&self, who: AccountId, now: u64) -> Option<Why>;
}

struct Asked<'a, S, P> {
    games: &'a BTreeMap<ShardId, Game<S>>,
    people: &'a P,
}
impl<S: Storage, P: People> Asked<'_, S, P> {
    fn friends(&self) -> Option<&Social> {
        self.games.get(&HUB)?.friends()
    }
}
impl<S: Storage, P: People> Ties for Asked<'_, S, P> {
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie> {
        let ours = self.friends().and_then(|s| s.tie(a, b));
        self.people.tie(a, b).into_iter().chain(ours).min()
    }
    fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.people.blocked(a, b) || self.friends().is_some_and(|s| s.blocked(a, b))
    }
    fn same_company(&self, a: AccountId, b: AccountId) -> bool {
        self.people.same_company(a, b) || self.friends().is_some_and(|s| s.same_company(a, b))
    }
}
impl<S: Storage, P: People> Standing for Asked<'_, S, P> {
    fn held(&self, who: AccountId, now: u64) -> Option<Why> {
        let home = || self.games.values().find(|g| g.jobs().player(who).is_some());
        self.people.held(who, now).or_else(|| home()?.held(who))
    }
    fn settled(&self, who: AccountId) -> bool {
        self.games.values().find(|g| g.has(who)).is_some_and(|g| g.may_leave(&[who]).is_ok())
    }
}

/// The shard that keeps friends and companies. Every server has had one of this number.
const HUB: ShardId = ShardId(0);
/// Ticks between two looks for money that is in the wrong shard.
const SWEEP: u64 = 300;

pub struct Cluster<S> {
    games: BTreeMap<ShardId, Game<S>>,
    shards: Shards,
    limits: Limits,
    now: u64,
    tidied: u64,
    /// Whoever was brought to another shard while they play. Their client has to start afresh.
    moved: Vec<AccountId>,
    /// What to tell them once it has.
    later: BTreeMap<AccountId, ToClient>,
}

impl<S: Storage> Cluster<S> {
    /// Finishes every move that was under way when the program stopped.
    pub fn new(games: Vec<Game<S>>, limits: Limits) -> Self {
        let mut c = Self { games: (0..).map(ShardId).zip(games).collect(), shards: Shards::new(limits), limits, now: 0, tidied: 0, moved: Vec::new(), later: BTreeMap::new() };
        let latest = c.games.values().map(Game::tick).max().unwrap_or_default();
        for (id, g) in &mut c.games {
            g.catch_up(latest);
            c.shards.open(*id);
        }
        if c.games.len() > 1 {
            for (id, g) in &mut c.games {
                if *id == HUB { g.keep_friends() } else { g.follow_friends() }
            }
            c.pass_on_friends();
        }
        c.finish_moves();
        c.sweep();
        c
    }

    pub fn tick(&self) -> Tick {
        self.games.values().next().map(Game::tick).unwrap_or_default()
    }
    pub fn games(&self) -> impl Iterator<Item = (ShardId, &Game<S>)> + '_ {
        self.games.iter().map(|(id, g)| (*id, g))
    }
    pub fn game(&self, id: ShardId) -> Option<&Game<S>> {
        self.games.get(&id)
    }
    pub fn games_mut(&mut self) -> impl Iterator<Item = &mut Game<S>> + '_ {
        self.games.values_mut()
    }
    pub fn game_mut(&mut self, id: ShardId) -> Option<&mut Game<S>> {
        self.games.get_mut(&id)
    }
    /// The shard somebody's property is in. `None` for new players, and while a move waits for a
    /// disk that failed.
    pub fn home(&self, who: AccountId) -> Option<ShardId> {
        self.games.iter().find(|(_, g)| g.jobs().player(who).is_some()).map(|(id, _)| *id)
    }
    pub fn set_now(&mut self, unix_seconds: u64) {
        self.now = unix_seconds;
        self.games.values_mut().for_each(|g| g.set_now(unix_seconds));
    }

    /// Somebody connected. Puts them with the people they know, if they and theirs can go there.
    pub fn join(&mut self, who: AccountId, name: &str, people: &impl People) -> Result<ShardId, Refusal> {
        let had: Vec<_> = self.games.iter().filter(|(_, g)| g.has(who)).map(|(id, _)| *id).collect();
        let result = self.find_place(who, name, people);
        if result.is_err() {
            // Nobody is left standing here for someone who was not let in.
            self.games.iter_mut().filter(|(id, _)| !had.contains(id)).for_each(|(_, g)| g.quit(who));
            self.shards.quit(who);
        }
        result
    }

    fn find_place(&mut self, who: AccountId, name: &str, people: &impl People) -> Result<ShardId, Refusal> {
        let home = self.home(who);
        if let Some(home) = home {
            self.shards.was_on(who, home);
        }
        if self.now >= self.tidied + 60 {
            self.tidied = self.now;
            self.shards.tidy(&Asked { games: &self.games, people }, self.now);
        }
        if home.is_none() && self.on_the_way(who) {
            return Err(Refusal::Busy);
        }
        let mut place = self.shards.place(&[who], &Asked { games: &self.games, people }, self.now);
        if !home.and_then(|h| self.game(h)).is_some_and(|g| g.has(who)) {
            // Someone who dropped out a while ago may have to make room.
            let ids: Vec<_> = self.games.keys().copied().collect();
            for id in ids {
                if place != Err(Refused::Full) {
                    break;
                }
                if self.games.get_mut(&id).is_some_and(|g| g.free_a_place()) {
                    self.shards.let_go(id);
                    place = self.shards.place(&[who], &Asked { games: &self.games, people }, self.now);
                }
            }
        }
        // Whatever is full, there is always a way back to one's own ship.
        let want = match (place, home) {
            (Ok(id), _) => id,
            (Err(Refused::Full), Some(home)) if self.game(home).is_some_and(|g| g.has(who)) => home,
            (Err(_), _) => return Err(Refusal::NoSpace),
        };
        let mut joined = false;
        let to = match home.filter(|h| *h != want) {
            None => want,
            Some(home) => {
                // Their body has to be there to be packed up.
                let g = self.games.get_mut(&home).ok_or(Refusal::Gone)?;
                if !g.has(who) {
                    g.join(who, name)?;
                    joined = true;
                }
                let at = self.carry(&[who], home, want)?;
                // Their ship cannot come along, and there is no room where it is.
                if at == home && self.shards.players(home) >= self.limits.players + self.limits.over {
                    return Err(Refusal::NoSpace);
                }
                at
            }
        };
        self.shards.stay(who, to);
        let g = self.games.get_mut(&to).ok_or(Refusal::Gone)?;
        // Someone who could not be moved has been told everything already.
        if !(joined && home == Some(to) && g.has(who)) {
            g.join(who, name)?;
        }
        self.meet_again(to, who);
        if let Some(g) = self.games.get_mut(&to) {
            g.add_out(self.later.remove(&who).map(|m| (who, m)));
        }
        Ok(to)
    }

    /// Someone has just joined this shard: the one that keeps their friends has to know.
    fn meet_again(&mut self, at: ShardId, who: AccountId) {
        if self.games.len() > 1 {
            self.look_abroad();
            if let Some(hub) = self.games.get_mut(&HUB).filter(|_| at != HUB) {
                hub.joined_abroad(who);
            }
            self.pass_on_friends();
        }
    }

    pub fn leave(&mut self, who: AccountId, on_purpose: bool) {
        if let Some((id, g)) = self.games.iter_mut().find(|(_, g)| g.has(who)) {
            if on_purpose { g.quit(who) } else { g.leave(who) }
            if *id != HUB {
                self.games.get_mut(&HUB).into_iter().for_each(|hub| hub.left_abroad(who));
            }
        }
        if on_purpose { self.shards.quit(who) } else { self.shards.left(who, self.now) }
    }

    pub fn request(&mut self, who: AccountId, tx: TxId, action: Action) -> Result<(), Refusal> {
        let at = self.games.iter().find(|(_, g)| g.has(who)).map(|(id, _)| *id).ok_or(Refusal::Gone)?;
        let result = match action {
            Action::Social(SocialAsk::Reunite) if self.games.len() > 1 => self.call_together(who),
            Action::Social(ask) if at != HUB => self.ask_hub(who, at, tx, ask),
            other => self.games.get_mut(&at).ok_or(Refusal::Gone)?.request(who, tx, other),
        };
        // Before anything else happens, so that nobody can act on what is no longer so.
        self.pass_on_friends();
        result
    }

    /// Somebody in another shard asks the one that keeps friends and companies.
    fn ask_hub(&mut self, who: AccountId, at: ShardId, tx: TxId, ask: SocialAsk) -> Result<(), Refusal> {
        if matches!(ask, SocialAsk::PayIn(_)) {
            // The company may be so new that only memory knows it. After a crash nobody could get at its money.
            self.games.get_mut(&HUB).ok_or(Refusal::Gone)?.flush().map_err(|_| Refusal::Busy)?;
        }
        let here = self.games.get_mut(&at).ok_or(Refusal::Gone)?;
        let ask = here.ask_for_abroad(who, ask)?;
        if let SocialAsk::PayIn(amount) = ask {
            let paid = here.pay_in(who, tx, amount);
            self.sweep();
            return paid;
        }
        let pays = matches!(ask, SocialAsk::Found { .. } | SocialAsk::PayOut { .. } | SocialAsk::Disband);
        let before = here.credits(who);
        if matches!(ask, SocialAsk::Found { .. }) {
            self.bring_fee(who, at)?;
        }
        let done = self.games.get_mut(&HUB).ok_or(Refusal::Gone)?.asked_from_abroad(who, tx, ask);
        if pays {
            self.sweep_quietly(Some(who));
            self.games.get_mut(&at).into_iter().for_each(|g| g.tell_paid(who, before));
        }
        done
    }

    /// Starting a company is paid for where its bank will be. What is not spent there is sent back.
    fn bring_fee(&mut self, who: AccountId, from: ShardId) -> Result<(), Refusal> {
        let hub = self.games.get(&HUB).ok_or(Refusal::Gone)?;
        let fee = hub.friends().ok_or(Refusal::Invalid)?.rules().company.founding_fee;
        let more = fee - hub.credits(who);
        let here = self.games.get_mut(&from).ok_or(Refusal::Gone)?;
        if more > 0 && here.credits(who) >= more {
            let parcel = here.send_money(who, more, TxId(random()), &HUB.0.to_string())?;
            self.hand_over(&parcel, from).filter(|at| *at == HUB).ok_or(Refusal::Busy)?;
        }
        Ok(())
    }

    /// Sends money on to the shard it belongs in: companies' to the first, everyone else's to where the
    /// rest of their property is. A stop half way leaves it in one of the two, and the next look finds it.
    fn sweep(&mut self) {
        self.sweep_quietly(None);
    }
    /// The same. `quiet` is told by the caller.
    fn sweep_quietly(&mut self, quiet: Option<AccountId>) {
        if self.games.len() < 2 {
            return;
        }
        let Some(social) = self.games.get(&HUB).and_then(Game::friends) else { return };
        let mut trips: Vec<(ShardId, ShardId, AccountId)> = Vec::new();
        for company in social.company_ids().map(company_account) {
            trips.extend(self.games.iter().filter(|(id, g)| **id != HUB && g.credits(company) > 0).map(|(id, _)| (*id, HUB, company)));
        }
        let hub = &self.games[&HUB];
        for who in social.people().filter(|a| hub.credits(*a) > 0) {
            trips.extend(self.home(who).filter(|h| *h != HUB).map(|h| (HUB, h, who)));
        }
        for (from, to, whose) in trips {
            let before = self.game(to).map_or(0, |g| g.credits(whose));
            let Some(g) = self.games.get_mut(&from) else { continue };
            let amount = g.credits(whose);
            if let Ok(parcel) = g.send_money(whose, amount, TxId(random()), &to.0.to_string()) {
                self.hand_over(&parcel, from);
            }
            if quiet != Some(whose) {
                self.games.get_mut(&to).into_iter().for_each(|g| g.tell_paid(whose, before));
            }
        }
    }

    /// The first shard's changes to friends and companies go to all.
    fn pass_on_friends(&mut self) {
        if self.games.len() > 1 {
            if let Some(news) = self.games.get_mut(&HUB).and_then(Game::news_of_friends) {
                self.games.iter_mut().filter(|(id, _)| **id != HUB).for_each(|(_, g)| g.hear_of_friends(&news));
            }
        }
    }

    /// Tells every shard who is in the others.
    fn look_abroad(&mut self) {
        let all: Vec<(ShardId, Vec<(AccountId, Abroad)>)> = self.games.iter().map(|(id, g)| (*id, g.for_abroad(id.0).collect())).collect();
        for (id, g) in &mut self.games {
            g.set_abroad(all.iter().filter(|a| a.0 != *id).flat_map(|a| a.1.iter().cloned()).collect());
        }
    }

    /// A party's leader brings everyone together.
    fn call_together(&mut self, leader: AccountId) -> Result<(), Refusal> {
        let group = self.games.get(&HUB).and_then(Game::circles).ok_or(Refusal::Invalid)?.called(leader)?;
        let calls = self.reunite(leader, &group, &Strangers);
        let why = |w: Refused| match w {
            Refused::Held { why: Why::Fighting, .. } => WhyNot::Fighting,
            Refused::Held { .. } => WhyNot::Wanted,
            Refused::Full | Refused::NoSuchShard => WhyNot::Full,
            Refused::Unsettled { .. } | Refused::Blocked => WhyNot::Busy,
        };
        let name = |who: AccountId| group.iter().find(|g| g.0 == who).map_or_else(String::new, |g| g.1.clone());
        let waiting = calls.iter().filter_map(|(who, c)| if let Call::Wait(w) = c { Some((name(*who), why(*w))) } else { None }).collect();
        let news = ToClient::Event(GameEvent::Social(SocialNews::Called { waiting }));
        if self.moved.contains(&leader) {
            self.later.insert(leader, news);
        } else if let Some(g) = self.games.values_mut().find(|g| g.has(leader)) {
            g.add_out([(leader, news)]);
        }
        Ok(())
    }

    /// Players who were brought to another shard since the last time. They have been sent everything
    /// afresh, but pictures of the old one may still be on their way.
    pub fn take_moved(&mut self) -> Vec<AccountId> {
        std::mem::take(&mut self.moved)
    }

    /// The leader's one button: brings a group together, where they all fit. Everybody moved is
    /// sent `Welcome` again. `names` gives what each is called.
    pub fn reunite(&mut self, leader: AccountId, group: &[(AccountId, String)], people: &impl People) -> Vec<(AccountId, Call)> {
        let ids: Vec<_> = group.iter().map(|g| g.0).collect();
        let (to, mut calls) = self.shards.reunite(leader, &ids, &Asked { games: &self.games, people }, self.now);
        let Some(to) = to else { return calls };
        let mut from: BTreeMap<ShardId, Vec<AccountId>> = BTreeMap::new();
        for (who, _) in calls.iter().filter(|c| c.1 == Call::Move) {
            if let Some(home) = self.home(*who) {
                from.entry(home).or_default().push(*who);
            }
        }
        for (home, movers) in from {
            // Together if possible, since they may share a ship or a job.
            let together = self.games.get(&home).is_some_and(|g| g.may_leave(&movers).is_ok());
            let trips: Vec<Vec<_>> = if together { vec![movers] } else { movers.into_iter().map(|w| vec![w]).collect() };
            for trip in trips {
                let at = self.carry(&trip, home, to);
                for who in trip {
                    if let (Ok(at), Some(g)) = (&at, at.as_ref().ok().and_then(|at| self.games.get_mut(at))) {
                        self.shards.stay(who, *at);
                        let name = group.iter().find(|g| g.0 == who).map_or("", |g| &g.1);
                        // Also if they were sent back, since their body there is a new one.
                        let joined = g.join(who, name).is_ok();
                        self.moved.push(who);
                        if joined && *at == to {
                            continue;
                        }
                    }
                    if let Some(c) = calls.iter_mut().find(|c| c.0 == who) {
                        c.1 = Call::Wait(Refused::Unsettled { who });
                    }
                }
            }
        }
        if !self.moved.is_empty() {
            self.look_abroad();
        }
        calls
    }

    /// One tick of every shard, side by side.
    pub fn step(&mut self, input: impl Fn(AccountId, Tick) -> Control + Sync) {
        let input = &input;
        std::thread::scope(|s| {
            let mut games = self.games.values_mut();
            let first = games.next();
            for g in games {
                s.spawn(move || g.step(input));
            }
            if let Some(g) = first {
                g.step(input);
            }
        });
        if self.tick().0.is_multiple_of(30) {
            self.finish_moves();
            if self.games.len() > 1 {
                self.look_abroad();
            }
        }
        // The first shard keeps the score of every war.
        let sunk: Vec<_> = self.games.iter_mut().filter(|(id, _)| **id != HUB).flat_map(|(_, g)| g.take_sunk()).collect();
        self.games.get_mut(&HUB).into_iter().for_each(|hub| hub.hear_sunk(sunk.iter().copied()));
        self.pass_on_friends();
        if self.tick().0.is_multiple_of(SWEEP) {
            self.sweep();
        }
    }

    pub fn take_out(&mut self) -> Vec<(AccountId, ToClient)> {
        // The first has news for people in the others, who are welcomed by their own before that.
        self.games.values_mut().rev().flat_map(Game::take_out).collect()
    }
    pub fn save(&mut self) {
        self.games.values_mut().for_each(Game::save);
    }
    /// For each shard, how many changes it has made. Compare with [`Cluster::written`] later.
    pub fn queued(&self) -> Vec<u64> {
        self.games.values().map(|g| g.jobs().ledger().queued()).collect()
    }
    /// How many of them would survive a power cut, always the first ones.
    pub fn written(&self) -> Vec<u64> {
        self.games.values().map(|g| g.jobs().ledger().written()).collect()
    }
    /// Waits until all of them would. Fails if a disk does.
    pub fn flush(&mut self) -> Result<(), String> {
        // Each has its own file, so one that fails does not stop the others.
        let all: Vec<_> = self.games.values_mut().map(Game::flush).collect();
        all.into_iter().collect()
    }

    /// Moves people and says where they ended up: `from` if they could not go, or were turned away.
    fn carry(&mut self, who: &[AccountId], from: ShardId, to: ShardId) -> Result<ShardId, Refusal> {
        let g = self.games.get_mut(&from).ok_or(Refusal::Gone)?;
        match g.pack(who, TxId(random()), &to.0.to_string()) {
            Ok(parcel) => self.hand_over(&parcel, from).ok_or(Refusal::Busy),
            Err(_) if who.iter().all(|w| g.has(*w)) => Ok(from),
            // A disk failed in the middle; the parcel, if there is one, is finished later.
            Err(e) => Err(e),
        }
    }

    /// `None` if it is not known yet, because a disk failed.
    ///
    /// Each step waits for the one before to be on the disk. They are in different files, so after a crash
    /// a later one could otherwise be there without the earlier: then the property would be in both, or in neither.
    fn hand_over(&mut self, parcel: &Parcel, from: ShardId) -> Option<ShardId> {
        let on_disk = |g: &mut Game<S>| g.flush().inspect_err(|e| eprintln!("a move that has to wait: {e}")).ok();
        on_disk(self.games.get_mut(&from)?)?;
        let to = parcel.to.parse().ok().map(ShardId).filter(|to| self.games.contains_key(to));
        if let Some(to) = to {
            let there = self.games.get_mut(&to)?;
            if there.unpack(parcel).is_ok() {
                on_disk(there)?;
                if let Err(e) = self.games.get_mut(&from)?.delivered(parcel.id) {
                    eprintln!("a move that is done: {e}");
                }
                return Some(to);
            }
            // Only once it is sure never to arrive may it go back.
            there.turn_away(parcel).ok()?;
            on_disk(there)?;
        }
        self.games.get_mut(&from)?.take_back(parcel).ok()?;
        Some(from)
    }

    fn finish_moves(&mut self) {
        for from in self.games.keys().copied().collect::<Vec<_>>() {
            let waiting = self.games.get_mut(&from).map_or(Ok(Vec::new()), Game::parcels);
            for p in waiting.unwrap_or_else(|e| { eprintln!("unfinished moves: {e}"); Vec::new() }) {
                self.hand_over(&p, from);
            }
        }
    }

    fn on_the_way(&mut self, who: AccountId) -> bool {
        let key = format!("{:032x}", who.0);
        self.games.values_mut().any(|g| g.parcels().map_or(true, |all| all.iter().any(|p| p.records.iter().any(|(_, k, _)| *k == key))))
    }
}

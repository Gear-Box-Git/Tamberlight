//! Several copies of the system, or shards, run together by one program. Every player and all they
//! own are in exactly one of them. `tl-match` decides which, and [`Game::pack`] and
//! [`Game::unpack`] move them.
//!
//! All shards keep the same time, so that one network clock serves them all.

use crate::game::Game;
use rand::random;
use std::collections::BTreeMap;
use tl_core::{
    msg::{Action, Control, Refusal, ToClient},
    AccountId, Tick, TxId,
};
use tl_ledger::{parcel::Parcel, Storage};
use tl_match::{Call, Limits, Refused, ShardId, Shards, Standing, Tie, Ties, Why};

/// Nobody knows anybody yet, and nothing keeps anyone where they are.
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

/// What the rest of the game knows about people, apart from whether they can move just now.
pub trait People: Ties {
    /// See [`Standing::held`].
    fn held(&self, who: AccountId, now: u64) -> Option<Why>;
}

struct Asked<'a, S, P> {
    games: &'a BTreeMap<ShardId, Game<S>>,
    people: &'a P,
}
impl<S: Storage, P: People> Ties for Asked<'_, S, P> {
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie> {
        self.people.tie(a, b)
    }
    fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.people.blocked(a, b)
    }
    fn same_company(&self, a: AccountId, b: AccountId) -> bool {
        self.people.same_company(a, b)
    }
}
impl<S: Storage, P: People> Standing for Asked<'_, S, P> {
    fn held(&self, who: AccountId, now: u64) -> Option<Why> {
        self.people.held(who, now)
    }
    fn settled(&self, who: AccountId) -> bool {
        self.games.values().find(|g| g.has(who)).is_some_and(|g| g.may_leave(&[who]).is_ok())
    }
}

pub struct Cluster<S> {
    games: BTreeMap<ShardId, Game<S>>,
    shards: Shards,
    limits: Limits,
    now: u64,
    tidied: u64,
}

impl<S: Storage> Cluster<S> {
    /// Finishes every move that was under way when the program stopped.
    pub fn new(games: Vec<Game<S>>, limits: Limits) -> Self {
        let mut c = Self { games: (0..).map(ShardId).zip(games).collect(), shards: Shards::new(limits), limits, now: 0, tidied: 0 };
        let latest = c.games.values().map(Game::tick).max().unwrap_or_default();
        for (id, g) in &mut c.games {
            g.catch_up(latest);
            c.shards.open(*id);
        }
        c.finish_moves();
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
        // Whoever had to be there to be packed up, and then could not go, has been sent the world already.
        let mut came = None;
        let to = match home.filter(|h| *h != want) {
            None => want,
            Some(home) => {
                // Their body has to be there to be packed up.
                let g = self.games.get_mut(&home).ok_or(Refusal::Gone)?;
                if !g.has(who) {
                    g.join(who, name)?;
                    came = Some(home);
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
        if came != Some(to) {
            self.games.get_mut(&to).ok_or(Refusal::Gone)?.join(who, name)?;
        }
        Ok(to)
    }

    pub fn leave(&mut self, who: AccountId, on_purpose: bool) {
        if let Some(g) = self.games.values_mut().find(|g| g.has(who)) {
            if on_purpose { g.quit(who) } else { g.leave(who) }
        }
        if on_purpose { self.shards.quit(who) } else { self.shards.left(who, self.now) }
    }

    pub fn request(&mut self, who: AccountId, tx: TxId, action: Action) -> Result<(), Refusal> {
        self.games.values_mut().find(|g| g.has(who)).ok_or(Refusal::Gone)?.request(who, tx, action)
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
                        if g.join(who, name).is_ok() && *at == to {
                            continue;
                        }
                    }
                    if let Some(c) = calls.iter_mut().find(|c| c.0 == who) {
                        c.1 = Call::Wait(Refused::Unsettled { who });
                    }
                }
            }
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
        }
    }

    pub fn take_out(&mut self) -> Vec<(AccountId, ToClient)> {
        self.games.values_mut().flat_map(Game::take_out).collect()
    }
    pub fn save(&mut self) {
        self.games.values_mut().for_each(Game::save);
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
    fn hand_over(&mut self, parcel: &Parcel, from: ShardId) -> Option<ShardId> {
        let to = parcel.to.parse().ok().map(ShardId).filter(|to| self.games.contains_key(to));
        if let Some(to) = to {
            let there = self.games.get_mut(&to)?;
            if there.unpack(parcel).is_ok() {
                if let Err(e) = self.games.get_mut(&from)?.delivered(parcel.id) {
                    eprintln!("a move that is done: {e}");
                }
                return Some(to);
            }
            // Only once it is sure never to arrive may it go back.
            there.turn_away(parcel).ok()?;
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

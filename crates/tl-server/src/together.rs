//! Friends, parties and companies when this world has several copies. One copy keeps them, with the
//! companies' banks, and the others follow it. That one is told once a second who is in the others.

use super::*;
use crate::circle::{Abroad, Town as _};
use tl_core::{social::{SocialNews, Whom}, war::WarAsk};
use tl_ledger::{parcel::Parcel, Asset, Holder};
use tl_social::{company_account, Copied, Social};

/// The people of this copy and what is known of those in the others.
pub(super) struct Wide<'a> {
    pub near: Near<'a>,
    pub abroad: &'a BTreeMap<AccountId, Abroad>,
}

impl circle::Town for Wide<'_> {
    fn body(&self, who: AccountId) -> Option<EntityId> {
        self.near.body(who)
    }
    fn is_on(&self, who: AccountId) -> bool {
        self.near.is_on(who) || self.abroad.contains_key(&who)
    }
    fn worlds_apart(&self, a: AccountId, b: AccountId) -> bool {
        let copy = |w: AccountId| self.abroad.get(&w).map(|x| x.copy);
        self.is_on(a) && self.is_on(b) && copy(a) != copy(b)
    }
    fn abroad(&self, who: AccountId) -> Option<&Abroad> {
        self.abroad.get(&who)
    }
    fn name(&self, who: AccountId) -> Option<String> {
        self.abroad.get(&who).map(|a| a.name.clone()).or_else(|| self.near.name(who))
    }
    fn seen(&self, by: AccountId, body: EntityId) -> Option<AccountId> {
        self.near.seen(by, body)
    }
    fn online(&self) -> Vec<AccountId> {
        self.near.online().into_iter().chain(self.abroad.keys().copied()).collect()
    }
    fn whereabouts(&self, who: AccountId) -> (Option<Pose>, Doing) {
        self.abroad.get(&who).map_or_else(|| self.near.whereabouts(who), |a| (a.at, a.doing))
    }
    fn rides_with(&self, who: AccountId) -> Option<AccountId> {
        self.abroad.get(&who).map_or_else(|| self.near.rides_with(who), |a| a.rides_with.map(|r| r.0))
    }
    fn apart(&self, a: AccountId, b: AccountId) -> f64 {
        let (Some(at), Some(to)) = (self.whereabouts(a).0, self.whereabouts(b).0) else { return f64::INFINITY };
        if self.worlds_apart(a, b) { f64::INFINITY } else { crate::work::Around::apart(&self.near, &at, &to) }
    }
}

impl<S: Storage> Game<S> {
    /// This copy keeps the friends and companies of them all.
    pub fn keep_friends(&mut self) {
        self.circles.iter_mut().for_each(|c| c.social_mut().copy_out());
    }
    pub fn follow_friends(&mut self) {
        self.follows = true;
    }
    pub fn friends(&self) -> Option<&Social> {
        self.circles.as_ref().map(Circles::social)
    }
    pub fn circles(&self) -> Option<&Circles> {
        self.circles.as_ref()
    }
    /// Something to tell people here besides what this copy has to say.
    pub fn add_out(&mut self, more: impl IntoIterator<Item = (AccountId, ToClient)>) {
        self.out.extend(more);
    }
    pub fn news_of_friends(&mut self) -> Option<Copied> {
        self.circles.as_mut()?.social_mut().take_copied()
    }
    /// Takes over what the copy that keeps them has changed.
    pub fn hear_of_friends(&mut self, news: &Copied) {
        let Some(c) = &mut self.circles else { return };
        let looks = |c: &Circles, who: AccountId| c.social().person(who).map(|p| p.wears.clone()).unwrap_or_default();
        let here: Vec<_> = news.people().filter_map(|a| Some((a, self.people.get(&a)?.id, looks(c, a)))).collect();
        c.social_mut().follow(news);
        let changed: Vec<_> = here.into_iter().map(|(a, body, old)| (body, old, looks(c, a))).filter(|(_, old, new)| old != new).collect();
        for (who, _, on) in changed {
            self.send_seen(who, GameEvent::Social(SocialNews::Wears { who, looks: on.into_iter().collect() }));
        }
    }

    /// Everyone connected here, as the other copies need to know them.
    pub fn for_abroad(&self, copy: u32) -> impl Iterator<Item = (AccountId, Abroad)> + '_ {
        let near = self.near();
        self.people.iter().filter(|(_, p)| p.gone.is_none()).map(move |(a, p)| {
            let (at, doing) = near.whereabouts(*a);
            let rides_with = near.rides_with(*a).map(|o| (o, self.jobs.owe_each_other(*a, o)));
            (*a, Abroad { copy, name: p.name.clone(), body: p.id, at, doing, rides_with, new: self.jobs.is_new(*a), holds: self.front.place_of(*a) })
        })
    }
    pub fn set_abroad(&mut self, all: BTreeMap<AccountId, Abroad>) {
        self.abroad = all;
    }
    /// Someone connected to another copy. [`Game::set_abroad`] comes first.
    pub fn joined_abroad(&mut self, who: AccountId) {
        let ctx = tl_social::Ctx::new(TxId(rand::random()), self.now);
        if let Some(Err(e)) = self.with_circles(|c, jobs, near| c.joined(jobs, near, ctx, who)) {
            log("remembering a name", e);
        }
    }
    pub fn left_abroad(&mut self, who: AccountId) {
        self.abroad.remove(&who);
        self.with_circles(|c, _, _| c.left(who));
    }

    /// What someone here asks the copy that keeps friends and companies, in words that mean the same there.
    pub fn ask_for_abroad(&mut self, who: AccountId, ask: SocialAsk) -> Result<SocialAsk, Refusal> {
        let Some(c) = &self.circles else { return Err(Refusal::Invalid) };
        let near = self.near();
        let known = |w: Whom| match w {
            Whom::Near(body) => near.seen(who, body).map(|a| Whom::Known(c.who(a))).ok_or(Refusal::Gone),
            other => Ok(other),
        };
        let asked = match ask {
            SocialAsk::Befriend(w) => SocialAsk::Befriend(known(w)?),
            SocialAsk::Block { who, yes } => SocialAsk::Block { who: known(who)?, yes },
            SocialAsk::Invite(w) => SocialAsk::Invite(known(w)?),
            SocialAsk::Link(w) => SocialAsk::Link(known(w)?),
            SocialAsk::Recruit(w) => SocialAsk::Recruit(known(w)?),
            SocialAsk::War(WarAsk::AskAlly { war, whom }) => SocialAsk::War(WarAsk::AskAlly { war, whom: known(whom)? }),
            other => other,
        };
        if Circles::saves(&asked) {
            self.job_call(who)?;
        }
        Ok(asked)
    }
    pub fn asked_from_abroad(&mut self, who: AccountId, tx: TxId, ask: SocialAsk) -> Result<(), Refusal> {
        self.social_ask(who, tx, ask)
    }

    /// Pays into a company's bank. The money is in that account here until it is sent on to where the bank is.
    pub fn pay_in(&mut self, who: AccountId, tx: TxId, amount: i64) -> Result<(), Refusal> {
        let company = self.friends().ok_or(Refusal::Invalid)?.may_pay_in(who, self.now)?;
        let before = self.credits(who);
        let paid = self.jobs.pay_into(Ctx::new(tx, self.now), who, company_account(company), amount);
        self.tell_paid(who, before);
        paid.map(drop).map_err(|e| refusal("paying into a company", e))
    }
    pub fn credits(&self, who: AccountId) -> i64 {
        self.jobs.ledger().credits(who)
    }
    /// Tells someone what came or went since they had this much.
    pub fn tell_paid(&mut self, who: AccountId, before: i64) {
        let balance = self.credits(who);
        if balance != before {
            self.send(who, ToClient::Event(GameEvent::Paid { amount: balance - before, balance }));
        }
    }
    /// Takes money out of this copy, for the same account in another. It is a parcel like any other.
    pub fn send_money(&mut self, of: AccountId, amount: i64, id: TxId, to: &str) -> Result<Parcel, Refusal> {
        let parcel = Parcel { id, to: to.into(), holdings: vec![(Holder::wallet(of), Asset::Credits, amount)], records: Vec::new() };
        self.jobs.depart(&parcel).map_err(|e| refusal("sending money", e))?;
        Ok(parcel)
    }

    /// Words to the party or company for those of them in other copies, where nobody knows the speaker's body.
    pub(super) fn say_abroad(&mut self, who: AccountId, to: &[AccountId], channel: Channel, text: &str) {
        let (by, text) = (self.people[&who].name.clone(), text.to_string());
        let said = match channel {
            Channel::Party => SocialNews::CrewSaid { by, text },
            Channel::Company => SocialNews::FirmSaid { by, text },
            _ => return,
        };
        for a in to.iter().filter(|a| self.abroad.contains_key(a)) {
            self.out.push((*a, ToClient::Event(GameEvent::Social(said.clone()))));
        }
    }
}

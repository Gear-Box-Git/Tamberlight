//! Who hears whom, in speech and in text: near them, in their party or company, and on the open radio
//! channels. The speaker's packets say what they want to go out on, and here it is decided whom that
//! reaches, if anyone.

use super::*;
use std::collections::{hash_map::Entry, BTreeSet};
use tl_core::msg::OPEN_CHANNELS;
use tl_net::voice::{Hearing, Over, Talking, RANGE};

/// This many voices reach someone, the party's first and then the nearest. More at once is only noise.
const MOST_VOICES: usize = 12;
/// One speaker is sent to no more people than this by radio: every word of theirs costs the server that often.
const MOST_EARS: usize = 200;
/// Somebody who speaks both aloud and by radio is heard through the air from this near, metres. From
/// further off the radio is clearer.
const CLEAR: f64 = 10.0;
/// Messages to a radio channel that may be saved up. One more comes each second.
const WORDS: u64 = 8;

/// What is known of people's radios. None of it is saved: a client tunes in again when it connects.
#[derive(Default)]
pub(super) struct Radio {
    /// The open channel each person listens on.
    tuned: BTreeMap<AccountId, u16>,
    /// Whose names each person has been told, to go with their voices.
    introduced: BTreeMap<AccountId, BTreeSet<EntityId>>,
    /// The tick from which each person's messages are all forgotten.
    wrote: BTreeMap<AccountId, u64>,
}

impl Radio {
    /// They have gone, or start again knowing nothing.
    pub fn forget(&mut self, who: AccountId) {
        self.tuned.remove(&who);
        self.introduced.remove(&who);
    }

    fn may_write(&mut self, who: AccountId, now: Tick) -> bool {
        let busy = self.wrote.entry(who).or_default();
        let next = (*busy).max(now.0) + SECOND;
        let may = next <= now.0 + WORDS * SECOND;
        if may {
            *busy = next;
        }
        may
    }
}

/// How one speaker reaches one listener.
struct Way {
    on: Channel,
    /// Lower is heard first when there are too many: the party, those near, the company, then everyone else.
    rank: u8,
    far: f64,
}

impl<S: Storage> Game<S> {
    pub(super) fn tune(&mut self, who: AccountId, to: Option<u16>) -> Result<(), Refusal> {
        match to {
            Some(n) if OPEN_CHANNELS.contains(&n) => drop(self.radio.tuned.insert(who, n)),
            Some(_) => return Err(Refusal::Invalid),
            None => drop(self.radio.tuned.remove(&who)),
        }
        Ok(())
    }

    /// Everyone who would get what this person sends on a radio channel, themselves and those in other
    /// copies of the world included, or why they may not use it.
    fn on_channel(&self, who: AccountId, channel: Channel) -> Result<Vec<AccountId>, Refusal> {
        match channel {
            Channel::Nearby => Err(Refusal::Invalid),
            Channel::Party if self.circles.is_some() => Ok(self.crew(who)),
            Channel::Company => {
                let c = self.circles.as_ref().ok_or(Refusal::Invalid)?;
                let (_, company) = c.social().company_of(who).ok_or(Refusal::NotAllowed)?;
                Ok(company.members.keys().copied().collect())
            }
            Channel::Radio(n) if !OPEN_CHANNELS.contains(&n) => Err(Refusal::Invalid),
            Channel::Radio(n) if self.radio.tuned.get(&who) != Some(&n) => Err(Refusal::NotAllowed),
            Channel::Radio(n) => Ok(self.radio.tuned.iter().filter(|(_, t)| **t == n).map(|(a, _)| *a).collect()),
            Channel::Party => Err(Refusal::Invalid),
        }
    }

    pub(super) fn say(&mut self, who: AccountId, channel: Channel, text: &str) -> Result<(), Refusal> {
        if text.trim().eq_ignore_ascii_case(TOW_WORD) {
            return self.ask_for_tow(who);
        }
        if bring_back::WORDS.iter().any(|w| text.trim().eq_ignore_ascii_case(w)) {
            return self.ask_back(who);
        }
        self.pass_words(who, channel, text, false)
    }

    /// What somebody said aloud. It reaches those their voice does, and is never an order.
    pub(super) fn spoke(&mut self, who: AccountId, channel: Channel, text: &str) -> Result<(), Refusal> {
        self.pass_words(who, channel, text, true)
    }

    fn pass_words(&mut self, who: AccountId, channel: Channel, text: &str, spoken: bool) -> Result<(), Refusal> {
        let me = &self.people[&who];
        let (id, here) = (me.id, self.in_system(&me.pose()));
        let to: Vec<_> = match channel {
            Channel::Nearby if spoken => self.in_earshot(who, &self.bodies()).map(|(a, _)| a).chain([who]).collect(),
            Channel::Nearby => self.people.iter().filter(|(_, p)| self.in_system(&p.pose()).distance(here) < HEAR).map(|(a, _)| *a).collect(),
            radio => self.on_channel(who, radio)?,
        };
        let to: Vec<_> = to.into_iter().filter(|a| !self.blocked(who, *a)).collect();
        if channel != Channel::Nearby {
            if !self.radio.may_write(who, self.tick) {
                return Err(Refusal::Busy);
            }
            self.say_abroad(who, &to, channel, text);
            to.iter().for_each(|a| self.name_voice(*a, who));
        }
        for a in to {
            self.send(a, ToClient::Event(GameEvent::Said { who: id, channel, text: text.into(), spoken }));
        }
        Ok(())
    }

    /// Tells someone the name of a person they may never have seen, before they hear them.
    fn name_voice(&mut self, to: AccountId, speaker: AccountId) {
        let (Some(p), true) = (self.people.get(&speaker), self.people.get(&to).is_some_and(|p| p.gone.is_none())) else { return };
        let (who, name) = (p.id, p.name.clone());
        if to != speaker && self.radio.introduced.entry(to).or_default().insert(who) {
            self.send(to, ToClient::Event(GameEvent::OnAir { who, name }));
        }
    }

    /// The people who are connected, by their bodies.
    fn bodies(&self) -> HashMap<EntityId, AccountId> {
        self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, p)| (p.id, *a)).collect()
    }

    /// Who hears this person through the air, and from how far. Both must be able to see each other, so a
    /// voice never gives away someone hidden, and a hull keeps sound in both ways.
    fn in_earshot<'a>(&'a self, speaker: AccountId, bodies: &'a HashMap<EntityId, AccountId>) -> impl Iterator<Item = (AccountId, f64)> + 'a {
        let me = &self.people[&speaker];
        let near = me.known.iter().filter(|id| **id != me.id).filter_map(|id| Some((*id, *bodies.get(id)?)));
        near.filter_map(move |(id, a)| {
            let far = self.sight.apart(me.id, id).unwrap_or(f64::INFINITY);
            (far < RANGE && self.people[&a].known.binary_search(&me.id).is_ok() && !self.blocked(speaker, a)).then_some((a, far))
        })
    }

    /// Who hears these people when they talk to those near them: [`Game::on_air`] for that alone.
    pub fn hearing(&self, speaking: &[AccountId]) -> HashMap<AccountId, (EntityId, Vec<AccountId>)> {
        let talking: Vec<_> = speaking.iter().map(|who| Talking { who: *who, over: Over::NEAR }).collect();
        self.ears(&talking).into_iter().map(|(a, h)| (a, (h.from, h.to.into_iter().map(|(to, _)| to).collect()))).collect()
    }

    /// For each of these who are speaking, who began first coming first: what they are in the world, and
    /// who hears them by which way. Those who hear somebody by radio are told the name first.
    pub fn on_air(&mut self, talking: &[Talking]) -> HashMap<AccountId, Hearing> {
        let out = self.ears(talking);
        for t in talking {
            for (to, _) in out.get(&t.who).iter().flat_map(|h| &h.to).filter(|(_, on)| *on != Channel::Nearby) {
                self.name_voice(*to, t.who);
            }
        }
        out
    }

    fn ears(&self, talking: &[Talking]) -> HashMap<AccountId, Hearing> {
        let bodies = self.bodies();
        let here = |a: &AccountId| self.people.get(a).filter(|p| p.gone.is_none());
        let mut out = HashMap::new();
        let mut heard: BTreeMap<AccountId, Vec<(Way, AccountId)>> = BTreeMap::new();
        // Listeners on each open channel who can still take in another voice, and how many they have.
        let mut open: HashMap<u16, Vec<(AccountId, usize)>> = HashMap::new();
        for t in talking {
            let Some(me) = here(&t.who) else { continue };
            if out.insert(t.who, Hearing { from: me.id, over: t.over, to: Vec::new() }).is_some() {
                continue;
            }
            let crew = if self.circles.is_some() { self.crew(t.who) } else { Vec::new() };
            let mut ways: HashMap<AccountId, Way> = HashMap::new();
            if t.over.near {
                let way = |a, far| Way { on: Channel::Nearby, rank: if crew.contains(&a) { 0 } else { 1 }, far };
                ways.extend(self.in_earshot(t.who, &bodies).map(|(a, far)| (a, way(a, far))));
            }
            let mut by_radio = |a: AccountId, on, rank| match ways.entry(a) {
                Entry::Occupied(mut w) if w.get().far >= CLEAR => w.get_mut().on = on,
                Entry::Occupied(_) => {}
                Entry::Vacant(v) => drop(v.insert(Way { on, rank, far: f64::INFINITY })),
            };
            let may_hear = |a: &AccountId| *a != t.who && here(a).is_some() && !self.blocked(t.who, *a);
            match t.over.radio {
                Some(Channel::Radio(n)) if self.radio.tuned.get(&t.who) == Some(&n) => {
                    let all = open.entry(n).or_insert_with(|| self.on_channel(t.who, Channel::Radio(n)).unwrap_or_default().into_iter().map(|a| (a, 0)).collect());
                    let mut reached = 0;
                    for (a, voices) in all.iter_mut() {
                        if reached < MOST_EARS && may_hear(a) {
                            by_radio(*a, Channel::Radio(n), 3);
                            (*voices, reached) = (*voices + 1, reached + 1);
                        }
                    }
                    all.retain(|(_, voices)| *voices < MOST_VOICES);
                }
                Some(c @ (Channel::Party | Channel::Company)) => {
                    let rank = |a| if crew.contains(a) { 0 } else { 2 };
                    for a in self.on_channel(t.who, c).unwrap_or_default().iter().filter(|a| may_hear(a)).take(MOST_EARS) {
                        by_radio(*a, c, rank(a));
                    }
                }
                _ => {}
            }
            for (a, way) in ways {
                heard.entry(a).or_default().push((way, t.who));
            }
        }
        for (listener, mut all) in heard {
            // Those equally far keep their order: who began first is heard out.
            all.sort_by(|(a, _), (b, _)| a.rank.cmp(&b.rank).then(a.far.total_cmp(&b.far)));
            for (way, speaker) in all.into_iter().take(MOST_VOICES) {
                if let Some(h) = out.get_mut(&speaker) {
                    h.to.push((listener, way.on));
                }
            }
        }
        out
    }
}
